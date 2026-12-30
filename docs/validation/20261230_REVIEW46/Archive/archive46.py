"""One-shot, low-storage L5R40 release using the Review 45 archive format.

Use the registered matrix ID for an offline preflight. Add --publish to stage
one temporary ZIP, inspect it, upload if absent, and stream the release back.
Only compact digest records persist. Never dispatch a solve or edit a past run.
"""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile


HERE = Path(__file__).resolve().parent
LEGACY = HERE.parents[1] / "Study45/Archive"
PIN = "4e7c2c0f8a2d86102d59e9e6d0ab0f31cda7fdc603228649878b50d334978bc0"
BASE_PIN = "734add80c350141afaf775e9d9dbcde475cf4a1ce783dca5be3480b000a2cdee"
REPO = "bikenshrestha2024/etabs-opensees-thesis"
TAG = "depth650-records-20261227"
CHUNK = 1024 * 1024


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def digest(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def canonical(data):
    return json.dumps(data, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()


def guarded(path):
    require(path.resolve() == path and not path.is_symlink(), "Linked path " + str(path))
    return path


def ledger(path, *, legacy=False):
    """Recover only a complete receipt. Never replace an existing receipt."""
    tmp = guarded(path.with_name(path.name + ".staging"))
    guarded(path)
    if tmp.exists():
        require(not path.exists(), "Conflicting records " + path.name)
        record = json.loads(tmp.read_bytes())
        if not legacy:
            tmp.rename(path)  # Windows rejects an existing destination
        return record
    return json.loads(path.read_bytes()) if path.exists() else None


def record(path, proof):
    require(ledger(path) is None, "Duplicate proof " + path.name)
    tmp = path.with_name(path.name + ".staging")
    with tmp.open("xb") as dst:
        dst.write(canonical(proof) + b"\n")
        dst.flush()
        os.fsync(dst.fileno())
    require(ledger(path) == proof, "Proof readback mismatch")


def validate(saved, identity):
    require(isinstance(saved, dict) and all(saved.get(k) == v for k, v in identity.items()),
            "Receipt identity mismatch")
    require(type(saved.get("bytes")) is int and 0 < saved["bytes"] < 2**31, "Invalid byte count")
    require(re.fullmatch("[a-f0-9]{64}", saved.get("sha256", "")), "Invalid digest")


def fingerprint(src):
    with zipfile.ZipFile(src) as z:
        members = json.loads(z.read("Archive.json"))["files"]
    sources = [(row["file"], row["source_sha256"]) for row in members]
    src.seek(0)
    h = hashlib.sha256()
    size = 0
    for block in iter(lambda: src.read(CHUNK), b""):
        h.update(block)
        size += len(block)
    src.seek(0)
    return dict(bytes=size, sha256=h.hexdigest(), sources_sha256=hashlib.sha256(canonical(sources)).hexdigest())


@contextmanager
def stage(old, folder, historical, meta, files, pins):
    """Keep the same seekable ZIP format as archive45, including ZIP64 settings."""
    if historical.is_file():
        old.inspect(historical, meta, files, pins)
        with historical.open("rb") as src:
            yield src
        return
    old.resources(sum(p.stat().st_size for _, p in files) + 128 * CHUNK)
    # Windows TemporaryFile uses delete-on-close, including termination.
    with tempfile.TemporaryFile(mode="w+b", dir=folder, prefix="L5-", suffix=".stage") as src:
        with zipfile.ZipFile(src, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=4) as z:
            entries = [old.write_asset(z, name, path) for name, path in files]
            body = old.ra.dump(dict(meta, files=entries))
            require(not old.ra.PRIVATE.search(body.decode()), "Private archive metadata")
            z.writestr(zipfile.ZipInfo("Archive.json"), body, compress_type=zipfile.ZIP_DEFLATED, compresslevel=4)
        src.flush()
        old.inspect(src, meta, files, pins)
        src.seek(0)
        yield src


class Remote:
    """Use only the existing release. Do not create, rename or delete an asset."""
    def __init__(self, ra):
        self.ra = ra
        self.api = "https://api.github.com/repos/" + REPO
        self.url = f"https://github.com/{REPO}/releases/download/{TAG}/"

    def existing(self, name):
        response = self.ra.requests.get(f"{self.api}/releases/tags/{TAG}", timeout=45)
        response.raise_for_status()
        data = response.json()
        require(data["tag_name"] == TAG and data["html_url"] == self.ra.LINK, "Release mismatch")
        self.number = int(data["id"])
        return self.ra.existing(self.number, name)

    def upload(self, name, src, size):
        ra = self.ra
        # Use the project's existing credential helper only for this repository.
        # Constrain its origin check to read-only Git instead of initializing a site.
        def origin(*args):
            require(args == ("remote", "get-url", "origin"), "Unexpected Git action")
            return subprocess.check_output(["git", *args], text=True).strip()
        import unittest.mock
        with unittest.mock.patch.object(ra, "site", origin), ra.github() as session:
            response = session.post(f"https://uploads.github.com/repos/{REPO}/releases/{self.number}/assets",
                                    params={"name": name}, data=src, allow_redirects=False,
                                    headers={"Content-Type": "application/zip", "Content-Length": str(size)},
                                    timeout=(40, 900))
            response.raise_for_status()
            require(response.status_code == 201, "Unexpected release response")
            return response.json()

    def readback(self, name):
        with self.ra.requests.get(self.url + name, stream=True, timeout=(20, 240)) as response:
            response.raise_for_status()
            yield from response.iter_content(CHUNK)


def publish(key, *, old, out, remote=None):
    require(re.fullmatch(r"L5R40_M[0-6]_[A-Za-z0-9-]+_(XY|YX)_ULS_[12]", key), "Invalid trial key")
    old.resources()
    meta, files, pins = old.evidence(key)
    require(meta["job"] == key and re.fullmatch("trial_" + key + "_[a-f0-9]{12}", meta["name"]),
            "Unregistered archive name")
    name = meta["name"] + ".zip"
    base = dict(url=old.url(name), run=meta["run"], job=key, model_sha256=meta["model_sha256"],
                finished_sha256=meta["finished_sha256"], scope=old.SCOPE)
    require(base["url"] == f"https://github.com/{REPO}/releases/download/{TAG}/{name}", "Wrong release")
    folder = guarded(out / key)
    previous = guarded(old.HERE / key)
    historical = guarded(previous / name)
    receipt = folder / (name + ".verified.json")
    prepared = folder / "Prepared.json"
    require(not historical.with_name(name + ".staging").exists(), "Resolve incomplete 45 staging first")
    for root in (previous, folder):
        require(all(p.name in (name, receipt.name, receipt.name + ".staging") for p in root.glob("*.zip*")),
                "Conflicting prior asset")
    require(not (folder / name).exists(), "Unexpected permanent ZIP")
    prior = ledger(previous / receipt.name, legacy=True)
    current = ledger(receipt)
    spec = ledger(prepared)
    require(prior is None or current is None, "Duplicate immutable receipts")
    if spec is not None:
        validate(spec, base)
        require(re.fullmatch("[a-f0-9]{64}", spec.get("sources_sha256", "")), "Missing source digest")
    if prior is not None or current is not None:
        saved = prior if prior is not None else current
        validate(saved, base)
        if spec is not None:
            require(all(spec[k] == saved[k] for k in ("bytes", "sha256")), "Conflicting prep and receipt")
            if current is not None:
                require(spec["sources_sha256"] == saved.get("sources_sha256"), "Conflicting source pins")
        require(datetime.fromisoformat(saved["read_back_utc"]).tzinfo is not None, "Missing readback time")
        if historical.is_file():
            require(historical.stat().st_size == saved["bytes"] and digest(historical) == saved["sha256"],
                    "Historical ZIP differs from receipt")
        return "verified earlier", saved
    if remote is None:
        return "offline preflight", spec if spec is not None else base
    folder.mkdir(exist_ok=True)
    asset = remote.existing(name)
    if spec is not None and asset is not None:
        sources = [(name, digest(path)) for name, path in files]
        require(hashlib.sha256(canonical(sources)).hexdigest() == spec["sources_sha256"],
                "Local sources changed after interrupted upload")
    else:
        with stage(old, folder, historical, meta, files, pins) as stream:
            staged = dict(base, **fingerprint(stream))
            validate(staged, base)
            if spec is None:
                record(prepared, staged)
                spec = staged
            require(staged == spec, "Staged bytes changed after interrupted attempt")
            if asset is None:
                old.resources()
                asset = remote.upload(name, stream, spec["bytes"])
    # A successful upload followed by interruption resumes directly here.
    require(asset["name"] == name and asset["state"] == "uploaded" and asset["size"] == spec["bytes"]
            and asset["digest"] == "sha256:" + spec["sha256"]
            and asset["browser_download_url"] == spec["url"], "Remote asset differs from prepared bytes")
    h, size = hashlib.sha256(), 0
    for chunk in remote.readback(name):
        h.update(chunk)
        size += len(chunk)
        require(size <= spec["bytes"], "Overlong readback")
    require(size == spec["bytes"] and h.hexdigest() == spec["sha256"], "Readback mismatch")
    proof = dict(spec, read_back_utc=datetime.now(timezone.utc).isoformat())
    record(receipt, proof)
    return "verified release", proof


def main():
    if not __debug__ or os.name != "nt":
        raise RuntimeError("Use the Windows project interpreter with assertions enabled")
    import msvcrt
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("job")
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    require(HERE == Path.cwd().parent / "outputs/Study46/Archive", "Wrong working directory")
    require(digest(LEGACY / "archive45.py") == PIN and
            digest(HERE.parents[1] / "Depth650_4000/Build/results_archive.py") == BASE_PIN,
            "Inspect changed archive dependencies")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(LEGACY))
    import archive45 as old
    require(old.HERE == LEGACY and old.ra.REPO == REPO and old.ra.TAG == TAG, "Wrong project")
    with guarded(LEGACY / "Archive.lock").open("rb") as prior, guarded(HERE / "Archive.lock").open("a+b") as lock:
        for stream in (prior, lock):
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        status, result = publish(args.job, old=old, out=HERE, remote=Remote(old.ra) if args.publish else None)
    print(status, json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
