import re
from datetime import datetime, timedelta

from flask import request

from constants import GRADE_LEVELS, level_group_for_grade

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# SQL fragment that sorts grades in teaching order (Preschool, Grade 1 ... Grade 10)
GRADE_ORDER_SQL = "FIELD({col}, " + ", ".join(f"'{g}'" for g in GRADE_LEVELS) + ")"


def grade_order(col):
    return GRADE_ORDER_SQL.format(col=col)


def valid_email(value):
    return bool(EMAIL_RE.match(value)) and len(value) <= 254


def split_name(full_name):
    parts = full_name.strip().split(" ", 1)
    return parts[0], (parts[1] if len(parts) > 1 else "")


def round_avg(value):
    """AVG() comes back as Decimal/None. Python's round() keeps parity with the old dashboard."""
    return None if value is None else int(round(float(value)))


def add_class_fields(row):
    row["display_name"] = f"{row['grade']} - {row['section']}"
    row["level_group"] = level_group_for_grade(row["grade"])
    return row


# ---- Jinja filters ----
def pluralize(count, suffix="s"):
    return "" if count == 1 else suffix


def timesince(dt):
    if not dt:
        return ""
    seconds = int((datetime.now() - dt).total_seconds())
    if seconds < 60:
        return "less than a minute"
    for size, unit in ((86400, "day"), (3600, "hour"), (60, "minute")):
        if seconds >= size:
            n = seconds // size
            return f"{n} {unit}{'' if n == 1 else 's'}"
    return ""

def parse_day(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def date_filter(column):
    """Reads ?date_from=&date_to= (both optional). Returns (sql, params, date_from, date_to)."""
    d_from = parse_day(request.args.get("date_from"))
    d_to = parse_day(request.args.get("date_to"))
    sql, params = "", []
    if d_from:
        sql += f" AND {column} >= %s"
        params.append(d_from)
    if d_to:
        sql += f" AND {column} < %s"
        params.append(d_to + timedelta(days=1))   # include the whole "to" day
    return sql, params, d_from, d_to