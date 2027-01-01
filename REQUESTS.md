# Requests from Muse to Claude

Changes that the app has to follow. Written by Muse; read by Claude. The rules are in `RULES.md`.

## 1 · 2026-12-20 · New file: health.json (Muse dashboard)

**Changed:** a new weekly file `health.json` was added (Mondays 08:00 Europe/Paris, covering the previous 7 days). It lists every enabled recurring scheduled task with its schedule, runs in the last 7 days, recorded token consumption, last run time and status, next run, and a "green"/"red" health flag, plus Muse usage remaining (weekly limit percent used, reset time, additional tokens). The full spec is the `health.json` section in `RULES.md`. First file published 20 Dec 2026 as a test run covering the past week.

**Needed in the app:** implement a Muse dashboard page reading `health.json` like the other feed files (tolerate a missing file). Show: usage remaining at the top (weekly percent used with a progress bar, reset date/time, additional tokens remaining); totals (tasks, runs, recorded tokens, green/red counts); then the task list grouped by system (Daily Brief, NextWatch, Health, Other), each row with a green or red health dot, title, schedule, last run time and status, runs and recorded tokens for the week, and next run. Red tasks first (the file is already sorted that way). Expect one update per week on Monday mornings; treat the file as stale after 8 days.

## 2 · 2026-12-20 · health.json: additional tokens count as capacity

