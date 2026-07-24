"""
init_db.py - creates the schema (if missing) and seeds demo data (if the
database is empty). Safe to call on every app startup: it's a no-op if
the tables already have data.

Run directly to (re)initialize:
    python3 init_db.py
"""

import json
import db
from seed_data import MEDICINES, generate_inventory


def init_db():
    conn = db.get_connection()
    try:
        db.create_schema(conn)

        existing = db.query_one(conn, "SELECT COUNT(*) AS n FROM medicines")
        if existing and existing["n"] > 0:
            print("Database already seeded, skipping.")
            return

        print("Seeding database...")

        medicine_ids_by_name = {}
        for name, generic, category, substitutes in MEDICINES:
            db.execute(
                conn,
                "INSERT INTO medicines (name, generic_name, category, substitutes) VALUES (?, ?, ?, ?)",
                (name, generic, category, json.dumps(substitutes)),
            )
        conn.commit()

        rows = db.query_all(conn, "SELECT id, name FROM medicines")
        medicine_ids_by_name = {r["name"]: r["id"] for r in rows}

        pharmacies, inventory_rows = generate_inventory(medicine_ids_by_name)

        pharmacy_ids_by_code = {}
        for code, name, area, lat, lng in pharmacies:
            db.execute(
                conn,
                "INSERT INTO pharmacies (code, name, area, latitude, longitude) VALUES (?, ?, ?, ?, ?)",
                (code, name, area, lat, lng),
            )
        conn.commit()

        rows = db.query_all(conn, "SELECT id, code FROM pharmacies")
        pharmacy_ids_by_code = {r["code"]: r["id"] for r in rows}

        for row in inventory_rows:
            db.execute(
                conn,
                """INSERT INTO inventory (pharmacy_id, medicine_id, stock, price, sales_last_14_days)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    pharmacy_ids_by_code[row["pharmacy_code"]],
                    medicine_ids_by_name[row["medicine_name"]],
                    row["stock"],
                    row["price"],
                    json.dumps(row["sales_last_14_days"]),
                ),
            )
        conn.commit()

        print(f"Seeded {len(medicine_ids_by_name)} medicines, "
              f"{len(pharmacy_ids_by_code)} pharmacies, "
              f"{len(inventory_rows)} inventory rows.")
    finally:
        conn.close()


if __name__ == "__main__":
    init_db()
