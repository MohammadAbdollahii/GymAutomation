"""Logic tests (no GUI needed): python -m unittest test_logic -v"""
import pathlib
import shutil
import sqlite3
import sys
import tempfile
import os
import unittest
from unittest import mock
import zipfile
from datetime import date, datetime, timedelta

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import backup
import db
import utils


def fresh(section="women"):
    """A brand-new empty section database in a temp folder."""
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="gym_test_"))
    db.BASE = tmp
    db.use_section(section)
    db.init_db()
    return tmp


def member(name, card, **extra):
    return db.save_member(None, dict(name=name, phone=extra.get("phone"), photo=None, card_id=card))


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = fresh()
        self.plan = db.list_plans()[0]
        db.save_plan(self.plan["id"], self.plan["name"], 30, 16, 1_000_000)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class TestDataFolder(unittest.TestCase):
    """The data folder must never follow the program's own (install or temporary) folder when packaged."""

    def test_rules(self):
        clean = {k: v for k, v in os.environ.items() if k not in ("GYM_DATA_DIR",)}
        with mock.patch.dict(os.environ, clean, clear=True):
            self.assertEqual(db._data_dir(), pathlib.Path(db.__file__).resolve().parent)       # from source
            with mock.patch.object(sys, "frozen", True, create=True), \
                    mock.patch.dict(os.environ, {"LOCALAPPDATA": r"C:\Users\x\AppData\Local"}):
                self.assertEqual(db._data_dir(), pathlib.Path(r"C:\Users\x\AppData\Local") / "GymManager")
            with mock.patch.dict(os.environ, {"GYM_DATA_DIR": "/some/where"}):
                self.assertEqual(db._data_dir(), pathlib.Path("/some/where"))


class TestDates(unittest.TestCase):
    def test_jalali(self):
        self.assertEqual(utils.to_jalali(date(2026, 11, 24)), (1405, 9, 3))
        self.assertEqual(utils.to_jalali(date(2025, 3, 21)), (1404, 1, 1))
        self.assertEqual(utils.to_jalali(date(2024, 3, 20)), (1403, 1, 1))

    def test_month_helpers(self):
        self.assertEqual(utils.shift_month(1405, 1, -1), (1404, 12))
        self.assertEqual(utils.month_length(1405, 1), 31)
        self.assertEqual(utils.month_length(1405, 9), 30)
        self.assertEqual(utils.month_length(1403, 12), 30)
        self.assertEqual(utils.month_length(1404, 12), 29)

    def test_jdt(self):
        self.assertEqual(utils.jdt("2026-11-24 14:32:00"), "۱۴۰۵/۰۹/۰۳ ۱۴:۳۲")
        self.assertEqual(utils.jdt("2026-11-24 14:32:00", time=False, digits=False), "1405/09/03")

    def test_jalali_to_gregorian(self):
        self.assertEqual(utils.jalali_to_gregorian(1405, 9, 3), date(2026, 11, 24))
        self.assertEqual(utils.jalali_to_gregorian(1404, 1, 1), date(2025, 3, 21))
        self.assertEqual(utils.jalali_to_gregorian(1403, 12, 30), date(2025, 3, 20))  # 1403 is a leap year
        d = date(2024, 1, 1)
        while d < date(2028, 1, 1):
            self.assertEqual(utils.jalali_to_gregorian(*utils.to_jalali(d)), d)
            d += timedelta(days=37)

    def test_parse_jalali_date(self):
        expected = date(2026, 11, 24)
        self.assertEqual(utils.parse_jalali_date("1405/09/03"), expected)
        self.assertEqual(utils.parse_jalali_date("۱۴۰۵/۹/۳"), expected)
        self.assertEqual(utils.parse_jalali_date(" 1405-09-03 "), expected)
        self.assertEqual(utils.parse_jalali_date("1405.09.03"), expected)
        for bad in ("", "1405/09", "1405/13/01", "1405/00/10", "1404/12/30", "1405/09/03/01", "abcd"):
            with self.assertRaises(ValueError, msg=bad):
                utils.parse_jalali_date(bad)

    def test_jalali_first_weekday(self):
        # Saturday-first index; 1405/01/01 was a Saturday, 1404/01/01 a Friday.
        self.assertEqual(utils.jalali_first_weekday(1405, 1), 0)
        self.assertEqual(utils.jalali_first_weekday(1404, 1), 6)
        self.assertEqual(utils.jalali_first_weekday(1405, 9), 1)   # Sunday
        self.assertEqual(utils.jalali_first_weekday(1405, 10), 3)  # Tuesday


