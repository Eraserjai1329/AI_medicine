"""
ai_matcher.py
--------------
The 'AI' core of the Medicine Availability Finder — now backed by a real
database (db.py: SQLite locally, PostgreSQL in Docker) instead of static
JSON files.

1. Fuzzy / typo-tolerant medicine search using TF-IDF (character n-grams)
   + cosine similarity -> handles misspellings, partial names, brand vs
   generic name confusion.
2. Substitute recommendation -> if the exact medicine is out of stock,
   suggest pharmacologically equivalent substitutes.
3. Stock-out forecasting using simple linear regression on the last
   14 days of sales -> predicts how many days of stock remain and flags
   pharmacies that need urgent restocking.
4. Geolocation-aware nearby search -> given the user's current lat/lng,
   rank pharmacies by real-world distance (Haversine formula) and
   optionally filter to a radius.
"""

import json
import math

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

import db


def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance between two lat/lng points, in kilometers."""
    R = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlambda / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


class MedicineAI:
    def __init__(self):
        self.refresh()

    # ------------------------------------------------------------------
    def refresh(self):
        """(Re)load medicines/pharmacies from the database and rebuild the search index."""
        conn = db.get_connection()
        try:
            med_rows = db.query_all(conn, "SELECT * FROM medicines")
            for r in med_rows:
                r["substitutes"] = json.loads(r["substitutes"] or "[]")
            self.medicines = med_rows
            self.pharmacies = db.query_all(conn, "SELECT * FROM pharmacies")
        finally:
            conn.close()
        self._build_index()

    def _build_index(self):
        # Pass 1: every medicine's own name always maps to itself.
        # Pass 2: fill in generic names / substitutes not already claimed.
        self.name_to_canonical = {}
        corpus = []
        for med in self.medicines:
            key = med["name"].lower().strip()
            self.name_to_canonical[key] = med["name"]
            corpus.append(key)
        for med in self.medicines:
            aliases = [med["generic_name"]] + (med["substitutes"] or [])
            for n in aliases:
                key = n.lower().strip()
                if key not in self.name_to_canonical:
                    self.name_to_canonical[key] = med["name"]
                    corpus.append(key)

        self.corpus = corpus
        self.vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))
        self.tfidf_matrix = self.vectorizer.fit_transform(corpus) if corpus else None

    # ------------------------------------------------------------------
    def fuzzy_search(self, query, top_k=3, min_score=0.25):
        if not self.corpus:
            return []
        query_vec = self.vectorizer.transform([query.lower().strip()])
        sims = cosine_similarity(query_vec, self.tfidf_matrix).flatten()
        ranked_idx = np.argsort(sims)[::-1]

        results, seen = [], set()
        for idx in ranked_idx:
            score = sims[idx]
            if score < min_score:
                break
            canonical = self.name_to_canonical[self.corpus[idx]]
            if canonical in seen:
                continue
            seen.add(canonical)
            results.append((canonical, round(float(score), 3)))
            if len(results) >= top_k:
                break
        return results

    # ------------------------------------------------------------------
    def get_medicine_info(self, canonical_name):
        for med in self.medicines:
            if med["name"] == canonical_name:
                return med
        return None

    # ------------------------------------------------------------------
    def check_availability(self, canonical_name, user_lat=None, user_lng=None, radius_km=None):
        """Return list of dicts: pharmacy, stock, price, (distance_km if geo given)."""
        conn = db.get_connection()
        try:
            rows = db.query_all(
                conn,
                """SELECT p.name AS pharmacy, p.area AS area, p.latitude AS latitude,
                          p.longitude AS longitude, i.stock AS stock, i.price AS price
                   FROM inventory i
                   JOIN pharmacies p ON p.id = i.pharmacy_id
                   JOIN medicines m ON m.id = i.medicine_id
                   WHERE m.name = ?""",
                (canonical_name,),
            )
        finally:
            conn.close()

        hits = []
        for r in rows:
            entry = dict(r)
            if user_lat is not None and user_lng is not None:
                entry["distance_km"] = round(
                    haversine_km(user_lat, user_lng, r["latitude"], r["longitude"]), 2
                )
            hits.append(entry)

        if user_lat is not None and radius_km is not None:
            hits = [h for h in hits if h.get("distance_km", 0) <= radius_km]

        if user_lat is not None and user_lng is not None:
            hits.sort(key=lambda h: (h["stock"] <= 0, h.get("distance_km", 9999)))
        else:
            hits.sort(key=lambda h: (h["stock"] <= 0, -h["stock"]))
        return hits

    # ------------------------------------------------------------------
    def suggest_substitutes(self, canonical_name, user_lat=None, user_lng=None, radius_km=None):
        med = self.get_medicine_info(canonical_name)
        if not med:
            return []
        suggestions = []
        for sub_name in (med["substitutes"] or []):
            match = self.fuzzy_search(sub_name, top_k=1, min_score=0.3)
            sub_canonical = match[0][0] if match else sub_name
            availability = self.check_availability(sub_canonical, user_lat, user_lng, radius_km)
            in_stock = [a for a in availability if a["stock"] > 0]
            suggestions.append({"substitute": sub_canonical, "available_at": in_stock})
        return suggestions

    # ------------------------------------------------------------------
    @staticmethod
    def predict_days_remaining(stock, sales_history):
        """
        Simple linear-regression-based demand forecast. Fits a trend line
        to the last N days of sales, uses the projected next-day demand
        (floored at the historical average if the trend goes negative or
        zero) to estimate days-until-stockout.
        """
        if stock <= 0:
            return 0
        if not sales_history:
            return None
        x = np.arange(len(sales_history))
        y = np.array(sales_history, dtype=float)
        m, c = np.polyfit(x, y, 1)
        next_day_demand = m * len(sales_history) + c
        avg_demand = y.mean()
        daily_demand = max(next_day_demand, avg_demand * 0.5, 0.1)
        return round(stock / daily_demand, 1)

    # ------------------------------------------------------------------
    def restock_alerts(self, threshold_days=5):
        conn = db.get_connection()
        try:
            rows = db.query_all(
                conn,
                """SELECT p.name AS pharmacy, m.name AS medicine, i.stock AS stock,
                          i.sales_last_14_days AS sales_last_14_days
                   FROM inventory i
                   JOIN pharmacies p ON p.id = i.pharmacy_id
                   JOIN medicines m ON m.id = i.medicine_id""",
            )
        finally:
            conn.close()

        alerts = []
        for r in rows:
            sales = json.loads(r["sales_last_14_days"] or "[]")
            days_left = self.predict_days_remaining(r["stock"], sales)
            if days_left is not None and days_left <= threshold_days:
                alerts.append({
                    "pharmacy": r["pharmacy"],
                    "medicine": r["medicine"],
                    "stock": r["stock"],
                    "predicted_days_remaining": days_left,
                })
        alerts.sort(key=lambda a: a["predicted_days_remaining"])
        return alerts

    # ------------------------------------------------------------------
    def nearby_pharmacies(self, user_lat, user_lng, radius_km=10):
        """All pharmacies within radius_km of the given point, nearest first."""
        results = []
        for ph in self.pharmacies:
            d = haversine_km(user_lat, user_lng, ph["latitude"], ph["longitude"])
            if d <= radius_km:
                results.append({
                    "pharmacy": ph["name"],
                    "area": ph["area"],
                    "latitude": ph["latitude"],
                    "longitude": ph["longitude"],
                    "distance_km": round(d, 2),
                })
        results.sort(key=lambda r: r["distance_km"])
        return results
