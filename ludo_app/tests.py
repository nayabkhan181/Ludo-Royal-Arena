"""Automated tests for Ludo Royal Arena views, auth, match recording, and leaderboard."""
import json
import tempfile
from pathlib import Path

from django.test import Client, TestCase, override_settings
from django.urls import reverse


class LudoAppTests(TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.override = override_settings(LOCAL_DATA_DIR=Path(self.tmp_dir.name))
        self.override.enable()
        self.client = Client()

    def tearDown(self):
        self.override.disable()
        self.tmp_dir.cleanup()

    def test_pages_render_ok(self):
        # Unauthenticated users are redirected from protected pages to /login/
        for name in ("play", "shop", "offline", "leaderboard", "history", "profile"):
            resp = self.client.get(reverse(f"ludo_app:{name}"))
            self.assertEqual(resp.status_code, 302, f"Expected redirect when logged out: {name}")
            self.assertIn(reverse("ludo_app:login"), resp.url)

        # Sign in and verify all protected pages render 200
        self.client.post(
            reverse("ludo_app:api_google_auth"),
            data=json.dumps({"display_name": "Jordan Lee", "email": "jordan.lee@gmail.com"}),
            content_type="application/json",
        )
        for name in ("dashboard", "play", "shop", "offline", "leaderboard", "history", "profile"):
            resp = self.client.get(reverse(f"ludo_app:{name}"))
            self.assertEqual(resp.status_code, 200, f"Failed page: {name}")

        sw_resp = self.client.get(reverse("ludo_app:service_worker"))
        self.assertEqual(sw_resp.status_code, 200)
        self.assertIn("ludo-royal-offline", sw_resp.content.decode("utf-8"))

        prof_html = self.client.get(reverse("ludo_app:profile")).content.decode("utf-8")
        self.assertNotIn("Firebase &amp; Google Auth Status", prof_html)
        self.assertNotIn("Local Firestore Mirror", prof_html)
        self.assertNotIn("Firestore Database", prof_html)
        self.assertIn("profileLogoutBtn", prof_html)

    def test_demo_auth_profile_update_and_match_record(self):
        # 1. Sign in via demo Google endpoint
        auth_resp = self.client.post(
            reverse("ludo_app:api_demo_auth"),
            data=json.dumps(
                {
                    "display_name": "Test Champion",
                    "email": "champion@gmail.com",
                    "favorite_color": "blue",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(auth_resp.status_code, 200)
        auth_data = auth_resp.json()
        self.assertTrue(auth_data["ok"])
        uid = auth_data["user"]["uid"]

        # 2. Update profile preferences
        upd_resp = self.client.post(
            reverse("ludo_app:api_profile_update"),
            data=json.dumps(
                {
                    "display_name": "Grand Champion",
                    "favorite_color": "green",
                    "bio": "Ludo tactician",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(upd_resp.status_code, 200)
        self.assertEqual(upd_resp.json()["user"]["display_name"], "Grand Champion")
        self.assertEqual(upd_resp.json()["user"]["favorite_color"], "green")

        # 3. Record a finished match
        match_resp = self.client.post(
            reverse("ludo_app:api_record_match"),
            data=json.dumps(
                {
                    "mode": "vs_ai",
                    "winner_color": "green",
                    "duration_seconds": 215,
                    "total_turns": 42,
                    "players": [
                        {
                            "slot": 0,
                            "color": "green",
                            "name": "Grand Champion",
                            "is_bot": False,
                            "is_primary_user": True,
                            "uid": uid,
                            "finished_tokens": 4,
                            "captures": 3,
                            "sixes": 6,
                        },
                        {
                            "slot": 1,
                            "color": "yellow",
                            "name": "Solar Bot",
                            "is_bot": True,
                            "finished_tokens": 2,
                            "captures": 1,
                            "sixes": 4,
                        },
                    ],
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(match_resp.status_code, 200)
        match_data = match_resp.json()
        self.assertTrue(match_data["ok"])
        self.assertEqual(match_data["user"]["stats"]["wins"], 1)
        self.assertEqual(match_data["user"]["stats"]["games_played"], 1)
        self.assertEqual(match_data["user"]["stats"]["captures"], 3)
        self.assertGreater(match_data["user"]["stats"]["rating"], 1000)

        # 4. Verify leaderboard & history reflect the recorded match
        lb_resp = self.client.get(reverse("ludo_app:api_leaderboard"))
        self.assertEqual(lb_resp.status_code, 200)
        lb_uids = [row["uid"] for row in lb_resp.json()["leaderboard"]]
        self.assertIn(uid, lb_uids)

        hist_resp = self.client.get(reverse("ludo_app:api_history"))
        self.assertEqual(hist_resp.status_code, 200)
        self.assertGreaterEqual(len(hist_resp.json()["matches"]), 1)

    def test_status_endpoint(self):
        resp = self.client.get(reverse("ludo_app:api_status"))
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()["ok"])

    def test_google_auth_without_firebase_keys(self):
        resp = self.client.post(
            reverse("ludo_app:api_google_auth"),
            data=json.dumps(
                {
                    "display_name": "Jordan Lee",
                    "email": "jordan.lee@gmail.com",
                    "favorite_color": "red",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["user"]["provider"], "google")
        self.assertEqual(data["user"]["display_name"], "Jordan Lee")
        self.assertEqual(data["redirect_url"], reverse("ludo_app:dashboard"))

        dash_resp = self.client.get(data["redirect_url"])
        self.assertEqual(dash_resp.status_code, 200)
        self.assertContains(dash_resp, "Welcome Back,")
        self.assertContains(dash_resp, "Jordan Lee")
        self.assertContains(dash_resp, "Your Arena. Your Game. Your Victory!")
        self.assertContains(dash_resp, "Invite Friends to Your Arena")
        self.assertContains(dash_resp, "Your Gaming Statistics")
        self.assertContains(dash_resp, "Global Champions")
        self.assertContains(dash_resp, "Recent Matches")
        self.assertContains(dash_resp, "Your Achievements")
        self.assertContains(dash_resp, "Daily Rewards")
        self.assertContains(dash_resp, "Upcoming Challenges")
        self.assertContains(dash_resp, "Easy")
        self.assertContains(dash_resp, "Medium")
        self.assertContains(dash_resp, "Fast")
        self.assertContains(dash_resp, "stat-clean-icon")
        self.assertContains(dash_resp, 'id="welcomeHeading"')
        self.assertContains(dash_resp, 'id="welcomeDescription"')
        self.assertContains(dash_resp, "welcome-shimmer-text")
        self.assertContains(dash_resp, "welcome-player-name")
        self.assertNotContains(dash_resp, "kpi-icon")

    def test_base_html_has_no_firebase_auth_scripts_or_warnings(self):
        resp = self.client.get(reverse("ludo_app:dashboard"))
        html = resp.content.decode("utf-8")
        self.assertNotIn("firebase-auth-compat.js", html)
        self.assertNotIn("firebase-app-compat.js", html)
        self.assertNotIn("Firebase Web Keys Not Set", html)
        self.assertIn("Continue with Google", html)
        self.assertIn("Instant Sign In", html)

    def test_cdn_libraries_integrated_in_templates(self):
        self.client.post(
            reverse("ludo_app:api_google_auth"),
            data=json.dumps({"display_name": "Jordan Lee", "email": "jordan.lee@gmail.com"}),
            content_type="application/json",
        )
        resp = self.client.get(reverse("ludo_app:play"))
        html = resp.content.decode("utf-8")
        self.assertIn("bootstrap@5.3.3", html)
        self.assertIn("font-awesome/6.5.2", html)
        self.assertIn("fonts.googleapis.com", html)
        self.assertIn("animate.css/4.1.1", html)
        self.assertIn("aos@2.3.4", html)
        self.assertIn("gsap/3.12.5/gsap.min.js", html)
        self.assertIn("canvas-confetti", html)
        self.assertIn("sweetalert2@11", html)
        self.assertIn("ludoPreloader", html)
        self.assertIn("themeToggleBtn", html)
        self.assertIn("ludo_royal_theme", html)
        self.assertIn("fa-moon", html)

    def test_login_page_displays_only_signin_card_when_logged_out(self):
        resp = self.client.get(reverse("ludo_app:dashboard"))
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        # Navbar, hero, Quick Guest Match, View Leaderboard, and Top Champions hidden
        self.assertNotIn("royal-navbar", html)
        self.assertNotIn("Quick Guest Match", html)
        self.assertNotIn("View Leaderboard", html)
        self.assertNotIn("Top Champions", html)
        self.assertNotIn("Roll the Dice. Rule the", html)
        # Centered Sign In & Registration card displayed
        self.assertIn("Player Sign In &amp; Registration", html)
        self.assertIn("Continue with Google", html)
        self.assertIn("themeToggleBtn", html)
        self.assertIn("min-vh-100 d-flex align-items-center justify-content-center", html)

    def test_invite_registered_user_and_play_modes(self):
        # User 1 signs in
        client_a = Client()
        r1 = client_a.post(
            reverse("ludo_app:api_google_auth"),
            data=json.dumps({"display_name": "Host Maya", "email": "host.maya@gmail.com"}),
            content_type="application/json",
        )
        self.assertTrue(r1.json()["ok"])

        # User 2 signs in
        client_b = Client()
        r2 = client_b.post(
            reverse("ludo_app:api_google_auth"),
            data=json.dumps({"display_name": "Guest Leo", "email": "guest.leo@gmail.com"}),
            content_type="application/json",
        )
        uid_b = r2.json()["user"]["uid"]

        # Host lists registered users and invites Guest Leo in Fast mode
        users_resp = client_a.get(reverse("ludo_app:api_users"))
        self.assertTrue(any(u["uid"] == uid_b for u in users_resp.json()["users"]))

        inv_resp = client_a.post(
            reverse("ludo_app:api_send_invite"),
            data=json.dumps({"to_uid": uid_b, "speed_mode": "fast", "player_count": 2}),
            content_type="application/json",
        )
        self.assertEqual(inv_resp.status_code, 200)
        invite_id = inv_resp.json()["invite"]["invite_id"]

        # Guest Leo checks incoming invites and accepts
        inbox_b = client_b.get(reverse("ludo_app:api_invites")).json()
        self.assertEqual(len(inbox_b["incoming"]), 1)
        self.assertEqual(inbox_b["incoming"][0]["invite_id"], invite_id)

        acc_resp = client_b.post(
            reverse("ludo_app:api_respond_invite"),
            data=json.dumps({"invite_id": invite_id, "action": "accept"}),
            content_type="application/json",
        )
        self.assertEqual(acc_resp.status_code, 200)
        play_url = acc_resp.json()["play_url"]
        self.assertIn("speed=fast", play_url)

        play_resp = client_b.get(play_url)
        self.assertEqual(play_resp.status_code, 200)
        self.assertContains(play_resp, "Host Maya")
        self.assertContains(play_resp, "Guest Leo")
        self.assertContains(play_resp, 'id="currentTurnCard"')
        self.assertContains(play_resp, 'id="btnRollDice"')
        self.assertContains(play_resp, 'class="dice-perspective-wrap"')
        self.assertContains(play_resp, 'class="dice-tilt-frame"')
        self.assertContains(play_resp, 'id="diceCube"')
        self.assertContains(play_resp, 'id="currentDiceValueBadge"')
        self.assertContains(play_resp, 'id="diceResultBadge"')
        self.assertContains(play_resp, 'id="nextTurnName"')

    def test_coin_economy_shop_persistence_and_offline_sync(self):
        # 1. Sign in -> starter 250 coins and classic-ivory equipped
        self.client.post(
            reverse("ludo_app:api_google_auth"),
            data=json.dumps({"display_name": "Dice Collector", "email": "collector@gmail.com"}),
            content_type="application/json",
        )
        tx_resp = self.client.get(reverse("ludo_app:api_transactions"))
        self.assertEqual(tx_resp.status_code, 200)
        self.assertEqual(tx_resp.json()["coins"], 250)

        # 2. Buy Crimson Ruby (150 coins) -> 100 coins left and equipped
        buy_resp = self.client.post(
            reverse("ludo_app:api_buy_skin"),
            data=json.dumps({"skin_slug": "crimson-ruby"}),
            content_type="application/json",
        )
        self.assertEqual(buy_resp.status_code, 200)
        buy_data = buy_resp.json()
        self.assertEqual(buy_data["coins"], 100)
        self.assertEqual(buy_data["equipped_skin"]["slug"], "crimson-ruby")

        # 3. Cannot buy unaffordable legendary skin or duplicate owned skin
        fail_aff = self.client.post(
            reverse("ludo_app:api_buy_skin"),
            data=json.dumps({"skin_slug": "royal-prismatic"}),
            content_type="application/json",
        )
        self.assertEqual(fail_aff.status_code, 400)

        fail_dup = self.client.post(
            reverse("ludo_app:api_buy_skin"),
            data=json.dumps({"skin_slug": "crimson-ruby"}),
            content_type="application/json",
        )
        self.assertEqual(fail_dup.status_code, 400)

        # 4. Logout & re-login -> coins & equipped skin persist
        self.client.post(reverse("ludo_app:api_logout"))
        self.client.post(
            reverse("ludo_app:api_google_auth"),
            data=json.dumps({"display_name": "Dice Collector", "email": "collector@gmail.com"}),
            content_type="application/json",
        )
        shop_html = self.client.get(reverse("ludo_app:shop")).content.decode("utf-8")
        self.assertIn("Crimson Ruby", shop_html)
        tx_after = self.client.get(reverse("ludo_app:api_transactions")).json()
        self.assertEqual(tx_after["coins"], 100)
        self.assertEqual(len(tx_after["transactions"]), 2)

        # 5. Offline match sync awards coins once and rejects duplicates
        offline_payload = {
            "client_match_id": "offline-test-9911",
            "mode": "vs_ai",
            "speed_mode": "medium",
            "winner_color": "red",
            "duration_seconds": 90,
            "total_turns": 24,
            "players": [
                {
                    "slot": 0,
                    "color": "red",
                    "name": "Dice Collector",
                    "is_bot": False,
                    "is_primary_user": True,
                    "finished_tokens": 4,
                    "captures": 2,
                    "sixes": 4,
                },
                {
                    "slot": 1,
                    "color": "yellow",
                    "name": "Solar Bot",
                    "is_bot": True,
                    "finished_tokens": 1,
                    "captures": 0,
                    "sixes": 2,
                },
            ],
        }
        sync_1 = self.client.post(
            reverse("ludo_app:api_sync_offline_match"),
            data=json.dumps(offline_payload),
            content_type="application/json",
        )
        self.assertEqual(sync_1.status_code, 200)
        self.assertEqual(sync_1.json()["coins_awarded"], 100)
        self.assertEqual(sync_1.json()["coins"], 200)
        self.assertFalse(sync_1.json()["duplicate"])

        # Re-submitting same client_match_id must not award duplicate coins
        sync_2 = self.client.post(
            reverse("ludo_app:api_sync_offline_match"),
            data=json.dumps(offline_payload),
            content_type="application/json",
        )
        self.assertEqual(sync_2.status_code, 200)
        self.assertTrue(sync_2.json()["duplicate"])
        self.assertEqual(sync_2.json()["coins_awarded"], 0)
        self.assertEqual(sync_2.json()["coins"], 200)

        # 6. Equip classic-ivory back from My Collection / Profile
        eq_resp = self.client.post(
            reverse("ludo_app:api_equip_skin"),
            data=json.dumps({"skin_slug": "classic-ivory"}),
            content_type="application/json",
        )
        self.assertEqual(eq_resp.status_code, 200)
        self.assertEqual(eq_resp.json()["equipped_skin"]["slug"], "classic-ivory")

    def test_login_register_forgot_password_and_logout_flow(self):
        # 1. Register a new account with email & password
        reg = self.client.post(
            reverse("ludo_app:api_register"),
            data=json.dumps(
                {
                    "display_name": "Nova Knight",
                    "email": "nova@example.com",
                    "password": "secret123",
                    "favorite_color": "blue",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(reg.status_code, 200)
        self.assertTrue(reg.json()["ok"])
        self.assertEqual(reg.json()["redirect_url"], reverse("ludo_app:dashboard"))
        self.assertEqual(self.client.get(reverse("ludo_app:profile")).status_code, 200)

        # 2. Logout clears session and redirects protected routes to /login/ without deleting data
        logout_resp = self.client.post(reverse("ludo_app:api_logout"))
        self.assertEqual(logout_resp.status_code, 200)
        self.assertEqual(logout_resp.json()["redirect_url"], reverse("ludo_app:login"))
        prof_after_logout = self.client.get(reverse("ludo_app:profile"))
        self.assertEqual(prof_after_logout.status_code, 302)
        self.assertIn(reverse("ludo_app:login"), prof_after_logout.url)

        # 3. Reset password via forgot-password endpoint
        fp = self.client.post(
            reverse("ludo_app:api_forgot_password"),
            data=json.dumps({"email": "nova@example.com", "new_password": "newpass456"}),
            content_type="application/json",
        )
        self.assertEqual(fp.status_code, 200)
        self.assertTrue(fp.json()["ok"])

        # 4. Old password fails, new password succeeds and preserves coins
        bad_login = self.client.post(
            reverse("ludo_app:api_login"),
            data=json.dumps({"email": "nova@example.com", "password": "secret123"}),
            content_type="application/json",
        )
        self.assertEqual(bad_login.status_code, 401)

        good_login = self.client.post(
            reverse("ludo_app:api_login"),
            data=json.dumps({"email": "nova@example.com", "password": "newpass456"}),
            content_type="application/json",
        )
        self.assertEqual(good_login.status_code, 200)
        self.assertEqual(good_login.json()["user"]["display_name"], "Nova Knight")
        self.assertEqual(self.client.get(reverse("ludo_app:api_transactions")).json()["coins"], 250)

        # 5. GET /logout/ also logs out and redirects to /login/
        get_logout = self.client.get(reverse("ludo_app:logout"))
        self.assertEqual(get_logout.status_code, 302)
        self.assertEqual(get_logout.url, reverse("ludo_app:login"))
        self.assertEqual(self.client.get(reverse("ludo_app:shop")).status_code, 302)

    def test_backend_dice_roll_single_turn_and_token_movement_rules(self):
        from unittest.mock import patch
        from ludo_app.services.ludo_rules import get_legal_moves

        # Verify strict home-exit rule for all dice 1..6
        for d in (1, 2, 3, 4, 5):
            self.assertEqual(get_legal_moves([-1, -1, -1, -1], d), [])
            self.assertEqual(get_legal_moves([4, -1, -1, -1], d), [0])
        self.assertEqual(get_legal_moves([-1, -1, -1, -1], 6), [0, 1, 2, 3])
        self.assertEqual(get_legal_moves([54, -1, 56, 10], 4), [3])  # 54+4=58>56 illegal, -1 illegal, 56 finished

        # Sign in Host & Guest
        host = Client()
        r1 = host.post(
            reverse("ludo_app:api_google_auth"),
            data=json.dumps({"display_name": "Host Red", "email": "hostred@example.com"}),
            content_type="application/json",
        )
        host_uid = r1.json()["user"]["uid"]

        guest = Client()
        r2 = guest.post(
            reverse("ludo_app:api_google_auth"),
            data=json.dumps({"display_name": "Guest Green", "email": "guestgreen@example.com"}),
            content_type="application/json",
        )
        guest_uid = r2.json()["user"]["uid"]

        start_resp = host.post(
            reverse("ludo_app:api_game_start"),
            data=json.dumps(
                {
                    "mode": "friends",
                    "speed_mode": "fast",
                    "players": [
                        {"color": "red", "name": "Host Red", "uid": host_uid, "is_bot": False},
                        {"color": "green", "name": "Guest Green", "uid": guest_uid, "is_bot": False},
                    ],
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(start_resp.status_code, 200)
        token = start_resp.json()["match_token"]

        # Guest cannot roll on Host's turn (403)
        unauth_roll = guest.post(
            reverse("ludo_app:api_game_roll"),
            data=json.dumps({"match_token": token}),
            content_type="application/json",
        )
        self.assertEqual(unauth_roll.status_code, 403)

        # Host rolls 3 with all tokens in base -> no legal moves, turn passes to Guest
        with patch("ludo_app.services.ludo_rules.secrets.randbelow", return_value=2):  # 2 + 1 = 3
            roll_3 = host.post(
                reverse("ludo_app:api_game_roll"),
                data=json.dumps({"match_token": token}),
                content_type="application/json",
            )
        self.assertEqual(roll_3.status_code, 200)
        self.assertEqual(roll_3.json()["dice"], 3)
        self.assertEqual(roll_3.json()["legal_moves"], [])
        self.assertTrue(roll_3.json()["no_moves"])
        self.assertEqual(roll_3.json()["state"]["current_turn_idx"], 1)

        # Guest rolls 6 -> can bring token out, and duplicate roll BEFORE moving is blocked (409)
        with patch("ludo_app.services.ludo_rules.secrets.randbelow", return_value=5):  # 5 + 1 = 6
            roll_6 = guest.post(
                reverse("ludo_app:api_game_roll"),
                data=json.dumps({"match_token": token}),
                content_type="application/json",
            )
        self.assertEqual(roll_6.status_code, 200)
        self.assertEqual(roll_6.json()["dice"], 6)
        self.assertEqual(roll_6.json()["legal_moves"], [0, 1, 2, 3])

        dup_roll = guest.post(
            reverse("ludo_app:api_game_roll"),
            data=json.dumps({"match_token": token}),
            content_type="application/json",
        )
        self.assertEqual(dup_roll.status_code, 409)

        # Illegal token index rejected (400)
        bad_move = guest.post(
            reverse("ludo_app:api_game_move"),
            data=json.dumps({"match_token": token, "token_idx": 9}),
            content_type="application/json",
        )
        self.assertEqual(bad_move.status_code, 400)

        # Guest moves token 0 out of base onto starting square (progress 0) -> bonus roll granted ONLY after move
        move_out = guest.post(
            reverse("ludo_app:api_game_move"),
            data=json.dumps({"match_token": token, "token_idx": 0}),
            content_type="application/json",
        )
        self.assertEqual(move_out.status_code, 200)
        self.assertEqual(move_out.json()["move"]["new_prog"], 0)
        self.assertTrue(move_out.json()["move"]["bonus_roll"])
        self.assertEqual(move_out.json()["state"]["current_turn_idx"], 1)
        self.assertEqual(move_out.json()["state"]["phase"], "roll")

        # Guest uses bonus roll and gets 4 -> only token 0 is legal (tokens 1..3 in base cannot move)
        with patch("ludo_app.services.ludo_rules.secrets.randbelow", return_value=3):  # 3 + 1 = 4
            roll_4 = guest.post(
                reverse("ludo_app:api_game_roll"),
                data=json.dumps({"match_token": token}),
                content_type="application/json",
            )
        self.assertEqual(roll_4.status_code, 200)
        self.assertEqual(roll_4.json()["legal_moves"], [0])

        # Attempting to move base token 1 on roll of 4 is rejected (400)
        illegal_base_move = guest.post(
            reverse("ludo_app:api_game_move"),
            data=json.dumps({"match_token": token, "token_idx": 1}),
            content_type="application/json",
        )
        self.assertEqual(illegal_base_move.status_code, 400)

        # Moving legal token 0 advances it to progress 4 and passes turn back to Host (idx 0)
        move_4 = guest.post(
            reverse("ludo_app:api_game_move"),
            data=json.dumps({"match_token": token, "token_idx": 0}),
            content_type="application/json",
        )
        self.assertEqual(move_4.status_code, 200)
        self.assertEqual(move_4.json()["move"]["new_prog"], 4)
        self.assertFalse(move_4.json()["move"]["bonus_roll"])
        self.assertEqual(move_4.json()["state"]["current_turn_idx"], 0)

    def test_all_six_dice_outcomes_home_exit_rule(self):
        from unittest.mock import patch

        c = Client()
        auth = c.post(
            reverse("ludo_app:api_google_auth"),
            data=json.dumps({"display_name": "Rule Checker", "email": "rules@example.com"}),
            content_type="application/json",
        )
        uid = auth.json()["user"]["uid"]

        # Test dice = 1, 2, 3, 4, 5: home token MUST NOT move out & turn ends automatically
        for dice_val in (1, 2, 3, 4, 5):
            start = c.post(
                reverse("ludo_app:api_game_start"),
                data=json.dumps(
                    {
                        "mode": "pass_and_play",
                        "speed_mode": "fast",
                        "players": [
                            {"color": "red", "name": "P1", "uid": uid, "is_bot": False},
                            {"color": "yellow", "name": "P2", "uid": uid, "is_bot": False},
                        ],
                    }
                ),
                content_type="application/json",
            )
            mt = start.json()["match_token"]
            with patch("ludo_app.services.ludo_rules.secrets.randbelow", return_value=dice_val - 1):
                roll = c.post(
                    reverse("ludo_app:api_game_roll"),
                    data=json.dumps({"match_token": mt}),
                    content_type="application/json",
                )
            self.assertEqual(roll.status_code, 200)
            self.assertEqual(roll.json()["dice"], dice_val)
            self.assertEqual(roll.json()["legal_moves"], [])
            self.assertTrue(roll.json()["no_moves"])
            self.assertEqual(roll.json()["state"]["current_turn_idx"], 1)
            # Attempting to move a home token after rolling 1..5 is rejected
            move_attempt = c.post(
                reverse("ludo_app:api_game_move"),
                data=json.dumps({"match_token": mt, "token_idx": 0}),
                content_type="application/json",
            )
            self.assertEqual(move_attempt.status_code, 403)

        # Test dice = 6: home token CAN move to starting square 0
        start6 = c.post(
            reverse("ludo_app:api_game_start"),
            data=json.dumps(
                {
                    "mode": "pass_and_play",
                    "speed_mode": "fast",
                    "players": [
                        {"color": "red", "name": "P1", "uid": uid, "is_bot": False},
                        {"color": "yellow", "name": "P2", "uid": uid, "is_bot": False},
                    ],
                }
            ),
            content_type="application/json",
        )
        mt6 = start6.json()["match_token"]
        with patch("ludo_app.services.ludo_rules.secrets.randbelow", return_value=5):
            roll6 = c.post(
                reverse("ludo_app:api_game_roll"),
                data=json.dumps({"match_token": mt6}),
                content_type="application/json",
            )
        self.assertEqual(roll6.status_code, 200)
        self.assertEqual(roll6.json()["dice"], 6)
        self.assertEqual(roll6.json()["legal_moves"], [0, 1, 2, 3])
        move6 = c.post(
            reverse("ludo_app:api_game_move"),
            data=json.dumps({"match_token": mt6, "token_idx": 0}),
            content_type="application/json",
        )
        self.assertEqual(move6.status_code, 200)
        self.assertEqual(move6.json()["move"]["new_prog"], 0)

    def test_four_player_home_bases_and_starting_squares(self):
        from unittest.mock import patch
        from ludo_app.services.ludo_rules import START_OFFSETS, get_track_index

        c = Client()
        auth = c.post(
            reverse("ludo_app:api_google_auth"),
            data=json.dumps({"display_name": "Four Color Tester", "email": "fourcolors@example.com"}),
            content_type="application/json",
        )
        uid = auth.json()["user"]["uid"]

        start = c.post(
            reverse("ludo_app:api_game_start"),
            data=json.dumps(
                {
                    "mode": "pass_and_play",
                    "speed_mode": "medium",
                    "players": [
                        {"color": "red", "name": "Red", "uid": uid, "is_bot": False},
                        {"color": "green", "name": "Green", "uid": uid, "is_bot": False},
                        {"color": "yellow", "name": "Yellow", "uid": uid, "is_bot": False},
                        {"color": "blue", "name": "Blue", "uid": uid, "is_bot": False},
                    ],
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(start.status_code, 200)
        state = start.json()["state"]
        mt = state["match_token"]
        for p in state["players"]:
            self.assertEqual(p["tokens"], [-1, -1, -1, -1])

        expected_offsets = {"red": 0, "green": 13, "yellow": 26, "blue": 39}
        for color, offset in expected_offsets.items():
            self.assertEqual(START_OFFSETS[color], offset)
            self.assertEqual(get_track_index(color, 0), offset)

        # Roll 6 for Red and move token 0 out to starting square (progress 0 -> track 0)
        with patch("ludo_app.services.ludo_rules.secrets.randbelow", return_value=5):
            r = c.post(
                reverse("ludo_app:api_game_roll"),
                data=json.dumps({"match_token": mt}),
                content_type="application/json",
            )
        self.assertEqual(r.status_code, 200)
        m = c.post(
            reverse("ludo_app:api_game_move"),
            data=json.dumps({"match_token": mt, "token_idx": 0}),
            content_type="application/json",
        )
        self.assertEqual(m.status_code, 200)
        self.assertEqual(m.json()["state"]["players"][0]["tokens"], [0, -1, -1, -1])
