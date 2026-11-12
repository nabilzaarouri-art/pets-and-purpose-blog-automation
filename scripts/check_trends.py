import json

with open('data/processed/filtered_trends.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

for pet in ['dog', 'cat']:
    print(f"\n=== {pet.upper()} RISING TOPICS ===")
    rising = [d for d in data if d.get('pet_type') == pet and d.get('metric_type') == 'rising']
    # unique keywords
    seen = set()
    for d in rising:
        kw = d['keyword']
        if any(x in kw for x in ['fl', 'co', 'garden', 'haven', 'park', 'plant', 'pajamas', 'catmint', 'palm']):
            continue
        if kw not in seen:
            seen.add(kw)
            print(f" - {kw} [{d.get('search_intent')}] ({d.get('source')})")
            if len(seen) >= 25:
                break