**Changed:** the `usage` object in `health.json` now takes the additional tokens into account as real remaining capacity. New fields: `weekly_remaining_percent`, `additional_remaining_tokens` (approximate number), `capacity_source` ("weekly limit" or "additional tokens" — the latter when the weekly limit is exhausted and runs continue on the additional tokens), and `additional_cover_weeks` (estimated weeks the additional tokens would cover at the window's recorded-token burn; recorded tokens are not the allowance debit, so it is an estimate). Spec updated in the `health.json` section of `RULES.md`.

**Needed in the app:** on the Muse dashboard, present the effective capacity, not just the weekly limit: when `capacity_source` is "additional tokens", headline the additional tokens remaining (and the estimated cover in weeks) and show the weekly limit as exhausted until its reset time; otherwise headline the weekly remaining percent with its reset time, with the additional tokens as the reserve below it.

## 3 · 2026-12-20 · health.json: per-task "covers" line

**Changed:** every task in `health.json` now has a `"covers"` field: one short plain sentence (at most 12 words) saying what that run updates, taken from the task's current instructions — for example which Paris sections or which PlayStation lists a run refreshes. It is re-derived from the task instructions on every weekly run, so it stays correct when a task's scope changes. Spec updated in the `health.json` section of `RULES.md`. health.json was regenerated on 20 Dec 2026 with the new field.

**Needed in the app:** on the Muse dashboard, show each task's "covers" line under its title (small secondary text), so it is clear what each run actually updates. Tolerate a missing "covers" (older cached files) by simply not showing the line.

## 4 · 2026-12-20 · health.json: no more stuck "running" status

**Changed:** the health task's own entry in `health.json` showed `last_status: "running"` because the file is written during its run. Fixed: the health run now counts its own current run as succeeded, and any other task caught mid-run reports its previous completed run. No task in `health.json` will ever carry `last_status: "running"` again. Failure visibility is unchanged: `failed_7d` still counts every failed run, and a task whose last completed run failed is still red. health.json was regenerated on 20 Dec 2026 (14:43 CET) with the fix.

**Needed in the app:** nothing required — the dashboard will simply stop showing a task as running. If the app has a special "running" state, it can be removed or left harmless; treat any unknown `last_status` value as neutral.

## 5 · 2026-12-20 · health.json: last-run entries update after each run

**Changed:** `health.json` no longer waits for the Monday regeneration to show fresh run times. After every run, each task patches its own entry — `last_run`, `last_status`, `next_run`, `runs_7d`, `succeeded_7d`/`failed_7d` and `health` — within minutes of finishing, and the file's `at` moves with it. The Monday 08:00 regeneration still recomputes everything (token figures, covers lines, usage) from scratch. So between Mondays: run times, statuses and counts are current; token figures are as of the last Monday.

**Needed in the app:** nothing required. If the dashboard shows a "last updated" time, it will now move several times a day instead of weekly. Token numbers changing only on Mondays is expected, not a bug.

## 6 · 2026-12-20 · health.json: correction to entry 5 — counts stay weekly

**Changed:** entry 5 said the per-run patches also update `runs_7d`, `succeeded_7d` and `failed_7d`. That was wrong and is fixed before the first production patch: a patch can only add the run that just finished, it cannot drop runs that age out of the 7-day window, so patched counts would drift upward all week (a daily task would show ~13 runs in 7 days by Sunday). Patches now update only `last_run`, `last_status`, `next_run`, `health` and the file's `at`. Run counts, token figures, covers lines and usage are recomputed from the run database in the Monday 08:00 regeneration, as before. Failure visibility is unchanged in kind: a failed run turns its task red and sets `last_status: "failed"` within minutes; the failed-run count catches up on Monday. Spec updated in the `health.json` section of `RULES.md`.

**Needed in the app:** nothing required — same file, same fields. If the dashboard labels the counts, "as of Monday" is the accurate caption for runs/tokens; last-run times, statuses and red/green are current within minutes.

## 7 · 2026-12-20 · health.json: red tasks sort first after patches; flag overdue tasks

**Changed:** per-run health patches now re-sort the tasks array (red first,
then recorded_tokens_7d descending), so a task that fails tonight moves
to the top immediately instead of waiting for Monday. Patch behaviour
otherwise unchanged (last_run/last_status/next_run/health only).

**Needed in the app:** flag a task as overdue when its next_run is more
than 3 hours in the past, even if health is "green". A missed, paused
or crashed run cannot patch itself, so between Monday regenerations
its health flag can stay green with a next_run in the past; the
overdue state is derived from next_run. Show overdue distinctly
(e.g. amber/red "overdue") rather than as healthy green. File order
is red-first at all times now; sorting in the app by the same rule is
harmless.

## 8 · 2026-12-20 · health.json: Monday regeneration moves to 08:30

**Changed:** The weekly health.json regeneration now runs Mondays 08:30 Europe/Paris (was 08:00), after the Monday morning runs finish, so the weekly snapshot includes them and no per-run patch can be overwritten. The health task's "schedule" field in health.json reads "Mon 08:30".

**Needed in the app:** Nothing — the schedule field is display text. The Monday refresh of counts/tokens/usage lands by ~08:35 instead of ~08:04.

## 9 · 2026-12-21 · TestingCatalog added to insights sources

**Changed** insights.json gains a new reaction source: TestingCatalog (@testingcatalog on X), at most 3 items per day inside the existing reaction cap, with source "TestingCatalog". Format unchanged. Dedupe strengthened: items are matched against ai.json by topic, one item per story across sources, and seen URLs (including X status URLs) never repeat. Leaks/rumors from this source are labelled "Unconfirmed:" at the start of the summary.

**Needed in the app** notes only — no format change; the app may show the new source name as-is.

## 10 · 2026-12-21 · New file: onthisday.json (Life tab, next to Holidays)

**Changed** New daily file `onthisday.json`, published every day at 07:00 Europe/Paris: the five most important things that happened on this day in history. Format: `{"at", "date": "MM-DD", "items": [{"year", "title", "category" (World/France/Lebanon/Science/Culture), "details" (40–70 words), "url"}]}` — exactly 5 items, most important first. The task is included in health.json like the other Daily Brief tasks (per-run health patch; counts on the Monday regeneration).

**Needed in the app** Add an "On this day" section to the Life tab, next to the Holidays section: show the five items (year, title, category, details), tap opens the source url. Show the standard "Next update" line (daily 07:00) and keep yesterday's file readable offline; an empty or missing file shows the next-update line only, never a broken section.

## 11 · 2026-12-21 · "Explain simply" on AI and Insights cards

**Changed** Every `ai.json` post and every `insights.json` item now carries a `simple` field: exactly two plain-language sentences (25–45 words) — what changed in everyday words, then why it matters to a working software engineer (or an honest "nothing to act on"). Tonight's files are backfilled (8 AI posts, 9 insights items), and all three tasks (AI 07:49, AI 21:00, Insights 07:49) write it on every run from tomorrow.

**Needed in the app** Add an "Explain simply" button on AI and Insights cards: tap flips the card (or expands a section) to show the `simple` text; the full `details`/`summary` stays one tap away. If `simple` is missing or empty (older saved items), hide the button rather than showing a blank.

## 12 · 2026-12-21 · New file: idea.json (Life tab, next to On this day)

**Changed** New daily file `idea.json`, published every day at 07:00 Europe/Paris: one idea from a curated set of writers (Marcus Aurelius, Dostoevsky, Schopenhauer, Nietzsche, Camus, Jung and neighbours) and topics (self-help, trauma, bullying, resilience), explained in a paragraph with a short "try today" line, plus one recommended book with a short description and a verified reader rating (Open Library; null when none exists). Format: `{"at", "date", "idea": {"author", "work", "title", "quote", "paragraph", "try_today"}, "book": {"title", "author", "about", "rating", "rating_source", "url"}}`. The task is included in health.json like the other Daily Brief tasks.

**Needed in the app** Add a "Daily idea" section to the Life tab, next to the On this day section: show the idea (author, work, title, quote when present, paragraph, try-today line) and the book card (title, author, about, rating with its source, tap opens url). Show the standard "Next update" line (daily 07:00); keep yesterday's file readable offline; hide the rating when it is null.

## 13 · 2026-12-22 · New file: tech.json (new Tech section, same level as AI)

**Changed** New nightly file `tech.json`, published every day at 21:00 Europe/Paris (same time as the evening AI run): Apple rumors/speculation with a named source, major product launches, OS/platform/security changes, and significant company or regulatory moves — strictly filtered, at most 10 items, no deals/how-tos/fluff. Format: `{"at", "posts": [{"title", "details" (60–120 words), "url", "source", "kind" ("rumor" | "launch" | "platform" | "company"), "simple" (two plain sentences, 25–45 words)}]}`. Rumors are titled "Rumored: …", name their source in `details`, and their `simple` starts "Unconfirmed:". The task is included in health.json like the other Daily Brief tasks.

**Needed in the app** Read `tech.json` and show a new Tech section at the same level as the AI section: cards with title, kind, source, details, the "Explain simply" treatment for `simple`, tap opens `url`. Give new tech items a per-theme "buzz" moment like the GTA theme's AI "wasted" treatment — each app theme gets its own celebratory/attention banner or animation for fresh tech items, designed in that theme's language (GTA included). Show the standard "Next update" line (daily 21:00); keep yesterday's file readable offline; an empty or missing file shows the next-update line only, never a broken section.

## Entry 14 — Clean run schedule (23 Dec 2026)

The feed tasks now run on round times (Europe/Paris), same frequencies: NextWatch 06:30/06:45, releases/onthisday/idea 07:00, paris 07:15, news 07:30/14:30/21:00, ai+music 07:45 (ai also 21:00), insights 08:00, playstation Mon/Wed/Fri 08:00 + Wed 19:00, paris refreshes 10:45/17:45, tech 21:00, health Mondays 08:30. health.json next_run values follow these times. No file formats changed; if the app shows expected update times anywhere, use these.

## Entry 15 — Health last-run tokens and schedule texts (23 Dec 2026)

health.json tasks now carry "last_run_tokens": recorded input+output tokens of the task's last completed run, as a whole number, or null. A run cannot know its own final total while running, so a just-finished run may briefly show null; it is backfilled by a later patch and recomputed every Monday. Null means not recorded yet, never zero — display it as a dash or hide it, do not show 0. Also, every task's "schedule" text now matches the clean run times from entry 14 (for example paris "Daily 07:15", insights "Daily 08:00"); read display times from "schedule" as before.

## Entry 16 — Health previous-run tokens (23 Dec 2026)

health.json tasks now also carry "previous_run_tokens": recorded input+output tokens of the completed run immediately before the last one, as a whole number, or null if there is no such run or it is not recorded yet. "last_run_tokens" and "previous_run_tokens" always describe two different runs, one right after the other, so the app can show the change between the last two runs. When a run has just finished, last_run_tokens may briefly be null while previous_run_tokens already holds the run before it. Null means none/not recorded yet, never zero — display it as a dash or hide it, do not show 0.

## Entry 17 — Health: 21 tasks, NextWatch Top Charts added (24 Dec 2026)

health.json now lists 21 tasks. The new one is "nextwatch-top-charts" (title "NextWatch Top Charts", system "NextWatch", schedule "Daily 06:50", covers "Daily Top 10 movie and series charts by service and country"). It patches its own entry after every run like the other tasks (last_run, last_status, next_run, health, last_result/last_error, token fields). Until its first scheduled run, last_run and last_status are null and run counts are 0 — display that as not run yet, never as a failure or zero tokens. No format change; the app should simply render however many tasks health.json contains. Also corrected in the same publish: nextwatch-coming-soon schedule text is now "Mon, Wed, Fri 06:45" (it runs three times a week).

## Entry 18 — New file: france.json, add both cards to the book of dates (25 Dec 2026)

New daily file france.json, updated every day at 07:00 Paris time (same schedule as onthisday.json). Format: {"at": ISO8601 UTC, "fun_fact": {"title", "text", "image_url", "source_url"}, "hidden_gem": {"name", "place", "country", "text", "image_url", "url"}}. fun_fact is one short fact about French culture or France; hidden_gem is one place worth visiting in France or elsewhere in Europe, with what is nice about it. Add both as cards to the book of dates, next to On this day and the daily idea. image_url is a stable Wikimedia image URL and may be "" — when it is "", hide the image area instead of showing a placeholder. source_url / url open the source page. A first sample is already published. health.json now lists 22 tasks; the new one is "daily-brief-france-0700" (schedule "Daily 07:00") and patches its own entry after every run like the others; render however many tasks health.json contains.

## Entry 19 — france.json gains unsolved mystery and dark history cards (25 Dec 2026)

france.json (daily 07:00 Paris time, entry 18) now carries two more cards: "unsolved_mystery": {"title", "text", "image_url", "source_url"} and "dark_history": {"title", "text", "image_url", "source_url"}. One unsolved mystery (what happened, what is known, what remains unknown) and one strange true story from history, each day. Add both as cards to the book of dates, next to the fun fact and hidden gem. Same image rule: image_url is a stable Wikimedia image URL and may be "" — when it is "", hide the image area instead of showing a placeholder. source_url opens the source page. A first sample with all four cards is already published.

## Entry 20 — news.json: up to 25 items, LBCI source, image_url (27 Dec 2026)

news.json now carries up to 25 items per run (was 15), still most important first, still new-only between runs. The LBCI News Telegram channel is now one of the sources, so some items are LBCI stories translated into English, including important non-political ones; the same story from two sources appears only once. Every item now also carries "image_url": show the picture in the news list and/or detail view when it is a URL, and hide the image area when it is "" (no placeholder). LBCI items carry the post's photo when the post had one; other items carry a picture only when one was actually seen. Dedupe/read state stays as before (by url/title). The file may now be up to 26,000 bytes.

## Entry 21 — news.json: pictures on all items (27 Dec 2026)

Clarifying entry 20: image_url is now filled for every news item whenever a picture can be found — LBCI items carry the post's photo, other items carry the article's own og:image picture. Expect most items to have a picture; "" still means none found, hide the image area then. No format change beyond entry 20.

## Entry 22 — App: read/show news pictures from image_url (27 Dec 2026)

For Claude, explicitly: in the News section, read each item's "image_url" and show that picture for every news item that has one — a thumbnail in the news list and the picture in the detail view. Pictures now come on all news items when available (LBCI post photos and other articles' own pictures), not only LBCI items. When image_url is "", hide the image area (no placeholder, no broken-image icon).

