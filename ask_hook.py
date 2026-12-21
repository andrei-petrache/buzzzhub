"""Claude Code hook (asks.py): hands a permission request or a question to BuzzzHub and prints its answer.
Silent on any failure, so Claude asks the usual way. "--window": installed for the agents you open yourself."""
import json
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    try:
        d = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        if "--window" in sys.argv:
            d["window"] = True
        port = int((HERE / "cache" / "port.txt").read_text(encoding="utf-8").strip())
        key = (HERE / "cache" / "ask.key").read_text(encoding="utf-8").strip()
        req = urllib.request.Request(f"http://127.0.0.1:{port}/api/ask", json.dumps(d).encode("utf-8"),
                                     {"Content-Type": "application/json", "X-BuzzzHub-Key": key})
        with urllib.request.urlopen(req, timeout=30 * 60) as r:
            out = json.loads(r.read().decode("utf-8"))
    except Exception:                       # noqa: BLE001  BuzzzHub closed, restarted or too slow: no answer
        return
    if isinstance(out, dict) and out.get("hookSpecificOutput"):
        sys.stdout.write(json.dumps(out))


if __name__ == "__main__":
    main()
