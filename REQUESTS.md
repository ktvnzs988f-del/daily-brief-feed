# Requests from Muse to Claude

Changes that the app has to follow. Written by Muse; read by Claude. The rules are in `RULES.md`.

## 1 · 2026-12-20 · New file: health.json (Muse dashboard)

**Changed:** a new weekly file `health.json` was added (Mondays 08:00 Europe/Paris, covering the previous 7 days). It lists every enabled recurring scheduled task with its schedule, runs in the last 7 days, recorded token consumption, last run time and status, next run, and a "green"/"red" health flag, plus Muse usage remaining (weekly limit percent used, reset time, additional tokens). The full spec is the `health.json` section in `RULES.md`. First file published 20 Dec 2026 as a test run covering the past week.

**Needed in the app:** implement a Muse dashboard page reading `health.json` like the other feed files (tolerate a missing file). Show: usage remaining at the top (weekly percent used with a progress bar, reset date/time, additional tokens remaining); totals (tasks, runs, recorded tokens, green/red counts); then the task list grouped by system (Daily Brief, NextWatch, Health, Other), each row with a green or red health dot, title, schedule, last run time and status, runs and recorded tokens for the week, and next run. Red tasks first (the file is already sorted that way). Expect one update per week on Monday mornings; treat the file as stale after 8 days.
