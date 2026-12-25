from collections import Counter
from datetime import date, datetime

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout, QWidget,
)

import db
from charts import kpi_card
from widgets import set_status
from utils import fa, money


class DashboardPage(QWidget):
    member_requested = Signal(int)

    def __init__(self):
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        header = QHBoxLayout()
        header.addWidget(QLabel("داشبورد", objectName="pageTitle"))
        header.addStretch()
        self.updated = QLabel(objectName="statusPill")
        header.addWidget(self.updated)
        root.addLayout(header)

        kpis = QHBoxLayout()
        kpis.setSpacing(14)
        self.kpi = {}
        for key, title in (("inside", "حاضر در سالن"), ("entered", "ورود امروز"),
                           ("denied", "ردشده امروز"), ("active", "اعضای فعال")):
            frame, value, sub = kpi_card(title)
            self.kpi[key] = (value, sub)
            kpis.addWidget(frame, 1)
        root.addLayout(kpis)

        cols = QHBoxLayout()
        cols.setSpacing(14)
        self.lists = {}
        for key, title in (("inside", "حاضرین فعلی"), ("expiring", "رو به انقضا"), ("debtors", "بدهکارها")):
            card = QFrame(objectName="card")
            lay = QVBoxLayout(card)
            lay.setContentsMargins(16, 14, 16, 14)
            lay.addWidget(QLabel(title, objectName="sectionTitle"))
            lst = QListWidget()
            lst.setMinimumHeight(120)
            lst.setAlternatingRowColors(True)
            lst.setToolTip("برای رفتن به پروفایل عضو، روی نامش دوبار کلیک کنید")
            lst.itemDoubleClicked.connect(self.on_double)
            lay.addWidget(lst, 1)
            self.lists[key] = lst
            if key == "inside":
                checkout = QPushButton("ثبت خروج دستی")
                checkout.setProperty("action", True)
                checkout.setCursor(Qt.PointingHandCursor)
                checkout.setToolTip("خروج نفر انتخاب‌شده از لیست حاضرین را ثبت می‌کند")
                checkout.clicked.connect(self.checkout)
                self.checkout_msg = QLabel(objectName="muted")
                lay.addWidget(checkout)
                lay.addWidget(self.checkout_msg)
            cols.addWidget(card, 1)
        root.addLayout(cols, 1)
        root.addWidget(QLabel("برای رفتن به پروفایل عضو، روی نامش دوبار کلیک کنید", objectName="muted"))

        self.timer = QTimer(self, interval=30_000)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()
        self.refresh()

    def on_show(self):
        self.refresh()

    def on_double(self, item):
        member_id = item.data(Qt.UserRole)
        if member_id is not None:
            self.member_requested.emit(member_id)

    def checkout(self):
        item = self.lists["inside"].currentItem()
        row_id = item.data(Qt.UserRole + 1) if item is not None else None
        if row_id is None:
            set_status(self.checkout_msg, True)
            self.checkout_msg.setText("اول یک نفر را از لیست انتخاب کنید")
            return
        db.log_visit(row_id, "out")
        set_status(self.checkout_msg)
        self.checkout_msg.setText("خروج ثبت شد")
        self.refresh()

    @staticmethod
    def fill(lst, entries):
        current = lst.currentItem()
        keep = current.data(Qt.UserRole + 1) if current is not None else None
        lst.clear()
        if not entries:
            item = QListWidgetItem("موردی نیست")
            item.setFlags(Qt.NoItemFlags)
            item.setForeground(QColor("#A1A1AA"))
            lst.addItem(item)
            return
        for text, open_id, *rest in entries:
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, open_id)
            item.setData(Qt.UserRole + 1, rest[0] if rest else open_id)
            lst.addItem(item)
            if keep is not None and item.data(Qt.UserRole + 1) == keep:
                lst.setCurrentItem(item)

    def refresh(self):
        today = date.today()
        members = db.list_members()
        stats = Counter(db.status_of(m)[2] for m in members)
        inside = db.inside_members()
        counts = db.today_counts()

        self.kpi["inside"][0].setText(fa(len(inside)))
        self.kpi["entered"][0].setText(fa(counts["entered"]))
        self.kpi["denied"][0].setText(fa(counts["denied"]))
        self.kpi["active"][0].setText(fa(stats["active"] + stats["debt"]))
        self.kpi["active"][1].setText(f"منقضی: {fa(stats['expired'])}   بدون جلسه: {fa(stats['nosessions'])}")

        self.fill(self.lists["inside"], [
            (f"{r['name']}{' (مهمان)' if r['is_guest'] else ''}    ورود {fa(r['at'][11:16])}",
             None if r["is_guest"] else r["id"], r["id"])
            for r in inside
        ])

        expiring = []
        for m in members:
            if not m["active"] or m["expires"] < today:
                continue
            days = (m["expires"] - today).days
            parts = []
            if days <= 7:
                parts.append(f"{fa(days)} روز")
            if m["sessions_left"] <= 3:
                parts.append(f"{fa(m['sessions_left'])} جلسه")
            if parts:
                expiring.append((days, f"{m['name']}    {' و '.join(parts)} مانده", m["id"]))
        expiring.sort()
        self.fill(self.lists["expiring"], [(text, mid) for _, text, mid in expiring])

        debtors = sorted((m for m in members if m["active"] and m["debt"] > 0), key=lambda m: -m["debt"])
        self.fill(self.lists["debtors"], [(f"{m['name']}    {money(m['debt'])}", m["id"]) for m in debtors])

        self.updated.setText("آخرین به‌روزرسانی: " + fa(datetime.now().strftime("%H:%M")))