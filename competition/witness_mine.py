"""Mine execution-verified API-change witness cases from consecutive PyPI releases.

Usage: python3.12 witness_mine.py --out DIR --exclude FILE [--exclude FILE ...]
           [--top PATH_OR_URL] [--packages N] [--scan N] [--workers N] [--years N]

Needs griffe>=1 and packaging. For each pure-Python package with no runtime
dependencies it downloads py3-none-any wheels of consecutive releases, diffs the
public API statically with griffe (members and parameters added or removed),
writes cases from fixed templates and docstrings only, and keeps a case only if
running it the way package_witness.cjs evaluate() does gives exactly old/fixed
for the positive input and identical results on both releases for the neutral.
Writes DIR/cases.jsonl, DIR/wheels.lock, DIR/stats.json and DIR/cache/ (only the
releases the cases use); DIR/wheels/ and DIR/work/ keep every scanned wheel.
"""
import argparse
import collections
import concurrent.futures
import datetime
import hashlib
import importlib.metadata
import json
import logging
import re
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

import griffe
from packaging.markers import default_environment
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.version import InvalidVersion, Version

TOP = "https://hugovk.github.io/top-pypi-packages/top-pypi-packages.min.json"
PURE_TAGS = ("py3-none-any", "py2.py3-none-any")
MAX_WHEEL = 10_000_000
MAX_PAIRS, SCAN_PAIRS, CAP = 3, 6, 15
KINDS = ("member_added", "member_removed", "param_added", "param_removed")
SKIP_PARAMS = {"self", "cls"}
logging.getLogger("griffe").setLevel(logging.CRITICAL)


