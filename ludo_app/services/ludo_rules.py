"""
Authoritative server-side Ludo rules, roll validation, and turn state machine.
Enforces 1 roll per turn, 6-to-exit-base, legal move validation, captures,
bonus rolls after move completion, and triple-6 turn forfeiture.
"""
from __future__ import annotations

import secrets
import threading
import uuid
from typing import Any

from django.core.cache import cache

START_OFFSETS: dict[str, int] = {
    "red": 0,
    "green": 13,
    "yellow": 26,
    "blue": 39,
}

SAFE_TRACK_INDICES: frozenset[int] = frozenset({0, 8, 13, 21, 26, 34, 39, 47})

_MATCH_LOCK = threading.Lock()
_CACHE_TTL_SECONDS = 60 * 60 * 6  # 6 hours


def _cache_key(match_token: str) -> str:
    return f"ludo_match_state:{match_token}"


def get_track_index(color: str, progress: int) -> int:
    offset = START_OFFSETS[color]
    return (offset + progress) % 52


def get_legal_moves(tokens: list[int], dice: int) -> list[int]:
    """Return token indices (0..3) legally movable for the given dice value (1..6)."""
    if not isinstance(dice, int) or dice < 1 or dice > 6:
        return []
    legal: list[int] = []
    for idx, prog in enumerate(tokens):
        if prog == -1:
            # Strictly require a 6 to bring a token out of home/base
            if dice == 6:
                legal.append(idx)
        elif 0 <= prog < 56 and prog + dice <= 56:
            legal.append(idx)
    return legal


def create_server_match(
    players: list[dict[str, Any]],
    mode: str = "vs_ai",
    speed_mode: str = "medium",
    owner_uid: str | None = None,
) -> dict[str, Any]:
    """Initialize and store a new server-validated Ludo match state."""
    if not isinstance(players, list) or len(players) < 2 or len(players) > 4:
        raise ValueError("Match must have 2 to 4 players.")

    cleaned_players = []
    for idx, p in enumerate(players):
        color = p.get("color")
        if color not in START_OFFSETS:
            raise ValueError(f"Invalid player color: {color}")
        cleaned_players.append(
            {
                "slot": idx,
                "color": color,
                "name": str(p.get("name") or color.title())[:36],
                "uid": p.get("uid"),
                "is_bot": bool(p.get("is_bot", False)),
                "tokens": [-1, -1, -1, -1],
                "captures": 0,
                "sixes": 0,
            }
        )

    match_token = f"m-{uuid.uuid4().hex[:16]}"
    state = {
        "match_token": match_token,
        "mode": mode,
        "speed_mode": speed_mode,
        "owner_uid": owner_uid,
        "players": cleaned_players,
        "current_turn_idx": 0,
        "phase": "roll",  # "roll" | "move" | "finished"
        "dice_value": None,
        "legal_moves": [],
        "consecutive_sixes": 0,
        "total_turns": 1,
        "turn_seq": 0,
        "finished": False,
        "winner_color": None,
    }
    cache.set(_cache_key(match_token), state, timeout=_CACHE_TTL_SECONDS)
    return state


def get_server_match(match_token: str) -> dict[str, Any] | None:
    if not match_token:
        return None
    return cache.get(_cache_key(match_token))


def _is_authorized_for_player(state: dict[str, Any], player: dict[str, Any], actor_uid: str | None) -> bool:
    """Verify the requesting user is allowed to act for the current active player."""
    if player.get("is_bot"):
        # Bots in a user's match are driven by that match owner
        return not state.get("owner_uid") or actor_uid == state.get("owner_uid")

    mode = state.get("mode", "vs_ai")
    if mode in ("pass_and_play", "custom"):
        # Local pass-and-play shares the owner's session
        return not state.get("owner_uid") or actor_uid == state.get("owner_uid")

    player_uid = player.get("uid")
    if player_uid:
        return actor_uid == player_uid
    return not state.get("owner_uid") or actor_uid == state.get("owner_uid")


