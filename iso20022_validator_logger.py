#!/usr/bin/env python3
"""
Octopus 2.0 - ISO 20022 XML Validator, Cryptographic Hasher & SQLite Logger
Compatible with Termux (Android) using Python standard libraries only (zero external dependencies).
Entity: JS innovation8390-1 inc (Jujita Fermin Stairs)
"""

import hashlib
import os
import sqlite3
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

DB_PATH = "octopus_audit.db"


def init_db(db_path: str = DB_PATH) -> None:
    """Initializes the SQLite audit database with the iso20022_ledger table."""
    with sqlite3.connect(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS iso20022_ledger (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                logged_at_utc TEXT NOT NULL,
                message_type TEXT NOT NULL,
                message_id TEXT NOT NULL,
                creation_datetime TEXT,
                end_to_end_id TEXT,
                amount REAL,
                currency TEXT,
                status_code TEXT,
                entity_name TEXT,
                provenance_anchor TEXT DEFAULT 'ROOT-CREATOR-01',
                sha256_hash TEXT UNIQUE NOT NULL,
                raw_xml TEXT NOT NULL
            )
        """)
        conn.commit()


def strip_ns(tag: str) -> str:
    """Strips XML namespace URI from an element tag."""
    return tag.split("}", 1)[-1] if "}" in tag else tag


def find_first_text(root: ET.Element, target_tag: str) -> str | None:
    """Finds the text of the first matching local tag name anywhere in the XML tree."""
    for elem in root.iter():
        if strip_ns(elem.tag) == target_tag and elem.text:
            return elem.text.strip()
    return None


def parse_and_validate_iso20022(xml_content: str) -> list[dict]:
    """
    Validates well-formed XML structure and ISO 20022 root namespace/fields.
    Returns a list of extracted transaction/entry records ready for ledger insertion.
    """
    try:
        root = ET.fromstring(xml_content.strip())
    except ET.ParseError as exc:
        raise ValueError(f"Malformed XML payload: {exc}") from exc

    if strip_ns(root.tag) != "Document":
        raise ValueError(f"Invalid ISO 20022 root element: expected 'Document', got '{strip_ns(root.tag)}'")

    namespace = root.tag[1:].split("}", 1)[0] if root.tag.startswith("{") else ""
    if "urn:iso:std:iso:20022:tech:xsd:" not in namespace:
        raise ValueError(f"Invalid or missing ISO 20022 namespace: '{namespace}'")

    msg_type = namespace.replace("urn:iso:std:iso:20022:tech:xsd:", "")
    msg_id = find_first_text(root, "MsgId")
    cre_dt_tm = find_first_text(root, "CreDtTm")

    if not msg_id:
        raise ValueError("Missing required ISO 20022 field: GrpHdr/MsgId")

    records = []

    if msg_type.startswith("pacs.002"):
        tx_nodes = [el for el in root.iter() if strip_ns(el.tag) == "TxInfAndSts"]
        if not tx_nodes:
            raise ValueError("pacs.002 payload contains no TxInfAndSts transaction blocks.")

        for tx in tx_nodes:
            e2e_id = find_first_text(tx, "OrgnlEndToEndId") or "N/A"
            tx_sts = find_first_text(tx, "TxSts") or "UNKNOWN"
            entity = find_first_text(tx, "Nm") or "JS innovation8390-1 inc"
            amt_elem = next((el for el in tx.iter() if strip_ns(el.tag) == "InstdAmt"), None)
            amount = float(amt_elem.text.strip()) if (amt_elem is not None and amt_elem.text) else 0.0
            currency = amt_elem.attrib.get("Ccy", "CAD") if amt_elem is not None else "CAD"

            records.append({
                "message_type": msg_type,
                "message_id": msg_id,
                "creation_datetime": cre_dt_tm,
                "end_to_end_id": e2e_id,
                "amount": amount,
                "currency": currency,
                "status_code": tx_sts,
                "entity_name": entity,
            })

    elif msg_type.startswith("camt.054"):
        ntry_nodes = [el for el in root.iter() if strip_ns(el.tag) == "Ntry"]
        if not ntry_nodes:
            raise ValueError("camt.054 payload contains no Ntry notification entries.")

        owner_name = find_first_text(root, "Nm") or "JS innovation8390-1 inc"
        for ntry in ntry_nodes:
            e2e_id = find_first_text(ntry, "EndToEndId") or find_first_text(ntry, "NtryRef") or "N/A"
            sts_code = find_first_text(ntry, "Cd") or "BOOK"
            amt_elem = next((el for el in ntry.iter() if strip_ns(el.tag) == "Amt"), None)
            amount = float(amt_elem.text.strip()) if (amt_elem is not None and amt_elem.text) else 0.0
            currency = amt_elem.attrib.get("Ccy", "CAD") if amt_elem is not None else "CAD"

            records.append({
                "message_type": msg_type,
                "message_id": msg_id,
                "creation_datetime": cre_dt_tm,
                "end_to_end_id": e2e_id,
                "amount": amount,
                "currency": currency,
                "status_code": sts_code,
                "entity_name": owner_name,
            })

    else:
        records.append({
            "message_type": msg_type,
            "message_id": msg_id,
            "creation_datetime": cre_dt_tm,
            "end_to_end_id": find_first_text(root, "EndToEndId") or "N/A",
            "amount": 0.0,
            "currency": "CAD",
            "status_code": "VALIDATED",
            "entity_name": find_first_text(root, "Nm") or "JS innovation8390-1 inc",
        })

    return records


def compute_sha256(xml_content: str) -> str:
    """Computes the deterministic SHA-256 hex digest of the normalized XML payload."""
    normalized = xml_content.strip().encode("utf-8")
    return hashlib.sha256(normalized).hexdigest()


def ingest_xml_payload(xml_content: str, db_path: str = DB_PATH) -> None:
    """Validates an ISO 20022 XML string, hashes it, and anchors it into SQLite."""
    init_db(db_path)
    records = parse_and_validate_iso20022(xml_content)
    payload_hash = compute_sha256(xml_content)
    now_utc = datetime.now(timezone.utc).isoformat()

    with sqlite3.connect(db_path) as conn:
        cursor = conn.cursor()
        for idx, rec in enumerate(records):
            entry_hash = (
                payload_hash
                if len(records) == 1
                else hashlib.sha256(f"{payload_hash}:{idx}:{rec['end_to_end_id']}".encode("utf-8")).hexdigest()
            )
            try:
                cursor.execute("""
                    INSERT INTO iso20022_ledger (
                        logged_at_utc, message_type, message_id, creation_datetime,
                        end_to_end_id, amount, currency, status_code, entity_name,
                        sha256_hash, raw_xml
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    now_utc,
                    rec["message_type"],
                    rec["message_id"],
                    rec["creation_datetime"],
                    rec["end_to_end_id"],
                    rec["amount"],
                    rec["currency"],
                    rec["status_code"],
                    rec["entity_name"],
                    entry_hash,
                    xml_content.strip(),
                ))
                print(f"[OK] Logged {rec['message_type']} | {rec['end_to_end_id']} | "
                      f"{rec['amount']:,.2f} {rec['currency']} ({rec['status_code']}) -> SHA256: {entry_hash[:16]}...")
            except sqlite3.IntegrityError:
                print(f"[SKIP] Duplicate entry already anchored in ledger: {entry_hash[:16]}...")
        conn.commit()


