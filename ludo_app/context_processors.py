"""Template context processor exposing current player, economy snapshot, and storage status."""
import json
from django.conf import settings
from ludo_app.services.economy_service import get_player_economy_snapshot
from ludo_app.services.firebase_service import get_storage_status, get_user_profile


def firebase_and_user(request):
    uid = request.session.get("user_uid")
    current_user = get_user_profile(uid) if uid else None
    storage_status = get_storage_status()
    economy = get_player_economy_snapshot(uid if current_user else None)
    return {
        "current_user": current_user,
        "storage_status": storage_status,
        "player_economy": economy,
        "player_economy_json": json.dumps(economy),
        "google_client_id": getattr(settings, "GOOGLE_CLIENT_ID", ""),
    }
