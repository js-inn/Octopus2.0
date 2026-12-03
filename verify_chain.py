import argparse
import hashlib
import hmac
import json
import sqlite3
import sys


def compute_entry_hash(prev_hash: str, payload_obj: object) -> str:
    canonical_payload = json.dumps(payload_obj, sort_keys=True, separators=(",", ":"))
    material = f"{prev_hash}:{canonical_payload}".encode("utf-8")
    return hashlib.sha256(material).hexdigest()


def verify_audit_chain(db_path: str, table: str = "audit_log") -> tuple[bool, list[dict]]:
    """Verify hash-chain integrity across all rows in ascending ID order."""
    if not table.replace("_", "").isalnum():
        raise ValueError("Invalid table name")

    errors: list[dict] = []
    expected_prev_hash = "GENESIS"

    conn = sqlite3.connect(db_path)
    try:
        query = (
            f"SELECT id, prev_hash, entry_hash, payload_json "
            f"FROM {table} ORDER BY id ASC"
        )
        rows = conn.execute(query).fetchall()
    finally:
        conn.close()

    for row_id, prev_hash, entry_hash, payload_json in rows:
        if prev_hash != expected_prev_hash:
            errors.append({
                "row_id": row_id,
                "reason": "prev_hash_mismatch",
                "expected_prev_hash": expected_prev_hash,
                "actual_prev_hash": prev_hash,
            })

        try:
            payload_obj = json.loads(payload_json)
        except (TypeError, json.JSONDecodeError) as exc:
            errors.append({
                "row_id": row_id,
                "reason": "invalid_payload_json",
                "detail": str(exc),
            })
            expected_prev_hash = entry_hash or ""
            continue

        recomputed_hash = compute_entry_hash(prev_hash, payload_obj)
        if not entry_hash or not hmac.compare_digest(recomputed_hash, entry_hash):
            errors.append({
                "row_id": row_id,
                "reason": "entry_hash_mismatch",
                "expected_entry_hash": recomputed_hash,
                "actual_entry_hash": entry_hash,
            })

        expected_prev_hash = entry_hash

    return (len(errors) == 0, errors)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify SHA-256 hash-chain integrity in a SQLite audit log."
    )
    parser.add_argument(
        "--db",
        default="agent_audit.db",
        help="Path to SQLite database file (default: agent_audit.db)",
    )
    parser.add_argument(
        "--table",
        default="audit_log",
        help="Audit table name (default: audit_log)",
    )
    args = parser.parse_args(argv)

    try:
        ok, errors = verify_audit_chain(args.db, args.table)
    except (sqlite3.Error, OSError, ValueError) as exc:
        print(f"FAIL: {args.db} ({args.table}) - {exc}")
        return 1

    if ok:
        print(f"PASS: {args.db} ({args.table}) chain intact")
        return 0

    print(f"FAIL: {args.db} ({args.table}) - {len(errors)} issue(s) found")
    for err in errors:
        print(f"  - row {err.get('row_id')}: {err.get('reason')}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
