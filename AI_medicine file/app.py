"""
app.py - Flask backend for the AI Medicine Availability Finder web app.

Now backed by a real database (SQLite locally / PostgreSQL in Docker via
DATABASE_URL - see db.py) instead of static JSON files, and adds
geolocation-aware "nearby pharmacies" search: pass lat/lng (and
optionally radius_km) to /api/search or /api/pharmacies and results are
ranked/filtered by real-world distance (Haversine formula).

Run:
    pip install -r requirements.txt
    python3 app.py
Then open http://127.0.0.1:5000 in a browser and allow location access
(optional) to search nearby.
"""

from flask import Flask, jsonify, request, render_template

from init_db import init_db
from ai_matcher import MedicineAI

app = Flask(__name__)

# Create tables + seed demo data if the database is empty. Safe to call
# every startup (no-op once seeded).
init_db()
ai = MedicineAI()


def _parse_location():
    lat = request.args.get("lat", type=float)
    lng = request.args.get("lng", type=float)
    radius = request.args.get("radius_km", type=float)
    return lat, lng, radius


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/manifest.json")
def manifest():
    return app.send_static_file("manifest.json")


@app.route("/api/medicines")
def api_medicines():
    """List every known medicine name, for search suggestions."""
    names = sorted({m["name"] for m in ai.medicines})
    return jsonify({"medicines": names})


@app.route("/api/pharmacies")
def api_pharmacies():
    """List pharmacies. With lat/lng given, ranks by distance and can be
    filtered to radius_km; without, returns the full network."""
    lat, lng, radius = _parse_location()
    if lat is not None and lng is not None:
        return jsonify({"pharmacies": ai.nearby_pharmacies(lat, lng, radius_km=radius or 10)})
    return jsonify({"pharmacies": [
        {"pharmacy": p["name"], "area": p["area"], "latitude": p["latitude"], "longitude": p["longitude"]}
        for p in ai.pharmacies
    ]})


@app.route("/api/search")
def api_search():
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify({"error": "Missing query parameter 'q'."}), 400

    lat, lng, radius = _parse_location()

    matches = ai.fuzzy_search(query, top_k=3)
    if not matches:
        return jsonify({"query": query, "found": False, "matches": []})

    best_name, best_score = matches[0]
    availability = ai.check_availability(best_name, lat, lng, radius)
    in_stock = [a for a in availability if a["stock"] > 0]
    out_of_stock = [a for a in availability if a["stock"] <= 0]

    substitutes = []
    if not in_stock:
        for s in ai.suggest_substitutes(best_name, lat, lng, radius):
            substitutes.append({"name": s["substitute"], "available_at": s["available_at"]})

    med_info = ai.get_medicine_info(best_name) or {}

    return jsonify({
        "query": query,
        "found": True,
        "location_used": lat is not None and lng is not None,
        "radius_km": radius,
        "best_match": {
            "name": best_name,
            "confidence": round(best_score * 100, 1),
            "generic_name": med_info.get("generic_name"),
            "category": med_info.get("category"),
        },
        "other_matches": [
            {"name": n, "confidence": round(s * 100, 1)} for n, s in matches[1:]
        ],
        "in_stock": in_stock,
        "out_of_stock": out_of_stock,
        "substitutes": substitutes,
    })


@app.route("/api/alerts")
def api_alerts():
    threshold = request.args.get("threshold_days", default=5, type=int)
    alerts = ai.restock_alerts(threshold_days=threshold)
    return jsonify({"threshold_days": threshold, "alerts": alerts})


if __name__ == "__main__":
    # debug/reloader off: keeps the process well-behaved when run in the
    # background for testing. Turn debug=True back on for local development.
    app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False)
