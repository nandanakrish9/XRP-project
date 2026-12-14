"""
Pulls XRP news from RSS feeds into the ChromaDB collection.
Safe to re-run: each article's ID comes from its link, so there are no duplicates.
Run by hand with:  python fetch_news.py
"""
import hashlib
import html
import re
import time
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

import requests

FEEDS = [
    "https://cointelegraph.com/rss/tag/xrp",
    "https://www.coindesk.com/arc/outboundfeeds/rss/?outputType=xml",
]
KEEP_DAYS = 30  # fetched articles older than this get deleted


def clean(text):
    return html.unescape(re.sub(r"<[^>]+>", " ", text or "")).strip()


def fetch_news(collection):
    cutoff = time.time() - KEEP_DAYS * 86400
    articles = {}

    for url in FEEDS:
        try:
            response = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
            response.raise_for_status()
            items = ET.fromstring(response.content).findall(".//item")
        except (requests.RequestException, ET.ParseError) as error:
            print(f"Skipping {url}: {error}")
            continue

        for item in items:
            title = clean(item.findtext("title"))
            summary = clean(item.findtext("description"))
            link = (item.findtext("link") or "").strip()
            try:
                published = parsedate_to_datetime(item.findtext("pubDate"))
            except (TypeError, ValueError):
                continue
            if not link or published.timestamp() < cutoff:
                continue
            if not re.search(r"\b(xrp|ripple)\b", f"{title} {summary}", re.IGNORECASE):
                continue
            articles[hashlib.sha1(link.encode()).hexdigest()] = (
                f"{title} ({published:%Y-%m-%d})\n{summary}"[:1000],
                {"source": title, "url": link, "published_ts": published.timestamp()},
            )

    if articles:
        collection.upsert(
            ids=list(articles),
            documents=[doc for doc, _ in articles.values()],
            metadatas=[meta for _, meta in articles.values()],
        )
    collection.delete(where={"published_ts": {"$lt": cutoff}})
    print(f"News refresh: {len(articles)} XRP articles stored.")
    return len(articles)


if __name__ == "__main__":
    import chromadb

    client = chromadb.PersistentClient(path="chroma_db")
    fetch_news(client.get_or_create_collection(name="xrp_news"))