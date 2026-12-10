from __future__ import annotations

import hashlib
import json
import subprocess
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "RELEASE_MANIFEST.json"
CHECKSUM_PATH = ROOT / "SHA256SUMS.txt"


EXCLUDED_DISTRIBUTION_PATHS: set[str] = set()


def tracked_files() -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    paths = [
        ROOT / item.decode("utf-8")
        for item in result.stdout.split(b"\0")
        if item
    ]
    excluded_parts = {".git", ".venv", "__pycache__", ".pytest_cache"}
    return sorted(
        path for path in paths
        if path.is_file()
        and path.relative_to(ROOT).as_posix() not in EXCLUDED_DISTRIBUTION_PATHS
        and not any(part in excluded_parts for part in path.relative_to(ROOT).parts)
        and path.name not in {"RELEASE_MANIFEST.json", "SHA256SUMS.txt"}
        and path.suffix.lower() not in {".pyc", ".pyo"}
    )


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    version = (ROOT / "VERSION.txt").read_text(encoding="utf-8").strip()
    if not version:
        raise SystemExit("VERSION.txt is empty.")
    files = tracked_files()
    inventory = [
        {
            "path": path.relative_to(ROOT).as_posix(),
            "size_bytes": path.stat().st_size,
            "sha256": sha256(path),
        }
        for path in files
    ]
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    except subprocess.CalledProcessError:
        commit = "unknown"

    manifest = {
        "application": "MoleculeTrace",
        "application_version": version,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "source_commit": commit,
        "distribution": "Windows source bundle with scripted installer. It is not a standalone executable",
        "target_platform": "Windows 10/11 x64",
        "validated_python": "3.12 (GitHub Actions Windows acceptance)",
        "entrypoint": "app.py",
        "scientific_scope": "Molecular structure inspection, scientific-document toxicity evidence extraction, endpoint-specific binary and quantitative QSAR modelling from researcher-supplied experimental datasets, provenance review, and reproducible reports.",
        "validation_note": "Automated software checks cover the distributed QSAR and extraction software paths. Predictive validity is endpoint- and dataset-specific and requires independent experimental validation. Model scores are not safety determinations.",
        "files": inventory,
    }
    MANIFEST_PATH.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    checksum_rows = []
    for path in files + [MANIFEST_PATH]:
        checksum_rows.append(
            f"{sha256(path)}  {path.relative_to(ROOT).as_posix()}"
        )
    CHECKSUM_PATH.write_text("\n".join(checksum_rows) + "\n", encoding="utf-8")

    archive_path = ROOT / f"MoleculeTrace-{version}-Windows-Source.zip"
    with zipfile.ZipFile(
        archive_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6
    ) as archive:
        for path in files + [MANIFEST_PATH, CHECKSUM_PATH]:
            archive.write(path, path.relative_to(ROOT).as_posix())

    with CHECKSUM_PATH.open("a", encoding="utf-8") as stream:
        stream.write(f"{sha256(archive_path)}  {archive_path.name}\n")

    print(f"Version: {version}")
    print(f"Source files inventoried: {len(inventory)}")
    print(f"Manifest: {MANIFEST_PATH}")
    print(f"Checksums: {CHECKSUM_PATH}")
    print(f"Package: {archive_path}")
    print(f"Package SHA-256: {sha256(archive_path)}")


if __name__ == "__main__":
    main()
