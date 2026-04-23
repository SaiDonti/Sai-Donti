# Win Academy — Sales Tracker

A lightweight, zero-build sales tracker for Win Academy trading. Open `index.html`
in a browser and it just works — data is saved to your browser's `localStorage`.

## Features

**Sales Log tab**
- Capture per-call: name, email, phone, call date, setter, closer, offer, source, device (phone / laptop / tablet), showed up (yes / no-show / reschedule), outcome (closed / follow-up / lost / pending), deal value, cash collected, payment plan, notes
- Search, filter by outcome / device
- Inline edit + delete
- CSV import / export

**Analytics tab**
- KPIs: leads, shows, show rate, closes, close rate, offer-to-close, revenue, cash collected, cash collected %, AOV, cash per call, cash per show
- Time-range filter: 7 / 30 / 90 days, MTD, YTD, all-time
- Breakdowns grouped by closer / setter / offer / source / device
- Device + outcome split bars
- Daily cash-collected trend

## Run locally

Just open `index.html` — no build step, no server.

```
open index.html         # macOS
xdg-open index.html     # Linux
start index.html        # Windows
```

## Data

Entries live in `localStorage` under the key `win-academy-sales-v1`. Use **Export**
regularly to back up to CSV; **Import** merges a CSV back in.
