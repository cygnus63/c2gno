import urllib.request
import json

url = "https://raw.githubusercontent.com/lutangar/cities.json/master/cities.json"
req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
try:
    with urllib.request.urlopen(req) as response:
        data = json.loads(response.read().decode())
        
    grouped = {}
    for city in data:
        country = city.get("country", "")
        if not country: continue
        if country not in grouped:
            grouped[country] = []
        grouped[country].append({
            "name": city["name"],
            "lat": float(city["lat"]),
            "lng": float(city["lng"])
        })
        
    # Sort cities by name for each country
    for country in grouped:
        grouped[country] = sorted(grouped[country], key=lambda x: x["name"])
        
    with open("frontend/visitor/cities.js", "w") as f:
        f.write("export const CITIES_DATA = " + json.dumps(grouped, separators=(',', ':')) + ";\n")
    print("Saved cities.js with {} countries".format(len(grouped)))
except Exception as e:
    print("Error:", e)
