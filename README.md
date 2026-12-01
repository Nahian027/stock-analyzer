# DSE Stock Analyzer — Commercial Edition

**Dhaka Stock Exchange market intelligence, in one clear screen.**
Live DSE prices, a transparent buy / hold / sell signal for every stock, and a
one-screen snapshot you can actually share — built for investors in Bangladesh.

![Status](https://img.shields.io/badge/market-DSE%20%7C%20Dhaka-success)
![Python](https://img.shields.io/badge/python-3.11+-blue)
![Framework](https://img.shields.io/badge/UI-Streamlit-red)

## What it does

- **One-screen stock snapshot** — verdict, score, price, entry zone, stop-loss
  and two targets. The top 3 reasons only. Full detail is one tap away, never
  forced on the reader.
- **Transparent signal, not a black box** — every verdict is built from five
  visible pillars: Trend, Momentum, Volume, Value position and Risk. If the
  pillars disagree, the verdict is downgraded automatically. No "95% sure"
  calls.
- **Whole-market screener** — all DSE equities, filterable by signal, sector,
  RSI and volume.
- **Market dashboard** — DSEX / DSES / DS30, breadth, turnover, top gainers
  and losers, support and resistance.
- **Watchlist & holdings** — track what you own with live profit / loss judged
  against the same signal.

## Live app

https://stockanalyzr.streamlit.app/

## Run it locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Commercial use — free for users, earns by views

This product charges users **nothing**: no tiers, no subscriptions, no
paywall. Revenue comes from views — shareable 1080×1080 signal cards and
daily top-signals posts published to Facebook, YouTube and TikTok, then
platform monetisation and, once traffic grows, ads and sponsorships.
No payment/merchant account is needed. See [COMMERCIAL.md](COMMERCIAL.md)
for the full views-based monetisation and content plan.

## Accuracy & honesty notes

- Prices come from DSE public feeds; every screen shows its data date.
- Signals are decision support, **not financial advice and not a guarantee**.
  Past signal performance does not predict future returns.
- The DSE public feed does not publish EPS / NAV / P/E for every stock, so the
  Value pillar uses trading-range position and says so in the app.

## Repository hygiene (commercial readiness)

- `dse_forecast_tracker.db` is runtime data — it is git-ignored and must not
  be committed (it was 17 MB in earlier history).
- `__pycache__/`, `scratch/` and local secrets (`.env`, `.streamlit/secrets.toml`)
  are git-ignored.
- Keep `app.py` changes small and tested: `python -m py_compile app.py core_engine.py screener.py`

## Licence

Proprietary — © Nahian. All rights reserved. Contact the owner for licensing
or white-label use.
