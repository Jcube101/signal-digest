import feedparser
import html
import os
import json
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import trafilatura

SOURCES = [
    {"name": "Simon Willison", "url": "https://simonwillison.net/atom/everything/"},
    {"name": "Lenny's Newsletter", "url": "https://www.lennysnewsletter.com/feed"},
    {"name": "Hacker News", "url": "https://hnrss.org/frontpage?points=100", "fetch_article": True},
    {"name": "Benedict Evans", "url": "https://www.ben-evans.com/benedictevans/rss.xml"},
    {"name": "Salesforce Ben", "url": "https://www.salesforceben.com/feed/"},
    {"name": "Kyle Poyar", "url": "https://kylepoyar.substack.com/feed"},
    {"name": "TLDR AI", "url": "https://tldr.tech/api/rss/ai", "fetch_article": True},
    {"name": "Hugging Face Blog", "url": "https://huggingface.co/blog/feed.xml", "fetch_article": True},
    {"name": "Latent Space", "url": "https://www.latent.space/feed"},
    {"name": "Import AI", "url": "https://importai.substack.com/feed"},
    {"name": "Andrew Chen", "url": "https://andrewchen.com/feed/"},
    {"name": "One Useful Thing", "url": "https://www.oneusefulthing.org/feed"},
    {"name": "SaaStr", "url": "https://www.saastr.com/feed/"},
    {"name": "Tomasz Tunguz", "url": "https://www.tomtunguz.com/index.xml"},
    {"name": "GitHub Changelog", "url": "https://github.blog/changelog/feed/"},
    {"name": "Ben's Bites", "url": "https://www.bensbites.com/feed"},
    {"name": "RevOps Impact", "url": "https://revengine.substack.com/feed"},
    {"name": "The GTM Engineer", "url": "https://thegtmengineer.substack.com/feed"},
]

# Sources marked "fetch_article" ship no usable text in their feed (Hacker News
# only has points/comments metadata; TLDR AI and Hugging Face have none), so the
# linked page is downloaded instead. Any other entry whose feed text is shorter
# than MIN_TEXT_CHARS is fetched too.
TEXT_CHARS = 1500           # text passed to the agent per article
MIN_TEXT_CHARS = 200
FETCH_TIMEOUT_SECONDS = 10
FETCH_WORKERS = 8
USER_AGENT = "Mozilla/5.0 (compatible; SignalDigest/1.0; personal RSS reader)"

CACHE_FILE = "cache.json"
CACHE_TTL_DAYS = 21

def load_cache():
    """
    Returns {url: date_first_seen} dict.
    Migrates old format {"urls": [...]} to new format on first load,
    treating all existing URLs as seen today.
    """
    try:
        if os.path.exists(CACHE_FILE):
            with open(CACHE_FILE, "r") as f:
                data = json.load(f)
            # Migrate old format: {"urls": [...], "last_updated": "..."}
            if "urls" in data:
                today = datetime.now().strftime("%Y-%m-%d")
                print(f"  INFO: Migrating cache.json to new format ({len(data['urls'])} entries)")
                return {url: today for url in data["urls"]}
            # New format: {"url1": "2026-04-11", ...}
            return data
    except Exception:
        pass
    return {}

def save_cache(cache):
    """Saves {url: date_first_seen} dict to cache file."""
    try:
        with open(CACHE_FILE, "w") as f:
            json.dump(cache, f, indent=2, sort_keys=True)
    except Exception as e:
        print(f"  WARNING: Cache save error: {e}")

def clean_html(raw):
    """Strip tags and collapse whitespace."""
    text = re.sub(r"<[^>]+>", " ", raw or "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def best_feed_text(entry):
    """Return the longest text the feed offers: summary or full content."""
    candidates = [entry.get("summary", "")]
    candidates += [c.get("value", "") for c in entry.get("content", []) or []]
    return max((clean_html(c) for c in candidates), key=len, default="")


def fetch_article_text(url):
    """Download a page and extract its main text. Returns "" on any failure."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=FETCH_TIMEOUT_SECONDS) as resp:
            if "html" not in resp.headers.get("Content-Type", ""):
                return ""
            page = resp.read(2_000_000).decode(resp.headers.get_content_charset() or "utf-8", "replace")
        return re.sub(r"\s+", " ", trafilatura.extract(page, include_comments=False) or "").strip()
    except Exception:
        return ""


def enrich_with_article_text(articles):
    """Fill in text for articles that need their page fetched, in parallel."""
    todo = [a for a in articles if a.pop("_fetch") and a["url"]]
    if not todo:
        return
    print(f"\nFetching article text for {len(todo)} items with thin feed text...")
    with ThreadPoolExecutor(max_workers=FETCH_WORKERS) as pool:
        texts = list(pool.map(lambda a: fetch_article_text(a["url"]), todo))
    filled = 0
    for article, text in zip(todo, texts):
        if len(text) > len(article["summary"]):
            article["summary"] = text[:TEXT_CHARS]
            filled += 1
    print(f"  Filled {filled}/{len(todo)} (the rest keep their feed text or title only)")


def fetch_recent_articles(days_back=7, dry_run=False, ignore_cache=False):
    cutoff = datetime.now() - timedelta(days=days_back)
    prune_cutoff = datetime.now() - timedelta(days=CACHE_TTL_DAYS)
    today = datetime.now().strftime("%Y-%m-%d")

    cache = {} if dry_run else load_cache()
    # ignore_cache: re-include articles already sent (e.g. to redo a digest);
    # the cache is still updated afterwards
    seen = {} if ignore_cache else cache
    articles = []
    failed_sources = []

    for source in SOURCES:
        try:
            print(f"Fetching: {source['name']}...")
            feed = feedparser.parse(source["url"])

            if feed.bozo and not feed.entries:
                print(f"  WARNING: {source['name']} feed error: {feed.bozo_exception}")
                failed_sources.append(source["name"])
                continue

            for entry in feed.entries[:10]:  # max 10 per source
                # parse published date
                published = None
                if hasattr(entry, "published_parsed") and entry.published_parsed:
                    published = datetime(*entry.published_parsed[:6])

                # skip if older than cutoff
                if published and published < cutoff:
                    continue

                url = entry.get("link", "")

                # skip if seen within the last CACHE_TTL_DAYS days
                if url in seen:
                    try:
                        seen_date = datetime.strptime(seen[url], "%Y-%m-%d")
                    except ValueError:
                        seen_date = datetime.min
                    if seen_date >= prune_cutoff:
                        continue
                    # seen_date is older than TTL — treat as new (entry refreshed on save)

                text = best_feed_text(entry)
                articles.append({
                    "source": source["name"],
                    "title": entry.get("title", "No title"),
                    "url": url,
                    "summary": text[:TEXT_CHARS],
                    "published": published.strftime("%Y-%m-%d") if published else "Unknown",
                    "_fetch": source.get("fetch_article", False) or len(text) < MIN_TEXT_CHARS,
                })

        except Exception as e:
            print(f"  ERROR fetching {source['name']}: {e}")
            failed_sources.append(source["name"])
            continue

    enrich_with_article_text(articles)

    if failed_sources:
        print(f"\nFailed sources ({len(failed_sources)}): {', '.join(failed_sources)}")

    if not dry_run:
        updated_cache = {**cache, **{a["url"]: today for a in articles}}
        save_cache(updated_cache)

    print(f"\nFetched {len(articles)} new articles from the last {days_back} days")
    return articles