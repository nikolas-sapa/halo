"""Mirror of package_witness.cjs controls for an arbitrary cases file.

Usage: python3.12 check_controls.py CASES.cjs CACHE_DIR [--out controls.json]

Runs each case's code exactly as package_witness.cjs evaluate() does (same
generated program, -ISB isolation, wheel and deps on sys.path, version assert),
then applies the --vN-controls assertions: positive gives old/fixed exactly and
detects; neutral is valid, does not detect, and is identical on both releases.
"""
import json
import subprocess
import sys
from pathlib import Path

LOADER = r"""
const path = require("node:path");
const cases = require(path.resolve(process.argv[1]));
const { valid } = require(process.argv[2]);
const input = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
if (input.mode === "dump") {
  process.stdout.write(JSON.stringify(cases.map((job) => ({ ...job, hasMatches: typeof job.matches === "function" }))));
} else if (input.mode === "valid") {
  process.stdout.write(JSON.stringify(valid(cases[input.index], input.value)));
} else {
  const job = cases[input.index];
  process.stdout.write(JSON.stringify(Boolean(job.matches(input.old, input.fixed, input.value))));
}
"""


def node(cases_file, release_witness, payload):
    result = subprocess.run(
        ["node", "-e", LOADER, cases_file, release_witness],
        input=json.dumps(payload), capture_output=True, text=True, check=True,
    )
    return json.loads(result.stdout)


def program(job):
    code = job["code"] if isinstance(job["code"], list) else [job["code"]]
    return "\n".join([
        "import importlib.metadata, json, sys",
        "from pathlib import Path",
        "wheel, package, version, *deps = sys.argv[1:]",
        "for directory in [wheel, *deps]:",
        "    if not Path(directory).is_dir():",
        "        raise FileNotFoundError(directory)",
        "sys.path[:0] = [wheel, *deps]",
        "assert importlib.metadata.version(package) == version",
        "if package == 'numpy':",
        "    import numpy",
        "    assert Path(numpy.__file__).resolve().is_relative_to(Path(wheel).resolve())",
        "arg = json.loads(sys.stdin.read())",
        "try:",
        *[f"    {line}" for line in code],
        "    result = {'value': out}",
        "except Exception as error:",
        "    result = {'error': type(error).__name__}",
        "print(json.dumps(result, sort_keys=True))",
    ])


def evaluate(python, cache, job, version, value):
    index = job["versions"].index(version)
    tags = job.get("wheelTags")
    tag = tags[index] if tags else "py3-none-any"
    wheel = str(cache / job["pkg"] / f"{version}-{tag}")
    version_deps = (job.get("versionDeps") or [[], []])[index]
    deps = [str(cache / dep) for dep in [*(job.get("deps") or []), *version_deps]]
    result = subprocess.run(
        [python, "-ISB", "-c", program(job), wheel, job["pkg"], version, *deps],
        input=json.dumps(value), capture_output=True, text=True, timeout=5,
    )
    if result.returncode != 0:
        raise RuntimeError(f"{job['id']} {version}: {result.stderr.strip()}")
    return json.loads(result.stdout)


def main():
    cases_file, cache = sys.argv[1], Path(sys.argv[2]).resolve()
    out_file = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else None
    python = sys.executable
    repo = Path(cases_file).resolve().parent
    release_witness = str(repo / "release_witness.cjs")
    cases = node(cases_file, release_witness, {"mode": "dump"})
    rows, failures = [], []

    def score(index, job, value):
        if not node(cases_file, release_witness, {"mode": "valid", "index": index, "value": value}):
            return {"detects": False, "valid": False}
        old, fixed = (evaluate(python, cache, job, version, value) for version in job["versions"])
        if job["hasMatches"]:
            detects = node(cases_file, release_witness,
                           {"mode": "matches", "index": index, "old": old, "fixed": fixed, "value": value})
        else:
            detects = json.dumps(old) == json.dumps(job["old"]) and json.dumps(fixed) == json.dumps(job["fixed"])
        return {"detects": detects, "valid": True, "old": old, "fixed": fixed}

    for index, job in enumerate(cases):
        positive = score(index, job, job["positive"])
        neutral = score(index, job, job["neutral"])
        checks = {
            "positive_exact": positive.get("old") == job["old"] and positive.get("fixed") == job["fixed"],
            "positive_detects": positive["detects"] is True,
            "neutral_valid": neutral["valid"] is True,
            "neutral_not_detects": neutral["detects"] is False,
            "neutral_unchanged": neutral.get("old") == neutral.get("fixed"),
        }
        # Informational only: package_witness.cjs does not require it (see aiofile/annotated-types precedents).
        info = {"neutral_differs_from_fixed": neutral.get("fixed") != job["fixed"]}
        passed = all(checks.values())
        if not passed:
            failures.append(job["id"])
        rows.append({"id": job["id"], "package": job["pkg"], "versions": job["versions"],
                     "pass": passed, "checks": checks, "info": info, "positive": positive, "neutral": neutral})
        print(f"{'PASS' if passed else 'FAIL'} {job['id']}", file=sys.stderr)
    packages = {job["pkg"] for job in cases}
    per_package = max(sum(job["pkg"] == pkg for job in cases) for pkg in packages)
    summary = {"cases": len(cases), "packages": len(packages), "max_per_package": per_package,
               "unique_ids": len({job["id"] for job in cases}) == len(cases),
               "passed": len(cases) - len(failures), "failures": failures, "python": sys.version.split()[0]}
    report = {"summary": summary, "rows": rows}
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if out_file:
        Path(out_file).write_text(text + "\n")
    print(json.dumps(summary), file=sys.stderr)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
