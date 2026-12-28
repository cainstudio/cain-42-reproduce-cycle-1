"""One engine, several ways of evolving. python3 -I engine.py run CONFIG.json OUT | verify OUT
What evolves: the search policy (harness) around a fixed formula searcher (agent) from Genesis; Genesis files are read, never changed.
A config names every part. Every candidate, also a refused one, becomes a row in a hash chain. `verify` checks the chain and calculates the whole run again with the same code: that is a replay, not an independent check."""
import hashlib, json, math, os, random, statistics as St, sys
from pathlib import Path
sys.dont_write_bytecode = True; HERE = Path(__file__).resolve().parent; GENESIS = Path("/root/genesis/experiments/genesis/search"); sys.path.insert(0, str(GENESIS))
import core as K
UNITS = 2000; COST = UNITS + 24
SCOPES = {"changes": K.KINDS, "numbers": ("number", "depth", "sigma", "steps", "late"), "population": ("credit", "press", "elite", "sizes", "shapes", "stop"), "moves": ("moves",)}
SCOPES["all"] = tuple(n for s in ("changes", "numbers", "population", "moves") for n in SCOPES[s])
FAMILIES = (*K.KNOWN, *K.PACK)          # Genesis's six held families and the four of the Improver Transplant are refused here
file_sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
def agent(): return K.sha([file_sha(GENESIS / f) for f in ("core.py", "form.c")])

# ---- config: twelve parts, nothing optional, nothing unknown
def check(c):
    want = {"version", "seed", "agent", "harness", "algorithm", "proposer", "evaluator", "selector", "updater", "memory", "benchmark", "verifier", "resources", "recorder"}
    if set(c) != want: raise ValueError(f"config keys differ: {sorted(set(c) ^ want)}")
    ok = lambda name, x: x or (_ for _ in ()).throw(ValueError(f"config: {name}"))
    ok("version", c["version"] == 1); ok("seed", type(c["seed"]) is int); ok("agent is not the pinned one", c["agent"] == agent()); ok("harness", c["harness"] == "original" or set(c["harness"]) == {"record", "head"})
    ok("algorithm", c["algorithm"] in ALGORITHMS); p, e, b = c["proposer"], c["evaluator"], c["benchmark"]
    ok("proposer", set(p) == {"scope", "step", "count"} and p["scope"] in SCOPES and 0 < p["step"] <= 3 and 1 <= p["count"] <= 12)
    ok("evaluator", set(e) == {"families", "tasks", "repeat"} and e["families"] and set(e["families"]) <= set(FAMILIES) and 2 <= e["tasks"] <= 512 and e["repeat"] in ("same tasks", "new tasks"))
    ok("selector", c["selector"] == ALGORITHMS[c["algorithm"]].selects); ok("updater", c["updater"] == ALGORITHMS[c["algorithm"]].updates); ok("memory", c["memory"] == ALGORITHMS[c["algorithm"]].remembers)
    ok("benchmark", b and all(set(f) <= set(FAMILIES) for f in b["sets"].values()) and set(b) == {"sets", "tasks"} and 2 <= b["tasks"] <= 5000); ok("verifier", c["verifier"] == "replay"); ok("recorder", c["recorder"] == "hash chain")
    ok("resources", set(c["resources"]) == {"units"} and type(c["resources"]["units"]) is int and c["resources"]["units"] > 0); return c
def config(algorithm, seed, scope="all", families=("sums",), tasks=24, candidates=60, count=3, step=.6, repeat="same tasks", harness="original", sets=None, judge=96):
    A = ALGORITHMS[algorithm]
    return check({"version": 1, "seed": seed, "agent": agent(), "harness": harness, "algorithm": algorithm, "proposer": {"scope": scope, "step": step, "count": count}, "evaluator": {"families": list(families), "tasks": tasks, "repeat": repeat}, "selector": A.selects, "updater": A.updates, "memory": A.remembers,
                  "benchmark": {"sets": sets or {"same family": list(families), "near": [f for f in K.KNOWN if f not in families], "far": list(K.PACK)}, "tasks": judge}, "verifier": "replay", "resources": {"units": candidates * tasks * COST}, "recorder": "hash chain"})

