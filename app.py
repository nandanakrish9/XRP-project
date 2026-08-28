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
import chromadb
import requests
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="XRP Q&A Backend")

# Allow the React dev server (usually on port 5173) to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "llama3.1"  # change if you pulled a different model

# --- Set up ChromaDB connection once, at startup ---
chroma_client = chromadb.PersistentClient(path="chroma_db")
news_collection = chroma_client.get_or_create_collection(name="xrp_news")


class Question(BaseModel):
    question: str


@app.get("/ping")
def ping():
    return {"status": "ok"}


def get_recent_prices(limit=5):
    """Grab the most recent N historical price rows from SQLite (for trend questions)."""
    conn = sqlite3.connect("xrp.db")
    rows = conn.execute(
        "SELECT date, price_usd FROM prices ORDER BY date DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return rows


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
        live_context = (
            f"LIVE current price (fetched just now): ${live_price['price_usd']:.4f} "
            f"({live_price['change_24h_pct']:.2f}% change in last 24h)"
        )
    else:
        live_context = "Live price unavailable right now -- use historical data below instead."

    price_rows = get_recent_prices()
    historical_context = "\n".join(f"{date}: ${price:.4f}" for date, price in price_rows)
    price_context = f"{live_context}\n\nHistorical daily prices:\n{historical_context}"

    # 2. Get relevant news chunks (RAG)
    news_chunks = get_relevant_news(question)
    news_context = "\n\n".join(
        f"[Source: {source}]\n{chunk}" for chunk, source in news_chunks
    )

    # 3. Build the prompt and call the local model via Ollama
    prompt = f"""You are a helpful assistant that answers questions about XRP \
using only the price data and news context provided below. For questions \
about the CURRENT or LATEST price, use the LIVE price figure, not the \
historical data. Use historical data for trend/change-over-time questions. \
Cite which news source you used when relevant. If the context doesn't \
contain the answer, say so honestly.

Recent XRP price data:
{price_context}

Relevant news:
{news_context}

Question: {question}

Answer:"""

    response = requests.post(
        OLLAMA_URL,
        json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False},
    )
    response.raise_for_status()
    answer = response.json()["response"]

    return {
        "answer": answer,
        "sources": list(set(source for _, source in news_chunks)),
    }
