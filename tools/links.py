#!/usr/bin/env python3
"""Builds placemoir.app/links/, the page the Instagram bio links to, from links/links.json.

Instagram Stories here auto-publish, so they carry no link sticker: they end with "link in
bio". This page is that link. It puts this week's Field Guide and Place of the week first, then
the App Store, Suggest a place and all Field Guides, plus any extra cards a week lists.

links/links.json lists the social weeks, each with its Monday date, the Field Guide city, the
guide's slug, the Place of the week as the place's id in that guide (its anchor on the guide
page), optional parks (the 2027 US National Park of the week: one or two published park guide
slugs, shown as their own card under the city guide) and optional links: extra cards for that week's posts that say "link in bio" (a
release's What's new, say), each with title, text, href (a root-relative site path such as
/whats-new.html#v1-1, no query string), an optional label (the eyebrow) and an optional from
(US Eastern, "2026-12-03T09:00", usually the post's time) so it appears when the post goes out.
A week goes live at 12:00 AM US Eastern on its Monday, or at its own from, and stays until the
next week goes live; the last week stays seven days.

The week, from and links fields, the timing rules and js/links.js are shared with
quipsapp.com/links/ (scripts/build-links.mjs there), so both apps run one system. Each site
adds its own feature on top: here the Field Guide, Place of the week and Park of the week
(city, guide, place, parks),
there the newest Quote Unquote issue. The Monday social review adds each new week, six
weeks ahead, so the page needs no weekly upkeep. Every week is built into the page, hidden,
with its start and end as UTC timestamps; js/links.js shows the one whose window holds the
visitor's clock. Without JavaScript, or when no week
is live, the page shows the standing links and a link to every Field Guide.

    python3 tools/links.py build   # write links/index.html (standard library only)
    python3 tools/links.py check   # validate links/links.json; fail if links/index.html is stale

The page uses the guides' head, header and footer (tools/guides.py) and is noindex: it's a
link page for Instagram, not something to find in search.
"""
import datetime
import html
import json
import sys
import zoneinfo
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import guides  # noqa: E402

SITE = guides.SITE
SOURCE = SITE / "links" / "links.json"
OUTPUT = SITE / "links" / "index.html"
STORE = "https://apps.apple.com/app/placemoir/id6829224969?pt=121730518&amp;ct=bio&amp;mt=8"
SCRIPT = ('    <link rel="stylesheet" href="../css/links.css?v=20261202.1">\n'
          '    <script src="../js/links.js?v=20261201.3" defer></script>\n</head>')
WEEK_FIELDS = {"week", "from", "city", "guide", "place", "parks", "links"}
LINK_FIELDS = {"label", "title", "text", "href", "from"}
# Times in links.json are US Eastern, like the social calendar.
ZONE = zoneinfo.ZoneInfo("America/New_York")

e = html.escape