SAMPLE_PACS002 = """<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.002.001.14">
  <FIToFIPmtStsRpt>
    <GrpHdr>
      <MsgId>OCT20-PACS002-20261203-001</MsgId>
      <CreDtTm>2026-12-03T11:23:00-06:00</CreDtTm>
    </GrpHdr>
    <OrgnlGrpInfAndSts>
      <OrgnlMsgId>OCT20-TREASURY-BATCH-20261029</OrgnlMsgId>
      <OrgnlMsgNmId>pacs.008.001.11</OrgnlMsgNmId>
      <GrpSts>PART</GrpSts>
    </OrgnlGrpInfAndSts>
    <TxInfAndSts>
      <StsId>STS-BLK-005</StsId>
      <OrgnlEndToEndId>BLK-005-ROOT-CREATOR-01</OrgnlEndToEndId>
      <OrgnlTxId>OCT-2.0-TREASURY-375K</OrgnlTxId>
      <TxSts>ACSC</TxSts>
      <StsRsnInf>
        <AddtlInf>Sovereignty Treasury Settlement - Reconciled in local Octopus 2.0 ledger</AddtlInf>
      </StsRsnInf>
      <OrgnlTxRef>
        <Amt>
          <InstdAmt Ccy="CAD">375000.00</InstdAmt>
        </Amt>
        <Cdtr>
          <Pty>
            <Nm>JS innovation8390-1 inc</Nm>
          </Pty>
        </Cdtr>
      </OrgnlTxRef>
    </TxInfAndSts>
    <TxInfAndSts>
      <StsId>STS-BLK-004</StsId>
      <OrgnlEndToEndId>BLK-004-ROOT-CREATOR-01</OrgnlEndToEndId>
      <OrgnlTxId>OCT-2.0-TREASURY-10K</OrgnlTxId>
      <TxSts>ACSP</TxSts>
      <StsRsnInf>
        <AddtlInf>Treasury Deposit - Anchored in audit_ledger_export</AddtlInf>
      </StsRsnInf>
      <OrgnlTxRef>
        <Amt>
          <InstdAmt Ccy="CAD">10000.00</InstdAmt>
        </Amt>
        <Cdtr>
          <Pty>
            <Nm>JS innovation8390-1 inc</Nm>
          </Pty>
        </Cdtr>
      </OrgnlTxRef>
    </TxInfAndSts>
  </FIToFIPmtStsRpt>
</Document>"""

