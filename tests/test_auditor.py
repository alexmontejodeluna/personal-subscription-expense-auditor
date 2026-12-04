"""Automated pytest suite verifying Spanish CSV parsing, SQLite idempotency, leak detection & CLI."""

from __future__ import annotations

from pathlib import Path

from expense_auditor.auditor import audit_personal_finances
from expense_auditor.cli import main as cli_main
from expense_auditor.dataset import generate_spanish_bank_csv
from expense_auditor.parser import ingest_bank_csv


def test_spanish_csv_parsing_and_idempotent_dedup(tmp_path: Path) -> None:
    csv_path = generate_spanish_bank_csv(tmp_path / "bank.csv", seed=42)
    db_path = tmp_path / "test.db"

    txs1, raw1, skip1 = ingest_bank_csv(csv_path, db_path=db_path)
    assert skip1 == 12  # 12 re-export overlap duplicates stripped automatically!
    assert len(txs1) == raw1 - 12

    # Re-importing the exact same CSV again inserts 0 new rows (100% idempotent)
    txs2, raw2, skip2 = ingest_bank_csv(csv_path, db_path=db_path)
    assert len(txs2) == len(txs1)
    assert skip2 == raw2


def test_auditor_catches_price_hikes_zombies_duplicates_and_micro_spends(tmp_path: Path) -> None:
    csv_path = generate_spanish_bank_csv(tmp_path / "bank.csv", seed=42)
    txs, raw_cnt, skip_cnt = ingest_bank_csv(csv_path)
    report, hikes = audit_personal_finances(txs, raw_cnt, skip_cnt)

    # Massive merchant normalization cleanup
    assert report.naive_raw_distinct_merchants > 250
    assert report.normalized_distinct_merchants < 30

    # All 3 silent price hikes caught (Netflix, Digi, VivaGym)
    assert report.silent_price_hikes_count == 3
    assert set(hikes.keys()) == {"Netflix", "Digi / Fiber & Mobile", "VivaGym"}

    # Overlapping zombie subscriptions (2 extra streaming + 1 extra cloud = 3)
    assert report.overlapping_zombies_count == 3
    assert report.annual_zombie_drain_eur > 200.0

    # Accidental same-day double charge caught (Amazon €49.90)
    assert len(report.duplicate_alerts) == 1
    assert report.accidental_duplicates_eur == 49.90

    # Micro-spends ('gastos hormiga' < €12) quantified accurately
    assert report.micro_expenses_count > 200
    assert report.micro_expenses_annual_eur > 1_200.0


def test_cli_end_to_end(tmp_path: Path) -> None:
    out_dir = tmp_path / "outputs"
    chart_path = tmp_path / "personal.png"
    code = cli_main(["--out-dir", str(out_dir), "--chart", str(chart_path)])
    assert code == 0
    assert (out_dir / "personal_audit_report.json").exists()
    assert (out_dir / "subscriptions_audit.csv").exists()
    assert (out_dir / "monthly_summary.csv").exists()
    assert (out_dir / "personal_ledger.db").exists()
    assert chart_path.exists() and chart_path.stat().st_size > 20_000
