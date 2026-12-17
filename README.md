# Synthetic India FMCG outbound road logistics dataset (FY2025-26)

All shipment records are **simulated** (seed 42, `generate.py`). They are not company data.
Real public information was used only to set realistic parameters.

## Files
| File | Content |
|---|---|
| `shipments.csv` | 30,000 plant-to-depot truck trips, Apr 2025 to Mar 2026, 37 columns |
| `depot_inventory_monthly.csv` | 29 depots x 12 months: inventory days, safety stock, stock-out %, fill rate |
| `plants.csv`, `depots.csv` | 7 plants and 29 depots (real city coordinates; fictional company, fictional plant roles) |
| `vehicle_types.csv` | Capacity, base rate per km, toll per km by truck type |
| `lane_distance_matrix.csv` | Estimated road km, every plant x depot |
| `generate.py` | Regenerates everything; change `N_SHIPMENTS` or parameters to rescale |

## Public anchors used for calibration
- Freight rates: fr8.in sample quotes (Mumbai-Delhi 1,414 km: 32 ft MXL about Rs 83,500, 20 ft about Rs 46,000; Hyderabad-Mumbai 706 km: MXL about Rs 31,750) and Shiprocket Cargo's published per-km ranges (14 ft Rs 18-35/km, 17-22 ft Rs 22-40/km). Base rates in `vehicle_types.csv` sit within these ranges.
- Truck productivity: ET Edge Insights cites roughly 250-300 km/day for an average Indian truck. Transit simulation uses about 330 km/day while moving.
- Turnaround: ICRA's 2019 note found GST and e-way bill cut truck turnaround time by about 18-20%. A government study reported by Livemint (2026) says loading and unloading delays dilute expressway gains. The plant turnaround median is set at 17 hours, with a long tail.
- Road distance: great-circle distance x 1.23, with a hill/NE uplift of 1.08. It reproduces Mumbai-Delhi within about 1%. Replace with Google/OSRM distances for real analysis.

## Built-in inefficiencies (so each lever has something to find)
- About 28% of trips are cross-plant supply (not from the nearest capable plant).
- 10% of trips are part loads. Average cube fill is 73% and weight fill 76%. 32 ft SXL trips are weight-bound.
- 21% spot-market trips, with peak-season surcharges (Diwali Oct 2025 peaks at 1.28x demand).
- Plant turnaround averages 19 hours. Detention is paid on contract and spot trips.
- 25% of trips are over 1,000 km on rail-feasible vehicle types (`rail_shift_feasible`).
- Month-end dispatch spike (days 21-31 carry 1.3x weight), and Sunday dips.
- About 83% OTIF baseline.

## Baseline headline numbers
Total freight and detention Rs 96.9 crore, 51.0 million cases, Rs 19.0 per case, Rs 4.46 per tonne-km, average haul 717 km.

## Known limits
- Rates are all-in (toll included). `toll_memo_inr` is an estimate shown for information only.
- Fuel, driver and fleet-owner cost structure are not modelled.
- Demand is not tied to any real company's volumes. Calibrate scale before drawing conclusions.

## Dashboard
`dashboard/index.html` is a single self-contained file (data embedded, no internet or libraries needed). Open it in any browser.
- Rebuild after changing data or model: `python3 generate.py && python3 savings_model.py && python3 dashboard/build_dashboard.py`
- Optional local server: `node dashboard/serve.js 8765`, then open http://localhost:8765