SAMPLE_CAMT054 = """<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.054.001.11">
  <BkToCstmrDbtCdtNtfctn>
    <GrpHdr>
      <MsgId>OCT20-CAMT054-20261203-BLK005</MsgId>
      <CreDtTm>2026-12-03T11:23:00-06:00</CreDtTm>
    </GrpHdr>
    <Ntfctn>
      <Id>NTF-BLK-005</Id>
      <Acct>
        <Id>
          <Othr>
            <Id>SOVEREIGNTY-TREASURY-SETTLEMENT</Id>
          </Othr>
        </Id>
        <Ccy>CAD</Ccy>
        <Ownr>
          <Nm>JS innovation8390-1 inc</Nm>
        </Ownr>
      </Acct>
      <Ntry>
        <NtryRef>BLK-005</NtryRef>
        <Amt Ccy="CAD">375000.00</Amt>
        <CdtDbtInd>CRDT</CdtDbtInd>
        <Sts>
          <Cd>BOOK</Cd>
        </Sts>
        <BookgDt>
          <Dt>2026-10-29</Dt>
        </BookgDt>
        <NtryDtls>
          <TxDtls>
            <Refs>
              <EndToEndId>ROOT-CREATOR-01</EndToEndId>
            </Refs>
            <RmtInf>
              <Ustrd>Octopus 2.0 Sovereignty Treasury Settlement - BLK-005 (JS innovation8390-1 inc)</Ustrd>
            </RmtInf>
          </TxDtls>
        </NtryDtls>
      </Ntry>
    </Ntfctn>
  </BkToCstmrDbtCdtNtfctn>
</Document>"""


if __name__ == "__main__":
    print("=== Octopus 2.0 ISO 20022 Validator & SQLite Anchor ===")
    if len(sys.argv) > 1:
        for file_path in sys.argv[1:]:
            if not os.path.isfile(file_path):
                print(f"[ERROR] File not found: {file_path}")
                continue
            print(f"Processing file: {file_path}")
            with open(file_path, "r", encoding="utf-8") as f:
                ingest_xml_payload(f.read())
    else:
        print("No XML file arguments passed. Running built-in BLK-005 / BLK-004 verification...")
        ingest_xml_payload(SAMPLE_PACS002)
        ingest_xml_payload(SAMPLE_CAMT054)

    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT id, message_type, end_to_end_id, amount, currency, status_code, sha256_hash FROM iso20022_ledger"
        ).fetchall()
        print(f"\nTotal Anchored Records in {DB_PATH}: {len(rows)}")
        for r in rows:
            print(f"  #{r[0]} | {r[1]} | {r[2]} | {r[3]:,.2f} {r[4]} | {r[5]} | {r[6]}")
