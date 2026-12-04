"""Merchant description cleaner & household category classifier for Spanish/EU bank statements."""

from __future__ import annotations

import re

# (regex pattern, canonical merchant name, category, 50/30/20 bucket)
MERCHANT_RULES: list[tuple[str, str, str, str]] = [
    (r"nomina|nómina|salario|payroll|transferencia empresa", "Monthly Salary", "Income", "Income"),
    (r"alquiler|arrendamiento|hipoteca|inmobiliaria", "Rent / Mortgage", "Housing & Utilities", "Needs"),
    (r"iberdrola|endesa|naturgy|repsol luz|octopus energy|holaluz", "Electricity Bill", "Housing & Utilities", "Needs"),
    (r"canal isabel|aguas de|agua municipal", "Water Utility", "Housing & Utilities", "Needs"),
    (r"mercadona", "Mercadona", "Groceries", "Needs"),
    (r"carrefour", "Carrefour", "Groceries", "Needs"),
    (r"lidl", "Lidl", "Groceries", "Needs"),
    (r"aldi|alcampo|dia\s|eroski|consum|ahorramas", "Local Supermarket", "Groceries", "Needs"),
    (r"digi spain|movistar|vodafone|orange|pepephone|o2\s", "Digi / Fiber & Mobile", "Subscriptions & Telecom", "Needs"),
    (r"netflix", "Netflix", "Subscriptions & Telecom", "Wants"),
    (r"spotify", "Spotify", "Subscriptions & Telecom", "Wants"),
    (r"disney\s*\+|disneyplus", "Disney+", "Subscriptions & Telecom", "Wants"),
    (r"hbo|max\.com|prime video|filmin", "Max / Streaming", "Subscriptions & Telecom", "Wants"),
    (r"icloud|apple\.com/bill", "Apple iCloud+", "Subscriptions & Telecom", "Wants"),
    (r"google one|google\s*\*storage", "Google One Storage", "Subscriptions & Telecom", "Wants"),
    (r"basic[\-\s]?fit|mcfit|vivagym|altafit|gimnasio", "VivaGym", "Health & Gym", "Wants"),
    (r"farmacia|sanitas|adeslas|asisa", "Pharmacy & Health", "Health & Gym", "Needs"),
    (r"starbucks|cafeteria|café|panaderia|vending|maquina cafe|tim hortons|granier", "Coffee & Bakery", "Dining & Micro-Spends", "Wants"),
    (r"glovo|uber\s*eats|just\s*eat", "Food Delivery", "Dining & Micro-Spends", "Wants"),
    (r"restaurante|tapas|burger|pizza|bar\s", "Restaurants & Bars", "Dining & Micro-Spends", "Wants"),
    (r"metro madrid|emt\s|renfe|tmb|repsol|cepsa|bp\s|galp|uber\s*trip|cabify", "Transport & Fuel", "Transport", "Needs"),
    (r"amzn|amazon", "Amazon", "Shopping", "Wants"),
    (r"zara|inditex|decathlon|ikea|el corte ingles|fnac|mediamarkt", "Retail Shopping", "Shopping", "Wants"),
    (r"bizum", "Bizum Transfer", "Transfers & Misc", "Wants"),
]

# Overlapping subscription clusters (useful to flag redundant zombie subscriptions!)
OVERLAP_GROUPS: dict[str, str] = {
    "Netflix": "Video Streaming",
    "Disney+": "Video Streaming",
    "Max / Streaming": "Video Streaming",
    "Apple iCloud+": "Cloud Storage",
    "Google One Storage": "Cloud Storage",
}

NOISE_PREFIX_RE = re.compile(
    r"^(compra\s+tarj\.?|pago\s+movil|pago\s+tarjeta|recibo\s+domiciliado|recibo|paypal\s*\*|sq\s*\*|tpv\s+)\s*",
    flags=re.IGNORECASE,
)


def normalize_merchant_and_category(raw_desc: str, amount_eur: float) -> tuple[str, str, str]:
    """Return (canonical_merchant, category, bucket_50_30_20) for any raw bank description."""
    if amount_eur > 0:
        for pat, merch, cat, bucket in MERCHANT_RULES:
            if re.search(pat, raw_desc, flags=re.IGNORECASE):
                return merch, cat, "Income"
        return "Other Income", "Income", "Income"

    for pat, merch, cat, bucket in MERCHANT_RULES:
        if re.search(pat, raw_desc, flags=re.IGNORECASE):
            return merch, cat, bucket

    # Fallback clean-up: strip card prefixes, terminal IDs, and store numbers
    cleaned = NOISE_PREFIX_RE.sub("", raw_desc).strip()
    cleaned = re.sub(r"\*[A-Z0-9]+|\b\d{3,}\b", "", cleaned).strip(" -*_/")
    merchant = cleaned.title()[:32] if cleaned else "Unknown Merchant"
    return merchant, "Other", "Wants"
