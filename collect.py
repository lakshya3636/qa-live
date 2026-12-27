"""Live list for the AI Newspaper page: QA and AI items from public feeds and APIs. No AI, no keys.

Usage:  python live_collect.py live.json    -> all sources, saved as {"t": time, "down": [...], "i": [one item per line]}
GitHub runs this every hour for the public page. The laptop page uses feeds() for blogs, videos, papers and releases.
A source that does not answer keeps its old items. The page decides what is shown and under which topic.
"""
import datetime as dt
import gzip
import html
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
from pathlib import Path

DAY = 86400
q = urllib.parse.quote
BLOGS = {"Google Testing Blog": "https://testing.googleblog.com/feeds/posts/default?max-results=8", "AI in QA": "https://aiinqa.com/feed",
         "Test Guild": "https://testguild.com/feed/", "Evil Tester": "https://www.eviltester.com/index.xml", "Mabl": "https://www.mabl.com/blog/rss.xml",
         "Applitools": "https://applitools.com/blog/feed/", "DevelopSense": "https://developsense.com/feed", "Filip Hric": "https://filiphric.com/rss.xml",
         "Medium testing": "https://medium.com/feed/tag/software-testing", "Medium QA": "https://medium.com/feed/tag/qa"}
VIDEOS = {"Execute Automation": "UCO1aucBAJgFR8odzfXOZ5uw", "Automation Step by Step": "UCTt7pyY-o0eltq14glaG5dg", "The Testing Academy": "UC2TpiJFaC0f4_5GopyMkDdQ",
          "Rahul Shetty Academy": "UCgx5SDcUQWCQ_1CNneQzCRw", "SDET- QA": "UC46vj6mN-6kZm5RYWWqebsg", "BrowserStack videos": "UC19qZKD_y-1pCPS5ZJWtlsA",
          "Applitools videos": "UCk13Ucc26mWqI4xvsbO13jw", "Cypress videos": "UC-EOsTo2l2x39e4JmSaWNRQ", "Playwright videos": "UC46Zj8pDH5tDosqm1gd7WTg"}
TOOLS = ("microsoft/playwright", "SeleniumHQ/selenium", "cypress-io/cypress", "appium/appium", "grafana/k6", "promptfoo/promptfoo")
ARXIV = ("https://export.arxiv.org/api/query?search_query=cat:cs.SE+AND+%28abs:%22software+testing%22+OR+abs:%22test+automation%22+OR+abs:%22test+generation%22%29"
         "&sortBy=submittedDate&sortOrder=descending&max_results=10")


def clean(t):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(t or "")))).strip()


