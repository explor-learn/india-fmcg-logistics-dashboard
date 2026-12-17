"""
Lever-by-lever savings model on the synthetic shipments dataset.
Levers are applied SEQUENTIALLY, so overlaps are removed (each lever works on the
cost left by the previous one). Results are at constant FY25-26 prices.
Run: python3 savings_model.py
"""
import csv, math, datetime as dt
from collections import defaultdict

ROOT = "/projects/sandbox/india_fmcg_logistics_data/"

# ---------- assumptions (edit and re-run) ----------
A = {
    "network_realisation":        0.35,  # share of non-nearest-plant trips that can be re-sourced (stock, capacity limits)
    "consol_cube_target":         0.90,  # target cube fill after load building
    "consol_weight_target":       0.95,
    "consol_realisation":         0.60,  # share of theoretical saving captured (order calendar, service limits)
    "rail_share_of_eligible":     0.35,  # share of rail-feasible trips (>=1000 km, 32ft) moved to rail/coastal
    "rail_cost_ratio":            0.80,  # door-to-door rail cost vs road (first/last mile included)
    "spot_to_contract_share":     0.65,  # share of spot trips moved to reserved flex / contract capacity
    "contract_rate_target_idx":   0.97,  # contract tier price index (spot index ~1.0 + peak surcharge)
    "contract_auction_saving":    0.03,  # e-auction + direct fleet-owner sourcing on contract trips
    "backhaul_trip_share":        0.20,  # share of eligible long-lane trips that get a backhaul load
    "backhaul_rate_discount":     0.12,  # freight reduction when backhaul is available
    "plant_tat_factor":           0.45,  # plant turnaround after dock scheduling + mechanised loading
    "depot_unload_factor":        0.75,
    "tat_rate_passthrough":       0.03,  # share of transporter productivity gain passed on (contract + dedicated)
    "fuel_toll_saving":           0.024, # fuel cards, telematics driving, tyre mgmt, toll-aware routing (6% of ~40% fuel share)
    "leakage_saving":             0.010, # freight audit, e-POD matching, detention disputes
    "annual_cost_inflation":      0.06,  # diesel + driver + toll
}
import os
A["network_realisation"] = float(os.environ.get("NETWORK_REAL", A["network_realisation"]))
MIN_CHARGE = 4500
VEH = {r["vehicle_type"]: r for r in csv.DictReader(open(ROOT + "vehicle_types.csv"))}
for v in VEH.values():
    for k in ("cube_capacity_cbm", "weight_capacity_t", "base_rate_inr_per_km"):
        v[k] = float(v[k])

def rpk(veh, km):  # same functional form used to generate the data
    return VEH[veh]["base_rate_inr_per_km"] * (0.80 + 0.2 * (500.0 / max(km, 100)) ** 0.5)

# lane matrix and plant capability
plants_cat = {r["plant"]: r["categories_made"].split("|") for r in csv.DictReader(open(ROOT + "plants.csv"))}
lane = {}
with open(ROOT + "lane_distance_matrix.csv") as f:
    rd = csv.reader(f); hdr = next(rd)[1:]
    for row in rd:
        for p, km in zip(hdr, row[1:]): lane[(p, row[0])] = int(km)

# ---------- load trips ----------
T = []
for r in csv.DictReader(open(ROOT + "shipments.csv")):
    d = dt.date.fromisoformat(r["dispatch_date"])
    T.append(dict(
        id=r["shipment_id"], plant=r["origin_plant"], depot=r["destination_depot"], km=int(r["road_km"]),
        cat=r["category"], veh=r["vehicle_type"], ctype=r["carrier_type"], cases=int(r["cases"]),
        wt=float(r["weight_t"]), cbm=float(r["volume_cbm"]), f=float(r["freight_inr"]), det=float(r["detention_inr"]),
        plant_tat=float(r["plant_turnaround_hrs"]), depot_tat=float(r["depot_unload_hrs"]),
        backhaul=int(r["backhaul_loaded"]), rail=int(r["rail_shift_feasible"]),
        week=d.isocalendar()[:2], month=r["month"], n=len(T),
    ))
for t in T: t["f0"], t["det0"] = t["f"], t["det"]
BASE = sum(t["f"] + t["det"] for t in T)
CASES = sum(t["cases"] for t in T)
def total(): return sum(t["f"] + t["det"] for t in T)

steps = []  # (lever, saving_inr, note)
def record(name, before, note=""):
    steps.append((name, before - total(), note))

