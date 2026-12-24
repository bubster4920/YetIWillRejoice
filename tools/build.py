#!/usr/bin/env python3
"""Build the Yet I Will Rejoice site from data/episodes.json into _site/.

    python3 tools/build.py            # production build (pretty URLs)
    python3 tools/build.py --preview  # links point at index.html files, for previews
"""
import datetime as dt
import hashlib
import html
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "_site"
SITE_URL = "https://yetiwillrejoice.org"
PREVIEW = "--preview" in sys.argv

FORM = "https://docs.google.com/forms/d/e/1FAIpQLSdp9v20gyJ-YPRBo8-JA6z_umQGF9Grcw8mrs4m2gZ3MpXygQ/viewform"
GIVE = "https://dareministries.breezechms.com/give/online?fund_id=1871299"
DARE = "https://dareministries.org/"
DARE_PAGE = "https://dareministries.org/ministries/podcast/"
YOUTUBE = "https://www.youtube.com/@YetIWillRejoice"
YOUTUBE_SUB = "https://www.youtube.com/@YetIWillRejoice?sub_confirmation=1"
PLATFORMS = [
    ("YouTube", YOUTUBE_SUB),
    ("Spotify", "https://podcasters.spotify.com/pod/show/brandon-anderson261"),
    ("Apple Podcasts", "https://podcasts.apple.com/us/podcast/yet-i-will-rejoice/id1768112300"),
    ("Amazon Music", "https://music.amazon.com/podcasts/a5a6a9db-7e06-4aa9-a09c-adb388df9610/yet-i-will-rejoice"),
    ("iHeartRadio", "https://iheart.com/podcast/215405678/"),
    ("Castbox", "https://castbox.fm/ch/6283564"),
    ("Goodpods", "https://goodpods.app.link/DNbY0UQ3PMb"),
]
SOCIAL = [
    ("Instagram", "https://www.instagram.com/yetiwillrejoicepodcast/"),
    ("TikTok", "https://www.tiktok.com/@yetiwillrejoice"),
    ("Facebook", "https://www.facebook.com/profile.php?id=61558877346229"),
    ("YouTube", YOUTUBE),
]
START_HERE = ["ome3eGuhMhY", "aYvLZUP68V0", "IG2kkExMWT8", "afMlbS0lxIU"]
HOST = "Brandon Anderson"
SHIP_TO = ["Yet I Will Rejoice", "c/o Dare Ministries", "5680 Stetson Hills Blvd", "Colorado Springs, CO 80917"]

GA_ID = "G-BK0FDPSMBH"
ANALYTICS = f"""<script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>
<script>
window.dataLayer = window.dataLayer || [];
function gtag(){{dataLayer.push(arguments);}}
gtag('consent', 'default', {{ analytics_storage: 'denied', ad_storage: 'denied', ad_user_data: 'denied', ad_personalization: 'denied', wait_for_update: 500 }});
// 'all' = accepted analytics and ad measurement. 'granted' = an earlier Accept that covered analytics only.
try {{ var c = localStorage.getItem('yiwr-consent');
  if (c === 'all') gtag('consent', 'update', {{ analytics_storage: 'granted', ad_storage: 'granted', ad_user_data: 'granted' }});
  else if (c === 'granted') gtag('consent', 'update', {{ analytics_storage: 'granted' }}); }} catch (e) {{}}
gtag('js', new Date());
gtag('config', '{GA_ID}', {{ allow_google_signals: false, allow_ad_personalization_signals: false }});
</script>"""

esc = html.escape
PLAY = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5v14l11-7z"/></svg>'


def slugify(text):
    text = text.lower().replace("’", "").replace("'", "")
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:70].rstrip("-")


def fmt_date(iso):
    if not iso:
        return ""
    d = dt.date.fromisoformat(iso[:10])
    return f"{d.strftime('%B')} {d.day}, {d.year}"


def link(root, path):
    """Site-relative link. path is '' for home or 'episodes/' style."""
    if PREVIEW and (path == "" or path.endswith("/")):
        path += "index.html"
    return root + path if path else (root or "./")


def asset_hash(path):
    return hashlib.sha1((ROOT / path).read_bytes()).hexdigest()[:8]


# ---------------------------------------------------------------- data

def load():
    data = json.loads((ROOT / "data" / "episodes.json").read_text())
    series = {s["key"]: s for s in data["series"]}
    eps = [e for e in data["episodes"] if e["youtube"] not in set(data.get("ignore", [])) and not e.get("hidden")]
    seen = set()
    for e in eps:
        if e.get("series") == "live" and e.get("date") and re.fullmatch(r"\s*ask away!?\s*live q&a!?\s*", e["title"], re.I):
            e["title"] = f"Ask Away! Live Q&A, {fmt_date(e['date'])}"
        if e.get("site_title"):
            e["title"] = f"{e['site_title']} ({fmt_date(e['date'])})" if e.get("date") else e["site_title"]
        base = slugify(e["title"]) or e["youtube"].lower()
        slug, n = base, 2
        while slug in seen:
            slug, n = f"{base}-{n}", n + 1
        seen.add(slug)
        e["slug"] = e.get("slug") or slug
        e["series_name"] = series[e["series"]]["name"] if e.get("series") in series else ""
        tp = ROOT / "data" / "transcripts" / f"{e['youtube']}.txt"
        e["transcript"] = tp.read_text().strip() if tp.exists() else ""
    # Newest first: by date when known, then by episode number.
    eps.sort(key=lambda e: (e.get("date") or "", e.get("number") or 0), reverse=True)
    for s in series.values():
        s["episodes"] = [e for e in eps if e.get("series") == s["key"]]
    return eps, series


def thumb(e, size="hqdefault"):
    return f"https://i.ytimg.com/vi/{e['youtube']}/{size}.jpg"


def ep_meta(e, with_series=True):
    bits = []
    if e.get("number"):
        bits.append(f"Ep. {e['number']}")
    if with_series and e.get("series_name"):
        bits.append(e["series_name"])
    if e.get("guest"):
        bits.append(f"with {e['guest']}")
    elif e.get("cohost"):
        bits.append(f"with {e['cohost']}")
    return " · ".join(esc(b) for b in bits)


