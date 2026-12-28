"""Cheap test problem for Genesis: find a formula of x and y from 64 points. Standard library and form.c only.
Artifacts are plain data: a policy (how to search), a meta-improver (how to change policies), a primitive (a formula with open places). None of them can reach scoring, tasks, budget or thresholds."""
import ctypes as T, hashlib, json, math, os, random, statistics as St, subprocess, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
canon = lambda x: json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False)
sha = lambda x: hashlib.sha256(canon(x).encode()).hexdigest()
seed_of = lambda text: int.from_bytes(hashlib.sha256(text.encode()).digest()[:8], "little")
def _load():
    d = Path(os.environ.get("FORM_DIR") or Path(tempfile.gettempdir()) / f"genesis-{os.getuid()}"); d.mkdir(mode=0o700, exist_ok=True)
    if d.stat().st_uid != os.getuid() or d.stat().st_mode & 0o077: raise RuntimeError("the folder for the compiled program is not private")
    so = d / f"form-{hashlib.sha256((HERE / 'form.c').read_bytes()).hexdigest()[:16]}.so"
    if not so.exists(): t = d / f"{so.name}.{os.getpid()}"; subprocess.run(["gcc", "-O3", "-shared", "-fPIC", "-ffp-contract=off", "-o", str(t), str(HERE / "form.c"), "-lm"], check=True); os.replace(t, so)
    lib = T.CDLL(str(so)); lib.search.restype = T.c_long; lib.fit.restype = T.c_double
    lib.search.argtypes = [T.c_void_p] * 3 + [T.c_long, T.c_uint64] + [T.c_void_p] * 5 + [T.c_int] + [T.c_void_p] * 3 + [T.c_int, T.c_void_p, T.c_int, T.c_int] + [T.c_void_p] * 6 + [T.c_int]; lib.packed.restype = T.c_double; lib.packed.argtypes = [T.c_void_p, T.c_void_p, T.c_int, T.c_void_p, T.c_int]
    lib.values.argtypes = [T.c_void_p, T.c_void_p, T.c_int, T.c_void_p, T.c_void_p, T.c_int, T.c_int, T.c_void_p]; lib.fit.argtypes = [T.c_void_p, T.c_void_p, T.c_int, T.c_void_p, T.c_void_p]; return lib
LIB = _load(); N, L, ARG = 64, 64, 100
NAMES = ("c", "x", "y", "+", "-", "*", "/", "max", "min", "sin", "exp", "abs", "sq", "sqrt"); OP = {n: i for i, n in enumerate(NAMES)}
arity = lambda o: 0 if o < 3 or o >= ARG else 2 if o < 9 else 1
ints = lambda a: (T.c_int * max(1, len(a)))(*a); dbls = lambda a: (T.c_double * max(1, len(a)))(*a)

# ---- formulas: a list [[op, value], ...] in prefix order
def legal(f, holes=0):
    """Known parts, finite numbers, complete, not too large. For everything that comes from outside."""
    if type(f) is not list or not 1 <= len(f) <= L: return False
    need = 1
    for p in f:
        if need < 1 or type(p) is not list or len(p) != 2 or type(p[0]) is not int or not (0 <= p[0] < 14 or ARG <= p[0] < ARG + holes) or type(p[1]) not in (int, float) or not math.isfinite(p[1]): return False
        need += arity(p[0]) - 1
    return need == 0
def values(f, x, y): out = (T.c_double * N)(); LIB.values(ints([p[0] for p in f]), dbls([p[1] for p in f]), len(f), x, y, 0, N, out); return out

# ---- tasks. Text -> points; nothing else decides them
FAMILY = {"sums": ("+", "-", "*"), "ratios": ("+", "*", "/"), "waves": ("+", "*", "sin"), "corners": ("+", "-", "max", "min", "abs"), "roots": ("+", "*", "sqrt", "sq"), "growth": ("+", "*", "exp"),
          "beats": ("sin", "max", "*", "+"), "curved ratios": ("/", "sq", "+", "-"), "damped waves": ("sin", "exp", "*", "-"), "mixed": NAMES[3:]}
