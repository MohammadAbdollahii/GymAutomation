"""Headless smoke test of the whole app (no window appears).
Run on the PC that has PySide6 installed:   python smoke_test_gui.py
It builds every page, runs the main flows against a temporary database and prints OK / FAIL per step.
It never touches your real data (everything happens in a temp folder)."""
import os
import pathlib
import shutil
import sys
import tempfile
import traceback

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics, QPixmap
from PySide6.QtWidgets import QApplication

import backup
import branding
import db
import gym_reception as app
import login_page
import reports_page
import settings_page
import widgets
from login_page import SectionLogin

results = []


class Skip(Exception):
    pass


class _NoDialog:
    """Stands in for the modal recovery-key dialog so the test never waits for a click."""

    def __init__(self, *args, **kwargs):
        pass

    def exec(self):
        return 0


login_page.RecoveryCodeDialog = _NoDialog


def step(title):
    def run(fn):
        try:
            fn()
            results.append((title, True, ""))
        except Skip as why:
            results.append((title, None, str(why)))
        except Exception:
            results.append((title, False, traceback.format_exc()))
        return fn
    return run


def check(condition, message):
    if not condition:
        raise AssertionError(message)


tmp = pathlib.Path(tempfile.mkdtemp(prefix="gym_smoke_"))
db.BASE = tmp
qapp = QApplication([])
qapp.setLayoutDirection(Qt.RightToLeft)
qapp.setStyleSheet(app.QSS)
db.use_section("women")
db.init_db()
db.set_login("1234")
db.set_pin("9999")
for plan in db.list_plans():
    db.save_plan(plan["id"], plan["name"], plan["days"], plan["sessions"], 1_000_000)
state = {}


@step("logo files are in place (assets/logo.png and assets/app.ico next to the .py files)")
def _():
    check(branding.assets_ok(), f"missing: put the 'assets' folder (logo.png, app.ico) in {branding.ASSETS.parent}")


@step("main window opens and every page can be shown and painted")
def _():
    window = app.MainWindow("بانوان")
    window.show()
    state["w"] = window
    for index in range(len(window.PAGES)):
        window.go(index)
        qapp.processEvents()
        window.grab()


window = state.get("w")
pages = {name: window.stack.widget(i) for i, name in enumerate(("reception", "dashboard", "members", "plans", "accounting", "traffic", "reports", "settings"))} if window else {}


@step("plans page: add, edit, deactivate")
def _():
    plans = pages["plans"]
    plans.new_plan()
    plans.name.setText("سه‌ماهه ۴۸ جلسه"); plans.days.setValue(90); plans.sessions.setValue(48); plans.price.setValue(2_500_000)
    plans.save()
    check(any(p["name"] == "سه‌ماهه ۴۸ جلسه" for p in db.list_plans()), "plan not saved")
    plans.toggle_active()
    check(not db.get_plan(plans.current_id)["active"], "plan not deactivated")


@step("members page: create, search, every filter, edit, deactivate")
def _():
    members = pages["members"]
    members.renew = lambda: None            # skip the modal renewal dialog
    members.new_member()
    members.name.setText("مریم تست"); members.phone.setText("0912"); members.card_id.setText("T1")
    members.save()
    state["member_id"] = members.current_id
    check(state["member_id"], "member not created")
    members.search.setText("مریم"); qapp.processEvents()
    check(members.table.rowCount() == 1, "search failed")
    members.search.setText("")
    for i in range(members.filter.count()):
        members.filter.setCurrentIndex(i)
    members.filter.setCurrentIndex(0)
    members.show_member(state["member_id"])
    members.toggle_active(); members.toggle_active()
    members.hist_mode.setCurrentIndex(1); members.hist_mode.setCurrentIndex(0)


@step("renewal dialog builds and returns the chosen plan and amount")
def _():
    dialog = app.RenewDialog(db.get_member(state["member_id"]))
    dialog.confirm()
    plan_id, paid = dialog.choice
    check(plan_id is not None and paid == dialog.price(), "unexpected choice")
    db.renew(state["member_id"], plan_id, paid)
    check(db.get_member(state["member_id"])["sessions_left"] > 0, "renewal did not give sessions")


