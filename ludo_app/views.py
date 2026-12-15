"""Views and JSON API endpoints for Ludo Royal Arena."""
from __future__ import annotations

from functools import wraps
import json
import re
from typing import Any
from urllib.parse import urlencode

from django.contrib.auth import get_user_model, login as auth_login, logout as auth_logout
from django.contrib.auth.hashers import check_password, make_password
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from ludo_app.services.economy_service import (
    MATCH_COIN_REWARDS,
    award_match_coins,
    buy_dice_skin,
    equip_dice_skin,
    get_economy_map_for_uids,
    get_player_economy_snapshot,
    get_player_transactions,
    get_shop_catalog_for_user,
    record_offline_sync_match,
)

from ludo_app.services.firebase_service import (
    create_invite,
    get_invite,
    get_leaderboard,
    get_match_history,
    get_storage_status,
    get_user_profile,
    list_invites_for_user,
    list_registered_users,
    record_match_and_update_stats,
    respond_to_invite,
    update_user_password,
    update_user_preferences,
    upsert_user_profile,
    verify_id_token,
)
from ludo_app.services.game_service import (
    compute_user_summary,
    format_duration,
    validate_match_payload,
)
from ludo_app.services.ludo_rules import (
    create_server_match,
    get_server_match,
    server_move_token,
    server_roll_dice,
)


def _get_session_user(request) -> dict[str, Any] | None:
    uid = request.session.get("user_uid")
    if not uid:
        return None
    return get_user_profile(uid)


def _login_session_user(request, user: dict[str, Any]) -> None:
    """Authenticate both Django's session/auth user and Ludo player uid."""
    User = get_user_model()
    django_user, _ = User.objects.get_or_create(
        username=user["uid"][:150],
        defaults={"email": user.get("email", "")[:254]},
    )
    auth_login(request, django_user, backend="django.contrib.auth.backends.ModelBackend")
    request.session["user_uid"] = user["uid"]


def _logout_session_user(request) -> None:
    """Securely clear the authenticated session without touching saved user data."""
    request.session.pop("user_uid", None)
    auth_logout(request)


def _safe_next_url(request, candidate: str | None = None) -> str:
    target = (candidate or request.GET.get("next") or "").strip()
    if target and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}):
        return target
    return reverse("ludo_app:dashboard")


def _require_authenticated_page(view_func):
    """Redirect unauthenticated users to the login page while preserving ?next=."""

    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not _get_session_user(request):
            login_url = reverse("ludo_app:login")
            query = urlencode({"next": request.get_full_path()})
            return redirect(f"{login_url}?{query}")
        return view_func(request, *args, **kwargs)

    return _wrapped


def _find_user_by_email(email: str) -> dict[str, Any] | None:
    normalized = email.strip().lower()
    if not normalized:
        return None
    uid_slug = re.sub(r"[^a-z0-9]+", "-", normalized.split("@")[0]).strip("-") or "player"
    for candidate_uid in (f"demo-{uid_slug}", f"google-{uid_slug}"):
        profile = get_user_profile(candidate_uid)
        if profile and (profile.get("email") or "").strip().lower() == normalized:
            return profile
    for u in list_registered_users():
        if (u.get("email") or "").strip().lower() == normalized:
            return get_user_profile(u["uid"])
    return None


def _public_user(user: dict[str, Any] | None) -> dict[str, Any] | None:
    if not user:
        return None
    return {k: v for k, v in user.items() if k != "password_hash"}


def _parse_json_body(request) -> dict[str, Any]:
    try:
        return json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        return {}


def _enrich_matches(matches: list[dict[str, Any]]) -> list[dict[str, Any]]:
    enriched = []
    for m in matches:
        copy = dict(m)
        copy["duration_formatted"] = format_duration(m.get("duration_seconds", 0))
        copy["created_display"] = str(m.get("created_at", ""))[:16].replace("T", " ")
        enriched.append(copy)
    return enriched


@require_GET
def login_view(request):
    user = _get_session_user(request)
    if user:
        return redirect(_safe_next_url(request))
    return render(
        request,
        "ludo_app/index.html",
        {
            "active_nav": "login",
            "hide_navbar": True,
            "next_url": request.GET.get("next", ""),
        },
    )


