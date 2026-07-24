"""
seed_data.py - the demo dataset: an expanded medicine catalog (30 items
across common categories) and a network of 8 pharmacies across Chennai
localities with real approximate latitude/longitude, used to seed the
database on first run (see init_db.py).

Inventory (which pharmacy stocks what, at what price/stock level, with
what 14-day sales history) is generated deterministically (seeded RNG)
across this catalog so every pharmacy carries a realistic, varied slice
of it - including some out-of-stock items, so substitute recommendations
and restock alerts have real cases to demonstrate.
"""

import random

random.seed(42)

# (name, generic_name, category, [substitute names])
MEDICINES = [
    ("Paracetamol 500mg", "Paracetamol", "Analgesic/Antipyretic", ["Dolo 650", "Crocin 500mg", "Calpol 500mg"]),
    ("Dolo 650", "Paracetamol", "Analgesic/Antipyretic", ["Paracetamol 500mg", "Crocin 650mg"]),
    ("Azithromycin 500mg", "Azithromycin", "Antibiotic", ["Azithral 500", "Zithromax 500mg"]),
    ("Amoxicillin 500mg", "Amoxicillin", "Antibiotic", ["Mox 500", "Novamox 500"]),
    ("Ciprofloxacin 500mg", "Ciprofloxacin", "Antibiotic", ["Cifran 500", "Ciplox 500"]),
    ("Doxycycline 100mg", "Doxycycline", "Antibiotic", ["Doxy 1", "Microdox 100"]),
    ("Metronidazole 400mg", "Metronidazole", "Antibiotic/Antiprotozoal", ["Flagyl 400", "Metrogyl 400"]),
    ("Cetirizine 10mg", "Cetirizine", "Antihistamine", ["Zyrtec 10mg", "Alerid 10mg"]),
    ("Levocetirizine 5mg", "Levocetirizine", "Antihistamine", ["Xyzal 5mg", "Levocet 5mg"]),
    ("Montelukast 10mg", "Montelukast", "Antihistamine/Asthma", ["Montair 10", "Singulair 10mg"]),
    ("Metformin 500mg", "Metformin", "Antidiabetic", ["Glycomet 500", "Glucophage 500mg"]),
    ("Insulin Glargine 100IU/ml", "Insulin Glargine", "Antidiabetic", ["Lantus", "Basalog"]),
    ("Atorvastatin 10mg", "Atorvastatin", "Statin (Cholesterol)", ["Lipitor 10mg", "Atorva 10"]),
    ("Amlodipine 5mg", "Amlodipine", "Antihypertensive", ["Amlopres 5", "Norvasc 5mg"]),
    ("Losartan 50mg", "Losartan", "Antihypertensive", ["Losar 50", "Covance 50"]),
    ("Omeprazole 20mg", "Omeprazole", "Antacid/PPI", ["Omez 20", "Prilosec 20mg"]),
    ("Pantoprazole 40mg", "Pantoprazole", "Antacid/PPI", ["Pan 40", "Pantocid 40"]),
    ("Famotidine 40mg", "Famotidine", "Antacid", ["Famocid 40", "Pepcid 40mg"]),
    ("Ibuprofen 400mg", "Ibuprofen", "NSAID", ["Brufen 400", "Combiflam"]),
    ("Diclofenac 50mg", "Diclofenac", "NSAID", ["Voveran 50", "Voltaren 50mg"]),
    ("Aspirin 75mg", "Aspirin", "Antiplatelet", ["Ecosprin 75", "Loprin 75"]),
    ("Salbutamol Inhaler", "Salbutamol", "Bronchodilator", ["Asthalin Inhaler", "Ventolin Inhaler"]),
    ("Ondansetron 4mg", "Ondansetron", "Antiemetic", ["Emeset 4", "Zofran 4mg"]),
    ("Loperamide 2mg", "Loperamide", "Antidiarrheal", ["Imodium 2mg", "Lopamide 2mg"]),
    ("ORS Sachet", "Oral Rehydration Salts", "Electrolyte", ["Electral Sachet", "Enerzal Sachet"]),
    ("Vitamin D3 60000IU", "Cholecalciferol", "Supplement", ["Calcirol Sachet", "Uprise D3"]),
    ("Multivitamin Tablets", "Multivitamin", "Supplement", ["Revital H", "Supradyn"]),
    ("Ferrous Sulfate 200mg", "Ferrous Sulfate", "Supplement (Iron)", ["Fefol", "Autrin"]),
    ("Folic Acid 5mg", "Folic Acid", "Supplement", ["Folvite 5mg", "Folinine"]),
    ("Calcium Carbonate 500mg", "Calcium Carbonate", "Supplement", ["Shelcal 500", "Calcimax"]),
]