def load():
    """links.json checked against the guides, as a list of weeks ready to render."""
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    published = {g["slug"]: g for g in guides.load_sources() if g["status"] == "published"}
    problems, weeks, seen = [], [], set()
    previous = None
    for i, week in enumerate(source.get("weeks", [])):
        where = f"weeks[{i}]"
        extra = set(week) - WEEK_FIELDS
        if extra:
            problems.append(f"{where}: unknown field(s) {', '.join(sorted(extra))}")
        missing = {"week", "city", "guide", "place"} - set(week)
        if missing:
            problems.append(f"{where}: missing {', '.join(sorted(missing))}")
            continue
        try:
            monday = datetime.date.fromisoformat(week["week"])
        except ValueError:
            problems.append(f"{where}.week: “{week['week']}” isn't a YYYY-MM-DD date")
            continue
        if monday.weekday() != 0:
            problems.append(f"{where}.week: {monday} is a {monday:%A}, not a Monday")
        if monday in seen:
            problems.append(f"{where}.week: {monday} is listed twice")
        if previous and monday < previous:
            problems.append(f"{where}.week: weeks must be in date order ({monday} comes after {previous})")
        seen.add(monday)
        previous = monday
        guide = published.get(week["guide"])
        if not guide:
            problems.append(f"{where}.guide: “{week['guide']}” isn't a published Field Guide")
            continue
        place = next((p for p in guide["places"] if p["key"] == week["place"]), None)
        if not place:
            problems.append(f"{where}.place: “{week['place']}” isn't a place in {week['guide']}")
            continue
        parks = []
        slugs = week.get("parks", [])
        if "parks" in week and not (isinstance(slugs, list) and 1 <= len(slugs) <= 2
                                    and all(isinstance(x, str) for x in slugs)):
            problems.append(f"{where}.parks: list one or two park guide slugs")
            slugs = []
        for slug in slugs:
            park = published.get(slug)
            if not park:
                problems.append(f"{where}.parks: “{slug}” isn't a published Field Guide")
            elif park.get("kind") != "park":
                problems.append(f"{where}.parks: “{slug}” is a {park.get('kind')} guide, not a park")
            else:
                parks.append(park)
        start = datetime.datetime.combine(monday, datetime.time(), ZONE)
        start, ok = moment(week, "from", start, where, problems)
        if not ok:
            continue
        links = []
        for j, link in enumerate(week.get("links", [])):
            lw = f"{where}.links[{j}]"
            extra = set(link) - LINK_FIELDS
            if extra:
                problems.append(f"{lw}: unknown field(s) {', '.join(sorted(extra))}")
            missing = [k for k in ("title", "text", "href") if not isinstance(link.get(k), str) or not link[k].strip()]
            if missing:
                problems.append(f"{lw}: missing {', '.join(missing)}")
                continue
            check_href(link["href"], lw, problems)
            at, ok = moment(link, "from", None, lw, problems)
            if ok:
                links.append({**link, "at": at})
        weeks.append({"monday": monday, "from": start, "city": week["city"], "guide": guide,
                      "place": place, "parks": parks, "links": links})
    # Each week shows until the next one starts; the last one for seven days.
    for week, after in zip(weeks, weeks[1:] + [None]):
        week["until"] = after["from"] if after else week["from"] + datetime.timedelta(days=7)
        if week["until"] <= week["from"]:
            problems.append(f"week {week['monday']}: starts after the next week does")
        for link in week["links"]:
            if link["at"] and not (week["from"] <= link["at"] < week["until"]):
                problems.append(f"week {week['monday']}: link “{link['title']}” starts outside its week")
    if problems:
        sys.exit(f"{SOURCE.relative_to(SITE)} has {len(problems)} problem(s):\n"
                 + "\n".join(f"• {p}" for p in problems))
    return weeks


def check_href(href, where, problems):
    """A root-relative path to a page in this repo, with no query string (no tracking)."""
    if not href.startswith("/") or href.startswith("//"):
        problems.append(f"{where}.href: “{href}” must be a root-relative site path like /whats-new.html")
        return
    if "?" in href:
        problems.append(f"{where}.href: “{href}” has a query string; links are plain URLs, no tracking")
        return
    path, _, anchor = href.partition("#")
    local = SITE / path.lstrip("/")
    if path.endswith("/"):
        local = local / "index.html"
    if not local.is_file():
        problems.append(f"{where}.href: {path} isn't a page in this repo")
    elif anchor and f'id="{anchor}"' not in local.read_text(encoding="utf-8"):
        problems.append(f"{where}.href: {path} has no #{anchor}")


def moment(week, field, default, where, problems):
    """An Eastern "YYYY-MM-DDTHH:MM" from links.json as an aware datetime (or default)."""
    if field not in week:
        return default, True
    try:
        value = datetime.datetime.fromisoformat(week[field])
    except (TypeError, ValueError):
        problems.append(f"{where}.{field}: “{week[field]}” isn't a YYYY-MM-DDTHH:MM time (US Eastern)")
        return default, False
    if value.tzinfo:
        problems.append(f"{where}.{field}: leave the offset out; times are US Eastern")
        return default, False
    return value.replace(tzinfo=ZONE), True


