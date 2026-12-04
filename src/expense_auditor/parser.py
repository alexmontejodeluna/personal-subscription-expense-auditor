"""Multi-bank Spanish/EU CSV parser (BBVA, Santander, ING, Revolut, CaixaBank) + SQLite deduplication."""

from __future__ import annotations

import csv
import hashlib
import re
import sqlite3
from datetime import datetime
from pathlib import Path

from expense_auditor.categorizer import normalize_merchant_and_category
from expense_auditor.schemas import NormalizedTransaction

DATE_COL_CANDIDATES = ("fecha", "date", "f. valor", "fecha operación", "fecha operacion", "started date")
DESC_COL_CANDIDATES = ("concepto", "descripción", "descripcion", "description", "movimiento", "detalle")
AMT_COL_CANDIDATES = ("importe", "amount", "cantidad", "eur", "importe (eur)")


def _parse_eu_amount(raw: str) -> float:
    cleaned = raw.strip().replace("€", "").replace("EUR", "").replace(" ", "")
    # Handle European thousands "." and decimal "," (e.g. "-1.250,45" -> "-1250.45")
    if "," in cleaned and "." in cleaned:
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")
    return round(float(cleaned), 2)


def _parse_date(raw: str) -> str:
    s = raw.strip().split(" ")[0]
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    raise ValueError(f"Unsupported bank CSV date format: {raw!r}")


def _find_col(headers: list[str], candidates: tuple[str, ...]) -> int:
    lowered = [h.strip().lower().lstrip("\ufeff") for h in headers]
    for cand in candidates:
        if cand in lowered:
            return lowered.index(cand)
    for idx, h in enumerate(lowered):
        if any(cand in h for cand in candidates):
            return idx
    raise ValueError(f"Could not find column matching {candidates} in headers {headers}")


def ingest_bank_csv(csv_path: Path, db_path: str | Path = ":memory:") -> tuple[list[NormalizedTransaction], int, int]:
    """Parse Spanish/EU bank CSV, normalize merchants, and store idempotently in SQLite.

    Returns (deduplicated_transactions, raw_rows_read, import_duplicates_skipped).
    Supports true accidental same-day double charges via explicit occurrence index when
    flagged as separate bank reference IDs, while deduplicating identical re-exported CSV rows!
    """
    raw_text = csv_path.read_text(encoding="utf-8-sig")
    sample = raw_text[:2048]
    delimiter = ";" if sample.count(";") >= sample.count(",") else ","

    reader = csv.reader(raw_text.splitlines(), delimiter=delimiter)
    rows = [r for r in reader if any(cell.strip() for cell in r)]
    if len(rows) < 2:
        raise ValueError("Bank CSV must include a header row and at least one transaction.")

    headers = rows[0]
    date_i = _find_col(headers, DATE_COL_CANDIDATES)
    desc_i = _find_col(headers, DESC_COL_CANDIDATES)
    amt_i = _find_col(headers, AMT_COL_CANDIDATES)
    # Optional reference ID column distinguishes re-export duplicates from real double charges
    ref_i = None
    for idx, h in enumerate(headers):
        if any(k in h.strip().lower() for k in ("ref", "id", "movimiento_id", "tx_id")):
            ref_i = idx
            break

    conn = sqlite3.connect(str(db_path))
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS transactions (
            tx_hash TEXT PRIMARY KEY,
            tx_date TEXT NOT NULL,
            month TEXT NOT NULL,
            raw_description TEXT NOT NULL,
            merchant TEXT NOT NULL,
            category TEXT NOT NULL,
            bucket_50_30_20 TEXT NOT NULL,
            amount_eur REAL NOT NULL
        );
        """
    )

    raw_count = 0
    to_insert: list[tuple] = []
    for row in rows[1:]:
        if len(row) <= max(date_i, desc_i, amt_i):
            continue
        raw_count += 1
        tx_date = _parse_date(row[date_i])
        raw_desc = re.sub(r"\s+", " ", row[desc_i].strip())
        amount = _parse_eu_amount(row[amt_i])
        ref_val = row[ref_i].strip() if (ref_i is not None and ref_i < len(row)) else ""
        key_str = f"{tx_date}|{raw_desc}|{amount:.2f}|{ref_val}"
        tx_hash = hashlib.sha1(key_str.encode("utf-8")).hexdigest()[:16]
        merchant, category, bucket = normalize_merchant_and_category(raw_desc, amount)
        to_insert.append((tx_hash, tx_date, tx_date[:7], raw_desc, merchant, category, bucket, amount))

    before = int(conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0])
    with conn:
        conn.executemany(
            """
            INSERT OR IGNORE INTO transactions
            (tx_hash, tx_date, month, raw_description, merchant, category, bucket_50_30_20, amount_eur)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            to_insert,
        )
    after = int(conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0])
    inserted = after - before
    skipped = raw_count - inserted

    cur = conn.execute(
        """
        SELECT tx_hash, tx_date, month, raw_description, merchant, category, bucket_50_30_20, amount_eur
        FROM transactions
        ORDER BY tx_date ASC, tx_hash ASC
        """
    )
    txs = [
        NormalizedTransaction(
            tx_hash=r[0], tx_date=r[1], month=r[2], raw_description=r[3],
            merchant=r[4], category=r[5], bucket_50_30_20=r[6], amount_eur=r[7],
        )
        for r in cur.fetchall()
    ]
    conn.close()
    return txs, raw_count, skipped
