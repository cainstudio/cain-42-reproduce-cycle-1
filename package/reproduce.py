"""Repeat one governed cycle on another machine. Python 3.10+, gcc, Linux; standard library only.
  python3 -I reproduce.py check             files, record and all scores; runs none of the search code
  python3 -I reproduce.py run OUT.json      the whole search and exam again; needs the program files at the paths in PATHS (see README)
CRITERIA (fixed before the first run in another environment):
  EXACT_REPRODUCTION        record and exam file have the same bytes
  STATISTICAL_REPRODUCTION  not the same bytes, but on "known kinds" the 95% interval of the gain is above zero and overlaps the original one
  FAILED_REPRODUCTION       anything else that ran to the end
  INCOMPLETE_ARTIFACTS      a file is missing or changed;  ENVIRONMENT_BLOCKED  compiler, path or program could not run"""
import hashlib, json, os, platform, subprocess, sys, tempfile, time
from pathlib import Path
H = Path(__file__).resolve().parent; FF, G = "/root/frontier-fusion", "/root/genesis/experiments/genesis/search"; PATHS = {"engine.py": f"{FF}/engine.py", "worker.py": f"{FF}/cycle/worker.py", "core.py": f"{G}/core.py", "form.c": f"{G}/form.c"}
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
def files():
    """Problems with the package itself. The list of files is checked against the folder, and the programs against the original request."""
    try: want = dict(reversed(l.split("  ", 1)) for l in (H / "SHA256SUMS").read_text().splitlines())
    except (OSError, ValueError): return ["SHA256SUMS is missing or unreadable"]
    have = {str(p.relative_to(H)) for p in H.rglob("*") if p.is_file() and "__pycache__" not in p.parts} - {"SHA256SUMS"}; bad = [f"missing: {n}" for n in sorted(set(want) - have)] + [f"not in the list: {n}" for n in sorted(have - set(want))] + [f"changed: {n}" for n in sorted(have & set(want)) if sha(H / n) != want[n]]
    need = {f"programs/{n}" for n in (*PATHS, "checker.py")} | {f"original/{n}" for n in ("request.json", "record.jsonl", "nonce.json", "judge.jsonl", "check.json", "journal.jsonl")}; bad += [f"not in the package: {n}" for n in sorted(need - have)]
    if not bad: q = json.loads((H / "original/request.json").read_text())["programs"]; bad = [f"not the program of the original: {n}" for n in (*PATHS, "checker.py") if sha(H / "programs" / n) != q[n]]
    return bad
def score(folder):
    r = subprocess.run([sys.executable, "-I", "-B", str(H / "programs/checker.py"), str(folder)], capture_output=True, text=True)
    try: return json.loads(r.stdout)
    except ValueError: return {"ok": False, "problems": [r.stderr[-300:]]}
def classify(same, old, new):
    if all(same.values()): return "EXACT_REPRODUCTION"
    if not new["ok"]: return "FAILED_REPRODUCTION"
    a, b = old["sets"]["known kinds"], new["sets"]["known kinds"]; return "STATISTICAL_REPRODUCTION" if b["low"] > 0 and b["low"] <= a["high"] and a["low"] <= b["high"] else "FAILED_REPRODUCTION"
def environment():
    f = lambda *a: (subprocess.run(a, capture_output=True, text=True).stdout.splitlines() or ["?"])[0]; cpu = next((l.split(":")[1].strip() for l in Path("/proc/cpuinfo").read_text().splitlines() if l.startswith("model name")), "?")
    return {"python": platform.python_version(), "gcc": f("gcc", "--version"), "libc": " ".join(platform.libc_ver()) or "not glibc", "system": f("sh", "-c", ". /etc/os-release; echo $PRETTY_NAME"), "kernel": platform.release(), "cpu": cpu}
def run():
    O = H / "original"; out = {"original": json.loads((O / "journal.jsonl").read_text().splitlines()[0])["request"], "environment": environment(), "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}; bad = files()
    if bad: return {**out, "status": "INCOMPLETE_ARTIFACTS", "problems": bad}
    wrong = [p for n, p in PATHS.items() if not Path(p).exists() or sha(p) != sha(H / "programs" / n)]
    if wrong: return {**out, "status": "ENVIRONMENT_BLOCKED", "problems": [f"program is not at {p}" for p in wrong]}
    with tempfile.TemporaryDirectory() as d:
        d = Path(d); z = time.time(); env = {"PATH": os.environ["PATH"], "PYTHONHASHSEED": "0", "TMPDIR": str(d)}; w = [sys.executable, "-I", PATHS["worker.py"]]; n = json.loads((O / "nonce.json").read_text())["nonce"]
        for a in (["search", str(O / "request.json"), str(d / "record.jsonl")], ["judge", str(O / "request.json"), str(d / "record.jsonl"), n, str(d / "judge.jsonl")]):
            r = subprocess.run(w + a, env=env, capture_output=True, text=True)
            if r.returncode: return {**out, "status": "ENVIRONMENT_BLOCKED", "problems": [r.stderr[-400:]]}
        out["seconds"] = round(time.time() - z); (d / "request.json").write_bytes((O / "request.json").read_bytes()); (d / "nonce.json").write_bytes((O / "nonce.json").read_bytes()); same = {f: sha(d / f) == sha(O / f) for f in ("record.jsonl", "judge.jsonl")}
        old, new = json.loads((O / "check.json").read_text()), score(d); a, b = ((O / "judge.jsonl").read_text().splitlines(), (d / "judge.jsonl").read_text().splitlines())
        return {**out, "status": classify(same, old, new), "same bytes": same, "exam rows different": sum(x != y for x, y in zip(a, b)) + abs(len(a) - len(b)), "same child": old["child"] == new.get("child"), "original": old["sets"], "again": new.get("sets"), "problems": new["problems"][:5]}
if __name__ == "__main__":
    if sys.argv[1:] == ["check"]:
        bad = files(); r = {} if bad else score(H / "original"); old = {} if bad else json.loads((H / "original/check.json").read_text()); ok = not bad and r["ok"] and r["sets"] == old["sets"]; print("\n".join(bad + r.get("problems", [])) or json.dumps(r["sets"], indent=1)); print("CHECK OK" if ok else "CHECK FAILED"); sys.exit(not ok)
    elif len(sys.argv) == 3 and sys.argv[1] == "run": r = run(); Path(sys.argv[2]).write_text(json.dumps(r, indent=1) + "\n"); print(r["status"], r.get("problems") or ""); sys.exit(r["status"] not in ("EXACT_REPRODUCTION", "STATISTICAL_REPRODUCTION"))
    else: sys.exit(__doc__)