@require_http_methods(["GET", "POST"])
def logout_view(request):
    _logout_session_user(request)
    return redirect(reverse("ludo_app:login"))


@require_GET
def dashboard_view(request):
    user = _get_session_user(request)
    if not user:
        return render(
            request,
            "ludo_app/index.html",
            {
                "active_nav": "login",
                "hide_navbar": True,
                "next_url": request.GET.get("next", ""),
            },
        )
    leaderboard = get_leaderboard(limit=10)
    summary = compute_user_summary(user, leaderboard)
    recent_matches = _enrich_matches(
        get_match_history(uid=user["uid"] if user else None, limit=5)
    )
    if user and not recent_matches:
        recent_matches = _enrich_matches(get_match_history(limit=5))

    registered_users = list_registered_users(exclude_uid=user["uid"] if user else None)
    invites = list_invites_for_user(user["uid"]) if user else {"incoming": [], "outgoing": []}

    return render(
        request,
        "ludo_app/index.html",
        {
            "active_nav": "dashboard",
            "hide_navbar": user is None,
            "summary": summary,
            "top_leaderboard": leaderboard[:5],
            "recent_matches": recent_matches,
            "registered_users": registered_users,
            "invites": invites,
        },
    )


@require_GET
@_require_authenticated_page
def play_view(request):
    user = _get_session_user(request)
    invite_id = (request.GET.get("invite") or "").strip()
    invite = get_invite(invite_id) if invite_id else None

    mode = request.GET.get("mode", "friends" if invite else "vs_ai")
    if mode not in ("vs_ai", "pass_and_play", "friends", "custom"):
        mode = "vs_ai"

    try:
        player_count = int(
            request.GET.get("players") or (invite.get("player_count") if invite else 4)
        )
    except ValueError:
        player_count = 4
    player_count = max(2, min(4, player_count))

    preferred_color = request.GET.get("color") or (
        user.get("favorite_color") if user else "red"
    )
    if preferred_color not in ("red", "green", "yellow", "blue"):
        preferred_color = "red"

    speed_mode = request.GET.get("speed") or (invite.get("speed_mode") if invite else "")
    if speed_mode not in ("easy", "medium", "fast"):
        difficulty = request.GET.get("difficulty", "smart")
        speed_mode = "easy" if difficulty == "casual" else "medium"

    invited_participants = []
    lookup_uids = [user["uid"]] if user else []
    if invite:
        for p_uid in (invite.get("from_uid"), invite.get("to_uid")):
            if p_uid:
                lookup_uids.append(p_uid)

    economy_map = get_economy_map_for_uids(lookup_uids)
    user_economy = get_player_economy_snapshot(user["uid"] if user else None)

    if invite:
        from_econ = economy_map.get(invite.get("from_uid"), {})
        to_econ = economy_map.get(invite.get("to_uid"), {})
        invited_participants = [
            {
                "uid": invite.get("from_uid"),
                "displayName": invite.get("from_name"),
                "avatarUrl": invite.get("from_avatar"),
                "preferredColor": invite.get("from_color", "red"),
                "coins": from_econ.get("coins", 0),
                "diceSkin": from_econ.get("equipped_skin"),
            },
            {
                "uid": invite.get("to_uid"),
                "displayName": invite.get("to_name"),
                "avatarUrl": invite.get("to_avatar"),
                "preferredColor": invite.get("to_color", "green"),
                "coins": to_econ.get("coins", 0),
                "diceSkin": to_econ.get("equipped_skin"),
            },
        ]

    is_offline = request.GET.get("offline") == "1"
    shop_catalog = get_shop_catalog_for_user(user["uid"] if user else None)

    match_config = {
        "mode": mode,
        "speedMode": speed_mode,
        "playerCount": player_count,
        "preferredColor": preferred_color,
        "isOffline": is_offline,
        "inviteId": invite.get("invite_id") if invite else None,
        "invitedPlayers": invited_participants,
        "availableSkins": user_economy["owned_skins"],
        "allSkins": shop_catalog["catalog"],
        "user": {
            "uid": user["uid"],
            "displayName": user["display_name"],
            "avatarUrl": user["avatar_url"],
            "rating": user.get("stats", {}).get("rating", 1000),
            "coins": user_economy["coins"],
            "diceSkin": user_economy["equipped_skin"],
        }
        if user
        else None,
    }

    return render(
        request,
        "ludo_app/play.html",
        {
            "active_nav": "offline" if is_offline else "play",
            "match_config_json": json.dumps(match_config),
            "mode": mode,
            "speed_mode": speed_mode,
            "player_count": player_count,
            "preferred_color": preferred_color,
            "is_offline": is_offline,
            "invite": invite,
            "owned_skins": user_economy["owned_skins"],
        },
    )


