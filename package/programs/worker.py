"""Runs only inside the closed room. worker.py search REQUEST OUT | judge REQUEST RECORD NONCE OUT
search: the engine looks for a better policy. judge: parent and child on fresh tasks with the same random numbers; every formula found is written down so that others can score it."""
import json, os, statistics as St, sys
from pathlib import Path
sys.dont_write_bytecode = True; sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); import engine as E; K = E.K
def write(p, rows):
    t = Path(p + ".part"); t.write_text("".join(K.canon(r) + "\n" for r in rows)); f = os.open(t, os.O_RDONLY); os.fsync(f); os.close(f); os.replace(t, p)
q = json.loads(Path(sys.argv[2]).read_text())
if sys.argv[1] == "search": write(sys.argv[3], E.run(q["config"]))
else:
    child = json.loads(Path(sys.argv[3]).read_text().splitlines()[-1])["policy"]; out, u = [], q["judge"]["units"]; m = K.Meter(q["judge"]["limit"])
    for name, s in q["judge"]["sets"].items():
        for i in range(s["tasks"]):
            text = f"trial/{s['families'][i % len(s['families'])]}/cycle/{sys.argv[4]}/{name}/{i}"; t = K.Task(text)
            for arm, p in (("parent", q["parent"]["policy"]), ("child", child)):
                r = K.search(t, u, p, K.seed_of(text), (), (), (u // 4, u // 2), 0, m, "judge"); f = [*r["marks"], r["best"]]; out.append({"set": name, "i": i, "task": text, "arm": arm, "formulas": f, "score": St.fmean(K.score(x, t) for x in f), "used": r["used"]})
    write(sys.argv[5], out)