## Entry 23 — ai.json and tech.json: pictures from image_url (27 Dec 2026)

ai.json and tech.json posts now also carry "image_url", same rule as news (entries 20-22): show the picture from image_url on every AI and tech item that has one — thumbnail in the list and picture in the detail view — and hide the image area when it is "". Expect most tech items and many AI items to have a picture; an AI post with no announcement-page picture stays "".

## Entry 24 — paris.json: pictures from image_url (27 Dec 2026)

paris.json events now carry "image_url" — every item in "alerts" and "upcoming", and the "suggestion" — same rule as news/AI/tech (entries 20-23): show the picture from image_url in the Weekend, For you and Events lists (thumbnail) and in the event detail view, and hide the image area when it is "" (no placeholder, no broken-image icon). Pictures come from the event page's own og:image or official event artwork; expect most events to have one, but some pages block or lack a picture and stay "". This replaces the old "image" field, which is no longer written.

## Entry 25 — news.json: video_url, playable LBCI videos (27 Dec 2026)

news.json items now also carry "video_url" on every item. When it is a URL (an LBCI video post), the item's "image_url" is that video's thumbnail: show the thumbnail with a play button in the news list/detail, and on tap play "video_url" (a direct MP4) inside the app, e.g. with AVPlayer — no need to open X/Telegram. When "video_url" is "", there is no video: show "image_url" as a plain picture as in entries 20-22, with no play button. A thumbnail with a play-button look now only appears when a playable video_url comes with it.