@require_GET
@_require_authenticated_page
def leaderboard_view(request):
    user = _get_session_user(request)
    leaderboard = get_leaderboard(limit=50)
    summary = compute_user_summary(user, leaderboard)
    return render(
        request,
        "ludo_app/leaderboard.html",
        {
            "active_nav": "leaderboard",
            "leaderboard": leaderboard,
            "podium": leaderboard[:3],
            "summary": summary,
        },
    )


@require_GET
@_require_authenticated_page
def history_view(request):
    user = _get_session_user(request)
    personal_matches = (
        _enrich_matches(get_match_history(uid=user["uid"], limit=30)) if user else []
    )
    global_matches = _enrich_matches(get_match_history(limit=30))
    return render(
        request,
        "ludo_app/history.html",
        {
            "active_nav": "history",
            "personal_matches": personal_matches,
            "global_matches": global_matches,
        },
    )


@require_GET
@_require_authenticated_page
def profile_view(request):
    user = _get_session_user(request)
    leaderboard = get_leaderboard(limit=50)
    summary = compute_user_summary(user, leaderboard)
    personal_matches = (
        _enrich_matches(get_match_history(uid=user["uid"], limit=8)) if user else []
    )
    shop_data = get_shop_catalog_for_user(user["uid"] if user else None)
    transactions = get_player_transactions(user["uid"] if user else None, limit=25)
    avatar_seeds = ["RoyalAce", "LuckySix", "CrownKnight", "DiceMaster", "StarGazer", "NeonRook"]
    return render(
        request,
        "ludo_app/profile.html",
        {
            "active_nav": "profile",
            "summary": summary,
            "personal_matches": personal_matches,
            "avatar_seeds": avatar_seeds,
            "shop_data": shop_data,
            "transactions": transactions,
        },
    )


@require_GET
@_require_authenticated_page
def shop_view(request):
    user = _get_session_user(request)
    shop_data = get_shop_catalog_for_user(user["uid"] if user else None)
    transactions = get_player_transactions(user["uid"] if user else None, limit=25)
    return render(
        request,
        "ludo_app/shop.html",
        {
            "active_nav": "shop",
            "shop_data": shop_data,
            "transactions": transactions,
            "reward_rates": MATCH_COIN_REWARDS,
        },
    )


@require_GET
@_require_authenticated_page
def offline_view(request):
    user = _get_session_user(request)
    shop_data = get_shop_catalog_for_user(user["uid"] if user else None)
    return render(
        request,
        "ludo_app/offline.html",
        {
            "active_nav": "offline",
            "shop_data": shop_data,
            "reward_rates": MATCH_COIN_REWARDS,
        },
    )


