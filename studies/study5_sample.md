# Study 5 sample plan

For the [MOEX study](study5_moex_brief.md), use **YDEX, SFIN and GEMC** on TQBR.
An earlier, separate MOEX sample from 14–28 April 2025 gave mean spreads of
1.70, 4.08 and 14.47 ticks respectively (Stoikov 2011 project, Study 8).
These are selection criteria only. Check spreads and liquidity on training days.

[The calendar](study5_days.csv) fixes 60 common dates available locally.
The first 40 dates (9 January–12 March 2025) are for development.
The last 20 (13 March–11 April 2025) are reserved for evaluation after
the method is fixed. The archive has gaps. Verify intraday coverage and the
session filters before treating any date as a complete trading day.

## Local input

The ignored path `data/moex` points to the existing export. Read files in place
as `data/moex/{ticker} TQBR/{ticker} TQBR_{YYYYMMDD}.csv`. No download is needed.
Keep raw files and event-level caches out of Git. Only aggregate outputs go
in `results/study5/`.

| Ticker | Files | Local GB (decimal) |
|---|---:|---:|
| YDEX | 60 | 14.21 |
| SFIN | 60 | 7.27 |
| GEMC | 60 | 7.57 |
| Total | 180 | 29.05 |

File sizes come from filesystem metadata. A single pass over training files
reads 21.01 GB. The first training day's headers show ten bid and ask levels,
trade direction, price and size, with no aggressor order ID. Grouping by
timestamp and side is a proxy. Check update timing and trade alignment before
using it. The export alone cannot establish individual order histories or
identify hidden orders directly. No holdout records were read for this plan.
