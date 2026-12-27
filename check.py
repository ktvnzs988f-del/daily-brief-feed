#!/usr/bin/env python3
"""Checks the data files against RULES.md and writes REPORT.md. Runs after each push, and once a day with --daily.

--daily also opens the links and looks for files that are no longer updated.
Ends with 1, so that GitHub sends an email, when a file cannot be read or is too old.
"""
import json
import re
import subprocess
import sys
import unicodedata
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

# The longest time between two updates, in hours
FILES = {"news.json": 26, "ai.json": 26, "music.json": 26, "paris.json": 26, "paris-history.json": 26,
         "playstation.json": 76, "tech.json": 26, "france.json": 26, "podcasts.json": 120}  # PlayStation runs on Monday, Wednesday and Friday
NEW = {"tech.json"}  # may still be missing, until its first run
TECH = ["rumor", "launch", "platform", "company"]
WINDOW = r"(?:(?:Early|Spring|Mid|Summer|Autumn|Late|Winter) )?20\d\d"
FRANCE = {"fun_fact": ["title", "text", "source_url"], "hidden_gem": ["name", "place", "country", "text", "url"],
          "unsolved_mystery": ["title", "text", "source_url"], "dark_history": ["title", "text", "source_url"]}
MOST = 40  # games in `upcoming`
STATUS = ["Announced", "On sale", "Selling fast", "Sold out"]
DEAD = "Link does not open: "


class Report:
    def __init__(self):
        self.fix, self.check, self.broken = [], [], False


def text(value):
    return value.strip() if isinstance(value, str) else ""


def name(value):
    """A title from the data, safe to show on one line."""
    return re.sub(r"[\s`<>\[\]*_#|]+", " ", text(value)).strip()[:80] or "an item without a title"


def is_day(value):
    try:
        return bool(re.fullmatch(r"\d{4}-\d\d-\d\d", value)) and bool(datetime.strptime(value, "%Y-%m-%d"))
    except (TypeError, ValueError):
        return False


def is_release(value):
    return is_day(value) or (isinstance(value, str) and is_day(value + "-01"))


def moment(value):
    try:
        time = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return time if time.tzinfo else None
    except (AttributeError, ValueError):
        return None


def plain(title):
    letters = unicodedata.normalize("NFKD", title).casefold()
    return "".join(c for c in letters if c.isalnum())


def same(a, b):
    """The same game, whatever its signs, and with or without its subtitle; as the app does it."""
    main = lambda t: re.split(r":|\s[-–—(]", t)[0] or t
    return plain(a) in (plain(b), plain(main(b))) or plain(main(a)) == plain(b)


def items(data, key, report, fields, empty=False):
    """The items of a list. `fields` must be there and filled in."""
    found = data.get(key)
    if not isinstance(found, list):
        report.fix.append(f"`{key}` is missing or is not a list")
        return []
    if not found and not empty:
        report.fix.append(f"`{key}` is empty")
    good, seen = [], set()
    for item in found:
        if not isinstance(item, dict) or not text(item.get("title")):
            report.fix.append(f"`{key}` has an item without a title")
            continue
        missing = [f for f in fields if not text(item.get(f))]
        if missing:
            report.fix.append(f"{name(item['title'])} (`{key}`): no {', '.join(missing)}")
        if text(item.get("url")) and not text(item["url"]).startswith("https://"):
            report.fix.append(f"{name(item['title'])} (`{key}`): the url does not start with https://")
        mark = (plain(text(item["title"])) or text(item["title"]), text(item.get("day")), text(item.get("artist")))
        if mark in seen:
            report.fix.append(f"{name(item['title'])} is in `{key}` twice")
        seen.add(mark)
        good.append(item)
    return good


def days(found, key, field, report):
    for item in found:
        if text(item.get(field)) and not is_day(text(item[field])):
            report.fix.append(f"{name(item['title'])} (`{key}`): {field} is not YYYY-MM-DD")


