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
    "VERSION.txt", "README.md", "START_HERE.txt", "app.py",
    "engine/chemistry/molecular_tools.py",
    "engine/chemistry/toxicity.py",
    "engine/chemistry/toxicity_regression.py",
    "engine/chemistry/model_selection.py",
    "engine/chemistry/research_validation.py",
    "engine/chemistry/model_project.py",
    "engine/chemistry/regression_project.py",
    "engine/chemistry/toxicology_workspace.py",
    "engine/reports/toxicity_pdf_report.py",
    "TOXICITY_MODELING_GUIDE.md",
    "engine/extraction/document_loader.py",
    "engine/extraction/procedure_extractor.py",
    "engine/reports/pdf_report.py",
    "scripts/run_safe_tests.py",
    "INSTALL_MOLECULETRACE.ps1", "RUN_MOLECULETRACE.cmd",
    "RELEASE_MANIFEST.json", "SHA256SUMS.txt",
}
FORBIDDEN_ARCHIVE_PATHS: set[str] = set()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fail(message: str) -> None:
    raise SystemExit(f"Release package verification failed: {message}")


def parse_checksums(data: str, label: str) -> dict[str, str]:
    rows: dict[str, str] = {}
    for line in data.splitlines():
        match = re.fullmatch(r"([0-9a-fA-F]{64})  (.+)", line)
        if not match:
            fail(f"{label} contains a malformed checksum row: {line!r}")
        digest, relative = match.groups()
        if relative in rows:
            fail(f"{label} contains a duplicate checksum entry: {relative}")
        rows[relative] = digest.lower()
    return rows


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
    if not isinstance(manifest, dict):
        fail("release manifest must be a JSON object")
    if manifest.get("application") != "MoleculeTrace":
        fail("manifest application name does not match MoleculeTrace")
    if manifest.get("application_version") != version:
        fail("manifest application_version does not match VERSION.txt")
    inventory = manifest.get("files")
    if not isinstance(inventory, list) or not inventory:
        fail("manifest file inventory is missing or empty")

    inventory_hashes: dict[str, str] = {}
    for item in inventory:
        if not isinstance(item, dict):
            fail("manifest inventory contains a non-object entry")
        relative = item.get("path")
        expected_hash = item.get("sha256")
        if not isinstance(relative, str) or not isinstance(expected_hash, str):
            fail("manifest inventory contains a malformed path or hash")
        safe_path = PurePosixPath(relative)
        if safe_path.is_absolute() or ".." in safe_path.parts or "\\" in relative:
            fail(f"manifest contains an unsafe path: {relative!r}")
        if not re.fullmatch(r"[0-9a-f]{64}", expected_hash):
            fail(f"manifest contains an invalid SHA-256 value for {relative}")
        if relative in inventory_hashes:
            fail(f"manifest contains a duplicate file entry: {relative}")
        inventory_hashes[relative] = expected_hash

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
            expected_archive_names = set(inventory_hashes) | {
                "RELEASE_MANIFEST.json",
                "SHA256SUMS.txt",
            }
            if set(names) != expected_archive_names:
                missing = sorted(expected_archive_names - set(names))
                unexpected = sorted(set(names) - expected_archive_names)
                fail(
                    "source archive member list does not match the manifest; "
                    f"missing={missing}, unexpected={unexpected}"
                )
            forbidden_present = sorted(FORBIDDEN_ARCHIVE_PATHS & set(names))
            if forbidden_present:
                fail(f"source archive contains excluded modules: {', '.join(forbidden_present)}")
            missing_required = sorted(REQUIRED_ARCHIVE_FILES - set(names))
            if missing_required:
                fail(f"source archive is missing required files: {', '.join(missing_required)}")
            if archive.read("VERSION.txt").decode("utf-8").strip() != version:
                fail("embedded VERSION.txt does not match the release version")
            embedded_manifest = json.loads(archive.read("RELEASE_MANIFEST.json").decode("utf-8"))
            if embedded_manifest != manifest:
                fail("embedded release manifest differs from the sidecar manifest")

            for relative, expected_hash in inventory_hashes.items():
                actual_hash = sha256_bytes(archive.read(relative))
                if actual_hash != expected_hash:
                    fail(f"source archive content hash does not match manifest: {relative}")

            embedded_checksums = parse_checksums(
                archive.read("SHA256SUMS.txt").decode("utf-8"),
                "embedded SHA256SUMS.txt",
            )
            expected_embedded_checksums = dict(inventory_hashes)
            expected_embedded_checksums["RELEASE_MANIFEST.json"] = sha256_bytes(
                manifest_path.read_bytes()
            )
            if embedded_checksums != expected_embedded_checksums:
                fail("embedded SHA256SUMS.txt does not exactly match the archive inventory and manifest")
    except (OSError, zipfile.BadZipFile, KeyError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        fail(f"could not inspect source archive: {exc}")

    sidecar_checksums = parse_checksums(
        checksums_path.read_text(encoding="utf-8"),
        "sidecar SHA256SUMS.txt",
    )
    expected_sidecar_checksums = dict(inventory_hashes)
    expected_sidecar_checksums["RELEASE_MANIFEST.json"] = sha256_bytes(manifest_path.read_bytes())
    expected_sidecar_checksums[package_name] = sha256_bytes(package_path.read_bytes())
    if sidecar_checksums != expected_sidecar_checksums:
        fail("sidecar SHA256SUMS.txt does not exactly match the release files")

    for relative, expected_hash in inventory_hashes.items():
        path = ROOT / relative
        if not path.is_file():
            fail(f"manifest inventory file is missing from the workspace: {relative}")
        if sha256_bytes(path.read_bytes()) != expected_hash:
            fail(f"workspace file hash does not match the manifest: {relative}")

    print(f"Verified release version: {version}")
    print(f"Verified source archive: {package_name}")
    print(f"Verified manifest inventory entries: {len(inventory_hashes)}")
    print(f"Verified sidecar checksums: {len(sidecar_checksums)}")
    print(f"Source commit: {commit}")


if __name__ == "__main__":
    main()
