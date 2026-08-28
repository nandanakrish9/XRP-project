"""
Reads all .txt files in the news_articles/ folder, splits them into
chunks, and stores them in a local ChromaDB vector store (chroma_db/).

Run locally with:
    pip install chromadb
    python embed_articles.py

Before running: create a folder called news_articles/ in this same
directory and put your article .txt files inside it.
"""

import os
import chromadb

ARTICLES_FOLDER = "news_articles"
CHUNK_SIZE = 500  # characters per chunk (simple approach, good enough for this project)

client = chromadb.PersistentClient(path="chroma_db")
collection = client.get_or_create_collection(name="xrp_news")


def chunk_text(text, size=CHUNK_SIZE):
    return [text[i:i + size] for i in range(0, len(text), size)]


if not os.path.isdir(ARTICLES_FOLDER):
    raise SystemExit(
        f"Folder '{ARTICLES_FOLDER}' not found. Create it and add your "
        f".txt news articles inside, then run this script again."
    )

doc_id = 0
all_chunks = []
all_ids = []
all_metadatas = []

for filename in os.listdir(ARTICLES_FOLDER):
    if not filename.endswith(".txt"):
        continue
    filepath = os.path.join(ARTICLES_FOLDER, filename)
    with open(filepath, "r", encoding="utf-8") as f:
        text = f.read()

    chunks = chunk_text(text)
    for chunk in chunks:
        all_chunks.append(chunk)
        all_ids.append(f"chunk_{doc_id}")
        all_metadatas.append({"source": filename})
        doc_id += 1

if not all_chunks:
    raise SystemExit(f"No .txt files found in '{ARTICLES_FOLDER}'. Add some and re-run.")

collection.add(
    documents=all_chunks,
    ids=all_ids,
    metadatas=all_metadatas,
)

print(f"Embedded {len(all_chunks)} chunks from {doc_id} total chunks across your articles.")
print("Stored in chroma_db/ -- ready to query.")

# Quick test query to confirm it works
test_results = collection.query(query_texts=["XRP price"], n_results=2)
print("\nTest query for 'XRP price' returned:")
for doc, meta in zip(test_results["documents"][0], test_results["metadatas"][0]):
    print(f"- from {meta['source']}: {doc[:100]}...")