"""CLI entrypoint for 100% local Spanish/EU bank CSV personal expense & subscription auditing."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from expense_auditor.auditor import audit_personal_finances
from expense_auditor.dataset import generate_spanish_bank_csv
from expense_auditor.parser import ingest_bank_csv
from expense_auditor.plotting import render_personal_audit_dashboard


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit your personal Spanish/EU bank CSV locally (100% offline).")
    parser.add_argument("--csv", type=Path, default=None, help="Path to your own bank CSV (uses realistic 12m sample if omitted).")
    parser.add_argument("--out-dir", type=Path, default=Path("outputs"), help="Directory for JSON/CSV/SQLite outputs.")
    parser.add_argument(
        "--chart",
        type=Path,
        default=Path("assets/expense_auditor_overview.png"),
        help="Path for the 4-panel executive PNG dashboard.",
    )
    args = parser.parse_args(argv)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = args.csv
    if csv_path is None:
        csv_path = args.out_dir / "sample_spanish_bank_statement.csv"
        generate_spanish_bank_csv(csv_path, seed=42)

    db_path = args.out_dir / "personal_ledger.db"
    if db_path.exists():
        db_path.unlink()
    txs, raw_cnt, skipped = ingest_bank_csv(csv_path, db_path=db_path)
    report, hike_timelines = audit_personal_finances(txs, raw_cnt, skipped)

    (args.out_dir / "personal_audit_report.json").write_text(json.dumps(report.model_dump(), indent=2), encoding="utf-8")

    if report.subscriptions:
        with (args.out_dir / "subscriptions_audit.csv").open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(report.subscriptions[0].model_dump().keys()))
            writer.writeheader()
            for s in report.subscriptions:
                writer.writerow(s.model_dump())

    with (args.out_dir / "monthly_summary.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(report.monthly[0].model_dump().keys()))
        writer.writeheader()
        for m in report.monthly:
            writer.writerow(m.model_dump())

    render_personal_audit_dashboard(report, hike_timelines, args.chart)

    print(
        f"Personal Expense Audit Complete | Read: {report.raw_rows_read} rows -> {report.unique_transactions} unique "
        f"({report.import_duplicates_skipped} re-export dupes skipped)"
    )
    print(
        f"  Merchants Cleaned: {report.naive_raw_distinct_merchants} raw strings -> {report.normalized_distinct_merchants} canonical merchants"
    )
    print(
        f"  Cashflow: Income EUR {report.total_income_eur:,.0f} | Expenses EUR {report.total_expenses_eur:,.0f} | "
        f"Net Saved EUR {report.total_net_savings_eur:,.0f} ({report.annual_savings_rate_pct:.1f}% savings rate, {report.emergency_fund_months_saved:.1f} mo runway)"
    )
    print(
        f"  50/30/20 Breakdown: Needs {report.needs_pct_of_income:.1f}% | Wants {report.wants_pct_of_income:.1f}% | Savings {report.savings_pct_of_income:.1f}%"
    )
    print(
        f"  Hidden Leaks Found: EUR {report.total_recoverable_leaks_eur:,.0f}/yr total -> "
        f"Micro-Spends (<€12): EUR {report.micro_expenses_annual_eur:,.0f} ({report.micro_expenses_count} swipes) | "
        f"Overlapping Zombies ({report.overlapping_zombies_count}): EUR {report.annual_zombie_drain_eur:,.0f} | "
        f"Silent Price Hikes ({report.silent_price_hikes_count}): +EUR {report.annual_price_hike_drain_eur:,.0f}/yr | "
        f"Double Charges: EUR {report.accidental_duplicates_eur:,.2f}"
    )
    print(f"Artifacts written to: {args.out_dir} and {args.chart}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
