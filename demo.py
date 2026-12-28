"""Made-up data for demo mode (screenshots, presentations): python server.py --demo"""
from pathlib import Path
import math
import time

import usage as _usage_mod


def _usage(day_m, total_m, ctx_k, sub_share=0.0, model="claude-opus-5-6", shape=(1, 3, 5, 4, 6, 8, 7, 9), tips=()):
    """Made-up but consistent usage numbers (millions of tokens, context in thousands)."""
    tok = int(total_m * 1e6)
    cr, cw, out = int(tok * 0.985), int(tok * 0.011), int(tok * 0.004)
    u = {"in": 0, "out": out, "cr": cr, "cw5": 0, "cw1h": cw}
    cost = _usage_mod.cost(model, u)
    day = int(day_m * 1e6)
    weights = list(shape) + [0] * (24 - len(shape))
    weights = weights[:24][::-1]
    spark = [int(day * w / sum(weights)) for w in weights]
    hist = [[0, 0] for _ in range(11)]
    for i, n in enumerate((40, 90, 120, 80, 50, 30, 12, 6, 2, 0, 0)):
        k = min(i, ctx_k // 100 + 1)
        hist[k][0] += n
        hist[k][1] += n * (k * 100_000 + 50_000)
    step = [0 if not w else int(ctx_k * 1000 * (0.8 + 0.05 * i)) for i, w in enumerate(weights)]
    return {"per_step": {"day": int(ctx_k * 1150), "week": int(ctx_k * 1250)}, "step_spark": step,
            "tok": tok, "cost": round(cost, 2), "in": 0, "out": out, "cr": cr, "cw": cw, "think": out // 3,
            "req": sum(h[0] for h in hist), "cache_hit": 0.99,
            "hour": {"tok": spark[-1], "cost": round(cost * spark[-1] / tok, 2)},
            "day": {"tok": day, "cost": round(cost * day / tok, 2)}, "spark": spark,
            "models": {model: {"tok": tok, "cost": round(cost, 2), "out": out, "req": 300}},
            "sub_tok": int(tok * sub_share), "sub_cost": round(cost * sub_share, 2), "subs": [],
            "context": ctx_k * 1000, "max_context": int(ctx_k * 1300), "rebuilds": 0, "rebuild_tok": 0,
            "cross_msgs": 4, "cross_tok": int(ctx_k * 4000), "ctx_hist": hist, "first": 0, "last": 0,
            "win": {"tok": day, "cost": round(cost * day / tok, 2), "req": 180, "cr": int(day * 0.985), "inp": int(day * 0.996),
                    "out": int(day * 0.004), "sub_tok": int(day * sub_share), "own_req": 150, "own_ctx": 150 * int(ctx_k * 1150),
                    "step": int(ctx_k * 1150), "active": 6 * 3600, "bins": [v // 2 for v in spark for _ in (0, 1)],
                    "models": {model: {"tok": day, "cost": round(cost * day / tok, 2)}}}}, list(tips)


def _iso(seconds_ago):
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - seconds_ago)) + ".000Z"


