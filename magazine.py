#!/usr/bin/env python3
"""Gathers what all the runs of one day wrote into days/<day>.json, for the evening magazine of the app.

News, AI and Tech only hold what is new since the run before, so the morning's stories are gone by the evening.
They are all in the history of this repository: this reads every version of the day, without any AI.
Run by .github/workflows/magazine.yml in the evening. By hand: python3 magazine.py --day 2026-12-23
"""
import argparse
import json
import re
import subprocess
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")
KEPT = 7  # days
# The last run of these is at 21:00: one that has not come since this time is still awaited
EVENING = {"news.json": "News", "ai.json": "AI", "tech.json": "Tech"}
SINCE = (20, 30)
COMMON = set("the a an and or of in on at to for from by with as after before over under into is are was were be has have had it its his her their this that "
             "new says said say more than up down out off about first last year years day days people france french paris amid against will would could may "
             "le la les de du des et en un une".split())


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def versions(file, start, end):
    """(when, data) of each version of a file from `start` to before `end`, oldest first, and the last one before `start`."""
    before, found = None, []
    for line in git("log", "--format=%H %cI", "--", file).splitlines():
        commit, when = line.split()
        when = datetime.fromisoformat(when).astimezone(PARIS)
        if when >= end:
            continue
        try:
            data = json.loads(git("show", f"{commit}:{file}"))
        except (subprocess.CalledProcessError, ValueError):
            continue  # removed, or broken for a moment
        if not isinstance(data, dict):
            continue
        if when < start:
            before = data
            break
        found.append((when, data))
    return before or {}, found[::-1]


def items(data, key):
    value = data.get(key)
    return [x for x in value if isinstance(x, dict) and isinstance(x.get("title"), str) and x["title"].strip()] if isinstance(value, list) else []


def words(*texts):
    text = unicodedata.normalize("NFD", " ".join(t for t in texts if isinstance(t, str)))
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    return {w[:6] for w in re.findall(r"[a-z]{3,}", text) if w not in COMMON}


def same_story(a, b):
    """Two reports of one story: the same link, or titles and notes that share most of their words."""
    if a.get("url") and a.get("url") == b.get("url"):
        return True
    ta, tb = words(a["title"]), words(b["title"])
    na, nb = ta | words(a.get("note")), tb | words(b.get("note"))
    if not ta or not tb:
        return False
    return len(ta & tb) >= 2 and len(na & nb) >= 0.4 * min(len(na), len(nb))


def news(found):
    """Each story once, in its latest words. The best place it had in a run counts, and a story that comes back in a later run is a big one."""
    all_, run, last = [], -1, None
    for when, data in found:
        # A file published again a moment later is the same run
        if last is None or when - last > timedelta(hours=1):
            run += 1
        last = when
        for place, item in enumerate(items(data, "items")):
            old = next((s for s in all_ if same_story(s["item"], item)), None)
            if old:
                old.update(item=item, place=min(old["place"], place), run=run)
                old["runs"].add(run)
            else:
                all_.append({"item": item, "place": place, "run": run, "runs": {run}})
    all_.sort(key=lambda s: (s["place"] - 3 * (len(s["runs"]) - 1) - (1 if s["item"].get("kind") in ("Breaking", "Death") else 0), -s["run"]))
    return [s["item"] for s in all_][:45]  # three runs of 15: none is left out


def once(found, key):
    """All items of the day, the newest run first, each once."""
    seen, out = set(), []
    for _, data in reversed(found):
        for item in items(data, key):
            mark = item.get("url") or item["title"].lower()
            if mark not in seen:
                seen.add(mark)
                out.append(item)
    return out


def paris(before, found):
    if not found:
        return []
    old, now, out = items(before, "alerts") + items(before, "upcoming"), items(found[-1][1], "alerts"), []
    if not old:
        return []
    for e in now:
        if e.get("dormant"):
            continue
        was = next((o for o in old if o["title"] == e["title"] and o.get("day") == e.get("day")), None)
        moved = None if was else next((o for o in old if o["title"] == e["title"] and o.get("venue") == e.get("venue")), None)
        if moved and moved.get("day"):
            # A second date of a show is not a move: then the first is still there
            still = any(n["title"] == e["title"] and n.get("day") == moved["day"] for n in now + items(found[-1][1], "upcoming"))
            out.append({**e, "change": "date" if still else "moved", "was": moved["day"]})
        elif not was:
            out.append({**e, "change": "new"})
        elif was.get("status") != e.get("status") and e.get("status") in ("On sale", "Selling fast", "Sold out"):
            out.append({**e, "change": {"On sale": "sale", "Selling fast": "fast", "Sold out": "out"}[e["status"]]})
    return out


