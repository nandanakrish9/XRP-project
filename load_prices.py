"""
Loads xrp_prices.csv into a local SQLite database (xrp.db).

Run locally with:
    pip install pandas
    python load_prices.py

This creates xrp.db with a table called 'prices' you can query with SQL.
"""

import sqlite3
import pandas as pd

df = pd.read_csv("xrp_prices.csv")

conn = sqlite3.connect("xrp.db")
df.to_sql("prices", conn, if_exists="replace", index=False)

# Quick sanity check: print the most recent 5 rows
result = conn.execute("SELECT * FROM prices ORDER BY date DESC LIMIT 5").fetchall()
print("Loaded", len(df), "rows into xrp.db -> prices table")
print("Most recent 5 rows:")
for row in result:
    print(row)

conn.close()