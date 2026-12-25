# daily-brief-feed

News headlines, links to public posts, song charts, events in Paris and PlayStation games, as JSON files for a personal app. Written by scheduled tasks.

`RULES.md` says what the files must contain. After each push, `check.py` compares them with the rules and writes `REPORT.md`.

`days/<day>.json` is the whole day in one file, for the app's evening magazine: `magazine.py` gathers it from the history of the files above, from 20:00 Paris time on, and keeps the last 7 days. It holds every chart song or top game that is new, up or down, the releases that reached the list that day (also up to three days late), and that day's On this day and idea.

`france.json` is updated daily at 07:00 Paris time: one fun fact about French culture, one hidden gem to visit in France or Europe, one unsolved mystery and one dark-history story, each with a picture when one is available.
