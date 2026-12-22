"""
Generates realistic fake work-order data for a prebuilt gaming-PC assembly line.

Each order moves through: Ordered -> Kitted -> Assembled -> Tested -> Packed -> Shipped.
Orders whose next step would land after "now" are still in progress (WIP).
Testing is deliberately the slowest stage and has rework, so the dashboard has a
real bottleneck to find.
"""
import numpy as np
import pandas as pd

STAGE_COLS = ["ordered_at", "kitted_at", "assembled_at", "tested_at", "packed_at", "shipped_at"]
STAGE_NAMES = ["Kitting", "Assembly", "Test", "Packing", "Shipping"]

PRODUCTS = {
    # name: (work-content multiplier, promised lead time in days)
    "Entry Gaming PC": (1.0, 2.5),
    "Mid-Range Gaming PC": (1.25, 3),
    "High-End Gaming PC": (1.6, 3.5),
    "Custom Build": (2.1, 5),
}
PRODUCT_MIX = [0.35, 0.35, 0.20, 0.10]

LINES = {"Line A": 1.00, "Line B": 1.10, "Line C": 1.35}   # speed factor (higher = slower)
LINE_FAIL_RATE = {"Line A": 0.06, "Line B": 0.08, "Line C": 0.14}

# mean hours per stage (queue + processing) for an Entry PC on Line A
STAGE_MEAN_HOURS = {"Kitting": 6, "Assembly": 10, "Test": 15, "Packing": 4, "Shipping": 7}


def _shift(ts):
    if pd.isna(ts):
        return None
    h = ts.hour
    return "Day" if 6 <= h < 14 else ("Swing" if 14 <= h < 22 else "Night")


def generate(n_orders=900, days=60, seed=42, now=None):
    rng = np.random.default_rng(seed)
    now = now or (pd.Timestamp.today().normalize() + pd.Timedelta(hours=18))

    names = list(PRODUCTS)
    rows = []
    for i in range(n_orders):
        product = rng.choice(names, p=PRODUCT_MIX)
        line = rng.choice(list(LINES))
        mult, lead_days = PRODUCTS[product]
        speed = LINES[line]

        ordered = now - pd.Timedelta(days=float(rng.uniform(0, days)))
        due = ordered + pd.Timedelta(days=lead_days)

        times = [ordered]
        rework_hours = 0.0
        failed_test = False
        for stage in STAGE_NAMES:
            mean = STAGE_MEAN_HOURS[stage]
            if stage in ("Assembly", "Test"):
                mean *= mult * speed
            hours = rng.gamma(shape=2.0, scale=mean / 2.0)
            if stage == "Test" and rng.random() < LINE_FAIL_RATE[line] * (1 + 0.3 * (mult - 1)):
                failed_test = True
                rework_hours = rng.gamma(shape=2.0, scale=6.0)
                hours += rework_hours
            times.append(times[-1] + pd.Timedelta(hours=float(hours)))

        # anything that would happen after "now" hasn't happened yet
        stamps = [t if t <= now else pd.NaT for t in times]
        for k in range(1, len(stamps)):
            if pd.isna(stamps[k - 1]):
                stamps[k] = pd.NaT

        tested = stamps[3]
        rows.append({
            "order_id": f"WO-{10000 + i}",
            "product": product,
            "line": line,
            **dict(zip(STAGE_COLS, stamps)),
            "due_at": due,
            "test_result": None if pd.isna(tested) else ("Fail → Reworked" if failed_test else "Pass"),
            "rework_hours": round(rework_hours, 1) if not pd.isna(tested) and failed_test else 0.0,
            "assembly_shift": _shift(stamps[2]),
        })

    df = pd.DataFrame(rows).sort_values("ordered_at").reset_index(drop=True)
    return df, now


if __name__ == "__main__":
    df, now = generate()
    df.to_csv("work_orders.csv", index=False)
    print(f"Wrote {len(df)} orders (snapshot time {now}) to work_orders.csv")
