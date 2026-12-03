import argparse
import csv
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB = str(BASE_DIR / "agent_audit.db")


def _validate_identifier(name: str) -> str:
    if not name or not name.replace("_", "").isalnum() or name[0].isdigit():
        raise ValueError(f"Invalid SQLite identifier: {name!r}")
    return name


def compute_entry_hash(prev_hash: str, payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    material = f"{prev_hash}:{canonical}".encode("utf-8")
    return hashlib.sha256(material).hexdigest()


def resolve_path(path_str: str) -> Path:
    p = Path(path_str).expanduser()
    if p.is_absolute():
        return p
    return (BASE_DIR / p).resolve()


def build_verification_records(db_path: Path, table: str = "audit_log") -> tuple[list[dict], bool]:
    safe_table = _validate_identifier(table)
    conn = sqlite3.connect(str(db_path))
    try:
        rows = conn.execute(
            f"""
            SELECT id, timestamp_utc, env, dry_run, action, prev_hash, entry_hash, payload_json
            FROM {safe_table}
            ORDER BY id ASC
            """
        ).fetchall()
    finally:
        conn.close()

    records: list[dict] = []
    expected_prev_hash = "GENESIS"
    expected_id = 1
    chain_valid = True

    for row_id, ts, env, dry_run, action, prev_hash, entry_hash, payload_json in rows:
        reasons: list[str] = []

        if row_id != expected_id:
            reasons.append(f"id_mismatch(expected={expected_id},actual={row_id})")
        if prev_hash != expected_prev_hash:
            reasons.append("prev_hash_mismatch")

        try:
            payload = json.loads(payload_json or "{}")
            if not isinstance(payload, dict):
                payload = {}
                reasons.append("payload_not_object")
        except json.JSONDecodeError:
            payload = {}
            reasons.append("invalid_payload_json")

        recomputed_hash = compute_entry_hash(prev_hash, payload)
        if entry_hash != recomputed_hash:
            reasons.append("entry_hash_mismatch")

        row_valid = len(reasons) == 0
        if not row_valid:
            chain_valid = False

        records.append(
            {
                "id": row_id,
                "timestamp_utc": ts,
                "env": env,
                "dry_run": int(bool(dry_run)),
                "action": action,
                "status": str(payload.get("status", "")),
                "prev_hash": prev_hash,
                "entry_hash": entry_hash,
                "valid": row_valid,
                "issues": ";".join(reasons),
            }
        )

        expected_prev_hash = entry_hash
        expected_id = row_id + 1

    return records, chain_valid


def filter_records(records: list[dict], only_invalid: bool) -> list[dict]:
    if not only_invalid:
        return records
    return [r for r in records if (not r["valid"]) or (r["status"] == "error")]


def write_json_report(
    out_path: Path,
    db_path: Path,
    table: str,
    all_records: list[dict],
    exported_records: list[dict],
    chain_valid: bool,
    only_invalid: bool,
) -> None:
    summary = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_db": db_path.name,
        "table": table,
        "only_invalid": bool(only_invalid),
        "total_rows": len(all_records),
        "valid_rows": sum(1 for r in all_records if r["valid"]),
        "invalid_rows": sum(1 for r in all_records if not r["valid"]),
        "error_status_rows": sum(1 for r in all_records if r["status"] == "error"),
        "exported_rows": len(exported_records),
        "chain_valid": chain_valid,
        "entries": exported_records,
    }
    out_path.write_text(json.dumps(summary, indent=2, sort_keys=False) + "\n", encoding="utf-8")


def write_csv_report(out_path: Path, records: list[dict]) -> None:
    fieldnames = [
        "id",
        "timestamp_utc",
        "env",
        "dry_run",
        "action",
        "status",
        "prev_hash",
        "entry_hash",
        "valid",
        "issues",
    ]
    with out_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for rec in records:
            writer.writerow(rec)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export non-secret audit verification summary.")
    parser.add_argument("--db", default=DEFAULT_DB, help="Path to SQLite audit database")
    parser.add_argument("--table", default="audit_log", help="Audit table name (default: audit_log)")
    parser.add_argument("--format", choices=["json", "csv"], default="json", help="Output format")
    parser.add_argument("--out", required=True, help="Output file path")
    parser.add_argument(
        "--only-invalid",
        action="store_true",
        help="Export only rows with chain/hash/id issues or payload status == 'error'",
    )
    args = parser.parse_args(argv)

    db_path = resolve_path(args.db)
    out_path = resolve_path(args.out)

    all_records, chain_valid = build_verification_records(db_path, args.table)
    exported_records = filter_records(all_records, args.only_invalid)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if args.format == "json":
        write_json_report(
            out_path,
            db_path,
            args.table,
            all_records,
            exported_records,
            chain_valid,
            args.only_invalid,
        )
    else:
        write_csv_report(out_path, exported_records)

    print(
        f"Wrote {len(exported_records)} of {len(all_records)} rows to {out_path} "
        f"(only_invalid={args.only_invalid}, chain_valid={chain_valid})"
    )
    return 0 if chain_valid else 1


if __name__ == "__main__":
    sys.exit(main())