# ---- proposer
def edit(p, names, count, step, r):
    """A changed copy; only properties in `names` can change. Returns (policy, {property: direction})."""
    q = json.loads(K.canon(p)); done = {}
    for k in r.sample(sorted(names), min(len(names), count)):
        if k == "moves":
            M = q["moves"]; w = r.random()
            if not M or w < .5 and len(M) < 4: M.append([1.0, r.choices(K.KINDS, k=r.randint(2, 3))])
            elif w < .7: M.pop(r.randrange(len(M)))
            else: x = r.choice(M); x[0] = K.fit(x[0] * math.exp(r.gauss(0, step)), (.02, 10.0)); x[1][r.randrange(len(x[1]))] = r.choice(K.KINDS)
            done[k] = 0
        else:
            a, b = K.RANGE[k]; d = step * r.gauss(0, 1); old = q[k]; q[k] = K.fit(old + d * (b - a) / 6 if k in K.STEP else old * math.exp(d), (a, b)); done[k] = (q[k] > old) - (q[k] < old)
    return q, done

# ---- algorithms. They see training scores, their own history and nothing else. Node: id, parent, policy, score, each (score per task), edits
class Select:
    selects, updates, remembers = "best training score", "replace parent", "none"
    def __init__(s, c, r): s.c, s.r, s.nodes, s.best, s.names = c, r, [], 0, SCOPES[c["proposer"]["scope"]]
    def parent(s, share): return s.best
    def plan(s, share): return s.names, s.c["proposer"]["count"]
    def add(s, n): s.nodes.append(n); s.best = n["id"] if n["score"] >= s.nodes[s.best]["score"] else s.best; return s.best == n["id"]
    def final(s): return s.best
class Diverse(Select):          # quality and diversity: best of each kind of policy is a possible parent
    selects, updates, remembers = "best of a random cell", "best of cell", "cells"
    def __init__(s, c, r): super().__init__(c, r); s.cells = {}
    def cell(s, p): return max(K.KINDS, key=lambda k: p[k]), int(math.log2(p["sizes"] * p["shapes"])) // 2
    def parent(s, share): return s.r.choice(list(s.cells.values()))
    def add(s, n):
        super().add(n); k = s.cell(n["policy"]); new = k not in s.cells or n["score"] >= s.nodes[s.cells[k]]["score"]
        if new: s.cells[k] = n["id"]
        return new
class Lineage(Diverse):          # idea: Huxley-Goedel Machine. A line is worth what its descendants achieved; only the past is used
    selects, updates, remembers = "success of descendants, drawn", "best of cell", "lines"
    def __init__(s, c, r): super().__init__(c, r); s.good, s.bad = {}, {}
    def add(s, n):
        a = n["parent"]; won = a is not None and n["score"] > s.nodes[a]["score"]; s.good[n["id"]] = s.bad[n["id"]] = 0
        while a is not None: s.good[a] += won; s.bad[a] += not won; a = s.nodes[a]["parent"]
        return super().add(n)
    def parent(s, share): return max(s.cells.values(), key=lambda i: s.r.betavariate(1 + s.good[i], 1 + s.bad[i]))
class Regular(Select):          # ideas: RRSI. Fewer edits with time, noise floor, memory of refused edits, untried properties when stuck. Own code; its cost rule and critic are not here
    selects, updates, remembers = "best above the noise floor", "replace parent", "refused and untried edits"
    def __init__(s, c, r): super().__init__(c, r); s.tried, s.fails, s.since = set(), {}, 0
    def plan(s, share):
        top = 2 * s.c["proposer"]["count"]; count = math.ceil(1 + (top - 1) * .5 * (1 + math.cos(math.pi * min(1, share)))); new = [n for n in s.names if n not in s.tried]
        if s.since >= 8 and new: return new, count
        rest = [n for n in s.names if s.fails.get(n, 0) < 3]; return (rest if len(rest) >= count else s.names), count
    def add(s, n):
        s.nodes.append(n)
        if n["parent"] is None: return True
        d = [a - b for a, b in zip(n["each"], s.nodes[s.best]["each"])]; ok = St.fmean(d) > St.stdev(d) / len(d) ** .5; s.tried |= set(n["edits"])
        for k in n["edits"]: s.fails[k] = 0 if ok else s.fails.get(k, 0) + 1
        s.since = 0 if ok else s.since + 1
        if s.since and s.since % 12 == 0: s.fails = {}
        if ok: s.best = n["id"]
        return ok
class Blind(Select):          # control: takes every change, looks at no score
    selects, updates, remembers = "none", "always the child", "none"
    def add(s, n): s.nodes.append(n); s.best = n["id"]; return True
class Nothing(Select):          # control: start policy
    selects, updates, remembers = "none", "never", "none"
    def add(s, n): s.nodes.append(n); return n["parent"] is None
ALGORITHMS = {"select": Select, "diverse": Diverse, "lineage": Lineage, "regular": Regular, "blind": Blind, "nothing": Nothing}