def music(before, found):
    if not found:
        return []
    old = {c.get("category"): items(c, "songs") for c in before.get("charts") or [] if isinstance(c, dict)}
    out = []
    for chart in found[-1][1].get("charts") or []:
        songs, was = items(chart, "songs"), old.get(chart.get("category"))
        if not songs or not was:
            continue
        name = lambda s: (s["title"].lower(), str(s.get("artist")).lower())
        ranks = {name(s): s.get("rank") for s in was}
        climbers = [{**s, "from": ranks[name(s)]} for s in songs if name(s) in ranks and ranks[name(s)] - s["rank"] >= 3]
        fresh = [s for s in songs if name(s) not in ranks]
        first = songs[0] if name(songs[0]) != name(was[0]) else None
        # Every song that is new (from 0), up or down
        moved = [{**s, "from": ranks.get(name(s), 0)} for s in songs if ranks.get(name(s)) != s.get("rank")]
        if moved:
            out.append({"category": chart["category"], "first": first, "was": was[0] if first else None,
                        "climbers": sorted(climbers, key=lambda s: s["rank"] - s["from"])[:3], "fresh": fresh[:5], "moved": moved})
    return out


def playstation(before, found):
    if not found or not before:
        return {}
    now, out = found[-1][1], {}
    name = lambda g: g["title"].lower()
    old = {name(g): g for g in items(before, "upcoming")}
    out["new"] = [g for g in items(now, "upcoming") if name(g) not in old][:8]
    out["dated"] = [{**g, "was": old[name(g)].get("release") or old[name(g)].get("window") or ""} for g in items(now, "upcoming")
                    if name(g) in old and g.get("release") and g["release"] != old[name(g)].get("release")][:8]
    # Announced for next month, then again on the day they can be claimed; what joined Extra
    was = {key: {name(g) for g in items(before, key)} for key in ("monthly_games", "announced_next", "extra_catalog")}
    known = {"announced_next": was["announced_next"] | was["monthly_games"], "monthly_games": was["monthly_games"], "extra_catalog": was["extra_catalog"]}
    out["plus"] = [{**g, "list": key} for key in known for g in items(now, key) if name(g) not in known[key]][:24]
    # The top 10: a new number one, what came in and what rose
    top, old_top = items(now, "top_games"), items(before, "top_games")
    if top and old_top:
        if name(top[0]) != name(old_top[0]):
            out["first"] = {**top[0], "was": old_top[0]["title"]}
        ranks = {name(g): n for n, g in enumerate(old_top, 1)}
        out["chart"] = [{**g, "rank": n, "from": ranks.get(name(g), 0)} for n, g in enumerate(top, 1) if n != ranks.get(name(g))]
    return {k: v for k, v in out.items() if v}


def releases(before, found, day):
    """Releases dated that day, and those that only reached the list that day, a few days after their date."""
    latest = found[-1][1] if found else before
    mark = lambda r: (r["title"].lower(), str(r.get("artist")).lower())
    had = {mark(r) for r in items(before, "releases")}
    since = (day - timedelta(days=3)).isoformat()
    return [r for r in items(latest, "releases")
            if r.get("day") == day.isoformat() or before and mark(r) not in had and since <= str(r.get("day")) < day.isoformat()]


def of_day(before, found, date):
    """The version of a daily file that is about this day, or nothing."""
    latest = found[-1][1] if found else before
    return latest if latest.get("date") == date else None


def edition(day, now):
    start = datetime(day.year, day.month, day.day, tzinfo=PARIS)
    end = min(datetime.combine(day + timedelta(days=1), datetime.min.time(), PARIS), now + timedelta(seconds=1))
    read = {f: versions(f, start, end) for f in ("news.json", "ai.json", "insights.json", "tech.json", "paris.json", "music.json", "releases.json", "playstation.json", "onthisday.json", "idea.json")}
    due = start.replace(hour=SINCE[0], minute=SINCE[1])
    return {
        "day": day.isoformat(),
        "waiting": [name for file, name in EVENING.items() if not any(when >= due for when, _ in read[file][1])],
        "news": news(read["news.json"][1]), "ai": once(read["ai.json"][1], "posts")[:30], "insights": once(read["insights.json"][1], "items")[:12],
        "tech": once(read["tech.json"][1], "posts")[:10], "paris": paris(*read["paris.json"]), "music": music(*read["music.json"]),
        "releases": releases(*read["releases.json"], day), "playstation": playstation(*read["playstation.json"]),
        "onthisday": of_day(*read["onthisday.json"], day.strftime("%m-%d")), "idea": of_day(*read["idea.json"], day.isoformat()),
    }


def main():
    ask = argparse.ArgumentParser()
    ask.add_argument("--day", help="YYYY-MM-DD; without it, today in Paris, and only in the evening")
    ask.add_argument("--out", default="days")
    given, now = ask.parse_args(), datetime.now(PARIS)
    if not given.day and now.hour < 20:
        return print("Too early for a magazine")
    day = datetime.strptime(given.day, "%Y-%m-%d").date() if given.day else now.date()
    folder = Path(given.out)
    folder.mkdir(exist_ok=True)
    file, made = folder / f"{day.isoformat()}.json", edition(day, now)
    # The time is only new when something else is, so that nothing is published twice
    try:
        old = json.loads(file.read_text(encoding="utf-8"))
        old.pop("at", None)
    except (OSError, ValueError, AttributeError):
        old = None
    if old != made:
        at = datetime.now(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")
        file.write_text(json.dumps({"at": at, **made}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for old_file in folder.glob("????-??-??.json"):
        if old_file.stem <= (now.date() - timedelta(days=KEPT)).isoformat():
            old_file.unlink()
    print(file, {k: len(v or ()) for k, v in made.items() if k != "day"})


if __name__ == "__main__":
    main()
