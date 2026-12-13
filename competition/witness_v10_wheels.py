"""Stage pinned v10 wheels into an isolated cache under a caller-owned scratch parent."""
import argparse
import hashlib
import io
import json
import stat
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

LOCK = Path(__file__).with_name("witness_v10_wheels.lock")


def load_lock(path):
    entries = {}
    for lineno, line in enumerate(path.read_text().splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("{"):
            row = json.loads(line)
            key = f"{row['pkg']}/{row['version']}-py3-none-any"
            entries[key] = (row["sha256"], row["url"])
            continue
        parts = line.split()
        if len(parts) != 3:
            raise SystemExit(f"{path.name}:{lineno}: expected '<key> <sha256> <url>'")
        key, sha, url = parts
        entries[key] = (sha, url)
    if not entries:
        raise SystemExit(f"{path.name}: no wheel entries")
    return entries


def extract_wheel(key, blob, dest):
    try:
        zf = zipfile.ZipFile(io.BytesIO(blob))
    except zipfile.BadZipFile:
        raise SystemExit(f"{key}: archive is not a valid wheel")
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
            target = dest / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, open(target, "wb") as dst:
                dst.write(src.read())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parent.parent
    parent = args.parent.resolve()
    if not parent.is_dir():
        parser.error(f"parent is not an existing directory: {parent}")
    if parent == repo or repo in parent.parents:
        parser.error(f"parent must be outside the repo: {parent}")
    root = Path(tempfile.mkdtemp(prefix="witness-v10-wheels-", dir=parent))
    output = root / "output"
    for key, (sha, url) in load_lock(LOCK).items():
        with urllib.request.urlopen(url, timeout=60) as response:
            blob = response.read()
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
