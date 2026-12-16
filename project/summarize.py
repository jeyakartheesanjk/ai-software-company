"""MINE: read every recorded run in ../results/runs and summarise how far the "company" got.
    python summarize.py      -> ../results/07_runs_summary.json and .txt
Nothing is re-run: it only parses run.log, report.json and the saved workspace of each run."""
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

RES = Path(__file__).resolve().parent.parent / "results"
RUNS = RES / "runs"
STAGES = ["plan", "develop", "test", "security", "image"]


def last_time(log):
    ts = re.findall(r"^\[\s*([\d.]+)s\]", log, re.M)
    return float(ts[-1]) if ts else None


def variant_of(name):
    """the variant comes from the run name (a run that died at /plan never prints V2's [GATES] marker)"""
    if name.startswith("v1_script"):
        return "v1_script"
    return "v2" if name.startswith("v2") else "v1+fix"


def summarise(d):
    log = (d / "run.log").read_text()
    rep = json.loads((d / "report.json").read_text()) if (d / "report.json").exists() else None
    files = sorted(str(p.relative_to(d / "workspace")) for p in (d / "workspace").rglob("*") if p.is_file()) \
        if (d / "workspace").exists() else []
    code = "\n".join((d / "workspace" / f).read_text(errors="replace") for f in files if f.endswith(".py"))
    v2 = "[GATES]" in log
    reached = "plan"
    if "[DEVELOPER]" in log and re.search(r"Generated \d+ files", log):
        reached = "develop"
    if re.search(r"^\[\s*[\d.]+s\] Ran \d+ tests?", log, re.M) and (re.search(r"^\[\s*[\d.]+s\] OK", log, re.M)):
        reached = "test"
    if "[SECURITY] Asking" in log and re.search(r'"overall"', log):
        reached = "security"
    if "Docker image built" in log:
        reached = "image"
    status = (rep or {}).get("release_status") or ("BUILT_NOT_DEPLOYED" if "Status: BUILT_NOT_DEPLOYED" in log
                                                     else "FAILED")
    m = re.search(r"Status: (\S+)", log)
    if m:
        status = m.group(1)
    errors = re.findall(r"^\[\s*[\d.]+s\] (Error: .*|GATE FAILED: .*|ModuleNotFoundError: .*|ImportError: .*)$",
                        log, re.M)
    overall = re.findall(r'"overall": "(\w+)"', log)
    tests = re.findall(r"^\[\s*[\d.]+s\] Ran (\d+) tests?", log, re.M)
    return {
        "run": d.name, "variant": variant_of(d.name),
        "model": json.loads((d / "health.txt").read_text().split("\n", 1)[1]).get("model"),
        "reached": reached, "status": status, "seconds": last_time(log),
        "attempts": (rep or {}).get("attempts") or (int(m2.group(1)) if (m2 := re.search(r"Attempts: (\d+)", log))
                                                      else 1),
        "files": files, "uses_flask": bool(re.search(r"^\s*(from|import) flask", code, re.M | re.I)),
        "placeholder_path": any(f.startswith("relative/") for f in files),
        "tests_ran": [int(t) for t in tests], "review": overall[-1] if overall else None,
        "errors": errors[:6], "stages": (rep or {}).get("stages"),
    }


def main():
    rows = [summarise(d) for d in sorted(RUNS.iterdir()) if (d / "run.log").exists()]
    groups = defaultdict(list)
    for r in rows:
        groups[(r["variant"], r["model"])].append(r)
    lines = ["run                     model              reached   status                   attempts  seconds  "
             "flask  first error"]
    for r in rows:
        err = (r["errors"][0] if r["errors"] else "")[:70]
        lines.append(f"{r['run']:<23} {r['model']:<18} {r['reached']:<9} {r['status']:<24} {r['attempts']:<9} "
                     f"{r['seconds'] or 0:<8.1f} {'yes' if r['uses_flask'] else 'no':<6} {err}")
    lines.append("\nper variant and model:")
    summary = []
    for (variant, model), rs in groups.items():
        c = Counter(r["reached"] for r in rs)
        built = sum(r["reached"] == "image" for r in rs)
        tests_pass = sum(r["reached"] in ("test", "security", "image") for r in rs)
        s = {"variant": variant, "model": model, "runs": len(rs), "tests_passed": tests_pass, "images_built": built,
             "reached": dict(c), "flask": sum(r["uses_flask"] for r in rs),
             "placeholder_path": sum(r["placeholder_path"] for r in rs),
             "repairs_used": sum(r["attempts"] > 1 for r in rs),
             "reviews": dict(Counter(r["review"] for r in rs if r["review"])),
             "median_seconds": sorted(r["seconds"] or 0 for r in rs)[len(rs) // 2]}
        summary.append(s)
        lines.append(f"  {variant:<10} {model:<18} runs {len(rs)} | tests passed {tests_pass} | image built {built} | "
                     f"flask {s['flask']} | repairs used {s['repairs_used']} | reviews {s['reviews']} | "
                     f"median {s['median_seconds']:.0f} s")
    (RES / "07_runs_summary.json").write_text(json.dumps({"runs": rows, "summary": summary}, indent=1))
    (RES / "07_runs_summary.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
