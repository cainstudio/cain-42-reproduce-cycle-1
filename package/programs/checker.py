"""Second opinion. Standard library only; loads neither the engine nor Genesis. checker.py DIR prints a JSON report; `ok` only if nothing differs.
Own code for: record chain, lineage, choice of the child, tasks, formula values, straight-line fit, packing, statistics.
Does NOT check: that the search really found these formulas (cycle.py repeat does, with the same code). Written in the same project: an internal check."""
import hashlib, json, math, random, sys
from pathlib import Path
canon = lambda x: json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False); sha = lambda x: hashlib.sha256(canon(x).encode()).hexdigest()
NAMES = "c x y + - * / max min sin exp abs sq sqrt".split(); BINARY = set("+ - * / max min".split()); UNARY = set("sin exp abs sq sqrt".split())
FAMILY = {"sums": "+ - *", "ratios": "+ * /", "waves": "+ * sin", "corners": "+ - max min abs"}; FAMILY = {k: v.split() for k, v in FAMILY.items()}
clip = lambda v: max(1, min(60, round(v))); PACK = {"packing, weibull": lambda r: clip(r.weibullvariate(27, 3)), "packing, uniform": lambda r: r.randint(12, 40), "packing, skewed": lambda r: clip(3 + r.weibullvariate(16, 1.5))}
def value(f, x, y):
    """Value of a formula in prefix order at one point."""
    def go(i):
        n, c = NAMES[f[i][0]], f[i][1]
        if n == "c": return c, i + 1
        if n in "xy": return (x if n == "x" else y), i + 1
        a, i = go(i + 1)
        if n in BINARY:
            b, i = go(i)
            if n == "+": return a + b, i
            if n == "-": return a - b, i
            if n == "*": return a * b, i
            if n == "/": return (a if abs(b) < 1e-6 else a / b), i
            return ((a if a > b else b) if n == "max" else (a if a < b else b)), i
        if n == "sin": return (math.sin(a) if math.isfinite(a) else math.nan), i
        if n == "exp": return math.exp(20 if a > 20 else a), i
        return (abs(a) if n == "abs" else a * a if n == "sq" else math.sqrt(abs(a))), i
    v, end = go(0)
    if end != len(f): raise ValueError("formula has parts left over")
    return v
def line(f, t):
    """Best straight line t = a + b f, and the share of the variance that stays."""
    n = len(f); mf, mt = sum(f) / n, sum(t) / n; ff = sum((p - mf) * (p - mf) for p in f); ft = sum((p - mf) * (q - mt) for p, q in zip(f, t)); tt = sum((q - mt) * (q - mt) for q in t)
    if not math.isfinite(ff) or not math.isfinite(ft) or ff < 1e-12 or tt < 1e-12: return mt, 0.0, 1.0
    return mt - ft / ff * mf, ft / ff, max(0.0, 1 - ft * ft / (ff * tt))
def spread(v): m = math.fsum(v) / len(v); return math.sqrt(math.fsum((x - m) ** 2 for x in v) / len(v))
def task(text):
    family = text.split("/", 2)[1]; r = random.Random("genesis/" + text)
    if family in PACK: S = [[PACK[family](r) for _ in range(400)] for _ in range(4)]; return ("pack", S[2:])
    def tree(d):
        if d <= 0 or d < 3 and r.random() < .15:
            if r.random() < .3: return [[0, round(r.uniform(-3, 3), 3)]]
            return [[r.choice((1, 2)), 0.0]]
        o = r.choice(FAMILY[family]); out = [[NAMES.index(o), 0.0]]
        for _ in range(2 if o in BINARY else 1): out += tree(d - 1)
        return out
    for _ in range(1000):
        f = tree(r.choice((3, 4))); P = [[[r.uniform(-3, 3) for _ in range(64)] for _ in "xy"] for _ in "ab"]
        if len(f) > 64: continue
        W = [[value(f, x, y) for x, y in zip(*p)] for p in P]
        if not all(math.isfinite(v) and abs(v) < 1e4 for w in W for v in w): continue
        if min(line(p[k], w)[2] for k in (0, 1) for p, w in zip(P, W)) > .2 and min(map(spread, W)) > .05: return ("points", P, W)
    raise ValueError("no task")
def waste(f, items):
    """Online packing, bins of 60: the bin with the highest value takes the item, equal values the fullest."""
    left, used, seen = {}, 0, {}
    for s in items:
        if s not in seen: seen[s] = [-math.inf if math.isnan(v) else v for v in (value(f, 3. * s / 60, 3. * g / 60) for g in range(61 - s))]
        fits = [g for g in range(61 - s) if g + s == 60 or left.get(g + s, 0) > 0]; g = max(fits, key=lambda g: (seen[s][g], -g))
        if g + s == 60: used += 1
        else: left[g + s] -= 1
        if g: left[g] = left.get(g, 0) + 1
    return used / math.ceil(sum(items) / 60) - 1