# ---- one run
class Chain:
    def __init__(s): s.rows, s.head = [], "0" * 64
    def add(s, kind, body): b = {"n": len(s.rows), "kind": kind, **body, "prev": s.head}; s.head = K.sha(b); s.rows.append({**b, "hash": s.head})
def inherited(h):
    """The start policy. An earlier result is taken only after its record has been checked and replayed."""
    if h == "original": return K.POLICY, []
    rows = verify(Path(h["record"]))
    if rows[-1]["hash"] != h["head"]: raise ValueError("the record is not the one named in the config")
    return rows[-1]["policy"], rows[-1]["line"] + [h["head"]]
def run(c):
    check(c); start, line = inherited(c["harness"]); s, e, meter, chain = c["seed"], c["evaluator"], K.Meter(c["resources"]["units"]), Chain(); chain.add("config", {"config": c})
    tag = K.sha([s, e, c["harness"]])[:16]; A = ALGORITHMS[c["algorithm"]](c, random.Random(f"choose/{s}")); r = random.Random(f"edit/{s}/{c['proposer']['scope']}"); seen = set()
    def measure(p, n):
        out = []
        for i in range(e["tasks"]):
            t = K.Task(f"trial/{e['families'][i % len(e['families'])]}/ff/{tag}/{i if e['repeat'] == 'same tasks' else f'{n}/{i}'}"); out.append(K.trial(t, UNITS, p, K.seed_of(t.text), (), meter, "evaluate"))
        return out
    def node(p, parent, edits):
        n = len(A.nodes); each = measure(p, n); x = {"id": n, "parent": parent, "policy": p, "each": [round(v, 9) for v in each], "score": round(St.fmean(each), 9), "edits": edits}; seen.add(K.sha(p)); kept = A.add(x); chain.add("candidate", {**x, "kept": bool(kept)})
    if c["algorithm"] == "nothing": A.add({"id": 0, "parent": None, "policy": start, "score": 0, "edits": {}})
    else:
        node(start, None, {}); tries = 0
        while meter.total + e["tasks"] * COST <= meter.limit and tries < 100000:
            tries += 1; share = meter.total / meter.limit; i = A.parent(share); names, count = A.plan(share); p, d = edit(A.nodes[i]["policy"], names, count, c["proposer"]["step"], r)
            if K.sha(p) not in seen: node(p, i, d)
    best = A.nodes[A.final()]["policy"]; b = c["benchmark"]; judge = {}
    for name, F in b["sets"].items():          # sealed: after the last choice, on tasks nobody searched on, against the original policy, same random numbers
        x = []
        for i in range(b["tasks"]):
            t = K.Task(f"trial/{F[i % len(F)]}/ff-judge/{s}/{name}/{i}"); x.append([round(K.trial(t, UNITS, p, K.seed_of(t.text)), 9) for p in (best, K.POLICY)])
        judge[name] = {"score": round(St.fmean(a for a, _ in x), 9), "gain": round(St.fmean(a - o for a, o in x), 9), "tasks": len(x)}
    chain.add("result", {"policy": best, "line": line, "changed": sorted(k for k in best if best[k] != K.POLICY[k]), "training gain": round(A.nodes[A.final()]["score"] - A.nodes[0]["score"], 9), "judge": judge, "units": {"allowed": meter.limit, **meter.spent}, "decision": "NOT PROMOTED: a run never promotes itself"}); return chain.rows
def save(rows, out):
    out = Path(out)
    if out.exists(): raise FileExistsError(f"{out} exists; records are never overwritten")
    out.parent.mkdir(parents=True, exist_ok=True); t = Path(f"{out}.{os.getpid()}.part"); t.write_text("".join(K.canon(r) + "\n" for r in rows)); os.replace(t, out)
def verify(out):
    rows = [json.loads(l) for l in Path(out).read_text().splitlines()]; head = "0" * 64
    for i, r in enumerate(rows):
        b = {k: v for k, v in r.items() if k != "hash"}
        if r["n"] != i or r["prev"] != head or K.sha(b) != r["hash"]: raise ValueError(f"row {i}: chain broken")
        head = r["hash"]
    if rows[0]["kind"] != "config" or rows[-1]["kind"] != "result": raise ValueError("record is cut off")
    if run(rows[0]["config"]) != rows: raise ValueError("the run does not come out again")
    return rows
if __name__ == "__main__":
    if sys.argv[1] == "run": save(run(json.loads(Path(sys.argv[2]).read_text())), sys.argv[3])
    else: print("ok", verify(Path(sys.argv[2]))[-1]["hash"])