class TestMembership(Base):
    def test_new_member_has_no_access_until_renewed(self):
        mid = member("الف", "c1")
        self.assertEqual(db.status_of(db.get_member(mid))[2], "expired")
        db.renew(mid, self.plan["id"], 1_000_000)
        m = db.get_member(mid)
        self.assertEqual((m["sessions_left"], m["debt"], db.status_of(m)[2]), (16, 0, "active"))
        self.assertEqual((m["expires"] - date.today()).days, 30)

    def test_discount_lowers_the_price_and_is_recorded(self):
        mid = member("الف", "c1")
        db.renew(mid, self.plan["id"], 800_000, discount=200_000)            # price 1,000,000
        m = db.get_member(mid)
        self.assertEqual(m["debt"], 0)
        payment = db.payments_of(mid)[0]
        self.assertEqual((payment["amount"], payment["discount"]), (800_000, 200_000))
        mid2 = member("ب", "c2")
        db.renew(mid2, self.plan["id"], 500_000, discount=200_000)           # still owes 300,000
        self.assertEqual(db.get_member(mid2)["debt"], 300_000)
        mid3 = member("ج", "c3")
        db.renew(mid3, self.plan["id"], 0, discount=5_000_000)               # discount cannot exceed the price
        self.assertEqual((db.get_member(mid3)["debt"], db.payments_of(mid3)[0]["discount"]), (0, 1_000_000))
        st = utils.revenue_stats(db.all_payments(), date.today())
        self.assertEqual(st["discounts_month"], 200_000 + 200_000 + 1_000_000)
        self.assertEqual(st["month"], 800_000 + 500_000 + 0)                 # revenue counts money actually paid

    def test_discount_column_is_added_to_an_old_database(self):
        mid = member("الف", "c1")
        db.renew(mid, self.plan["id"], 1_000_000)
        conn = sqlite3.connect(db.DB_PATH)
        conn.execute("ALTER TABLE payments DROP COLUMN discount")
        conn.commit(); conn.close()
        db.init_db()
        self.assertEqual(db.payments_of(mid)[0]["discount"], 0)

    def test_duplicate_card_rejected(self):
        member("الف", "c1")
        with self.assertRaises(sqlite3.IntegrityError):
            member("ب", "c1")

    def test_partial_payment_makes_debt_and_can_be_paid(self):
        mid = member("الف", "c1")
        db.renew(mid, self.plan["id"], 400_000)
        self.assertEqual(db.get_member(mid)["debt"], 600_000)
        self.assertEqual(db.status_of(db.get_member(mid))[2], "debt")
        db.renew(mid, None, 600_000)
        self.assertEqual(db.get_member(mid)["debt"], 0)
        self.assertEqual(len(db.payments_of(mid)), 2)

    def test_one_session_per_day(self):
        mid = member("الف", "c1")
        db.renew(mid, self.plan["id"], 1_000_000)
        db.log_visit(mid, "in"); db.log_visit(mid, "out"); db.log_visit(mid, "in")
        self.assertEqual(db.get_member(mid)["sessions_left"], 15)

    def test_early_renewal_carries_sessions_expired_renewal_does_not(self):
        mid = member("الف", "c1")
        db.renew(mid, self.plan["id"], 1_000_000)
        db.renew(mid, self.plan["id"], 1_000_000)
        m = db.get_member(mid)
        self.assertEqual((m["sessions_left"], (m["expires"] - date.today()).days), (32, 60))
        db._exec("UPDATE members SET expires=?, sessions_left=5 WHERE id=?",
                 ((date.today() - timedelta(days=3)).isoformat(), mid))
        db.renew(mid, self.plan["id"], 1_000_000)
        m = db.get_member(mid)
        self.assertEqual((m["sessions_left"], (m["expires"] - date.today()).days), (16, 30))

    def test_inactive_and_status_filters(self):
        a, b = member("الف", "c1"), member("ب", "c2")
        db.renew(a, self.plan["id"], 1_000_000)
        db.set_active(a, False)
        self.assertEqual(db.status_of(db.get_member(a))[2], "inactive")
        self.assertEqual([m["name"] for m in db.list_members("", "expired")], ["ب"])
        self.assertEqual([m["name"] for m in db.list_members("c2")], ["ب"])

    def test_inside_tracking(self):
        mid = member("الف", "c1")
        db.renew(mid, self.plan["id"], 1_000_000)
        db.log_visit(mid, "in")
        self.assertIn(mid, db.inside_ids())
        db.log_visit(mid, "out")
        self.assertNotIn(mid, db.inside_ids())