def stamp(moment):
    return moment.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def week_block(week):
    guide, place, city = week["guide"], week["place"], week["city"]
    start = week["monday"]
    end = start + datetime.timedelta(days=6)
    url = f"../guides/{guide['slug']}/"
    kind = guides.CATEGORIES[place["category"]]
    where = f" · {e(place['locality'])}" if place.get("locality") else ""
    park = ""
    if week["parks"]:
        names = " and ".join(p["title"].split(" from ")[0] for p in week["parks"])
        summaries = " ".join(e(p["summary"]) for p in week["parks"])
        buttons = "\n".join(
            f'                    <a class="btn btn-moss" href="../guides/{e(p["slug"])}/">Open the {e(p["title"].split(" from ")[0])} Field Guide</a>'
            for p in week["parks"])
        park = f'''
                <div class="contact-card card links-park">
                    <p class="eyebrow moss">National Park of the week</p>
                    <h2>{e(names)}</h2>
                    <p>{summaries}</p>
{buttons}
                </div>'''
    extra = ""
    for link in week["links"]:
        when = f' data-from="{stamp(link["at"])}" hidden' if link["at"] else ""
        extra += f'''
                <article class="prompt-card card links-post"{when}>
                    <p class="eyebrow plum">{e(link.get("label") or "This week")}</p>
                    <h3><a href="{e(link['href'])}">{e(link['title'])}</a></h3>
                    <p>{e(link['text'])}</p>
                </article>'''
    return f'''            <section class="links-week" data-from="{stamp(week['from'])}" data-until="{stamp(week['until'])}" aria-labelledby="week-{start.isoformat()}" hidden>
                <div class="contact-card card">
                    <p class="eyebrow moss">This week · <time datetime="{start.isoformat()}">{start:%b} {start.day}</time>–<time datetime="{end.isoformat()}">{end:%b} {end.day}</time></p>
                    <h2 id="week-{start.isoformat()}">{e(guide['title'])}</h2>
                    <p>{e(guide['summary'])}</p>
                    <a class="btn btn-moss" href="{url}">Open the {e(city)} Field Guide</a>
                </div>{park}
                <div class="prompt-grid links-grid">
                <article class="prompt-card card">
                    <p class="eyebrow plum">Place of the week</p>
                    <h3>{e(place['name'])}</h3>
                    <p class="meta">{kind}{where}</p>
                    <p>{e(place['notes'])}</p>
                    <a class="btn btn-soft" href="{url}#{e(place['key'])}">See it in the guide</a>
                </article>
                <article class="prompt-card card">
                    <p class="eyebrow plum">Suggest a place</p>
                    <h3>Know a place in {e(city)}?</h3>
                    <p>Tell me about a place you’d send a friend to, for the {e(city)} guide or any other.</p>
                    <a class="btn btn-soft" href="../guides/suggest/">Suggest a place for the {e(city)} guide</a>
                </article>{extra}
                </div>
            </section>'''


def render(weeks):
    blocks = "\n".join(week_block(w) for w in weeks)
    body = f'''        <div class="wrap links">
            <header class="page-head">
                <p class="eyebrow moss">Placemoir links</p>
                <h1>Where you went, and what you really thought.</h1>
                <p>Placemoir is a field journal for places, on iPhone and iPad. Here’s this week’s Field Guide, the app, and a way to suggest a place.</p>
            </header>
        </div>
        <div class="wrap page-body links-page">
            <!-- Every week from links/links.json, hidden. js/links.js shows the one that covers today. -->
{blocks}
            <div class="contact-card card">
                <p class="eyebrow moss">Get Placemoir</p>
                <h2>Free on the App Store</h2>
                <p>Your first 25 journal entries are free. Placemoir Premium adds unlimited entries and the weather that day.</p>
                <a class="store-badge" href="{STORE}">
                    <img src="../images/app-store-badge.svg" alt="Download on the App Store" width="120" height="40">
                </a>
            </div>
            <div class="prompt-grid links-grid">
                <article class="prompt-card card">
                    <p class="eyebrow plum">Field Guides</p>
                    <h3>Every Field Guide</h3>
                    <p>Cities, national parks, road trips and seasons, ready to add to your Want to go list.</p>
                    <a class="btn btn-soft" href="../guides/">See all Field Guides</a>
                </article>
                <article class="prompt-card card links-default">
                    <p class="eyebrow plum">Suggest a place</p>
                    <h3>Know a place that belongs in a guide?</h3>
                    <p>Tell me about a place you’d send a friend to.</p>
                    <a class="btn btn-soft" href="../guides/suggest/">Suggest a place</a>
                </article>
            </div>
        </div>'''
    out = guides.page("Links", "This week’s Placemoir Field Guide, the app on the App Store, and Suggest a place.",
                      f"{guides.BASE_URL}/links/", body, "../", noindex=True)
    out = out.replace("</head>", SCRIPT, 1)
    out = out.replace('<a href="../guides/" aria-current="page">Guides</a>', '<a href="../guides/">Guides</a>', 1)
    out = out.replace("<!-- Generated by tools/guides.py from guides/src/. Don't edit here. -->",
                      "<!-- Generated by tools/links.py from links/links.json. Don't edit here. -->", 1)
    return out


def build():
    OUTPUT.write_text(render(load()), encoding="utf-8")
    print(f"wrote {OUTPUT.relative_to(SITE)}")


def check():
    if not OUTPUT.exists() or OUTPUT.read_text(encoding="utf-8") != render(load()):
        sys.exit(f"{OUTPUT.relative_to(SITE)} is stale: run python3 tools/links.py build")
    print("links ok")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "build":
        build()
    elif command == "check":
        check()
    else:
        sys.exit(__doc__)
