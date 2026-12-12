import calendar
import re
from datetime import datetime, timezone, timedelta
from html import unescape

import feedparser
import trafilatura
from rapidfuzz import fuzz

MAX_AGE_HOURS = 36
UA = "Mozilla/5.0 (podcast-noticias)"


def _clean(text):
    text = re.sub(r"<[^>]+>", " ", unescape(text or ""))
    return re.sub(r"\s+", " ", text).strip()


def _dedupe(items, threshold=80):
    """Descarta noticias cuyo título es muy parecido a otro ya guardado."""
    unique = []
    for it in items:
        t = it["title"].lower()
        if all(fuzz.token_set_ratio(t, u["title"].lower()) < threshold for u in unique):
            unique.append(it)
    return unique


def fetch_category(cat):
    cutoff = datetime.now(timezone.utc) - timedelta(hours=MAX_AGE_HOURS)
    items = []
    for url in cat["feeds"]:
        feed = feedparser.parse(url, agent=UA)
        if not feed.entries:
            print(f"  (sin entradas) {url}")
            continue
        for e in feed.entries[:30]:
            t = e.get("published_parsed") or e.get("updated_parsed")
            if t:
                pub = datetime.fromtimestamp(calendar.timegm(t), tz=timezone.utc)
                if pub < cutoff:
                    continue
            title = _clean(e.get("title"))
            if not title:
                continue
            source = e.get("source", {}).get("title") or feed.feed.get("title", url)
            items.append({
                "title": title,
                "summary": _clean(e.get("summary"))[:500],
                "link": e.get("link", ""),
                "source": _clean(source),
            })
    return _dedupe(items)


def fetch_full_text(item, max_chars=4000):
    """Intenta bajar el texto completo; si falla, usa el resumen del RSS."""
    if "news.google.com" in item["link"]:
        return item["summary"] or item["title"]
    try:
        html = trafilatura.fetch_url(item["link"])
        text = trafilatura.extract(html) if html else None
    except Exception:
        text = None
    return (text or item["summary"] or item["title"])[:max_chars]