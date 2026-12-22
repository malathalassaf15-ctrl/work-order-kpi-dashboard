# Work-Order KPI Dashboard: Prebuilt PC Assembly

An interactive operations dashboard that tracks work orders through a prebuilt gaming-PC
assembly line and finds the bottleneck automatically.

**Ordered → Kitted → Assembled → Tested → Packed → Shipped**

![Overview](screenshots/overview.png)
![Flow and bottleneck](screenshots/flow_bottleneck.png)

## What it shows

| KPI | Why it matters |
|---|---|
| **Throughput** (orders shipped/day) | Output capacity of the line |
| **Cycle time** (order → ship) | How long customers wait |
| **On-time delivery %** vs. a 95% target | Whether promises to customers are kept |
| **First-pass yield** | Share of units that pass test without rework |
| **WIP by stage** | Where orders are piling up |
| **Bottleneck stage** | The slowest stage, which limits the whole line |

Other features:
- Filters by date, assembly line and product
- Week-over-week deltas on cycle time and on-time %
- **Little's Law check** (WIP ≈ throughput × cycle time) to sanity-check flow
- Quality breakdown by line, product (rework hours) and assembly shift
- At-risk order list (past due or due within 24 h) and CSV export

## Sample finding
In the sample data, **Test** averages ~24 h per order (about 3× the other stages) and holds the
most waiting orders. Line C has the lowest first-pass yield and on-time rate. Adding test
capacity or reducing rework on Line C would cut cycle time the most.

## Run it locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

## How it's built
- **Python, pandas, NumPy**: `generate_data.py` simulates 900 work orders with
  gamma-distributed stage times, line speed differences, test failures and rework
- **Streamlit**: interactive web app with filters and tabs
- **Plotly**: charts

The data is synthetic. To use real data, replace `generate()` with a loader that returns the
same columns (`ordered_at`, `kitted_at`, `assembled_at`, `tested_at`, `packed_at`, `shipped_at`,
`due_at`, `line`, `product`, `test_result`).

---
Built by Malath Alassaf · Industrial Engineering, Penn State
