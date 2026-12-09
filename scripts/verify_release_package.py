"""Verify the generated MoleculeTrace source release bundle and sidecar checksums."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_ARCHIVE_FILES = {
    "VERSION.txt",
    "README.md",
    "START_HERE.txt",
    "TOXICITY_MODELING_GUIDE.md",
    "app.py",
    "engine/chemistry/toxicity.py",
    "engine/chemistry/toxicity_regression.py",
    "engine/chemistry/model_selection.py",
    "INSTALL_MOLECULETRACE.ps1",
    "RUN_MOLECULETRACE.cmd",
    "RELEASE_MANIFEST.json",
    "SHA256SUMS.txt",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fail(message: str) -> None:
    raise SystemExit(f"Release package verification failed: {message}")


def main() -> None:
    version = (ROOT / "VERSION.txt").read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        fail(f"VERSION.txt is not a valid semantic version: {version!r}")

    package_name = f"MoleculeTrace-{version}-Windows-Source.zip"
    package_path = ROOT / package_name
    manifest_path = ROOT / "RELEASE_MANIFEST.json"
    checksums_path = ROOT / "SHA256SUMS.txt"
    for path in (package_path, manifest_path, checksums_path):
        if not path.is_file() or path.stat().st_size == 0:
            fail(f"required release file is missing or empty: {path.name}")

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        fail(f"release manifest is not valid UTF-8 JSON: {exc}")
    if manifest.get("application") != "MoleculeTrace":
        fail("manifest application name does not match MoleculeTrace")
    if manifest.get("application_version") != version:
        fail("manifest application_version does not match VERSION.txt")
    inventory = manifest.get("files")
    if not isinstance(inventory, list) or not inventory:
        fail("manifest file inventory is missing or empty")

    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError) as exc:
        fail(f"could not identify the source commit: {exc}")
    if manifest.get("source_commit") not in {commit, "unknown"}:
        fail("manifest source_commit does not match the checked-out commit")

    try:
        with zipfile.ZipFile(package_path, "r") as archive:
            infos = archive.infolist()
            names = [item.filename for item in infos]
            if len(names) != len(set(names)):
                fail("source archive contains duplicate member names")
            if any(
                PurePosixPath(name).is_absolute()
                or ".." in PurePosixPath(name).parts
                or "\\" in name
                for name in names
            ):
                fail("source archive contains an unsafe member path")
            missing = sorted(REQUIRED_ARCHIVE_FILES - set(names))
            if missing:
                fail(f"source archive is missing required files: {', '.join(missing)}")
            if archive.read("VERSION.txt").decode("utf-8").strip() != version:
                fail("embedded VERSION.txt does not match the release version")
            embedded_manifest = json.loads(archive.read("RELEASE_MANIFEST.json").decode("utf-8"))
            if embedded_manifest != manifest:
                fail("embedded release manifest differs from the sidecar manifest")
            embedded_checksums = archive.read("SHA256SUMS.txt")
            if not embedded_checksums:
                fail("embedded SHA256SUMS.txt is empty")

            for item in inventory:
                relative = item.get("path")
                expected_hash = item.get("sha256")
                if not isinstance(relative, str) or not isinstance(expected_hash, str):
                    fail("manifest inventory contains a malformed entry")
                safe_path = PurePosixPath(relative)
                if safe_path.is_absolute() or ".." in safe_path.parts or "\\" in relative:
                    fail(f"manifest contains an unsafe path: {relative!r}")
                if relative not in names:
                    fail(f"manifest file is absent from the source archive: {relative}")
                actual_hash = sha256_bytes(archive.read(relative))
                if actual_hash != expected_hash:
                    fail(f"source archive content hash does not match manifest: {relative}")
    except (OSError, zipfile.BadZipFile, KeyError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        fail(f"could not inspect source archive: {exc}")

    checksum_rows: dict[str, str] = {}
    for line in checksums_path.read_text(encoding="utf-8").splitlines():
        match = re.fullmatch(r"([0-9a-fA-F]{64})  (.+)", line)
        if not match:
            fail(f"malformed checksum row: {line!r}")
        digest, relative = match.groups()
        if relative in checksum_rows:
            fail(f"duplicate checksum entry: {relative}")
        checksum_rows[relative] = digest.lower()

    expected_paths = {item["path"] for item in inventory} | {"RELEASE_MANIFEST.json", package_name}
    missing_checksums = sorted(expected_paths - set(checksum_rows))
    if missing_checksums:
        fail(f"sidecar checksums are missing entries: {', '.join(missing_checksums)}")

    for relative in sorted(expected_paths):
        path = ROOT / relative
        if not path.is_file():
            fail(f"checksum target is missing: {relative}")
        if sha256_bytes(path.read_bytes()) != checksum_rows[relative]:
            fail(f"sidecar checksum does not match: {relative}")

    print(f"Verified release version: {version}")
    print(f"Verified source archive: {package_name}")
    print(f"Verified manifest inventory entries: {len(inventory)}")
    print(f"Verified sidecar checksums: {len(expected_paths)}")
    print(f"Source commit: {commit}")


if __name__ == "__main__":
    main()
