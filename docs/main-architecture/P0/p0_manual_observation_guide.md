# P0 manual event and market observations

Use this guide while the automated API capture runs. Independent event
notes help measure when a change appears in the API. Market observations
help measure whether the exact line is visible and how long it stays usable.
Start with one fixture and one bookmaker you can observe through an
authorized source.

## 1. Before kickoff

- Record the API-Football fixture ID, teams, competition and kickoff.
  Use the same fixture ID in both logs.
- Use a device clock synced automatically. Record seconds and include a
  UTC offset, for example `2026-12-10T14:21:08-06:00` for Mexico City.
  Use this clock alongside the on-screen match clock.
- Identify the broadcast or other independent source. Record any known
  delay. If unknown, enter `unknown`. Note pauses, rewinds or stream
  changes and give them their own timestamps if they affect a segment.
- For the market log, record the bookmaker and the relevant rules page.
  Check which exact lines are visible pre-match and repeat once live.

## 2. Independent events

Copy this header into a spreadsheet or local CSV:

```csv
fixture_id,event_id,observed_at,period,match_clock,team,event_type,reference,reference_delay_seconds,notes
```

- Record one row as you see each goal, corner, yellow card or red card.
  Use a simple event ID per fixture so a later correction can reference it.
- For corners, record when the kick is taken. If you also record the award,
  use a separate event label and link the two in notes.
- For cards, record the team and whether the card was yellow, straight red
  or second-yellow dismissal. Note cases such as bench cards or a later
  reversal. Add the player only if useful for distinguishing two events.
- For goals, record when the goal is seen. Record subsequent VAR
  confirmation or reversal separately with its own time.
- Record period and match clock as shown, including stoppage time such as
  `45+2`. If seconds or an exact clock value are unavailable, leave them
  unknown. If you entered the event late, flag it and give an estimated
  uncertainty if you can.

## 3. Market observations

Copy this header into a separate spreadsheet tab or local CSV:

```csv
fixture_id,event_id,observed_at,bookmaker,session_phase,period,market_label,scope,line,over_price_decimal,under_price_decimal,market_state,rules_reference,notes
```

- Copy the market label, period and scope exactly. Distinguish full match
  from a half, match total from a named team, and yellow cards from
  total cards or booking points.
- Record the exact line and the visible decimal prices for both sides.
  Leave missing prices blank. Use states `open`, `suspended`,
  `not_visible` or `unknown`. A line disappearing from your view is
  evidence of visibility only.
- Record a pre-match check, an early live check, and checks around
  relevant events as practical. For a specific event, note the last
  time the line was seen open, the first time it was seen suspended or
  missing, and the first time it was seen open again. Each is a separate
  observation. If the reopened line changes, record the new line and
  leave the old observation intact.
- Link the event ID when timing makes the association clear. If no
  market is offered in your view, capture that fact with the timestamp.
  Record observations only. No bet placement is needed.

## 4. What the offline analysis will use

Pair each independently observed event with the API's last relevant poll
before the change and its first poll showing the change. Report a delay
interval with polling and reference uncertainty. Compare the observed market
states and exact lines over the same time window. The timestamps bound
when a suspension or reopening was first noticed. Unobserved periods,
uncertain event matches and missing prices remain explicit.

Keep the notes local under the approved observation handling rules.
Avoid storing account details or sharing screenshots that contain them.

## December 10 observation assignments

| Track | Fixture | Kickoff in Mexico City | Evidence plan |
| --- | --- | --- | --- |
| Independent events | `1636237` · UEFA Europa League | 14:00 | Operator will select the viewing source and record events. Use legacy saved observations for API comparison if they become available. No live sample existed at the 12:58 pre-kickoff check. |
| Market observations | Operator will select an afternoon fixture | Pending | Record the exact bookmaker market and its visible state. Fixture `1636394` at 14:00 already has a full-match capture scheduled and can provide paired API evidence if the bookmaker offers it. |

### Next independent fixture

Fixture `1654580` (Liga MX) is assigned for independent event observation
on December 10 at 20:00 Mexico City time. Append rows under this fixture
ID and restart event labels at E01. Use date-and-time values with
`-06:00` and record the source delay as unknown unless measured
independently. Pair the notes with legacy API observations after the
match if available. The operator plans to gather market observations
December 11–12 as a separate exercise.