def score(f, t):
    if t[0] == "pack": w = lambda g: sum(waste(g, q) for q in t[1]) / 2; return 100 * (w([[1, 0.0]]) - w(f))
    a, b, _ = line([value(f, x, y) for x, y in zip(*t[1][0])], t[2][0]); v = [value(f, x, y) for x, y in zip(*t[1][1])]; q = t[2][1]; m = sum(q) / 64
    e = sum((a + b * p - z) * (a + b * p - z) for p, z in zip(v, q)) / sum((z - m) ** 2 for z in q); return -math.log10(min(1, max(1e-4, e))) if math.isfinite(e) else 0.0
def check(d):
    d = Path(d); bad = []; say = bad.append; read = lambda n: [json.loads(x) for x in (d / n).read_text().splitlines()]; q = json.loads((d / "request.json").read_text()); rec, raw = read("record.jsonl"), read("judge.jsonl")
    head = "0" * 64
    for i, r in enumerate(rec):
        if r["n"] != i or r["prev"] != head or sha({k: v for k, v in r.items() if k != "hash"}) != r["hash"]: say(f"record row {i}: chain broken"); break
        head = r["hash"]
    C = [r for r in rec if r["kind"] == "candidate"]; end = rec[-1]
    if rec[0].get("config") != q["config"]: say("the record belongs to another config")
    if end["kind"] != "result" or not C: say("the record is cut off"); return {"ok": False, "problems": bad}
    if C[0]["policy"] != q["parent"]["policy"] or sha(C[0]["policy"]) != q["parent"]["sha256"]: say("the first candidate is not the named parent")
    if any(c["parent"] is None or not 0 <= c["parent"] < c["id"] for c in C[1:]) or [c["id"] for c in C] != list(range(len(C))): say("lineage broken")
    for c in C:
        if len(c["each"]) != q["config"]["evaluator"]["tasks"] or abs(sum(c["each"]) / len(c["each"]) - c["score"]) > 1e-6: say(f"candidate {c['id']}: score is not the mean of its tasks")
    best = 0
    for c in C: best = c["id"] if c["score"] >= C[best]["score"] else best
    if q["config"]["algorithm"] == "select" and end["policy"] != C[best]["policy"]: say("the child is not the best candidate")
    if sum(v for k, v in end["units"].items() if k != "allowed") > q["config"]["resources"]["units"]: say("search went over its budget")
    nonce = json.loads((d / "nonce.json").read_text())["nonce"]; plan = [(f"trial/{s['families'][i % len(s['families'])]}/cycle/{nonce}/{n}/{i}", n, i, a) for n, s in q["judge"]["sets"].items() for i in range(s["tasks"]) for a in ("parent", "child")]
    if [(r["task"], r["set"], r["i"], r["arm"]) for r in raw] != plan: say("judging rows are not the planned ones"); return {"ok": False, "problems": bad}
    worst, cache = 0.0, {}
    for r in raw:
        if r["task"] not in cache: cache = {r["task"]: task(r["task"])}
        v = sum(score(f, cache[r["task"]]) for f in r["formulas"]) / 3; worst = max(worst, abs(v - r["score"]))
        if not abs(v - r["score"]) < 1e-6: say(f"{r['task']} {r['arm']}: score {r['score']} is {v} here")
        if len(r["formulas"]) != 3 or r["used"] > q["judge"]["units"]: say(f"{r['task']} {r['arm']}: wrong form or over budget")
    sets = {}
    for n in q["judge"]["sets"]:
        v = {(r["i"], r["arm"]): r["score"] for r in raw if r["set"] == n}; x = [v[i, "child"] - v[i, "parent"] for i in range(q["judge"]["sets"][n]["tasks"])]; m = math.fsum(x) / len(x); se = math.sqrt(math.fsum((z - m) ** 2 for z in x) / (len(x) - 1) / len(x))
        sets[n] = {"tasks": len(x), "parent": round(sum(v[i, "parent"] for i in range(len(x))) / len(x), 6), "child": round(sum(v[i, "child"] for i in range(len(x))) / len(x), 6), "gain": round(m, 6), "low": round(m - 1.96 * se, 6), "high": round(m + 1.96 * se, 6), "better": sum(z > 0 for z in x), "worse": sum(z < 0 for z in x)}
    return {"ok": not bad, "problems": bad[:20], "sets": sets, "candidates": len(C), "largest score difference": worst, "child": sha(end["policy"])}
if __name__ == "__main__": r = check(sys.argv[1]); print(json.dumps(r, indent=1)); sys.exit(not r["ok"])
