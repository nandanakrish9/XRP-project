"""
Day 3 (Ollama version): the core /ask endpoint.

This does three things when a question comes in:
1. Looks up recent price data from SQLite (xrp.db)
2. Retrieves the most relevant news chunks from ChromaDB (chroma_db/)
3. Sends the question + both pieces of context to a LOCAL model via Ollama
   (no API key, no cost) and returns the answer

SETUP (one-time):
1. Install Ollama: https://ollama.com/download (Windows installer, just click through)
2. Open a NEW terminal and run:
       ollama pull llama3.1
   (downloads a ~4.7GB model, one time only — grab a coffee)
3. Leave Ollama running in the background (it auto-starts a local server
   at http://localhost:11434 once installed)

Then in THIS project folder:
    pip install chromadb fastapi uvicorn requests

Run with:
    python -m uvicorn app:app --reload

Test with:
    Visit http://127.0.0.1:8000/docs and try the /ask endpoint,
    or POST to http://127.0.0.1:8000/ask with JSON: {"question": "..."}
"""

import sqlite3
import threading
import time
from contextlib import asynccontextmanager

import chromadb
import requests
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from fetch_news import fetch_news

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "llama3.1"  # change if you pulled a different model
OLLAMA_KEEP_ALIVE = "1h"   # keep the model loaded in memory between questions
OLLAMA_TIMEOUT = 180       # seconds to wait for the model before giving up
NEWS_REFRESH_SECONDS = 3600

# --- Set up ChromaDB connection once, at startup ---
chroma_client = chromadb.PersistentClient(path="chroma_db")
news_collection = chroma_client.get_or_create_collection(name="xrp_news")


def refresh_news_forever():
    while True:
        try:
            fetch_news(news_collection)
        except Exception as error:
            print(f"News refresh failed: {error}")
        time.sleep(NEWS_REFRESH_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Warm things up at startup so the FIRST question isn't slow.
    - ChromaDB loads its embedding model on the first query
    - Ollama loads llama3.1 into memory on the first request
    Both are best-effort: if Ollama isn't up yet, we just skip it.
    """
    try:
        news_collection.query(query_texts=["warmup"], n_results=1)
    except Exception:
        pass
    try:
        requests.post(
            OLLAMA_URL,
            json={
                "model": OLLAMA_MODEL,
                "prompt": "hi",
                "stream": False,
                "keep_alive": OLLAMA_KEEP_ALIVE,
            },
            timeout=OLLAMA_TIMEOUT,
        )
    except Exception:
        pass
    threading.Thread(target=refresh_news_forever, daemon=True).start()
    yield


app = FastAPI(title="XRP Q&A Backend", lifespan=lifespan)

# Allow the React dev server (Vite picks 5173, or the next free port) to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_methods=["*"],
    allow_headers=["*"],
)

class Question(BaseModel):
    question: str


@app.get("/ping")
def ping():
    return {"status": "ok"}


def get_recent_prices(limit=31):
    """Grab the most recent N historical price rows from SQLite (for trend questions)."""
    conn = sqlite3.connect("xrp.db")
    rows = conn.execute(
        "SELECT date, price_usd FROM prices ORDER BY date DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return rows


def summarize_trend(rows):
    """
    Turn the raw rows (newest first) into a short trend summary, so the model
    doesn't have to do the math itself. Only includes windows we have data for.
    """
    if len(rows) < 2:
        return ""
    latest = rows[0][1]
    lines = []
    for days in (7, 30):
        if len(rows) > days:
            old = rows[days][1]
            pct = (latest - old) / old * 100
            lines.append(f"Change over last {days} days: {pct:+.2f}% (${old:.4f} -> ${latest:.4f})")
    prices = [price for _, price in rows]
    lines.append(f"Range over this period: low ${min(prices):.4f}, high ${max(prices):.4f}")
    return "\n".join(lines)


def get_live_price():
    """
    Fetch XRP's current price directly from CoinGecko in real time.
    Falls back to None if the request fails (e.g. no internet), so the
    app doesn't crash -- it just relies on historical data instead.
    """
    try:
        response = requests.get(
            "https://api.coingecko.com/api/v3/simple/price",
            params={"ids": "ripple", "vs_currencies": "usd", "include_24hr_change": "true"},
            timeout=5,
        )
        response.raise_for_status()
        data = response.json()["ripple"]
        return {
            "price_usd": data["usd"],
            "change_24h_pct": data.get("usd_24h_change"),
        }
    except Exception:
        return None


def get_relevant_news(question, n_results=3):
    """Retrieve the most relevant news chunks for the question."""
    results = news_collection.query(query_texts=[question], n_results=n_results)
    chunks = results["documents"][0]
    sources = [m["source"] for m in results["metadatas"][0]]
    return list(zip(chunks, sources))


@app.post("/ask")
def ask(payload: Question):
    question = payload.question

    # 1. Get structured price context: live price (right now) + historical (for trends)
    live_price = get_live_price()
    if live_price:
        change = live_price["change_24h_pct"]
        change_txt = (
            f"{change:.2f}% change in last 24h" if change is not None else "24h change unavailable"
        )
        live_context = (
            f"LIVE current price (fetched just now): ${live_price['price_usd']:.4f} "
            f"({change_txt})"
        )
    else:
        live_context = "Live price unavailable right now -- use historical data instead."

    price_rows = get_recent_prices()
    trend_context = summarize_trend(price_rows)
    # Only show the last 7 daily prices in full; the summary covers the longer trend
    historical_context = "\n".join(f"{date}: ${price:.4f}" for date, price in price_rows[:7])
    price_context = (
        f"{live_context}\n\n"
        f"Trend summary:\n{trend_context}\n\n"
        f"Most recent daily prices:\n{historical_context}"
    )

    # 2. Get relevant news chunks (RAG)
    news_chunks = get_relevant_news(question)
    news_context = "\n\n".join(
        f"[Source: {source}]\n{chunk}" for chunk, source in news_chunks
    )

    # 3. Build the prompt and call the local model via Ollama
    prompt = f"""You are a helpful assistant that answers questions about XRP \
using only the price data and news context provided below. For questions \
about the CURRENT or LATEST price, use the LIVE price figure, not the \
historical data. Use the trend summary and historical data for \
trend/change-over-time questions. Cite which news source you used when \
relevant. If the context doesn't contain the answer, say so honestly.

Answer in 2-4 complete sentences (never just a bare number), and mention \
the 24h change when it's relevant.

Recent XRP price data:
{price_context}

Relevant news:
{news_context}

Question: {question}

Answer:"""

    try:
        response = requests.post(
            OLLAMA_URL,
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "keep_alive": OLLAMA_KEEP_ALIVE,
            },
            timeout=OLLAMA_TIMEOUT,
        )
        response.raise_for_status()
    except requests.exceptions.RequestException:
        raise HTTPException(
            status_code=503,
            detail="Couldn't reach Ollama. Is it running, and did you pull llama3.1?",
        )
    answer = response.json()["response"]

    return {
        "answer": answer,
        "sources": list(set(source for _, source in news_chunks)),
    }