class TestAdjustmentsAndDebtLimit(Base):
    def test_manual_adjustment_is_applied_and_logged(self):
        mid = member("الف", "c1")
        db.renew(mid, self.plan["id"], 1_000_000)
        self.assertEqual(db.adjust_member(mid), [])
        changes = db.adjust_member(mid, sessions=3, days=5, debt=250_000)
        m = db.get_member(mid)
        self.assertEqual((m["sessions_left"], (m["expires"] - date.today()).days, m["debt"]), (3, 5, 250_000))
        self.assertEqual([c[0] for c in changes], ["sessions", "days", "debt"])
        self.assertEqual(len(db.adjustments_of(mid)), 3)
        self.assertEqual(db.adjust_member(mid, sessions=3), [])          # same value: nothing applied or logged
        self.assertEqual(len(db.adjustments_of(mid)), 3)
        with self.assertRaises(ValueError):
            db.adjust_member(mid, sessions=-1)

    def test_setting_days_revives_an_expired_member(self):
        mid = member("الف", "c1")
        db.renew(mid, self.plan["id"], 1_000_000)
        db._exec("UPDATE members SET expires=? WHERE id=?", ((date.today() - timedelta(days=4)).isoformat(), mid))
        self.assertEqual(db.status_of(db.get_member(mid))[2], "expired")
        db.adjust_member(mid, days=7)
        self.assertEqual(db.status_of(db.get_member(mid))[2], "active")

    def test_debt_limit(self):
        mid = member("الف", "c1")
        db.renew(mid, self.plan["id"], 1_000_000)
        ok = lambda: db.entry_denied_reason(db.get_member(mid))
        self.assertEqual(db.debt_limit(), 2_000_000)                     # default
        db.adjust_member(mid, debt=2_000_000)
        self.assertIsNone(ok())                                          # exactly at the limit is allowed
        db.adjust_member(mid, debt=2_000_001)
        self.assertIn("بدهی", ok())
        db.set_setting("debt_limit", "3000000")
        self.assertIsNone(ok())                                          # limit changed in settings
        db.set_setting("debt_limit", "0")
        self.assertIn("بدهی", ok())                                      # 0 = any debt blocks entry

    def test_other_entry_rules(self):
        mid = member("الف", "c1")
        reason = lambda: db.entry_denied_reason(db.get_member(mid))
        self.assertIn("منقضی", reason())
        db.renew(mid, self.plan["id"], 1_000_000)
        self.assertIsNone(reason())
        db.set_active(mid, False)
        self.assertIn("غیرفعال", reason())
        db.set_active(mid, True)
        db.adjust_member(mid, sessions=1)
        db.log_visit(mid, "in")                                          # uses the last session
        self.assertIsNone(reason())                                      # coming back the same day is still fine
        db._exec("DELETE FROM visits")
        self.assertIn("جلسه", reason())                                  # next day with 0 sessions is refused


class TestGuests(Base):
    def test_guest_flow(self):
        g1, _ = db.add_guest("", "", 150_000)
        g2, _ = db.add_guest("سارا", "0912", 0)
        g3, _ = db.add_guest("", "0912", 150_000)
        self.assertEqual(g2, g3)                              # same phone is the same guest
        self.assertEqual(db.list_members(), [])               # guests never show in the members list
        self.assertEqual({g1, g2}, db.inside_ids())
        self.assertEqual([p["amount"] for p in db.all_payments()], [150_000, 150_000])   # free trial has no payment
        db._exec("UPDATE visits SET at=? WHERE member_id=?",
                 ((datetime.now() - timedelta(hours=3)).strftime("%Y-%m-%d %H:%M:%S"), g1))
        self.assertNotIn(g1, db.inside_ids())                 # outside the 2h guest window
        db.log_visit(g2, "out")
        self.assertNotIn(g2, db.inside_ids())                 # manual exit works for guests


