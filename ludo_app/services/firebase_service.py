"""
Firebase Authentication & Firestore persistence service with automatic
local JSON fallback when Firebase credentials are not configured yet.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from django.conf import settings

logger = logging.getLogger(__name__)

_INIT_LOCK = threading.Lock()
_LOCAL_LOCK = threading.Lock()
_FIREBASE_INITIALIZED = False
_FIREBASE_ERROR: str | None = None
_FIRESTORE_CLIENT = None


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _default_stats() -> dict[str, Any]:
    return {
        "games_played": 0,
        "wins": 0,
        "losses": 0,
        "captures": 0,
        "tokens_finished": 0,
        "sixes_rolled": 0,
        "rating": 1000,
        "current_streak": 0,
        "best_streak": 0,
        "total_points": 0,
    }


def _seed_local_data() -> dict[str, Any]:
    """Provide realistic initial leaderboard & match samples for first-time boot."""
    now = _utc_now_iso()
    users = {
        "seed-aria": {
            "uid": "seed-aria",
            "email": "aria.vance@ludoroyal.demo",
            "display_name": "Aria Vance",
            "avatar_url": "https://api.dicebear.com/9.x/avataaars/svg?seed=AriaVance&backgroundColor=b6e3f4",
            "favorite_color": "red",
            "bio": "Aggressive opener & safe-star strategist.",
            "provider": "google",
            "stats": {
                "games_played": 28,
                "wins": 19,
                "losses": 9,
                "captures": 46,
                "tokens_finished": 94,
                "sixes_rolled": 112,
                "rating": 1485,
                "current_streak": 4,
                "best_streak": 6,
                "total_points": 2410,
            },
            "created_at": now,
            "updated_at": now,
            "last_login": now,
        },
        "seed-leo": {
            "uid": "seed-leo",
            "email": "leo.chen@ludoroyal.demo",
            "display_name": "DiceKing Leo",
            "avatar_url": "https://api.dicebear.com/9.x/avataaars/svg?seed=DiceKingLeo&backgroundColor=c0aede",
            "favorite_color": "green",
            "bio": "Always chasing the triple-six sprint.",
            "provider": "google",
            "stats": {
                "games_played": 24,
                "wins": 15,
                "losses": 9,
                "captures": 39,
                "tokens_finished": 79,
                "sixes_rolled": 98,
                "rating": 1390,
                "current_streak": 2,
                "best_streak": 5,
                "total_points": 1980,
            },
            "created_at": now,
            "updated_at": now,
            "last_login": now,
        },
        "seed-maya": {
            "uid": "seed-maya",
            "email": "maya.patel@ludoroyal.demo",
            "display_name": "Queen Maya",
            "avatar_url": "https://api.dicebear.com/9.x/avataaars/svg?seed=QueenMaya&backgroundColor=ffd5dc",
            "favorite_color": "yellow",
            "bio": "Home-stretch defender & precision finisher.",
            "provider": "google",
            "stats": {
                "games_played": 19,
                "wins": 11,
                "losses": 8,
                "captures": 27,
                "tokens_finished": 61,
                "sixes_rolled": 74,
                "rating": 1275,
                "current_streak": 0,
                "best_streak": 4,
                "total_points": 1520,
            },
            "created_at": now,
            "updated_at": now,
            "last_login": now,
        },
        "seed-zane": {
            "uid": "seed-zane",
            "email": "zane.mercer@ludoroyal.demo",
            "display_name": "Tactician Zane",
            "avatar_url": "https://api.dicebear.com/9.x/avataaars/svg?seed=TacticianZane&backgroundColor=d1d4f9",
            "favorite_color": "blue",
            "bio": "Calculated captures only.",
            "provider": "google",
            "stats": {
                "games_played": 15,
                "wins": 7,
                "losses": 8,
                "captures": 22,
                "tokens_finished": 44,
                "sixes_rolled": 53,
                "rating": 1150,
                "current_streak": 1,
                "best_streak": 3,
                "total_points": 1090,
            },
            "created_at": now,
            "updated_at": now,
            "last_login": now,
        },
    }

    matches = [
        {
            "match_id": "seed-match-001",
            "mode": "vs_ai",
            "player_count": 4,
            "owner_uid": "seed-aria",
            "winner_color": "red",
            "winner_name": "Aria Vance",
            "winner_uid": "seed-aria",
            "duration_seconds": 412,
            "total_turns": 68,
            "created_at": now,
            "players": [
                {"slot": 0, "color": "red", "name": "Aria Vance", "is_bot": False, "uid": "seed-aria", "finished_tokens": 4, "captures": 3, "sixes": 7, "is_winner": True},
                {"slot": 1, "color": "green", "name": "Emerald Bot", "is_bot": True, "uid": None, "finished_tokens": 3, "captures": 1, "sixes": 5, "is_winner": False},
                {"slot": 2, "color": "yellow", "name": "Solar Bot", "is_bot": True, "uid": None, "finished_tokens": 2, "captures": 2, "sixes": 4, "is_winner": False},
                {"slot": 3, "color": "blue", "name": "Cobalt Bot", "is_bot": True, "uid": None, "finished_tokens": 1, "captures": 0, "sixes": 3, "is_winner": False},
            ],
        },
        {
            "match_id": "seed-match-002",
            "mode": "pass_and_play",
            "player_count": 2,
            "owner_uid": "seed-leo",
            "winner_color": "green",
            "winner_name": "DiceKing Leo",
            "winner_uid": "seed-leo",
            "duration_seconds": 286,
            "total_turns": 49,
            "created_at": now,
            "players": [
                {"slot": 0, "color": "green", "name": "DiceKing Leo", "is_bot": False, "uid": "seed-leo", "finished_tokens": 4, "captures": 2, "sixes": 6, "is_winner": True},
                {"slot": 2, "color": "blue", "name": "Queen Maya", "is_bot": False, "uid": "seed-maya", "finished_tokens": 3, "captures": 2, "sixes": 4, "is_winner": False},
            ],
        },
    ]
    return {"users": users, "matches": matches}


def _local_store_path() -> Path:
    data_dir = Path(getattr(settings, "LOCAL_DATA_DIR", Path(settings.BASE_DIR) / "data"))
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir / "firestore_local.json"


def _read_local_store() -> dict[str, Any]:
    path = _local_store_path()
    with _LOCAL_LOCK:
        if not path.exists():
            seeded = _seed_local_data()
            path.write_text(json.dumps(seeded, indent=2), encoding="utf-8")
            return seeded
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            seeded = _seed_local_data()
            path.write_text(json.dumps(seeded, indent=2), encoding="utf-8")
            return seeded


def _write_local_store(data: dict[str, Any]) -> None:
    path = _local_store_path()
    with _LOCAL_LOCK:
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _ensure_firebase():
    """Initialize Firebase Admin SDK & Firestore client if credentials are configured."""
    global _FIREBASE_INITIALIZED, _FIREBASE_ERROR, _FIRESTORE_CLIENT

    if _FIREBASE_INITIALIZED:
        return _FIRESTORE_CLIENT

    with _INIT_LOCK:
        if _FIREBASE_INITIALIZED:
            return _FIRESTORE_CLIENT

        cred_json = (getattr(settings, "FIREBASE_SERVICE_ACCOUNT_JSON", "") or "").strip()
        cred_path = (getattr(settings, "FIREBASE_CREDENTIALS_PATH", "") or "").strip()

        if not cred_json and not cred_path:
            _FIREBASE_ERROR = "Firebase Admin credentials not configured (using local Firestore mirror)."
            _FIREBASE_INITIALIZED = True
            return None

        try:
            import firebase_admin
            from firebase_admin import credentials, firestore

            if not firebase_admin._apps:
                if cred_json:
                    cred_dict = json.loads(cred_json)
                    cred = credentials.Certificate(cred_dict)
                else:
                    resolved = Path(cred_path)
                    if not resolved.is_absolute():
                        resolved = Path(settings.BASE_DIR) / cred_path
                    if not resolved.exists():
                        _FIREBASE_ERROR = f"Credential file not found at {resolved}"
                        _FIREBASE_INITIALIZED = True
                        return None
                    cred = credentials.Certificate(str(resolved))
                firebase_admin.initialize_app(cred)

            _FIRESTORE_CLIENT = firestore.client()
            _FIREBASE_ERROR = None
        except Exception as exc:
            logger.warning("Firebase Admin initialization failed, falling back to local store: %s", exc)
            _FIREBASE_ERROR = str(exc)
            _FIRESTORE_CLIENT = None
        finally:
            _FIREBASE_INITIALIZED = True

        return _FIRESTORE_CLIENT


def get_firestore_client():
    """Return the active Firestore client or None when running in local mirror mode."""
    return _ensure_firebase()


def get_storage_status() -> dict[str, Any]:
    """Return status metadata for the UI & diagnostics."""
    db = _ensure_firebase()
    web_cfg = getattr(settings, "FIREBASE_WEB_CONFIG", {})
    web_ready = bool(web_cfg.get("apiKey") and web_cfg.get("projectId"))
    return {
        "firestore_connected": db is not None,
        "google_auth_web_ready": web_ready,
        "mode": "firebase_firestore" if db is not None else "local_mirror",
        "mode_label": "Firebase Firestore Live" if db is not None else "Local Firestore Mirror",
        "message": (
            "Connected to Cloud Firestore & Firebase Auth."
            if db is not None
            else (_FIREBASE_ERROR or "Running in instant local mirror mode until Firebase keys are added to .env.")
        ),
    }


def sync_player_economy_to_firestore(
    user_uid: str,
    coins: int,
    equipped_skin_slug: str,
    owned_skin_slugs: list[str],
    transactions: list[dict[str, Any]] | None = None,
) -> bool:
    """Mirror player coins, owned dice skins, and transactions to Cloud Firestore when connected."""
    db = _ensure_firebase()
    if db is None or not user_uid:
        return False

    now = _utc_now_iso()
    db.collection("player_economy").document(user_uid).set(
        {
            "user_uid": user_uid,
            "coins": int(coins),
            "equipped_skin_slug": equipped_skin_slug,
            "owned_skin_slugs": list(owned_skin_slugs),
            "updated_at": now,
        },
        merge=True,
    )
    if transactions:
        for tx in transactions:
            tx_id = tx.get("id")
            if tx_id is None:
                continue
            doc_id = f"{user_uid}_{tx_id}"
            db.collection("coin_transactions").document(doc_id).set(
                {
                    "user_uid": user_uid,
                    "tx_id": int(tx_id),
                    "amount": int(tx.get("amount", 0)),
                    "balance_after": int(tx.get("balance_after", 0)),
                    "tx_type": tx.get("tx_type", ""),
                    "description": tx.get("description", ""),
                    "created_at": tx.get("created_at", now),
                },
                merge=True,
            )
    return True


def sync_local_data_to_firestore() -> dict[str, Any]:
    """Push local mirror data (users, matches, invites) and SQLite economy to Cloud Firestore."""
    db = _ensure_firebase()
    if db is None:
        return {
            "ok": False,
            "error": _FIREBASE_ERROR or "Firebase credentials are not configured.",
            "users": 0,
            "matches": 0,
            "invites": 0,
            "economies": 0,
        }

    store = _read_local_store()
    users = store.get("users", {})
    matches = store.get("matches", [])
    invites = store.get("invites", {})

    for uid, profile in users.items():
        db.collection("users").document(uid).set(profile, merge=True)
    for m in matches:
        mid = m.get("match_id")
        if mid:
            db.collection("matches").document(mid).set(m, merge=True)
    for inv_id, inv in invites.items():
        db.collection("invites").document(inv_id).set(inv, merge=True)

    from ludo_app.models import OwnedDiceSkin, PlayerEconomy

    econ_count = 0
    for pe in PlayerEconomy.objects.select_related("equipped_skin").all():
        owned_slugs = list(
            OwnedDiceSkin.objects.filter(player=pe).values_list("skin__slug", flat=True)
        )
        tx_rows = [
            {
                "id": tx.id,
                "amount": tx.amount,
                "balance_after": tx.balance_after,
                "tx_type": tx.tx_type,
                "description": tx.description,
                "created_at": tx.created_at.isoformat(),
            }
            for tx in pe.transactions.all()[:50]
        ]
        sync_player_economy_to_firestore(
            user_uid=pe.user_uid,
            coins=pe.coins,
            equipped_skin_slug=pe.equipped_skin.slug if pe.equipped_skin else "classic-ivory",
            owned_skin_slugs=owned_slugs,
            transactions=tx_rows,
        )
        econ_count += 1

    return {
        "ok": True,
        "users": len(users),
        "matches": len(matches),
        "invites": len(invites),
        "economies": econ_count,
    }


def verify_id_token(id_token: str) -> dict[str, Any]:
    """
    Verify a Firebase ID token (preferred) or Google OAuth ID token.
    Raises ValueError if invalid.
    """
    db = _ensure_firebase()
    if db is not None:
        from firebase_admin import auth as fb_auth

        decoded = fb_auth.verify_id_token(id_token)
        return {
            "uid": decoded["uid"],
            "email": decoded.get("email", ""),
            "display_name": decoded.get("name") or decoded.get("email", "Player").split("@")[0],
            "avatar_url": decoded.get("picture") or "",
            "provider": "google",
        }

    google_client_id = getattr(settings, "GOOGLE_CLIENT_ID", "")
    if google_client_id:
        from google.auth.transport import requests as google_requests
        from google.oauth2 import id_token as google_id_token

        decoded = google_id_token.verify_oauth2_token(
            id_token, google_requests.Request(), google_client_id
        )
        return {
            "uid": f"google-{decoded['sub']}",
            "email": decoded.get("email", ""),
            "display_name": decoded.get("name") or "Google Player",
            "avatar_url": decoded.get("picture") or "",
            "provider": "google",
        }

    raise ValueError("Firebase Admin SDK / Google Client ID is not configured on the server.")


def upsert_user_profile(user_payload: dict[str, Any]) -> dict[str, Any]:
    """Create or update a user profile on login/registration and return the full record."""
    uid = user_payload["uid"]
    now = _utc_now_iso()
    db = _ensure_firebase()

    default_avatar = (
        user_payload.get("avatar_url")
        or f"https://api.dicebear.com/9.x/avataaars/svg?seed={uid}&backgroundColor=b6e3f4"
    )

    if db is not None:
        doc_ref = db.collection("users").document(uid)
        snap = doc_ref.get()
        if snap.exists:
            existing = snap.to_dict() or {}
            stats = {**_default_stats(), **(existing.get("stats") or {})}
            updated = {
                **existing,
                "email": user_payload.get("email") or existing.get("email", ""),
                "display_name": existing.get("display_name") or user_payload.get("display_name", "Player"),
                "avatar_url": existing.get("avatar_url") or default_avatar,
                "provider": user_payload.get("provider") or existing.get("provider", "google"),
                "password_hash": existing.get("password_hash") or user_payload.get("password_hash", ""),
                "stats": stats,
                "last_login": now,
                "updated_at": now,
            }
            doc_ref.set(updated, merge=True)
            return updated

        new_doc = {
            "uid": uid,
            "email": user_payload.get("email", ""),
            "display_name": user_payload.get("display_name", "Player"),
            "avatar_url": default_avatar,
            "favorite_color": user_payload.get("favorite_color", "red"),
            "bio": user_payload.get("bio", "Ready to roll sixes in Ludo Royal Arena!"),
            "provider": user_payload.get("provider", "google"),
            "password_hash": user_payload.get("password_hash", ""),
            "stats": _default_stats(),
            "created_at": now,
            "updated_at": now,
            "last_login": now,
        }
        doc_ref.set(new_doc)
        return new_doc

    store = _read_local_store()
    users = store.setdefault("users", {})
    if uid in users:
        existing = users[uid]
        stats = {**_default_stats(), **(existing.get("stats") or {})}
        existing.update(
            {
                "email": user_payload.get("email") or existing.get("email", ""),
                "display_name": existing.get("display_name") or user_payload.get("display_name", "Player"),
                "avatar_url": existing.get("avatar_url") or default_avatar,
                "provider": user_payload.get("provider") or existing.get("provider", "google"),
                "password_hash": existing.get("password_hash") or user_payload.get("password_hash", ""),
                "stats": stats,
                "last_login": now,
                "updated_at": now,
            }
        )
        _write_local_store(store)
        return existing

    new_doc = {
        "uid": uid,
        "email": user_payload.get("email", ""),
        "display_name": user_payload.get("display_name", "Player"),
        "avatar_url": default_avatar,
        "favorite_color": user_payload.get("favorite_color", "red"),
        "bio": user_payload.get("bio", "Ready to roll sixes in Ludo Royal Arena!"),
        "provider": user_payload.get("provider", "google"),
        "password_hash": user_payload.get("password_hash", ""),
        "stats": _default_stats(),
        "created_at": now,
        "updated_at": now,
        "last_login": now,
    }
    users[uid] = new_doc
    _write_local_store(store)
    return new_doc


def get_user_profile(uid: str) -> dict[str, Any] | None:
    if not uid:
        return None
    db = _ensure_firebase()
    if db is not None:
        snap = db.collection("users").document(uid).get()
        if not snap.exists:
            return None
        data = snap.to_dict() or {}
        data["stats"] = {**_default_stats(), **(data.get("stats") or {})}
        return data

    store = _read_local_store()
    user = store.get("users", {}).get(uid)
    if user:
        user["stats"] = {**_default_stats(), **(user.get("stats") or {})}
    return user


def update_user_preferences(uid: str, updates: dict[str, Any]) -> dict[str, Any] | None:
    allowed = {}
    if "display_name" in updates and str(updates["display_name"]).strip():
        allowed["display_name"] = str(updates["display_name"]).strip()[:40]
    if "favorite_color" in updates and updates["favorite_color"] in ("red", "green", "yellow", "blue"):
        allowed["favorite_color"] = updates["favorite_color"]
    if "bio" in updates:
        allowed["bio"] = str(updates["bio"]).strip()[:180]
    if "avatar_url" in updates and str(updates["avatar_url"]).strip():
        allowed["avatar_url"] = str(updates["avatar_url"]).strip()[:400]

    if not allowed:
        return get_user_profile(uid)

    allowed["updated_at"] = _utc_now_iso()
    db = _ensure_firebase()
    if db is not None:
        doc_ref = db.collection("users").document(uid)
        doc_ref.set(allowed, merge=True)
        return get_user_profile(uid)

    store = _read_local_store()
    user = store.get("users", {}).get(uid)
    if not user:
        return None
    user.update(allowed)
    _write_local_store(store)
    return user


def update_user_password(uid: str, password_hash: str) -> bool:
    """Update password_hash for an existing user without altering stats or economy."""
    now = _utc_now_iso()
    db = _ensure_firebase()
    if db is not None:
        doc_ref = db.collection("users").document(uid)
        snap = doc_ref.get()
        if not snap.exists:
            return False
        doc_ref.set({"password_hash": password_hash, "updated_at": now}, merge=True)
        return True

    store = _read_local_store()
    user = store.get("users", {}).get(uid)
    if not user:
        return False
    user["password_hash"] = password_hash
    user["updated_at"] = now
    _write_local_store(store)
    return True


def record_match_and_update_stats(match_record: dict[str, Any], active_uid: str | None) -> dict[str, Any]:
    """Persist a finished match and update participating user statistics."""
    match_id = match_record.get("match_id") or f"match-{uuid.uuid4().hex[:10]}"
    now = _utc_now_iso()
    match_doc = {
        **match_record,
        "match_id": match_id,
        "created_at": match_record.get("created_at") or now,
    }

    db = _ensure_firebase()
    if db is not None:
        db.collection("matches").document(match_id).set(match_doc)
        for p in match_doc.get("players", []):
            p_uid = p.get("uid")
            if not p_uid or p.get("is_bot"):
                continue
            _apply_player_match_stats_firestore(db, p_uid, p, match_doc)
        updated_user = get_user_profile(active_uid) if active_uid else None
        return {"match": match_doc, "user": updated_user}

    store = _read_local_store()
    matches = store.setdefault("matches", [])
    matches.insert(0, match_doc)
    store["matches"] = matches[:200]

    users = store.setdefault("users", {})
    for p in match_doc.get("players", []):
        p_uid = p.get("uid")
        if not p_uid or p.get("is_bot") or p_uid not in users:
            continue
        _apply_player_match_stats_dict(users[p_uid], p)

    _write_local_store(store)
    updated_user = get_user_profile(active_uid) if active_uid else None
    return {"match": match_doc, "user": updated_user}


def _apply_player_match_stats_dict(user_doc: dict[str, Any], player_entry: dict[str, Any]) -> None:
    stats = {**_default_stats(), **(user_doc.get("stats") or {})}
    is_winner = bool(player_entry.get("is_winner"))
    captures = max(0, int(player_entry.get("captures", 0)))
    finished = max(0, int(player_entry.get("finished_tokens", 0)))
    sixes = max(0, int(player_entry.get("sixes", 0)))

    stats["games_played"] += 1
    if is_winner:
        stats["wins"] += 1
        stats["current_streak"] += 1
        stats["best_streak"] = max(stats["best_streak"], stats["current_streak"])
        rating_delta = 35 + captures * 4 + finished * 2
        points_earned = 120 + captures * 20 + finished * 15
    else:
        stats["losses"] += 1
        stats["current_streak"] = 0
        rating_delta = max(-20, -15 + captures * 3 + finished * 2)
        points_earned = 25 + captures * 15 + finished * 10

    stats["captures"] += captures
    stats["tokens_finished"] += finished
    stats["sixes_rolled"] += sixes
    stats["rating"] = max(600, stats["rating"] + rating_delta)
    stats["total_points"] += points_earned
    user_doc["stats"] = stats
    user_doc["updated_at"] = _utc_now_iso()


def _apply_player_match_stats_firestore(db, uid: str, player_entry: dict[str, Any], match_doc: dict[str, Any]) -> None:
    doc_ref = db.collection("users").document(uid)
    snap = doc_ref.get()
    if not snap.exists:
        return
    user_doc = snap.to_dict() or {}
    _apply_player_match_stats_dict(user_doc, player_entry)
    doc_ref.set({"stats": user_doc["stats"], "updated_at": user_doc["updated_at"]}, merge=True)


def get_leaderboard(limit: int = 25) -> list[dict[str, Any]]:
    db = _ensure_firebase()
    users: list[dict[str, Any]] = []

    if db is not None:
        docs = db.collection("users").stream()
        for doc in docs:
            data = doc.to_dict() or {}
            data["stats"] = {**_default_stats(), **(data.get("stats") or {})}
            users.append(data)
    else:
        store = _read_local_store()
        for data in store.get("users", {}).values():
            copy = dict(data)
            copy["stats"] = {**_default_stats(), **(copy.get("stats") or {})}
            users.append(copy)

    users.sort(
        key=lambda u: (
            u["stats"].get("rating", 1000),
            u["stats"].get("wins", 0),
            u["stats"].get("total_points", 0),
        ),
        reverse=True,
    )

    ranked = []
    for idx, user in enumerate(users[:limit], start=1):
        stats = user["stats"]
        games = stats.get("games_played", 0)
        wins = stats.get("wins", 0)
        win_rate = round((wins / games) * 100, 1) if games > 0 else 0.0
        ranked.append(
            {
                "rank": idx,
                "uid": user.get("uid"),
                "display_name": user.get("display_name", "Player"),
                "avatar_url": user.get("avatar_url", ""),
                "favorite_color": user.get("favorite_color", "red"),
                "rating": stats.get("rating", 1000),
                "wins": wins,
                "games_played": games,
                "win_rate": win_rate,
                "captures": stats.get("captures", 0),
                "best_streak": stats.get("best_streak", 0),
                "total_points": stats.get("total_points", 0),
            }
        )
    return ranked


def get_match_history(uid: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
    db = _ensure_firebase()
    matches: list[dict[str, Any]] = []

    if db is not None:
        query = db.collection("matches").order_by("created_at", direction="DESCENDING").limit(limit * 2)
        for doc in query.stream():
            matches.append(doc.to_dict() or {})
    else:
        store = _read_local_store()
        matches = list(store.get("matches", []))

    if uid:
        filtered = [
            m
            for m in matches
            if m.get("owner_uid") == uid
            or m.get("winner_uid") == uid
            or any(p.get("uid") == uid for p in m.get("players", []))
        ]
        # If user has no personal matches yet, show global recent matches separately via caller if needed
        return filtered[:limit]

    return matches[:limit]


def list_registered_users(exclude_uid: str | None = None, search: str = "") -> list[dict[str, Any]]:
    """Return registered players available for match invitations."""
    db = _ensure_firebase()
    users: list[dict[str, Any]] = []

    if db is not None:
        for doc in db.collection("users").stream():
            data = doc.to_dict() or {}
            users.append(data)
    else:
        store = _read_local_store()
        users = list(store.get("users", {}).values())

    q = (search or "").strip().lower()
    results = []
    for u in users:
        uid = u.get("uid")
        if exclude_uid and uid == exclude_uid:
            continue
        name = u.get("display_name", "Player")
        email = u.get("email", "")
        if q and q not in name.lower() and q not in email.lower():
            continue
        stats = {**_default_stats(), **(u.get("stats") or {})}
        results.append(
            {
                "uid": uid,
                "display_name": name,
                "email": email,
                "avatar_url": u.get("avatar_url", ""),
                "favorite_color": u.get("favorite_color", "red"),
                "rating": stats.get("rating", 1000),
                "wins": stats.get("wins", 0),
                "games_played": stats.get("games_played", 0),
            }
        )

    results.sort(key=lambda r: (r["rating"], r["wins"]), reverse=True)
    return results


def create_invite(
    from_user: dict[str, Any],
    to_uid: str,
    speed_mode: str = "medium",
    player_count: int = 2,
) -> dict[str, Any]:
    """Create a Ludo match invitation from one registered user to another."""
    if speed_mode not in ("easy", "medium", "fast"):
        speed_mode = "medium"
    player_count = max(2, min(4, int(player_count)))

    target_user = get_user_profile(to_uid)
    if not target_user:
        raise ValueError("Invited player was not found.")
    if target_user["uid"] == from_user["uid"]:
        raise ValueError("You cannot invite yourself.")

    invite_id = f"inv-{uuid.uuid4().hex[:8]}"
    now = _utc_now_iso()
    invite_doc = {
        "invite_id": invite_id,
        "from_uid": from_user["uid"],
        "from_name": from_user.get("display_name", "Player"),
        "from_avatar": from_user.get("avatar_url", ""),
        "from_color": from_user.get("favorite_color", "red"),
        "to_uid": target_user["uid"],
        "to_name": target_user.get("display_name", "Player"),
        "to_avatar": target_user.get("avatar_url", ""),
        "to_color": target_user.get("favorite_color", "green"),
        "speed_mode": speed_mode,
        "player_count": player_count,
        "status": "pending",
        "created_at": now,
        "updated_at": now,
    }

    db = _ensure_firebase()
    if db is not None:
        db.collection("invites").document(invite_id).set(invite_doc)
        return invite_doc

    store = _read_local_store()
    invites = store.setdefault("invites", [])
    invites.insert(0, invite_doc)
    store["invites"] = invites[:150]
    _write_local_store(store)
    return invite_doc


def get_invite(invite_id: str) -> dict[str, Any] | None:
    if not invite_id:
        return None
    db = _ensure_firebase()
    if db is not None:
        snap = db.collection("invites").document(invite_id).get()
        return snap.to_dict() if snap.exists else None

    store = _read_local_store()
    for inv in store.get("invites", []):
        if inv.get("invite_id") == invite_id:
            return inv
    return None


def list_invites_for_user(uid: str) -> dict[str, list[dict[str, Any]]]:
    if not uid:
        return {"incoming": [], "outgoing": []}

    db = _ensure_firebase()
    all_invites: list[dict[str, Any]] = []
    if db is not None:
        for doc in db.collection("invites").order_by("created_at", direction="DESCENDING").limit(60).stream():
            all_invites.append(doc.to_dict() or {})
    else:
        store = _read_local_store()
        all_invites = list(store.get("invites", []))

    incoming = [inv for inv in all_invites if inv.get("to_uid") == uid and inv.get("status") in ("pending", "accepted")]
    outgoing = [inv for inv in all_invites if inv.get("from_uid") == uid and inv.get("status") in ("pending", "accepted", "declined")]
    return {"incoming": incoming[:15], "outgoing": outgoing[:15]}


def respond_to_invite(invite_id: str, uid: str, action: str) -> dict[str, Any]:
    if action not in ("accept", "decline", "cancel"):
        raise ValueError("Invalid invite action.")

    now = _utc_now_iso()
    db = _ensure_firebase()
    if db is not None:
        ref = db.collection("invites").document(invite_id)
        snap = ref.get()
        if not snap.exists:
            raise ValueError("Invite not found.")
        inv = snap.to_dict() or {}
        _validate_invite_actor(inv, uid, action)
        new_status = {"accept": "accepted", "decline": "declined", "cancel": "cancelled"}[action]
        inv["status"] = new_status
        inv["updated_at"] = now
        ref.set({"status": new_status, "updated_at": now}, merge=True)
        return inv

    store = _read_local_store()
    invites = store.get("invites", [])
    for inv in invites:
        if inv.get("invite_id") == invite_id:
            _validate_invite_actor(inv, uid, action)
            inv["status"] = {"accept": "accepted", "decline": "declined", "cancel": "cancelled"}[action]
            inv["updated_at"] = now
            _write_local_store(store)
            return inv

    raise ValueError("Invite not found.")


def _validate_invite_actor(inv: dict[str, Any], uid: str, action: str) -> None:
    if action in ("accept", "decline") and inv.get("to_uid") != uid:
        raise ValueError("Only the invited player can accept or decline.")
    if action == "cancel" and inv.get("from_uid") != uid:
        raise ValueError("Only the sender can cancel this invite.")
