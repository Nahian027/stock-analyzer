# Commercial Plan — DSE Stock Analyzer

## Product positioning
The clearest DSE signal app for Bangladeshi retail investors: one screen,
one verdict, three reasons — in English and Bangla. Competitors overwhelm
users with 30 indicators; this product wins on clarity and honesty
(every signal shows its data date, its pillars, and what would invalidate it).

## Tiers (suggested, BDT)
| Tier | Price | Includes |
|---|---|---|
| Free | ৳0 | Market dashboard, delayed prices, 3 stock snapshots/day, ads |
| Pro | ৳299/month | All stocks, full screener, watchlist, entry/stop/targets, no ads |
| Pro+ | ৳599/month | Pro + holdings P/L, daily top-signals list, shareable snapshot cards, priority refresh |

Payment in Bangladesh runs through bKash / Nagad / SSLCommerz — a merchant
account in the owner's name is required before charging users; the app must
never collect card/bKash PINs itself.

## Monetisation channels
1. **Subscriptions** (primary) — Pro / Pro+ above.
2. **Shareable snapshots** — every stock card is designed to be posted to
   Facebook / YouTube / TikTok with branding + app link; this is the free
   acquisition funnel for views and installs.
3. **Ads on Free tier** — only after real traffic exists; never on the
   signal itself.
4. **White-label / B2B** — brokerages and finance pages can license the
   snapshot engine (see README licence note).

## Trust rules (non-negotiable for a finance product)
- No guaranteed-return language, ever. "Strong Buy" is a model verdict,
  not a promise.
- Show signal history and hit-rate honestly, including losing calls.
- Risk disclaimer on every screen and every shared snapshot.
- One consistent number per stock across every view — conflicting scores
  destroy trust and are treated as bugs.

## Launch checklist
- [ ] Point Streamlit Cloud at the current `app.py` and confirm deploy
- [ ] Add bKash/Nagad merchant account, then wire Pro checkout
- [ ] Publish 1 snapshot/day on Facebook + YouTube Shorts for 30 days
- [ ] Collect first 100 Free users, convert with a 7-day Pro trial