@require_GET
def service_worker_view(request):
    """Serve the PWA/Offline Service Worker at root scope."""
    sw_js = """
const CACHE_NAME = 'ludo-royal-offline-v11';
const PRECACHE_URLS = [
  '/offline/',
  '/play/',
  '/static/ludo_app/css/styles.css?v=20261223f',
  '/static/ludo_app/js/audio.js',
  '/static/ludo_app/js/ludo-engine.js?v=20261223j',
  '/static/ludo_app/js/auth.js?v=20261223b',
  '/static/ludo_app/js/offline.js?v=20261223b'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(PRECACHE_URLS).catch(() => {}))
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  if (event.request.method !== 'GET') return;
  const url = new URL(event.request.url);
  if (url.pathname.startsWith('/api/')) return;

  event.respondWith(
    fetch(event.request)
      .then((resp) => {
        if (resp && resp.status === 200) {
          const clone = resp.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, clone)).catch(() => {});
        }
        return resp;
      })
      .catch(() => caches.match(event.request).then((cached) => cached || caches.match('/offline/')))
  );
});
""".strip()
    resp = HttpResponse(sw_js, content_type="application/javascript")
    resp["Service-Worker-Allowed"] = "/"
    resp["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return resp


@require_POST
def api_google_auth(request):
    """Sign in or register a Google player profile without requiring Firebase Auth keys."""
    data = _parse_json_body(request)
    token = (data.get("id_token") or "").strip()

    if token:
        try:
            verified = verify_id_token(token)
            if not verified.get("avatar_url") and data.get("avatar_url"):
                verified["avatar_url"] = str(data["avatar_url"])[:400]
            user = upsert_user_profile(verified)
            _login_session_user(request, user)
            return JsonResponse(
                {
                    "ok": True,
                    "user": _public_user(user),
                    "redirect_url": _safe_next_url(request, data.get("next")),
                }
            )
        except Exception as exc:
            return JsonResponse({"ok": False, "error": str(exc)}, status=401)

    name = (data.get("display_name") or "Alex Rivera").strip()[:36]
    email = (data.get("email") or "").strip().lower()
    if not email:
        slug = re.sub(r"[^a-z0-9]+", ".", name.lower()).strip(".") or "player"
        email = f"{slug}@gmail.com"
    uid_slug = re.sub(r"[^a-z0-9]+", "-", email.split("@")[0]).strip("-") or "player"
    uid = f"google-{uid_slug}"
    favorite_color = data.get("favorite_color", "red")
    if favorite_color not in ("red", "green", "yellow", "blue"):
        favorite_color = "red"

    user = upsert_user_profile(
        {
            "uid": uid,
            "email": email,
            "display_name": name,
            "favorite_color": favorite_color,
            "avatar_url": f"https://api.dicebear.com/9.x/avataaars/svg?seed={uid_slug}&backgroundColor=b6e3f4",
            "provider": "google",
        }
    )
    _login_session_user(request, user)
    return JsonResponse(
        {
            "ok": True,
            "user": _public_user(user),
            "redirect_url": _safe_next_url(request, data.get("next")),
        }
    )


@require_POST
def api_demo_auth(request):
    """Email/password and instant profile sign-in/registration."""
    data = _parse_json_body(request)
    name = (data.get("display_name") or "Alex Rivera").strip()[:36]
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    if not email:
        slug = re.sub(r"[^a-z0-9]+", ".", name.lower()).strip(".") or "player"
        email = f"{slug}@gmail.com"
    uid_slug = re.sub(r"[^a-z0-9]+", "-", email.split("@")[0]).strip("-") or "player"
    uid = f"demo-{uid_slug}"
    favorite_color = data.get("favorite_color", "red")
    if favorite_color not in ("red", "green", "yellow", "blue"):
        favorite_color = "red"

    existing = get_user_profile(uid) or _find_user_by_email(email)
    if existing and existing.get("password_hash"):
        if not password or not check_password(password, existing["password_hash"]):
            return JsonResponse({"ok": False, "error": "Incorrect password for this email."}, status=401)
        uid = existing["uid"]

    user_payload = {
        "uid": uid,
        "email": email,
        "display_name": existing.get("display_name", name) if existing else name,
        "favorite_color": existing.get("favorite_color", favorite_color) if existing else favorite_color,
        "avatar_url": (existing or {}).get("avatar_url")
        or f"https://api.dicebear.com/9.x/avataaars/svg?seed={uid_slug}&backgroundColor=b6e3f4",
        "provider": "email" if password else "google_demo",
    }
    if password and not (existing and existing.get("password_hash")):
        user_payload["password_hash"] = make_password(password)

    user = upsert_user_profile(user_payload)
    _login_session_user(request, user)
    return JsonResponse(
        {
            "ok": True,
            "user": _public_user(user),
            "redirect_url": _safe_next_url(request, data.get("next")),
        }
    )


@require_POST
def api_login(request):
    """Email & password sign-in against existing player accounts."""
    data = _parse_json_body(request)
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    if not email or not password:
        return JsonResponse({"ok": False, "error": "Please enter both email and password."}, status=400)

    existing = _find_user_by_email(email)
    if not existing or not existing.get("password_hash"):
        return JsonResponse(
            {
                "ok": False,
                "error": "No password-protected account found for that email. Register or use Google Sign-In.",
            },
            status=401,
        )
    if not check_password(password, existing["password_hash"]):
        return JsonResponse({"ok": False, "error": "Incorrect email or password."}, status=401)

    user = upsert_user_profile({"uid": existing["uid"], "email": existing["email"]})
    _login_session_user(request, user)
    return JsonResponse(
        {
            "ok": True,
            "user": _public_user(user),
            "redirect_url": _safe_next_url(request, data.get("next")),
        }
    )


@require_POST
def api_register(request):
    """Register a new player account with email and password."""
    data = _parse_json_body(request)
    name = (data.get("display_name") or "").strip()[:36]
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    favorite_color = data.get("favorite_color", "red")
    if favorite_color not in ("red", "green", "yellow", "blue"):
        favorite_color = "red"

    if not name:
        return JsonResponse({"ok": False, "error": "Please enter your player display name."}, status=400)
    if not email or "@" not in email:
        return JsonResponse({"ok": False, "error": "Please enter a valid email address."}, status=400)
    if len(password) < 4:
        return JsonResponse({"ok": False, "error": "Password must be at least 4 characters long."}, status=400)

    existing = _find_user_by_email(email)
    if existing and existing.get("password_hash"):
        return JsonResponse(
            {"ok": False, "error": "An account with this email already exists. Please sign in instead."},
            status=409,
        )

    uid_slug = re.sub(r"[^a-z0-9]+", "-", email.split("@")[0]).strip("-") or "player"
    uid = existing["uid"] if existing else f"demo-{uid_slug}"
    user = upsert_user_profile(
        {
            "uid": uid,
            "email": email,
            "display_name": name,
            "favorite_color": favorite_color,
            "avatar_url": (existing or {}).get("avatar_url")
            or f"https://api.dicebear.com/9.x/avataaars/svg?seed={uid_slug}&backgroundColor=b6e3f4",
            "provider": "email",
            "password_hash": make_password(password),
        }
    )
    _login_session_user(request, user)
    return JsonResponse(
        {
            "ok": True,
            "user": _public_user(user),
            "redirect_url": _safe_next_url(request, data.get("next")),
        }
    )


@require_POST
def api_forgot_password(request):
    """Reset password for an existing email account without affecting saved stats or coins."""
    data = _parse_json_body(request)
    email = (data.get("email") or "").strip().lower()
    new_password = data.get("new_password") or ""
    if not email or "@" not in email:
        return JsonResponse({"ok": False, "error": "Please enter your registered email address."}, status=400)
    if len(new_password) < 4:
        return JsonResponse({"ok": False, "error": "New password must be at least 4 characters long."}, status=400)

    existing = _find_user_by_email(email)
    if not existing:
        return JsonResponse({"ok": False, "error": "No player account found with that email."}, status=404)

    update_user_password(existing["uid"], make_password(new_password))
    return JsonResponse(
        {
            "ok": True,
            "message": "Password reset successfully! You can now sign in with your new password.",
        }
    )


@require_POST
def api_logout(request):
    _logout_session_user(request)
    return JsonResponse({"ok": True, "redirect_url": reverse("ludo_app:login")})


@require_GET
def api_profile(request):
    user = _get_session_user(request)
    if not user:
        return JsonResponse({"ok": False, "authenticated": False, "user": None}, status=200)
    leaderboard = get_leaderboard(limit=50)
    summary = compute_user_summary(user, leaderboard)
    return JsonResponse({"ok": True, "authenticated": True, "user": user, "summary": summary})


@require_POST
def api_profile_update(request):
    user = _get_session_user(request)
    if not user:
        return JsonResponse({"ok": False, "error": "Please sign in first."}, status=401)

    data = _parse_json_body(request)
    updated = update_user_preferences(user["uid"], data)
    return JsonResponse({"ok": True, "user": updated})


@require_POST
def api_record_match(request):
    user = _get_session_user(request)
    data = _parse_json_body(request)
    try:
        cleaned = validate_match_payload(data, user)
    except ValueError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)

    result = record_match_and_update_stats(cleaned, user["uid"] if user else None)
    match_id = result["match"]["match_id"]

    # Award coins atomically to participating signed-in human players
    awarded_to_active = 0
    new_coins = None
    awarded_uids = set()
    for p in cleaned.get("players", []):
        p_uid = p.get("uid")
        if not p_uid or p.get("is_bot") or p_uid in awarded_uids:
            continue
        awarded_uids.add(p_uid)
        coin_res = award_match_coins(
            user_uid=p_uid,
            match_id=match_id,
            mode=cleaned["mode"],
            speed_mode=cleaned["speed_mode"],
            is_winner=bool(p.get("is_winner")),
            is_offline=False,
        )
        if user and p_uid == user["uid"]:
            awarded_to_active = coin_res["awarded"]
            new_coins = coin_res["coins"]

    if user and new_coins is None:
        new_coins = get_player_economy_snapshot(user["uid"])["coins"]

    leaderboard = get_leaderboard(limit=50)
    summary = compute_user_summary(result.get("user"), leaderboard)
    return JsonResponse(
        {
            "ok": True,
            "match": result["match"],
            "user": _public_user(result.get("user")),
            "summary": summary,
            "coins_awarded": awarded_to_active,
            "coins": new_coins,
        }
    )