def ranks(found, where, report):
    if [i.get("rank") for i in found] != list(range(1, len(found) + 1)):
        report.fix.append(f"{where}: the ranks do not go 1, 2, 3…")


def news(data, today, report, past):
    found = items(data, "items", report, ["day", "kind", "url"])
    days(found, "items", "day", report)
    if len(found) > 25:
        report.fix.append(f"`items` has {len(found)} stories; the app shows 25")
    for item in found:
        if not text(item.get("details")):
            report.fix.append(f"{name(item['title'])} (`items`): no details")
        image = item.get("image_url")
        if image is not None and (not isinstance(image, str) or image and not image.startswith("https://")):
            report.fix.append(f"{name(item['title'])} (`items`): image_url must start with https://, or be \"\"")
        video = item.get("video_url")
        if video is not None and (not isinstance(video, str) or video and not video.startswith("https://")):
            report.fix.append(f"{name(item['title'])} (`items`): video_url must start with https://, or be \"\"")
        if text(item.get("url")).startswith("https://x.com/search"):
            report.check.append(f"{name(item['title'])}: the url is an X search. Use the exact post, or an article")


def image_url(item, key, report, required=False):
    if "image_url" not in item:
        if required:
            report.fix.append(f"{name(item['title'])} (`{key}`): no image_url; every item carries image_url, \"\" when no picture was found")
        return
    image = item.get("image_url")
    if not isinstance(image, str) or image and not image.startswith("https://"):
        report.fix.append(f"{name(item['title'])} (`{key}`): image_url must start with https://, or be \"\"")

def ai(data, today, report, past):
    found = items(data, "posts", report, ["day", "who", "url"], empty=True)
    days(found, "posts", "day", report)
    if len(found) > 100:
        report.fix.append(f"`posts` has {len(found)} posts; the app shows 100")
    for post in found:
        if text(post.get("url")).startswith("https://") and not text(post["url"]).startswith("https://x.com/"):
            report.fix.append(f"{name(post['title'])}: the url is not on https://x.com/")
        if not text(post.get("details")):
            report.fix.append(f"{name(post['title'])} (`posts`): no details")
        image_url(post, "posts", report)


def tech(data, today, report, past):
    found = items(data, "posts", report, ["day", "kind", "source", "note", "details", "simple", "url"], empty=True)
    days(found, "posts", "day", report)
    if len(found) > 10:
        report.fix.append(f"`posts` has {len(found)} stories; at most 10")
    for post in found:
        title, kind = f"{name(post['title'])} (`posts`)", text(post.get("kind"))
        if kind and kind not in TECH:
            report.fix.append(f"{title}: kind must be one of {', '.join(TECH)}")
        if (kind == "rumor") != text(post["title"]).startswith("Rumored: "):
            report.fix.append(f"{title}: a rumor, and only a rumor, has a title that starts with \"Rumored: \"")
        if kind == "rumor" and text(post.get("simple")) and not text(post["simple"]).startswith("Unconfirmed:"):
            report.fix.append(f"{title}: `simple` of a rumor starts with \"Unconfirmed:\"")
        if is_day(text(post.get("day"))) and text(post["day"]) > today:
            report.fix.append(f"{title}: day is in the future")
        image_url(post, "posts", report)


def music(data, today, report, past):
    charts = data.get("charts")
    if not isinstance(charts, list) or not charts:
        report.fix.append("`charts` is missing or empty")
        return
    for chart in charts:
        if not isinstance(chart, dict) or not text(chart.get("category")) or not text(chart.get("source")):
            report.fix.append("A chart has no category or source")
            continue
        own = Report()
        ranks(items(chart, "songs", own, ["artist"]), "`songs`", own)
        report.fix += [f"Chart {name(chart['category'])}: {line}" for line in own.fix]


