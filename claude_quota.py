"""Optional Claude Code statusLine command. Persist only quota numbers."""
import json
import os
import sys
import time
from pathlib import Path


def snapshot(data, now):
    limits = data.get("rate_limits") or {}
    result = {"observed": now}
    for key, name in (("five_hour", "primary"), ("seven_day", "secondary"), ("spend_limit", "spend")):
        w = limits.get(key)
        if w and all(type(w.get(k)) in (int, float) for k in ("used_percentage", "resets_at")):
            result[name] = {"used_percent": w["used_percentage"], "resets_at": w["resets_at"], "observed": now, "raised": now}
    return result


def record(home, data, now):
    dest = home / "buzzz-quota.json"
    snap = snapshot(data, now)
    if len(snap) == 1:
        return snap  # Startup and redraw events may contain no quota data.
    try:
        old = json.loads(dest.read_text(encoding="utf-8"))
        for key in ("primary","secondary","spend"):
            prev = old.get(key) or {}
            if prev.get("resets_at",0) > now and prev.get("observed",old["observed"]) > snap.get(key,{}).get("observed",0):
                snap[key] = dict(prev, observed=prev.get("observed",old["observed"]))
            elif (key in snap and abs(prev.get("resets_at",0) - snap[key]["resets_at"]) <= 120
                  and prev.get("used_percent",0) >= snap[key]["used_percent"]):
                # Same window, lower number: an idle terminal redrew an old value, or the limit was reset by hand.
                # Not known here; "raised" keeps its old time, and routing.merge() then trusts a later /usage answer.
                snap[key].update(used_percent=prev["used_percent"], raised=prev.get("raised", 0))
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        pass
    tmp = home / f".buzzz-quota-{os.getpid()}.tmp"
    tmp.write_text(json.dumps(snap), encoding="utf-8")
    tmp.replace(dest)
    return snap


if __name__ == "__main__":
    home = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    snap = record(home, json.load(sys.stdin.buffer), time.time())
    print("Claude", *[f"{k} {snap[k]['used_percent']:.0f}%" for k in ("primary","secondary","spend") if k in snap])
