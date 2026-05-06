# Tariff Shock Tracker

**Did the 2025 tariffs raise prices? Which sectors got hit hardest?**

A live Streamlit dashboard measuring the real-world price impact of the 2025 US tariff wave — from Liberation Day to the China truce — using FRED's BLS import price indexes and CPI components.

---

## The Question

Starting in February 2025, the US imposed sweeping tariffs on China (10–145%), Canada/Mexico (25%), steel and aluminum (25% globally), and 185+ countries on Liberation Day (April 2). Did those tariffs actually raise import prices? And did those price increases reach consumers?

---

## Key Features

| Tab | What It Shows |
|---|---|
| Import Price Timeline | Rebased index (Jan 2025 = 100) with tariff event markers |
| Sector Breakdown | Price change since Liberation Day by import sector |
| Pass-Through to Consumers | CPI vs. import price change heatmap |
| Event Study | Price level and YoY change at each key tariff date |

---

## Key Tariff Events Tracked

| Date | Event |
|---|---|
| Jan 20, 2025 | Trump Inauguration / Tariff Threats Begin |
| Feb 4, 2025 | 10% Tariffs on China Take Effect |
| Mar 4, 2025 | 25% Tariffs on Canada & Mexico |
| Mar 12, 2025 | 25% Steel & Aluminum (All Countries) |
| Apr 2, 2025 | Liberation Day — 185+ Countries |
| Apr 9, 2025 | 90-Day Pause (China Excluded) |
| May 14, 2025 | China Tariffs Reduced to 30% |

---

## Data Sources

- **Import Price Indexes** — BLS via FRED: All Imports (IR), Ex-Petroleum (IREXPET), Consumer Goods (IR4), Automotive (IR3), Industrial Supplies (IR1), Semiconductors (IR21320)
- **CPI Components** — BLS via FRED: All Items (CPIAUCSL), Transportation (CPITRNSL), Apparel (CPIAPPSL), Commodities (CUSR0000SAC)

---

## Run Locally

```bash
git clone https://github.com/favigarcia1629/Tariff-tracker.git
cd Tariff-tracker
pip install -r requirements.txt

# Add your FRED API key (free at fred.stlouisfed.org)
cp .env.example .env
# Edit .env and add FRED_API_KEY=your_key

streamlit run app.py
```

---

## Project Structure

```
tariff_tracker/
├── app.py                    # Streamlit dashboard (4 tabs)
├── data/
│   └── fetch.py              # FRED API fetcher, caching, TARIFF_EVENTS
├── analysis/
│   └── event_study.py        # YoY change, index rebasing, pass-through rate
├── requirements.txt
└── README.md
```

---

## Methods

**Pass-Through Rate** = CPI % change since Oct 2024 / Import price % change since Oct 2024
- Rate of 1.0 = full pass-through (all tariff costs hit consumers)
- Rate of 0.5 = half pass-through (companies absorbed the rest)
- Rate > 1.0 = other factors amplifying the shock

**Event Study** — For each tariff date, measures the import price index level, YoY change at the event, and cumulative change over the following 6 months.

---

## Tech Stack

| Tool | Purpose |
|---|---|
| Python (pandas, numpy) | Data wrangling and analysis |
| FRED API (fredapi) | BLS import prices + CPI data |
| Plotly | Interactive charts |
| Streamlit | Live dashboard |

*Built for research and education. Not financial advice.*
