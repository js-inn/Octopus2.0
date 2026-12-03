#!/usr/bin/env python3
"""Append release_manifest.json digests to a hash-chained SQLite audit log."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3

GENESIS_HASH = "0" * 64


def init_db(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS release_audit_log (
            seq_id           INTEGER PRIMARY KEY AUTOINCREMENT,
            recorded_at_utc  TEXT NOT NULL,
            version          TEXT NOT NULL,
            file_count       INTEGER NOT NULL,
            bundle_sha256    TEXT NOT NULL,
            manifest_file    TEXT NOT NULL,
            prev_record_hash TEXT NOT NULL,
            record_hash      TEXT NOT NULL UNIQUE
        )
        """
    )
    conn.commit()
    return conn


def compute_record_hash(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def append_release(db_path: Path, manifest_path: Path) -> dict:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    version = str(manifest["version"])
    file_count = int(manifest["file_count"])
    bundle_sha256 = str(manifest["bundle_sha256"])
    recorded_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    conn = init_db(db_path)
    try:
        row = conn.execute(
            "SELECT record_hash FROM release_audit_log ORDER BY seq_id DESC LIMIT 1"
        ).fetchone()
        prev_record_hash = row[0] if row else GENESIS_HASH

        body = {
            "recorded_at_utc": recorded_at_utc,
            "version": version,
            "file_count": file_count,
            "bundle_sha256": bundle_sha256,
            "manifest_file": manifest_path.name,
            "prev_record_hash": prev_record_hash,
        }
        record_hash = compute_record_hash(body)

        conn.execute(
            """
            INSERT INTO release_audit_log (
                recorded_at_utc, version, file_count, bundle_sha256,
                manifest_file, prev_record_hash, record_hash
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                recorded_at_utc,
                version,
                file_count,
                bundle_sha256,
                manifest_path.name,
                prev_record_hash,
                record_hash,
            ),
        )
        conn.commit()
        return {**body, "record_hash": record_hash}
    finally:
        conn.close()


def verify_chain(db_path: Path) -> tuple[bool, list[str]]:
    if not db_path.exists():
        return False, [f"Database not found: {db_path}"]

    conn = init_db(db_path)
    try:
        rows = conn.execute(
            """
            SELECT seq_id, recorded_at_utc, version, file_count,
                   bundle_sha256, manifest_file, prev_record_hash, record_hash
            FROM release_audit_log
            ORDER BY seq_id ASC
            """
        ).fetchall()
    finally:
        conn.close()

    errors: list[str] = []
    expected_prev = GENESIS_HASH

    for seq_id, recorded_at_utc, version, file_count, bundle_sha256, manifest_file, prev_hash, rec_hash in rows:
        if prev_hash != expected_prev:
            errors.append(f"seq_id={seq_id}: prev_record_hash mismatch")

        body = {
            "recorded_at_utc": recorded_at_utc,
            "version": version,
            "file_count": file_count,
            "bundle_sha256": bundle_sha256,
            "manifest_file": manifest_file,
            "prev_record_hash": prev_hash,
        }
        recomputed = compute_record_hash(body)
        if recomputed != rec_hash:
            errors.append(f"seq_id={seq_id}: record_hash mismatch")

        expected_prev = rec_hash

    return len(errors) == 0, errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Hash-chained SQLite release audit log.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    rec = sub.add_parser("record", help="Append manifest digest to SQLite log")
    rec.add_argument("--manifest", default="release_manifest.json", help="Path to manifest JSON")
    rec.add_argument("--db", default="release_audit.sqlite", help="Path to SQLite database")

    chk = sub.add_parser("verify", help="Verify full hash chain in SQLite log")
    chk.add_argument("--db", default="release_audit.sqlite", help="Path to SQLite database")

    args = parser.parse_args()
    db_path = Path(args.db).resolve()

    if args.cmd == "record":
        entry = append_release(db_path, Path(args.manifest).resolve())
        print(f"Recorded version={entry['version']} bundle_sha256={entry['bundle_sha256'][:16]}...")
        print(f"Record hash: {entry['record_hash']}")
        return 0

    if args.cmd == "verify":
        ok, errors = verify_chain(db_path)
        if ok:
            print("CHAIN_VERIFIED: All release audit entries are intact.")
            return 0
        print("CHAIN_FAILED:")
        for err in errors:
            print(f"  - {err}")
        return 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
