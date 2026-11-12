import json
import os
from datetime import datetime, timezone

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
SITE_INV_FILE = os.path.join(PROJECT_ROOT, "site_inventory.json")
if not os.path.exists(SITE_INV_FILE):
    SITE_INV_FILE = os.path.join(PROJECT_ROOT, ".agents", "teamwork", "explorer_survey_3", "site_inventory.json")

# Load source files
with open(os.path.join(DATA_DIR, "source_a_trends.json"), "r", encoding="utf-8") as f:
    source_a = json.load(f)

with open(os.path.join(DATA_DIR, "source_c_cats.json"), "r", encoding="utf-8") as f:
    source_c_cats = json.load(f)

with open(os.path.join(DATA_DIR, "source_c_dogs.json"), "r", encoding="utf-8") as f:
    source_c_dogs = json.load(f)

with open(SITE_INV_FILE, "r", encoding="utf-8") as f:
    site_inv = json.load(f)

print("All datasets loaded successfully.")
print(f"Existing site posts: {[p['title'] for p in site_inv.get('posts', [])]}")
