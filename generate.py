"""
Synthetic India FMCG outbound road-shipment dataset (FY2025-26: Apr 2025 - Mar 2026).

Real-world anchors (locations, road-distance logic, rate levels, truck productivity)
are described in README.md. All shipment records are SIMULATED; no company data.
Run: python3 generate.py   (deterministic, seed fixed)
"""
import csv, math, random, datetime as dt
from collections import defaultdict

random.seed(42)
N_SHIPMENTS = 30000
START, END = dt.date(2025, 4, 1), dt.date(2026, 3, 31)
ROAD_FACTOR = 1.23  # haversine -> road km (calibrated: Mumbai-Delhi ~1,400 km)

# ---------------- masters ----------------
PLANTS = {  # name: (lat, lon, state, categories)
    "Baddi":        (30.96, 76.79, "Himachal Pradesh", ["Personal Care", "Home Care"]),
    "Haridwar":     (29.95, 78.16, "Uttarakhand",      ["Foods", "Personal Care", "Home Care", "Beverages"]),
    "Chakan-Pune":  (18.76, 73.86, "Maharashtra",      ["Home Care", "Foods"]),
    "Silvassa":     (20.27, 73.00, "Dadra & Nagar Haveli", ["Personal Care", "Beverages"]),
    "Sri City":     (13.52, 80.01, "Andhra Pradesh",   ["Foods", "Home Care", "Beverages"]),
    "Haldia":       (22.06, 88.07, "West Bengal",      ["Home Care", "Personal Care", "Beverages"]),
    "Amingaon-Guwahati": (26.17, 91.67, "Assam",       ["Foods", "Personal Care"]),
}
DEPOTS = {  # name: (lat, lon, state, demand weight)
    "Delhi NCR": (28.60, 77.20, "Delhi", 10), "Jaipur": (26.91, 75.79, "Rajasthan", 3),
    "Lucknow": (26.85, 80.95, "Uttar Pradesh", 4), "Kanpur": (26.45, 80.35, "Uttar Pradesh", 2),
    "Varanasi": (25.32, 83.00, "Uttar Pradesh", 2), "Ludhiana": (30.90, 75.85, "Punjab", 3),
    "Chandigarh": (30.73, 76.78, "Chandigarh", 2), "Dehradun": (30.32, 78.03, "Uttarakhand", 1.5),
    "Patna": (25.60, 85.10, "Bihar", 3.5), "Ranchi": (23.35, 85.33, "Jharkhand", 2),
    "Kolkata": (22.57, 88.36, "West Bengal", 6), "Bhubaneswar": (20.30, 85.82, "Odisha", 2.5),
    "Guwahati": (26.14, 91.74, "Assam", 2.5), "Mumbai-Bhiwandi": (19.30, 73.06, "Maharashtra", 8),
    "Pune": (18.52, 73.86, "Maharashtra", 4), "Ahmedabad": (23.02, 72.57, "Gujarat", 5),
    "Surat": (21.17, 72.83, "Gujarat", 3), "Indore": (22.72, 75.86, "Madhya Pradesh", 3),
    "Bhopal": (23.26, 77.41, "Madhya Pradesh", 2), "Nagpur": (21.15, 79.09, "Maharashtra", 3),
    "Raipur": (21.25, 81.63, "Chhattisgarh", 2), "Hyderabad": (17.38, 78.48, "Telangana", 6),
    "Vijayawada": (16.50, 80.65, "Andhra Pradesh", 2.5), "Visakhapatnam": (17.69, 83.22, "Andhra Pradesh", 2),
    "Bengaluru": (12.97, 77.59, "Karnataka", 7), "Hubballi": (15.36, 75.12, "Karnataka", 1.5),
    "Chennai": (13.08, 80.27, "Tamil Nadu", 6), "Coimbatore": (11.00, 76.96, "Tamil Nadu", 3),
    "Kochi": (9.93, 76.27, "Kerala", 3.5),
}
# type: (cbm cap, weight cap t, base INR/km, toll INR/km)
VEHICLES = {
    "14ft Eicher":  (22, 5.0, 24, 1.6),
    "19ft ICV":     (38, 8.5, 30, 2.2),
    "22ft ICV":     (48, 11.0, 33, 2.4),
    "32ft SXL":     (62, 10.0, 44, 2.6),
    "32ft MXL":     (66, 16.0, 52, 3.4),
}
# category: (share, density t/cbm, case cbm, INR/case)
CATEGORIES = {
    "Personal Care": (0.34, 0.18, 0.020, 1500),
    "Home Care":     (0.28, 0.26, 0.028, 900),
    "Foods":         (0.26, 0.22, 0.024, 1100),
    "Beverages":     (0.12, 0.34, 0.030, 600),
}
# month: seasonality index (summer beverages/personal care peak Apr-May, Diwali Oct 20 2025, Mar year-end)
SEASON = {4: 1.10, 5: 1.12, 6: 0.95, 7: 0.88, 8: 0.95, 9: 1.05, 10: 1.28, 11: 1.00, 12: 0.95, 1: 0.92, 2: 0.95, 3: 1.06}
CARRIERS = {  # id: type
    **{f"C{i:02d}": "Dedicated" for i in (1, 2, 3)},
    **{f"C{i:02d}": "Contract" for i in range(4, 10)},
    **{f"C{i:02d}": "Spot-Market" for i in range(10, 15)},
}