def paris(data, today, report, past):
    alerts = items(data, "alerts", report, ["announced", "kind", "status", "url"], empty=True)
    upcoming = items(data, "upcoming", report, ["day", "kind", "status", "url"], empty=True)
    if not alerts and not upcoming:
        report.fix.append("Both `alerts` and `upcoming` are empty")
    days(alerts, "alerts", "announced", report)
    for key, found in (("alerts", alerts), ("upcoming", upcoming)):
        days(found, key, "day", report)
        for event in found:
            title = f"{name(event['title'])} (`{key}`)"
            if text(event.get("status")) and text(event["status"]) not in STATUS:
                report.fix.append(f"{title}: status must be one of {', '.join(STATUS)}")
            if text(event.get("time")) and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", text(event["time"])):
                report.fix.append(f"{title}: time is not HH:MM")
            if is_day(text(event.get("day"))) and text(event["day"]) < today:
                report.fix.append(f"{title}: the day is over")
            if is_day(text(event.get("announced"))) and text(event["announced"]) > today:
                report.fix.append(f"{title}: announced is in the future")
            if not text(event.get("details")):
                report.fix.append(f"{title}: no details")
            for field in ("image_url", "image"):
                if field in event:
                    report.fix.append(f"{title}: remove `{field}`; Paris events carry no pictures, the app chooses its own")
            if text(event.get("onsale")) and not re.fullmatch(r"\d{4}-\d\d-\d\d(T([01]\d|2[0-3]):[0-5]\d)?", text(event["onsale"])):
                report.fix.append(f"{title}: onsale is not YYYY-MM-DD or YYYY-MM-DDTHH:MM")
    picked = {(text(e.get("title")), text(e.get("day"))) for e in alerts + upcoming if e.get("pick") is True}
    if len(picked) > 10:
        report.fix.append(f"{len(picked)} events have `pick`; at most 10")
    for event in alerts:
        title = f"{name(event['title'])} (`alerts`)"
        dormant_flag(event, title, report)
    for event in upcoming:
        if "dormant" in event:
            report.fix.append(f"{name(event['title'])} (`upcoming`): only `alerts` carry `dormant`")
    dormant = sum(e.get("dormant") is True for e in alerts)
    if dormant > 10:
        report.fix.append(f"{dormant} events are dormant; at most 10")
    if len(alerts) - dormant > 20:
        report.fix.append(f"`alerts` has {len(alerts) - dormant} active events; at most 20")
    idea = data.get("suggestion")
    if not isinstance(idea, dict) or not text(idea.get("title")):
        report.fix.append("`suggestion` is missing")
    else:
        for field in ("image_url", "image"):
            if field in idea:
                report.fix.append(f"`suggestion`: remove `{field}`; Paris events carry no pictures, the app chooses its own")


def dormant_flag(event, title, report):
    if not isinstance(event.get("dormant"), bool):
        report.fix.append(f"{title}: `dormant` must be true or false")
    elif event["dormant"] and event.get("pick") is not False:
        report.fix.append(f"{title}: a dormant event has `pick` false")


def paris_history(data, today, report, past):
    found = data.get("items")
    if not isinstance(found, list):
        report.fix.append("`items` is missing or is not a list")
        return
    if len(found) > 80:
        report.fix.append(f"`items` has {len(found)}; at most 80")
    oldest = (datetime.strptime(today, "%Y-%m-%d") - timedelta(days=30)).strftime("%Y-%m-%d")
    seen, order = set(), []
    for item in found:
        if not isinstance(item, dict) or not text(item.get("title")):
            report.fix.append("`items` has an item without a title")
            continue
        title, section, archived = name(item["title"]), text(item.get("section")), text(item.get("archived"))
        if section not in ("alerts", "upcoming", "suggestion"):
            report.fix.append(f"{title}: section must be alerts, upcoming or suggestion")
        if section == "alerts":
            dormant_flag(item, title, report)
        elif "dormant" in item:
            report.fix.append(f"{title}: only an item from `alerts` carries `dormant`")
        for field in ("image_url", "image"):
            if field in item:
                report.fix.append(f"{title}: remove `{field}`; Paris events carry no pictures, the app chooses its own")
        if not is_day(archived):
            report.fix.append(f"{title}: archived is not YYYY-MM-DD")
        else:
            order.append(archived)
            if archived < oldest:
                report.fix.append(f"{title}: archived more than 30 days ago")
            elif archived > today:
                report.fix.append(f"{title}: archived is in the future")
        mark = (plain(text(item["title"])) or text(item["title"]), text(item.get("day")), plain(text(item.get("venue"))))
        if mark in seen:
            report.fix.append(f"{title} is in `items` twice")
        seen.add(mark)
    if order != sorted(order, reverse=True):
        report.fix.append("`items` is not newest first")