# ---------- 1. Network: serve each depot from nearest capable plant ----------
before = total(); moved = 0; elig = 0
for t in T:
    capable = [p for p, c in plants_cat.items() if t["cat"] in c]
    best = min(capable, key=lambda p: lane[(p, t["depot"])])
    if best != t["plant"] and lane[(best, t["depot"])] < t["km"]:
        elig += 1
        if (t["n"] % 100) < A["network_realisation"] * 100:
            nk = lane[(best, t["depot"])]
            new = max(MIN_CHARGE, t["f"] * (nk * rpk(t["veh"], nk)) / (t["km"] * rpk(t["veh"], t["km"])))
            t["f"], t["km"], t["plant"] = new, nk, best; moved += 1
record("1. Network: nearest-plant sourcing", before, f"{moved:,} of {elig:,} non-nearest trips re-sourced")

# ---------- 2. Load building / consolidation (order calendar + TMS) ----------
before = total()
G = defaultdict(list)
for t in T: G[(t["plant"], t["depot"], t["week"])].append(t)
trips_cut = 0
for (p, d, w), ts in G.items():
    n_old = len(ts)
    if n_old < 2: continue
    tv = max(ts, key=lambda x: VEH[x["veh"]]["cube_capacity_cbm"])["veh"]
    cap_c, cap_w = VEH[tv]["cube_capacity_cbm"], VEH[tv]["weight_capacity_t"]
    need = max(math.ceil(sum(x["cbm"] for x in ts) / (cap_c * A["consol_cube_target"])),
               math.ceil(sum(x["wt"] for x in ts) / (cap_w * A["consol_weight_target"])), 1)
    if need >= n_old: continue
    km = ts[0]["km"]
    idx = sum(x["f"] / (rpk(x["veh"], x["km"]) * x["km"]) for x in ts) / n_old
    new_cost = need * max(MIN_CHARGE, rpk(tv, km) * km * idx)
    old_cost = sum(x["f"] for x in ts)
    if new_cost >= old_cost: continue
    ratio = 1 - (1 - new_cost / old_cost) * A["consol_realisation"]
    for x in ts: x["f"] *= ratio; x["det"] *= ratio
    trips_cut += (n_old - need) * A["consol_realisation"]
record("2. Load building & order calendar", before, f"~{trips_cut:,.0f} fewer truck trips ({trips_cut/len(T):.1%})")

# ---------- 3. Mode shift: long-haul to rail / coastal ----------
before = total(); k = 0
for t in T:
    if t["rail"] and t["km"] >= 1000 and (t["n"] % 100) < A["rail_share_of_eligible"] * 100:
        t["f"] *= A["rail_cost_ratio"]; t["railed"] = 1; k += 1
RAIL_N = k
record("3. Mode shift to rail/coastal (long haul)", before, f"{k:,} trips shifted; adds ~2-3 transit days")

# ---------- 4. Carrier mix and procurement ----------
before = total()
for t in T:
    idx = t["f0"] / (rpk(t["veh"], t["km"]) * t["km"]) if t["km"] else 1
    if t["ctype"] == "Spot-Market" and (t["n"] % 100) < A["spot_to_contract_share"] * 100:
        if idx > A["contract_rate_target_idx"]: t["f"] *= A["contract_rate_target_idx"] / idx
        t["ctype2"] = "Contract"
    elif t["ctype"] == "Contract":
        t["f"] *= 1 - A["contract_auction_saving"]
record("4. Carrier mix: spot to contract, e-auction", before)

# ---------- 5. Backhaul ----------
before = total(); k = 0
for t in T:
    if t["km"] >= 300 and not t["backhaul"] and t["ctype"] != "Spot-Market" and (t["n"] % 100) < A["backhaul_trip_share"] * 100:
        t["f"] *= 1 - A["backhaul_rate_discount"]; k += 1
record("5. Backhaul and triangulation", before, f"{k:,} trips")

# ---------- 6. Turnaround and detention ----------
before = total()
for t in T:
    p2, d2 = t["plant_tat"] * A["plant_tat_factor"], t["depot_tat"] * A["depot_unload_factor"]
    old_h = max(0, t["plant_tat"] - 12) + max(0, t["depot_tat"] - 8)
    new_h = max(0, p2 - 12) + max(0, d2 - 8)
    if old_h > 0: t["det"] *= new_h / old_h
    if t["ctype"] in ("Dedicated", "Contract"): t["f"] *= 1 - A["tat_rate_passthrough"]
record("6. Turnaround: dock scheduling, detention", before)

# ---------- 7. Fuel and toll ----------
before = total()
for t in T: t["f"] *= 1 - A["fuel_toll_saving"]
record("7. Fuel, toll and driving behaviour", before)

# ---------- 8. Leakage ----------
before = total()
for t in T: t["f"] *= 1 - A["leakage_saving"]; t["det"] *= 1 - A["leakage_saving"]
record("8. Freight audit and e-POD leakage control", before)

