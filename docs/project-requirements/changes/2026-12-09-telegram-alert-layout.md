# Telegram alert layout

- Date 2026-12-09
- Type feature
- Branch `feature/telegram-alert-layout`
- Status complete

## Requirement and scope

Make current Spanish Telegram corner and yellow-card alerts easier to scan
when shared. Put the selection first, estimated probability second, and
match context and supporting information below.

## Acceptance criteria

- [x] Corner threshold, corner market, and yellow-card alerts use the new order.
- [x] Demo messages use the same layouts and identify themselves as demos.
- [x] Match context, market odds where available, and signal details are retained.

## Implementation

The [Telegram formatters](../../../bet_app/apps/matches/telegram_alerts.py)
bold the selection and estimated probability on the first two lines, then
leave a blank line before the competition, matchup, and signal details.
Market alerts show the API-Football decimal odds in the details. Match-wide
corner selections are labeled `Total del partido`. The existing demo commands
reuse the formatters with fictional match data and a visible demo label.

Delivery jobs use the existing chat configuration and HTML message or photo
caption transport. Roll out with the next worker deployment. Roll back by
redeploying the previous worker version.

## Verification

- Ran the Telegram alert, corner market, and yellow-card pytest modules against
  a temporary PostgreSQL 14 instance with migrations enabled. All 17 passed.
- Ran Django's system check. No issues reported.
- Ruff lint, Ruff formatting check, and `git diff --check` passed.
- Telegram confirmed live demo delivery to the configured destinations.
  Corner threshold was message 40, corner market was 41, and yellow cards was 42.
  Visual review in the Telegram client is pending.

## Handoff

Ready for review on `feature/telegram-alert-layout`. The existing
`telegram_corner_alerts --send-test` (optionally `--alert-version v3`) and
`telegram_yellow_card_alerts --send-test` commands can preview the layout in
the configured destination after rollout.
