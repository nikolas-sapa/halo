"""Stage pinned v3 wheels into an isolated cache under a caller-owned scratch parent.

Each ``<key> <sha256> <cdn-path>`` row of the sibling ``witness_v3_wheels.lock`` names one
wheel; archives come from https://files.pythonhosted.org/packages/ (or verbatim
bytes from ``--archives``), are SHA-256 checked before unpacking, and extract into
``output/<key>`` with regular files only."""

import argparse
import hashlib
import io
import re
import stat
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

CDN_BASE = "https://files.pythonhosted.org/packages/"
LOCK = Path(__file__).with_name("witness_v3_wheels.lock")
KEY_RE = re.compile(
    r"^[a-z0-9][a-z0-9-]*/[A-Za-z0-9][A-Za-z0-9._!+-]*"
    r"-(?:py3-none-any|cp312-cp312-manylinux_2_17_x86_64\.manylinux2014_x86_64)$"
)
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
CDN_RE = re.compile(r"^[0-9a-f]{2}/[0-9a-f]{2}/[0-9a-f]{60}/[^\x00-\x1f/\\]+\.whl$")
FETCH_TIMEOUT = 60


def load_lock(path: Path) -> dict[str, tuple[str, str]]:
    entries: dict[str, tuple[str, str]] = {}
    for lineno, line in enumerate(path.read_text().splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) != 3:
            raise SystemExit(f"{path.name}:{lineno}: expected '<key> <sha256> <cdn-path>'")
        key, sha, cdn = parts
        if not KEY_RE.match(key):
            raise SystemExit(f"{path.name}:{lineno}: bad key shape: {key!r}")
        if key in entries:
            raise SystemExit(f"{path.name}:{lineno}: duplicate key: {key}")
        if not SHA_RE.match(sha):
            raise SystemExit(f"{path.name}:{lineno}: bad sha256: {sha!r}")
        if not CDN_RE.match(cdn):
            raise SystemExit(f"{path.name}:{lineno}: bad CDN path: {cdn!r}")
        dist, version_tag = key.split("/", 1)
        expected_name = f"{dist.replace('-', '_')}-{version_tag}.whl"
        if PurePosixPath(cdn).name != expected_name:
            raise SystemExit(f"{path.name}:{lineno}: wheel filename does not match key {key}: {cdn!r}")
        entries[key] = (sha, cdn)
    if not entries:
        raise SystemExit(f"{path.name}: no wheel entries")
    return entries


def read_archive(key: str, cdn: str, archives: Path | None) -> bytes:
    if archives is not None:
        local = archives / PurePosixPath(cdn).name
        try:
            return local.read_bytes()
        except OSError as e:
            raise SystemExit(f"{key}: cannot read local archive {local}: {e}")
    try:
        with urllib.request.urlopen(CDN_BASE + cdn, timeout=FETCH_TIMEOUT) as r:
            return r.read()
    except Exception as e:
        raise SystemExit(f"{key}: fetch failed for {CDN_BASE + cdn}: {e}")


def extract_wheel(key: str, blob: bytes, dest: Path) -> None:
    try:
        zf = zipfile.ZipFile(io.BytesIO(blob))
    except zipfile.BadZipFile:
        raise SystemExit(f"{key}: archive is not a valid wheel (zip)")
    with zf:
        for info in zf.infolist():
            name = info.filename
            if name.startswith("/") or "\\" in name or ".." in PurePosixPath(name).parts:
                raise SystemExit(f"{key}: refusing unsafe member path: {name!r}")
            mode = info.external_attr >> 16
            if stat.S_ISLNK(mode):
                raise SystemExit(f"{key}: refusing symlink member: {name!r}")
            if info.is_dir():
                continue
            if mode and stat.S_IFMT(mode) not in (stat.S_IFREG, 0):
                raise SystemExit(f"{key}: refusing non-regular member: {name!r}")
            target = dest / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, open(target, "wb") as dst:
                dst.write(src.read())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path, help="existing scratch directory outside this repo")
    parser.add_argument("--archives", type=Path, default=None,
                        help="directory of wheel files read by basename instead of fetching")
    parser.add_argument("--validation-linux", action="store_true", help="stage the Linux x86-64 validation wheels")
    args = parser.parse_args()

    repo = Path(__file__).resolve().parent.parent
    parent = args.parent.resolve()
    if not parent.is_dir():
        parser.error(f"parent is not an existing directory: {parent}")
    if parent == repo or repo in parent.parents:
        parser.error(f"parent must be outside the repo: {parent}")
    archives = args.archives.resolve() if args.archives else None
    if archives is not None and not archives.is_dir():
        parser.error(f"--archives is not a directory: {archives}")

    lock = LOCK.with_name("witness_validation_wheels.lock") if args.validation_linux else LOCK
    entries = load_lock(lock)
    root = Path(tempfile.mkdtemp(prefix="witness-wheels-", dir=parent))
    output = root / "output"
    for key, (sha, cdn) in entries.items():
        blob = read_archive(key, cdn, archives)
        digest = hashlib.sha256(blob).hexdigest()
        if digest != sha:
            raise SystemExit(f"{key}: sha256 mismatch ({digest} != {sha}); leaving {root}")
        dest = output / key
        dest.mkdir(parents=True, exist_ok=True)
        extract_wheel(key, blob, dest)
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
