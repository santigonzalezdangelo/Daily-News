import json
import os
from datetime import datetime
from email.utils import format_datetime
from xml.sax.saxutils import escape

from config import PODCAST_TITLE, PODCAST_AUTHOR, PODCAST_DESCRIPTION, PODCAST_LANGUAGE

MAX_EPISODES = 30


def attr(s):
    return escape(s, {'"': "&quot;"})


def hms(sec):
    sec = int(sec)
    return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def main():
    repo = os.environ["GITHUB_REPOSITORY"]  # "usuario/repo", lo pone Actions
    owner, name = repo.split("/")
    site = f"https://{owner.lower()}.github.io/{name}"

    with open("output/meta.json", encoding="utf-8") as f:
        meta = json.load(f)
    meta["url"] = f"https://github.com/{repo}/releases/download/{meta['tag']}/{meta['filename']}"

    os.makedirs("docs", exist_ok=True)
    ep_path = "docs/episodes.json"
    episodes = []
    if os.path.exists(ep_path):
        with open(ep_path, encoding="utf-8") as f:
            episodes = json.load(f)
    episodes = [e for e in episodes if e["tag"] != meta["tag"]]
    episodes.insert(0, meta)
    episodes = episodes[:MAX_EPISODES]
    with open(ep_path, "w", encoding="utf-8") as f:
        json.dump(episodes, f, ensure_ascii=False, indent=2)

    image = ""
    if os.path.exists("docs/cover.jpg"):
        image = f'  <itunes:image href="{site}/cover.jpg"/>\n'

    items = []
    for e in episodes:
        pub = format_datetime(datetime.fromisoformat(e["pub_date"]))
        items.append(f"""  <item>
    <title>{escape(e['title'])}</title>
    <description>{escape(e['description'])}</description>
    <enclosure url="{attr(e['url'])}" length="{e['size']}" type="audio/mpeg"/>
    <guid isPermaLink="false">{escape(e['tag'])}</guid>
    <pubDate>{pub}</pubDate>
    <itunes:duration>{hms(e['duration'])}</itunes:duration>
  </item>""")

    feed = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd">
<channel>
  <title>{escape(PODCAST_TITLE)}</title>
  <link>{site}</link>
  <language>{PODCAST_LANGUAGE}</language>
  <description>{escape(PODCAST_DESCRIPTION)}</description>
  <itunes:author>{escape(PODCAST_AUTHOR)}</itunes:author>
  <itunes:explicit>false</itunes:explicit>
{image}""" + "\n".join(items) + """
</channel>
</rss>
"""
    with open("docs/feed.xml", "w", encoding="utf-8") as f:
        f.write(feed)
    print(f"Feed actualizado: {site}/feed.xml")


if __name__ == "__main__":
    main()