def hav(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    d = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(d))

def road_km(p, d):
    km = hav(PLANTS[p][:2], DEPOTS[d][:2]) * ROAD_FACTOR
    if p.startswith("Amingaon") or d in ("Guwahati",):
        km *= 1.08  # hills / NE routing
    return max(20, int(round(km / 5.0)) * 5)

LANE_KM = {(p, d): road_km(p, d) for p in PLANTS for d in DEPOTS}

# ---------------- calendar weights ----------------
days, weights = [], []
d = START
while d <= END:
    w = SEASON[d.month]
    w *= 1.30 if d.day >= 21 else (0.85 if d.day <= 7 else 1.0)  # month-end push (hockey stick)
    w *= 0.65 if d.weekday() == 6 else 1.0                      # Sundays lighter
    days.append(d); weights.append(w)
    d += dt.timedelta(days=1)

def wchoice(items, ws):
    return random.choices(items, weights=ws, k=1)[0]

def beta_mean(mean, k=14):
    return random.betavariate(mean * k, (1 - mean) * k)

def pick_vehicle(km):
    if km < 250:   ws = [.25, .30, .25, .10, .10]
    elif km < 700: ws = [.08, .17, .20, .20, .35]
    else:          ws = [.00, .04, .08, .18, .70]
    return wchoice(list(VEHICLES), ws)

def pick_plant(cat, depot):
    capable = [p for p, v in PLANTS.items() if cat in v[3]]
    capable.sort(key=lambda p: LANE_KM[(p, depot)])
    if random.random() < 0.72 or len(capable) == 1:
        return capable[0]
    return random.choice(capable[1:3])  # cross-plant supply (stock-outs, capacity, planning)

def rate_per_km(veh, km):
    base = VEHICLES[veh][2]
    return base * (0.80 + 0.2 * (500.0 / max(km, 100)) ** 0.5)

