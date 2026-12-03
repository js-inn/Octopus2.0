#!/usr/bin/env python3
"""Generate and verify deterministic SHA-256 hashes for a code release."""

import argparse
import hashlib
import json
import os
from pathlib import Path

CHUNK_SIZE = 65536
DEFAULT_IGNORE_DIRS = {".git", "__pycache__", ".pytest_cache", "node_modules"}
DEFAULT_IGNORE_FILES = {"release_manifest.json"}


def sha256_file(file_path: Path) -> str:
    """Return lowercase hex SHA-256 digest of a file."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        while True:
            chunk = handle.read(CHUNK_SIZE)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def collect_files(root: Path, ignore_dirs: set[str], ignore_files: set[str]) -> list[Path]:
    """Collect regular files deterministically relative to root."""
    matched: list[Path] = []
    for current_root, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in ignore_dirs)
        current_path = Path(current_root)
        for name in sorted(filenames):
            if name in ignore_files:
                continue
            full_path = current_path / name
            if full_path.is_file():
                matched.append(full_path)
    return sorted(matched, key=lambda p: p.relative_to(root).as_posix())


def build_manifest(release_dir: Path, version: str, manifest_path: Path) -> dict:
    """Build a deterministic SHA-256 release manifest."""
    files = collect_files(release_dir, DEFAULT_IGNORE_DIRS, DEFAULT_IGNORE_FILES)
    entries: dict[str, str] = {}

    for file_path in files:
        rel_key = file_path.relative_to(release_dir).as_posix()
        entries[rel_key] = sha256_file(file_path)

    canonical_entries = json.dumps(entries, sort_keys=True, separators=(",", ":")).encode("utf-8")
    bundle_digest = hashlib.sha256(canonical_entries).hexdigest()

    manifest = {
        "version": version,
        "file_count": len(entries),
        "bundle_sha256": bundle_digest,
        "files": entries,
    }

    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def verify_manifest(release_dir: Path, manifest_path: Path) -> tuple[bool, list[str]]:
    """Verify every file and the overall bundle digest against manifest_path."""
    if not manifest_path.exists():
        return False, [f"Missing manifest: {manifest_path}"]

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected_files: dict[str, str] = manifest.get("files", {})
    errors: list[str] = []

    current_files = {
        p.relative_to(release_dir).as_posix(): p
        for p in collect_files(release_dir, DEFAULT_IGNORE_DIRS, DEFAULT_IGNORE_FILES)
    }

    for rel_key, expected_hash in sorted(expected_files.items()):
        actual_path = current_files.get(rel_key)
        if actual_path is None:
            errors.append(f"MISSING: {rel_key}")
            continue
        actual_hash = sha256_file(actual_path)
        if actual_hash != expected_hash:
            errors.append(f"MODIFIED: {rel_key} (expected {expected_hash[:12]}..., got {actual_hash[:12]}...)")

    for rel_key in sorted(current_files.keys()):
        if rel_key not in expected_files:
            errors.append(f"UNTRACKED_FILE: {rel_key}")

    canonical_entries = json.dumps(expected_files, sort_keys=True, separators=(",", ":")).encode("utf-8")
    recomputed_bundle = hashlib.sha256(canonical_entries).hexdigest()
    if recomputed_bundle != manifest.get("bundle_sha256"):
        errors.append("BUNDLE_DIGEST_MISMATCH: manifest bundle_sha256 does not match recorded files")

    return len(errors) == 0, errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate or verify SHA-256 release hashes.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    gen_cmd = subparsers.add_parser("generate", help="Generate release_manifest.json")
    gen_cmd.add_argument("--dir", required=True, help="Release directory path")
    gen_cmd.add_argument("--version", required=True, help="Release version tag")
    gen_cmd.add_argument("--out", default="release_manifest.json", help="Output manifest path")

    ver_cmd = subparsers.add_parser("verify", help="Verify files against manifest")
    ver_cmd.add_argument("--dir", required=True, help="Release directory path")
    ver_cmd.add_argument("--manifest", default="release_manifest.json", help="Manifest path")

    args = parser.parse_args()
    release_dir = Path(args.dir).resolve()

    if args.command == "generate":
        manifest = build_manifest(release_dir, args.version, Path(args.out).resolve())
        print(f"Generated {args.out} ({manifest['file_count']} files)")
        print(f"Bundle SHA-256: {manifest['bundle_sha256']}")
        return 0

    if args.command == "verify":
        ok, errors = verify_manifest(release_dir, Path(args.manifest).resolve())
        if ok:
            print("VERIFIED: All release files and bundle hash match.")
            return 0
        print("FAILED: Integrity check detected issues:")
        for err in errors:
            print(f"  - {err}")
        return 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
