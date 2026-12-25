import shutil
import sqlite3
import sys
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

import qtawesome as qta
import branding
import db
from accounting_page import AccountingPage
from dashboard_page import DashboardPage
from utils import jdt
from widgets import MarqueeLabel, polish_combo, polish_spin, set_status
import backup
from login_page import SectionLogin
from reports_page import ReportsPage
from settings_page import DEFAULT_CLUB_NAME, SettingsPage
from traffic_report_page import TrafficReportPage
from PySide6.QtCore import Qt, QSize, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPalette, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QComboBox, QDialog, QFileDialog,
    QFormLayout, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QPushButton, QSpinBox,
    QStackedWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

QSS = """

QWidget { background:#0C0C0E; color:#F5F5F0; font-size:14px;
    selection-background-color:#FFC400; selection-color:#141414; }
QDialog { background:#141418; }
QLabel { background:transparent; }
MarqueeLabel { background:transparent; }
QScrollArea { background:transparent; border:none; }
QScrollArea > QWidget > QWidget { background:transparent; }
#sidebar { background:qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #17171C, stop:1 #0F0F12);
    border-left:1px solid #34343C; }
#brandRow { background:transparent; }
QWidget#plain { background:transparent; }
QWidget#loginBackdrop { background:qradialgradient(cx:0.5, cy:0.32, radius:0.95, fx:0.5, fy:0.22,
    stop:0 #292118, stop:0.42 #151517, stop:1 #090909); }
#brand { font-size:16px; font-weight:700; }
QFrame#separator { background:#2E2E35; border:none; max-height:1px; }
QPushButton { border-radius:10px; }
QPushButton:focus { outline:none; }
QPushButton[nav="true"] { background:transparent; border:1px solid transparent; border-radius:10px;
    padding:0; text-align:right; }
QPushButton[nav="true"] QLabel { font-weight:600; }
QPushButton[nav="true"]:hover { background:#26262D; }
QPushButton[nav="true"]:checked { background:qlineargradient(x1:0, y1:0, x2:1, y2:0,
    stop:0 #3D3200, stop:1 #2A2300); border:1px solid #6B5310; }
QPushButton[nav="true"]:pressed { background:#1D1B12; }
QPushButton[nav="true"]:focus { border-color:#FFC400; }
QFrame#card { background:qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #212128, stop:1 #17171B);
    border:1px solid #34343C; border-radius:14px; }
QFrame#tile { background:#111114; border:1px solid #2B2B31; border-radius:12px; }
QLabel#tileTitle { color:#B5B5BE; font-size:12px; font-weight:600; }
QLabel#tileValue { font-size:16px; font-weight:700; }
QLabel#muted { color:#B5B5BE; }
QLabel#errorLabel { color:#FF9A9A; background:#2A1517; border:1px solid #6E2A30;
    border-radius:8px; padding:7px 10px; }
QLabel#pageTitle { font-size:21px; font-weight:700; }
QLabel#sectionTitle { color:#F5F5F0; font-size:15px; font-weight:700;
    border-right:3px solid #FFC400; padding:2px 10px 2px 0; }
QLabel#statusPill { color:#D9D9DF; background:#17171B; border:1px solid #34343C;
    border-radius:16px; padding:7px 12px; font-weight:600; }
QLabel#avatar { background:qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #30303A, stop:1 #1E1E24);
    border:1px solid #4A4A55; border-radius:32px; font-size:20px; font-weight:700; }
QLabel#memberName { font-size:19px; font-weight:700; }
QLabel#banner { border:1px solid transparent; border-radius:12px; padding:14px 16px;
    font-size:17px; font-weight:700; }
QLabel#banner[state="idle"]   { background:#24242A; border-color:#3A3A42; color:#C9C9D1; }
QLabel#banner[state="ok"]     { background:#0E2E1B; border-color:#256644; color:#6EE7A0; }
QLabel#banner[state="out"]    { background:#122A42; border-color:#2D5B85; color:#7DB8FF; }
QLabel#banner[state="denied"] { background:#36171A; border-color:#7A2B31; color:#FF9A9A; }
QLineEdit, QComboBox, QSpinBox { background:#141419; border:1px solid #34343C; border-radius:10px;
    padding:8px 12px; min-height:22px; color:#F5F5F0; }
QLineEdit:hover, QComboBox:hover, QSpinBox:hover { border-color:#4B4B56; }
QLineEdit:focus, QComboBox:focus, QSpinBox:focus { border-color:#F5C518; background:#18181F; }
QLineEdit#scanField { font-size:17px; font-weight:600; padding:15px 16px; border-radius:12px; }
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled { background:#111113; color:#777780;
    border-color:#2A2A30; }
QComboBox { padding-right:12px; }
QComboBox QAbstractItemView { background:#1B1B20; border:1px solid #3F3F48; border-radius:10px;
    padding:4px; selection-background-color:#3D3200; selection-color:#FFD84D; outline:none; }
QComboBox QAbstractItemView::item { padding:7px 10px; border-radius:6px; }
QComboBox QAbstractItemView::item:hover { background:#26262D; }
QPushButton[action="true"] { background:qlineargradient(x1:0, y1:0, x2:0, y2:1,
    stop:0 #26262D, stop:1 #1A1A1F); border:1px solid #3A3A43; border-radius:10px;
    padding:8px 18px; color:#F5F5F0; font-weight:600; max-width:340px; }
QPushButton[action="true"]:hover { background:#2E2E36; border-color:#FFC400; }
QPushButton[action="true"]:focus { border-color:#FFC400; }
QPushButton[action="true"]:pressed { background:#17171B; }
QPushButton[action="true"]:disabled { background:#141416; color:#66666E; border-color:#2B2B31; }
QPushButton[primary="true"] { background:qlineargradient(x1:0, y1:0, x2:0, y2:1,
    stop:0 #FFD84D, stop:1 #FFB300); color:#171300; border:1px solid #FFD84D;
    border-radius:10px; padding:9px 22px; font-weight:700; max-width:360px; }
QPushButton[primary="true"]:hover { background:qlineargradient(x1:0, y1:0, x2:0, y2:1,
    stop:0 #FFE27A, stop:1 #FFC400); }
QPushButton[primary="true"]:pressed { background:#E0A800; }
QPushButton[primary="true"]:disabled { background:#2A2A2E; color:#777780; border-color:#34343C; }
QPushButton[danger="true"] { background:#2A1517; color:#FF9A9A; border:1px solid #6E2A30;
    border-radius:10px; padding:8px 18px; font-weight:600; max-width:340px; }
QPushButton[danger="true"]:hover { background:#3A1B1E; border-color:#A33B42; }
QPushButton[danger="true"]:pressed { background:#241114; }
QPushButton[danger="true"]:disabled { background:transparent; color:#66666E; border-color:#34343C; }
QPushButton#forgotButton { background:transparent; border:none; color:#FFC400; padding:6px 10px; }
QPushButton#forgotButton:hover { color:#FFD84D; text-decoration:underline; }
QListWidget, QTableWidget { background:transparent; border:none; outline:none; color:#F5F5F0;
    alternate-background-color:#1D1D22; }
QListWidget::viewport, QTableWidget::viewport { background:transparent; }
QListWidget::item { padding:10px 8px; border-bottom:1px solid #2B2B31; border-radius:8px; }
QListWidget::item:hover { background:#26262D; }
QListWidget::item:selected, QListWidget::item:selected:!active { background:#3D3200; color:#FFD84D; }
QTableWidget::item { padding:8px; border-bottom:1px solid #2B2B31; }
QTableWidget::item:hover { background:#26262D; }
QTableWidget::item:selected, QTableWidget::item:selected:!active { background:#3D3200; color:#FFD84D; }
QHeaderView { background:transparent; }
QHeaderView::section { background:#222228; color:#C9C9D1; border:none; border-bottom:1px solid #3A3A43;
    padding:9px 8px; font-weight:700; }
QTableCornerButton::section { background:#222228; border:none; }
QCheckBox { background:transparent; spacing:8px; padding:4px 0; }
QCheckBox::indicator { width:18px; height:18px; border-radius:5px; border:1px solid #8A8A94;
    background:#17171B; }
QCheckBox::indicator:hover { border-color:#FFC400; }
QCheckBox::indicator:checked { background:#FFC400; border-color:#FFC400; }
QCheckBox::indicator:checked:hover { background:#FFD84D; }
QCheckBox::indicator:disabled { background:#17171B; border-color:#4A4A52; }
QCheckBox:disabled { color:#777780; }
QScrollBar:vertical { background:transparent; width:10px; margin:0; }
QScrollBar::handle:vertical { background:#34343C; border-radius:5px; min-height:24px; }
QScrollBar::handle:vertical:hover { background:#55555F; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }
QScrollBar:horizontal { background:transparent; height:10px; margin:0; }
QScrollBar::handle:horizontal { background:#34343C; border-radius:5px; min-width:24px; }
QScrollBar::handle:horizontal:hover { background:#55555F; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width:0; }
QPushButton[section="true"] { background:qlineargradient(x1:0, y1:0, x2:0, y2:1,
    stop:0 #24242B, stop:1 #17171B); border:1px solid #3A3A43; border-radius:18px; }
QPushButton[section="true"]:hover { background:qlineargradient(x1:0, y1:0, x2:0, y2:1,
    stop:0 #2C2C34, stop:1 #1B1B20); border:1px solid #FFC400; }
QPushButton[section="true"]:pressed { background:#141418; }
QPushButton[section="true"]:focus { border-color:#FFC400; }
QLabel#sectionBadge { color:#FFD84D; background:#2B2300; border:1px solid #665200;
    border-radius:10px; padding:5px 10px; font-size:12px; font-weight:700; }
QLabel#sectionIcon { background:#2B2300; border:1px solid #665200; border-radius:34px; }
QLabel#iconBadge { background:#2B2300; border:1px solid #665200; border-radius:24px; }
QLabel#pathLabel { color:#9A9AA3; font-size:11px; }
QLabel#bigTitle { font-size:27px; font-weight:700; }
QLabel#kpiValue { font-size:23px; font-weight:700; }
QLabel#fieldLabel { color:#D9D9DF; font-weight:600; font-size:13px; }
QLabel#hint { color:#8E8E98; font-size:12px; }
QFrame#sidebarPreview { background:qlineargradient(x1:0, y1:0, x2:0, y2:1,
    stop:0 #17171C, stop:1 #0F0F12); border:1px solid #34343C; border-radius:12px; }
QLabel#previewName { color:#F5F5F0; font-size:15px; font-weight:700; }
QFrame#logoDrop { background:#121218; border:2px dashed #3A3A44; border-radius:12px; }
QFrame#logoDrop:hover { border-color:#F5C518; }
QFrame#logoDrop[dragging="true"] { border-color:#F5C518; background:#1A1808; }
QPushButton[ghost="true"] { background:transparent; border:1px solid #3A3A44; border-radius:10px;
    padding:8px 18px; color:#C9C9D1; font-weight:600; max-width:340px; }
QPushButton[ghost="true"]:hover { border-color:#F5C518; color:#F5F5F0; }
QPushButton[ghost="true"]:pressed { background:#1D1B12; }
QLineEdit#clubNameEdit::clear-button { width:18px; height:18px; }
QTabWidget#settingsTabs::pane { background:qlineargradient(x1:0, y1:0, x2:0, y2:1,
    stop:0 #181820, stop:1 #101014); border:1px solid #34343C; border-radius:14px; }
QTabWidget#settingsTabs QTabBar, QTabBar#settingsTabs { background:transparent; }
QTabWidget#settingsTabs QTabBar::tab, QTabBar#settingsTabs::tab { background:#17171B; color:#A1A1AA;
    border:1px solid #34343C; border-bottom:none; border-top-left-radius:10px; border-top-right-radius:10px;
    padding:8px 18px; margin-left:4px; font-weight:600; }
QTabWidget#settingsTabs QTabBar::tab:selected, QTabBar#settingsTabs::tab:selected {
    background:qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #FFD84D, stop:1 #FFB300);
    color:#171300; border-color:#FFD84D; font-weight:700; }
QTabWidget#settingsTabs QTabBar::tab:hover:!selected, QTabBar#settingsTabs::tab:hover:!selected { background:#26262D; color:#F5F5F0; }
QTabWidget#settingsTabs QTabBar::tab:focus, QTabBar#settingsTabs::tab:focus { outline:none; }
QWidget#jalaliCalendar { background:#1B1B20; border:1px solid #4A4A55; border-radius:14px; }
QLabel#jalaliMonthTitle { font-size:15px; font-weight:700; }
QLabel#jalaliWeekday { color:#A1A1AA; font-size:11px; font-weight:700; }
QPushButton#jalaliPrev, QPushButton#jalaliNext { background:#24242B; border:1px solid #3A3A43; border-radius:8px;
    min-width:32px; min-height:30px; padding:0; }
QPushButton#jalaliPrev:hover, QPushButton#jalaliNext:hover { border-color:#FFC400; background:#2B2B33; }
QPushButton#jalaliDay { background:transparent; border:1px solid transparent; border-radius:9px;
    min-width:38px; min-height:34px; padding:0; font-weight:600; }
QPushButton#jalaliDay:hover { background:#2B2B33; }
QPushButton#jalaliDay[today="true"] { border-color:#FFC400; color:#FFD84D; }
QPushButton#jalaliDay[selected="true"] { background:#FFC400; border-color:#FFC400; color:#171300; font-weight:700; }
QToolTip { background:#24242B; color:#F5F5F0; border:1px solid #665200; border-radius:8px;
    padding:7px 9px; }

"""

FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def fa(value):
    return str(value).translate(FA)


def photo_pixmap(name, size=64):
    if not name:
        return None
    pix = QPixmap(str(db.PHOTO_DIR / name))
    if pix.isNull():
        return None
    pix = pix.scaled(size, size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    return pix.copy((pix.width() - size) // 2, (pix.height() - size) // 2, size, size)


def make_tile(title):
    frame = QFrame(objectName="tile")
    lay = QVBoxLayout(frame)
    lay.setContentsMargins(12, 10, 12, 10)
    lay.setSpacing(2)
    lay.addWidget(QLabel(title, objectName="tileTitle"))
    value = QLabel("—", objectName="tileValue")
    lay.addWidget(value)
    return frame, value


class WatermarkCard(QFrame):
    """A card that can show the club logo faintly in its middle while it is empty."""

    def __init__(self):
        super().__init__()
        self.setObjectName("card")
        self.show_mark = False
        self._scaled = (0, None)

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.show_mark:
            return
        logo = branding.logo_pixmap()
        if logo.isNull():
            return
        size = min(int(min(self.width(), self.height()) * 0.48), 380)
        if self._scaled[0] != size or self._scaled[1] is None:
            self._scaled = (size, logo.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        pix = self._scaled[1]
        painter = QPainter(self)
        painter.setOpacity(0.13)
        painter.drawPixmap((self.width() - pix.width()) // 2, (self.height() - pix.height()) // 2 + 18, pix)

    def refresh_logo(self):
        self._scaled = (0, None)
        self.update()


class GuestDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("ثبت ورود مهمان")
        self.setMinimumWidth(400)
        self.data = ("", "", 0)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(12)
        lay.addWidget(QLabel("ورود مهمان", styleSheet="font-size:16px; font-weight:bold;"))
        hint = QLabel("برای مهمان تک‌جلسه‌ای یا جلسه‌ی آزمایشی. نام و تلفن اختیاری است؛ "
                      "اگر تلفن بدهید، ورودهای بعدی همان مهمان یک‌جا ثبت می‌شود.", objectName="muted")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        self.name = QLineEdit()
        self.name.setPlaceholderText("نام مهمان (اختیاری)")
        self.phone = QLineEdit()
        self.phone.setPlaceholderText("شماره تلفن (اختیاری)")
        for field in (self.name, self.phone):
            field.setStyleSheet("padding:8px 10px;")
            field.setClearButtonEnabled(True)
            lay.addWidget(field)
        lay.addWidget(QLabel("مبلغ دریافتی", objectName="muted"))
        self.amount = polish_spin(QSpinBox())
        self.amount.setRange(0, 1_000_000_000)
        self.amount.setSingleStep(10_000)
        self.amount.setSuffix(" تومان")
        self.amount.setValue(int(db.get_setting("guest_price", "0")))
        self.amount.setToolTip("مبلغ دریافتی از مهمان؛ برای جلسه‌ی آزمایشی رایگان صفر بگذارید")
        lay.addWidget(self.amount)
        row = QHBoxLayout()
        ok = QPushButton("ثبت ورود")
        ok.setProperty("primary", True)
        ok.clicked.connect(self.confirm)
        cancel = QPushButton("انصراف")
        cancel.setProperty("action", True)
        cancel.clicked.connect(self.reject)
        row.addWidget(ok)
        row.addWidget(cancel)
        lay.addLayout(row)
        self.name.setFocus()

    def confirm(self):
        self.data = (self.name.text(), self.phone.text(), self.amount.value())
        self.accept()


class ReceptionPage(QWidget):
    def __init__(self):
        super().__init__()
        self._ticks = 0
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        header = QHBoxLayout()
        header.addWidget(QLabel("پذیرش", objectName="pageTitle"))
        header.addStretch()
        self.count_label = QLabel(objectName="statusPill")
        self.clock_label = QLabel(objectName="statusPill")
        header.addWidget(self.count_label)
        header.addSpacing(16)
        header.addWidget(self.clock_label)
        root.addLayout(header)

        self.scan = QLineEdit(objectName="scanField")
        self.scan.setPlaceholderText("کارت را اسکن کنید یا شماره کارت را وارد کنید")
        self.scan.setToolTip("شماره کارت را اسکن کنید یا وارد کنید و Enter بزنید")
        self.scan.setAccessibleName("اسکن کارت")
        self.scan.setClearButtonEnabled(True)
        self.scan.returnPressed.connect(self.on_scan)
        root.addWidget(self.scan)

        body = QHBoxLayout()
        body.setSpacing(14)
        body.addWidget(self.build_member_card(), 3)
        body.addWidget(self.build_log_card(), 2)
        root.addLayout(body, 1)

        actions = QHBoxLayout()
        for text, slot in (("ثبت ورود مهمان", self.register_guest), ("باز کردن دستی گیت", self.open_gate)):
            btn = QPushButton(text)
            btn.setProperty("action", True)
            btn.setMinimumHeight(44)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setToolTip("ثبت ورود مهمان تک‌جلسه‌ای یا جلسه‌ی آزمایشی" if text == "ثبت ورود مهمان"
                           else "باز کردن دستی گیت بدون ثبت تردد")
            if slot:
                btn.clicked.connect(slot)
            actions.addWidget(btn)
        root.addLayout(actions)

        self.reset_timer = QTimer(self, singleShot=True, interval=5000)
        self.reset_timer.timeout.connect(self.reset_card)
        self.clock = QTimer(self, interval=1000)
        self.clock.timeout.connect(self.tick)
        self.clock.start()
        self.tick()
        self.reset_card()

    def build_member_card(self):
        card = WatermarkCard()
        self.member_card = card
        lay = QVBoxLayout(card)
        lay.setContentsMargins(18, 18, 18, 18)
        lay.setSpacing(14)

        self.banner = QLabel(objectName="banner")
        lay.addWidget(self.banner)

        who = QHBoxLayout()
        who.setSpacing(14)
        self.avatar = QLabel("؟", objectName="avatar", alignment=Qt.AlignCenter)
        self.avatar.setFixedSize(64, 64)
        who.addWidget(self.avatar)
        names = QVBoxLayout()
        self.name_label = QLabel(objectName="memberName")
        self.card_label = QLabel(objectName="muted")
        names.addStretch()
        names.addWidget(self.name_label)
        names.addWidget(self.card_label)
        names.addStretch()
        who.addLayout(names, 1)
        lay.addLayout(who)

        grid = QGridLayout()
        grid.setSpacing(10)
        self.tiles = {}
        self.tile_frames = []
        for i, key in enumerate(("پلن", "روز باقی‌مانده", "جلسه مانده", "مراجعه این ماه", "بدهی")):
            tile, value = make_tile(key)
            self.tiles[key] = value
            self.tile_frames.append(tile)
            grid.addWidget(tile, i // 2, i % 2)
        lay.addLayout(grid)
        lay.addStretch()
        return card

    def build_log_card(self):
        card = QFrame(objectName="card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 14, 16, 14)
        title = QLabel("آخرین تردد", objectName="sectionTitle")
        lay.addWidget(title)
        self.log = QListWidget()
        self.log.setAlternatingRowColors(True)
        self.log.setToolTip("آخرین ترددهای ثبت‌شده در این نوبت کاری")
        lay.addWidget(self.log)
        return card

    def update_count(self):
        self.count_label.setText(f"حاضر در سالن: {fa(len(db.inside_ids()))} نفر")

    def register_guest(self):
        dialog = GuestDialog(self)
        if not dialog.exec():
            return
        name, phone, amount = dialog.data
        _guest_id, label = db.add_guest(name, phone, amount)
        self.reset_card()
        self.avatar.setText("م")
        self.name_label.setText(label)
        self.card_label.setText("ورود مهمان، بدون کارت")
        self.tiles["پلن"].setText("مهمان")
        self.set_banner("ok", "ورود مهمان ثبت شد")
        self.add_log(f"{label} (مهمان)", "ورود", "#4ADE80")
        self.open_gate()
        self.update_count()
        self.reset_timer.start(int(db.get_setting("reset_seconds", "5")) * 1000)

    def tick(self):
        self.clock_label.setText(fa(datetime.now().strftime("%H:%M:%S")))
        self._ticks += 1
        if self._ticks % 30 == 1:
            self.update_count()

    def set_banner(self, state, text):
        self.banner.setText(text)
        self.banner.setProperty("state", state)
        self.banner.style().unpolish(self.banner)
        self.banner.style().polish(self.banner)
        idle = state == "idle"
        for widget in (self.avatar, self.name_label, self.card_label, *self.tile_frames):
            widget.setVisible(not idle)
        self.member_card.show_mark = idle
        self.member_card.update()

    def reset_card(self):
        self.set_banner("idle", "منتظر اسکن کارت...")
        self.avatar.setText("؟")
        self.name_label.setText("")
        self.card_label.setText("")
        for value in self.tiles.values():
            value.setText("—")
        self.scan.setFocus()

    def fill_member(self, code, m):
        initials = "".join(part[0] for part in m["name"].split()[:2])
        pix = photo_pixmap(m["photo"])
        if pix:
            self.avatar.setPixmap(pix)
        else:
            self.avatar.setText(initials)
        self.name_label.setText(m["name"])
        self.card_label.setText(f"شماره کارت: {fa(code)}")
        days = (m["expires"] - date.today()).days
        self.tiles["پلن"].setText(m["plan"])
        self.tiles["روز باقی‌مانده"].setText(f"{fa(days)} روز" if days >= 0 else "منقضی شده")
        self.tiles["مراجعه این ماه"].setText(f"{fa(m['visits'])} جلسه")
        self.tiles["جلسه مانده"].setText(f"{fa(m['sessions_left'])} جلسه")
        self.tiles["بدهی"].setText(f"{fa(format(m['debt'], ','))} تومان" if m["debt"] else "ندارد")

    def add_log(self, name, text, color):
        stamp = fa(datetime.now().strftime("%H:%M"))
        item = QListWidgetItem(f"{name}    {text} {stamp}")
        item.setForeground(QColor(color))
        self.log.insertItem(0, item)
        while self.log.count() > 50:
            self.log.takeItem(self.log.count() - 1)

    def on_scan(self):
        code = self.scan.text().strip()
        self.scan.clear()
        if not code:
            return
        m = db.get_by_card(code)
        if m is None:
            self.reset_card()
            self.set_banner("denied", "کارت ثبت نشده است")
            self.add_log("کارت ناشناس", "رد شد", "#f87171")
        else:
            self.fill_member(code, m)
            if m["id"] in db.inside_ids():
                db.log_visit(m["id"], "out")
                self.set_banner("out", "خروج ثبت شد")
                self.add_log(m["name"], "خروج", "#A1A1AA")
                self.open_gate()
            else:
                reason = self.check_entry(code, m)
                if reason:
                    db.log_visit(m["id"], "denied")
                    self.set_banner("denied", reason)
                    self.add_log(m["name"], "رد شد", "#f87171")
                else:
                    db.log_visit(m["id"], "in")
                    self.fill_member(code, db.get_by_card(code))
                    self.set_banner("ok", "ورود مجاز است")
                    self.add_log(m["name"], "ورود", "#4ADE80")
                    self.open_gate()
        self.update_count()
        self.reset_timer.start(int(db.get_setting("reset_seconds", "5")) * 1000)

    @staticmethod
    def check_entry(code, m):
        return db.entry_denied_reason(m)

    def open_gate(self):
        # Hook for the gate controller (relay, serial, network...).
        print("gate: open")


def money(n):
    return f"{fa(format(n, ','))} تومان"


class RenewDialog(QDialog):
    def __init__(self, member, parent=None):
        super().__init__(parent)
        self.setWindowTitle("تمدید عضویت و پرداخت")
        self.setMinimumWidth(420)
        self.member = member
        self.choice = (None, 0)
        self.plans = {p["id"]: p for p in db.list_plans(active_only=True)}

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(12)
        lay.addWidget(QLabel(member["name"], styleSheet="font-size:16px; font-weight:bold;"))

        self.plan = polish_combo(QComboBox())
        self.plan.addItem("فقط پرداخت بدهی", None)
        for pid, p in self.plans.items():
            self.plan.addItem(p["name"], pid)
        self.discount = polish_spin(QSpinBox())
        self.unit = polish_combo(QComboBox())
        self.unit.addItem("تومان", "amount")
        self.unit.addItem("درصد", "percent")
        discount_row = QWidget(objectName="plain")
        discount_lay = QHBoxLayout(discount_row)
        discount_lay.setContentsMargins(0, 0, 0, 0)
        discount_lay.setSpacing(8)
        discount_lay.addWidget(self.discount, 1)
        discount_lay.addWidget(self.unit)
        self.paid = polish_spin(QSpinBox())
        self.paid.setRange(0, 1_000_000_000)
        self.paid.setSingleStep(50_000)
        self.paid.setSuffix(" تومان")
        form = QFormLayout()
        form.setSpacing(8)
        form.addRow("پلن", self.plan)
        form.addRow("تخفیف", discount_row)
        form.addRow("مبلغ پرداختی", self.paid)
        lay.addLayout(form)

        self.price_label = QLabel(objectName="muted")
        self.result = QLabel(objectName="muted")
        lay.addWidget(self.price_label)
        lay.addWidget(self.result)

        row = QHBoxLayout()
        cancel = QPushButton("انصراف")
        cancel.setProperty("action", True)
        cancel.clicked.connect(self.reject)
        ok = QPushButton("ثبت")
        ok.setProperty("primary", True)
        ok.clicked.connect(self.confirm)
        row.addWidget(ok)
        row.addWidget(cancel)
        lay.addLayout(row)

        index = self.plan.findText(member["plan"])
        self.plan.setCurrentIndex(index if index >= 0 else (1 if self.plans else 0))
        self.plan.currentIndexChanged.connect(self.on_plan)
        self.unit.currentIndexChanged.connect(self.set_unit)
        self.discount.valueChanged.connect(self.refresh_amounts)
        self.paid.valueChanged.connect(self.update_result)
        self.set_unit()
        self.on_plan()

    def price(self):
        plan = self.plans.get(self.plan.currentData())
        return plan["price"] if plan else 0

    def discount_amount(self):
        """The discount in toman, whichever unit was typed; never more than the plan price."""
        price = self.price()
        value = self.discount.value()
        amount = round(price * value / 100) if self.unit.currentData() == "percent" else value
        return max(0, min(amount, price))

    def effective_price(self):
        return self.price() - self.discount_amount()

    def set_unit(self, *_):
        percent = self.unit.currentData() == "percent"
        self.discount.blockSignals(True)
        self.discount.setValue(0)
        self.discount.setRange(0, 100 if percent else 1_000_000_000)
        self.discount.setSingleStep(5 if percent else 50_000)
        self.discount.setSuffix(" ٪" if percent else " تومان")
        self.discount.blockSignals(False)
        self.refresh_amounts()

    def on_plan(self, *_):
        debt_only = self.plan.currentData() is None
        self.discount.setEnabled(not debt_only)
        self.unit.setEnabled(not debt_only)
        if debt_only:
            self.discount.blockSignals(True)
            self.discount.setValue(0)
            self.discount.blockSignals(False)
        self.refresh_amounts()

    def refresh_amounts(self, *_):
        if self.plan.currentData() is None:
            self.price_label.setText(f"بدهی فعلی: {money(self.member['debt'])}")
            self.paid.setValue(self.member["debt"])
        else:
            text = f"قیمت پلن: {money(self.price())}"
            if self.discount_amount():
                text += f"\nتخفیف: {money(self.discount_amount())}\nقابل پرداخت: {money(self.effective_price())}"
            self.price_label.setText(text)
            self.paid.setValue(self.effective_price())
        self.update_result()

    def update_result(self, *_):
        debt = max(0, self.member["debt"] + self.effective_price() - self.paid.value())
        self.result.setText(f"بدهی بعد از ثبت: {money(debt)}")

    def confirm(self):
        self.choice = (self.plan.currentData(), self.paid.value())
        self.accept()


class MembersPage(QWidget):
    FILTERS = (("همه", "all"), ("فعال", "active"), ("منقضی", "expired"), ("بدون جلسه", "nosessions"),
               ("بدهکار", "debt"), ("غیرفعال", "inactive"))
    KINDS = {"in": "ورود", "out": "خروج", "denied": "رد شد"}
    ALIGN = (Qt.AlignLeading | Qt.AlignVCenter, Qt.AlignCenter, Qt.AlignCenter, Qt.AlignCenter)

    def __init__(self):
        super().__init__()
        self.current_id = None
        self.photo_name = ""
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        header = QHBoxLayout()
        header.addWidget(QLabel("اعضا", objectName="pageTitle"))
        header.addStretch()
        new_btn = QPushButton("عضو جدید")
        new_btn.setProperty("primary", True)
        new_btn.clicked.connect(self.new_member)
        header.addWidget(new_btn)
        root.addLayout(header)

        filters = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("جستجوی نام، تلفن یا شماره کارت")
        self.search.setToolTip("بر اساس نام، شماره تلفن یا شماره کارت جستجو کنید")
        self.search.setAccessibleName("جستجوی اعضا")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.refresh)
        self.filter = polish_combo(QComboBox())
        for label, key in self.FILTERS:
            self.filter.addItem(label, key)
        self.filter.setToolTip("نمایش اعضا بر اساس وضعیت")
        self.filter.currentIndexChanged.connect(self.refresh)
        filters.addWidget(self.search, 1)
        filters.addWidget(self.filter)
        root.addLayout(filters)

        body = QHBoxLayout()
        body.setSpacing(14)
        body.addWidget(self.build_table(), 3)
        body.addWidget(self.build_form(), 2)
        root.addLayout(body, 1)

        self.refresh()
        self.new_member()

    def build_table(self):
        card = QFrame(objectName="card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(12, 12, 12, 12)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["نام", "تلفن", "کارت", "وضعیت"])
        for c, align in enumerate(self.ALIGN):
            self.table.horizontalHeaderItem(c).setTextAlignment(align)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setDefaultSectionSize(40)
        self.table.horizontalHeader().setMinimumSectionSize(80)
        self.table.setToolTip("برای ویرایش یا مشاهده‌ی جزئیات، یک عضو را انتخاب کنید")
        self.table.itemSelectionChanged.connect(self.on_select)
        lay.addWidget(self.table)
        return card

    def build_form(self):
        card = QFrame(objectName="card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(10)

        top = QHBoxLayout()
        self.photo = QLabel("؟", objectName="avatar", alignment=Qt.AlignCenter)
        self.photo.setFixedSize(64, 64)
        pick = QPushButton("انتخاب عکس")
        pick.setProperty("action", True)
        pick.setCursor(Qt.PointingHandCursor)
        pick.setToolTip("انتخاب عکس پروفایل عضو")
        pick.clicked.connect(self.pick_photo)
        top.addWidget(self.photo)
        top.addWidget(pick)
        top.addStretch()
        lay.addLayout(top)

        form = QFormLayout()
        form.setSpacing(8)
        self.name = QLineEdit()
        self.phone = QLineEdit()
        self.card_id = QLineEdit()
        for w in (self.name, self.phone, self.card_id):
            w.setStyleSheet("padding:8px 10px;")
            w.setClearButtonEnabled(True)
        self.name.setPlaceholderText("نام و نام خانوادگی")
        self.phone.setPlaceholderText("شماره تلفن")
        self.card_id.setPlaceholderText("شماره کارت")
        for label, widget in (("نام", self.name), ("تلفن", self.phone), ("شماره کارت", self.card_id)):
            form.addRow(label, widget)
        lay.addLayout(form)

        self.info = QLabel(objectName="muted")
        lay.addWidget(self.info)

        self.adjust_box = QWidget(objectName="plain")
        adjust_lay = QVBoxLayout(self.adjust_box)
        adjust_lay.setContentsMargins(0, 0, 0, 0)
        adjust_lay.setSpacing(6)
        adjust_lay.addWidget(QLabel("اصلاح دستی (هر تغییر در تاریخچه ثبت می‌شود)", objectName="muted"))
        adjust_form = QFormLayout()
        adjust_form.setSpacing(8)
        self.adj_days = polish_spin(QSpinBox())
        self.adj_days.setRange(0, 3650)
        self.adj_days.setSuffix(" روز")
        self.adj_sessions = polish_spin(QSpinBox())
        self.adj_sessions.setRange(0, 1000)
        self.adj_sessions.setSuffix(" جلسه")
        self.adj_debt = polish_spin(QSpinBox())
        self.adj_debt.setRange(0, 1_000_000_000)
        self.adj_debt.setSingleStep(50_000)
        self.adj_debt.setSuffix(" تومان")
        for label, widget in (("روز باقی‌مانده", self.adj_days), ("جلسه باقی‌مانده", self.adj_sessions),
                              ("بدهی", self.adj_debt)):
            adjust_form.addRow(label, widget)
        adjust_lay.addLayout(adjust_form)
        lay.addWidget(self.adjust_box)

        self.save_btn = QPushButton()
        self.save_btn.setProperty("primary", True)
        self.save_btn.clicked.connect(self.save)
        self.renew_btn = QPushButton("تمدید عضویت و پرداخت")
        self.renew_btn.setProperty("action", True)
        self.renew_btn.clicked.connect(self.renew)
        self.toggle_btn = QPushButton()
        self.toggle_btn.setProperty("danger", True)
        self.toggle_btn.clicked.connect(self.toggle_active)
        self.note = QLabel()
        for w in (self.save_btn, self.renew_btn, self.toggle_btn, self.note):
            lay.addWidget(w)

        self.hist_mode = polish_combo(QComboBox())
        self.hist_mode.addItems(["آخرین مراجعات", "آخرین پرداخت‌ها", "اصلاحات دستی"])
        self.hist_mode.currentIndexChanged.connect(self.fill_history)
        lay.addWidget(self.hist_mode)
        self.history = QListWidget()
        self.history.setMinimumHeight(90)
        lay.addWidget(self.history, 1)
        return card

    def set_note(self, text, error=False):
        set_status(self.note, error)
        self.note.setText(text)

    def refresh(self, *_):
        members = db.list_members(self.search.text().strip(), self.filter.currentData())
        self.table.blockSignals(True)
        self.table.setRowCount(len(members))
        for r, m in enumerate(members):
            label, color, _key = db.status_of(m)
            values = (m["name"], fa(m["phone"] or "—"), fa(m["card_id"] or "—"), label)
            for c, text in enumerate(values):
                item = QTableWidgetItem(text)
                item.setTextAlignment(self.ALIGN[c])
                if c == 0:
                    item.setData(Qt.UserRole, m["id"])
                if c == 3:
                    item.setForeground(QColor(color))
                self.table.setItem(r, c, item)
            if m["id"] == self.current_id:
                self.table.selectRow(r)
        self.table.blockSignals(False)

    def on_select(self):
        row = self.table.currentRow()
        item = self.table.item(row, 0) if row >= 0 else None
        if item is not None:
            self.load_member(item.data(Qt.UserRole))

    def show_member(self, member_id):
        for widget in (self.search, self.filter):
            widget.blockSignals(True)
        self.search.clear()
        self.filter.setCurrentIndex(0)
        for widget in (self.search, self.filter):
            widget.blockSignals(False)
        self.current_id = member_id
        self.refresh()
        self.load_member(member_id)

    def new_member(self):
        self.current_id = None
        self.photo_name = ""
        self.table.blockSignals(True)
        self.table.clearSelection()
        self.table.blockSignals(False)
        for w in (self.name, self.phone, self.card_id):
            w.clear()
        self.info.hide()
        self.adjust_box.hide()
        self._loaded = {}
        self.renew_btn.hide()
        self.toggle_btn.hide()
        self.save_btn.setText("ثبت عضو")
        self.set_note("")
        self.history.clear()
        self.show_photo()
        self.name.setFocus()

    def load_member(self, member_id):
        m = db.get_member(member_id)
        self.current_id = member_id
        self.photo_name = m["photo"] or ""
        self.name.setText(m["name"])
        self.phone.setText(m["phone"] or "")
        self.card_id.setText(m["card_id"] or "")
        days = (m["expires"] - date.today()).days
        self.info.setText(f"وضعیت: {db.status_of(m)[0]}\nپلن: {m['plan']}")
        self._loaded = {"sessions": m["sessions_left"], "days": max(days, 0), "debt": m["debt"]}
        self.adj_sessions.setValue(self._loaded["sessions"])
        self.adj_days.setValue(self._loaded["days"])
        self.adj_debt.setValue(self._loaded["debt"])
        self.adjust_box.show()
        self.info.show()
        self.renew_btn.show()
        self.toggle_btn.setText("غیرفعال کردن کارت" if m["active"] else "فعال‌سازی کارت")
        self.toggle_btn.show()
        self.save_btn.setText("ذخیره تغییرات")
        self.show_photo()
        self.fill_history()

    def fill_history(self, *_):
        self.history.clear()
        if self.current_id is None:
            return
        if self.hist_mode.currentIndex() == 0:
            for v in db.visits_of(self.current_id, 30):
                self.history.addItem(f"{self.KINDS.get(v['kind'], v['kind'])}    {jdt(v['at'])}")
        elif self.hist_mode.currentIndex() == 1:
            for p in db.payments_of(self.current_id, 30):
                text = f"{p['plan'] or 'پرداخت بدهی'}    {money(p['amount'])}"
                if p["discount"]:
                    text += f"  (تخفیف {money(p['discount'])})"
                self.history.addItem(f"{text}    {jdt(p['at'], time=False)}")
        else:
            names = {"sessions": "جلسه باقی‌مانده", "days": "روز باقی‌مانده", "debt": "بدهی"}
            for adj in db.adjustments_of(self.current_id, 30):
                show = money if adj["field"] == "debt" else fa
                self.history.addItem(f"{names.get(adj['field'], adj['field'])}: {show(adj['old'])} ← "
                                     f"{show(adj['new'])}    {jdt(adj['at'])}")

    def show_photo(self):
        pix = photo_pixmap(self.photo_name)
        if pix:
            self.photo.setPixmap(pix)
        else:
            self.photo.setText("؟")

    def pick_photo(self):
        path, _ = QFileDialog.getOpenFileName(self, "انتخاب عکس", "", "Images (*.png *.jpg *.jpeg)")
        if not path:
            return
        name = f"{uuid.uuid4().hex}{Path(path).suffix.lower()}"
        db.PHOTO_DIR.mkdir(exist_ok=True)
        shutil.copy(path, db.PHOTO_DIR / name)
        self.photo_name = name
        self.show_photo()

    def save(self):
        name = self.name.text().strip()
        if not name:
            self.set_note("نام را وارد کنید", error=True)
            return
        data = {
            "name": name,
            "phone": self.phone.text().strip() or None,
            "photo": self.photo_name or None,
            "card_id": self.card_id.text().strip() or None,
        }
        is_new = self.current_id is None
        try:
            self.current_id = db.save_member(self.current_id, data)
        except sqlite3.IntegrityError:
            self.set_note("این شماره کارت برای عضو دیگری ثبت شده است", error=True)
            return
        adjusted = []
        if not is_new:
            changes = {}
            if self.adj_sessions.value() != self._loaded.get("sessions"):
                changes["sessions"] = self.adj_sessions.value()
            if self.adj_days.value() != self._loaded.get("days"):
                changes["days"] = self.adj_days.value()
            if self.adj_debt.value() != self._loaded.get("debt"):
                changes["debt"] = self.adj_debt.value()
            if changes:
                adjusted = db.adjust_member(self.current_id, **changes)
        self.refresh()
        self.load_member(self.current_id)
        self.set_note("ذخیره شد و اصلاح دستی ثبت شد" if adjusted else "ذخیره شد")
        if is_new:
            self.renew()

    def renew(self):
        if self.current_id is None:
            return
        dialog = RenewDialog(db.get_member(self.current_id), self)
        if dialog.exec():
            plan_id, paid = dialog.choice
            db.renew(self.current_id, plan_id, paid, dialog.discount_amount())
            self.refresh()
            self.load_member(self.current_id)
            self.set_note("ثبت شد")

    def toggle_active(self):
        if self.current_id is None:
            return
        m = db.get_member(self.current_id)
        db.set_active(self.current_id, not m["active"])
        self.refresh()
        self.load_member(self.current_id)


class PlansPage(QWidget):
    ALIGN = (Qt.AlignLeading | Qt.AlignVCenter,) + (Qt.AlignCenter,) * 4

    def __init__(self):
        super().__init__()
        self.current_id = None
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        header = QHBoxLayout()
        header.addWidget(QLabel("پلن‌ها", objectName="pageTitle"))
        header.addStretch()
        new_btn = QPushButton("پلن جدید")
        new_btn.setProperty("primary", True)
        new_btn.clicked.connect(self.new_plan)
        header.addWidget(new_btn)
        root.addLayout(header)

        body = QHBoxLayout()
        body.setSpacing(14)
        body.addWidget(self.build_table(), 3)
        body.addWidget(self.build_form(), 2)
        root.addLayout(body, 1)
        self.refresh()
        self.new_plan()

    def build_table(self):
        card = QFrame(objectName="card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(12, 12, 12, 12)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["نام", "مدت", "جلسه", "قیمت", "وضعیت"])
        for c, align in enumerate(self.ALIGN):
            self.table.horizontalHeaderItem(c).setTextAlignment(align)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setDefaultSectionSize(40)
        self.table.horizontalHeader().setMinimumSectionSize(80)
        self.table.setToolTip("برای ویرایش پلن، یک ردیف را انتخاب کنید")
        self.table.itemSelectionChanged.connect(self.on_select)
        lay.addWidget(self.table)
        return card

    def build_form(self):
        card = QFrame(objectName="card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(10)
        form = QFormLayout()
        form.setSpacing(8)
        self.name = QLineEdit()
        self.name.setStyleSheet("padding:8px 10px;")
        self.name.setPlaceholderText("نام پلن، مثلاً ماهانه")
        self.name.setClearButtonEnabled(True)
        self.days = polish_spin(QSpinBox())
        self.days.setRange(1, 3650)
        self.days.setSuffix(" روز")
        self.sessions = polish_spin(QSpinBox())
        self.sessions.setRange(1, 1000)
        self.sessions.setSuffix(" جلسه")
        self.price = polish_spin(QSpinBox())
        self.price.setRange(0, 1_000_000_000)
        self.price.setSingleStep(50_000)
        self.price.setSuffix(" تومان")
        for label, widget in (("نام پلن", self.name), ("مدت اعتبار", self.days),
                              ("تعداد جلسه", self.sessions), ("قیمت", self.price)):
            form.addRow(label, widget)
        lay.addLayout(form)

        self.save_btn = QPushButton()
        self.save_btn.setProperty("primary", True)
        self.save_btn.clicked.connect(self.save)
        self.toggle_btn = QPushButton()
        self.toggle_btn.setProperty("danger", True)
        self.toggle_btn.clicked.connect(self.toggle_active)
        self.note = QLabel()
        for w in (self.save_btn, self.toggle_btn, self.note):
            lay.addWidget(w)
        lay.addStretch()
        return card

    def set_note(self, text, error=False):
        set_status(self.note, error)
        self.note.setText(text)

    def refresh(self):
        plans = db.list_plans()
        self.table.blockSignals(True)
        self.table.setRowCount(len(plans))
        for r, p in enumerate(plans):
            values = (p["name"], f"{fa(p['days'])} روز", fa(p["sessions"]), money(p["price"]),
                      "فعال" if p["active"] else "غیرفعال")
            for c, text in enumerate(values):
                item = QTableWidgetItem(text)
                item.setTextAlignment(self.ALIGN[c])
                if c == 0:
                    item.setData(Qt.UserRole, p["id"])
                if c == 4:
                    item.setForeground(QColor("#4ADE80" if p["active"] else "#A1A1AA"))
                self.table.setItem(r, c, item)
            if p["id"] == self.current_id:
                self.table.selectRow(r)
        self.table.blockSignals(False)

    def on_select(self):
        row = self.table.currentRow()
        item = self.table.item(row, 0) if row >= 0 else None
        if item is not None:
            self.load_plan(item.data(Qt.UserRole))

    def new_plan(self):
        self.current_id = None
        self.table.blockSignals(True)
        self.table.clearSelection()
        self.table.blockSignals(False)
        self.name.clear()
        self.days.setValue(30)
        self.sessions.setValue(16)
        self.price.setValue(0)
        self.toggle_btn.hide()
        self.save_btn.setText("ثبت پلن")
        self.set_note("")
        self.name.setFocus()

    def load_plan(self, plan_id):
        p = db.get_plan(plan_id)
        self.current_id = plan_id
        self.name.setText(p["name"])
        self.days.setValue(p["days"])
        self.sessions.setValue(p["sessions"])
        self.price.setValue(p["price"])
        self.toggle_btn.setText("غیرفعال کردن پلن" if p["active"] else "فعال‌سازی پلن")
        self.toggle_btn.show()
        self.save_btn.setText("ذخیره تغییرات")
        self.set_note("")

    def save(self):
        name = self.name.text().strip()
        if not name:
            self.set_note("نام پلن را وارد کنید", error=True)
            return
        self.current_id = db.save_plan(self.current_id, name, self.days.value(), self.sessions.value(), self.price.value())
        self.refresh()
        self.load_plan(self.current_id)
        self.set_note("ذخیره شد")

    def toggle_active(self):
        if self.current_id is None:
            return
        p = db.get_plan(self.current_id)
        db.set_plan_active(self.current_id, not p["active"])
        self.refresh()
        self.load_plan(self.current_id)


class Placeholder(QWidget):
    def __init__(self, title):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(title, objectName="pageTitle", alignment=Qt.AlignCenter))
        lay.addWidget(QLabel("به‌زودی", objectName="muted", alignment=Qt.AlignCenter))


class NavButton(QPushButton):
    def __init__(self, text, icon_name):
        super().__init__()
        self.setProperty("nav", True)
        self.setCheckable(True)
        self.setFixedHeight(44)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(text)
        self.setAccessibleName(text)
        self.icon_name = icon_name
        self.icon_label = QLabel()
        self.icon_label.setFixedSize(22, 22)
        self.text_label = QLabel(text)
        for w in (self.icon_label, self.text_label):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 12, 0)
        lay.setSpacing(10)
        lay.addWidget(self.icon_label)
        lay.addWidget(self.text_label)
        lay.addStretch()
        self.toggled.connect(self.refresh)
        self.refresh(False)

    def refresh(self, checked):
        color = "#FFD84D" if checked else "#C9C9D1"
        self.icon_label.setPixmap(qta.icon(self.icon_name, color=color).pixmap(20, 20))
        self.text_label.setStyleSheet(f"color:{color};")


class MainWindow(QWidget):
    switch_requested = Signal()
    PAGES = ("پذیرش", "داشبورد", "اعضا", "پلن‌ها", "حساب و کتاب", "گزارش تردد", "گزارش‌ها", "تنظیمات")
    ICONS = (
        "mdi6.door-open",
        "mdi6.view-dashboard-outline",
        "mdi6.account-group-outline",
        "mdi6.card-account-details-outline",
        "mdi6.cash-multiple",
        "mdi6.history",
        "mdi6.chart-bar",
        "mdi6.cog-outline",
    )

    def __init__(self, section_label=""):
        super().__init__()
        self.setWindowTitle(f"مدیریت باشگاه، بخش {section_label}" if section_label else "مدیریت باشگاه")
        self.resize(1040, 780)
        self.setMinimumSize(920, 640)
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        sidebar = QFrame(objectName="sidebar")
        sidebar.setFixedWidth(188)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(12, 14, 12, 14)
        side.setSpacing(5)
        brand = QWidget(objectName="brandRow")
        brand_lay = QVBoxLayout(brand)
        brand_lay.setContentsMargins(4, 4, 4, 14)
        brand_lay.setSpacing(6)
        self.logo_label = QLabel(alignment=Qt.AlignCenter)
        self.apply_logo()
        brand_lay.addWidget(self.logo_label)
        self.brand_label = MarqueeLabel(db.get_setting("club_name", DEFAULT_CLUB_NAME))
        brand_lay.addWidget(self.brand_label)
        badge = QLabel(f"بخش {section_label}" if section_label else "", objectName="sectionBadge",
                       alignment=Qt.AlignCenter)
        brand_lay.addWidget(badge)
        separator = QFrame(objectName="separator")
        separator.setFixedHeight(1)
        brand_lay.addWidget(separator)
        side.addWidget(brand)

        self.stack = QStackedWidget()
        self.group = QButtonGroup(self)
        self.dashboard = DashboardPage()
        self.members = MembersPage()
        self.settings_page = SettingsPage()
        pages = {0: ReceptionPage(), 1: self.dashboard, 2: self.members,
                 3: PlansPage(), 4: AccountingPage(), 5: TrafficReportPage(),
                 6: ReportsPage(), 7: self.settings_page}
        for i, title in enumerate(self.PAGES):
            btn = NavButton(title, self.ICONS[i])
            btn.setChecked(i == 0)
            self.group.addButton(btn, i)
            side.addWidget(btn)
            self.stack.addWidget(pages[i] if i in pages else Placeholder(title))
        side.addStretch()
        switch = QPushButton("تعویض بخش")
        switch.setProperty("action", True)
        switch.setCursor(Qt.PointingHandCursor)
        switch.setToolTip("خروج از این بخش و بازگشت به صفحه‌ی انتخاب بخش")
        switch.setIcon(qta.icon("mdi6.swap-horizontal", color="#F5F5F0"))
        switch.setIconSize(QSize(18, 18))
        switch.clicked.connect(self.switch_requested.emit)
        side.addWidget(switch)
        self.dashboard.member_requested.connect(self.open_member)
        self.settings_page.club_name_changed.connect(self.brand_label.setText)
        self.settings_page.logo_changed.connect(self.apply_logo)
        self.group.idClicked.connect(self.go)

        root.addWidget(sidebar)
        root.addWidget(self.stack, 1)

    def apply_logo(self):
        pix = branding.logo_pixmap()
        self.logo_label.setPixmap(pix.scaled(96, 96, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        reception = self.stack.widget(0) if hasattr(self, "stack") else None
        if reception is not None and hasattr(reception, "member_card"):
            reception.member_card.refresh_logo()

    def go(self, index):
        old = self.stack.currentWidget()
        if hasattr(old, "on_hide"):
            old.on_hide()
        self.stack.setCurrentIndex(index)
        new = self.stack.currentWidget()
        if hasattr(new, "on_show"):
            new.on_show()

    def open_member(self, member_id):
        self.group.button(2).setChecked(True)
        self.go(2)
        self.members.show_member(member_id)

    def closeEvent(self, event):
        backup.auto_backup()
        super().closeEvent(event)


class AppController:
    """Start screen -> one section's main window -> back to the start screen on 'switch section'."""

    def __init__(self):
        self.window = None
        self.login = SectionLogin()
        self.login.entered.connect(self.open_section)

    def start(self):
        self.login.show()

    def open_section(self, key):
        branding.reload()
        self.window = MainWindow(db.SECTIONS[key])
        self.window.switch_requested.connect(self.back_to_login)
        self.window.show()
        self.login.hide()

    def back_to_login(self):
        window, self.window = self.window, None
        self.login.reset()
        self.login.show()
        window.close()
        window.deleteLater()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setLayoutDirection(Qt.RightToLeft)
    branding.load_bundled_fonts()
    palette = app.palette()
    palette.setColor(QPalette.PlaceholderText, QColor("#9A9AA3"))
    palette.setColor(QPalette.Text, QColor("#F5F5F0"))
    app.setPalette(palette)
    font = QFont()
    font.setFamilies(["Vazirmatn", "Iranian Sans", "Tahoma", "Segoe UI", "Noto Sans Arabic", "Arial"])
    font.setPointSize(10)
    app.setFont(font)
    app.setStyleSheet(QSS)
    app.setWindowIcon(branding.app_icon())
    controller = AppController()
    controller.start()
    sys.exit(app.exec())