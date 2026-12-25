import csv
from datetime import date, datetime, timedelta

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QFileDialog, QFrame, QHBoxLayout, QHeaderView,
    QLabel, QPushButton, QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

import db
from charts import BarChart, chart_card, kpi_card
from widgets import polish_combo, set_status
from utils import WEEKDAYS, fa, jdt, to_jalali, visit_stats

ABSENT_DAYS = 14
KINDS = {"in": "ورود", "out": "خروج", "denied": "رد شد"}


def write_csv(path, header, rows):
    # utf-8-sig so Excel shows Persian text correctly
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)


class ReportsPage(QWidget):
    PERIODS = (("امروز", "today"), ("۷ روز اخیر", "7"), ("۳۰ روز اخیر", "30"),
               ("۹۰ روز اخیر", "90"), ("این ماه", "month"))
    LEAD = Qt.AlignLeading | Qt.AlignVCenter

    def __init__(self):
        super().__init__()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        root = QVBoxLayout(inner)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        header = QHBoxLayout()
        header.addWidget(QLabel("گزارش‌ها", objectName="pageTitle"))
        header.addStretch()
        self.period = polish_combo(QComboBox())
        for label, key in self.PERIODS:
            self.period.addItem(label, key)
        self.period.setCurrentIndex(2)
        self.period.setToolTip("بازه‌ی زمانی گزارش")
        self.period.currentIndexChanged.connect(self.refresh)
        header.addWidget(self.period)
        for text, slot in (("خروجی تردد (اکسل)", self.export_log), ("خروجی مراجعات اعضا (اکسل)", self.export_members)):
            btn = QPushButton(text)
            btn.setProperty("action", True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setToolTip("دانلود خروجی اکسل (CSV)")
            btn.clicked.connect(slot)
            header.addWidget(btn)
        root.addLayout(header)

        kpis = QHBoxLayout()
        kpis.setSpacing(14)
        self.kpi = {}
        for key, title in (("total", "مراجعه در این بازه"), ("unique", "اعضای متمایز"),
                           ("per_day", "میانگین مراجعه روزانه"), ("stay", "میانگین مدت حضور"), ("peak", "شلوغ‌ترین ساعت")):
            frame, value, sub = kpi_card(title)
            self.kpi[key] = (value, sub)
            kpis.addWidget(frame, 1)
        root.addLayout(kpis)

        self.hours_chart = BarChart()
        self.days_chart = BarChart()
        hours_card, _ = chart_card("ساعات شلوغی باشگاه (ساعت ورود)", self.hours_chart)
        days_card, _ = chart_card("مراجعه به تفکیک روز هفته", self.days_chart)
        row = QHBoxLayout()
        row.setSpacing(14)
        row.addWidget(hours_card, 3)
        row.addWidget(days_card, 2)
        root.addLayout(row)

        self.mode = polish_combo(QComboBox())
        self.mode.addItems(["پرمراجعه‌ترین اعضا", f"غایب‌ها (بیش از {fa(ABSENT_DAYS)} روز بدون مراجعه)"])
        self.mode.setToolTip("نوع جدول گزارش")
        self.mode.currentIndexChanged.connect(self.fill_table)
        self.table = QTableWidget(0, 4)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setDefaultSectionSize(38)
        self.table.horizontalHeader().setMinimumSectionSize(90)
        self.table.setToolTip("نتایج بر اساس بازه و نوع گزارش انتخاب‌شده")
        self.table.setMinimumHeight(260)
        table_card = QFrame(objectName="card")
        lay = QVBoxLayout(table_card)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.addWidget(self.mode)
        lay.addWidget(self.table, 1)
        root.addWidget(table_card)

        self.msg = QLabel(objectName="muted")
        root.addWidget(self.msg)
        scroll.setWidget(inner)
        outer.addWidget(scroll)
        self.rows, self.stats, self.members = [], None, []
        self.refresh()

    def on_show(self):
        self.refresh()

    def date_range(self):
        today = date.today()
        key = self.period.currentData()
        if key == "today":
            start = today
        elif key == "month":
            start = today - timedelta(days=to_jalali(today)[2] - 1)
        else:
            start = today - timedelta(days=int(key) - 1)
        end = today + timedelta(days=1)
        return start, end, (end - start).days

    def refresh(self, *_):
        start, end, days = self.date_range()
        self.rows = db.visits_between(start.isoformat(), end.isoformat())
        self.stats = visit_stats(self.rows, days)
        self.members = db.list_members()
        st = self.stats

        self.kpi["total"][0].setText(fa(st["total"]))
        self.kpi["total"][1].setText(f"از {jdt(start.isoformat(), time=False)} تا امروز، شامل {fa(st['guests'])} مهمان")
        self.kpi["unique"][0].setText(fa(st["unique"]))
        self.kpi["unique"][1].setText(f"از {fa(len(self.members))} عضو ثبت‌شده")
        self.kpi["per_day"][0].setText(fa(f"{st['per_day']:.1f}".replace(".", "٫")))
        self.kpi["per_day"][1].setText("هر عضو در هر روز یک بار شمرده می‌شود")
        peak = st["peak_hour"]
        self.kpi["peak"][0].setText("—" if peak is None else f"{fa(peak)} تا {fa(peak + 1)}")
        self.kpi["peak"][1].setText("" if peak is None else f"{fa(st['hours'][peak])} مراجعه")
        avg, n = st["stay"]["all"]
        self.kpi["stay"][0].setText("—" if avg is None else f"{fa(round(avg))} دقیقه")
        avg_g, n_g = st["stay"]["guests"]
        note = f"از {fa(n)} خروج ثبت‌شده" if n else "هنوز خروجی ثبت نشده"
        if n_g:
            note += f"\nمهمان‌ها: {fa(round(avg_g))} دقیقه ({fa(n_g)} خروج)"
        self.kpi["stay"][1].setText(note)

        hours = st["hours"]
        used = [h for h in range(24) if hours[h]]
        lo, hi = min([5] + used), max([23] + used)
        span = list(range(lo, hi + 1))
        self.hours_chart.set_data([fa(h) for h in span], [hours[h] for h in span], 1,
                                  highlight=None if peak is None else span.index(peak))
        self.days_chart.set_data(WEEKDAYS, st["weekdays"], 1, highlight=st["peak_day"])
        self.fill_table()

    def fill_table(self, *_):
        if self.stats is None:
            return
        by_id = {m["id"]: m for m in self.members}
        today = date.today()
        if self.mode.currentIndex() == 0:
            headers = ["نام", "تعداد مراجعه", "آخرین مراجعه", "جلسه مانده"]
            items = sorted(self.stats["per_member"].items(), key=lambda kv: -kv[1]["count"])
            data = [(e["name"], fa(e["count"]), jdt(e["last"]),
                     fa(by_id[mid]["sessions_left"]) if mid in by_id else "—") for mid, e in items]
        else:
            headers = ["نام", "آخرین مراجعه", "روز غیبت", "جلسه مانده"]
            last = db.last_visits()
            absent = []
            for m in self.members:
                if db.status_of(m)[2] not in ("active", "debt") or m["id"] not in last:
                    continue
                gap = (today - date.fromisoformat(last[m["id"]][:10])).days
                if gap > ABSENT_DAYS:
                    absent.append((gap, m, last[m["id"]]))
            absent.sort(key=lambda t: -t[0])
            data = [(m["name"], jdt(at, time=False), fa(gap), fa(m["sessions_left"])) for gap, m, at in absent]
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        for c in range(len(headers)):
            self.table.horizontalHeaderItem(c).setTextAlignment(self.LEAD if c == 0 else Qt.AlignCenter)
        self.table.setRowCount(len(data))
        for r, row in enumerate(data):
            for c, text in enumerate(row):
                item = QTableWidgetItem(text)
                item.setTextAlignment(self.LEAD if c == 0 else Qt.AlignCenter)
                self.table.setItem(r, c, item)

    # ---- exports ----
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

    def export_log(self):
        rows = [(jdt(r["at"][:10], time=False, digits=False), r["at"][11:16],
                 r["name"] + (" (مهمان)" if r["is_guest"] else ""),
                 r["card_id"] or "", KINDS.get(r["kind"], r["kind"])) for r in self.rows]
        stamp = datetime.now().strftime("%Y%m%d")
        self.save_csv(f"gym-visits-{stamp}.csv", ["تاریخ", "ساعت", "نام", "شماره کارت", "نوع"], rows)

    def export_members(self):
        per = self.stats["per_member"]
        last = db.last_visits()
        rows = []
        for m in self.members:
            count = per[m["id"]]["count"] if m["id"] in per else 0
            last_at = jdt(last[m["id"]], time=False, digits=False) if m["id"] in last else ""
            rows.append((m["name"], m["phone"] or "", m["card_id"] or "", count, last_at,
                         m["sessions_left"], db.status_of(m)[0]))
        stamp = datetime.now().strftime("%Y%m%d")
        self.save_csv(f"gym-members-{stamp}.csv",
                      ["نام", "تلفن", "شماره کارت", "مراجعه در بازه", "آخرین مراجعه", "جلسه باقی‌مانده", "وضعیت"], rows)