def server_roll_dice(
    match_token: str,
    actor_uid: str | None = None,
    forced_dice: int | None = None,
) -> dict[str, Any]:
    """
    Validate turn & phase, roll dice (1..6) once per turn, compute legal moves,
    and automatically handle triple-6 or no-legal-move turn advancement.
    """
    with _MATCH_LOCK:
        state = cache.get(_cache_key(match_token))
        if not state:
            raise LookupError("Match session not found.")
        if state["finished"] or state["phase"] == "finished":
            raise ValueError("Match is already finished.")
        if state["phase"] != "roll":
            raise PermissionError("Dice already rolled this turn. Complete your token move first.")

        active = state["players"][state["current_turn_idx"]]
        if not _is_authorized_for_player(state, active, actor_uid):
            raise PermissionError("It is not your turn to roll.")

        if forced_dice is not None and 1 <= int(forced_dice) <= 6:
            dice = int(forced_dice)
        else:
            dice = secrets.randbelow(6) + 1

        state["dice_value"] = dice
        if dice == 6:
            active["sixes"] += 1
            state["consecutive_sixes"] += 1
        else:
            state["consecutive_sixes"] = 0

        forfeited_triple_six = False
        no_moves = False
        legal_moves: list[int] = []

        if state["consecutive_sixes"] >= 3:
            forfeited_triple_six = True
            state["consecutive_sixes"] = 0
            state["current_turn_idx"] = (state["current_turn_idx"] + 1) % len(state["players"])
            state["total_turns"] += 1
            state["phase"] = "roll"
            state["legal_moves"] = []
        else:
            legal_moves = get_legal_moves(active["tokens"], dice)
            if not legal_moves:
                no_moves = True
                state["consecutive_sixes"] = 0
                state["current_turn_idx"] = (state["current_turn_idx"] + 1) % len(state["players"])
                state["total_turns"] += 1
                state["phase"] = "roll"
                state["legal_moves"] = []
            else:
                state["phase"] = "move"
                state["legal_moves"] = legal_moves

        state["turn_seq"] += 1
        cache.set(_cache_key(match_token), state, timeout=_CACHE_TTL_SECONDS)

        return {
            "dice": dice,
            "legal_moves": legal_moves,
            "forfeited_triple_six": forfeited_triple_six,
            "no_moves": no_moves,
            "state": state,
        }


def server_move_token(
    match_token: str,
    token_idx: int,
    actor_uid: str | None = None,
) -> dict[str, Any]:
    """
    Validate token selection against server dice & legal_moves, execute move,
    resolve captures/home finish/victory, and grant bonus roll or advance turn.
    """
    with _MATCH_LOCK:
        state = cache.get(_cache_key(match_token))
        if not state:
            raise LookupError("Match session not found.")
        if state["finished"] or state["phase"] == "finished":
            raise ValueError("Match is already finished.")
        if state["phase"] != "move" or state["dice_value"] is None:
            raise PermissionError("You must roll the dice before moving a token.")

        active = state["players"][state["current_turn_idx"]]
        if not _is_authorized_for_player(state, active, actor_uid):
            raise PermissionError("It is not your turn to move.")

        if not isinstance(token_idx, int) or token_idx < 0 or token_idx > 3:
            raise ValueError("Invalid token index.")
        if token_idx not in state["legal_moves"]:
            raise ValueError("Illegal token move for the rolled dice value.")

        dice = int(state["dice_value"])
        old_prog = active["tokens"][token_idx]
        if old_prog == -1:
            if dice != 6:
                raise ValueError("A 6 is required to leave home base.")
            new_prog = 0
        else:
            new_prog = old_prog + dice
            if new_prog > 56:
                raise ValueError("Move exceeds home finish square.")

        active["tokens"][token_idx] = new_prog
        captured: list[dict[str, Any]] = []

        # Resolve captures on main outer track (0..50)
        if 0 <= new_prog <= 50:
            landed_track = get_track_index(active["color"], new_prog)
            if landed_track not in SAFE_TRACK_INDICES:
                for opp in state["players"]:
                    if opp["color"] == active["color"]:
                        continue
                    for opp_idx, opp_prog in enumerate(opp["tokens"]):
                        if 0 <= opp_prog <= 50 and get_track_index(opp["color"], opp_prog) == landed_track:
                            opp["tokens"][opp_idx] = -1
                            captured.append({"color": opp["color"], "slot_idx": opp_idx})
                            active["captures"] += 1

        reached_home = new_prog == 56
        bonus_roll = (dice == 6) or bool(captured) or reached_home
        finished = all(t == 56 for t in active["tokens"])

        if finished:
            state["finished"] = True
            state["winner_color"] = active["color"]
            state["phase"] = "finished"
            state["legal_moves"] = []
            bonus_roll = False
        elif bonus_roll:
            # Extra roll granted ONLY after completing the current move
            state["phase"] = "roll"
            state["dice_value"] = None
            state["legal_moves"] = []
        else:
            state["consecutive_sixes"] = 0
            state["current_turn_idx"] = (state["current_turn_idx"] + 1) % len(state["players"])
            state["total_turns"] += 1
            state["phase"] = "roll"
            state["dice_value"] = None
            state["legal_moves"] = []

        state["turn_seq"] += 1
        cache.set(_cache_key(match_token), state, timeout=_CACHE_TTL_SECONDS)

        return {
            "move": {
                "color": active["color"],
                "token_idx": token_idx,
                "dice": dice,
                "old_prog": old_prog,
                "new_prog": new_prog,
                "captured": captured,
                "reached_home": reached_home,
                "bonus_roll": bonus_roll,
                "finished": finished,
            },
            "state": state,
        }