class TestStats(Base):
    def test_visit_stats(self):
        today = date.today().isoformat()
        a, b = member("الف", "c1"), member("ب", "c2")
        ev = lambda mid, kind, hhmm: db._exec("INSERT INTO visits (member_id, kind, at) VALUES (?,?,?)",
                                              (mid, kind, f"{today} {hhmm}:00"))
        ev(a, "in", "18:05"); ev(a, "out", "19:35")        # 90 min, arrives in the same hour as b
        ev(b, "in", "18:00"); ev(b, "in", "18:10"); ev(b, "out", "19:00")
        g, _ = db.add_guest("", "", 0)
        db._exec("UPDATE visits SET at=? WHERE member_id=?", (f"{today} 16:00:00", g))
        ev(g, "out", "16:45")
        rows = db.visits_between(today, (date.today() + timedelta(days=1)).isoformat())
        st = utils.visit_stats(rows, 1)
        self.assertEqual((st["total"], st["unique"], st["guests"]), (3, 2, 1))
        self.assertEqual(st["peak_hour"], 18)
        self.assertEqual(round(st["stay"]["members"][0]), 75)
        self.assertEqual(round(st["stay"]["guests"][0]), 45)
        self.assertEqual(utils.visit_stats([], 7)["peak_hour"], None)

    def test_revenue_stats(self):
        mid = member("الف", "c1")
        plan = self.plan
        db.renew(mid, plan["id"], 1_000_000)
        for days_ago, amount in ((20, 500_000), (40, 700_000)):
            db._exec("INSERT INTO payments (member_id, plan, amount, at) VALUES (?,?,?,?)",
                     (mid, plan["name"], amount, (date.today() - timedelta(days=days_ago)).isoformat() + " 10:00:00"))
        st = utils.revenue_stats(db.all_payments(), date.today())
        self.assertEqual(st["today"], 1_000_000)
        self.assertEqual(len(st["months"]), 6)
        self.assertEqual(sum(v for _, v in st["months"]), 2_200_000)
        self.assertEqual(len(st["cur_cum"]), utils.to_jalali(date.today())[2])


class TestSecurity(Base):
    def test_accounting_pin(self):
        self.assertFalse(db.has_pin())
        db.set_pin("1234")
        self.assertTrue(db.check_pin("1234") and not db.check_pin("0000"))
        db.reset_pin()
        self.assertFalse(db.has_pin())

    def test_sections_are_isolated(self):
        db.set_login("women-pw")
        member("زن", "w1")
        db.use_section("men"); db.init_db(); db.set_login("men-pw")
        self.assertEqual(db.list_members(), [])
        self.assertTrue(db.check_login("men-pw") and not db.check_login("women-pw"))
        db.use_section("women")
        self.assertEqual([m["name"] for m in db.list_members()], ["زن"])

    def test_change_login_needs_old_password(self):
        db.set_login("women-pw")
        db.use_section("men"); db.init_db(); db.set_login("men-pw")
        db.use_section("women")
        with self.assertRaises(ValueError):
            db.change_login("men", "women-pw", "abcd")
        with self.assertRaises(ValueError):
            db.change_login("men", "men-pw", "ab")
        db.change_login("men", "men-pw", "abcd")
        db.use_section("men")
        self.assertTrue(db.check_login("abcd") and not db.check_login("men-pw"))
        with self.assertRaises(ValueError):
            db.change_login("nowhere", "x", "abcd")

    def test_legacy_adoption(self):
        (db.BASE / "gym.db").write_bytes(b"")
        shutil.move(str(db.DB_PATH), str(db.BASE / "gym.db"))      # pretend this is the old single database
        mid = None
        db.use_section("women")
        self.assertTrue(db.legacy_exists())
        db.adopt_legacy(); db.init_db()
        self.assertFalse(db.legacy_exists())


class TestForgottenPassword(Base):
    def test_recovery_key_resets_password_and_keeps_data(self):
        db.set_login("old1")
        member("الف", "c1")
        code = db.make_recovery_code()
        self.assertEqual(len(code), 19)
        self.assertTrue(db.has_recovery())
        self.assertTrue(db.check_recovery(code.lower().replace("-", " ")))       # typing style does not matter
        self.assertFalse(db.check_recovery("AAAA-AAAA-AAAA-AAAA"))
        with self.assertRaises(ValueError):
            db.recover_login("WRONG-KEY", "abcd")
        with self.assertRaises(ValueError):
            db.recover_login(code, "ab")
        self.assertTrue(db.check_recovery(code))                                   # a refused attempt does not burn the key
        new_code = db.recover_login(code, "new1pw")
        self.assertTrue(db.check_login("new1pw") and not db.check_login("old1"))
        self.assertNotEqual(new_code, code)
        self.assertFalse(db.check_recovery(code))                                  # single use
        self.assertTrue(db.check_recovery(new_code))
        self.assertEqual(len(db.list_members()), 1)

    def test_command_line_reset_keeps_data(self):
        db.set_login("old1")
        member("الف", "c1")
        db.reset_login()
        self.assertFalse(db.has_login())
        self.assertEqual(len(db.list_members()), 1)


