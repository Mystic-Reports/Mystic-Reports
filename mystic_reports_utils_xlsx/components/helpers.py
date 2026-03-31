# mystic_reports_utils_xlsx/components/helpers.py
"""Display, date, domain, and filtering helpers for report components."""

from datetime import date, datetime, timedelta

from .constants import MONTHS_UA, PERIOD_MAP

# ── Display ──────────────────────────────────────────────────────────────


def label(field_name, labels=None):
    """Map field name to display label."""
    if labels:
        return labels.get(field_name, field_name)
    return field_name


def short_name(val):
    """'Dark Sun / Астероїд / 1 МБ' → '1 МБ'"""
    if isinstance(val, str) and " / " in val:
        return val.rsplit(" / ", 1)[-1]
    return val


def ua_date(val):
    """'February 2025' → 'Лютий 2025'"""
    if not isinstance(val, str):
        return val
    for eng, ua in MONTHS_UA.items():
        if eng in val:
            return val.replace(eng, ua)
    return val


def display(row, field):
    """Extract display value from a read_group record."""
    val = row.get(field)
    if val is None or val is False:
        return "\u2014"
    if not val and val != 0:
        return "\u2014"
    if isinstance(val, (list, tuple)) and len(val) == 2:
        return val[1]
    return val


def fmt_display(row, field, label_map=None):
    """Display + short_name + ua_date. Optional label_map for selection fields."""
    raw = display(row, field)
    if label_map and raw in label_map:
        return label_map[raw]
    raw = short_name(raw)
    raw = ua_date(raw)
    return raw


def numeric(val):
    if isinstance(val, (int, float)):
        return val
    return 0


def write_num(sheet, row_idx, col_idx, value, formats):
    num = numeric(value)
    fmt = "float" if isinstance(num, float) and num != int(num) else "number"
    sheet.write_number(row_idx, col_idx, num, formats[fmt])


def filter_falsy_groups(data, field):
    """Remove read_group rows where the groupby field is False/None."""
    return [r for r in data if r.get(field) not in (False, None)]


# ── Date ─────────────────────────────────────────────────────────────────


def x_display(rec, field, section):
    """Format X-axis label respecting date intervals."""
    interval = section.get("x_interval")
    if not interval:
        raw = display(rec, field)
        return short_name(str(raw) if raw is not None else "\u2014")

    range_info = rec.get("__range", {}).get(field, {})
    if range_info and "from" in range_info:
        dt = range_info["from"]
        if isinstance(dt, str):
            try:
                dt = datetime.strptime(dt, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                dt = datetime.strptime(dt, "%Y-%m-%d")
        if hasattr(dt, "date"):
            dt = dt.date()
        if interval == "day":
            return dt.strftime("%d.%m.%Y")
        if interval == "week":
            end = dt + timedelta(days=6)
            return f"{dt.strftime('%d.%m')} - {end.strftime('%d.%m')}"

    raw = rec.get(field)
    if isinstance(raw, (list, tuple)) and len(raw) == 2:
        raw = raw[1]
    return format_date_label(str(raw) if raw else "", interval)


def format_date_label(raw, interval):
    if not raw:
        return raw
    if interval == "day":
        for fmt in ("%Y-%m-%d", "%d %b %Y", "%d/%m/%Y"):
            try:
                return datetime.strptime(raw, fmt).strftime("%d.%m.%Y")
            except ValueError:
                continue
        return raw
    if interval == "week":
        if raw.startswith("W"):
            parts = raw.split()
            if len(parts) == 2:
                try:
                    wn = int(parts[0][1:])
                    yr = int(parts[1])
                    mon = datetime.strptime(f"{yr}-{wn}-1", "%G-%V-%u")
                    sun = mon + timedelta(days=6)
                    return f"{mon.strftime('%d.%m')} - {sun.strftime('%d.%m')}"
                except ValueError:
                    pass
        try:
            dt = datetime.strptime(raw, "%Y-%m-%d")
            end = dt + timedelta(days=6)
            return f"{dt.strftime('%d.%m')} - {end.strftime('%d.%m')}"
        except ValueError:
            pass
    return raw


def extract_date(rec, field):
    """Extract a datetime.date from a read_group record."""
    range_info = rec.get("__range", {}).get(field, {})
    if range_info and "from" in range_info:
        dt = range_info["from"]
        if isinstance(dt, str):
            try:
                return datetime.strptime(dt, "%Y-%m-%d %H:%M:%S").date()
            except ValueError:
                return datetime.strptime(dt, "%Y-%m-%d").date()
        if hasattr(dt, "date"):
            return dt.date()
        return dt
    val = rec.get(field)
    if isinstance(val, date):
        return val
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, str):
        try:
            return datetime.strptime(val, "%Y-%m-%d").date()
        except ValueError:
            pass
    return None


# ── Period / domain ──────────────────────────────────────────────────────


def period_dates(date_start, date_end, mode=None):
    if mode == "daily":
        return (date_end - timedelta(days=30), date_end)
    if mode == "weekly":
        from dateutil.relativedelta import relativedelta

        return (date_end - relativedelta(years=1), date_end)
    return (date_start, date_end)


def period_domain(date_start, date_end, date_field="date", mode=None):
    start, end = period_dates(date_start, date_end, mode)
    field = date_field.split(":")[0]
    return [(field, ">=", str(start)), (field, "<=", str(end))]


def full_domain(unit_domain, date_start, date_end, section):
    """Build complete domain from unit filter + section config.

    unit_domain: list of domain tuples, e.g. [("unit_id", "child_of", 6)]
    """
    domain = list(unit_domain)
    if extra := section.get("domain_extra"):
        domain.extend(extra)
    date_field = section.get("date_field", "date")
    mode = PERIOD_MAP.get(section.get("override_period"))
    domain.extend(period_domain(date_start, date_end, date_field, mode))
    return domain


def full_date_range(date_start, date_end, section):
    """Generate continuous date list for chart X-axis."""
    interval = section.get("x_interval")
    mode = PERIOD_MAP.get(section.get("override_period"))
    start, end = period_dates(date_start, date_end, mode)
    if isinstance(start, datetime):
        start = start.date()
    if isinstance(end, datetime):
        end = end.date()
    dates = []
    cur = start
    if interval == "week":
        days_since_sunday = (cur.weekday() + 1) % 7
        cur = cur - timedelta(days=days_since_sunday)
        while cur <= end:
            dates.append(cur)
            cur += timedelta(weeks=1)
    else:
        while cur <= end:
            dates.append(cur)
            cur += timedelta(days=1)
    return dates
