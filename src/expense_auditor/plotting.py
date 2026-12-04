"""4-panel executive Personal Finance & Subscription Leak Dashboard."""

from __future__ import annotations

from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from expense_auditor.schemas import PersonalAuditReport


def render_personal_audit_dashboard(
    report: PersonalAuditReport,
    hike_timelines: dict[str, list[tuple[str, float]]],
    output_path: Path,
) -> Path:
    """Render a crisp 2x2 everyday Personal Finance Audit dashboard."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "axes.edgecolor": "#334155",
            "axes.linewidth": 0.9,
            "grid.color": "#CBD5E1",
            "grid.linestyle": "--",
            "grid.alpha": 0.6,
        }
    )

    fig, axes = plt.subplots(2, 2, figsize=(15.5, 9.6), dpi=160)
    fig.patch.set_facecolor("#F8FAFC")

    fig.suptitle(
        "Personal Bank CSV Expense Auditor: Exposing Micro-Spends, Zombie Plans & Silent Price Hikes",
        fontsize=14.8,
        fontweight="bold",
        color="#0F172A",
        y=0.975,
    )
    fig.text(
        0.5,
        0.935,
        (
            f"12-Month Local SQLite Audit ({report.unique_transactions} Txs, {report.naive_raw_distinct_merchants} → {report.normalized_distinct_merchants} Clean Merchants)  |  "
            f"Savings Rate: {report.annual_savings_rate_pct:.1f}%  |  "
            f"Hidden Leaks & Micro-Spends: €{report.total_recoverable_leaks_eur:,.0f}/yr "
            f"({report.silent_price_hikes_count} Price Hikes, {report.overlapping_zombies_count} Zombies)"
        ),
        ha="center",
        fontsize=10.1,
        color="#334155",
        fontweight="bold",
    )

    # --- Panel 1: Monthly Income vs Expenses & Savings Rate ---
    ax1 = axes[0, 0]
    ax1.set_facecolor("#FFFFFF")
    m_lbls = [m.month[-2:] for m in report.monthly]
    incomes = [m.income_eur for m in report.monthly]
    exps = [m.expenses_eur for m in report.monthly]
    x1 = np.arange(len(m_lbls))
    w1 = 0.38

    ax1.bar(x1 - w1 / 2, incomes, w1, color="#059669", edgecolor="#1E293B", linewidth=0.5, label="Monthly Income (€)")
    ax1.bar(x1 + w1 / 2, exps, w1, color="#DC2626", edgecolor="#1E293B", linewidth=0.5, label="Monthly Expenses (€)")
    ax1.set_xticks(x1)
    ax1.set_xticklabels([f"M{m}" for m in m_lbls], fontsize=8.4, fontweight="bold")
    ax1.set_ylim(0, max(incomes) * 1.25)
    ax1.set_ylabel("Amount (€ / Month)", fontsize=9.3, color="#334155")
    ax1.set_title(f"1. Monthly Cashflow (50/30/20 Actual: {report.needs_pct_of_income:.0f}% / {report.wants_pct_of_income:.0f}% / {report.savings_pct_of_income:.0f}%)", fontsize=11.0, fontweight="bold", color="#0F172A", pad=8)
    ax1.grid(True, axis="y")
    ax1.legend(loc="upper left", fontsize=8.0, frameon=True, facecolor="#FFFFFF", framealpha=0.95)

    # --- Panel 2: Hidden Money Leaks Found (€ / Year) ---
    ax2 = axes[0, 1]
    ax2.set_facecolor("#FFFFFF")
    leak_labels = [
        f"Micro-Spends (<€12)\n({report.micro_expenses_count} swipes)",
        f"Overlapping Zombies\n({report.overlapping_zombies_count} redundant plans)",
        f"Silent Price Hikes\n({report.silent_price_hikes_count} crept up)",
        f"Accidental Doubles\n({len(report.duplicate_alerts)} double swipe)",
    ]
    leak_vals = [
        report.micro_expenses_annual_eur,
        report.annual_zombie_drain_eur,
        report.annual_price_hike_drain_eur,
        report.accidental_duplicates_eur,
    ]
    leak_cols = ["#F59E0B", "#DC2626", "#7C3AED", "#0284C7"]
    bars2 = ax2.bar(leak_labels, leak_vals, color=leak_cols, width=0.54, edgecolor="#1E293B", linewidth=0.7)
    ax2.set_ylim(0, max(leak_vals) * 1.26)
    ax2.set_ylabel("Annualized Cost (€ / Year)", fontsize=9.3, color="#334155")
    ax2.set_title(f"2. Hidden Money Leaks Flagged (€{report.total_recoverable_leaks_eur:,.0f}/yr Total)", fontsize=11.3, fontweight="bold", color="#0F172A", pad=8)
    ax2.grid(True, axis="y")
    ax2.tick_params(axis="x", labelsize=8.3)
    for bar, val in zip(bars2, leak_vals):
        ax2.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + max(leak_vals) * 0.025, f"€{val:,.0f}/yr", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color="#0F172A")

    # --- Panel 3: Annual Spending by Category (€) ---
    ax3 = axes[1, 0]
    ax3.set_facecolor("#FFFFFF")
    cats_sorted = list(reversed(list(report.category_totals_eur.items())))
    c_names = [k for k, _ in cats_sorted]
    c_vals = [v for _, v in cats_sorted]
    c_cols = ["#0284C7" if v >= 3000 else ("#F59E0B" if v >= 1500 else "#64748B") for v in c_vals]

    bars3 = ax3.barh(c_names, c_vals, color=c_cols, height=0.56, edgecolor="#1E293B", linewidth=0.7)
    ax3.set_xlim(0, max(c_vals) * 1.30)
    ax3.set_xlabel("Annual Spending (€)", fontsize=9.3, color="#334155")
    ax3.set_title("3. Annual Household Spending Breakdown by Category", fontsize=11.3, fontweight="bold", color="#0F172A", pad=8)
    ax3.grid(True, axis="x")
    for bar, val in zip(bars3, c_vals):
        pct = val / max(1.0, report.total_expenses_eur) * 100.0
        ax3.text(bar.get_width() + max(c_vals) * 0.02, bar.get_y() + bar.get_height() / 2, f"€{val:,.0f} ({pct:.1f}%)", va="center", ha="left", fontsize=8.2, fontweight="bold", color="#0F172A")

    # --- Panel 4: Silent Subscription Price-Creep Timeline ---
    ax4 = axes[1, 1]
    ax4.set_facecolor("#FFFFFF")
    line_cols = ["#DC2626", "#7C3AED", "#EA580C", "#0284C7"]
    for idx, (merch, pts) in enumerate(sorted(hike_timelines.items())):
        ms = [int(m[-2:]) for m, _ in pts]
        ps = [p for _, p in pts]
        hike_pct = (ps[-1] - ps[0]) / ps[0] * 100.0
        ax4.step(ms, ps, where="post", linewidth=2.3, marker="o", markersize=5.0, color=line_cols[idx % len(line_cols)], label=f"{merch}: €{ps[0]:.2f} → €{ps[-1]:.2f} (+{hike_pct:.1f}%)")
    ax4.set_xlim(1, 12.5)
    ax4.set_xticks(range(1, 13))
    ax4.set_xticklabels([f"M{m:02d}" for m in range(1, 13)], fontsize=8.3)
    ax4.set_ylim(0, max((p for pts in hike_timelines.values() for _, p in pts), default=50.0) * 1.28)
    ax4.set_xlabel("Month of Year", fontsize=9.3, color="#334155")
    ax4.set_ylabel("Monthly Billed Charge (€)", fontsize=9.3, color="#334155")
    ax4.set_title("4. Silent Subscription Price Hikes Caught Automatically", fontsize=11.3, fontweight="bold", color="#0F172A", pad=8)
    ax4.grid(True)
    ax4.legend(loc="upper left", fontsize=8.0, frameon=True, facecolor="#FFFFFF", framealpha=0.95)

    plt.tight_layout(rect=[0.01, 0.01, 0.99, 0.91])
    fig.savefig(output_path, dpi=160, facecolor=fig.get_facecolor())
    plt.close(fig)
    return output_path
