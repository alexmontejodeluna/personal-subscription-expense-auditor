"""Personal finance money-leak auditor: recurring subscriptions, silent price hikes, zombies, duplicates & micro-spends."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
import numpy as np

from expense_auditor.categorizer import OVERLAP_GROUPS
from expense_auditor.schemas import (
    DuplicateChargeAlert,
    MonthlySummary,
    NormalizedTransaction,
    PersonalAuditReport,
    SubscriptionAudit,
)

EXCLUDED_FROM_SUBSCRIPTIONS = frozenset(
    {
        "Rent / Mortgage",
        "Electricity Bill",
        "Water Utility",
        "Mercadona",
        "Carrefour",
        "Lidl",
        "Local Supermarket",
        "Coffee & Bakery",
        "Food Delivery",
        "Restaurants & Bars",
        "Transport & Fuel",
        "Amazon",
        "Retail Shopping",
        "Monthly Salary",
        "Other Income",
    }
)


def audit_personal_finances(
    txs: list[NormalizedTransaction],
    raw_rows_read: int,
    import_duplicates_skipped: int,
    micro_threshold_eur: float = 12.0,
) -> tuple[PersonalAuditReport, dict[str, list[tuple[str, float]]]]:
    """Audit 12 months of normalized bank transactions for hidden leaks & savings health."""
    expenses = [t for t in txs if t.amount_eur < 0]
    incomes = [t for t in txs if t.amount_eur > 0]

    total_income = sum(t.amount_eur for t in incomes)
    total_expenses = sum(abs(t.amount_eur) for t in expenses)
    net_savings = total_income - total_expenses
    savings_rate = (net_savings / total_income * 100.0) if total_income > 0 else 0.0

    needs_total = sum(abs(t.amount_eur) for t in expenses if t.bucket_50_30_20 == "Needs")
    wants_total = sum(abs(t.amount_eur) for t in expenses if t.bucket_50_30_20 == "Wants")
    needs_pct = (needs_total / total_income * 100.0) if total_income > 0 else 0.0
    wants_pct = (wants_total / total_income * 100.0) if total_income > 0 else 0.0
    sav_pct = max(0.0, 100.0 - needs_pct - wants_pct)

    # Monthly breakdown
    m_inc: dict[str, float] = defaultdict(float)
    m_exp: dict[str, float] = defaultdict(float)
    for t in txs:
        if t.amount_eur > 0:
            m_inc[t.month] += t.amount_eur
        else:
            m_exp[t.month] += abs(t.amount_eur)

    months = sorted(set(m_inc.keys()) | set(m_exp.keys()))
    monthly: list[MonthlySummary] = []
    for m in months:
        inc, exp = m_inc[m], m_exp[m]
        net = inc - exp
        rate = (net / inc * 100.0) if inc > 0 else 0.0
        monthly.append(
            MonthlySummary(
                month=m,
                income_eur=round(inc, 2),
                expenses_eur=round(exp, 2),
                net_savings_eur=round(net, 2),
                savings_rate_pct=round(rate, 1),
            )
        )

    avg_monthly_exp = (total_expenses / max(1, len(months)))
    em_months = (net_savings / avg_monthly_exp) if avg_monthly_exp > 0 else 0.0

    # Category totals
    cat_tot: dict[str, float] = defaultdict(float)
    for t in expenses:
        cat_tot[t.category] += abs(t.amount_eur)
    category_totals = {k: round(v, 2) for k, v in sorted(cat_tot.items(), key=lambda kv: kv[1], reverse=True)}

    # 1. Detect Recurring Subscriptions & Silent Price Hikes
    by_merchant: dict[str, list[NormalizedTransaction]] = defaultdict(list)
    for t in expenses:
        by_merchant[t.merchant].append(t)

    sub_candidates: list[dict] = []
    hike_timelines: dict[str, list[tuple[str, float]]] = {}

    for merch, m_txs in sorted(by_merchant.items()):
        if merch in EXCLUDED_FROM_SUBSCRIPTIONS or len(m_txs) < 3:
            continue
        ordered = sorted(m_txs, key=lambda x: x.tx_date)
        dates = [datetime.strptime(x.tx_date, "%Y-%m-%d") for x in ordered]
        intervals = [(dates[i + 1] - dates[i]).days for i in range(len(dates) - 1)]
        avg_int = float(np.mean(intervals))
        std_int = float(np.std(intervals))
        # Regular monthly subscription cadence: 24..36 days average, low interval jitter
        if 24.0 <= avg_int <= 36.0 and std_int <= 5.0:
            prices = [abs(x.amount_eur) for x in ordered]
            init_p = prices[0]
            latest_p = prices[-1]
            hike_pct = ((latest_p - init_p) / init_p * 100.0) if init_p > 0 else 0.0
            is_hike = (latest_p - init_p) >= 0.50 and hike_pct >= 5.0
            ann_cost = latest_p * 12.0
            ann_extra = max(0.0, (latest_p - init_p) * 12.0) if is_hike else 0.0
            sub_candidates.append(
                {
                    "merchant": merch,
                    "category": ordered[0].category,
                    "charges_count": len(ordered),
                    "avg_interval_days": round(avg_int, 1),
                    "initial_price_eur": round(init_p, 2),
                    "latest_price_eur": round(latest_p, 2),
                    "price_hike_pct": round(hike_pct, 1),
                    "annualized_cost_eur": round(ann_cost, 2),
                    "annualized_hike_extra_eur": round(ann_extra, 2),
                    "is_price_hike": is_hike,
                    "overlap_group": OVERLAP_GROUPS.get(merch),
                }
            )
            if is_hike:
                hike_timelines[merch] = [(x.month, abs(x.amount_eur)) for x in ordered]

    # 2. Identify Overlapping Zombie Subscriptions (keep cheapest/primary per group, flag extras!)
    group_members: dict[str, list[dict]] = defaultdict(list)
    for sc in sub_candidates:
        if sc["overlap_group"]:
            group_members[sc["overlap_group"]].append(sc)

    zombie_merchants: set[str] = set()
    for grp, members in group_members.items():
        if len(members) > 1:
            # Keep the primary subscription (highest usage/most iconic or first) and mark redundant overlaps
            sorted_m = sorted(members, key=lambda x: x["annualized_cost_eur"], reverse=True)
            for extra in sorted_m[1:]:
                zombie_merchants.add(extra["merchant"])

    subscriptions = [
        SubscriptionAudit(
            **sc,
            is_overlapping_zombie=(sc["merchant"] in zombie_merchants),
        )
        for sc in sorted(sub_candidates, key=lambda x: x["annualized_cost_eur"], reverse=True)
    ]

    ann_subs_total = sum(s.annualized_cost_eur for s in subscriptions)
    hike_subs = [s for s in subscriptions if s.is_price_hike]
    ann_hike_drain = sum(s.annualized_hike_extra_eur for s in hike_subs)
    zombie_subs = [s for s in subscriptions if s.is_overlapping_zombie]
    ann_zombie_drain = sum(s.annualized_cost_eur for s in zombie_subs)

    # 3. Detect Accidental Same-Day Double Charges (same date + same merchant + same amount >= €15)
    same_day_buckets: dict[tuple[str, str, float], int] = defaultdict(int)
    for t in expenses:
        amt = abs(t.amount_eur)
        if amt >= 15.0:
            same_day_buckets[(t.tx_date, t.merchant, amt)] += 1

    duplicate_alerts: list[DuplicateChargeAlert] = []
    for (d, merch, amt), cnt in sorted(same_day_buckets.items()):
        if cnt > 1:
            duplicate_alerts.append(
                DuplicateChargeAlert(
                    tx_date=d,
                    merchant=merch,
                    amount_eur=amt,
                    occurrences=cnt,
                    extra_charged_eur=round(amt * (cnt - 1), 2),
                )
            )
    accidental_dupes_eur = sum(a.extra_charged_eur for a in duplicate_alerts)

    # 4. Micro-Expenses ('Gastos Hormiga': discretionary Wants < €12, excluding recurring subscriptions)
    sub_merchants = {s.merchant for s in subscriptions}
    micro_txs = [
        t for t in expenses
        if (abs(t.amount_eur) < micro_threshold_eur)
        and (t.bucket_50_30_20 == "Wants")
        and (t.merchant not in sub_merchants)
    ]
    micro_annual_eur = sum(abs(t.amount_eur) for t in micro_txs)

    # Total recoverable annual money leaks (Zombies + Price Hikes + Accidental Dupes + 50% avoidable micro-spends)
    recoverable_total = ann_zombie_drain + ann_hike_drain + accidental_dupes_eur + micro_annual_eur

    raw_distinct = len({t.raw_description for t in expenses})
    norm_distinct = len({t.merchant for t in expenses})

    report = PersonalAuditReport(
        raw_rows_read=raw_rows_read,
        unique_transactions=len(txs),
        import_duplicates_skipped=import_duplicates_skipped,
        total_income_eur=round(total_income, 2),
        total_expenses_eur=round(total_expenses, 2),
        total_net_savings_eur=round(net_savings, 2),
        annual_savings_rate_pct=round(savings_rate, 1),
        needs_pct_of_income=round(needs_pct, 1),
        wants_pct_of_income=round(wants_pct, 1),
        savings_pct_of_income=round(sav_pct, 1),
        emergency_fund_months_saved=round(em_months, 1),
        recurring_subscriptions_count=len(subscriptions),
        annual_subscriptions_eur=round(ann_subs_total, 2),
        silent_price_hikes_count=len(hike_subs),
        annual_price_hike_drain_eur=round(ann_hike_drain, 2),
        overlapping_zombies_count=len(zombie_subs),
        annual_zombie_drain_eur=round(ann_zombie_drain, 2),
        accidental_duplicates_eur=round(accidental_dupes_eur, 2),
        micro_expenses_count=len(micro_txs),
        micro_expenses_annual_eur=round(micro_annual_eur, 2),
        total_recoverable_leaks_eur=round(recoverable_total, 2),
        naive_raw_distinct_merchants=raw_distinct,
        normalized_distinct_merchants=norm_distinct,
        category_totals_eur=category_totals,
        subscriptions=subscriptions,
        duplicate_alerts=duplicate_alerts,
        monthly=monthly,
    )
    return report, hike_timelines