def _minute(id_, status, subs, now):
    """A made-up speed that goes gently up and down."""
    n = int(id_[-2:])
    burn = int((6000 + n * 7919 % 46000) * (1 + 0.3 * math.sin(now / 9 + n))) if status == "working" else 0
    busy = [f"s{i}" for i, s in enumerate(subs) if not s[1]]
    return {"fresh": burn, "cached": burn * 14, "requests": burn // 6000, "burn": burn, "loop": None,
            "speed": burn, "steps": burn // 1500, "again": 0, "reread": burn * 60,
            "subs": {s: burn // (len(busy) + 1 + i) for i, s in enumerate(busy)} if burn else {}}


def _agent(id_, title, project, status, activity, age, prompt, text, feed, subagents=(), running=True,
           branch="main", mode="terminal", asks=None, use=None):
    now = time.time()
    return {
        "id": id_, "title": title, "has_title": True, "project": project,
        "cwd": f"C:\\Users\\demo\\{project.lower().replace(' ', '-')}", "cwd_start": None, "branch": branch,
        "model": "claude-opus-5-6", "effort": "high" if title != "research" else "medium", "pending": None, "wsl": False, "running": running, "live_name": title,
        "mode": mode if running else None, "pid": None, "job": id_[-8:], "asks": asks,
        "mtime": now - age, "age": age, "status": status, "activity": activity,
        "last_prompt": prompt, "last_text": text,
        "feed": [{"ts": _iso(s), "kind": k, "text": x, "tool": tool}
                 for s, k, x, tool in sorted(feed, key=lambda e: -e[0])],          # chronological, like real data
        "subagents": [{"id": f"s{i}", "description": d, "type": "general-purpose", "done": done,
                       "mtime": now - a, "age": a,
                       "now": None if done else {"tool": rest[0], "text": rest[1]} if rest else None}
                      for i, (d, done, a, *rest) in enumerate(subagents)],
        "usage": dict(use[0], minute=_minute(id_, status, subagents, now)) if use else None,
        "cache_age": age + 60, "compact": None,
        "tips": [{"k": k, "p": p} for k, p in use[1]] if use else [],
    }


def _id(n):
    return f"00000000-0000-4000-8000-{n:012d}"


ASK, AGAIN = "demo-ask", 60       # the made-up request comes back a minute after the answer, for another try
COMMAND = "gh pr checkout 42 && npm test"
_answer = {"t": 0.0, "choice": ""}


def _answered():
    """What was chosen for the made-up request, or None while it waits."""
    return _answer["choice"] if time.time() - _answer["t"] < AGAIN else None


def answer(d):
    """Answers the made-up request. Nothing runs."""
    if d.get("id") != ASK or d.get("choice") not in ("allow", "always", "deny") or _answered():
        return False
    _answer.update(t=time.time(), choice=d["choice"])
    return True


_marks = {"pin": {}, "away": {}}


def mark(d):
    """Pins and archives in memory."""
    import marks
    by = {a["id"]: a for p in state()["projects"] for a in p["agents"]}
    if d.get("mark") not in ("pin", "unpin", "away", "back") or not isinstance(d.get("ids"), list):
        return False, "demo", {}
    n, left = marks.change(_marks, d["ids"], d["mark"], by)
    return (False, "mark_busy", {"n": left}) if left and not n else (True, "mark_" + d["mark"] + ("_some" if left else ""), {"n": n, "left": left})


def _review(project):
    done, use = _answered(), _usage(5, 22, 120, shape=(0, 1, 2, 3))
    start, ask = (650, "text", "Starting with PR #42 from backend.", None), (20, "tool", COMMAND, "Bash")
    status, activity, age, text, feed = {
        None: ("stuck", {"k": "asks", "kind": "approval", "mode": "background"}, 20, start[2], [ask, start]),
        "deny": ("waiting", {"k": "idle", "mode": "background"}, 2, "OK, I did not run it. What should I do instead?",
                 [(2, "text", "OK, I did not run it. What should I do instead?", None), start]),
    }.get(done, ("working", {"k": "tool", "tool": "Bash", "text": COMMAND}, 2, start[2], [(2, *ask[1:]), start]))
    a = _agent(_id(4), "review", project, status, activity, age, "review the team's PRs", text, feed,
               mode="background", asks=None if done else "approval", use=use)
    return a if done else dict(a, ask=ASK)


def timeline():
    """A made-up morning of one agent."""
    now, out = time.time(), []
    for ago_, kind, text, tool, detail, ok, ms, *error in [
            (7400, "start", "", None, "", None, None),
            (7390, "you", "implement card payments", None, "", None, None),
            (7300, "read", "orders.py", "Read", "C:/work/online-shop/orders.py", True, 200),
            (6900, "sub", "Find every place that reads the order total", "Agent", "", True, 95000),
            (6100, "edit", "payments.py", "Edit", "C:/work/online-shop/payments.py", True, 300),
            (5900, "test", "Run the payment tests", "Bash", "pytest tests/test_payments.py", False, 14000,
             "FAILED tests/test_payments.py::test_partial - assert 40 == 100"),
            (5600, "edit", "payments.py", "Edit", "C:/work/online-shop/payments.py", True, 300),
            (5400, "test", "Run the payment tests", "Bash", "pytest tests/test_payments.py", True, 15000),
            (5300, "git", "Commit the /pay endpoint", "Bash", "git commit -m \"Add the /pay endpoint\"", True, 900),
            (5200, "out", "→ review: PR #42 is ready for review", "SendMessage", "", True, 400),
            (5190, "done", "The /pay endpoint is done and tested. Refunds are next.", None, "", None, None),
            (900, "in", "research: SCA needs a second factor above 30 EUR", None, "", None, None),
            (400, "cmd", "Look at the refund table", "Bash", "sqlite3 shop.db .schema", True, 300),
            (30, "test", "Run the refund tests", "Bash", "pytest tests/test_refunds.py", True, 9000)]:
        out.append(dict(t=now - ago_, kind=kind, text=text, tool=tool, detail=detail, ok=ok, ms=ms, n=1,
                        **({"error": error[0]} if error else {})))
    return {"ok": True, "events": out, "cut": False}


def chat(q):
    """The made-up conversation of one agent."""
    now = time.time()
    step = lambda ago_, kind, text, detail="", ok=True, **more: dict(t=now - ago_, kind=kind, text=text, detail=detail, ok=ok, n=1, **more)
    items = [
        {"k": "me", "t": now - 7390, "text": "implement card payments"},
        {"k": "steps", "t": now - 7300, "steps": [
            step(7300, "read", "orders.py"), step(6100, "edit", "payments.py"),
            step(5900, "test", "Run the payment tests", "pytest tests/test_payments.py", False,
                 error="FAILED tests/test_payments.py::test_partial - assert 40 == 100"),
            step(5600, "edit", "payments.py"), step(5400, "test", "Run the payment tests", "pytest tests/test_payments.py"),
            step(5300, "git", "Commit the /pay endpoint")]},
        {"k": "agent", "t": now - 5190, "text": "The **/pay** endpoint is done and tested.\n\n- a second payment for the same order is refused\n"
         "- the total is read in one place: `order.total`\n\n```python\ndef pay(order, card):\n    return bank.charge(card, order.total)\n```\n\nRefunds are next."},
        {"k": "ask", "t": now - 5100, "questions": ["Commit to feat/payments?"], "answers": {"Commit to feat/payments?": "Yes, commit"}},
        {"k": "other", "t": now - 900, "who": "research", "text": "SCA needs a second factor above 30 EUR"},
        {"k": "me", "t": now - 600, "text": "ok, now the refunds. partial ones too"},
        {"k": "steps", "t": now - 400, "steps": [step(400, "cmd", "Look at the refund table", "sqlite3 shop.db .schema"),
                                                 step(30, "test", "Run the refund tests", "pytest tests/test_refunds.py")]},
        {"k": "files", "t": now - 25, "id": "demo-files", "text": "The shop today: the overview and the usage page.",
         "files": [{"name": f.name, "size": f.stat().st_size, "v": 1} for f in SENT if f.is_file()]}]
    if q.get("sig") == ["demo"]:
        return {"ok": True, "same": True, "asks": [r for r in state()["asks"] if r["sid"] == q["sid"][0]]}
    return {"ok": True, "sig": "demo", "items": items, "cut": False, "asks": [r for r in state()["asks"] if r["sid"] == q["sid"][0]]}


SENT = [Path(__file__).resolve().parent / "docs" / n for n in ("studio.png", "usage.png", "features.md")]


def sent(q):
    n = q.get("n", "")
    return SENT[int(n)] if n in ("0", "1", "2") and SENT[int(n)].is_file() else None


def search(q):
    words = q.get("q", [""])[0].lower()
    hits = [{"sid": q_["sid"], "t": i["t"], "me": i["k"] == "me", "text": i["text"][:160], "title": q_["title"], "project": "Online shop"}
            for q_ in [{"sid": a["id"], "title": a["title"]} for a in state()["projects"][0]["agents"][1:2]]
            for i in chat({"sid": [q_["sid"]]})["items"] if words in i.get("text", "").lower()]
    return {"ok": True, "hits": hits}


def spent(project):
    """Made-up tokens per project, for about four months."""
    import spent as real
    now, agents = time.time(), {}
    for n, p in enumerate(state()["projects"]):
        for k, a in enumerate(p["agents"]):
            days = {}
            for back in range(0, 110 - 30 * n, 1 + k % 3):
                wave = (back * 7 + k * 5 + n * 3) % 11
                if wave > 2:
                    new = wave * 90_000 // (k + 1)
                    days[time.strftime("%Y-%m-%d", time.localtime(now - back * 86400))] = [new, new * 16, round(new * 9e-6, 2)]
            agents[a["id"]] = {"p": p["name"], "d": days}
    names = {p["name"] for p in state()["projects"]}
    return real.report(project, names, "@other", {a["id"]: a["title"] for p in state()["projects"] for a in p["agents"]}, kept=agents)


def git():
    now = time.time()
    commit = lambda i, ago_, text: {"id": i, "t": now - ago_, "text": text}
    repo = lambda branch, main, agents, files, ahead, commits: {
        "name": "online-shop", "folder": "C:/work/" + branch, "main": main, "branch": branch, "upstream": True, "ahead": ahead,
        "behind": 0, "changed": len(files), "conflicts": 0, "files": files, "agents": agents, "commits": commits}
    return {"ok": True, "repos": [
        repo("feat/payments", False, ["backend", "codex"], [["M", "payments.py"], ["??", "tests/test_refunds.py"]], 2,
             [commit("4be1c07", 5300, "Add the /pay endpoint"), commit("91d2f3a", 9000, "Order total in one place")]),
        repo("feat/cart", False, ["frontend"], [], 1, [commit("c03e9b1", 300, "Cart page, tested on mobile")]),
        repo("main", True, ["ops", "review"], [], 0, [commit("7aa0d52", 90000, "Checkout: new address form")])]}


def repo(q):
    """The made-up repository of the Git page."""
    r, me = git()["repos"][0], review({})["repos"][0]
    if "sid" in q:
        return {"ok": True, "repos": [{k: r[k] for k in ("folder", "name", "branch", "main")}]}
    if "file" in q:
        return review(q)
    if "commit" in q:
        return {"ok": True, "files": me["files"][:1]}
    if "hub" in q:
        return {"ok": True, "github": "example/online-shop", "gh": "ok", "seen": "private", "base": "main", "pr": None}
    files = [dict(f, stamp="1") for f in me["files"]] + [dict(me["files"][1], path=".env.local", hidden=True, stamp="1")]
    return {"ok": True, "folder": r["folder"], "name": r["name"], "main": False, "branch": r["branch"], "head": "4be1c07", "doing": "", "conflicts": 0,
            "files": files, "total": len(files), "last": r["commits"], "who": "You <you@example.com>", "base": "main", "agents": ["backend"],
            "remote": {"name": "origin", "url": "https://github.com/example/online-shop.git", "github": "example/online-shop", "there": "91d2f3a", "behind": 0,
                       "ahead": len(r["commits"]), "commits": r["commits"], "files": 3, "secret": []},
            "back": {"home": "C:/work/online-shop", "into": "main", "n": len(r["commits"]), "commits": r["commits"], "copy": True, "busy": ["ops"],
                     "left": [".env", "node_modules/"], "left_n": 2, "leads": False}}


def btw(sid):
    """Two made-up side questions, one still open."""
    now = time.time()
    return {"ok": True, "rows": [
        {"id": "a1", "q": "Why did you keep the total in cents?", "t": now - 900, "end": now - 893, "state": "done", "new": 1240, "read": 118000,
         "a": "Because the bank works in cents too. With **whole numbers** nothing is lost when a refund is split:\n\n- `refund(order, 40)` stays exact\n- the tests compare whole numbers"},
        {"id": "a2", "q": "What is still open before this can go live?", "t": now - 4, "state": "running", "a": ""}]}


def review(q):
    """The made-up changes of the agent "backend"."""
    f = lambda path, s, add, gone, mine: {"path": path, "old": None, "s": s, "add": add, "del": gone, "mine": mine, "hidden": False}
    files = [f("payments.py", "M", 4, 2, True), f("tests/test_refunds.py", "?", None, None, True), f("orders.py", "M", 1, 1, False)]
    if "file" in q:
        new = "?" in [x["s"] for x in files if x["path"] == q["file"][0]]
        return {"ok": True, "cut": False, "hidden": False, "binary": False, "rows": [["@", 0, 1, ""]] + [
            ["+", None, n + 1, t] for n, t in enumerate(["from payments import refund", "", "def test_partial_refund():", "    assert refund(order(100), 40).left == 60"])]
            if new else [["@", 41, 41, "def refund(order, amount):"], [" ", 41, 41, "def refund(order, amount):"],
                         ["-", 42, None, "    if amount > order.total:"], ["-", 43, None, "        return None"],
                         ["+", None, 42, "    left = order.total - order.refunded"], ["+", None, 43, "    if amount > left:"],
                         ["+", None, 44, "        raise RefundTooLarge(left)"], ["+", None, 45, "    order.refunded += amount"],
                         [" ", 44, 46, "    return bank.send_back(order.payment_id, amount)"]]}
    if "commit" in q:
        return {"ok": True, "files": files[:1]}
    r = git()["repos"][0]
    return {"ok": True, "repos": [{"name": r["name"], "folder": r["folder"], "main": False, "branch": r["branch"], "base": "origin/main",
                                   "total": 3, "open": 2, "files": files, "commits": r["commits"], "landed": False}],
            "tests": {"t": time.time() - 30, "text": "Run the refund tests", "ok": True, "error": "", "changed_after": False}}


def files(q):
    """Made-up files of a made-up shop."""
    texts = {
        "README.md": "# Online shop\n\nA small shop, used only to show BuzzzHub.\n",
        "payments.py": "from bank import charge, send_back\n\n\ndef pay(order, card):\n    \"\"\"Takes the money once.\"\"\"\n    return charge(card, order.total)\n\n\n"
                       "def refund(order, amount):\n    left = order.total - order.refunded      # what can still go back\n    if amount > left:\n"
                       "        raise RefundTooLarge(left)\n    order.refunded += amount\n    return send_back(order.payment_id, amount)\n",
        "orders.py": "class Order:\n    def __init__(self, total):\n        self.total, self.refunded = total, 0\n",
        "tests/test_refunds.py": "from payments import refund\n\ndef test_partial_refund():\n    assert refund(order(100), 40).left == 60\n",
        "web/cart.js": "// the cart of the visitor\nexport const total = items => items.reduce((sum, x) => sum + x.price * x.n, 0);\n"}
    if "file" in q:
        name = q["file"][0]
        return {"ok": True, "hidden": True} if name == ".env" else {"ok": name in texts, "text": texts.get(name, ""), "cut": False, "size": len(texts.get(name, ""))}
    if "folder" in q:
        return {"ok": True, "files": sorted([".env", *texts], key=str.lower), "cut": False}
    r = git()["repos"][0]
    return {"ok": True, "roots": [{k: r[k] for k in ("folder", "name", "branch", "main")}]}


def place():
    return {"ok": True, "folder": "C:/work/online-shop", "new": False, "git": {"branch": "main", "changed": 3, "name": "online-shop"}}


def tasks():
    now = int(time.time())
    row = lambda n, title, state, agent=0, body="", project="Online shop", **more: dict(
        {"id": f"task-{n}", "title": title, "body": body, "project": project, "agent": _id(agent) if agent else "", "state": state,
         "priority": "normal", "revision": 1, "updated": now - n * 600, "sent": now - n * 600}, **more)
    return [row(1, "Coupons in the cart", "todo", body="One code per order. Show the discount before paying.", priority="high"),
            row(2, "Send the invoice by email", "todo", body="A PDF, right after the payment."),
            row(3, "Shorter text on the first page", "todo", project="Landing page"),
            row(4, "Card payments and refunds", "doing", 2, "Partial refunds too. Done when the tests pass.", branch="task-card-payments"),
            row(5, "Rules for online payments", "doing", 9), row(6, "The cart page", "review", 3, "It must work on a phone.", branch="task-the-cart-page"),
            row(7, "German and French checkout", "review", 11), row(8, "Order numbers without gaps", "done"), row(9, "Faster product search", "done")]


def state():
    P = "Online shop"
    tool = lambda name, text: {"k": "tool", "tool": name, "text": text}
    agents = [
        _agent(_id(1), "ops", P, "working", tool("Bash", "Deploy to staging"), 4,
               "coordinate the team: backend does payments, frontend the cart, review checks",
               "I split the sprint: backend on payments, frontend on the cart. Deploying to staging.",
               [(9, "tool", "Deploy to staging", "Bash"),
                (40, "text", "Backend finished the payment endpoint, putting it on staging.", None),
                (95, "tool", "→ backend: payments are on staging, check the logs", "SendMessage"),
                (300, "you", "coordinate the team: backend does payments, frontend the cart", None)],
               subagents=[("Check staging config", False, 20, "Read", "staging.yaml"),
                          ("Test payments on staging", False, 8, "Bash", "npm run e2e"),
                          ("Summarise open PRs", True, 900)],
               use=_usage(46, 120, 380, 0.22, tips=[("big_context", {"k": 380})])),
        _agent(_id(2), "backend", P, "working", tool("Edit", "payments.py"), 2,
               "implement card payments",
               "The /pay endpoint is done, writing the refund tests.",
               [(2, "tool", "payments.py", "Edit"), (30, "tool", "Run the tests", "Bash"),
                (70, "text", "Payment tests pass. Refunds are next.", None),
                (120, "tool", "→ review: PR #42 is ready for review", "SendMessage")], branch="feat/payments",
               use=_usage(31, 64, 210)),
        _agent(_id(9), "research", P, "working", tool("WebSearch", "SCA rules for online payments 2026"), 3,
               "find out what the law requires for card payments", "Found the PSD2 rules, checking SCA now.",
               [(3, "tool", "SCA rules for online payments 2026", "WebSearch"),
                (60, "text", "Found the PSD2 rules, checking SCA now.", None)],
               use=_usage(9, 9, 90, shape=(2, 5, 3))),
        _agent(_id(3), "frontend", P, "waiting", {"k": "idle", "mode": "background"}, 240,
               "build the cart page", "The cart page is done and tested on mobile. Shall I add coupons?",
               [(240, "text", "The cart page is done and tested on mobile.", None),
                (300, "tool", "Screenshot of the cart on mobile", "Bash"), (600, "tool", "Cart.tsx", "Write")],
               branch="feat/cart", mode="background", use=_usage(12, 58, 160, shape=(0, 0, 0, 4, 8, 6))),
        _review(P),
        dict(_agent(_id(10), "codex", P, "working", tool("Bash", "pytest tests/test_refunds.py"), 5,
                    "[message from backend, via the BuzzzHub bridge] write the edge-case tests for refunds",
                    "Adding tests for partial and double refunds.",
                    [(5, "tool", "pytest tests/test_refunds.py", "Bash"), (40, "tool", "test_refunds.py", "Edit"),
                     (90, "text", "Adding tests for partial and double refunds.", None)],
                    mode="app", use=_usage(6, 14, 140, model="gpt-6.2-sol", shape=(0, 2, 4, 3))),
             engine="codex", model="gpt-6.2-sol", effort="high", job=None, live_name=None, cache_age=None),
        dict(_agent(_id(11), "translate", P, "waiting", {"k": "idle", "mode": "background"}, 1300,
                    "translate the checkout page into German and French",
                    "Both languages are in. Two German buttons are longer than their box.",
                    [(1300, "text", "Both languages are in. Two German buttons are longer than their box.", None),
                     (1400, "tool", "locales/fr.json", "Write"), (1500, "tool", "locales/de.json", "Write")],
                    running=False, use=_usage(0, 8, 60, model="deepseek/deepseek-chat", shape=(0, 0, 3, 5, 2))),
             engine="opencode", engine_name="OpenCode", model="deepseek/deepseek-chat", effort=None, job=None,
             live_name=None, cache_age=None),
        _agent(_id(5), "docs", P, "sleeping", {"k": "closed"}, 5 * 3600,
               "write the install guide", "The guide is ready in docs/install.md.",
               [(5 * 3600, "text", "The guide is ready in docs/install.md.", None)], running=False,
               use=_usage(3, 15, 70, shape=(0, 0, 0, 0, 0, 2, 3))),
        _agent(_id(6), "site", "Landing page", "working", tool("Write", "index.html"), 6,
               "redo the home page", "Redoing the top section with the new photo.",
               [(6, "tool", "index.html", "Write")]),
        _agent(_id(7), "check", "Landing page", "waiting", {"k": "idle", "mode": "terminal"}, 900,
               "check the site on mobile", "Everything looks fine, two images are too large.",
               [(900, "text", "Everything looks fine, two images are too large.", None)]),
        _agent(_id(8), "level-3", "Platformer game", "sleeping", {"k": "closed"}, 30 * 3600,
               "make level 3", "Level 3 is done.", [], running=False),
    ]
    links = [
        ("ops", "backend", 34, 95, "payments are on staging, check the logs"),
        ("ops", "frontend", 28, 400, "after the cart, build the checkout page"),
        ("backend", "ops", 22, 60, "the /pay endpoint is done"),
        ("backend", "review", 9, 120, "PR #42 is ready for review"),
        ("frontend", "ops", 17, 240, "the cart is done"),
        ("frontend", "backend", 11, 2000, "what does the /cart response look like?"),
        ("review", "backend", 7, 3000, "two comments on PR #40"),
        ("review", "ops", 5, 3500, "PR #40 approved"),
        ("ops", "review", 6, 700, "look at #42 first"),
        ("research", "backend", 3, 500, "SCA needs a second factor above 30 EUR"),
        ("@you", "ops", 4, 300, "coordinate the team"),
        ("backend", "codex", 2, 100, "write the edge-case tests for refunds"),
        ("check", "site", 3, 900, "two images are too large"),
        ("site", "check", 2, 1200, "I redid the home page, can you check?"),
    ]
    link_list = [{"from": a, "to": b, "n": n, "last": _iso(s), "recent": [{"ts": _iso(s), "text": t}]}
                 for a, b, n, s, t in links]
    projects = [
        {"name": P, "emoji": "🛒", "color": "#f2a65a", "description": "ops, backend, frontend, review, research",
         "prompt_suggestions": False},
        {"name": "Landing page", "emoji": "🌐", "color": "#8fb996", "description": "site + check"},
        {"name": "Platformer game", "emoji": "🎮", "color": "#b48ac7", "description": "levels and art"},
    ]
    for a in agents:
        a.setdefault("engine", "claude")
    for a in agents:
        if a["title"] == "backend":
            a["review"] = {"state": "done", "by": "Codex", "what": "uncommitted", "t": time.time() - 120, "text":
                           "- [P1] Refund larger than the payment is accepted — payments.py:88\n"
                           "  `refund()` checks the amount against the order total, not against what was actually "
                           "paid, so a partial payment can be refunded in full.\n"
                           "- [P3] The new /pay error code is missing from the API docs — docs/api.md"}
    for p in projects:
        p["agents"] = [a for a in agents if a["project"] == p["name"]]
    codex = {"available": True, "models": [["gpt-6.2-sol", "GPT-6.2 Sol", ["low", "medium", "high", "xhigh"]],
                                           ["gpt-6.1-terra", "GPT-6.1 Terra", ["low", "medium", "high"]]],
             "rate": {"primary": {"used_percent": 34, "window_minutes": 300, "resets_at": time.time() + 7200},
                      "secondary": {"used_percent": 12, "window_minutes": 10080}}}
    asks = [{"id": a["ask"], "sid": a["id"], "kind": "approval", "tool": "Bash", "t": time.time() - a["age"],
             "input": {"command": COMMAND, "description": "Get PR #42 and run its tests"}, "questions": [],
             "can_always": True} for a in agents if a.get("ask")]
    now, day = time.time(), 86400
    since = time.strftime("%Y-%m-%dT10:00:00Z", time.gmtime(now - 200 * day))

    def account(name, engine, plan, five, week, **more):
        w = {"primary": dict(used=five, reset=now + 8000, observed=now - 60, stale=False),
             "secondary": dict(used=week, reset=now + 3.2 * day, observed=now - 60, stale=False)}
        return dict({"name": name, "engine": engine, "folder": "C:/work/online-shop", "tasks": ["code", "review"], "occupied": False,
                     "windows": w, "quotaSetup": None, "paused": False, "managed": False, "reserve": 10, "reset": None,
                     "left": 100 - max(five, week), "agents": [], "busy": False, "default": name != "Work", "models": [],
                     "account": {"kind": "signed", "email": name.lower() + "@example.com", "plan": plan, "owner": name}}, **more)
    profiles = [
        account("Personal", "claude", "max", 42, 61, models=[{"name": "Fable", "used": 18.0, "reset": now + 3.2 * day}]),
        account("Work", "claude", "pro", 8, 23),
        account("Studio", "codex", "plus", 34, 12, free_resets={"n": 1, "until": now + 9 * day})]
    profiles[0]["account"].update(size="5x", since=since, extra=True, name="Alex")
    notes = {"subscriptions": {"Work": {"price": 20, "currency": "USD", "every": "month", "renews": "2026-01-14"},
                               "Studio": {"price": 200, "currency": "USD", "every": "year", "renews": "2026-06-03"},
                               "@copilot": {"price": 10, "currency": "USD", "every": "month", "renews": "2026-01-28", "plan": "Pro", "email": "alex@example.com"}}}
    import subscriptions
    for p in profiles:
        p["sub"] = subscriptions.view(notes, p["name"], p["account"])
    for a in agents:
        a["profile"] = {"claude": "Personal", "codex": "Studio"}.get(a["engine"])
    import marks
    if not _marks["pin"]:
        _marks["pin"][_id(3)] = [0, 0]
    marks.show(_marks, [a for p in projects for a in p["agents"]])
    return {"now": time.time(), "profiles": profiles, "subs": {"@copilot": subscriptions.view(notes, "@copilot")}, "asks": asks, "projects": projects,
            "tasks": tasks(), "overlaps": [{"file": "C:/work/online-shop/tests/test_refunds.py", "t": time.time() - 40, "agents": [
                {"sid": _id(10), "t": time.time() - 40}, {"sid": _id(2), "t": time.time() - 1500}]}], "links": link_list, "live_ok": True, "codex": codex, "trash": [],
            "engines": [{k: x[k] for k in ("id", "name", "found", "sessions")} for x in engines()["engines"]], "reviewer": None,
            "range": {"from": time.time() - 86400, "to": time.time(), "step": 1800}}


def engines():
    """The other programs, as /api/engines gives them: two are installed on this pretend computer."""
    import engines as real
    have = {"opencode": ("1.18.4", ["deepseek/deepseek-chat", "openrouter/moonshotai/kimi-k3", "ollama/qwen3-coder"], 3),
            "copilot": ("1.0.36", [], 0)}
    return {"ok": True, "engines": [
        {"id": k, "name": e["name"], "found": k in have, "sessions": have[k][2] if k in have else 0,
         "install": e["install"], "url": e["url"], "version": have[k][0] if k in have else None,
         "models": have[k][1] if k in have else [], "commands": "ask"} for k, e in real.ENGINES.items()]}
