"""Deterministic 12-month Spanish household bank statement CSV generator (authentic messy format)."""

from __future__ import annotations

import csv
from datetime import date, timedelta
from pathlib import Path
import numpy as np


def generate_spanish_bank_csv(output_csv: Path, seed: int = 42) -> Path:
    """Write a realistic 12-month Spanish bank CSV (semicolon + DD/MM/YYYY + comma decimals).

    Includes realistic real-life traps:
    - Noisy card prefixes & store IDs (e.g. COMPRA TARJ. MERCADONA 0412, PAYPAL *SPOTIFY 9821)
    - 12 re-export overlap duplicate rows (tests idempotent SQLite ingestion)
    - 3 silent subscription price hikes mid-year (Netflix €12.99->€15.99, Digi €30->€35, VivaGym €39.90->€44.90)
    - Overlapping zombie subscriptions (3 video streaming services + 2 cloud storage plans concurrently!)
    - 1 accidental double card charge (same merchant, same day, distinct bank ref ID)
    - Frequent daily micro-expenses ('gastos hormiga' < €12: coffee, bakery, vending, delivery fees)
    """
    rng = np.random.default_rng(seed)
    rows: list[tuple[str, str, str, str]] = []  # (tx_id, Fecha, Concepto, Importe)
    tx_num = 1

    def _add(d: date, desc: str, amt: float) -> None:
        nonlocal tx_num
        amt_eu = f"{amt:.2f}".replace(".", ",") + " €"
        rows.append((f"MOV-{tx_num:05d}", d.strftime("%d/%m/%Y"), desc, amt_eu))
        tx_num += 1

    year = 2025
    for m in range(1, 13):
        # 1. Monthly salary (net EUR 2,480) + extra pay in June & Dec
        _add(date(year, m, 1), f"ABONO NOMINA EMPRESA MES {m:02d}", 2480.00)
        if m in (6, 12):
            _add(date(year, m, 20), f"ABONO PAGA EXTRA {m:02d}/{year}", 1450.00)

        # 2. Fixed housing & utilities
        _add(date(year, m, 2), f"RECIBO ALQUILER VIVIENDA REF {m:02d}25", -890.00)
        elec = -(58.0 + (18.0 if m in (1, 2, 7, 8, 12) else 0.0) + float(rng.uniform(-6.0, 9.0)))
        _add(date(year, m, 6), f"RECIBO IBERDROLA CLIENTES {rng.integers(1000,9999)}", elec)
        if m % 2 == 0:
            _add(date(year, m, 10), f"RECIBO CANAL ISABEL II BIM {m:02d}", -float(rng.uniform(34.0, 46.0)))

        # 3. Recurring Subscriptions (with 3 silent mid-year price hikes + overlapping zombies!)
        # Netflix hikes from €12.99 -> €15.99 in July (+23.1%)
        nf_price = -12.99 if m < 7 else -15.99
        _add(date(year, m, 4), f"COMPRA TARJ. NETFLIX.COM *{rng.integers(100,999)}", nf_price)

        # Overlapping zombie video subscriptions (Disney+ & Max billed concurrently!)
        _add(date(year, m, 9), f"PAYPAL *DISNEYPLUS {rng.integers(1000,9999)}", -8.99)
        _add(date(year, m, 14), f"COMPRA TARJ. MAX.COM STREAMING {rng.integers(100,999)}", -9.99)

        # Spotify (steady)
        _add(date(year, m, 11), f"PAYPAL *SPOTIFY {rng.integers(10000,99999)}", -10.99)

        # Digi Fiber + Mobile hikes from €30.00 -> €35.00 in September (+16.7%)
        digi_price = -30.00 if m < 9 else -35.00
        _add(date(year, m, 5), f"RECIBO DIGI SPAIN TELECOM {rng.integers(1000,9999)}", digi_price)

        # VivaGym hikes from €39.90 -> €44.90 in May (+12.5%)
        gym_price = -39.90 if m < 5 else -44.90
        _add(date(year, m, 3), f"RECIBO DOMICILIADO VIVAGYM CLUB {rng.integers(10,99)}", gym_price)

        # Overlapping Cloud Storage (Apple iCloud+ AND Google One simultaneously!)
        _add(date(year, m, 17), f"COMPRA TARJ. APPLE.COM/BILL ICLOUD {rng.integers(100,999)}", -2.99)
        _add(date(year, m, 19), f"COMPRA TARJ. GOOGLE *STORAGE ONE {rng.integers(100,999)}", -9.99)

        # 4. Weekly groceries (4-5 trips/month across Mercadona, Lidl, Carrefour with noisy store IDs)
        for wk in (3, 10, 17, 24):
            store = str(rng.choice(["MERCADONA", "LIDL SUPERMERCADOS", "CARREFOUR MARKET"]))
            g_amt = -float(rng.uniform(54.0, 92.0))
            _add(date(year, m, wk), f"COMPRA TARJ. {store} {rng.integers(100,999)} MADRID", g_amt)

        # 5. Transport pass + occasional fuel/Uber
        _add(date(year, m, 2), f"COMPRA TARJ. METRO MADRID ABONO {m:02d}", -32.80)
        for t_day in (8, 21):
            _add(date(year, m, t_day), f"PAGO MOVIL REPSOL E.S. {rng.integers(100,999)}", -float(rng.uniform(28.0, 48.0)))

        # 6. Discretionary Amazon / Retail + Dining
        for s_day in (12, 23):
            _add(date(year, m, s_day), f"COMPRA TARJ. AMZN MKTP ES*{rng.integers(1000,9999)}A", -float(rng.uniform(19.0, 68.0)))
        for d_day in (7, 15, 22, 27):
            _add(date(year, m, d_day), f"PAGO TARJETA RESTAURANTE TAPAS {rng.integers(10,99)}", -float(rng.uniform(22.0, 46.0)))

        # 7. Daily 'Gastos Hormiga' (< EUR 12 micro-spends: ~22/month -> coffee, bakery, vending, delivery fees!)
        for _ in range(22):
            day_i = int(rng.integers(1, 29))
            kind = str(
                rng.choice(
                    [
                        f"PAGO MOVIL CAFETERIA GRANIER {rng.integers(10,99)}",
                        f"COMPRA TARJ. STARBUCKS COFFEE {rng.integers(10,99)}",
                        f"PAGO MOVIL MAQUINA CAFE VENDING {rng.integers(10,99)}",
                        f"COMPRA TARJ. GLOVO DELIVERY FEE {rng.integers(100,999)}",
                        f"PAGO MOVIL PANADERIA ARTESANAL {rng.integers(10,99)}",
                    ]
                )
            )
            micro_amt = -float(rng.uniform(2.40, 10.80))
            _add(date(year, m, day_i), kind, micro_amt)

        # 8. Accidental double charge in August (same day, same merchant, same amount, DIFFERENT bank ref!)
        if m == 8:
            _add(date(year, 8, 16), "COMPRA TARJ. AMZN MKTP ES*8842X", -49.90)
            _add(date(year, 8, 16), "COMPRA TARJ. AMZN MKTP ES*8842X", -49.90)

    # Inject 12 exact re-export overlap duplicate rows (same MOV-ID) to verify SQLite idempotency
    rows.extend(rows[10:22])

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    with output_csv.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh, delimiter=";")
        writer.writerow(["Tx_ID", "Fecha", "Concepto", "Importe"])
        writer.writerows(rows)

    return output_csv