@step("renewal dialog: percent and amount discounts, debt-only payment")
def _():
    member_id = db.save_member(None, dict(name="تخفیف تست", phone=None, photo=None, card_id="D1"))
    dialog = app.RenewDialog(db.get_member(member_id))
    price = dialog.price()
    check(price > 0, "plan price should be set")
    dialog.unit.setCurrentIndex(1); dialog.discount.setValue(10)
    check(dialog.discount_amount() == round(price * 0.10), "10% discount wrong")
    check(dialog.paid.value() == dialog.effective_price(), "paid should default to the discounted price")
    dialog.unit.setCurrentIndex(0); dialog.discount.setValue(price + 5_000_000)
    check(dialog.discount_amount() == price, "discount must be capped at the price")
    dialog.discount.setValue(100_000)
    check(dialog.effective_price() == price - 100_000, "amount discount wrong")
    dialog.confirm()
    plan_id, paid = dialog.choice
    db.renew(member_id, plan_id, paid, dialog.discount_amount())
    check(db.payments_of(member_id)[0]["discount"] == 100_000, "discount not stored")
    debt_only = app.RenewDialog(db.get_member(member_id))
    debt_only.plan.setCurrentIndex(0)
    check(not debt_only.discount.isEnabled(), "discount should be off for a debt-only payment")


@step("reception: enter, exit, unknown card, expired card, no sessions")
def _():
    reception = pages["reception"]
    scan = lambda code: (reception.scan.setText(code), reception.on_scan())
    scan("T1")
    check(reception.banner.text() == "ورود مجاز است", f"entry: {reception.banner.text()}")
    scan("T1")
    check(reception.banner.text() == "خروج ثبت شد", f"exit: {reception.banner.text()}")
    scan("NOPE")
    check("ثبت نشده" in reception.banner.text(), "unknown card not rejected")
    expired = db.save_member(None, dict(name="منقضی", phone=None, photo=None, card_id="T2"))
    scan("T2")
    check("منقضی" in reception.banner.text(), "expired card not rejected")
    db.renew(expired, db.list_plans()[0]["id"], 1_000_000)
    db._exec("UPDATE members SET sessions_left=0 WHERE id=?", (expired,))
    scan("T2")
    check("جلسه" in reception.banner.text(), "no-sessions card not rejected")
    reception.grab()


@step("manual correction of sessions, days and debt from the member page, and the debt limit at the door")
def _():
    members, reception = pages["members"], pages["reception"]
    members.show_member(state["member_id"])
    check(members.adjust_box.isVisible() or not members.isVisible(), "correction box not shown")
    members.adj_sessions.setValue(4); members.adj_days.setValue(9); members.adj_debt.setValue(1_500_000)
    members.save()
    m = db.get_member(state["member_id"])
    check(m["sessions_left"] == 4 and m["debt"] == 1_500_000, "manual correction not saved")
    members.hist_mode.setCurrentIndex(2)
    check(members.history.count() >= 3, "corrections missing from the history list")
    members.hist_mode.setCurrentIndex(0)
    db._exec("DELETE FROM visits WHERE member_id=?", (state["member_id"],))
    reception.scan.setText("T1"); reception.on_scan()
    check(reception.banner.text() == "ورود مجاز است", "debt below the limit should be allowed")
    db.log_visit(state["member_id"], "out")
    db.adjust_member(state["member_id"], debt=2_500_000)
    reception.scan.setText("T1"); reception.on_scan()
    check("بدهی" in reception.banner.text(), "debt above the limit should be refused")
    db.adjust_member(state["member_id"], debt=0)
    db._exec("DELETE FROM visits WHERE member_id=?", (state["member_id"],))


@step("guest dialog builds; guest entry shows on the dashboard and can be checked out")
def _():
    app.GuestDialog()
    guest_id, _name = db.add_guest("مهمان تست", "0935", 100_000)
    pages["reception"].update_count()
    dashboard = pages["dashboard"]
    dashboard.refresh()
    inside = dashboard.lists["inside"]
    check(inside.count() >= 1, "guest missing from inside list")
    inside.setCurrentRow(0)
    dashboard.checkout()
    check(guest_id not in db.inside_ids(), "manual checkout failed")


@step("dashboard refresh keeps the selection")
def _():
    reception = pages["reception"]
    reception.scan.setText("T1"); reception.on_scan()
    dashboard = pages["dashboard"]
    dashboard.refresh()
    dashboard.lists["inside"].setCurrentRow(0)
    chosen = dashboard.lists["inside"].currentItem().text()
    dashboard.refresh()
    current = dashboard.lists["inside"].currentItem()
    check(current is not None and current.text() == chosen, "selection lost after refresh")


@step("accounting: locked, wrong password, right password, charts paint")
def _():
    accounting = pages["accounting"]
    window.go(4)
    accounting.lock()
    check(accounting.stack.currentIndex() == 0, "not locked")
    accounting.pin1.setText("0000"); accounting.submit()
    check(accounting.stack.currentIndex() == 0, "wrong password accepted")
    accounting.pin1.setText("9999"); accounting.submit()
    check(accounting.stack.currentIndex() == 1, "right password rejected")
    qapp.processEvents()
    accounting.grab()
    window.go(0)
    check(accounting.stack.currentIndex() == 0, "did not re-lock when leaving")