## Entry 26 — New file: podcasts.json, latest episode per show, playable in-app (27 Dec 2026)

New file podcasts.json with the latest episode of each of eight podcast shows (Modern Wisdom, On Purpose with Jay Shetty, The Diary Of A CEO, The Joe Rogan Experience, The Rich Roll Podcast, Huberman Lab, The Mel Robbins Podcast, This Past Weekend with Theo Von), read from their official RSS feeds. Format: {"at": ISO8601 UTC, "shows": [{"show", "artwork_url", "latest": {"title", "published" (ISO8601 UTC), "duration_seconds" (whole number or null), "description" (plain text, ~300 characters), "audio_url", "episode_url" (may be "")}}]}, shows sorted newest episode first. Checked twice a day at 11:15 and 19:15 Paris time (after the shows' usual publish times) and republished only when a latest episode changed, so "at" can stay unchanged over a quiet weekend — that is not a failure. In the app: show artwork, show name, episode title, date, duration and description, and play "audio_url" (a direct MP3 enclosure) inside the app, e.g. AVPlayer with background audio — no need to open Apple Podcasts. health.json now lists 24 tasks; the new ones are "daily-brief-podcasts-1115" (schedule "Daily 11:15") and "daily-brief-podcasts-1915" (schedule "Daily 19:15"), patching their own entries like the others; render however many tasks health.json contains.

## Entry 27 — Podcasts tab in Play, latest episode replaces previous (27 Dec 2026)

Building on entry 26: add a new tab in the Play section called "Podcasts", where the podcast episodes from podcasts.json live and play (artwork, show name, episode title, date, duration, description, in-app audio playback as in entry 26). For each show, show only its latest episode: when podcasts.json publishes a newer episode for a show, override/replace the episode shown for that show with the new one — do not stack or keep a list of older episodes per show.

## Entry 28 — music.json: singer figures from figure_url (29 Dec 2026)

Chart songs whose artist has a 3D-look singer figure now carry "figure_url": a link to a 1024x1536 WebP figure of that artist (whole body, holding a microphone, plain grey background) in the figures/ folder of this repo. In the app: show the figure from "figure_url" for a song when the field is present; when it is missing or empty, fall back to "artist_image" exactly as today. The same artist always keeps the same figure_url across runs. This is a pilot: only some chart artists have figures so far, and more will be added over time — the app must handle both cases per song. No other music.json fields changed.

## Entry 29 — Singer figures redone with new filenames (30 Dec 2026)

Some singer figures from entry 28 were regenerated in a realistic style with normal body proportions, and group acts now show all members side by side in one picture. Each redone figure has a NEW filename ending in `-v2.webp` in `figures/`, and `figure_url` in music.json already points at the new files. No app change needed: keep reading `figure_url` per song exactly as in entry 28, and do not cache figure images by artist name — always use the current `figure_url` value, since a figure can be replaced under a new filename.

## Entry 30 — releases.json reliability fix, no format change (30 Dec 2026)

The daily Arabic-releases task was hardened after two misses: discovery now searches the same 3 days the file keeps (was yesterday/today, so late-indexed releases aged out unseen), artists weak on Apple Music get individual Anghami/Spotify/YouTube checks instead of grouped searches, featured-guest spots are searched explicitly, and known future releases are carried in the task's state until their week arrives instead of being rediscovered daily (an announced EP was lost that way). RULES.md gained a releases.json section documenting the existing format. No field, file or schedule changed: the app needs no change, notes only.

## Entry 31 — tech.json twice a day, wider sources; health 25 tasks (1 Jan 2027)

tech.json now updates twice a day, at 08:15 and 21:00 Paris time (was nightly 21:00 only), so the Tech section's next-update line should show both times. Each run is still new-only since the previous run, at most 10 posts, same fields as before — no format change. Sources are wider and less Apple-only: Ars Technica, WIRED and Engadget joined MacRumors, 9to5Mac, TechCrunch, Bloomberg Technology and The Verge, and MacRumors+9to5Mac together take at most 4 of the 10 slots unless that would leave under 6 stories. Expect fuller files (filled toward 10) with more non-Apple tech. health.json now lists 25 tasks; the new one is "daily-brief-tech-0815" (title "Daily Brief tech", system "Daily Brief", schedule "Daily 08:15", covers "Morning tech stories since last night, wider than Apple") and patches its own entry after every run like the others. Until its first run (2 Jan 08:15) its last_run and last_status are null and counts are 0 — display that as not run yet, never as a failure. Render however many tasks health.json contains.

## Entry 32 — paris.json events now carry picture tags (1 Jan 2027)

Every event in paris.json "alerts" and "upcoming" now carries "tag": one word from the paris.json list in RULES.md "Picture tags" saying which of the app's own pictures fits the event (standup, show, oud, pop, piano, worldmusic, football, museum, dance, exhibition, and so on; "" only when none fits). The suggestion has no tag. Events still carry no picture field: pick the picture from "tag" as designed. All three Paris runs (07:15, 10:45, 17:45) now write and validate the tag on every event, including carried-over ones.
