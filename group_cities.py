import json

with open("cities_100k.json", "r") as f:
    data = json.load(f)

grouped = {}
for city in data:
    country = city.get("country_code", "")
    if not country: continue
    if country not in grouped:
        grouped[country] = []
    grouped[country].append({
        "name": city["name"],
        "lat": float(city["coordinates"]["lat"]),
        "lng": float(city["coordinates"]["lon"])
    })

for country in grouped:
    grouped[country] = sorted(grouped[country], key=lambda x: x["name"])

with open("backend/app/cities_grouped.json", "w") as f:
    json.dump(grouped, f, separators=(',', ':'))

print(f"Saved {len(grouped)} countries")