@step("reports: every period, both tables, CSV writer, charts paint")
def _():
    reports = pages["reports"]
    window.go(6)
    for i in range(reports.period.count()):
        reports.period.setCurrentIndex(i)
        for mode in (0, 1):
            reports.mode.setCurrentIndex(mode)
    reports.grab()
    target = tmp / "out.csv"
    reports_page.write_csv(target, ["a", "b"], [(1, "ب")])
    check("ب" in target.read_text(encoding="utf-8-sig"), "csv content")


@step("traffic report: custom Jalali range, invalid range, empty day and export rows")
def _():
    from datetime import date as _date
    from utils import fa as _fa, format_jalali as _format_jalali

    traffic = pages["traffic"]
    window.go(5)
    check(traffic.rows, "traffic report should show recent visits by default")
    check(traffic.table.rowCount() == len(traffic.rows), "traffic table out of sync with rows")

    traffic.start_edit.setText("1405/01/10"); traffic.end_edit.setText("1405/01/01"); traffic.refresh()
    check("بعد از تاریخ پایان" in traffic.msg.text(), f"start-after-end not rejected: {traffic.msg.text()}")

    traffic.start_edit.setText("1404/12/30"); traffic.end_edit.setText("1405/01/01"); traffic.refresh()
    check("تاریخ شروع" in traffic.msg.text(), f"invalid Jalali date not rejected: {traffic.msg.text()}")

    traffic.start_edit.setText("۱۴۰۵/۰۱/۰۱"); traffic.end_edit.setText("۱۴۰۵/۰۱/۰۱"); traffic.refresh()
    check(traffic.table.rowCount() == 0 and traffic.rows == [], "past empty day should have no rows")
    check(traffic.msg.text() == "", "empty day should not be an error")

    today_text = _fa(_format_jalali(_date.today()))
    traffic.start_edit.setText(today_text); traffic.end_edit.setText(today_text); traffic.refresh()
    check(traffic.rows and traffic.table.rowCount() == len(traffic.rows), "today's visits missing")

    captured = {}
    traffic.save_csv = lambda default_name, header, rows: captured.update(
        default_name=default_name, header=header, rows=rows)
    traffic.export_report()
    check(captured.get("header") == ["تاریخ", "ساعت", "نام", "شماره کارت", "نوع تردد"], "traffic export header")
    check(len(captured.get("rows", [])) == len(traffic.rows), "traffic export row count")
    today_name = _format_jalali(_date.today()).replace("/", "-")
    check(captured.get("default_name") == f"gym-traffic-{today_name}_{today_name}.csv",
          f"traffic export default name: {captured.get('default_name')}")

    # Calendar picker: open, go to next month, pick day 1 -> field fills with Persian digits and closes.
    from PySide6.QtWidgets import QPushButton as _QPushButton

    traffic.start_edit.setText("1405/01/01"); traffic.end_edit.setText("1405/01/31"); traffic.refresh()
    traffic.start_edit.show_calendar(); qapp.processEvents()
    popup = traffic.start_edit.calendar
    check(popup is not None and popup.isVisible(), "calendar popup did not open")
    popup.findChild(_QPushButton, "jalaliNext").click(); qapp.processEvents()
    day_one = next(b for b in popup.findChildren(_QPushButton)
                   if b.objectName() == "jalaliDay" and b.property("day") == 1)
    day_one.click(); qapp.processEvents()
    check(traffic.start_edit.text() == "۱۴۰۵/۰۲/۰۱", f"calendar pick failed: {traffic.start_edit.text()}")
    check(not popup.isVisible(), "calendar popup should close after picking a day")

    # Typing a date by hand still works after using the calendar.
    traffic.start_edit.setText("1405/01/15"); traffic.refresh()
    check(traffic.msg.text() == "", f"typed date rejected: {traffic.msg.text()}")
    traffic.grab()