# (code, name, area, latitude, longitude) - real approximate coordinates
# for these Chennai localities.
PHARMACIES = [
    ("PH001", "Apollo Pharmacy - Anna Nagar", "Anna Nagar, Chennai", 13.0850, 80.2101),
    ("PH002", "MedPlus - T Nagar", "T Nagar, Chennai", 13.0418, 80.2341),
    ("PH003", "Netmeds Store - Velachery", "Velachery, Chennai", 12.9791, 80.2211),
    ("PH004", "Wellness Forever - Adyar", "Adyar, Chennai", 13.0012, 80.2565),
    ("PH005", "Apollo Pharmacy - Nungambakkam", "Nungambakkam, Chennai", 13.0569, 80.2425),
    ("PH006", "MedPlus - Mylapore", "Mylapore, Chennai", 13.0339, 80.2619),
    ("PH007", "Trust Pharmacy - Tambaram", "Tambaram, Chennai", 12.9249, 80.1000),
    ("PH008", "GreenCross Pharmacy - Sholinganallur (OMR)", "Sholinganallur, Chennai", 12.9010, 80.2279),
]

BASE_PRICE_BY_CATEGORY = {
    "Analgesic/Antipyretic": 22, "Antibiotic": 70, "Antibiotic/Antiprotozoal": 55,
    "Antihistamine": 20, "Antihistamine/Asthma": 45, "Antidiabetic": 35,
    "Statin (Cholesterol)": 90, "Antihypertensive": 40, "Antacid/PPI": 45,
    "Antacid": 38, "NSAID": 28, "Antiplatelet": 18, "Bronchodilator": 150,
    "Antiemetic": 30, "Antidiarrheal": 25, "Electrolyte": 15,
    "Supplement": 60, "Supplement (Iron)": 50,
}


def _random_sales(baseline):
    return [max(0, round(baseline + random.uniform(-baseline * 0.35, baseline * 0.35))) for _ in range(14)]


def generate_inventory(medicine_ids_by_name):
    """
    Returns (pharmacy_rows, inventory_rows) ready for insertion.
    inventory_rows reference pharmacy_code + medicine_name so init_db.py
    can resolve them to real IDs after inserting pharmacies/medicines.
    """
    med_names = list(medicine_ids_by_name.keys())
    med_category = {name: cat for name, _gen, cat, _sub in MEDICINES}

    inventory_rows = []
    for code, name, area, lat, lng in PHARMACIES:
        # each pharmacy stocks a random ~55% slice of the full catalog
        stocked = random.sample(med_names, k=max(10, int(len(med_names) * 0.55)))
        for med_name in stocked:
            base_price = BASE_PRICE_BY_CATEGORY.get(med_category[med_name], 40)
            price = round(base_price * random.uniform(0.85, 1.25), 2)

            # ~18% chance a stocked item is currently out of stock, so
            # substitute recommendations / restock alerts have real cases
            out_of_stock = random.random() < 0.18
            stock = 0 if out_of_stock else random.randint(2, 220)
            baseline_demand = max(1, stock / random.uniform(15, 45)) if stock else random.uniform(2, 8)

            inventory_rows.append({
                "pharmacy_code": code,
                "medicine_name": med_name,
                "stock": stock,
                "price": price,
                "sales_last_14_days": _random_sales(baseline_demand),
            })

    return PHARMACIES, inventory_rows