class TestBackupFolder(Base):
    def test_default_folder_is_backup_per_section(self):
        self.assertEqual(backup.target_folder(), self.tmp / "backup" / "women")
        db.set_setting("backup_folder", str(self.tmp / "usb"))
        self.assertEqual(backup.target_folder(), self.tmp / "usb")                 # a chosen folder still wins
        db.set_setting("backup_folder", "")
        self.assertEqual(backup.target_folder(), self.tmp / "backup" / "women")

    def test_auto_backup_is_on_by_default_and_can_be_turned_off(self):
        z = backup.auto_backup()
        self.assertEqual(z.parent, self.tmp / "backup" / "women")
        db.set_setting("auto_backup", "0")
        self.assertIsNone(backup.auto_backup())

    def test_safety_copies_stay_inside_backup_and_are_not_pruned(self):
        self.assertEqual(backup.safety_folder("before-reset"), self.tmp / "backup" / "women" / "before-reset")
        z = backup.make_backup(backup.target_folder())
        backup.restore(z)
        self.assertEqual(len(list(backup.safety_folder("before-restore").glob("*.zip"))), 1)


class TestBackupResetBranding(Base):
    def setUp(self):
        super().setUp()
        db.set_login("pw"); db.set_pin("1234")
        self.mid = member("الف", "c1")
        db.renew(self.mid, self.plan["id"], 1_000_000)
        db.log_visit(self.mid, "in")
        (db.PHOTO_DIR / "p.jpg").write_bytes(b"photo")
        (db.BASE / "logos").mkdir(exist_ok=True)
        (db.BASE / "logos" / "l.png").write_bytes(b"logo")
        db.set_setting("logo_file", "l.png")

    def test_backup_roundtrip_with_photo_and_logo(self):
        z = backup.make_backup(self.tmp / "out")
        self.assertEqual(sorted(zipfile.ZipFile(z).namelist()), ["gym.db", "logos/l.png", "photos/p.jpg"])
        db._exec("DELETE FROM members"); (db.PHOTO_DIR / "p.jpg").unlink(); (db.BASE / "logos" / "l.png").unlink()
        backup.restore(z)
        self.assertEqual(len(db.list_members()), 1)
        self.assertTrue((db.PHOTO_DIR / "p.jpg").exists() and (db.BASE / "logos" / "l.png").exists())

    def test_backup_prune_and_bad_files(self):
        backup.KEEP = 3
        out = self.tmp / "out"; out.mkdir()
        for i in range(5):
            (out / f"gym-backup-women-2020010{i}-000000.zip").write_bytes(b"x")
        backup.make_backup(out)
        self.assertEqual(len(list(out.glob("gym-backup-women-*.zip"))), 3)
        backup.KEEP = 30
        bad = self.tmp / "bad.zip"; bad.write_bytes(b"nope")
        with self.assertRaises(ValueError):
            backup.restore(bad)

    def test_other_sections_backup_is_refused(self):
        db.use_section("men"); db.init_db()
        z_men = backup.make_backup(self.tmp / "out")
        db.use_section("women")
        with self.assertRaises(ValueError):
            backup.restore(z_men)

    def test_reset_keeps_settings_and_other_section(self):
        db.use_section("men"); db.init_db(); member("آقا", "m1")
        db.use_section("women")
        counts = db.data_counts()
        self.assertEqual((counts["members"], counts["visits"], counts["payments"]), (1, 1, 1))
        db.reset_data()
        self.assertEqual(db.data_counts(), {"members": 0, "guests": 0, "visits": 0, "payments": 0})
        self.assertEqual(list(db.PHOTO_DIR.iterdir()), [])
        self.assertTrue(db.check_login("pw") and db.check_pin("1234") and len(db.list_plans()) == 2)
        self.assertEqual(member("جدید", "n1"), 1)                  # ids restart
        db.use_section("men")
        self.assertEqual(len(db.list_members()), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)