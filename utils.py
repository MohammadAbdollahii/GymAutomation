from collections import defaultdict
from datetime import date, datetime

MONTHS = ("فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
          "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند")
_FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def fa(value):
    return str(value).translate(_FA)


def money(n):
    return f"{fa(format(int(n), ','))} تومان"


def to_jalali(d):
    gy, gm, gd = d.year, d.month, d.day
    offsets = (0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334)
    gy2 = gy + 1 if gm > 2 else gy
    days = (355666 + 365 * gy + (gy2 + 3) // 4 - (gy2 + 99) // 100
            + (gy2 + 399) // 400 + gd + offsets[gm - 1])
    jy = -1595 + 33 * (days // 12053)
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        return jy, 1 + days // 31, 1 + days % 31
    return jy, 7 + (days - 186) // 30, 1 + (days - 186) % 30


def month_length(jy, jm):
    if jm <= 6:
        return 31
    if jm <= 11:
        return 30
    return 30 if jy % 33 in (1, 5, 9, 13, 17, 22, 26, 30) else 29


def _jalali_day_number(jy, jm, jd):
    """Day count on the same scale to_jalali uses internally, computed from a Jalali date."""
    doy = (jm - 1) * 31 + (jd - 1) if jm <= 6 else 186 + (jm - 7) * 30 + (jd - 1)
    q33, rem = divmod(jy + 1595, 33)
    q4, add = divmod(rem, 4)
    within = doy if add == 0 else 365 * add + 1 + doy
    return 12053 * q33 + 1461 * q4 + within


def jalali_to_gregorian(jy, jm, jd):
    """(1405, 9, 3) -> date(2026, 11, 24). The anchor is Nowruz 1404."""
    anchor_g, anchor_j = date(2025, 3, 21), (1404, 1, 1)
    delta = _jalali_day_number(jy, jm, jd) - _jalali_day_number(*anchor_j)
    return date.fromordinal(anchor_g.toordinal() + delta)


def jalali_first_weekday(jy, jm):
    """Weekday of the 1st of a Jalali month, Saturday-first: Saturday=0 ... Friday=6 (for calendar grids)."""
    return (jalali_to_gregorian(jy, jm, 1).weekday() + 2) % 7


def format_jalali(d):
    """date -> '1405/09/03' (Latin digits; wrap with fa() for display)."""
    jy, jm, jd = to_jalali(d)
    return f"{jy:04d}/{jm:02d}/{jd:02d}"


_TO_LATIN = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def parse_jalali_date(text):
    """Parse a user-typed Jalali date ('1405/9/3', Persian digits, '-' or '.' separators) to a date.

    Raises ValueError with a Persian message when the text is not a real Jalali date."""
    cleaned = str(text or "").strip().translate(_TO_LATIN)
    for sep in ("-", "."):
        cleaned = cleaned.replace(sep, "/")
    parts = [p.strip() for p in cleaned.replace(" ", "").split("/") if p != ""]
    if len(parts) != 3:
        raise ValueError("تاریخ را کامل وارد کنید؛ مثلاً ۱۴۰۵/۰۹/۰۱")
    try:
        jy, jm, jd = (int(p) for p in parts)
    except ValueError:
        raise ValueError("تاریخ باید فقط عدد باشد؛ مثلاً ۱۴۰۵/۰۹/۰۱") from None
    if not 1200 <= jy <= 1600 or not 1 <= jm <= 12 or not 1 <= jd <= month_length(jy, jm):
        raise ValueError("تاریخ شمسی معتبر نیست")
    return jalali_to_gregorian(jy, jm, jd)


def shift_month(jy, jm, n):
    idx = jy * 12 + (jm - 1) + n
    return idx // 12, idx % 12 + 1


def jdt(iso, time=True, digits=True):
    """'2026-11-24 14:32:00' -> Persian digits, Jalali date."""
    y, m, d = to_jalali(date.fromisoformat(iso[:10]))
    text = f"{y}/{m:02d}/{d:02d}"
    if time and len(iso) >= 16:
        text += " " + iso[11:16]
    return fa(text) if digits else text


def revenue_stats(rows, today):
    cy, cm, cd = to_jalali(today)
    py, pm = shift_month(cy, cm, -1)
    month_len, prev_len = month_length(cy, cm), month_length(py, pm)
    by_month = defaultdict(int)
    cur_day, prev_day = [0] * 33, [0] * 33
    plans = defaultdict(int)
    today_total = 0
    discount_total = 0
    for r in rows:
        d = date.fromisoformat(r["at"][:10])
        y, m, dd = to_jalali(d)
        amount = r["amount"]
        by_month[(y, m)] += amount
        if d == today:
            today_total += amount
        if (y, m) == (cy, cm):
            cur_day[dd] += amount
            plans[r["plan"] or "پرداخت بدهی"] += amount
            discount_total += r["discount"]
        elif (y, m) == (py, pm):
            prev_day[dd] += amount

    def cumulative(arr, upto):
        out, total = [], 0
        for day in range(1, upto + 1):
            total += arr[day]
            out.append(total)
        return out

    cur_cum = cumulative(cur_day, cd)
    prev_cum = cumulative(prev_day, prev_len)
    month_total = cur_cum[-1]
    base = prev_cum[min(cd, prev_len) - 1]
    return {
        "today": today_total,
        "discounts_month": discount_total,
        "month": month_total,
        "change": (month_total - base) / base * 100 if base else None,
        "projection": month_total / cd * month_len,
        "month_len": month_len,
        "cur_cum": cur_cum,
        "prev_cum": prev_cum[:month_len],
        "months": [(MONTHS[m - 1], by_month.get((y, m), 0))
                   for y, m in (shift_month(cy, cm, n) for n in range(-5, 1))],
        "plans": sorted(plans.items(), key=lambda kv: -kv[1])[:5],
    }


WEEKDAYS = ("شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه")


def visit_stats(rows, days):
    """Counts one visit per member per day (the first entry), matching how sessions are charged."""
    hours, weekdays = [0] * 24, [0] * 7
    per_member, seen = {}, set()
    guests = 0
    first_in, last_out = {}, {}
    for r in rows:
        if r["kind"] == "out":
            key = (r["member_id"], date.fromisoformat(r["at"][:10]))
            if key in first_in:
                last_out[key] = r["at"]
            continue
        if r["kind"] != "in":
            continue
        at = r["at"]
        d = date.fromisoformat(at[:10])
        if (r["member_id"], d) in seen:
            continue
        seen.add((r["member_id"], d))
        first_in[(r["member_id"], d)] = (at, bool(r["is_guest"]))
        hours[int(at[11:13])] += 1
        weekdays[(d.weekday() + 2) % 7] += 1
        if r["is_guest"]:
            guests += 1
            continue
        entry = per_member.setdefault(r["member_id"], {"name": r["name"], "count": 0, "last": at})
        entry["count"] += 1
        entry["last"] = max(entry["last"], at)
    stays = {False: [], True: []}
    for key, out in last_out.items():
        at, is_guest = first_in[key]
        minutes = (datetime.fromisoformat(out) - datetime.fromisoformat(at)).total_seconds() / 60
        if minutes > 0:
            stays[is_guest].append(minutes)

    def summary(values):
        return (sum(values) / len(values) if values else None, len(values))

    total = sum(hours)
    return {
        "stay": {"all": summary(stays[False] + stays[True]),
                 "members": summary(stays[False]), "guests": summary(stays[True])},
        "total": total,
        "unique": len(per_member),
        "guests": guests,
        "per_day": total / max(days, 1),
        "hours": hours,
        "weekdays": weekdays,
        "peak_hour": max(range(24), key=lambda h: hours[h]) if total else None,
        "peak_day": max(range(7), key=lambda i: weekdays[i]) if total else None,
        "per_member": per_member,
    }