@step("settings: save values, change both section passwords, dialogs build, logo set/reset")
def _():
    settings = pages["settings"]
    window.go(7)
    settings.club_name.setText("باشگاه تست " * 6); settings.save_club()
    settings.seconds.setValue(7); settings.save_seconds()
    settings.guest_price.setValue(120_000); settings.save_guest()
    settings.debt_limit.setValue(3_000_000); settings.save_seconds()
    check(db.debt_limit() == 3_000_000, "debt limit not saved")
    check(db.get_setting("reset_seconds") == "7" and db.get_setting("guest_price") == "120000", "settings not saved")
    fields, _btn, _msg = settings.sp["women"]
    for field, text in zip(fields, ("1234", "5678", "5678")):
        field.setText(text)
    settings.change_section_password("women")
    check(db.check_login("5678"), "women password not changed")
    settings_page.ResetDialog()
    pix = QPixmap(64, 64); pix.fill(Qt.yellow)
    logo = tmp / "logo.png"; pix.save(str(logo))
    branding.set_custom_logo(str(logo)); settings.refresh(); window.apply_logo()
    branding.clear_custom_logo(); settings.refresh()


@step("long club name slides, short one stays put, both paint")
def _():
    # Persian text: only direction detection and painting (offscreen Qt cannot measure Persian glyphs reliably)
    persian = widgets.MarqueeLabel("نام خیلی خیلی بلند باشگاه برای آزمایش حرکت متن")
    check(persian._is_rtl(), "Persian text should be detected as right-to-left")
    persian.resize(120, 30); persian.show(); persian.grab()
    # Latin text can be measured offscreen, so the sliding logic is checked with it
    label = widgets.MarqueeLabel("PADRA GYM FITNESS CLUB " * 4)
    label.resize(120, 30); label.show()
    if QFontMetrics(label.font()).horizontalAdvance("PADRA") == 0:
        raise Skip("offscreen Qt has no usable fonts on this PC, so text width is 0 and sliding cannot be measured here")
    check(label._overflow() > 0, f"long text should overflow (text {label._text_width()}px, box {label.width()}px)")
    check(label._timer.isActive(), "long text should start sliding")
    for _i in range(400):
        label._tick()
    label.grab()
    label.setText("PADRA")
    label.grab()
    check(label._overflow() == 0 and not label._timer.isActive(),
          f"short text should not slide (text {label._text_width()}px, box {label.width()}px)")


@step("backup, reset, restore")
def _():
    before = db.data_counts()
    path = backup.make_backup(tmp / "bk")
    db.reset_data()
    check(db.data_counts()["members"] == 0, "reset left members behind")
    backup.restore(path)
    check(db.data_counts() == before, "restore did not bring the data back")
    pages["dashboard"].refresh(); pages["members"].refresh()


@step("start screen: first-time password, wrong password, lockout, correct password")
def _():
    login = SectionLogin()
    entered = []
    login.entered.connect(entered.append)
    login.choose("men")
    check(login.first_time, "men section should be first-time")
    login.pw1.setText("ab"); login.pw2.setText("ab"); login.submit()
    check(not entered, "short password accepted")
    login.pw1.setText("abcd"); login.pw2.setText("abcd"); login.submit()
    check(entered == ["men"], "first-time login failed")
    login.reset(); login.choose("men")
    check(not login.first_time, "should ask for the existing password now")
    for _i in range(5):
        login.pw1.setText("wrong"); login.submit()
    check(not login.btn.isEnabled(), "no lockout after 5 wrong passwords")
    login.unlock_timer.stop(); login.unlock_form()
    login.pw1.setText("abcd"); login.submit()
    check(entered == ["men", "men"], "correct password rejected")
    login.grab()
    db.use_section("women")


@step("forgot password: the recovery key sets a new password and keeps the data")
def _():
    db.use_section("men")
    db.init_db()
    code = db.make_recovery_code()
    login = SectionLogin()
    entered = []
    login.entered.connect(entered.append)
    login.choose("men")
    login.show_recover()
    check(login.stack.currentIndex() == 2, "recovery page not shown")
    login.code.setText("WRONG-WRONG-WRONG-WRON"); login.new1.setText("wxyz"); login.new2.setText("wxyz")
    login.submit_recover()
    check(not entered, "wrong key accepted")
    login.code.setText(code); login.submit_recover()
    check(entered == ["men"] and db.check_login("wxyz"), "recovery failed")
    login.grab()
    db.use_section("women")


if window:
    window.close()
qapp.processEvents()
shutil.rmtree(tmp, ignore_errors=True)

failed = [r for r in results if r[1] is False]
skipped = [r for r in results if r[1] is None]
for title, ok, detail in results:
    print(("OK    " if ok else "SKIP  " if ok is None else "FAIL  ") + title)
    if ok is not True and detail:
        print("      " + detail.strip().replace("\n", "\n      "))
passed = len(results) - len(failed) - len(skipped)
print(f"\n{passed}/{len(results)} steps passed, {len(skipped)} skipped, {len(failed)} failed")
sys.exit(1 if failed else 0)