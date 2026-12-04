"""Pydantic v2 contracts for personal bank CSV ingestion, subscriptions, and money-leak auditing."""

from __future__ import annotations

from pydantic import BaseModel


class NormalizedTransaction(BaseModel):
    tx_hash: str
    tx_date: str  # YYYY-MM-DD
    month: str    # YYYY-MM
    raw_description: str
    merchant: str
    category: str
    bucket_50_30_20: str  # Needs | Wants | Income
    amount_eur: float     # Negative = expense, Positive = income


class SubscriptionAudit(BaseModel):
    merchant: str
    category: str
    charges_count: int
    avg_interval_days: float
    initial_price_eur: float
    latest_price_eur: float
    price_hike_pct: float
    annualized_cost_eur: float
    annualized_hike_extra_eur: float
    is_price_hike: bool
    is_overlapping_zombie: bool
    overlap_group: str | None


class DuplicateChargeAlert(BaseModel):
    tx_date: str
    merchant: str
    amount_eur: float
    occurrences: int
    extra_charged_eur: float


class MonthlySummary(BaseModel):
    month: str
    income_eur: float
    expenses_eur: float
    net_savings_eur: float
    savings_rate_pct: float


class PersonalAuditReport(BaseModel):
    raw_rows_read: int
    unique_transactions: int
    import_duplicates_skipped: int
    total_income_eur: float
    total_expenses_eur: float
    total_net_savings_eur: float
    annual_savings_rate_pct: float
    needs_pct_of_income: float
    wants_pct_of_income: float
    savings_pct_of_income: float
    emergency_fund_months_saved: float
    recurring_subscriptions_count: int
    annual_subscriptions_eur: float
    silent_price_hikes_count: int
    annual_price_hike_drain_eur: float
    overlapping_zombies_count: int
    annual_zombie_drain_eur: float
    accidental_duplicates_eur: float
    micro_expenses_count: int
    micro_expenses_annual_eur: float
    total_recoverable_leaks_eur: float
    naive_raw_distinct_merchants: int
    normalized_distinct_merchants: int
    category_totals_eur: dict[str, float]
    subscriptions: list[SubscriptionAudit]
    duplicate_alerts: list[DuplicateChargeAlert]
    monthly: list[MonthlySummary]