def playstation(data, today, report, past):
    month = text(data.get("month"))
    last = (datetime.strptime(today[:7], "%Y-%m") - timedelta(days=1)).strftime("%Y-%m")
    if month not in (today[:7], last):
        report.fix.append("`month` is not this month, as YYYY-MM")
    for key in ("monthly_games", "announced_next", "extra_catalog"):
        items(data, key, report, ["platform", "url"], empty=key == "announced_next")
    ranking = items(data, "top_games", report, ["url"])
    ranks(ranking, "`top_games`", report)
    top(ranking, report, past)
    upcoming = items(data, "upcoming", report, ["platform", "url"])
    days(upcoming, "upcoming", "announced", report)
    if len(upcoming) > MOST:
        report.fix.append(f"`upcoming` has {len(upcoming)} games; at most {MOST}")
    for game in upcoming:
        title, release, announced = name(game["title"]), text(game.get("release")), text(game.get("announced"))
        if release and not is_release(release):
            report.fix.append(f"{title}: release is not YYYY-MM-DD or YYYY-MM")
        elif release and release < today[:len(release)]:
            report.fix.append(f"{title}: already out, remove it from `upcoming`")
        window, years = text(game.get("window")), re.findall(r"\b20\d\d\b", text(game.get("note")))
        if window and not re.fullmatch(WINDOW, window):
            report.fix.append(f"{title}: window is not like 2027 or Summer 2027")
        elif window and not release and window[-4:] < today[:4]:
            report.fix.append(f"{title}: window is over")
        elif not window and not release and any(y > today[:4] for y in years):
            report.check.append(f"{title}: the note tells a year to come. Put it in `window`")
        if not announced:
            report.check.append(f"{title}: no announced date. Look for the day it was first announced")
        elif is_day(announced) and announced > today:
            report.fix.append(f"{title}: announced is in the future")
        if text(game.get("platform")) and not re.search(r"PS[45]", text(game["platform"])):
            report.fix.append(f"{title}: platform names no PS5 or PS4")

    # A game of the last weeks that is gone too early; how it was when last seen decides.
    known = []
    for old in past:
        for game in old.get("upcoming") if isinstance(old.get("upcoming"), list) else []:
            if isinstance(game, dict) and text(game.get("title")) and not any(same(text(game["title"]), text(k["title"])) for k in known):
                known.append(game)
    fortnight = (datetime.strptime(today, "%Y-%m-%d") - timedelta(days=14)).strftime("%Y-%m-%d")
    for game in known:
        title, release, announced = text(game["title"]), text(game.get("release")), text(game.get("announced"))
        if any(same(title, text(g["title"])) for g in upcoming):
            continue
        if is_release(release) and release >= today[:len(release)]:
            report.check.append(f"{name(title)} is gone from `upcoming`, but it comes out {release}. Put it back, unless it was cancelled or is not confirmed for PS5 or PS4")
        elif is_day(announced) and announced > fortnight and len(upcoming) < MOST:
            report.check.append(f"{name(title)} is gone from `upcoming`, but it was announced {announced}. Keep new games for 14 days, unless it is not confirmed for PS5 or PS4")