# ---------------- generate shipments ----------------
dep_names = list(DEPOTS); dep_w = [DEPOTS[x][3] for x in dep_names]
cat_names = list(CATEGORIES); cat_w = [CATEGORIES[c][0] for c in cat_names]
rows = []
for i in range(N_SHIPMENTS):
    day = wchoice(days, weights)
    season = SEASON[day.month]
    depot = wchoice(dep_names, dep_w)
    cat = wchoice(cat_names, cat_w)
    plant = pick_plant(cat, depot)
    km = LANE_KM[(plant, depot)]
    veh = pick_vehicle(km)
    cbm_cap, wt_cap, _, toll_km = VEHICLES[veh]
    _, dens, case_cbm, case_val = CATEGORIES[cat]

    # load (FMCG: cube-bound for light categories, weight-bound for dense)
    mean_fill = 0.84 if veh == "32ft MXL" else 0.74
    if random.random() < 0.10: mean_fill -= 0.22      # part loads / urgent small orders
    cbm = cbm_cap * min(0.99, max(0.25, beta_mean(max(mean_fill, 0.35))))
    wt = cbm * dens
    if wt > wt_cap * 0.98:
        wt = wt_cap * random.uniform(0.93, 0.98); cbm = wt / dens
    cases = int(cbm / case_cbm)
    wt_util, cbm_util = wt / wt_cap, cbm / cbm_cap

    # carrier mix: more spot at peak
    spot_p = min(0.45, 0.10 + max(0, season - 1.0) * 0.9)
    ctype = wchoice(["Dedicated", "Contract", "Spot-Market"], [0.28 * (1 - spot_p), 0.60 * (1 - spot_p), spot_p + 0.04])
    carrier = random.choice([c for c, t in CARRIERS.items() if t == ctype])

    # freight (all-in incl. toll), 0.5%/month inflation drift
    months_in = (day.year - START.year) * 12 + day.month - START.month
    rpk = rate_per_km(veh, km) * (1 + 0.005 * months_in)
    tier = {"Dedicated": 0.93, "Contract": 0.97, "Spot-Market": 1.0}[ctype]
    if ctype == "Spot-Market" and season > 1.0:
        tier *= 1 + (season - 1.0) * random.uniform(0.6, 1.4)  # peak surcharge
    base_freight = max(4500, rpk * km * tier * random.lognormvariate(0, 0.07))
    toll = toll_km * km * 0.62  # ~62% of route tolled (memo, included in freight)

    # time
    plant_tat = max(4, random.lognormvariate(math.log(17), 0.45) * (1 + (season - 1) * 0.5))
    depot_tat = max(2, random.lognormvariate(math.log(8), 0.5))
    det_h = max(0, plant_tat - 12) + max(0, depot_tat - 8)
    det_charge = round(det_h * 62 * (0.0 if ctype == "Dedicated" else 1.0))
    freight = round(base_freight)

    promised = math.ceil(km / 400) + 1
    actual = math.ceil(km / max(240, random.gauss(330, 40)))
    if random.random() < 0.14 + max(0, season - 1) * 0.4: actual += 1
    if random.random() < 0.03: actual += 2
    ontime = actual <= promised
    infull = random.random() > (0.035 + max(0, season - 1) * 0.08)
    otif = ontime and infull
    damage = int(round(random.gauss(cases * 0.0018 * (1 + km / 2000), 1.5))) if random.random() < 0.6 else 0
    damage = max(0, damage)

    order_to_disp = max(6, random.lognormvariate(math.log(30), 0.5))  # hours
    urgent = random.random() < (0.06 + max(0, season - 1) * 0.2)
    backhaul = (ctype != "Spot-Market" and random.random() < 0.09) or (random.random() < 0.04)
    rail_feasible = km >= 1000 and veh in ("32ft MXL", "32ft SXL")
    total = freight + det_charge

    rows.append([
        f"SH{i+1:06d}", day.isoformat(), day.strftime("%Y-%m"), plant, PLANTS[plant][2], depot, DEPOTS[depot][2], km,
        cat, veh, carrier, ctype, cases, round(wt, 2), round(cbm, 1), round(wt_util, 3), round(cbm_util, 3),
        freight, round(toll), det_charge, total, round(total / max(cases, 1), 2), round(total / (wt * km), 2),
        round(plant_tat, 1), round(depot_tat, 1), round(det_h, 1), round(order_to_disp, 1), int(urgent),
        promised, actual, int(ontime), int(infull), int(otif), damage, int(backhaul), int(rail_feasible),
        int(cases * case_val),
    ])

HDR = ["shipment_id", "dispatch_date", "month", "origin_plant", "plant_state", "destination_depot", "depot_state",
       "road_km", "category", "vehicle_type", "carrier_id", "carrier_type", "cases", "weight_t", "volume_cbm",
       "weight_util", "cube_util", "freight_inr", "toll_memo_inr", "detention_inr", "total_cost_inr",
       "cost_per_case_inr", "cost_per_tonne_km_inr", "plant_turnaround_hrs", "depot_unload_hrs", "detention_hrs",
       "order_to_dispatch_hrs", "urgent_order", "promised_transit_days", "actual_transit_days", "on_time",
       "in_full", "otif", "damaged_cases", "backhaul_loaded", "rail_shift_feasible", "goods_value_inr"]