@require_GET
def api_leaderboard(request):
    try:
        limit = max(1, min(100, int(request.GET.get("limit", 25))))
    except ValueError:
        limit = 25
    return JsonResponse({"ok": True, "leaderboard": get_leaderboard(limit=limit)})


@require_GET
def api_history(request):
    user = _get_session_user(request)
    scope = request.GET.get("scope", "personal")
    uid = user["uid"] if (user and scope == "personal") else None
    matches = _enrich_matches(get_match_history(uid=uid, limit=30))
    return JsonResponse({"ok": True, "matches": matches})


@require_GET
def api_status(request):
    return JsonResponse({"ok": True, "storage": get_storage_status()})


@require_GET
def api_users(request):
    user = _get_session_user(request)
    search = request.GET.get("q", "")
    users = list_registered_users(exclude_uid=user["uid"] if user else None, search=search)
    return JsonResponse({"ok": True, "users": users})


@require_GET
def api_invites(request):
    user = _get_session_user(request)
    if not user:
        return JsonResponse({"ok": True, "incoming": [], "outgoing": []})
    invites = list_invites_for_user(user["uid"])
    return JsonResponse({"ok": True, **invites})


@require_POST
def api_send_invite(request):
    user = _get_session_user(request)
    if not user:
        return JsonResponse({"ok": False, "error": "Please sign in to invite players."}, status=401)
    data = _parse_json_body(request)
    to_uid = (data.get("to_uid") or "").strip()
    speed_mode = data.get("speed_mode", "medium")
    try:
        player_count = int(data.get("player_count", 2))
    except (TypeError, ValueError):
        player_count = 2

    try:
        invite = create_invite(user, to_uid, speed_mode=speed_mode, player_count=player_count)
        return JsonResponse({"ok": True, "invite": invite})
    except ValueError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)