HOME, KNOWN, HELD = "sums", ("sums", "ratios", "waves", "corners"), ("roots", "growth", "beats", "curved ratios", "damped waves", "mixed")
CAP = 60; clip = lambda v: max(1, min(CAP, round(v))); PACK = {"packing, weibull": lambda r: clip(r.weibullvariate(27, 3)), "packing, uniform": lambda r: r.randint(12, 40), "packing, skewed": lambda r: clip(3 + r.weibullvariate(16, 1.5))}          # a different kind of problem, same formulas
ROLES = ("search", "validation", "sealed", "trial")
class Task:
    """`text` is role/family/name. 64 points to search on, 64 other points that decide. The hidden formula never leaves this class."""
    def __init__(s, text):
        role, family, name = text.split("/", 2)
        if role not in ROLES: raise ValueError("unknown role")
        r = random.Random(f"genesis/{text}"); s.text, s.items = text, None
        if family in PACK:          # two sequences of 400 to search on, two others that decide; the points only describe a formula in the archive
            s.items = [[ints([PACK[family](r) for _ in range(400)]) for _ in "12"] for _ in "ab"]; s.first = ints([v for q in s.items[0] for v in q]); s.points = [[dbls([r.uniform(0, 3) for _ in range(N)]) for _ in "xy"]]; s.want = [dbls([0.0] * N)]; return
        ops = FAMILY[family]
        def tree(d):
            if d <= 0 or d < 3 and r.random() < .15: return [[0, round(r.uniform(-3, 3), 3)]] if r.random() < .3 else [[r.choice((1, 2)), 0.0]]
            o = OP[r.choice(ops)]; return [[o, 0.0]] + [p for _ in range(arity(o)) for p in tree(d - 1)]
        for _ in range(1000):
            f = tree(r.choice((3, 4))); s.points = [[dbls([r.uniform(-3, 3) for _ in range(N)]) for _ in "xy"] for _ in "ab"]
            if len(f) > L: continue
            s.want = [values(f, *p) for p in s.points]; flat = [v for w in s.want for v in w]
            if not all(math.isfinite(v) and abs(v) < 1e4 for v in flat): continue
            c = (T.c_double * 2)(); easy = min(LIB.fit(values([[k, 0.0]], *p), w, N, T.byref(c, 0), T.byref(c, 8)) for k in (1, 2) for p, w in zip(s.points, s.want))
            if easy > .2 and min(St.pstdev(s.want[0]), St.pstdev(s.want[1])) > .05: return
        raise RuntimeError("no usable task")
FLOOR = 1e-4; SCORE = (8, 1000)          # units for one score: formula, packing (never less than the real work: two rules on 800 items)
def score(f, task, meter=None, purpose="score"):
    """How far the error on the 64 deciding points was reduced, in powers of ten: 0 = no use, 4 = found. The straight line is fitted on the search points only."""
    if meter: meter.pay(purpose, SCORE[task.items is not None])
    if task.items: w = lambda g: St.fmean(LIB.packed(ints([p[0] for p in g]), dbls([p[1] for p in g]), len(g), q, 400) for q in task.items[1]); return 100 * (w([[1, 0.0]]) - w(f))          # points of waste less than best fit
    a, b = T.c_double(), T.c_double(); LIB.fit(values(f, *task.points[0]), task.want[0], N, T.byref(a), T.byref(b)); v, t = values(f, *task.points[1]), task.want[1]; m = St.fmean(t)
    e = sum((a.value + b.value * p - q) ** 2 for p, q in zip(v, t)) / sum((q - m) ** 2 for q in t); return -math.log10(min(1.0, max(FLOOR, e))) if math.isfinite(e) else 0.0

class Over(RuntimeError): pass
class Meter:
    """One unit: one formula on 16 points. Refuses before the limit is passed."""
    def __init__(s, limit): s.limit, s.spent = limit, {}
    @property
    def total(s): return sum(s.spent.values())
    def pay(s, purpose, units):
        if units < 0 or s.total + units > s.limit: raise Over(f"{purpose}: {units} units asked, {s.limit - s.total} left")
        s.spent[purpose] = s.spent.get(purpose, 0) + units

# ---- level 3: the policy
KINDS = ("subtree", "point", "constant", "grow", "shrink", "cross", "call"); REST = ("number", "depth", "sigma", "steps", "late", "credit", "press", "elite", "sizes", "shapes", "stop")
RANGE = {**{k: (.02, 10.0) for k in KINDS}, "number": (.02, .8), "depth": (1.0, 5.0), "sigma": (.01, 3.0), "steps": (1.0, 5.0), "late": (-2.0, 4.0), "credit": (0.0, 2.0), "press": (1.0, 12.0), "elite": (0.0, .8), "sizes": (1.0, 32.0), "shapes": (1.0, 32.0), "stop": (0.0, 20.0)}
STEP = ("late", "credit", "elite", "stop")
POLICY = {**{k: 1.0 for k in KINDS}, "number": .25, "depth": 3.0, "sigma": .5, "steps": 1.0, "late": 0.0, "credit": 0.0, "press": 2.0, "elite": 0.0, "sizes": 2.0, "shapes": 8.0, "stop": 20.0, "moves": []}
num = lambda v, a, b: type(v) in (int, float) and math.isfinite(v) and a <= v <= b
def good_policy(p): return type(p) is dict and set(p) == {*RANGE, "moves"} and all(num(p[k], *RANGE[k]) for k in RANGE) and type(p["moves"]) is list and len(p["moves"]) <= 4 and all(type(m) is list and len(m) == 2 and num(m[0], .02, 10) and type(m[1]) is list and 2 <= len(m[1]) <= 4 and all(k in KINDS for k in m[1]) for m in p["moves"])
# ---- level 4: the meta-improver, an artifact of its own
META_RANGE = {"step": (.05, 2.5), "count": (1.0, 12.0), "move": (0.0, 1.0), "learn": (0.0, 1.0), "keep": (0.0, .95), "children": (2.0, 16.0), "tasks": (2.0, 32.0), "halving": (1.0, 4.0), "pull": (0.0, 1.0)}
META = {"step": .6, "count": 3.0, "move": .2, "learn": 0.0, "keep": 0.0, "children": 6.0, "tasks": 6.0, "halving": 1.0, "pull": 0.0}
def good_meta(m): return type(m) is dict and set(m) == set(META_RANGE) and all(num(m[k], *META_RANGE[k]) for k in m)
fit = lambda v, r: round(min(r[1], max(r[0], v)), 5)
def vary_policy(p, meta, r, credit=None):
    """A changed copy, made the way the meta-improver says. `credit`: property -> mean direction that helped before (level 4's evidence)."""
    q = json.loads(canon(p)); names = sorted(RANGE)
    for k in r.sample(names, min(len(names), int(meta["count"] + r.random()))):
        a, b = RANGE[k]; push = meta["learn"] * (credit or {}).get(k, 0.0); d = meta["step"] * (r.gauss(0, 1) + push); q[k] = fit(q[k] + d * (b - a) / 6 if k in STEP else q[k] * math.exp(d), (a, b))
    if r.random() < meta["move"]:
        M = q["moves"]; w = r.random()
        if not M or w < .5 and len(M) < 4: M.append([1.0, r.choices(KINDS, [q[k] for k in KINDS], k=r.randint(2, 3))])
        elif w < .7: M.pop(r.randrange(len(M)))
        else: x = r.choice(M); x[0] = fit(x[0] * math.exp(r.gauss(0, meta["step"])), (.02, 10.0)); x[1][r.randrange(len(x[1]))] = r.choice(KINDS)
    return q