root = "/projects/sandbox/india_fmcg_logistics_data/"
rows.sort(key=lambda r: (r[1], r[0]))
with open(root + "shipments.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(HDR); w.writerows(rows)

# ---------------- masters out ----------------
with open(root + "plants.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["plant", "state", "lat", "lon", "categories_made"])
    for p, v in PLANTS.items(): w.writerow([p, v[2], v[0], v[1], "|".join(v[3])])
with open(root + "depots.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["depot", "state", "lat", "lon", "relative_demand_weight"])
    for p, v in DEPOTS.items(): w.writerow([p, v[2], v[0], v[1], v[3]])
with open(root + "vehicle_types.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["vehicle_type", "cube_capacity_cbm", "weight_capacity_t", "base_rate_inr_per_km", "toll_inr_per_km"])
    for k, v in VEHICLES.items(): w.writerow([k, *v])
with open(root + "lane_distance_matrix.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["depot"] + list(PLANTS))
    for dpt in DEPOTS: w.writerow([dpt] + [LANE_KM[(p, dpt)] for p in PLANTS])

# ---------------- depot inventory (monthly) ----------------
agg = defaultdict(lambda: [0, 0.0])
for r in rows:
    k = (r[5], r[2]); agg[k][0] += r[12]; agg[k][1] += r[12] * dict((c, v[3]) for c, v in CATEGORIES.items())[r[8]]
avg_km = defaultdict(list)
for r in rows: avg_km[r[5]].append(r[7])
months = sorted({r[2] for r in rows})
with open(root + "depot_inventory_monthly.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["depot", "month", "cases_received", "avg_inventory_days", "safety_stock_days", "closing_inventory_inr_lakh", "stockout_pct", "fill_rate_pct"])
    for dpt in DEPOTS:
        mean_km = sum(avg_km[dpt]) / len(avg_km[dpt])
        for m in months:
            cases, val = agg[(dpt, m)]
            season = SEASON[int(m[5:])]
            days_cover = 21 + mean_km / 160 + random.gauss(0, 1.8) + (season - 1) * 6
            ss = 6 + mean_km / 350 + random.gauss(0, 0.6)
            daily_val = val / 30.0
            inv_val = daily_val * days_cover / 1e5
            so = max(0.2, random.gauss(2.8 + max(0, season - 1) * 6, 0.8))
            w.writerow([dpt, m, cases, round(days_cover, 1), round(ss, 1), round(inv_val, 1), round(so, 2), round(100 - so * 0.9, 2)])

# ---------------- baseline summary (stdout) ----------------
tot = sum(r[20] for r in rows); cases = sum(r[12] for r in rows)
tkm = sum(r[13] * r[7] for r in rows)
print(f"Shipments {len(rows)}, cases {cases:,}, total cost INR {tot/1e7:.1f} cr")
print(f"Cost/case INR {tot/cases:.2f}; cost/tonne-km INR {tot/tkm:.2f}; avg km {sum(r[7] for r in rows)/len(rows):.0f}")
print(f"Avg weight util {sum(r[15] for r in rows)/len(rows):.2f}, cube util {sum(r[16] for r in rows)/len(rows):.2f}")
print(f"OTIF {sum(r[32] for r in rows)/len(rows):.1%}, on-time {sum(r[30] for r in rows)/len(rows):.1%}")
print(f"Avg plant TAT {sum(r[23] for r in rows)/len(rows):.1f} h, detention INR {sum(r[19] for r in rows)/1e5:.1f} lakh")
for t in ("Dedicated", "Contract", "Spot-Market"):
    s = [r for r in rows if r[11] == t]
    print(f"  {t}: {len(s)/len(rows):.1%} of trips, cost/case {sum(r[20] for r in s)/sum(r[12] for r in s):.2f}")
bym = defaultdict(int)
for r in rows: bym[r[2]] += 1
print("Trips by month:", dict(sorted(bym.items())))
cross = sum(1 for r in rows if r[7] > 1000) / len(rows)
print(f"Trips >1000 km: {cross:.1%}; rail-feasible: {sum(r[35] for r in rows)/len(rows):.1%}")