@require_POST
def api_respond_invite(request):
    user = _get_session_user(request)
    if not user:
        return JsonResponse({"ok": False, "error": "Please sign in first."}, status=401)
    data = _parse_json_body(request)
    invite_id = (data.get("invite_id") or "").strip()
    action = (data.get("action") or "").strip()
    try:
        invite = respond_to_invite(invite_id, user["uid"], action)
        play_url = (
            f"{reverse('ludo_app:play')}?mode=friends&speed={invite['speed_mode']}&players={invite['player_count']}&invite={invite['invite_id']}"
            if invite["status"] == "accepted"
            else None
        )
        return JsonResponse({"ok": True, "invite": invite, "play_url": play_url})
    except ValueError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)


@require_POST
def api_buy_skin(request):
    user = _get_session_user(request)
    if not user:
        return JsonResponse({"ok": False, "error": "Please sign in to purchase dice skins."}, status=401)
    data = _parse_json_body(request)
    skin_slug = (data.get("skin_slug") or "").strip()
    try:
        shop_data = buy_dice_skin(user["uid"], skin_slug)
        return JsonResponse({"ok": True, **shop_data})
    except ValueError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)


@require_POST
def api_equip_skin(request):
    user = _get_session_user(request)
    if not user:
        return JsonResponse({"ok": False, "error": "Please sign in to equip dice skins."}, status=401)
    data = _parse_json_body(request)
    skin_slug = (data.get("skin_slug") or "").strip()
    try:
        shop_data = equip_dice_skin(user["uid"], skin_slug)
        return JsonResponse({"ok": True, **shop_data})
    except ValueError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)