# ---------- results ----------
FINAL = total(); NET = BASE - FINAL
lines = [("Baseline FY25-26 (Rs crore)", BASE / 1e7, "")]
cum = 0
with open(ROOT + "lever_waterfall.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["lever", "saving_rs_crore", "pct_of_baseline", "cumulative_pct", "note"])
    for name, s, note in steps:
        cum += s
        w.writerow([name, round(s / 1e7, 2), round(100 * s / BASE, 1), round(100 * cum / BASE, 1), note])
    w.writerow(["TOTAL", round(NET / 1e7, 2), round(100 * NET / BASE, 1), round(100 * NET / BASE, 1), ""])

# scenarios: scale every lever saving
with open(ROOT + "scenarios.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["scenario", "real_saving_pct", "cost_per_case_rs_fy26_prices", "nominal_change_vs_fy26_after_2yrs_pct"])
    infl = (1 + A["annual_cost_inflation"]) ** 2
    for nm, k in (("Low (60% of base)", 0.6), ("Base", 1.0), ("High (120% of base)", 1.2)):
        fin = BASE - NET * k
        # real saving is measured against a baseline that inflates the same way, so it is unchanged by inflation;
        # nominal change shows what finance would see if inflation is not offset by other means
        w.writerow([nm, round(100 * NET * k / BASE, 1), round(fin / CASES, 2), round(100 * (fin * infl / BASE - 1), 1)])

with open(ROOT + "assumptions.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["assumption", "value"])
    for k, v in A.items(): w.writerow([k, v])

# per-lane view (top lanes by saving)
lane_save = defaultdict(lambda: [0.0, 0.0, 0])
for t in T:
    k = (t["plant"], t["depot"])
    lane_save[k][0] += (t["f0"] + t["det0"]); lane_save[k][1] += (t["f"] + t["det"]); lane_save[k][2] += 1
# (lanes re-keyed by new plant; shows where cost lands after re-sourcing)
with open(ROOT + "lane_cost_after.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["plant", "depot", "trips", "cost_before_rs_lakh", "cost_after_rs_lakh"])
    for (p, d), (b, a, n) in sorted(lane_save.items(), key=lambda x: -(x[1][0] - x[1][1]))[:40]:
        w.writerow([p, d, n, round(b / 1e5, 1), round(a / 1e5, 1)])

print(f"Baseline Rs {BASE/1e7:.1f} cr | cost/case Rs {BASE/CASES:.2f}")
for name, s, note in steps: print(f"{name:48s} Rs {s/1e7:6.2f} cr  {100*s/BASE:5.1f}%  {note}")
print(f"TOTAL saving Rs {NET/1e7:.1f} cr = {100*NET/BASE:.1f}% -> cost/case Rs {FINAL/CASES:.2f}")
print(open(ROOT + "scenarios.csv").read())

# ---------- inventory bridge (depot days of cover) ----------
inv = list(csv.DictReader(open(ROOT + "depot_inventory_monthly.csv")))
wts = [float(r["cases_received"]) for r in inv]
def wavg(key): return sum(float(r[key]) * w for r, w in zip(inv, wts)) / sum(wts)
base_days, base_ss = wavg("avg_inventory_days"), wavg("safety_stock_days")
bridge = [("Baseline days of cover (case-weighted)", base_days)]
d_ss = -base_ss * 0.40                    # lead-time variability halved by control tower, e-POD, gate automation (safety stock ~ variability)
d_pool = -(base_ss + d_ss) * (1 - (22 / 29) ** 0.5)  # 29 -> 22 depots pools safety stock (square-root law)
d_cycle = +1.0                            # order calendar and load building hold orders ~1 day longer on average
rail_share = RAIL_N / len(T)                   # share of trips on rail
d_pipe = +2.5 * rail_share                # rail adds ~2.5 transit days on shifted trips
d_dist = -0.10 * (base_days - base_ss)    # distributor-side stock cuts via pull replenishment (assumed 10% of cycle stock)
for nm, v in (("Lead-time reliability (safety stock -40%)", d_ss), ("Depot pooling 29 to 22 nodes", d_pool),
              ("Order calendar / load-building (cycle stock)", d_cycle), ("Rail pipeline stock", d_pipe),
              ("Pull-based replenishment (distributor/depot cycle stock)", d_dist)):
    bridge.append((nm, v))
end_days = base_days + sum(v for _, v in bridge[1:])
bridge.append(("End-state days of cover", end_days))
with open(ROOT + "inventory_bridge.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["step", "days"])
    for nm, v in bridge: w.writerow([nm, round(v, 2)])
print()
for nm, v in bridge: print(f"{nm:60s} {v:6.2f}")
print(f"Inventory reduction: {100*(1-end_days/base_days):.1f}%  (target 30%)")
