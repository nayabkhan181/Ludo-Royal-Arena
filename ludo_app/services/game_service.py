"""
Game-level helpers for dashboard metrics, match formatting, and validation.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


VALID_COLORS = ("red", "green", "yellow", "blue")
VALID_MODES = ("vs_ai", "pass_and_play", "friends", "custom")
VALID_SPEEDS = ("easy", "medium", "fast")


def compute_user_summary(user: dict[str, Any] | None, leaderboard: list[dict[str, Any]]) -> dict[str, Any]:
    if not user:
        return {
            "games_played": 0,
            "wins": 0,
            "losses": 0,
            "win_rate": 0.0,
            "captures": 0,
            "tokens_finished": 0,
            "sixes_rolled": 0,
            "rating": 1000,
            "current_streak": 0,
            "best_streak": 0,
            "total_points": 0,
            "xp": 0,
            "xp_progress": 0,
            "xp_target": 100,
            "level": 1,
            "achievements": [],
            "achievements_unlocked": 0,
            "achievements_total": 4,
            "rank": None,
            "tier": "Bronze Contender",
        }

    stats = user.get("stats", {})
    games = int(stats.get("games_played", 0))
    wins = int(stats.get("wins", 0))
    captures = int(stats.get("captures", 0))
    tokens_finished = int(stats.get("tokens_finished", 0))
    best_streak = int(stats.get("best_streak", 0))
    rating = int(stats.get("rating", 1000))
    win_rate = round((wins / games) * 100, 1) if games > 0 else 0.0

    xp = wins * 25 + games * 10 + captures * 5
    level = 1 + (xp // 100)
    xp_progress = xp % 100

    achievements = [
        {
            "title": "First Victory",
            "desc": "Win your first Arena match",
            "icon": "fa-trophy",
            "unlocked": wins >= 1,
        },
        {
            "title": "Sharp Striker",
            "desc": "Capture 5 opponent tokens",
            "icon": "fa-crosshairs",
            "unlocked": captures >= 5,
        },
        {
            "title": "Unstoppable Streak",
            "desc": "Reach a 3-match winning streak",
            "icon": "fa-fire",
            "unlocked": best_streak >= 3,
        },
        {
            "title": "Crown Finisher",
            "desc": "Guide 12 tokens to the home crown",
            "icon": "fa-crown",
            "unlocked": tokens_finished >= 12,
        },
    ]
    achievements_unlocked = sum(1 for a in achievements if a["unlocked"])

    rank = None
    for row in leaderboard:
        if row.get("uid") == user.get("uid"):
            rank = row.get("rank")
            break

    return {
        "games_played": games,
        "wins": wins,
        "losses": int(stats.get("losses", 0)),
        "win_rate": win_rate,
        "captures": captures,
        "tokens_finished": tokens_finished,
        "sixes_rolled": int(stats.get("sixes_rolled", 0)),
        "rating": rating,
        "current_streak": int(stats.get("current_streak", 0)),
        "best_streak": best_streak,
        "total_points": int(stats.get("total_points", 0)),
        "xp": xp,
        "xp_progress": xp_progress,
        "xp_target": 100,
        "level": level,
        "achievements": achievements,
        "achievements_unlocked": achievements_unlocked,
        "achievements_total": len(achievements),
        "rank": rank,
        "tier": _rating_tier(rating),
    }


def _rating_tier(rating: int) -> str:
    if rating >= 1600:
        return "Royal Grandmaster"
    if rating >= 1400:
        return "Diamond Tactician"
    if rating >= 1250:
        return "Gold Strategist"
    if rating >= 1100:
        return "Silver Challenger"
    return "Bronze Contender"


def validate_match_payload(payload: dict[str, Any], session_user: dict[str, Any] | None) -> dict[str, Any]:
    mode = payload.get("mode", "vs_ai")
    if mode not in VALID_MODES:
        mode = "vs_ai"

    speed_mode = payload.get("speed_mode", "medium")
    if speed_mode not in VALID_SPEEDS:
        speed_mode = "medium"

    winner_color = payload.get("winner_color")
    if winner_color not in VALID_COLORS:
        raise ValueError("Invalid winner_color.")

    players_in = payload.get("players")
    if not isinstance(players_in, list) or len(players_in) < 2 or len(players_in) > 4:
        raise ValueError("Match must include between 2 and 4 players.")

    cleaned_players = []
    winner_name = payload.get("winner_name", "Winner")
    winner_uid = payload.get("winner_uid")

    for p in players_in:
        color = p.get("color")
        if color not in VALID_COLORS:
            raise ValueError(f"Invalid player color: {color}")
        is_bot = bool(p.get("is_bot", False))
        p_uid = p.get("uid")
        if not is_bot and not p_uid and session_user and p.get("is_primary_user"):
            p_uid = session_user.get("uid")
        is_winner = color == winner_color
        name = str(p.get("name") or color.title())[:36]
        if is_winner:
            winner_name = name
            winner_uid = p_uid

        cleaned_players.append(
            {
                "slot": int(p.get("slot", 0)),
                "color": color,
                "name": name,
                "is_bot": is_bot,
                "uid": p_uid,
                "avatar_url": str(p.get("avatar_url") or "")[:400],
                "finished_tokens": max(0, min(4, int(p.get("finished_tokens", 0)))),
                "captures": max(0, int(p.get("captures", 0))),
                "sixes": max(0, int(p.get("sixes", 0))),
                "is_winner": is_winner,
            }
        )

    return {
        "mode": mode,
        "speed_mode": speed_mode,
        "player_count": len(cleaned_players),
        "owner_uid": session_user.get("uid") if session_user else None,
        "winner_color": winner_color,
        "winner_name": winner_name,
        "winner_uid": winner_uid,
        "duration_seconds": max(1, int(payload.get("duration_seconds", 60))),
        "total_turns": max(1, int(payload.get("total_turns", 1))),
        "players": cleaned_players,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


def format_duration(seconds: int) -> str:
    mins, secs = divmod(max(0, int(seconds)), 60)
    return f"{mins}m {secs:02d}s"
