import json
import os

DATA_DIR = r"C:\Users\admin\.gemini\antigravity\scratch\trends_research\data"

with open(os.path.join(DATA_DIR, "source_a_trends.json"), "r", encoding="utf-8") as f:
    source_a = json.load(f)

with open(os.path.join(DATA_DIR, "source_c_cats.json"), "r", encoding="utf-8") as f:
    source_c_cats = json.load(f)

with open(os.path.join(DATA_DIR, "source_c_dogs.json"), "r", encoding="utf-8") as f:
    source_c_dogs = json.load(f)

print("Source A Scrape Timestamp:", source_a.get("timestamp_utc"))
print("Source C Cats Scrape Timestamp:", source_c_cats.get("scrape_timestamp_utc"))
print("Source C Dogs Scrape Timestamp:", source_c_dogs.get("scrape_timestamp_utc"))
