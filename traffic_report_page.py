from datetime import date, datetime, timedelta

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QFileDialog, QFrame, QHBoxLayout, QHeaderView, QLabel,
    QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

import db
from reports_page import write_csv
from utils import fa, format_jalali, jdt, parse_jalali_date
from widgets import JalaliDateEdit, set_status

KINDS = {"in": "ورود", "out": "خروج", "denied": "رد شد"}
LEAD = Qt.AlignLeading | Qt.AlignVCenter
CENTER = Qt.AlignCenter


class TrafficReportPage(QWidget):
    """Every visit event (entry, exit, denied — members and guests) between two Jalali dates."""

    def __init__(self):
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        header = QHBoxLayout()
        header.addWidget(QLabel("گزارش تردد", objectName="pageTitle"))
        header.addStretch()
        self.count_label = QLabel(objectName="statusPill")
        header.addWidget(self.count_label)
        root.addLayout(header)

        root.addWidget(self.build_controls())

        self.msg = QLabel(objectName="muted")
        self.msg.setWordWrap(True)
        root.addWidget(self.msg)

        root.addWidget(self.build_table_card(), 1)

        today = date.today()
        self.start_edit.setText(fa(format_jalali(today - timedelta(days=29))))
        self.end_edit.setText(fa(format_jalali(today)))
        self.rows = []
        self.range_dates = None
        self.refresh()

    def build_controls(self):
        card = QFrame(objectName="card")
        lay = QHBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(10)

        self.start_edit = JalaliDateEdit()
        self.end_edit = JalaliDateEdit()
        for field, label in ((self.start_edit, "تاریخ شروع"), (self.end_edit, "تاریخ پایان")):
            field.setPlaceholderText("مثلاً ۱۴۰۵/۰۹/۰۱")
            field.setAccessibleName(label)
            field.setToolTip(f"{label} را به‌صورت شمسی تایپ کنید یا از دکمه‌ی تقویم انتخاب کنید؛ مثلاً ۱۴۰۵/۰۹/۰۱")
            field.returnPressed.connect(self.refresh)
            field.date_chosen.connect(self.refresh)
        for label, field in (("از تاریخ", self.start_edit), ("تا تاریخ", self.end_edit)):
            lay.addWidget(QLabel(label, objectName="muted"))
            lay.addWidget(field, 1)

        self.show_btn = QPushButton("نمایش")
        self.show_btn.setProperty("primary", True)
        self.show_btn.setCursor(Qt.PointingHandCursor)
        self.show_btn.setToolTip("نمایش ترددهای بین دو تاریخ انتخاب‌شده")
        self.show_btn.clicked.connect(self.refresh)
        lay.addWidget(self.show_btn)

        self.export_btn = QPushButton("خروجی اکسل")
        self.export_btn.setProperty("action", True)
        self.export_btn.setCursor(Qt.PointingHandCursor)
        self.export_btn.setToolTip("دانلود همین بازه به‌صورت فایل اکسل (CSV)")
        self.export_btn.clicked.connect(self.export_report)
        lay.addWidget(self.export_btn)
        return card

    def build_table_card(self):
        card = QFrame(objectName="card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(12, 12, 12, 12)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["تاریخ", "ساعت", "نام", "شماره کارت", "نوع تردد"])
        for c in range(5):
            self.table.horizontalHeaderItem(c).setTextAlignment(LEAD if c in (0, 2) else CENTER)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setDefaultSectionSize(38)
        self.table.horizontalHeader().setMinimumSectionSize(90)
        self.table.setToolTip("همه‌ی ترددهای بازه‌ی انتخاب‌شده؛ مهمان‌ها هم در فهرست هستند")
        lay.addWidget(self.table, 1)
        return card

    def on_show(self):
        self.refresh()

    def _read_range(self):
        try:
            start = parse_jalali_date(self.start_edit.text())
        except ValueError as e:
            raise ValueError(f"تاریخ شروع درست نیست: {e}") from None
        try:
            end = parse_jalali_date(self.end_edit.text())
        except ValueError as e:
            raise ValueError(f"تاریخ پایان درست نیست: {e}") from None
        if start > end:
            raise ValueError("تاریخ شروع نمی‌تواند بعد از تاریخ پایان باشد")
        return start, end

    def refresh(self, *_):
        try:
            start, end = self._read_range()
        except ValueError as e:
            self.say(str(e), error=True)
            return
        self.range_dates = (start, end)
        self.rows = db.visits_between(start.isoformat(), (end + timedelta(days=1)).isoformat())
        self.fill_table()
        self.count_label.setText(f"تعداد رکورد: {fa(len(self.rows))}")
        self.export_btn.setEnabled(bool(self.rows))
        self.say("")

    def fill_table(self):
        self.table.setRowCount(len(self.rows))
        for r, row in enumerate(self.rows):
            values = (jdt(row["at"][:10], time=False), fa(row["at"][11:16]),
                      row["name"] + (" (مهمان)" if row["is_guest"] else ""),
                      fa(row["card_id"]) if row["card_id"] else "—",
                      KINDS.get(row["kind"], row["kind"]))
            for c, text in enumerate(values):
                item = QTableWidgetItem(text)
                item.setTextAlignment(LEAD if c in (0, 2) else CENTER)
                self.table.setItem(r, c, item)

    def say(self, text, error=False):
        set_status(self.msg, error)
        self.msg.setText(text)

    def save_csv(self, default_name, header, rows):
        path, _ = QFileDialog.getSaveFileName(self, "ذخیره‌ی فایل", default_name, "Excel / CSV (*.csv)")
        if not path:
            return
        try:
            write_csv(path, header, rows)
        except OSError as e:
            self.say(f"ذخیره نشد (اگر فایل در اکسل باز است آن را ببندید): {e}", error=True)
            return
        self.say(f"ذخیره شد: {path}")

    def _export_default_name(self):
        """Suggested download name carrying the displayed range, e.g. gym-traffic-1405-09-05_1405-10-04.csv."""
        dates = self.range_dates
        if dates is None:
            try:
                dates = self._read_range()
            except ValueError:
                dates = (date.today(), date.today())
        start, end = dates
        fmt = lambda d: format_jalali(d).replace("/", "-")
        return f"gym-traffic-{fmt(start)}_{fmt(end)}.csv"

    def export_report(self):
        if not self.rows:
            self.say("رکوردی برای خروجی نیست", error=True)
            return
        rows = [(jdt(r["at"][:10], time=False, digits=False), r["at"][11:16],
                 r["name"] + (" (مهمان)" if r["is_guest"] else ""), r["card_id"] or "",
                 KINDS.get(r["kind"], r["kind"])) for r in self.rows]
        self.save_csv(self._export_default_name(),
                      ["تاریخ", "ساعت", "نام", "شماره کارت", "نوع تردد"], rows)