def normalize(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "witness-mine"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def program(code):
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
    """Same program and isolation as package_witness.cjs evaluate(); None if the run itself fails."""
    index = job["versions"].index(version)
    tag = (job.get("wheelTags") or ["py3-none-any"] * 2)[index]
    wheel = cache / job["pkg"] / f"{version}-{tag}"
    try:
        result = subprocess.run([python, "-ISB", "-c", program(job["code"]), str(wheel), job["pkg"], version],
                                input=json.dumps(value), capture_output=True, text=True, timeout=5)
        return json.loads(result.stdout) if result.returncode == 0 else None
    except (subprocess.TimeoutExpired, json.JSONDecodeError):
        return None


def releases(name, cutoff):
    """Non-prerelease versions with one pure wheel each, newer than cutoff, sorted."""
    data = json.loads(fetch(f"https://pypi.org/pypi/{name}/json"))
    rows = []
    for text, files in data["releases"].items():
        try:
            version = Version(text)
        except InvalidVersion:
            continue
        if version.is_prerelease or version.is_devrelease:
            continue
        wheels = [f for f in files if f["packagetype"] == "bdist_wheel" and not f.get("yanked")
                  and f["filename"].endswith(tuple(f"-{tag}.whl" for tag in PURE_TAGS))]
        if not wheels:
            rows.append((version, text, None))
            continue
        wheel = wheels[0]
        uploaded = datetime.datetime.fromisoformat(wheel["upload_time_iso_8601"].replace("Z", "+00:00"))
        python_ok = not wheel.get("requires_python") or SpecifierSet(wheel["requires_python"]).contains("3.12")
        ok = uploaded >= cutoff and wheel["size"] <= MAX_WHEEL and python_ok
        rows.append((version, text, wheel if ok else None))
    rows.sort(key=lambda row: row[0])
    return rows


def extract(out, pkg, text, wheel):
    tag = re.match(r"^.+?-[^-]+-(.+)\.whl$", wheel["filename"]).group(1)
    target = out / "work" / pkg / f"{text}-{tag}"
    archive = out / "wheels" / wheel["filename"]
    if not archive.exists():
        body = fetch(wheel["url"])
        if hashlib.sha256(body).hexdigest() != wheel["digests"]["sha256"]:
            raise ValueError(f"sha256 mismatch {wheel['filename']}")
        archive.parent.mkdir(parents=True, exist_ok=True)
        archive.write_bytes(body)
    if not target.is_dir():
        with zipfile.ZipFile(archive) as zipped:
            zipped.extractall(target)
    lock = {"pkg": pkg, "version": text, "filename": wheel["filename"], "url": wheel["url"],
            "sha256": wheel["digests"]["sha256"]}
    return target, tag, lock


def runtime_deps(target):
    metadata = next(target.glob("*.dist-info/METADATA")).read_text(errors="replace")
    environment = {**default_environment(), "python_version": "3.12", "python_full_version": "3.12.0", "extra": ""}
    deps = []
    for line in metadata.splitlines():
        if line.startswith("Requires-Dist:"):
            requirement = Requirement(line.split(":", 1)[1].strip())
            if requirement.marker is None or requirement.marker.evaluate(environment):
                deps.append(requirement.name)
    return deps


def top_modules(target):
    names = []
    for entry in target.iterdir():
        stem = entry.name.removesuffix(".py")
        if stem.startswith("_") or not stem.isidentifier() or stem in {"tests", "test", "docs", "examples"}:
            continue
        if (entry.is_dir() and (entry / "__init__.py").exists()) or (entry.is_file() and entry.suffix == ".py"):
            names.append(stem)
    return sorted(names)


def imports(python, target, module):
    code = f"import sys; sys.path.insert(0, {str(target)!r}); import {module}"
    try:
        return subprocess.run([python, "-ISB", "-c", code], capture_output=True, timeout=20).returncode == 0
    except subprocess.TimeoutExpired:
        return False


def resolve(member):
    try:
        return member.final_target if member.is_alias else member
    except Exception:
        return None


def public_members(obj, package):
    """Public name -> resolved griffe object; respects __all__ on modules."""
    exports = getattr(obj, "exports", None) if obj.is_module else None
    exports = {str(name) for name in exports} if exports is not None else None
    members = {}
    for name, member in obj.members.items():
        if name.startswith("_") or (exports is not None and name not in exports):
            continue
        if member.is_alias:
            if not obj.is_module:
                continue
            target = resolve(member)
            if target is None or (exports is None and not target.path.startswith(package + ".")):
                continue
        else:
            target = member
        if target.is_module:
            continue
        members[name] = target
    return members


def api(target, modules):
    """Public path -> (kind, object, public members, importing module); containers are modules/classes."""
    loader = griffe.GriffeLoader(search_paths=[str(target)], allow_inspection=False)
    for module in modules:
        loader.load(module)
    table, seen = {}, set()

    def visit(path, obj, package, module):
        if obj.path in seen:
            return
        seen.add(obj.path)
        members = public_members(obj, package)
        table[path] = ("container", obj, members, module)
        for name, member in sorted(members.items()):
            if member.is_class or member.is_function:
                table.setdefault(f"{path}.{name}", ("callable", member, None, module))
            if member.is_class:
                visit(f"{path}.{name}", member, package, module)

    def walk(module, package):
        visit(module.path, module, package, module.path)
        for name, sub in sorted(module.modules.items()):
            if not name.startswith("_") and name not in {"tests", "test"} and not sub.is_alias:
                walk(sub, package)

    for module in modules:
        walk(loader.modules_collection[module], module)
    return table


def params(obj):
    try:
        return [p.name for p in obj.parameters if p.name not in SKIP_PARAMS
                and p.kind.name not in {"var_positional", "var_keyword"}]
    except Exception:
        return None


def clean(text):
    text = re.sub(r":[\w:]+:`~?([^`<]*?)(?:\s*<[^>]*>)?`", lambda m: m.group(1).split(".")[-1], text)
    text = re.sub(r"`+([^`]+)`+", r"\1", text)
    text = re.sub(r"\*+([^*\s][^*]*)\*+", r"\1", text)
    return re.sub(r"\s+", " ", text).strip()


def sentence(text, name):
    """First docstring sentence with the name replaced by 'it'; None if unusable."""
    if not text:
        return None, "no_doc"
    first = clean(re.split(r"\n\s*\n", text.strip())[0])
    first = re.split(r"(?<=[.!?])\s+(?=[A-Z(\"'])", first)[0].rstrip(".:;, ")
    first, dotted = re.subn(rf"[\w.]*\.{re.escape(name)}\b(\(\))?", "it", first)
    first, bare = re.subn(rf"\b{re.escape(name)}\b(\(\))?", "it", first)
    if dotted + bare > 1:
        return None, "multi_redact"
    if len(first.split()) < 4:
        return None, "short_doc"
    if len(first) > 300:
        return None, "long_doc"
    if re.search(rf"\b{re.escape(name)}\b", first, re.I):
        return None, "name_leak"
    return first, None


def param_doc(obj, name):
    docstrings = [obj.docstring]
    if obj.is_class and "__init__" in obj.members:
        init = resolve(obj.members["__init__"])
        docstrings.append(init.docstring if init else None)
    for docstring in filter(None, docstrings):
        for style in ("google", "numpy", "sphinx"):
            try:
                sections = docstring.parse(style)
            except Exception:
                continue
            for section in sections:
                if section.kind.value in {"parameters", "other_parameters"}:
                    for parameter in section.value:
                        if parameter.name.lstrip("*") == name and parameter.description:
                            return parameter.description
    return None


def candidates(pkg, pair, old_api, new_api, reject):
    for path in sorted(old_api.keys() & new_api.keys()):
        old_kind, old_obj, old_members, module = old_api[path]
        new_kind, new_obj, new_members, new_module = new_api[path]
        if old_kind != new_kind or module != new_module:
            continue
        base = {"pkg": pkg, "versions": list(pair), "field": "text"}
        guard = "if not arg.isidentifier(): raise ValueError()"
        if old_kind == "container":
            common = sorted(old_members.keys() & new_members.keys())
            code = [f"import {module}", guard, f"out = hasattr({path}, arg)"]
            changes = [("member_added", n, new_members[n]) for n in sorted(new_members.keys() - old_members.keys())]
            changes += [("member_removed", n, old_members[n]) for n in sorted(old_members.keys() - new_members.keys())]
            for kind, name, member in changes:
                text, reason = sentence(member.docstring.value if member.docstring else None, name)
                if text is None:
                    reject[reason] += 1
                    continue
                if kind == "member_added":
                    story = f'The newer release adds one documented as "{text}". The older release lacks it.'
                else:
                    story = f'The older release has one documented as "{text}". The newer release removed it.'
                yield kind, path, [n for n in common if n != name][:3], {
                    **base, "code": code, "positive": name,
                    "rule": f"Give the name of a public attribute of {path}. {story}",
                    "old": {"value": kind == "member_removed"}, "fixed": {"value": kind == "member_added"},
                }
        else:
            old_params, new_params = params(old_obj), params(new_obj)
            if old_params is None or new_params is None:
                continue
            common = [n for n in old_params if n in new_params]
            code = ["from inspect import signature", f"import {module}", guard,
                    f"out = arg in signature({path}).parameters"]
            changes = [("param_added", n, new_obj) for n in new_params if n not in old_params]
            changes += [("param_removed", n, old_obj) for n in old_params if n not in new_params]
            for kind, name, owner in changes:
                text, reason = sentence(param_doc(owner, name), name)
                if text is None:
                    reject[f"param_{reason}"] += 1
                    continue
                if kind == "param_added":
                    story = f'The newer release adds one documented as "{text}". The older release lacks it.'
                else:
                    story = f'The older release has one documented as "{text}". The newer release removed it.'
                yield kind, path, common[:3], {
                    **base, "code": code, "positive": name,
                    "rule": f"Give the name of a parameter of {path}. {story}",
                    "old": {"value": kind == "param_removed"}, "fixed": {"value": kind == "param_added"},
                }


def verify(python, cache, job, neutrals, reject):
    old, fixed = (evaluate(python, cache, job, v, job["positive"]) for v in job["versions"])
    if old != job["old"] or fixed != job["fixed"]:
        reject["positive_mismatch" if old is not None and fixed is not None else "run_failed"] += 1
        return None
    for neutral in neutrals:
        results = [evaluate(python, cache, job, v, neutral) for v in job["versions"]]
        if results[0] == results[1] == {"value": True}:
            job["neutral"] = neutral
            job["rule"] = f"{job['rule']} {neutral}, the neutral input, exists in both."
            return job
    reject["neutral_failed" if neutrals else "no_neutral"] += 1
    return None


def slug(text):
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def mine_package(name, out, python, cutoff):
    reject = collections.Counter()
    pkg = normalize(name)
    try:
        rows = releases(name, cutoff)
    except Exception:
        return pkg, [], [], {"pypi_failed": 1}
    pairs = [(a, b) for a, b in zip(rows, rows[1:]) if a[2] and b[2]][-SCAN_PAIRS:][::-1]
    if not pairs:
        return pkg, [], [], {"no_pure_pairs": 1}
    work, extracted, locks, chosen = out / "work", {}, {}, []
    for old_row, new_row in pairs:
        if len(chosen) >= MAX_PAIRS:
            break
        sides = []
        try:
            for _, text, wheel in (old_row, new_row):
                if text not in extracted:
                    target, tag, lock = extract(out, pkg, text, wheel)
                    extracted[text] = (target, tag)
                    locks[text] = lock
                sides.append(extracted[text])
        except Exception:
            reject["download_failed"] += 1
            continue
        if any(runtime_deps(target) for target, _ in sides):
            reject["has_runtime_deps"] += 1
            continue
        modules = [m for m in top_modules(sides[0][0]) if m in top_modules(sides[1][0])
                   and all(imports(python, target, m) for target, _ in sides)]
        if not modules:
            reject["import_failed"] += 1
            continue
        try:
            old_api, new_api = (api(target, modules) for target, _ in sides)
        except Exception:
            reject["griffe_failed"] += 1
            continue
        tags = [tag for _, tag in sides]
        found = []
        for kind, path, neutrals, job in candidates(pkg, (old_row[1], new_row[1]), old_api, new_api, reject):
            if tags != ["py3-none-any"] * 2:
                job["wheelTags"] = tags
            job = verify(python, work, job, neutrals, reject)
            if job:
                found.append((kind, {"id": slug(f"{pkg}_{kind}_{path}_{job['positive']}_{new_row[1]}"), **job}))
        if found:
            chosen.append(found)
    cases, seen = [], set()
    pools = collections.defaultdict(list)
    for found in chosen:
        for kind, job in found:
            pools[kind].append(job)
    while len(cases) < CAP and any(pools.values()):
        for kind in KINDS:
            if pools[kind] and len(cases) < CAP:
                job = pools[kind].pop(0)
                if (pkg, job["positive"]) in seen:
                    reject["duplicate"] += 1
                    continue
                seen.add((pkg, job["positive"]))
                cases.append((kind, job))
    reject["over_cap"] += sum(len(v) for v in pools.values())
    used = {v for _, job in cases for v in job["versions"]}
    result = [{**job, "kind": kind, "source": "mined"} for kind, job in cases]
    return pkg, result, [locks[v] for v in sorted(used, key=Version)], dict(reject)


def excluded_names(files):
    names = set()
    for file in files:
        for line in Path(file).read_text().splitlines():
            line = line.split("#")[0].strip()
            if line:
                names.add(normalize(line))
    return names


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--exclude", action="append", required=True)
    parser.add_argument("--top", default=TOP)
    parser.add_argument("--packages", type=int, default=40, help="stop after this many packages yield cases")
    parser.add_argument("--scan", type=int, default=1500, help="top-list names to consider")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--years", type=float, default=3)
    parser.add_argument("--python", default=sys.executable)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    excluded = excluded_names(args.exclude)
    raw = Path(args.top).read_bytes() if Path(args.top).exists() else fetch(args.top)
    names = [row["project"] for row in json.loads(raw)["rows"]][:args.scan]
    names = [n for n in names if normalize(n) not in excluded]
    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=365 * args.years)
    started = datetime.datetime.now()
    results = {}
    with concurrent.futures.ProcessPoolExecutor(args.workers) as pool:
        pending = iter(names)
        futures = {pool.submit(mine_package, n, out, args.python, cutoff): n
                   for n in [next(pending) for _ in range(min(args.workers * 2, len(names)))]}
        while futures:
            done, _ = concurrent.futures.wait(futures, return_when=concurrent.futures.FIRST_COMPLETED)
            for future in done:
                name = futures.pop(future)
                results[name] = future.result()
                print(f"{name}: {len(results[name][1])}", file=sys.stderr)
                if sum(bool(result[1]) for result in results.values()) < args.packages:
                    name = next(pending, None)
                    if name:
                        futures[pool.submit(mine_package, name, out, args.python, cutoff)] = name
    cases, locks, packages, rejects = [], [], {}, collections.Counter()
    for name in names:
        if name not in results or len(packages) >= args.packages:
            break
        pkg, found, lock, reject = results[name]
        rejects.update(reject)
        if found:
            packages[pkg] = len(found)
            cases += found
            locks += lock
            for entry in lock:
                tag = re.match(r"^.+?-[^-]+-(.+)\.whl$", entry["filename"]).group(1)
                source = out / "work" / pkg / f"{entry['version']}-{tag}"
                target = out / "cache" / pkg / source.name
                if not target.exists():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    source.rename(target)
    assert not {job["pkg"] for job in cases} & excluded, "mined package in exclusion list"
    ids = collections.Counter(job["id"] for job in cases)
    assert all(count == 1 for count in ids.values()), "duplicate case ids"
    with open(out / "cases.jsonl", "w") as handle:
        for job in cases:
            handle.write(json.dumps(job, ensure_ascii=False) + "\n")
    with open(out / "wheels.lock", "w") as handle:
        for lock in locks:
            handle.write(json.dumps(lock) + "\n")
    stats = {
        "cases": len(cases), "packages": len(packages),
        "by_kind": dict(collections.Counter(job["kind"] for job in cases)),
        "by_package": dict(sorted(packages.items())),
        "scanned": len(results),
        "rejections": dict(rejects.most_common()),
        "seconds": round((datetime.datetime.now() - started).total_seconds()),
        "python": subprocess.run([args.python, "-c", "import sys; print(sys.version.split()[0])"],
                                 capture_output=True, text=True).stdout.strip(),
        "griffe": importlib.metadata.version("griffe"),
    }
    (out / "stats.json").write_text(json.dumps(stats, indent=2) + "\n")
    print(json.dumps({k: stats[k] for k in ("cases", "packages", "by_kind", "seconds")}), file=sys.stderr)


if __name__ == "__main__":
    main()