def fmt_ts(sec):
    h, rem = divmod(int(sec), 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def parse_description(e):
    """Split a YouTube description into its summary, chapters, scripture list and mentioned links."""
    out = {"summary_text": [], "chapters": [], "scripture": [], "mentioned": []}
    section = None
    for ln in (e.get("description") or "").splitlines():
        s = ln.strip()
        if s.startswith("⏱"):
            section = "chapters"
            continue
        if s.startswith("\U0001F4D6"):
            section = "scripture"
            continue
        if s.startswith("\U0001F517"):
            section = "mentioned"
            continue
        if re.match(r"^(❓|\U0001F4F2|\U0001F49B|✨)", s) or s.startswith("-----"):
            section = "other"
            continue
        if section is None and re.match(r"^(?:\d+:)?\d{1,2}:\d{2}\s+\S", s):
            section = "chapters"
        if section is None:
            out["summary_text"].append(ln)
        elif section == "chapters":
            m = re.match(r"^(?:(\d+):)?(\d{1,2}):(\d{2})\s+(.+)$", s)
            if m:
                h, mi, se, label = m.groups()
                out["chapters"].append((int(h or 0) * 3600 + int(mi) * 60 + int(se), label.strip()))
        elif section == "scripture" and s:
            out["scripture"] += [r.strip() for r in s.split("•") if r.strip()]
        elif section == "mentioned" and s.startswith("•"):
            m = re.match(r"^•\s*(.+?)\s+-\s+(https?://\S+)$", s)
            if m:
                out["mentioned"].append((m.group(1), m.group(2)))
    out["summary_text"] = "\n".join(out["summary_text"])
    return out


BOILERPLATE = re.compile(r"^\s*(to ask a question|follow us|listen to yet i will rejoice|support (us|the show)|give to|subscribe|meet our team|our vision|scripture (taken|quotations))", re.I)


def description_paras(e):
    """The YouTube description in paragraphs, minus hashtags and the standard follow/listen footer."""
    lines = [ln for ln in parse_description(e)["summary_text"].splitlines() if not re.fullmatch(r"\s*(#\w+\s*)+", ln)]
    paras = [p.strip() for p in re.split(r"\n\s*\n", "\n".join(lines)) if p.strip()]
    return [p for p in paras if not BOILERPLATE.match(p)]


def description_html(e):
    """YouTube descriptions as paragraphs, or a plain line when there isn't one yet."""
    paras = description_paras(e)
    text = "\n\n".join(paras)
    if not text and e.get("guest"):
        return f"<p>{HOST} sits down with {esc(e['guest'])} to talk about {esc(e['title'][0].lower() + e['title'][1:])}.</p>"
    if not text:
        who = f"{HOST} and {e['cohost']}" if e.get("cohost") else (f"{HOST} and {e['guest']}" if e.get("guest") else HOST)
        verb = "takes" if who == HOST else "take"
        return f"<p>{esc(who)} {verb} on the question <em>{esc(e['title'])}</em> and open the Bible for an honest answer.</p>".replace("and open", "and opens" if who == HOST else "and open")
    out = []
    for p in paras:
        p = esc(p.strip())
        p = re.sub(r"(https?://[^\s<]+)", r'<a href="\1" target="_blank" rel="noopener">\1</a>', p)
        out.append("<p>" + p.replace("\n", "<br>") + "</p>")
    return "\n".join(out)


def excerpt(e, n=180):
    if e.get("meta") and n <= 200:
        return e["meta"]
    if e.get("summary"):
        text = re.sub(r"\s+", " ", e["summary"]).strip()
        return text if len(text) <= n else text[: n].rsplit(" ", 1)[0] + "…"
    paras = description_paras(e)
    text = re.sub(r"https?://\S+", "", paras[0]).replace("\n", " ").strip() if paras else ""
    if not text and e.get("guest"):
        return f"{HOST} sits down with {e['guest']} to talk about {e['title'][0].lower() + e['title'][1:]}."
    if not text:
        return f"{HOST} answers the question “{e['title']}” from Scripture."
    return text if len(text) <= n else text[: n].rsplit(" ", 1)[0] + "…"


# ---------------------------------------------------------------- pieces

def card(e, root, extra_class=""):
    return f"""<a class="ep {extra_class}" href="{link(root, f'episodes/{e['slug']}/')}" data-series="{esc(e.get('series') or '')}" data-search="{esc((e['title'] + ' ' + e.get('series_name', '') + ' ' + (e.get('guest') or e.get('cohost') or '')).lower())}">
  <span class="ep-thumb"><img src="{thumb(e)}" alt="" loading="lazy" width="480" height="360"><span class="ep-play">{PLAY}</span></span>
  <span class="ep-title">{esc(e['title'])}</span>
  <span class="ep-meta">{ep_meta(e)}</span>
</a>"""


def video(e, eager=False):
    return f"""<div class="video" data-youtube="{e['youtube']}">
  <button type="button" aria-label="Play {esc(e['title'])}">
    <img src="{thumb(e, 'maxresdefault' if eager else 'hqdefault')}" onerror="this.onerror=null;this.src='{thumb(e)}'" alt="Thumbnail for {esc(e['title'])}" {'' if eager else 'loading="lazy"'}>
    <span class="play">{PLAY}</span>
  </button>
</div>"""


def platform_list(cls="platforms"):
    items = "".join(f'<li><a href="{u}" target="_blank" rel="noopener">{esc(n)}</a></li>' for n, u in PLATFORMS)
    return f'<ul class="{cls}">{items}</ul>'


# Mailchimp signup (Dare Ministries audience). The tag keeps these subscribers separate from the other lists.
MC_ACTION = "https://dareministries.us11.list-manage.com/subscribe/post?u=7815c84e349b69a1d9ff1e6c3&amp;id=f63a27c3af&amp;f_id=00dbc4e3f0"
MC_TAG = "10289769"
MC_BOT = "b_7815c84e349b69a1d9ff1e6c3_f63a27c3af"


def subscribe_band(root):
    return f"""<section class="subscribe" id="subscribe" aria-labelledby="sub-title">
  <div class="wrap sub-grid">
    <div>
      <h2 id="sub-title">Never miss an episode.</h2>
      <p>New episodes most weeks. Follow on the app you already use and the next one will find you.</p>
      <form class="news-form" data-mailchimp-form action="{MC_ACTION}" method="post" target="_blank" novalidate>
        <label for="news-email">Or get new episodes by email</label>
        <div class="news-row">
          <input id="news-email" name="EMAIL" type="email" autocomplete="email" placeholder="Your email address" required>
          <input type="hidden" name="tags" value="{MC_TAG}">
          <div aria-hidden="true" style="position:absolute;left:-5000px"><input type="text" name="{MC_BOT}" tabindex="-1" value=""></div>
          <button class="btn btn-accent" type="submit">Sign up</button>
        </div>
        <p class="news-note">Only Yet I Will Rejoice updates. Unsubscribe any time.</p>
        <p class="news-ok" data-form-ok hidden role="status"></p>
      </form>
    </div>
    {platform_list()}
  </div>
</section>"""


def ask_band(root):
    return f"""<section class="ask" aria-labelledby="ask-title">
  <div class="wrap ask-grid">
    <h2 id="ask-title">What’s the question you can’t shake?</h2>
    <div>
      <p>Send it in. We read every one, and many become episodes. You can stay anonymous.</p>
      <a class="btn btn-accent" href="{link(root, 'ask/')}">Ask your question</a>
    </div>
  </div>
</section>"""


def page(root, path, title, description, body, nav="", og_image=None, jsonld=None, page_class="", og_type="website"):
    full_title = title if title.startswith("Yet I Will Rejoice") else f"{title} · Yet I Will Rejoice"
    canonical = f"{SITE_URL}/{path}"
    og_image = og_image or f"{SITE_URL}/assets/img/og.png"
    css, js = asset_hash("assets/css/site.css"), asset_hash("assets/js/site.js")

    def nl(key, label, href):
        cur = ' aria-current="page"' if nav == key else ""
        return f'<a href="{href}"{cur}>{label}</a>'

    ld = f'<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False).replace('</', '<\\/')}</script>' if jsonld else ""
    socials = "".join(f'<li><a href="{u}" target="_blank" rel="noopener">{n}</a></li>' for n, u in SOCIAL)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{canonical}">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="Yet I Will Rejoice">
<meta property="og:title" content="{esc(full_title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{og_image}">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#141311">
<link rel="icon" href="{root}assets/img/favicon.png">
<link rel="apple-touch-icon" href="{root}assets/img/favicon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Jost:wght@300;400;500;600&family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;1,6..72,400&display=swap">
<link rel="stylesheet" href="{root}assets/css/site.css?v={css}">
{ANALYTICS}
{ld}
</head>
<body class="{page_class}">
<a class="skip" href="#main">Skip to content</a>
<header class="site-head">
  <div class="wrap head-row">
    <a class="brand" href="{link(root, '')}" aria-label="Yet I Will Rejoice home"><img src="{root}assets/img/logo-318-white.png" alt="" width="837" height="757"><span>Yet I Will Rejoice</span></a>
    <button class="menu-btn" type="button" aria-expanded="false" aria-controls="site-nav">Menu</button>
    <nav id="site-nav" class="site-nav" aria-label="Main">
      {nl('start', 'Start here', link(root, 'start/'))}
      {nl('episodes', 'Episodes', link(root, 'episodes/'))}
      {nl('about', 'About', link(root, 'about/'))}
      {nl('askaway', 'Live Q&amp;A', link(root, 'ask-away/'))}
      {nl('ask', 'Ask a question', link(root, 'ask/'))}
      <a class="btn btn-small btn-accent" href="{link(root, 'give/')}">Give</a>
      <a class="btn btn-small btn-light" href="#subscribe">Subscribe</a>
    </nav>
  </div>
</header>
<main id="main">
{body}
</main>
{subscribe_band(root)}
<footer class="site-foot">
  <div class="wrap foot-grid">
    <div class="foot-brand">
      <img src="{root}assets/img/logo-318-white.png" alt="Yet I Will Rejoice" width="837" height="757">
      <p>Honest answers to life’s hardest questions, from Scripture, pointing to Jesus.</p>
    </div>
    <div>
      <h2>Explore</h2>
      <ul>
        <li><a href="{link(root, 'start/')}">Start here</a></li>
        <li><a href="{link(root, 'episodes/')}">All episodes</a></li>
        <li><a href="{link(root, 'about/')}">About the show</a></li>
        <li><a href="{link(root, 'ask/')}">Ask a question</a></li>
        <li><a href="{link(root, 'give/')}">Give to Yet I Will Rejoice</a></li>
        <li><a href="{link(root, 'links/')}">All our links</a></li>
      </ul>
    </div>
    <div>
      <h2>Follow</h2>
      <ul>{socials}</ul>
    </div>
  </div>
  <div class="wrap foot-base">
    <p><em>Yet I Will Rejoice</em> is a ministry of <a href="{DARE}" target="_blank" rel="noopener">Dare Ministries</a> in Colorado Springs. <a href="{DARE_PAGE}" target="_blank" rel="noopener">See our page on dareministries.org</a>.</p>
    <p>“Yet I will rejoice in the Lord.” Habakkuk 3:18</p>
    <p><a href="{link(root, 'privacy/')}">Privacy</a> · <a href="#cookie-settings" data-cookie-settings>Cookie settings</a></p>
  </div>
</footer>
<script src="{root}assets/js/site.js?v={js}" defer></script>
</body>
</html>
"""


# ---------------------------------------------------------------- pages

def home(eps, series):
    root = ""
    shows = [e for e in eps if e.get("series") != "live"]
    latest = shows[0]
    by_id = {e["youtube"]: e for e in eps}
    start = [by_id[i] for i in START_HERE if i in by_id]
    recent = [e for e in shows[1:] if e not in start][:6]
    series_cards = "".join(
        f"""<a class="series-card" href="{link(root, 'episodes/')}#{s['key']}">
  <span class="series-name">{esc(s['name'])}</span>
  <span class="series-blurb">{esc(s['blurb'])}</span>
  <span class="series-count">{len(s['episodes'])} episode{'s' if len(s['episodes']) != 1 else ''}</span>
</a>"""
        for s in series.values() if s["episodes"]
    )
    start_cards = "".join(
        f"""<li><a href="{link(root, f'episodes/{e['slug']}/')}"><span class="n">{i}</span><span class="t">{esc(e['title'])}</span><span class="m">{ep_meta(e)}</span></a></li>"""
        for i, e in enumerate(start, 1)
    )
    body = f"""
<section class="hero">
  <div class="wrap hero-grid">
    <img class="hero-logo" src="assets/img/logo-318-white.png" alt="3:18 Yet I Will Rejoice" width="837" height="757">
    <div class="hero-copy">
      <h1>Hard questions.<br>Honest answers.<br><span class="soft">A God worth rejoicing in.</span></h1>
      <p class="lede">Why is there so much pain? Can I trust God with my doubts? Each week {HOST} and a friend take one real question and answer it straight from the Bible.</p>
      <div class="btn-row">
        <a class="btn btn-accent" href="{link(root, f'episodes/{latest["slug"]}/')}">{PLAY}Watch the latest</a>
        <a class="btn btn-ghost" href="{YOUTUBE_SUB}" target="_blank" rel="noopener">Subscribe on YouTube</a>
      </div>
    </div>
  </div>
</section>

<section class="section latest" aria-labelledby="latest-title">
  <div class="wrap latest-grid">
    {video(latest, eager=True)}
    <div class="latest-copy">
      <h2 id="latest-title">{esc(latest['title'])}</h2>
      <p class="latest-meta"><span class="new-tag">Newest episode</span> {ep_meta(latest)}{(' · ' + fmt_date(latest.get('date'))) if latest.get('date') else ''}</p>
      <p>{esc(excerpt(latest, 260))}</p>
      <a class="text-link" href="{link(root, f'episodes/{latest["slug"]}/')}">Episode page and notes</a>
    </div>
  </div>
</section>

<section class="section start" aria-labelledby="start-title">
  <div class="wrap start-grid">
    <div>
      <h2 id="start-title">New here? Start with these four.</h2>
      <p class="lede">Where the show begins, and the questions people bring to it most.</p>
      <p><a class="text-link" href="{link(root, 'start/')}">See the full Start Here guide</a></p>
    </div>
    <ol class="start-list">{start_cards}</ol>
  </div>
</section>

<section class="section" aria-labelledby="recent-title">
  <div class="wrap">
    <div class="head-split">
      <h2 id="recent-title">Recent episodes</h2>
      <a class="text-link" href="{link(root, 'episodes/')}">All {len(eps)} episodes</a>
    </div>
    <div class="ep-grid">{''.join(card(e, root) for e in recent)}</div>
  </div>
</section>

<section class="section series-sec" aria-labelledby="series-title">
  <div class="wrap">
    <h2 id="series-title">Browse by series</h2>
    <div class="series-grid">{series_cards}</div>
  </div>
</section>

<section class="verse" aria-label="Habakkuk 3:17 to 18">
  <div class="wrap">
    <blockquote>
      <p>Though the fig tree should not blossom, nor fruit be on the vines, the produce of the olive fail and the fields yield no food… <strong>yet I will rejoice in the Lord;</strong> I will take joy in the God of my salvation.</p>
      <cite>Habakkuk 3:17–18</cite>
    </blockquote>
  </div>
</section>

<section class="section host" aria-labelledby="host-title">
  <div class="wrap host-grid">
    <img class="host-photo" src="assets/img/brandon.jpg" alt="{HOST}" width="640" height="800" loading="lazy">
    <div>
      <h2 id="host-title">Hosted by {HOST}, with a different friend at the table each week.</h2>
      <p>Brandon founded Dare Ministries in 2015 to prepare young believers for a lifetime of ministry. He is a youth pastor, leads a college ministry, and has spent years fielding the questions students are afraid to ask out loud. Yet I Will Rejoice is where he answers them.</p>
      <a class="text-link" href="{link(root, 'about/')}">About the show</a>
    </div>
  </div>
</section>

{ask_band(root)}
"""
    ld = {
        "@context": "https://schema.org", "@type": "PodcastSeries", "name": "Yet I Will Rejoice",
        "url": SITE_URL + "/", "description": "Honest answers to life’s hardest questions, from Scripture.",
        "author": {"@type": "Person", "name": HOST}, "publisher": {"@type": "Organization", "name": "Dare Ministries", "url": DARE},
        "sameAs": [u for _, u in PLATFORMS + SOCIAL],
    }
    return page("", "", "Yet I Will Rejoice · Honest answers to hard questions about God",
                "A weekly podcast taking life’s hardest questions about God, suffering, sin and faith, and answering them from Scripture. Hosted by Brandon Anderson.",
                body, og_image=thumb(latest, "maxresdefault"), jsonld=ld, page_class="home")


def episodes_page(eps, series):
    root = "../"
    chips = '<button type="button" class="chip" data-filter="all" aria-pressed="true">All</button>' + "".join(
        f'<button type="button" class="chip" data-filter="{s["key"]}" aria-pressed="false">{esc(s["name"])}</button>'
        for s in series.values() if s["episodes"]
    )
    body = f"""
<section class="page-head">
  <div class="wrap">
    <h1>Every episode</h1>
    <p class="lede">{len(eps)} conversations and counting. Search for your question, or pick a series.</p>
  </div>
</section>
<section class="section library" data-library>
  <div class="wrap">
    <div class="lib-tools">
      <label class="search"><span class="sr">Search episodes</span><input type="search" placeholder="Search episodes, like “anxiety” or “prayer”" data-search-input></label>
      <div class="chips" role="group" aria-label="Filter by series">{chips}</div>
    </div>
    <div class="ep-grid">{''.join(card(e, root) for e in eps)}</div>
    <p class="empty" hidden data-empty>No episode on that yet. <a href="{link(root, 'ask/')}">Ask it</a> and it might become one.</p>
  </div>
</section>
{ask_band(root)}
"""
    return page(root, "episodes/", "All episodes", "Every episode of Yet I Will Rejoice: honest, Scripture-first answers about God, sin, suffering, the Bible and living the Christian life.",
                body, nav="episodes")


def summary_html(e):
    if e.get("summary"):
        body = "\n".join(f"<p>{esc(p)}</p>" for p in e["summary"].split("\n\n"))
    else:
        body = description_html(e)
    return f"<h2>About this episode</h2>\n{body}"


def transcript_paras(text):
    paras, cur = [], []
    for w in text.split():
        cur.append(w)
        if (len(cur) >= 90 and re.search(r"[.?!][\"”]?$", w)) or len(cur) >= 140:
            paras.append(" ".join(cur))
            cur = []
    if cur:
        paras.append(" ".join(cur))
    return paras


def extra_sections(e, eps, root):
    p = parse_description(e)
    by_id = {x["youtube"]: x for x in eps}
    out = []
    if e.get("topics"):
        items = "".join(f"<li>{esc(k)}</li>" for k in e["topics"])
        out.append(f'<section class="ep-sec"><h2>Topics discussed</h2><ul>{items}</ul></section>')
    if e.get("key_points"):
        items = "".join(f"<li>{esc(k)}</li>" for k in e["key_points"])
        out.append(f'<section class="ep-sec"><h2>Key takeaways</h2><ul>{items}</ul></section>')
    if p["chapters"]:
        items = "".join(
            f'<li><a href="https://youtu.be/{e["youtube"]}?t={s}" target="_blank" rel="noopener"><span class="ts">{fmt_ts(s)}</span> {esc(lab)}</a></li>'
            for s, lab in p["chapters"]
        )
        out.append(f'<section class="ep-sec"><h2>Chapters</h2><ol class="chapters">{items}</ol></section>')
    scripts = e.get("scriptures") or p["scripture"]
    if scripts:
        items = "".join(f"<li>{esc(s)}</li>" for s in scripts)
        out.append(f'<section class="ep-sec"><h2>Scripture in this episode</h2><ul class="scripture">{items}</ul></section>')
    if p["mentioned"]:
        items = ""
        for label, url in p["mentioned"]:
            m = re.search(r"(?:youtu\.be/|v=)([\w-]{11})", url)
            t = by_id.get(m.group(1)) if m else None
            if t:
                items += '<li><a href="' + link(root, "episodes/" + t["slug"] + "/") + '">' + esc(t["title"]) + "</a></li>"
            else:
                items += '<li><a href="' + esc(url) + '" target="_blank" rel="noopener">' + esc(label) + "</a></li>"
        out.append(f'<section class="ep-sec"><h2>Mentioned in this episode</h2><ul>{items}</ul></section>')
    if e.get("transcript"):
        paras = "".join(f"<p>{esc(x)}</p>" for x in transcript_paras(e["transcript"]))
        out.append(
            '<section class="ep-sec"><details class="transcript"><summary><h2>Read the transcript</h2></summary>'
            '<p class="note">Auto-generated from the video’s captions, so it may contain small errors.</p>'
            f"{paras}</details></section>"
        )
    return "\n".join(out)


START_REASONS = {
    "ome3eGuhMhY": "Meet the show and the verse behind the name, Habakkuk 3:17–18.",
    "aYvLZUP68V0": "The question most people start with, answered from Scripture.",
    "IG2kkExMWT8": "Who Jesus claimed to be, and why that changes everything.",
    "afMlbS0lxIU": "The good news at the center of the Christian faith, start to finish.",
}
NEXT_STEPS = ["AOiFUaNPYeI", "643_sa-Vz34", "NoeyJIJOX4s", "v9kzU80togc", "iU_38JK5stY"]
TOPICS = [
    ("sin", "Is it a sin?", "Straight answers on lying, alcohol, dancing, tattoos and more."),
    ("apologetics", "Hard questions about God", "Suffering, Jesus, truth and the objections people raise."),
    ("living", "Living out your faith", "Prayer, church, Bible reading and sharing the gospel."),
    ("live", "Live Q&A", "Bring a question and hear it answered on the spot."),
    ("guest", "Guest conversations", "Friends of the show on calling, mission and ministry."),
]


def start_page(eps, series):
    root = "../"
    by_id = {e["youtube"]: e for e in eps}
    steps = [by_id[i] for i in START_HERE if i in by_id]
    nxt = [by_id[i] for i in NEXT_STEPS if i in by_id]
    step_items = "".join(
        f'<li><a href="{link(root, "episodes/" + e["slug"] + "/")}"><span class="n">{i}</span><span class="t">{esc(e["title"])}</span>'
        f'<span class="m">{esc(START_REASONS.get(e["youtube"], ""))}</span></a></li>'
        for i, e in enumerate(steps, 1)
    )
    topic_cards = "".join(
        f'<a class="series-card" href="{link(root, "episodes/")}#{k}"><span class="series-name">{esc(n)}</span>'
        f'<span class="series-blurb">{esc(b)}</span></a>'
        for k, n, b in TOPICS if k in series
    )
    body = f"""
<section class="page-head">
  <div class="wrap narrow">
    <h1>New here? Start here.</h1>
    <p class="lede">Yet I Will Rejoice answers life’s hardest questions from the Bible, one short episode at a time. If you’re not sure where to begin, begin with these four.</p>
    <div class="btn-row"><a class="btn btn-accent" href="{YOUTUBE_SUB}" target="_blank" rel="noopener">Subscribe on YouTube</a><a class="btn btn-ghost" href="{link(root, "ask/")}">Ask a question</a></div>
  </div>
</section>
<section class="section start" aria-labelledby="path-title">
  <div class="wrap start-grid">
    <div>
      <h2 id="path-title">The first four</h2>
      <p class="lede">Watch them in order. Each one builds on the one before it.</p>
    </div>
    <ol class="start-list">{step_items}</ol>
  </div>
</section>
<section class="section" aria-labelledby="next-title">
  <div class="wrap">
    <h2 id="next-title">Then keep going</h2>
    <div class="ep-grid">{"".join(card(e, root) for e in nxt)}</div>
  </div>
</section>
<section class="section series-sec" aria-labelledby="topics-title">
  <div class="wrap">
    <h2 id="topics-title">Or start with your own question</h2>
    <div class="series-grid">{topic_cards}</div>
  </div>
</section>
{ask_band(root)}
"""
    ld = {
        "@context": "https://schema.org", "@type": "CollectionPage", "name": "Start here: Yet I Will Rejoice",
        "url": SITE_URL + "/start/",
        "mainEntity": {"@type": "ItemList", "itemListElement": [
            {"@type": "ListItem", "position": i, "url": f"{SITE_URL}/episodes/{e['slug']}/", "name": e["title"]}
            for i, e in enumerate(steps + nxt, 1)]},
    }
    return page(root, "start/", "Start here: new to Yet I Will Rejoice?",
                "New to Yet I Will Rejoice? Start with these four episodes on suffering, Jesus and the gospel, then browse by the question you are asking.",
                body, nav="start", jsonld=ld)


# The "Why Am I a Protestant?" series: (YouTube id, label, short heading, blurb)
PROTESTANT_SERIES = [
    ("RthKM2YjPUs", "Start here", "Why Am I a Protestant?",
     "Catholic, Orthodox or Protestant: what separates them, and why does it matter? Brandon starts with Martin Luther and the Reformation and walks through the five solas."),
    ("bhnKfLrqx0A", "Denominations, Part 1", "Lutherans, Anglicans and Presbyterians",
     "Why are there so many denominations? A tour of the Protestant family tree: what “liturgical” and “Reformed” mean, and where the Anglican and Episcopal churches came from."),
    ("sgqRXqzzWAM", "Denominations, Part 2", "Baptists, Methodists and the Church of Christ",
     "The family tree comes to America: baptism, church leadership, non-denominational churches, and why a claim to be the only true church is a red flag."),
    ("Yb-aEVYRp9g", "Denominations, Part 3", "Pentecostals, the Prosperity Gospel and Liberation Theology",
     "Speaking in tongues, the health and wealth gospel tested against Scripture, liberation theology, and what every Protestant agrees on."),
]


def protestant_page(eps):
    root = "../"
    by_id = {e["youtube"]: e for e in eps}
    parts = [(by_id[i], label, head, blurb) for i, label, head, blurb in PROTESTANT_SERIES if i in by_id]
    rows = "".join(
        f"""<li class="part">
  <a class="ep-thumb" href="{link(root, f'episodes/{e['slug']}/')}" tabindex="-1" aria-hidden="true"><img src="{thumb(e, 'maxresdefault')}" onerror="this.onerror=null;this.src='{thumb(e)}'" alt="" loading="lazy" width="1280" height="720"><span class="ep-play">{PLAY}</span></a>
  <div>
    <p class="part-label">{esc(label)}</p>
    <h2><a href="{link(root, f'episodes/{e['slug']}/')}">{esc(head)}</a></h2>
    <p>{esc(blurb)}</p>
    <a class="text-link" href="{link(root, f'episodes/{e['slug']}/')}">Watch and read the notes</a>
  </div>
</li>"""
        for e, label, head, blurb in parts
    )
    first = parts[0][0]
    body = f"""
<section class="page-head">
  <div class="wrap narrow">
    <p class="part-label">A four-episode series</p>
    <h1>Why Am I a Protestant?</h1>
    <p class="lede">What makes a Protestant, and why are there so many kinds? Begin with the five truths of the Reformation, then walk the family tree from Lutherans to Pentecostals.</p>
    <div class="btn-row"><a class="btn btn-accent" href="{link(root, f'episodes/{first['slug']}/')}">{PLAY}Start with the first episode</a><a class="btn btn-ghost" href="{YOUTUBE_SUB}" target="_blank" rel="noopener">Subscribe on YouTube</a></div>
  </div>
</section>
<section class="section">
  <div class="wrap mid"><ol class="parts">{rows}</ol></div>
</section>
{ask_band(root)}
"""
    ld = {
        "@context": "https://schema.org", "@type": "CollectionPage", "name": "Why Am I a Protestant?",
        "url": SITE_URL + "/protestant/",
        "mainEntity": {"@type": "ItemList", "itemListElement": [
            {"@type": "ListItem", "position": i, "url": f"{SITE_URL}/episodes/{e['slug']}/", "name": e["title"]}
            for i, (e, *_) in enumerate(parts, 1)]},
    }
    return page(root, "protestant/", "Why Am I a Protestant? A four-part series",
                "What is a Protestant, and why so many denominations? Four episodes on the Reformation, the five solas and the major Protestant churches.",
                body, og_image=thumb(first, "maxresdefault"), jsonld=ld)


def episode_page(e, eps, series):
    root = "../../"
    url = f"{SITE_URL}/episodes/{e['slug']}/"
    i = eps.index(e)
    newer = eps[i - 1] if i > 0 else None
    older = eps[i + 1] if i + 1 < len(eps) else None
    same = [x for x in eps if x is not e and e.get("series") and x.get("series") == e.get("series")][:3]
    if len(same) < 3:
        same += [x for x in eps if x is not e and x not in same][: 3 - len(same)]
    who = e.get("guest") or e.get("cohost")
    people = f"{HOST} with {who}" if who else HOST
    share_text = f"{e['title']} · Yet I Will Rejoice"
    series_note = ""
    if e["youtube"] in {i for i, *_ in PROTESTANT_SERIES}:
        series_note = f'<p class="ep-sec">Part of a series: <a class="text-link" href="{link(root, "protestant/")}">Why Am I a Protestant?</a></p>'
    from urllib.parse import quote
    pn = ""
    if newer or older:
        pn = '<nav class="prevnext" aria-label="More episodes">'
        if older:
            pn += f'<a class="prev" href="{link(root, f"episodes/{older["slug"]}/")}"><span>Previous</span>{esc(older["title"])}</a>'
        if newer:
            pn += f'<a class="next" href="{link(root, f"episodes/{newer["slug"]}/")}"><span>Next</span>{esc(newer["title"])}</a>'
        pn += "</nav>"
    series_link = (f'<a href="{link(root, "episodes/")}#{e["series"]}">{esc(e["series_name"])}</a>' if e.get("series_name") else "")
    meta = " · ".join(b for b in [f"Episode {e['number']}" if e.get("number") else "", series_link, fmt_date(e.get("date"))] if b)
    body = f"""
<article class="episode">
  <header class="ep-head">
    <div class="wrap narrow">
      <a class="back" href="{link(root, 'episodes/')}">All episodes</a>
      <h1>{esc(e['title'])}</h1>
      <p class="ep-people">{esc(people)}</p>
      <p class="ep-head-meta">{meta}</p>
    </div>
  </header>
  <div class="wrap mid">{video(e, eager=True)}</div>
  <div class="wrap narrow ep-body">
    <div class="ep-listen">
      <a class="btn btn-accent" href="https://www.youtube.com/watch?v={e['youtube']}" target="_blank" rel="noopener">Watch on YouTube</a>
      <details class="listen-more">
        <summary class="btn btn-ghost-dark">Listen on another app</summary>
        {platform_list("platforms compact")}
      </details>
    </div>
    <div class="prose">{summary_html(e)}</div>
    {series_note}
    {extra_sections(e, eps, root)}
    <div class="share" data-share data-url="{url}" data-title="{esc(share_text)}">
      <h2>Know someone asking this?</h2>
      <div class="share-row">
        <button type="button" class="btn btn-ghost-dark" data-share-native hidden>Share</button>
        <button type="button" class="btn btn-ghost-dark" data-copy>Copy link</button>
        <a class="btn btn-ghost-dark" href="sms:?&body={quote(share_text + ' ' + url)}">Text it</a>
        <a class="btn btn-ghost-dark" href="https://www.facebook.com/sharer/sharer.php?u={quote(url)}" target="_blank" rel="noopener">Facebook</a>
        <a class="btn btn-ghost-dark" href="mailto:?subject={quote(share_text)}&body={quote(url)}">Email</a>
      </div>
    </div>
    {pn}
  </div>
</article>
<section class="section more" aria-labelledby="more-title">
  <div class="wrap">
    <h2 id="more-title">{'More from ' + esc(e['series_name']) if e.get('series_name') else 'Keep watching'}</h2>
    <div class="ep-grid">{''.join(card(x, root) for x in same)}</div>
  </div>
</section>
{ask_band(root)}
"""
    ld = {
        "@context": "https://schema.org", "@type": "PodcastEpisode", "name": e["title"], "url": url,
        "description": excerpt(e, 300), "partOfSeries": {"@type": "PodcastSeries", "name": "Yet I Will Rejoice", "url": SITE_URL + "/"},
        "associatedMedia": {"@type": "VideoObject", "name": e["title"], "embedUrl": f"https://www.youtube.com/embed/{e['youtube']}",
                            "thumbnailUrl": thumb(e, "maxresdefault"), "description": excerpt(e, 300)},
    }
    if e.get("number"):
        ld["episodeNumber"] = e["number"]
    if e.get("date"):
        ld["datePublished"] = e["date"]
        ld["associatedMedia"]["uploadDate"] = e["date"]
    pd = parse_description(e)
    if e.get("transcript"):
        ld["associatedMedia"]["transcript"] = e["transcript"]
    if pd["chapters"]:
        ch = pd["chapters"]
        clips = []
        for i, (s, lab) in enumerate(ch):
            clip = {"@type": "Clip", "name": lab, "startOffset": s, "url": f"https://youtu.be/{e['youtube']}?t={s}"}
            if i + 1 < len(ch):
                clip["endOffset"] = ch[i + 1][0]
            clips.append(clip)
        ld["associatedMedia"]["hasPart"] = clips
    return page(root, f"episodes/{e['slug']}/", e["title"], excerpt(e, 155), body, nav="episodes",
                og_image=thumb(e, "maxresdefault"), jsonld=ld, og_type="article")


def about_page():
    root = "../"
    crew = [
        ("Brandon Anderson", "Host"), ("Daniel Clay", "Production Manager"), ("Jack Lupton", "Project Manager"),
        ("Joseph Dugan", "Operations Coordinator"), ("Caroline Anderson", "Design Manager"), ("Dannie Doyle", "Digital Media Coordinator"),
        ("Olivia Dugan", "Operations"), ("Tabby Ludwig", "Operations"), ("Annika Keown", "Operations"), ("Laura Clay", "Communications"),
        ("Michelle Townsend", "Communications"), ("Claire Floring", "Social Media"), ("Riley Sevier", "Social Media"),
        ("Caitlin Glaze", "Website Design"), ("Elijah Doyle", "Music"),
    ]
    crew_html = "".join(f"<li><b>{esc(n)}</b><span>{esc(r)}</span></li>" for n, r in crew)
    body = f"""
<section class="page-head">
  <div class="wrap">
    <h1>About the show</h1>
    <p class="lede">Regardless of life’s questions, challenges and obstacles, we can know God and rejoice in Him.</p>
  </div>
</section>
<section class="section">
  <div class="wrap narrow prose big">
    <p>Why is there so much pain? Where is God when life falls apart? Can I trust Him with my doubts? <em>Yet I Will Rejoice</em> takes on the hard questions of life in a broken world, one at a time, and keeps pointing to Jesus, who brings healing and redemption.</p>
    <p>Episodes are short, honest and Scripture-first. No question is off limits, and many of them come straight from listeners.</p>
  </div>
</section>
<section class="section why" aria-labelledby="why-title">
  <div class="wrap">
    <h2 id="why-title">Why Habakkuk?</h2>
    <p class="lede">The show’s name comes from a three-chapter book where a prophet brings his hardest questions straight to God.</p>
    <ol class="hab">
      <li><span class="ref">1:1–4</span><h3>The question</h3><p>“O Lord, how long shall I cry, and You will not hear?” Habakkuk looks at violence and injustice all around him and asks why God seems silent.</p></li>
      <li><span class="ref">1:5–6</span><h3>The answer</h3><p>God answers, though not the way Habakkuk expects. He is already at work, doing something Habakkuk “would not believe, though it were told.”</p></li>
      <li><span class="ref">3:17–19</span><h3>The response</h3><p>Nothing about his circumstances has changed, yet Habakkuk ends in worship: “Yet I will rejoice in the Lord.” That is the heart of the show.</p></li>
    </ol>
  </div>
</section>
<section class="section host" aria-labelledby="host-title">
  <div class="wrap host-grid">
    <img class="host-photo" src="{root}assets/img/brandon.jpg" alt="{HOST}" width="640" height="800" loading="lazy">
    <div>
      <h2 id="host-title">Meet your host</h2>
      <p>{HOST} founded Dare Ministries in 2015 to prepare young believers for a lifetime of ministry and to unite the body of Christ through partnerships on youth conferences. A 2016 Bob Jones University history graduate, he serves as a youth pastor and outreach director at a local church and leads a college ministry.</p>
      <p>Every episode he is joined by someone different: pastors, students, missionaries and friends of the show, each bringing their own story to the question.</p>
    </div>
  </div>
</section>
<section class="section crew-sec" aria-labelledby="crew-title">
  <div class="wrap">
    <div class="head-split">
      <h2 id="crew-title">The team behind the mic</h2>
      <p>Fifteen volunteers plan, record, design and share every episode.</p>
    </div>
    <ul class="crew">{crew_html}</ul>
  </div>
</section>
<section class="section dare">
  <div class="wrap narrow dare-note">
    <p><em>Yet I Will Rejoice</em> is a ministry of <a href="{DARE}" target="_blank" rel="noopener">Dare Ministries</a> (<a href="{DARE_PAGE}" target="_blank" rel="noopener">our page on dareministries.org</a>), which equips young believers through conferences, college ministry and missions. If the show has helped you, you can <a href="{GIVE}" target="_blank" rel="noopener">support it here</a>.</p>
  </div>
</section>
{ask_band(root)}
"""
    return page(root, "about/", "About the show", "Why a podcast named for Habakkuk 3:18, who hosts it, and the volunteer team behind Yet I Will Rejoice.",
                body, nav="about")


def shop_items():
    """Items the team chose to show (data/shop.json, made by tools/shop_from_sheet.py)."""
    p = ROOT / "data" / "shop.json"
    return json.loads(p.read_text()).get("items", []) if p.exists() else []


def shop_card(items, root):
    if items:
        return f"""<article class="give-card" aria-labelledby="shop-title">
        <h3 id="shop-title">Give by shopping</h3>
        <p>Buy an item from our list and have it shipped straight to us. Every item helps us make the show.</p>
        <a class="btn btn-accent" href="{link(root, 'shop/')}">See the shopping list<span aria-hidden="true">→</span></a>
      </article>"""
    return """<article class="give-card is-soon" aria-labelledby="shop-title">
        <span class="soon-tag">Coming soon</span>
        <h3 id="shop-title">Give by shopping</h3>
        <p>Soon you will be able to support the show by buying products from a list we choose. We’re still putting it together.</p>
        <span class="btn btn-ghost-dark is-disabled" role="link" aria-disabled="true">Shop to give</span>
      </article>"""


def shop_page(items):
    root = "../"
    addr = "<br>".join(esc(l) for l in SHIP_TO)
    groups = {}
    for it in items:
        groups.setdefault(it["group"], []).append(it)

    def card_html(it):
        meta = []
        if it["qty"]:
            meta.append(f"Need {it['qty']}")
        if it["price"]:
            meta.append(f"About {esc(it['price'])}{' each' if it['qty'] and it['qty'] > 1 else ''}")
        meta_html = f'<p class="shop-meta">{" · ".join(meta)}</p>' if meta else ""
        if it["url"]:
            alt = (f'<a class="shop-alt" href="{esc(it["alt_url"])}" target="_blank" rel="noopener sponsored">Another option</a>'
                   if it["alt_url"] else "")
            act = (f'<a class="btn btn-accent btn-small" href="{esc(it["url"])}" target="_blank" rel="noopener sponsored">Buy this'
                   f'<span class="visually-hidden"> ({esc(it["name"])}, opens in a new tab)</span></a>{alt}')
        else:
            act = f'<a class="btn btn-ghost-dark btn-small" href="{link(root, "give/")}">Give toward this</a>'
        return f'<li class="shop-item"><h3>{esc(it["name"])}</h3>{meta_html}<div class="shop-actions">{act}</div></li>'

    sections = "".join(
        f'<section class="shop-group" aria-labelledby="g{i}"><h2 id="g{i}">{esc(g)}</h2><ul class="shop-grid">'
        + "".join(card_html(it) for it in its) + "</ul></section>"
        for i, (g, its) in enumerate(groups.items()))
    body = f"""
<section class="page-head give-hero">
  <div class="wrap">
    <h1>Give by <span class="soft">shopping.</span></h1>
    <p class="lede">Pick something from this list, buy it from the store, and ship it to the address below. It goes straight into making more episodes.</p>
  </div>
</section>
<section class="section shop-how">
  <div class="wrap">
    <div class="shop-ship">
      <h2>Ship it to</h2>
      <address>{addr}</address>
      <p class="small">Please put your name inside the box or on the packing slip, and email <a href="mailto:info@yetiwillrejoice.org">info@yetiwillrejoice.org</a> to tell us what you sent so we can thank you. Prices are estimates and may change at the store. We are not affiliated with these stores.</p>
    </div>
    {sections}
    <p class="small">Prefer to give money instead? <a href="{link(root, 'give/')}">Give online or by check</a>.</p>
  </div>
</section>
"""
    return page(root, "shop/", "Give by shopping", "Support Yet I Will Rejoice by buying an item from our list and shipping it to us in Colorado Springs.",
                body, nav="give")


def give_page():
    root = "../"
    body = f"""
<section class="page-head give-hero">
  <div class="wrap">
    <h1>Help keep the answers <span class="soft">coming.</span></h1>
    <p class="lede">Yet I Will Rejoice is free, and we want it to stay that way. Every gift helps us make more episodes, answer more questions from Scripture and point more people to Jesus.</p>
    <div class="btn-row"><a class="btn btn-accent" href="{GIVE}" target="_blank" rel="noopener">Give now<span aria-hidden="true">→</span><span class="visually-hidden"> (opens in a new tab)</span></a></div>
    <p class="give-note">Gifts are processed securely by Dare Ministries through Breeze.</p>
  </div>
</section>
<section class="section give-ways" aria-labelledby="ways-title">
  <div class="wrap">
    <h2 id="ways-title">Choose how you’d like to give.</h2>
    <div class="give-grid">
      <article class="give-card">
        <h3>Give financially</h3>
        <p>Make a one-time or recurring gift to Yet I Will Rejoice online. It takes about a minute.</p>
        <a class="btn btn-accent" href="{GIVE}" target="_blank" rel="noopener">Give to the podcast<span aria-hidden="true">→</span><span class="visually-hidden"> (opens in a new tab)</span></a>
      </article>
      {shop_card(shop_items(), root)}
    </div>
  </div>
</section>
<section class="section give-more" aria-labelledby="more-title">
  <div class="wrap mid">
    <h2 id="more-title">Other ways to give</h2>
    <div class="give-facts">
      <div>
        <h3>By check</h3>
        <p>Make checks payable to <b>Dare Ministries</b> and mail them to:</p>
        <address>Dare Ministries<br>5680 Stetson Hills Blvd<br>Colorado Springs, CO 80917</address>
        <p class="small">Add “Yet I Will Rejoice” in the memo line so your gift goes to the podcast.</p>
      </div>
      <div>
        <h3>Tax receipts</h3>
        <p><em>Yet I Will Rejoice</em> is a ministry of Dare Ministries, a 501(c)(3) nonprofit religious organization. All gifts are tax-deductible as allowed under IRS regulations. Receipts are sent the month after your gift is received.</p>
      </div>
      <div>
        <h3>Questions about giving?</h3>
        <p>Email <a href="mailto:info@dareministries.com">info@dareministries.com</a> and the Dare Ministries team will help.</p>
      </div>
    </div>
  </div>
</section>
<section class="section give-verse">
  <div class="wrap narrow center">
    <blockquote>
      <p>Each one must give as he has decided in his heart, not reluctantly or under compulsion, for God loves a cheerful giver.</p>
      <cite>2 Corinthians 9:7</cite>
    </blockquote>
  </div>
</section>
"""
    return page(root, "give/", "Give", "Support Yet I Will Rejoice with a gift. Give online through Dare Ministries, by check, or by shopping a list of items we need.",
                body, nav="give")


def ask_page():
    root = "../"
    body = f"""
<section class="page-head">
  <div class="wrap">
    <h1>Ask your question</h1>
    <p class="lede">Doubts, hurts, hot topics, something a friend asked you that you couldn’t answer. Send it in. We read every one, and many become episodes.</p>
  </div>
</section>
<section class="section ask-form">
  <div class="wrap narrow">
    <div class="form-frame">
      <iframe src="{FORM}?embedded=true" title="Question form" loading="lazy">Loading the form…</iframe>
    </div>
    <p class="small">Form not loading? <a href="{FORM}" target="_blank" rel="noopener">Open it in a new tab</a>.</p>
  </div>
</section>
"""
    return page(root, "ask/", "Ask a question", "Send Yet I Will Rejoice the question about God, faith or the Bible you can’t shake. Many become episodes.",
                body, nav="ask")


def ask_away_page(eps):
    root = "../"
    latest = next((e for e in eps if e.get("series") == "live"), None)  # eps is newest first
    latest_html = ""
    if latest:
        latest_html = f"""
<section class="section ask-away-latest" aria-labelledby="latest-title">
  <div class="wrap narrow">
    <h2 id="latest-title">Watch the latest Ask Away</h2>
    {video(latest)}
    <p class="latest-title"><a href="{link(root, 'episodes/' + latest['slug'] + '/')}">{esc(latest.get('site_title') or latest['title'])}</a> · {esc(fmt_date(latest['date']))}</p>
  </div>
</section>"""
    body = f"""
<section class="page-head">
  <div class="wrap narrow">
    <p class="eyebrow">Live on YouTube</p>
    <h1>Ask Away! Live Q&amp;A</h1>
    <p class="lede">Join us for our live Q&amp;A with Yet I Will Rejoice. Submit your questions, interact in the comments, and together we will learn and pursue what is true.</p>
    <p class="lede"><strong>Every Monday night at 5:00 PM Mountain Time.</strong></p>
    <div class="btn-row"><a class="btn btn-accent" href="{YOUTUBE_SUB}" target="_blank" rel="noopener">Subscribe on YouTube<span class="visually-hidden"> (opens in a new tab)</span></a></div>
    <p class="small">Have a question ahead of time? <a href="{link(root, 'ask/')}">Submit it here</a>.</p>
  </div>
</section>
<section class="ask-away-art">
  <div class="wrap">
    <img src="{root}assets/img/ask-away.jpg" width="1600" height="893" alt="Ask Away Live Q&amp;A: three hosts of Yet I Will Rejoice smiling in front of a bright LIVE graphic with chat bubbles and question marks" fetchpriority="high">
  </div>
</section>{latest_html}
<section class="section ask-away-hosts" aria-labelledby="hosts-title">
  <div class="wrap">
    <h2 id="hosts-title">Meet the hosts</h2>
    <ul class="hosts-grid">
      <li class="person">
        <img src="{root}assets/img/brandon.jpg" alt="Brandon Anderson" width="640" height="800" loading="lazy">
        <h3>Brandon Anderson</h3>
        <p class="role">Youth pastor, Vista Grande Baptist Church</p>
        <p>Brandon hosts Yet I Will Rejoice and leads the conversation each week. He founded Dare Ministries in 2015 to prepare young believers for a lifetime of ministry.</p>
      </li>
      <li class="person">
        <img src="{root}assets/img/joshua.jpg" alt="Joshua Garner" width="640" height="800" loading="lazy">
        <h3>Joshua Garner</h3>
        <p class="role">Pastor, Springs Church</p>
        <p>Joshua is a pastor at Springs Church and joins Brandon to take on the questions you send in.</p>
      </li>
      <li class="person">
        <img src="{root}assets/img/green-hat-man.jpg" alt="Cartoon of Daniel Floring, the Green Hat Man, winking and giving a thumbs up" width="640" height="800" loading="lazy">
        <h3>Daniel Floring</h3>
        <p class="role">Production manager, Woodmen Valley Chapel</p>
        <p>Known as the Green Hat Man, Daniel is the glue that holds it all together.</p>
      </li>
    </ul>
  </div>
</section>
"""
    ld = {"@context": "https://schema.org", "@type": "WebPage", "name": "Ask Away! Live Q&A",
          "url": SITE_URL + "/ask-away/",
          "description": "Weekly live Q&A with Yet I Will Rejoice, every Monday night at 5:00 PM Mountain Time on YouTube."}
    return page(root, "ask-away/", "Ask Away! Live Q&A",
                "Join the Yet I Will Rejoice live Q&A every Monday night at 5:00 PM Mountain Time on YouTube. Submit your questions and learn together.",
                body, nav="askaway", jsonld=ld, og_image=f"{SITE_URL}/assets/img/ask-away.jpg")


def privacy_page():
    root = "../"
    body = f"""
<section class="page-head">
  <div class="wrap">
    <h1>Privacy</h1>
    <p class="lede">How Yet I Will Rejoice handles the information you share with us.</p>
  </div>
</section>
<section class="section">
  <div class="wrap narrow prose">
    <h2>Analytics and ad measurement</h2>
    <p>We use Google Analytics to understand, in aggregate, how people find and use this site, such as which episodes are viewed and roughly what region visitors come from. These cookies are off until you click Accept on the cookie banner. You can change your choice any time with the Cookie settings link in the footer. If you accept, Google Analytics receives your IP address and basic device and browser information. We also advertise with Google. If you accept, Google stores information about an ad you clicked and shares it, with actions such as signing up for emails or playing an episode, with our Google Ads account so we can tell which ads are useful. We do not use it to show you personalized ads or to follow you around the web. You can also opt out with Google’s browser add-on at tools.google.com/dlpage/gaoptout.</p>
    <h2>Questions you send us</h2>
    <p>The “Ask a question” form is a Google Form. What you submit, including any name or email address you choose to include, is stored by Google and seen only by our team. We use it to read your question and, if you ask, to reply. We do not sell or rent your information.</p>
    <h2>Videos and giving</h2>
    <p>Episodes are played through YouTube. Giving is handled by Dare Ministries through Breeze ChMS. Those services have their own privacy practices.</p>
    <h2>Contact</h2>
    <p>If you sign up for email updates, we store your email address with Mailchimp and use it only to send Yet I Will Rejoice updates. Every email has an unsubscribe link.</p>
    <p>Questions about this page? Use the <a href="{link(root, 'ask/')}">Ask a question</a> form.</p>
  </div>
</section>
"""
    return page(root, "privacy/", "Privacy", "How Yet I Will Rejoice handles the information you share with us.", body)


def links_page(eps):
    """Link-in-bio page for Instagram and TikTok profiles, in place of Linktree."""
    root = "../"
    latest = next(e for e in eps if e.get("series") != "live")
    rows = [
        ("Newest episode: " + latest["title"], link(root, f"episodes/{latest['slug']}/"), "feature"),
        ("New here? Start here", link(root, "start/"), ""),
        ("Ask a question", link(root, "ask/"), ""),
        ("Browse every episode", link(root, "episodes/"), ""),
    ] + [(f"Listen on {n}" if n != "YouTube" else "Subscribe on YouTube", u, "") for n, u in PLATFORMS] + [
        ("Support the show", GIVE, ""),
    ] + [(n, u, "social") for n, u in SOCIAL if n != "YouTube"]
    items = "".join(
        f'<li class="{c}"><a href="{u}"{"" if u.startswith(root) else " target=\"_blank\" rel=\"noopener\""}>{esc(t)}</a></li>'
        for t, u, c in rows
    )
    css = asset_hash("assets/css/site.css")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Yet I Will Rejoice · Links</title>
<meta name="description" content="Listen, subscribe, ask a question and follow Yet I Will Rejoice.">
<link rel="canonical" href="{SITE_URL}/links/">
<meta property="og:title" content="Yet I Will Rejoice">
<meta property="og:description" content="Listen, subscribe, ask a question and follow Yet I Will Rejoice.">
<meta property="og:image" content="{SITE_URL}/assets/img/og.png">
<meta name="theme-color" content="#141311">
<link rel="icon" href="{root}assets/img/favicon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Jost:wght@300;400;500;600&family=Newsreader:ital,opsz,wght@0,6..72,400;1,6..72,400&display=swap">
<link rel="stylesheet" href="{root}assets/css/site.css?v={css}">
{ANALYTICS}
</head>
<body class="links-page">
<main class="links">
  <a class="links-logo" href="{link(root, '')}"><img src="{root}assets/img/logo-318-white.png" alt="Yet I Will Rejoice" width="837" height="757"></a>
  <h1>Hard questions. Honest answers.</h1>
  <p>A weekly podcast with {HOST}, answering life’s hardest questions from Scripture.</p>
  <ul>{items}</ul>
  <p class="links-foot"><a href="{link(root, '')}">yetiwillrejoice.org</a> · A podcast from <a href="{DARE}" target="_blank" rel="noopener">Dare Ministries</a> · <a href="{link(root, 'privacy/')}">Privacy</a> · <a href="#cookie-settings" data-cookie-settings>Cookie settings</a></p>
</main>
<script src="{root}assets/js/site.js?v={asset_hash('assets/js/site.js')}" defer></script>
</body>
</html>
"""


def not_found():
    root = "/" if not PREVIEW else ""
    body = f"""
<section class="page-head center">
  <div class="wrap">
    <h1>That page isn’t here.</h1>
    <p class="lede">But the question you came with might be.</p>
    <div class="btn-row center"><a class="btn btn-accent" href="{root}episodes/">Browse episodes</a><a class="btn btn-ghost-dark" href="{root}ask/">Ask a question</a></div>
  </div>
</section>
"""
    return page(root, "404.html", "Page not found", "This page could not be found.", body)


# ---------------------------------------------------------------- build

def write(rel, text):
    p = OUT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def main():
    eps, series = load()
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(ROOT / "assets", OUT / "assets")
    write("index.html", home(eps, series))
    write("episodes/index.html", episodes_page(eps, series))
    for e in eps:
        write(f"episodes/{e['slug']}/index.html", episode_page(e, eps, series))
    write("start/index.html", start_page(eps, series))
    write("about/index.html", about_page())
    write("ask/index.html", ask_page())
    write("give/index.html", give_page())
    shop = shop_items()
    if shop:
        write("shop/index.html", shop_page(shop))
    write("protestant/index.html", protestant_page(eps))
    write("ask-away/index.html", ask_away_page(eps))
    write("links/index.html", links_page(eps))
    write("privacy/index.html", privacy_page())
    write("404.html", not_found())
    urls = ["", "start/", "episodes/", "about/", "ask/", "ask-away/", "protestant/", "give/", "privacy/"] + (["shop/"] if shop else []) + [f"episodes/{e['slug']}/" for e in eps]
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          + "".join(f"  <url><loc>{SITE_URL}/{u}</loc></url>\n" for u in urls) + "</urlset>\n")
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")
    if (ROOT / "CNAME").exists():
        shutil.copy(ROOT / "CNAME", OUT / "CNAME")
    write(".nojekyll", "")
    print(f"built {len(eps)} episodes into {OUT}")


if __name__ == "__main__":
    main()