def vary_meta(m, r):
    q = dict(m)
    for k in r.sample(sorted(META_RANGE), 3): a, b = META_RANGE[k]; q[k] = fit(q[k] + r.gauss(0, 1) * (b - a) / 5 if a == 0 else q[k] * math.exp(r.gauss(0, .6)), (a, b))
    return q
def direction(p, q):
    """How q differs from p, per property, in steps of about one"""
    return {k: (q[k] - p[k]) * 6 / (b - a) if k in STEP else math.log(q[k] / p[k]) for k, (a, b) in RANGE.items() if q[k] != p[k]}

# ---- level 1: one search
def search(task, units, policy, seed, library=(), given=(), marks=(), top=0, meter=None, purpose="search"):
    """Returns the best formula at each mark and at the end, the best `top` of the archive, and what each kind of change achieved. The whole of `units` is paid first."""
    if not good_policy(policy): raise ValueError("not a policy")
    if not all(legal(g) for g in given) or not all(good_primitive(b) for b in library) or len(library) > 24: raise ValueError("not a legal formula or primitive")
    if meter: meter.pay(purpose, units)
    pol = [policy[k] for k in (*KINDS, *REST)] + [len(policy["moves"])]
    for i in range(4): w, ks = policy["moves"][i] if i < len(policy["moves"]) else (0, []); pol += [w, len(ks), *(KINDS.index(k) for k in ks), *[0] * (4 - len(ks))]
    lib, giv = [p for b in library for p in b["body"]], [p for g in given for p in g]; k = len(marks) + 1 + top; O, V, C, S, R = (T.c_int * (k * L))(), (T.c_double * (k * L))(), (T.c_int * k)(), (T.c_double * k)(), (T.c_long * 22)()
    used = LIB.search(*task.points[0], task.want[0], units, seed, dbls(pol), ints([p[0] for p in lib]), dbls([p[1] for p in lib]), ints([len(b["body"]) for b in library]), ints([b["args"] for b in library]), len(library), ints([p[0] for p in giv]), dbls([p[1] for p in giv]), ints([len(g) for g in given]), len(given), (T.c_long * max(1, len(marks)))(*marks), len(marks), top, O, V, C, S, R, task.first if task.items else None, 800 if task.items else 0)
    if not 0 <= used <= units: raise RuntimeError("the search broke its budget")
    F = [[[O[i * L + j], V[i * L + j]] for j in range(C[i])] for i in range(k)]; return {"marks": F[:len(marks)], "best": F[len(marks)], "top": [f for f in F[len(marks) + 1:] if f], "tried": {n: [R[2 * i], R[2 * i + 1]] for i, n in enumerate((*KINDS, "move 0", "move 1", "move 2", "move 3"))}, "used": used}
def trial(task, units, policy, seed, library=(), meter=None, purpose="trial"):
    """Worth of a way of searching: mean score after a quarter, half and all of the units, from nothing. No stored solution is given."""
    r = search(task, units, policy, seed, library, (), (units // 4, units // 2), 0, meter, purpose); return St.fmean(score(f, task, meter, purpose) for f in (*r["marks"], r["best"]))

# ---- level 2: primitives
def good_primitive(b): return type(b) is dict and set(b) == {"args", "body"} and type(b["args"]) is int and 0 <= b["args"] <= 3 and legal(b["body"], b["args"]) and {p[0] - ARG for p in b["body"] if p[0] >= ARG} == set(range(b["args"]))