def is_french(game):
    return isinstance(game, dict) and bool(re.match(r"https://(store|www)\.playstation\.com/fr-fr/", text(game.get("url"))))


def top(found, report, past):
    """The ranking of the French store: its links show where a list comes from."""
    lists = [(old["commit"], old["top_games"]) for old in past if isinstance(old.get("top_games"), list) and old["top_games"]]
    commit, last = next(((c, games) for c, games in lists if all(map(is_french, games))), ("", []))
    foreign = [name(game["title"]) for game in found if text(game.get("url")) and not is_french(game)]
    if foreign:
        where = f". The last French list is in commit {commit}" if commit else ""
        report.fix.append(f"`top_games` is not the ranking of the French PlayStation Store: no /fr-fr/ link for {', '.join(foreign)}{where}")
    elif last and len(found) >= 4:
        new = [g for g in found if not any(same(text(g["title"]), text(old.get("title"))) for old in last)]
        if len(new) > len(found) / 2:
            report.check.append(f"`top_games`: {len(new)} of {len(found)} games are new since commit {commit}. Is it still the ranking of the French PlayStation Store?")


def france(data, today, report, past):
    for key, fields in FRANCE.items():
        card = data.get(key)
        if not isinstance(card, dict):
            report.fix.append(f"`{key}` is missing")
            continue
        missing = [f for f in fields if not text(card.get(f))]
        if missing:
            report.fix.append(f"`{key}`: no {', '.join(missing)}")
        link, image = text(card.get(fields[-1])), card.get("image_url")
        if link and not link.startswith("https://"):
            report.fix.append(f"`{key}`: {fields[-1]} does not start with https://")
        if not isinstance(image, str) or image and not image.startswith("https://upload.wikimedia.org/"):
            report.fix.append(f"`{key}`: image_url must be on https://upload.wikimedia.org/, or \"\"")
        # Another version of the same day is not a repeat
        title = text(card.get(fields[0]))
        for old in past:
            at, was = moment(old.get("at")), old.get(key)
            day = at and at.astimezone(ZoneInfo("Europe/Paris")).strftime("%Y-%m-%d")
            if title and day and day < today and isinstance(was, dict) and plain(text(was.get(fields[0]))) == plain(title):
                report.fix.append(f"`{key}`: {name(title)} was already there on {day}. No repeat within 180 days")
                break
    if len(json.dumps(data, ensure_ascii=False, indent=2).encode()) >= 16000:
        report.fix.append("The file is 16,000 bytes or more")


def podcasts(data, today, report, past):
    shows = data.get("shows")
    if not isinstance(shows, list) or not shows:
        report.fix.append("`shows` is missing or empty")
        return
    seen = set()
    for entry in shows:
        if not isinstance(entry, dict):
            report.fix.append("a show entry is not an object")
            continue
        show = text(entry.get("show"))
        if not show or show in seen:
            report.fix.append(f"show {name(show)} is missing or repeated")
        seen.add(show)
        art = entry.get("artwork_url")
        if not isinstance(art, str) or art and not art.startswith("https://"):
            report.fix.append(f"{name(show)}: artwork_url must be https:// or \"\"")
        latest = entry.get("latest")
        if not isinstance(latest, dict):
            report.fix.append(f"{name(show)}: `latest` is missing")
            continue
        if not text(latest.get("title")):
            report.fix.append(f"{name(show)}: latest has no title")
        if not moment(text(latest.get("published"))):
            report.fix.append(f"{name(show)}: published is not a moment")
        dur = latest.get("duration_seconds")
        if dur is not None and not (isinstance(dur, int) and dur > 0):
            report.fix.append(f"{name(show)}: duration_seconds must be a positive whole number or null")
        if not text(latest.get("audio_url")).startswith("https://"):
            report.fix.append(f"{name(show)}: audio_url does not start with https://")
        ep = latest.get("episode_url")
        if not isinstance(ep, str) or ep and not ep.startswith("https://"):
            report.fix.append(f"{name(show)}: episode_url must be https:// or \"\"")
    if len(json.dumps(data, ensure_ascii=False, indent=2).encode()) >= 16000:
        report.fix.append("The file is 16,000 bytes or more")


