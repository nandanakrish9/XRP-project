
import chromadb
from fetch_news import fetch_news

# Connect to the existing database
client = chromadb.PersistentClient(path="chroma_db")

# Delete the old collection and its manually embedded articles
try:
    client.delete_collection(name="xrp_news")
    print("Deleted old news collection.")
except Exception:
    print("No old collection found.")

# Create a completely fresh collection
collection = client.create_collection(name="xrp_news")

# Fetch new RSS articles
count = fetch_news(collection)

print(f"\nSuccessfully added {count} new articles.")

# Display the sources currently stored
results = collection.get(include=["metadatas"])

print("\nCURRENT NEWS SOURCES:")
for metadata in results["metadatas"]:
    print(metadata["source"])
