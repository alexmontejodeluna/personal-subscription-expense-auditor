# Personal Bank CSV Expense & Subscription Auditor (`personal-subscription-expense-auditor`)

> **Problem:** Downloading your bank statement CSV (BBVA, Santander, ING, Revolut, CaixaBank…) gives you hundreds of messy card strings (`COMPRA TARJ. AMZN MKTP ES*8842X`, `PAYPAL *SPOTIFY 98213`) that hide **micro-spends (*gastos hormiga*)**, **overlapping zombie subscriptions**, **silent mid-year price hikes**, and **accidental double charges**—and nobody wants to hand over their bank password to a cloud app.

![Personal Bank CSV Expense Auditor Dashboard](assets/expense_auditor_overview.png)

## What It Does (100% Offline, Privacy-First Python + SQLite)

Run it directly on your own exported Spanish/EU bank CSV (`--csv my_bank_export.csv`) or on the built-in 12-month realistic Spanish household demo (`574` messy rows, `;` delimiter, `DD/MM/YYYY`, European `,` decimals):

| Audit Finding (12-Month Demo Statement) | Result |
| :--- | :---: |
| **Messy Bank Strings Cleaned** | `481` raw descriptions → **`19`** canonical merchants |
| **SQLite Idempotent Re-Import Deduplication** | `574` raw rows → `562` unique (`12` overlapping re-export dupes skipped) |
| **Micro-Spends (*Gastos Hormiga* `< €12`)** | **€1,730 / yr** across `264` discretionary card swipes |
| **Overlapping Zombie Subscriptions (`3`)** | **€264 / yr** (3 concurrent streaming + 2 cloud storage plans) |
| **Silent Mid-Year Price Hikes (`3`)** | **+€156 / yr** (`Netflix +23.1%`, `Digi +16.7%`, `VivaGym +12.5%`) |
| **Accidental Same-Day Double Charges (`1`)** | **€49.90** (`Amazon` billed twice on `2025-08-16`) |
| **Total Flagged Leaks & Micro-Spends** | **€2,199 / yr** |
| **50/30/20 Health & Savings Runway** | `51.7%` Needs / `17.4%` Wants / `30.9%` Savings (`5.4 mo` runway) |

## Quickstart (Use With Your Own Bank CSV!)

```bash
python -m venv .venv
# Linux / macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1

pip install -e ".[dev]"

# 1) Run with the built-in 12-month Spanish bank demo:
python -m expense_auditor.cli --out-dir outputs --chart assets/expense_auditor_overview.png

# 2) Or audit YOUR OWN exported bank CSV 100% locally (never leaves your PC):
python -m expense_auditor.cli --csv path/to/your_bank_export.csv --out-dir my_audit --chart my_audit/dashboard.png

# 3) Run automated pytest suite:
python -m pytest -v
```

## Exported Local Artifacts

- `outputs/personal_audit_report.json` — Full Pydantic v2 cashflow & money-leak report
- `outputs/subscriptions_audit.csv` — Every detected recurring subscription, cadence, price-hike %, and zombie overlap flag
- `outputs/monthly_summary.csv` — Month-by-month income, expenses, net savings, and savings rate
- `outputs/personal_ledger.db` — Local idempotent SQLite ledger (safe to re-import overlapping monthly exports!)
- `assets/expense_auditor_overview.png` — 4-panel executive personal finance dashboard

## Author

**Alejandro Montejo de Luna** — MIT License (`LICENSE`).