@require_GET
def api_transactions(request):
    user = _get_session_user(request)
    if not user:
        return JsonResponse({"ok": True, "coins": 0, "transactions": []})
    snapshot = get_player_economy_snapshot(user["uid"])
    txs = get_player_transactions(user["uid"], limit=30)
    return JsonResponse({"ok": True, "coins": snapshot["coins"], "transactions": txs})


@require_POST
def api_sync_offline_match(request):
    user = _get_session_user(request)
    if not user:
        return JsonResponse({"ok": False, "error": "Sign in to sync offline matches and claim coins."}, status=401)

    data = _parse_json_body(request)
    client_match_id = (data.get("client_match_id") or "").strip()
    try:
        cleaned = validate_match_payload(data, user)
        # Ensure primary human participant corresponds to the authenticated user
        human_players = [p for p in cleaned["players"] if not p.get("is_bot")]
        is_winner = False
        if human_players:
            primary = human_players[0]
            if not primary.get("uid"):
                primary["uid"] = user["uid"]
            is_winner = any(p.get("uid") == user["uid"] and p.get("is_winner") for p in cleaned["players"])
            if not any(p.get("uid") == user["uid"] for p in cleaned["players"]):
                primary["uid"] = user["uid"]
                is_winner = bool(primary.get("is_winner"))

        sync_res = record_offline_sync_match(
            user_uid=user["uid"],
            client_match_id=client_match_id,
            cleaned_match=cleaned,
            is_winner=is_winner,
        )
        if not sync_res.get("duplicate"):
            cleaned["match_id"] = client_match_id
            record_match_and_update_stats(cleaned, user["uid"])

        return JsonResponse(
            {
                "ok": True,
                "duplicate": sync_res.get("duplicate", False),
                "coins_awarded": sync_res.get("awarded", 0),
                "coins": sync_res.get("coins"),
            }
        )
    except ValueError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)


@require_POST
def api_game_start(request):
    user = _get_session_user(request)
    if not user:
        return JsonResponse({"ok": False, "error": "Please sign in first."}, status=401)
    data = _parse_json_body(request)
    try:
        state = create_server_match(
            players=data.get("players") or [],
            mode=data.get("mode", "vs_ai"),
            speed_mode=data.get("speed_mode", "medium"),
            owner_uid=user["uid"],
        )
        return JsonResponse({"ok": True, "match_token": state["match_token"], "state": state})
    except ValueError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)


@require_POST
def api_game_roll(request):
    user = _get_session_user(request)
    if not user:
        return JsonResponse({"ok": False, "error": "Please sign in first."}, status=401)
    data = _parse_json_body(request)
    match_token = (data.get("match_token") or "").strip()
    try:
        res = server_roll_dice(match_token=match_token, actor_uid=user["uid"])
        return JsonResponse({"ok": True, **res})
    except LookupError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=404)
    except PermissionError as exc:
        msg = str(exc)
        status = 409 if "already rolled" in msg.lower() else 403
        return JsonResponse({"ok": False, "error": msg}, status=status)
    except ValueError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)


@require_POST
def api_game_move(request):
    user = _get_session_user(request)
    if not user:
        return JsonResponse({"ok": False, "error": "Please sign in first."}, status=401)
    data = _parse_json_body(request)
    match_token = (data.get("match_token") or "").strip()
    try:
        token_idx = int(data.get("token_idx"))
    except (TypeError, ValueError):
        return JsonResponse({"ok": False, "error": "Invalid token index."}, status=400)
    try:
        res = server_move_token(match_token=match_token, token_idx=token_idx, actor_uid=user["uid"])
        return JsonResponse({"ok": True, **res})
    except LookupError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=404)
    except PermissionError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=403)
    except ValueError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)


@require_GET
def api_game_state(request):
    user = _get_session_user(request)
    if not user:
        return JsonResponse({"ok": False, "error": "Please sign in first."}, status=401)
    match_token = (request.GET.get("match_token") or "").strip()
    state = get_server_match(match_token)
    if not state:
        return JsonResponse({"ok": False, "error": "Match session not found."}, status=404)
    return JsonResponse({"ok": True, "state": state})
