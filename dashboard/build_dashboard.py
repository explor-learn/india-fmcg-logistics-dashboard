"""Builds a self-contained dashboard (index.html, no external libraries) from the CSVs."""
import csv, json, os

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
def rd(n): return list(csv.DictReader(open(os.path.join(ROOT, n))))

ship = rd("shipments.csv")
months = sorted({r["month"] for r in ship})
plants = sorted({r["origin_plant"] for r in ship})
depots = sorted({r["destination_depot"] for r in ship})
cats = sorted({r["category"] for r in ship})
vehs = ["14ft Eicher", "19ft ICV", "22ft ICV", "32ft SXL", "32ft MXL"]
cts = ["Dedicated", "Contract", "Spot-Market"]

trips = []
for r in ship:
    cost = float(r["total_cost_inr"])
    trips.append([
        months.index(r["month"]), plants.index(r["origin_plant"]), depots.index(r["destination_depot"]),
        cats.index(r["category"]), vehs.index(r["vehicle_type"]), cts.index(r["carrier_type"]),
        int(r["road_km"]), int(r["cases"]), round(cost), float(r["cube_util"]), float(r["weight_util"]),
        float(r["plant_turnaround_hrs"]), int(r["otif"]), int(r["rail_shift_feasible"]), int(r["detention_inr"]),
        round(float(r["weight_t"]) * int(r["road_km"]), 1), int(r["urgent_order"]), int(r["backhaul_loaded"]),
    ])

wf = [dict(lever=r["lever"], saving=float(r["pct_of_baseline"]), cr=float(r["saving_rs_crore"]), note=r["note"])
      for r in rd("lever_waterfall.csv") if r["lever"] != "TOTAL"]
inv = [dict(step=r["step"], days=float(r["days"])) for r in rd("inventory_bridge.csv")]
scen = rd("scenarios.csv")
assump = {r["assumption"]: r["value"] for r in rd("assumptions.csv")}

data = dict(months=months, plants=plants, depots=depots, cats=cats, vehs=vehs, cts=cts, trips=trips,
            wf=wf, inv=inv, scen=scen, assump=assump)

tpl = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "template.html")).read()
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html"), "w").write(
    tpl.replace("/*__DATA__*/null", json.dumps(data, separators=(",", ":"))))
print("built index.html", len(trips), "trips")
