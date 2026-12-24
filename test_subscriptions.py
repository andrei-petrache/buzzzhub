import json
import tempfile
import time
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import accounts
import routing
import server
import subscriptions as subs


class Subscriptions(unittest.TestCase):
    def test_next_payment(self):
        today = date(2026, 2, 10)
        for start, months, want in ((date(2025, 12, 31), 1, date(2026, 2, 28)), (date(2025, 12, 10), 1, today),
                                    (date(2025, 3, 5), 12, date(2026, 3, 5)), (date(2025, 1, 5), 12, date(2027, 1, 5)),
                                    (date(2024, 2, 29), 12, date(2026, 2, 28)), (date(2026, 5, 1), 1, date(2026, 5, 1))):
            self.assertEqual(subs.following(start, months, today), want, (start, months))
        self.assertEqual(subs.following(date(2025, 12, 31), 1, date(2026, 3, 1)), date(2026, 3, 31))   # not stuck on the 28th

    def test_guess_until_written(self):
        account, today = {"since": "2025-11-02T12:00:00.123456Z", "owner": "a"}, date(2026, 2, 10)
        self.assertEqual(subs.view({}, "A", account, today), {"next": "2026-03-02", "days": 20, "guess": True})
        cfg = {}
        self.assertTrue(subs.save(cfg, "A", {"price": 90, "currency": "eur", "every": "month", "renews": "2026-01-15"}, "a"))
        got = subs.view(cfg, "A", account, today)
        self.assertEqual((got["next"], got["price"], got["currency"], got.get("guess")), ("2026-02-15", 90, "EUR", None))
        self.assertNotIn("owner", got)
        self.assertNotIn("price", subs.view(cfg, "A", {"owner": "b"}, today))      # another account signed in there
        self.assertTrue(subs.save(cfg, "A", {"price": None, "every": "month"}, "a"))
        self.assertEqual(cfg["subscriptions"], {})

    def test_cancelled_does_not_move_on(self):
        cfg = {}
        subs.save(cfg, "A", {"every": "month", "renews": "2026-01-15", "ends": True})
        self.assertEqual(subs.view(cfg, "A", None, date(2026, 2, 10))["days"], -26)

    def test_wrong_values(self):
        ok = {"price": 5, "currency": "USD", "every": "month"}
        for bad in ({"price": -1}, {"price": "5"}, {"price": True}, {"price": float("nan")}, {"currency": "<b>"}, {"every": "week"},
                    {"renews": "2026-02-31"}, {"renews": "tomorrow"}):
            self.assertIsNone(subs.clean(dict(ok, **bad)), bad)
        self.assertIsNone(subs.clean(dict(ok, email="x" * 81), True))
        self.assertNotIn("email", subs.clean(dict(ok, email="a@example.com")))

    def test_only_known_keys_are_saved(self):
        cfg = {}
        with mock.patch.object(server, "load_config", return_value=cfg), mock.patch.object(server, "save_config") as save, \
                mock.patch.object(routing, "profiles", return_value=[{"name": "A", "engine": "claude", "home": "h"}]), \
                mock.patch.object(accounts, "lookup", return_value={"owner": "a"}):
            d = {"price": 5, "currency": "USD", "every": "month"}
            self.assertFalse(server.set_subscription(dict(d, key="B")))
            self.assertFalse(server.set_subscription(dict(d, key="@nothing")))
            save.assert_not_called()
            self.assertTrue(server.set_subscription(dict(d, key="A")))
            self.assertTrue(server.set_subscription(dict(d, key="@opencode", plan="Go")))
        self.assertEqual(cfg["subscriptions"]["A"]["owner"], "a")
        self.assertEqual(cfg["subscriptions"]["@opencode"]["plan"], "Go")


class AccountDetails(unittest.TestCase):
    def test_a_model_with_its_own_week(self):
        now = time.mktime((2026, 12, 20, 12, 0, 0, 0, 0, -1))
        got = accounts.limits("Current session: 1% used · 5m of 5h · resets Dec 20, 3pm (Europe/Paris)\n"
                              "Current week (all models): 85% used · day 7 of 7 · resets Dec 21, 10pm (Europe/Paris)\n"
                              "Current week (Fable): 15% used · resets Dec 21, 10pm (Europe/Paris)\n", now)
        self.assertEqual((got["primary"]["used_percent"], got["secondary"]["used_percent"]), (1, 85))
        self.assertEqual(got["models"], [{"name": "Fable", "used": 15.0, "reset": got["secondary"]["resets_at"]}])

    def test_plan_without_ids(self):
        got = accounts.plan_of({"organizationRateLimitTier": "default_claude_max_20x", "subscriptionCreatedAt": "2025-11-02T10:00:00Z",
                                "displayName": "Alex", "hasExtraUsageEnabled": False, "accountUuid": "secret", "organizationUuid": "secret"})
        self.assertEqual(got, {"size": "20x", "since": "2025-11-02T10:00:00Z", "name": "Alex", "extra": False})
        self.assertEqual(accounts.plan_of({"organizationRateLimitTier": None}), {})

    def test_the_same_account_with_other_details(self):
        a = {"kind": "signed", "email": "a@example.com", "plan": "max", "owner": "x"}
        self.assertTrue(accounts.same(a, dict(a, extra=True)))
        self.assertFalse(accounts.same(a, dict(a, email="b@example.com")))
        self.assertFalse(accounts.same(a, None))

    def test_codex_month(self):
        now = time.time()
        reply = {"rateLimits": {"primary": {"usedPercent": 7, "windowDurationMins": 43200, "resetsAt": now + 9 * 86400}, "secondary": None,
                                "credits": {"hasCredits": True, "unlimited": False, "balance": "12"}},
                 "rateLimitResetCredits": {"availableCount": 1, "credits": [{"expiresAt": now + 500}]}}
        with mock.patch.object(routing, "client", return_value=("codex", {})), mock.patch.object(accounts, "codex_status", return_value=reply):
            got = accounts.read_codex({"home": "h"}, None)
        self.assertEqual(list(routing.windows_of(got, time.time())), ["monthly"])
        self.assertEqual((got["credits"], got["free_resets"]["n"]), ("12", 1))
        with tempfile.TemporaryDirectory() as td, mock.patch.dict(routing.reported, {td: json.loads(json.dumps(got))}):
            row = routing.inspect_profile({"name": "C", "engine": "codex", "home": Path(td), "folder": td, "tasks": []}, time.time())
        self.assertEqual((row["left"], row["credits"], row["windows"]["monthly"]["used"]), (93, "12", 7))