def raw(url):
    head = {"User-Agent": "Mozilla/5.0 (news reader)", "Accept": "*/*"}
    if url.startswith("https://api.github.com/") and os.environ.get("GH_TOKEN"):  # given by GitHub itself while its job runs
        head["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request(url, headers=head), timeout=20) as r:
        b = r.read(6_000_000)
    return gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b


def api(url):
    return json.loads(raw(url))


def ms(t):
    return int(dt.datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp() * 1000)


def notes(h):
    """Release notes as short plain lines: the page picks its main points from them without asking GitHub again."""
    h = re.sub(r"<(pre|table|script|style)\b.*?</\1>", "", h or "", flags=re.S | re.I)
    h = re.sub(r"<li\b[^>]*>\s*(<p\b[^>]*>)?\s*", "\n- ", re.sub(r"<h[1-6]\b[^>]*>\s*", "\n\n## ", h, flags=re.I), flags=re.I)
    h = re.sub(r"<[^>]+>", "", re.sub(r"</?(p|ul|ol|div|br|h[1-6]|blockquote)\b[^>]*>", "\n\n", h, flags=re.I))
    h = re.sub(r"\n\s*\n", "\n\n", re.sub(r"[ \t]+", " ", h)).strip()
    return h if len(h) < 1800 else h[:1800].rsplit("\n", 1)[0]


def feed(src, url, kind="article", each=8, tool=""):
    out = []
    for e in [x for x in ET.fromstring(raw(url)).iter() if x.tag.split("}")[-1] in ("item", "entry")]:
        v, tags = {}, []
        for c in e:
            k = c.tag.split("}")[-1]
            if k == "link" and c.get("rel", "alternate") == "alternate":
                v["link"] = c.get("href") or (c.text or "").strip()
            elif k == "category":
                tags.append(c.get("term") or c.text or "")
            elif k not in v:
                v[k] = c.text or ""
        d = v.get("pubDate") or v.get("published") or v.get("updated") or ""
        try:
            t = parsedate_to_datetime(d) if "," in d else dt.datetime.fromisoformat(d.replace("Z", "+00:00"))
        except ValueError:
            continue
        name, link = clean(v.get("title"))[:160], v.get("link", "")
        if time.time() - t.timestamp() > 60 * DAY or not link.startswith("http") or "/shorts/" in link:
            continue
        x = {"src": src, "kind": kind, "qa": 1, "name": name, "url": link, "t": int(t.timestamp() * 1000), "g": tags[:10],
             "about": clean(v.get("description") or v.get("summary") or v.get("content"))[:220]}
        if tool:
            x["rn"] = notes(v.get("content"))
            if re.search(r"nightly|alpha|beta|\brc|canary|preview|@\w+/", name, re.I):
                continue
            x["name"] = name if name.lower().startswith(tool) else tool + " " + name
        if kind == "video":
            x["url"], x["pic"] = "https://youtu.be/" + v["videoId"], {"r": 1.778, "src": f"https://i.ytimg.com/vi/{v['videoId']}/hqdefault.jpg"}
            x["about"] = clean(next((c.text for c in e.iter() if c.tag.endswith("}description")), ""))[:220]
        out.append(x)
    return sorted(out, key=lambda x: -x["t"])[:each]


def hn(w):
    since = int(time.time()) - 7 * DAY
    hits = api(f"https://hn.algolia.com/api/v1/search_by_date?query={q(w)}&tags=story&hitsPerPage=20&numericFilters={q(f'points>=5,created_at_i>{since}')}")["hits"]
    return [{"name": h["title"], "url": h.get("url") or "https://news.ycombinator.com/item?id=" + h["objectID"], "kind": "news",
             "about": f"{h['points']} points, {h.get('num_comments') or 0} comments", "t": h["created_at_i"] * 1000} for h in hits]


def devto(tags):
    out = []
    for w in tags:  # one after the other: this site limits calls per second
        out += [{"name": a["title"], "url": a["url"], "kind": "article", "about": a["description"], "g": a["tag_list"], "t": ms(a["published_timestamp"])}
                for a in api(f"https://dev.to/api/articles?tag={w}&top=3&per_page=15")]
        time.sleep(.7)
    return out


def github(w):
    day = (dt.date.today() - dt.timedelta(days=30)).isoformat()
    got = api("https://api.github.com/search/repositories?" + urllib.parse.urlencode({"q": f"{w} created:>={day} stars:>=15", "sort": "stars", "per_page": 30}))["items"]
    batch = lambda g: sum(o["created_at"][:10] == g["created_at"][:10] and abs(o["stargazers_count"] - g["stargazers_count"]) < 13 for o in got)
    return [{"name": g["full_name"], "url": g["html_url"], "kind": "tool", "about": f"{g['stargazers_count']} stars. {g['description'] or ''}", "g": g["topics"],
             "t": ms(g["created_at"])} for g in got if batch(g) < 5]  # many projects of one day with the same stars = copies


def npm(w):
    got = [o["package"] for o in api(f"https://registry.npmjs.org/-/v1/search?text={q(w)}&size=20")["objects"]]
    return [{"name": o["name"], "url": "https://www.npmjs.com/package/" + o["name"], "kind": "tool", "about": o.get("description", ""), "g": o.get("keywords", []),
             "t": ms(o["date"])} for o in got if time.time() - ms(o["date"]) / 1000 < 7 * DAY]


def ask(site):
    return [{"name": x["title"], "url": x["link"], "kind": "question", "qa": 1, "about": f"{', '.join(x['tags'])}. {x['answer_count']} answers", "g": x["tags"],
             "t": x["creation_date"] * 1000} for x in api("https://api.stackexchange.com/2.3/questions?order=desc&sort=creation&pagesize=20&site=" + site)["items"]]


def models():
    return [{"name": m["id"], "url": "https://huggingface.co/" + m["id"], "kind": "model", "about": f"{m.get('pipeline_tag') or 'model'}, {m.get('likes', 0)} likes",
             "t": ms(m["createdAt"])} for m in api("https://huggingface.co/api/models?sort=trendingScore&direction=-1&limit=12")]


FEEDS = [(b, lambda b=b, u=u: feed(b, u)) for b, u in BLOGS.items()] + \
        [(b, lambda b=b, i=i: feed(b, "https://www.youtube.com/feeds/videos.xml?channel_id=" + i, "video", 4)) for b, i in VIDEOS.items()] + \
        [("Tool releases", lambda r=r: feed("Tool releases", f"https://github.com/{r}/releases.atom", "release", 3, r.split("/")[1])) for r in TOOLS] + \
        [("arXiv", lambda: feed("arXiv", ARXIV, "research", 10))]
APIS = [("Hacker News", lambda w=w: hn(w)) for w in ("AI testing", "Playwright", "LLM", "MCP", "Claude", "RAG")] + \
       [("dev.to", lambda: devto(["qa", "testing", "playwright", "automation", "ai", "mcp"]))] + \
       [("GitHub", lambda w=w: github(w)) for w in ("playwright", "ai testing", "llm evaluation", "mcp server")] + \
       [("npm", lambda w=w: npm(w)) for w in ("playwright ai", "mcp testing")] + \
       [("SQA StackExchange", lambda: ask("sqa")), ("Stack Overflow", lambda: ask("stackoverflow&tagged=playwright")), ("HuggingFace", models)]


def collect(jobs, old):
    """-> (items, sources that gave nothing). Newest first, one per address."""
    def run(job):
        for wait in (3, 0):
            try:
                return [{**x, "src": job[0], "name": clean(x["name"]), "about": clean(x["about"])[:220]} for x in job[1]()]
            except Exception as e:
                if not wait:
                    print(f"  {job[0]}: {type(e).__name__} {str(e)[:80]}")
                time.sleep(wait)
        return None
    with ThreadPoolExecutor(12) as p:
        got = list(p.map(run, jobs))
    bad = {j[0] for j, g in zip(jobs, got) if g is None}
    items = [x for g in got for x in g or []] + [o for o in old if o["src"] in bad]
    items = sorted({x["url"]: x for x in reversed(items)}.values(), key=lambda x: (-x["t"], x["url"]))
    return items, sorted(b for b in bad if not any(x["src"] == b for x in items))


if __name__ == "__main__":
    path = Path(sys.argv[1])
    old = json.loads(path.read_text(encoding="utf-8"))["i"] if path.exists() else []
    items, down = collect(FEEDS + APIS, old)
    if len(items) < 50:
        sys.exit(f"only {len(items)} items, old list kept")
    path.write_text('{"t":%d,"down":%s,"i":[\n%s\n]}\n' % (time.time() * 1000, json.dumps(down), ",\n".join(json.dumps(x, ensure_ascii=False) for x in items)), encoding="utf-8")
    print(f"{len(items)} items, {len({x['src'] for x in items})} sources, down: {down or 'none'}")
