from django.urls import path
from ludo_app import views

app_name = "ludo_app"

urlpatterns = [
    path("", views.dashboard_view, name="dashboard"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("play/", views.play_view, name="play"),
    path("shop/", views.shop_view, name="shop"),
    path("offline/", views.offline_view, name="offline"),
    path("sw.js", views.service_worker_view, name="service_worker"),
    path("leaderboard/", views.leaderboard_view, name="leaderboard"),
    path("history/", views.history_view, name="history"),
    path("profile/", views.profile_view, name="profile"),
    # JSON APIs
    path("api/auth/google/", views.api_google_auth, name="api_google_auth"),
    path("api/auth/demo/", views.api_demo_auth, name="api_demo_auth"),
    path("api/auth/login/", views.api_login, name="api_login"),
    path("api/auth/register/", views.api_register, name="api_register"),
    path("api/auth/forgot-password/", views.api_forgot_password, name="api_forgot_password"),
    path("api/auth/logout/", views.api_logout, name="api_logout"),
    path("api/profile/", views.api_profile, name="api_profile"),
    path("api/profile/update/", views.api_profile_update, name="api_profile_update"),
    path("api/matches/record/", views.api_record_match, name="api_record_match"),
    path("api/matches/sync-offline/", views.api_sync_offline_match, name="api_sync_offline_match"),
    path("api/game/start/", views.api_game_start, name="api_game_start"),
    path("api/game/roll/", views.api_game_roll, name="api_game_roll"),
    path("api/game/move/", views.api_game_move, name="api_game_move"),
    path("api/game/state/", views.api_game_state, name="api_game_state"),
    path("api/shop/buy-skin/", views.api_buy_skin, name="api_buy_skin"),
    path("api/shop/equip-skin/", views.api_equip_skin, name="api_equip_skin"),
    path("api/economy/transactions/", views.api_transactions, name="api_transactions"),
    path("api/leaderboard/", views.api_leaderboard, name="api_leaderboard"),
    path("api/history/", views.api_history, name="api_history"),
    path("api/status/", views.api_status, name="api_status"),
    path("api/users/", views.api_users, name="api_users"),
    path("api/invites/", views.api_invites, name="api_invites"),
    path("api/invites/send/", views.api_send_invite, name="api_send_invite"),
    path("api/invites/respond/", views.api_respond_invite, name="api_respond_invite"),
]
