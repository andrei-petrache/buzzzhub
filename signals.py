"""Rules that compare agents with each other. They only point something out; what to do is up to you."""
import os
import re

NEAR = 3600                 # s: two agents changed the same file this close together
FRESH = 2 * 3600            # s: and not longer ago than this
_SID = re.compile(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})")


def owner(path):
    """The session a transcript belongs to; a sub-agent's work counts as its lead's."""
    parts = re.split(r"[\\/]", str(path))
    m = _SID.findall(parts[-3] if len(parts) > 2 and parts[-2] == "subagents" else parts[-1])
    return m[-1] if m else None


def overlaps(files, known, now):
    """[{file, agents:[{sid, t}]}]: files successfully changed by two or more different agents within an hour.

    files: the usage index (transcript -> state with "edits": {file: time}). Two worktrees are two different files, and
    changes made by a shell command are not seen here."""
    seen = {}
    for path, s in list(files.items()):
        edits = s.get("edits")
        sid = owner(path) if edits else None
        if sid not in known:
            continue
        for f, t in list(edits.items()):
            if now - t <= FRESH and "/.claude/" not in f.replace("\\", "/").split("/worktrees/")[-1]:
                who = seen.setdefault(os.path.normcase(f), {"file": f, "who": {}})["who"]
                who[sid] = max(t, who.get(sid, 0))
    out = []
    for x in seen.values():
        who = sorted(x["who"].items(), key=lambda kv: -kv[1])
        if len(who) > 1 and who[0][1] - who[1][1] <= NEAR:
            out.append({"file": x["file"], "t": who[0][1], "agents": [{"sid": s, "t": t} for s, t in who[:6]]})
    return sorted(out, key=lambda x: -x["t"])[:20]
