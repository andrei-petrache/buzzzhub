"""What each account costs and when it is paid again. The programs do not tell it, so the user writes it once; for a
Claude account the next payment is guessed from the day the subscription began, and the page says it is a guess."""
import calendar
import re
from datetime import date, datetime

EVERY = {"month": 1, "year": 12}


def day(text):
    try:
        return date.fromisoformat(text) if re.fullmatch(r"\d{4}-\d\d-\d\d", str(text or "")) else None
    except ValueError:
        return None


def following(start, months, today):
    """The first payment day from today on; the 31st becomes the last day of a shorter month."""
    if start >= today:
        return start
    n = ((today.year - start.year) * 12 + today.month - start.month) // months * months
    while True:
        y, m = divmod(start.year * 12 + start.month - 1 + n, 12)
        d = date(y, m + 1, min(start.day, calendar.monthrange(y, m + 1)[1]))
        if d >= today:
            return d
        n += months


def began(text):
    """The local day of an ISO time such as 2025-11-02T10:00:00.123Z."""
    try:
        return datetime.fromisoformat(str(text).replace("Z", "+00:00")).astimezone().date()
    except (ValueError, OSError, OverflowError):
        return None


def clean(d, other=False):
    """The fields worth keeping from the form, {} when all are empty, None when one is wrong."""
    out = {}
    price = d.get("price")
    if price not in (None, ""):
        if type(price) not in (int, float) or not 0 <= price <= 1000000:
            return None
        out.update(price=round(price, 2), currency=str(d.get("currency") or "").strip().upper())
        if not re.fullmatch(r"[A-Z]{3}", out["currency"]):
            return None
    if d.get("renews"):
        if not day(d["renews"]):
            return None
        out["renews"] = d["renews"]
        if d.get("ends") is True:
            out["ends"] = True
    if other:                                   # the other programs do not say who is signed in
        for k in ("email", "plan"):
            v = str(d.get(k) or "").strip()
            if len(v) > 80 or not v.isprintable():
                return None
            if v:
                out[k] = v
    if out:
        if d.get("every") not in EVERY:
            return None
        out["every"] = d["every"]
    return out


def save(cfg, key, d, owner=None, other=False):
    got = clean(d, other)
    if got is None:
        return False
    rows = cfg.setdefault("subscriptions", {})
    if got:
        rows[key] = dict(got, owner=owner) if owner else got
    else:
        rows.pop(key, None)
    return True


def view(cfg, key, account=None, today=None):
    today = today or date.today()
    account = account or {}
    s = (cfg.get("subscriptions") or {}).get(key)
    s = dict(s) if isinstance(s, dict) else {}
    owner = s.pop("owner", None)
    if owner and account.get("owner") and owner != account["owner"]:
        s = {}                                  # written for the account that was signed in here before
    start = day(s.get("renews"))
    if start:
        at = start if s.get("ends") else following(start, EVERY.get(s.get("every"), 1), today)
        return dict(s, next=at.isoformat(), days=(at - today).days)
    since = began(account.get("since")) if account.get("since") else None
    if since and s.get("every", "month") == "month":
        at = following(since, 1, today)
        return dict(s, next=at.isoformat(), days=(at - today).days, guess=True)
    return s