CHECKS = {"news.json": news, "ai.json": ai, "tech.json": tech, "music.json": music, "paris.json": paris, "paris-history.json": paris_history, "playstation.json": playstation, "france.json": france, "podcasts.json": podcasts}


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def history(file):
    """The versions of the last 30 days, the newest first, without the one of now. Each knows its commit."""
    versions = []
    for commit in git("log", "--since=30.days", "--format=%H", "--", file).split()[1:]:
        try:
            data = json.loads(git("show", f"{commit}:{file}"))
        except (subprocess.CalledProcessError, ValueError):
            continue
        if isinstance(data, dict):
            versions.append(data | {"commit": commit[:7]})
    return versions


def links(value):
    """Every link of a file, except to X, which answers the same for every address."""
    if isinstance(value, dict):
        own = [text(value[k]) for k in ("url", "source_url", "image_url") if text(value.get(k)).startswith("https://")]
        return own + [u for v in value.values() for u in links(v)]
    if isinstance(value, list):
        return [u for v in value for u in links(v)]
    return []


def is_dead(url):
    """Only a clear "not found" counts: many sites refuse programs."""
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; link check)"})
        with urllib.request.urlopen(request, timeout=20):
            return False
    except urllib.error.HTTPError as error:
        return error.code in (404, 410)
    except Exception:
        return False


def check(file, now, daily, before):
    report = Report()
    if file in NEW and not Path(file).exists() and not git("log", "-1", "--format=%H", "--", file).strip():
        return report
    try:
        data = json.loads(Path(file).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError
    except (OSError, ValueError):
        report.fix.append("The file is missing or is not valid JSON")
        report.broken = True
        return report
    at = moment(data.get("at"))
    if not at:
        report.fix.append("`at` is not a time like 2026-12-17T17:08:10Z")
    elif at > now + timedelta(minutes=15):
        report.fix.append("`at` is in the future")
    elif daily and now - at > timedelta(hours=FILES[file]):
        report.fix.append(f"Not updated since {at:%Y-%m-%d %H:%M} UTC. Did the task stop?")
        report.broken = True
    # What was right when it was written is right
    today = min(at or now, now).astimezone(ZoneInfo("Europe/Paris")).strftime("%Y-%m-%d")
    CHECKS[file](data, today, report, history(file))
    # Past events keep their old pages, which may be gone: their links are not tried
    urls = sorted({u for u in links({} if file == "paris-history.json" else data) if not re.match(r"https://(www\.)?(x|twitter)\.com/", u) and not re.search(r"[\s`]", u)})
    if daily:
        with ThreadPoolExecutor(8) as pool:
            dead = [u for u, gone in zip(urls, pool.map(is_dead, urls)) if gone]
    else:  # what the last daily check found, while it is still in the file
        dead = [u for u in urls if f"- {DEAD}`{u}`" in before]
    report.fix += [f"{DEAD}`{u}`" for u in dead]
    return report


def main():
    daily, now, out = "--daily" in sys.argv, datetime.now(timezone.utc), Path("REPORT.md")
    before = out.read_text(encoding="utf-8").splitlines() if out.exists() else []
    lines, broken = ["# Report", "", "Written by `check.py` after each push. What to do with it is in `RULES.md`."], False
    for file in FILES:
        report = check(file, now, daily, before)
        broken |= report.broken
        lines += ["", f"## {file}", ""]
        if not report.fix and not report.check:
            lines.append("No problems.")
        for title, found in (("Fix", report.fix), ("Check", report.check)):
            if found:
                lines += [f"**{title}**", ""] + [f"- {line}" for line in dict.fromkeys(found)] + [""]
        while lines[-1] == "":
            lines.pop()
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(out.read_text(encoding="utf-8"))
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
