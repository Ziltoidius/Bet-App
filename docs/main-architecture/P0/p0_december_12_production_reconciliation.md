# December 12 production evidence reconciliation

## Isolated local restore

Verified all four package checksums for the December 15 04:59 UTC
snapshot. Restored the custom archive transactionally into
`bet_app_snapshot` in the dedicated local container
`bet_app_snapshot_20261215`. The container uses a separate volume
`bet_app_snapshot_20261215_data`, no network and no published ports.
All 43 table counts listed in the package CSV matched. Queried via
`BEGIN READ ONLY`; no app, worker or scheduler uses this database.
The first restore attempt hit a database initialization race before
writing data. The retry succeeded. The existing development volume
was not used.

## Saved observations and manual events

| Fixture | Final fixture row | Saved samples | Manual rows |
| --- | --- | ---: | ---: |
| 1570489 · Málaga vs Barcelona | 0–6, FT | 73 | 45 |
| 1570484 · Real Betis vs Racing Santander | 1–1, FT | 65 | 30 |

Both fixtures contain first-half, halftime and second-half samples.
The fixture rows supply terminal status separately. Manual observed
times are interpreted as December 12 in Mexico City, using the
recorded offset. The eight logged goals match score increments by
team and order. Times use saved sample persistence, rounded to seconds.

| Fixture | Event | Seen on stream | Last unchanged → first changed sample | Relative bracket |
| --- | --- | --- | --- | --- |
| 1570489 | E02 | 11:49:13 | 11:48:04 → 11:50:14 | −69 to +61 s |
| 1570489 | E14 | 12:07:01 | 12:06:04 → 12:08:03 | −57 to +62 s |
| 1570489 | E22 | 12:23:07 | 12:22:04 → 12:24:03 | −63 to +56 s |
| 1570489 | E37 | 13:10:23 | 13:08:05 → 13:10:07 | −138 to −16 s |
| 1570489 | E39 | 13:13:26 | 13:12:04 → 13:14:03 | −82 to +37 s |
| 1570489 | E42 | 13:18:53 | 13:16:03 → 13:18:05 | −170 to −48 s |
| 1570484 | E09 | 14:34:43 | 14:33:01 → 14:34:04 | −102 to −39 s |
| 1570484 | E23 | 15:28:54 | 15:26:04 → 15:28:03 | −170 to −51 s |

Four goals were already present in saved data before the stream sighting.
The other brackets span the sighting. The logged differences between
viewing sources were excluded from calculations. These brackets do not
measure on-field delay or market actionability.

All five logged yellows have same-team counter increments in matching
order. Treat corner alignment as exploratory. For example, Barcelona's
first saved corner increase is bracketed by samples over 22 minutes
apart with no usable intervening corner count on that side. Betis has a
saved increase from three to five in one interval, which cannot give
separate timing for both corners.

## Market observations for 1570489

The workbook records the 7.5 corners line as closed at displayed match
clock 15:11, an open 6.5 at 20:16 and an open 7.5 at 37:16. Those rows
show visibility and a recorded closure. Their match-clock readings and
American odds are preserved as source evidence. Without dated wall-clock
observations and continuous same-line tracking, the saved API data
cannot establish exact suspension, reopening, or the remaining usable
time after a feed update.

P0 now has four independently observed fixtures paired with saved score
data. Absolute event timing, exact market timing, broader coverage, and
G0 review remain open. Both workbooks were left unchanged.
