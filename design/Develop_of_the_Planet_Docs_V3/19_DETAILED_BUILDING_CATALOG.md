# Detailed building catalog V3
**64 building types — 17 preserved economic-core; 47 expanded.** All rates are proposed game balance, not real construction engineering. This is a complete candidate catalog for the defined product scope. The JSON is generated from buildings_source.tsv; regenerate after changing the catalog source. All values use the V2 economic units in 15 and V3 additions in 18. Quantities are nominal at full utilization. Construction cash is the total contract budget inclusive of material procurement and construction labor; do not charge materials twice. Asset names are requirements, not files delivered.
## Building records
Each entry contains the progression stage, footprint, owner, construction duration and budget, staffing, inputs, output/service capacity, maintenance, site, environment, material bill, and visual/animation brief. Stage is a minimum; phase gating still applies.
### 01. Housing District — housing_district
- **Availability:** Residential · economic_core · stage 1; Enterprise owner; 1 plot(s).
- **Build:** 3,000,000 C; 8 hours; bill: timber 100, stone 150, cement 80, steel 20 lots.
- **Operation:** 1,000 posts; 2,000 C upkeep/day plus funded payroll; inputs/day: water 0.5, power 0.5; outputs or capacity: beds 50000.
- **Site/environment:** Urban serviced plot; environment weight 0.
- **3D asset:** Modern apartment blocks, courtyard and access road. Operational animation: Window lights. Base asset bld_housing_district; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 02. Farm — farm
- **Availability:** Agriculture · economic_core · stage 1; Enterprise owner; 1 plot(s).
- **Build:** 1,200,000 C; 4 hours; bill: timber 40, stone 60, machinery 4 lots.
- **Operation:** 8,000 posts; 1,500 C upkeep/day plus funded payroll; inputs/day: water 15, power 5; outputs or capacity: food 100.
- **Site/environment:** Arable land; environment weight 1.
- **3D asset:** Crop fields, farm sheds, irrigation. Operational animation: Slow tractor silhouette, crop variation. Base asset bld_farm; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 03. Water Plant — water_plant
- **Availability:** Utilities · economic_core · stage 1; Enterprise owner; 1 plot(s).
- **Build:** 1,700,000 C; 6 hours; bill: stone 100, cement 60, steel 15 lots.
- **Operation:** 2,000 posts; 1,000 C upkeep/day plus funded payroll; inputs/day: power 5; outputs or capacity: water 150.
- **Site/environment:** Freshwater source and network; environment weight 1.
- **3D asset:** Treatment buildings, tanks and pipe manifold. Operational animation: Water surface shimmer. Base asset bld_water_plant; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 04. Renewable Power Plant — renewable_power
- **Availability:** Utilities · economic_core · stage 1; Enterprise owner; 1 plot(s).
- **Build:** 2,000,000 C; 6 hours; bill: stone 100, cement 50, steel 20, machinery 8 lots.
- **Operation:** 3,000 posts; 1,500 C upkeep/day plus funded payroll; inputs/day: —; outputs or capacity: power 150.
- **Site/environment:** Renewable resource potential and grid; environment weight 0.
- **3D asset:** Solar panels and compact wind turbines. Operational animation: Turbine rotation. Base asset bld_renewable_power; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 05. Timber Mill — timber_mill
- **Availability:** Extraction · economic_core · stage 2; Enterprise owner; 1 plot(s).
- **Build:** 900,000 C; 4 hours; bill: timber 20, stone 50, machinery 4 lots.
- **Operation:** 3,000 posts; 900 C upkeep/day plus funded payroll; inputs/day: water 2, power 10, forest deposit 100; outputs or capacity: timber 100.
- **Site/environment:** Renewable forest deposit; environment weight 2.
- **3D asset:** Covered mill, timber stacks. Operational animation: Conveyor loop. Base asset bld_timber_mill; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 06. Stone Quarry — quarry
- **Availability:** Extraction · economic_core · stage 2; Enterprise owner; 1 plot(s).
- **Build:** 900,000 C; 4 hours; bill: timber 20, stone 30, machinery 4 lots.
- **Operation:** 3,000 posts; 900 C upkeep/day plus funded payroll; inputs/day: water 2, power 10, stone deposit 100; outputs or capacity: stone 100.
- **Site/environment:** Stone deposit; environment weight 2.
- **3D asset:** Terraced quarry, crusher and piles. Operational animation: Slow conveyor. Base asset bld_quarry; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 07. Iron Ore Mine — iron_mine
- **Availability:** Extraction · economic_core · stage 2; Enterprise owner; 1 plot(s).
- **Build:** 1,100,000 C; 5 hours; bill: timber 40, stone 80, machinery 5 lots.
- **Operation:** 4,000 posts; 1,000 C upkeep/day plus funded payroll; inputs/day: water 5, power 15, iron deposit 100; outputs or capacity: iron ore 100.
- **Site/environment:** Iron deposit; environment weight 3.
- **3D asset:** Open extraction terraces and ore storage. Operational animation: Haul vehicle loop. Base asset bld_iron_mine; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 08. Fuel Works — fuel_works
- **Availability:** Extraction · economic_core · stage 2; Enterprise owner; 1 plot(s).
- **Build:** 1,800,000 C; 6 hours; bill: stone 80, cement 50, steel 20, machinery 6 lots.
- **Operation:** 4,000 posts; 1,200 C upkeep/day plus funded payroll; inputs/day: water 5, power 10, fuel deposit 50; outputs or capacity: fuel 50.
- **Site/environment:** Fuel deposit; environment weight 4.
- **3D asset:** Industrial fuel storage and processing buildings. Operational animation: Indicator lights. Base asset bld_fuel_works; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 09. Steel Mill — steel_mill
- **Availability:** Manufacturing · economic_core · stage 2; Enterprise owner; 1 plot(s).
- **Build:** 3,000,000 C; 10 hours; bill: stone 150, cement 80, steel 30, machinery 10 lots.
- **Operation:** 6,000 posts; 2,500 C upkeep/day plus funded payroll; inputs/day: iron ore 80, fuel 20, water 5, power 20; outputs or capacity: steel 40.
- **Site/environment:** Industrial zone; environment weight 6.
- **3D asset:** Heavy mill halls and chimneys. Operational animation: Subtle chimney emissions. Base asset bld_steel_mill; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 10. Cement Mill — cement_mill
- **Availability:** Manufacturing · economic_core · stage 2; Enterprise owner; 1 plot(s).
- **Build:** 2,200,000 C; 8 hours; bill: stone 100, cement 30, steel 25, machinery 8 lots.
- **Operation:** 4,000 posts; 1,800 C upkeep/day plus funded payroll; inputs/day: stone 80, fuel 8, water 5, power 15; outputs or capacity: cement 60.
- **Site/environment:** Industrial zone; environment weight 5.
- **3D asset:** Silos, conveyors, enclosed production hall. Operational animation: Conveyor and dust effect. Base asset bld_cement_mill; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 11. Machinery Factory — machine_factory
- **Availability:** Manufacturing · economic_core · stage 3; Enterprise owner; 1 plot(s).
- **Build:** 4,000,000 C; 12 hours; bill: stone 150, cement 100, steel 50, machinery 10 lots.
- **Operation:** 5,000 posts; 3,000 C upkeep/day plus funded payroll; inputs/day: steel 20, fuel 5, water 5, power 30; outputs or capacity: machinery 12.
- **Site/environment:** Industrial zone; environment weight 3.
- **3D asset:** Modern assembly hall and loading bays. Operational animation: Door and status lights. Base asset bld_machine_factory; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 12. Warehouse — warehouse
- **Availability:** Logistics · economic_core · stage 1; Enterprise owner; 1 plot(s).
- **Build:** 800,000 C; 4 hours; bill: timber 30, stone 70, cement 30 lots.
- **Operation:** 1,000 posts; 800 C upkeep/day plus funded payroll; inputs/day: water 1, power 2; outputs or capacity: storage lots 5000.
- **Site/environment:** Road-connected plot; environment weight 0.
- **3D asset:** Modular distribution shed. Operational animation: Loading bay lights. Base asset bld_warehouse; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 13. Transport Terminal — transport_terminal
- **Availability:** Logistics · economic_core · stage 1; Enterprise owner; 1 plot(s).
- **Build:** 1,500,000 C; 6 hours; bill: stone 100, cement 60, steel 25 lots.
- **Operation:** 2,000 posts; 1,000 C upkeep/day plus funded payroll; inputs/day: water 1, power 5, fuel 2; outputs or capacity: handling lots 1000.
- **Site/environment:** Road connection; environment weight 1.
- **3D asset:** Cargo platforms, loading ramps and sheds. Operational animation: Cargo movement. Base asset bld_transport_terminal; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 14. Clinic — clinic
- **Availability:** Public services · economic_core · stage 1; Public owner; 1 plot(s).
- **Build:** 1,400,000 C; 6 hours; bill: stone 80, cement 40, steel 10 lots.
- **Operation:** 3,000 posts; 1,000 C upkeep/day plus funded payroll; inputs/day: water 2, power 4, medicine 2; outputs or capacity: health coverage 100000.
- **Site/environment:** Serviced urban zone; environment weight 0.
- **3D asset:** Low-rise contemporary medical center. Operational animation: Window lights. Base asset bld_clinic; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 15. Education Center — education_center
- **Availability:** Public services · economic_core · stage 1; Public owner; 1 plot(s).
- **Build:** 1,400,000 C; 6 hours; bill: stone 80, cement 40, steel 10 lots.
- **Operation:** 3,000 posts; 1,000 C upkeep/day plus funded payroll; inputs/day: water 2, power 4; outputs or capacity: education coverage 100000.
- **Site/environment:** Serviced urban zone; environment weight 0.
- **3D asset:** Campus buildings and landscaped courtyard. Operational animation: Window lights. Base asset bld_education_center; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 16. Medicine Laboratory — medicine_lab
- **Availability:** Manufacturing · economic_core · stage 2; Enterprise owner; 1 plot(s).
- **Build:** 2,400,000 C; 8 hours; bill: stone 100, cement 60, steel 20, machinery 6 lots.
- **Operation:** 3,000 posts; 2,000 C upkeep/day plus funded payroll; inputs/day: timber 10, fuel 4, water 5, power 12; outputs or capacity: medicine 20.
- **Site/environment:** Industrial serviced zone; environment weight 1.
- **3D asset:** Clean biomedical research-production facility. Operational animation: Ventilation animation. Base asset bld_medicine_lab; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 17. Consumer Goods Workshop — consumer_workshop
- **Availability:** Manufacturing · economic_core · stage 2; Enterprise owner; 1 plot(s).
- **Build:** 1,600,000 C; 6 hours; bill: stone 80, cement 40, steel 10, machinery 3 lots.
- **Operation:** 3,000 posts; 1,000 C upkeep/day plus funded payroll; inputs/day: timber 20, fuel 2, water 5, power 10; outputs or capacity: consumer goods 100.
- **Site/environment:** Industrial serviced zone; environment weight 1.
- **3D asset:** Small modern manufacturing facility. Operational animation: Loading light loop. Base asset bld_consumer_workshop; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 18. Automated Greenhouse — greenhouse
- **Availability:** Agriculture · civilian_expansion · stage 3; Enterprise owner; 1 plot(s).
- **Build:** 3,200,000 C; 10 hours; bill: timber 40, stone 80, cement 60, steel 20, machinery 5 lots.
- **Operation:** 3,500 posts; 2,200 C upkeep/day plus funded payroll; inputs/day: water 8, power 20, agri inputs 4; outputs or capacity: food 160.
- **Site/environment:** Arable site with utilities; environment weight 1.
- **3D asset:** Glazed greenhouse complex. Operational animation: Ventilation fans. Base asset bld_greenhouse; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 19. Livestock Farm — livestock_farm
- **Availability:** Agriculture · civilian_expansion · stage 2; Enterprise owner; 1 plot(s).
- **Build:** 2,600,000 C; 8 hours; bill: timber 40, stone 80, cement 60, steel 20, machinery 5 lots.
- **Operation:** 5,000 posts; 1,800 C upkeep/day plus funded payroll; inputs/day: water 20, power 8, agri inputs 2; outputs or capacity: food 140.
- **Site/environment:** Arable serviced zone; environment weight 3.
- **3D asset:** Agricultural barns and pasture enclosures. Operational animation: Ventilation fans; no individual creatures required. Base asset bld_livestock_farm; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 20. Coastal Fishery — fishery
- **Availability:** Agriculture · civilian_expansion · stage 2; Enterprise owner; 1 plot(s).
- **Build:** 2,400,000 C; 8 hours; bill: timber 40, stone 80, cement 60, steel 20, machinery 5 lots.
- **Operation:** 4,500 posts; 2,000 C upkeep/day plus funded payroll; inputs/day: water 3, power 8, fuel 3, fish deposit 120; outputs or capacity: food 120.
- **Site/environment:** Coast and renewable fishing stock; environment weight 1.
- **3D asset:** Fishing docks and processing sheds. Operational animation: Small boat loop. Base asset bld_fishery; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 21. Cold Storage Center — cold_storage
- **Availability:** Logistics · civilian_expansion · stage 3; Enterprise owner; 1 plot(s).
- **Build:** 2,100,000 C; 8 hours; bill: timber 40, stone 80, cement 60, steel 20, machinery 5 lots.
- **Operation:** 1,200 posts; 1,700 C upkeep/day plus funded payroll; inputs/day: water 1, power 12; outputs or capacity: cold storage lots 3000.
- **Site/environment:** Road and power connection; environment weight 1.
- **3D asset:** Insulated storage buildings. Operational animation: Cooling fan motion. Base asset bld_cold_storage; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 22. Desalination Facility — desalination
- **Availability:** Utilities · civilian_expansion · stage 3; Enterprise owner; 2 plot(s).
- **Build:** 5,000,000 C; 14 hours; bill: timber 80, stone 160, cement 120, steel 40, machinery 10 lots.
- **Operation:** 2,500 posts; 3,500 C upkeep/day plus funded payroll; inputs/day: power 30; outputs or capacity: water 400.
- **Site/environment:** Coastal network-connected site; environment weight 2.
- **3D asset:** Coastal modern treatment complex. Operational animation: Water channel shimmer. Base asset bld_desalination; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 23. Hydroelectric Dam — hydropower
- **Availability:** Utilities · civilian_expansion · stage 4; Enterprise owner; 3 plot(s).
- **Build:** 12,000,000 C; 30 hours; bill: timber 120, stone 240, cement 180, steel 60, machinery 15 lots.
- **Operation:** 3,000 posts; 5,000 C upkeep/day plus funded payroll; inputs/day: —; outputs or capacity: power 600.
- **Site/environment:** Validated river site and grid; environment weight 1.
- **3D asset:** Large dam and reservoir powerhouse. Operational animation: Water spillway loop. Base asset bld_hydropower; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 24. Solar Energy Park — solar_farm
- **Availability:** Utilities · civilian_expansion · stage 3; Enterprise owner; 2 plot(s).
- **Build:** 4,800,000 C; 14 hours; bill: timber 80, stone 160, cement 120, steel 40, machinery 10 lots.
- **Operation:** 2,000 posts; 2,500 C upkeep/day plus funded payroll; inputs/day: —; outputs or capacity: power 320.
- **Site/environment:** High solar potential; environment weight 0.
- **3D asset:** Rows of realistic photovoltaic arrays. Operational animation: Subtle panel orientation if supported. Base asset bld_solar_farm; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 25. Wind Energy Park — wind_farm
- **Availability:** Utilities · civilian_expansion · stage 3; Enterprise owner; 2 plot(s).
- **Build:** 5,200,000 C; 14 hours; bill: timber 80, stone 160, cement 120, steel 40, machinery 10 lots.
- **Operation:** 2,500 posts; 3,000 C upkeep/day plus funded payroll; inputs/day: —; outputs or capacity: power 350.
- **Site/environment:** High wind potential; environment weight 0.
- **3D asset:** Modern wind turbines and service road. Operational animation: Rotor rotation. Base asset bld_wind_farm; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 26. Thermal Power Station — thermal_power
- **Availability:** Utilities · civilian_expansion · stage 3; Enterprise owner; 2 plot(s).
- **Build:** 7,000,000 C; 18 hours; bill: timber 80, stone 160, cement 120, steel 40, machinery 10 lots.
- **Operation:** 3,500 posts; 4,500 C upkeep/day plus funded payroll; inputs/day: fuel 30, water 20; outputs or capacity: power 450.
- **Site/environment:** Industrial utilities and grid; environment weight 9.
- **3D asset:** Modern thermal station with turbine hall. Operational animation: Subtle steam and chimney effect. Base asset bld_thermal_power; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 27. Nuclear Power Station — nuclear_power
- **Availability:** Utilities · civilian_expansion · stage 5; Enterprise owner; 4 plot(s).
- **Build:** 35,000,000 C; 72 hours; bill: timber 160, stone 320, cement 240, steel 80, machinery 20 lots.
- **Operation:** 8,000 posts; 18,000 C upkeep/day plus funded payroll; inputs/day: energy service 5, water 60; outputs or capacity: power 2000.
- **Site/environment:** Designated advanced power site and grid; environment weight 2.
- **3D asset:** Modern containment domes, cooling towers, switchyard. Operational animation: Light cooling-tower water vapor only during operation. Base asset bld_nuclear_power; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 28. Advanced Energy Service Works — energy_service_works
- **Availability:** Manufacturing · civilian_expansion · stage 5; Enterprise owner; 2 plot(s).
- **Build:** 12,000,000 C; 30 hours; bill: timber 80, stone 160, cement 120, steel 40, machinery 10 lots.
- **Operation:** 3,500 posts; 6,000 C upkeep/day plus funded payroll; inputs/day: components 4, power 20, water 10; outputs or capacity: energy service 10.
- **Site/environment:** Advanced industrial zone; environment weight 1.
- **3D asset:** Fictional high-tech energy service complex. Operational animation: Cooling fans and status lights. Base asset bld_energy_service_works; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 29. Copper Ore Mine — copper_mine
- **Availability:** Extraction · civilian_expansion · stage 3; Enterprise owner; 1 plot(s).
- **Build:** 2,200,000 C; 8 hours; bill: timber 40, stone 80, cement 60, steel 20, machinery 5 lots.
- **Operation:** 4,000 posts; 1,500 C upkeep/day plus funded payroll; inputs/day: water 5, power 15, copper deposit 200; outputs or capacity: copper ore 200.
- **Site/environment:** Copper deposit; environment weight 3.
- **3D asset:** Terraced mine and haul roads. Operational animation: Conveyor loop. Base asset bld_copper_mine; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 30. Copper Refinery — copper_refinery
- **Availability:** Manufacturing · civilian_expansion · stage 3; Enterprise owner; 2 plot(s).
- **Build:** 5,500,000 C; 14 hours; bill: timber 80, stone 160, cement 120, steel 40, machinery 10 lots.
- **Operation:** 4,500 posts; 3,000 C upkeep/day plus funded payroll; inputs/day: copper ore 100, fuel 10, water 10, power 25; outputs or capacity: copper 35.
- **Site/environment:** Industrial serviced zone; environment weight 5.
- **3D asset:** Refinery halls and cooling systems. Operational animation: Subtle steam. Base asset bld_copper_refinery; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 31. Chemical Goods Factory — chemical_works
- **Availability:** Manufacturing · civilian_expansion · stage 3; Enterprise owner; 2 plot(s).
- **Build:** 4,200,000 C; 12 hours; bill: timber 80, stone 160, cement 120, steel 40, machinery 10 lots.
- **Operation:** 3,500 posts; 2,700 C upkeep/day plus funded payroll; inputs/day: fuel 10, water 10, power 20; outputs or capacity: chemicals 100.
- **Site/environment:** Industrial serviced zone; environment weight 4.
- **3D asset:** Industrial vessels and enclosed processing buildings. Operational animation: Ventilation fans. Base asset bld_chemical_works; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 32. Electronics Factory — electronics_plant
- **Availability:** Manufacturing · civilian_expansion · stage 4; Enterprise owner; 2 plot(s).
- **Build:** 9,000,000 C; 24 hours; bill: timber 80, stone 160, cement 120, steel 40, machinery 10 lots.
- **Operation:** 5,000 posts; 5,500 C upkeep/day plus funded payroll; inputs/day: copper 10, chemicals 20, power 30, water 12; outputs or capacity: electronics 70.
- **Site/environment:** Advanced industrial zone; environment weight 2.
- **3D asset:** Clean manufacturing campus. Operational animation: Status lights and cooling fans. Base asset bld_electronics_plant; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 33. Components Factory — components_plant
- **Availability:** Manufacturing · civilian_expansion · stage 4; Enterprise owner; 2 plot(s).
- **Build:** 8,000,000 C; 20 hours; bill: timber 80, stone 160, cement 120, steel 40, machinery 10 lots.
- **Operation:** 4,000 posts; 4,500 C upkeep/day plus funded payroll; inputs/day: steel 8, electronics 10, water 8, power 25; outputs or capacity: components 20.
- **Site/environment:** Advanced industrial zone; environment weight 2.
- **3D asset:** Precision manufacturing halls and loading bays. Operational animation: Loading bay motion. Base asset bld_components_plant; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 34. Agricultural Supply Works — agri_supply
- **Availability:** Manufacturing · civilian_expansion · stage 2; Enterprise owner; 1 plot(s).
- **Build:** 2,800,000 C; 10 hours; bill: timber 40, stone 80, cement 60, steel 20, machinery 5 lots.
- **Operation:** 2,500 posts; 1,600 C upkeep/day plus funded payroll; inputs/day: fuel 4, timber 10, water 5, power 8; outputs or capacity: agri inputs 40.
- **Site/environment:** Industrial serviced zone; environment weight 1.
- **3D asset:** Agricultural supply warehouse and workshop. Operational animation: Conveyor loop. Base asset bld_agri_supply; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 35. High-Density Residential Complex — apartment_complex
- **Availability:** Residential · civilian_expansion · stage 3; Enterprise owner; 2 plot(s).
- **Build:** 7,000,000 C; 18 hours; bill: timber 80, stone 160, cement 120, steel 40, machinery 10 lots.
- **Operation:** 1,800 posts; 3,500 C upkeep/day plus funded payroll; inputs/day: water 2, power 4; outputs or capacity: beds 140000.
- **Site/environment:** Urban serviced zone; environment weight 1.
- **3D asset:** Contemporary residential towers and urban gardens. Operational animation: Window lighting. Base asset bld_apartment_complex; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 36. Commercial Center — commercial_center
- **Availability:** Commerce · civilian_expansion · stage 3; Enterprise owner; 2 plot(s).
- **Build:** 7,000,000 C; 16 hours; bill: timber 80, stone 160, cement 120, steel 40, machinery 10 lots.
- **Operation:** 5,000 posts; 4,500 C upkeep/day plus funded payroll; inputs/day: water 8, power 15, consumer goods 20; outputs or capacity: retail service 20000.
- **Site/environment:** Urban road-connected zone; environment weight 1.
- **3D asset:** Modern mall and office complex. Operational animation: Sign lighting and ventilation. Base asset bld_commercial_center; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 37. Five-Star Hotel — hotel
- **Availability:** Commerce · civilian_expansion · stage 4; Enterprise owner; 2 plot(s).
- **Build:** 12,000,000 C; 24 hours; bill: timber 80, stone 160, cement 120, steel 40, machinery 10 lots.
- **Operation:** 3,000 posts; 6,000 C upkeep/day plus funded payroll; inputs/day: water 15, power 18, food 5, consumer goods 5; outputs or capacity: hospitality service 5000.
- **Site/environment:** Urban or scenic serviced zone; environment weight 1.
- **3D asset:** Elegant five-star hotel, glass facade, entrance and gardens. Operational animation: Facade lights and fountain loop. Base asset bld_hotel; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 38. University — university
- **Availability:** Public services · civilian_expansion · stage 4; Public owner; 2 plot(s).
- **Build:** 9,000,000 C; 24 hours; bill: timber 80, stone 160, cement 120, steel 40, machinery 10 lots.
- **Operation:** 4,500 posts; 4,500 C upkeep/day plus funded payroll; inputs/day: water 8, power 12; outputs or capacity: education coverage 250000, research points 30.
- **Site/environment:** Urban serviced zone; environment weight 0.
- **3D asset:** Modern university campus and library. Operational animation: Window lights. Base asset bld_university; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 39. Regional Hospital — hospital
- **Availability:** Public services · civilian_expansion · stage 3; Public owner; 2 plot(s).
- **Build:** 8,000,000 C; 20 hours; bill: timber 80, stone 160, cement 120, steel 40, machinery 10 lots.
- **Operation:** 6,000 posts; 6,000 C upkeep/day plus funded payroll; inputs/day: water 10, power 18, medicine 6; outputs or capacity: health coverage 350000.
- **Site/environment:** Urban serviced zone; environment weight 0.
- **3D asset:** Large modern hospital complex. Operational animation: Building and ambulance bay lights. Base asset bld_hospital; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 40. AI Research Center — ai_research_center
- **Availability:** Research · civilian_expansion · stage 5; Public owner; 2 plot(s).
- **Build:** 18,000,000 C; 36 hours; bill: timber 80, stone 160, cement 120, steel 40, machinery 10 lots.
- **Operation:** 4,000 posts; 9,000 C upkeep/day plus funded payroll; inputs/day: water 10, power 40, electronics 2; outputs or capacity: research points 90.
- **Site/environment:** Research district and grid; environment weight 1.
- **3D asset:** Modern research campus, glass towers and data annex. Operational animation: Server cooling fan loops. Base asset bld_ai_research_center; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 41. Science Research Campus — research_campus
- **Availability:** Research · civilian_expansion · stage 4; Public owner; 2 plot(s).
- **Build:** 10,000,000 C; 24 hours; bill: timber 80, stone 160, cement 120, steel 40, machinery 10 lots.
- **Operation:** 3,500 posts; 5,500 C upkeep/day plus funded payroll; inputs/day: water 8, power 20, machinery 0.5; outputs or capacity: research points 55.
- **Site/environment:** Education and utility access; environment weight 0.
- **3D asset:** Modern laboratory campus and landscaped grounds. Operational animation: Window and status lights. Base asset bld_research_campus; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 42. Data Center — data_center
- **Availability:** Research · civilian_expansion · stage 5; Enterprise owner; 2 plot(s).
- **Build:** 15,000,000 C; 30 hours; bill: timber 80, stone 160, cement 120, steel 40, machinery 10 lots.
- **Operation:** 1,500 posts; 8,500 C upkeep/day plus funded payroll; inputs/day: water 16, power 60, electronics 1; outputs or capacity: compute service 100.
- **Site/environment:** Advanced grid and network; environment weight 2.
- **3D asset:** Modern secure server buildings and cooling plant. Operational animation: Cooling fans. Base asset bld_data_center; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 43. Road Junction and Freight Hub — road_hub
- **Availability:** Infrastructure · civilian_expansion · stage 2; Public owner; 1 plot(s).
- **Build:** 2,500,000 C; 8 hours; bill: timber 40, stone 80, cement 60, steel 20, machinery 5 lots.
- **Operation:** 500 posts; 1,500 C upkeep/day plus funded payroll; inputs/day: power 2; outputs or capacity: road throughput 400.
- **Site/environment:** Connected road node; environment weight 0.
- **3D asset:** Highway interchange and freight lanes. Operational animation: Traffic icon loop. Base asset bld_road_hub; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 44. Rail Freight Terminal — rail_terminal
- **Availability:** Logistics · civilian_expansion · stage 3; Enterprise owner; 2 plot(s).
- **Build:** 7,000,000 C; 18 hours; bill: timber 80, stone 160, cement 120, steel 40, machinery 10 lots.
- **Operation:** 3,500 posts; 4,500 C upkeep/day plus funded payroll; inputs/day: water 3, power 12, fuel 3; outputs or capacity: handling lots 3500.
- **Site/environment:** Valid rail connection; environment weight 1.
- **3D asset:** Rail platforms, warehouses and freight tracks. Operational animation: Freight train loop. Base asset bld_rail_terminal; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 45. International Seaport — seaport
- **Availability:** Logistics · civilian_expansion · stage 3; Enterprise owner; 3 plot(s).
- **Build:** 11,000,000 C; 24 hours; bill: timber 120, stone 240, cement 180, steel 60, machinery 15 lots.
- **Operation:** 5,000 posts; 6,500 C upkeep/day plus funded payroll; inputs/day: water 5, power 20, fuel 6; outputs or capacity: handling lots 5000.
- **Site/environment:** Navigable coast and shipping route; environment weight 2.
- **3D asset:** Container cranes, piers and cargo ships. Operational animation: Crane motion and vessel drift. Base asset bld_seaport; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 46. International Airport — airport
- **Availability:** Logistics · civilian_expansion · stage 4; Enterprise owner; 4 plot(s).
- **Build:** 20,000,000 C; 36 hours; bill: timber 160, stone 320, cement 240, steel 80, machinery 20 lots.
- **Operation:** 5,000 posts; 9,000 C upkeep/day plus funded payroll; inputs/day: water 8, power 25, fuel 8; outputs or capacity: handling lots 1500, passenger service 20000.
- **Site/environment:** Flat area and valid air route; environment weight 3.
- **3D asset:** Modern airport terminals and runways. Operational animation: Aircraft taxi silhouette loop. Base asset bld_airport; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 47. Water Distribution Hub — water_network
- **Availability:** Infrastructure · civilian_expansion · stage 2; Public owner; 1 plot(s).
- **Build:** 2,000,000 C; 6 hours; bill: timber 40, stone 80, cement 60, steel 20, machinery 5 lots.
- **Operation:** 800 posts; 1,200 C upkeep/day plus funded payroll; inputs/day: power 2; outputs or capacity: water throughput 500.
- **Site/environment:** Connected water network; environment weight 0.
- **3D asset:** Pumping station and pipe access chambers. Operational animation: Water pump indicator. Base asset bld_water_network; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 48. Grid Substation — grid_substation
- **Availability:** Infrastructure · civilian_expansion · stage 2; Public owner; 1 plot(s).
- **Build:** 2,000,000 C; 6 hours; bill: timber 40, stone 80, cement 60, steel 20, machinery 5 lots.
- **Operation:** 800 posts; 1,200 C upkeep/day plus funded payroll; inputs/day: —; outputs or capacity: power throughput 600.
- **Site/environment:** Connected grid; environment weight 0.
- **3D asset:** Modern electrical switchyard. Operational animation: Status indicator. Base asset bld_grid_substation; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 49. Recycling and Waste Center — recycling_center
- **Availability:** Public services · civilian_expansion · stage 3; Public owner; 2 plot(s).
- **Build:** 5,000,000 C; 14 hours; bill: timber 80, stone 160, cement 120, steel 40, machinery 10 lots.
- **Operation:** 2,500 posts; 3,000 C upkeep/day plus funded payroll; inputs/day: water 4, power 10; outputs or capacity: cleanup service 200.
- **Site/environment:** Urban or industrial service area; environment weight -3.
- **3D asset:** Modern recycling halls and waste sorting yard. Operational animation: Conveyor loop. Base asset bld_recycling_center; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 50. Government Administration Center — government_center
- **Availability:** Public services · civilian_expansion · stage 3; Public owner; 2 plot(s).
- **Build:** 7,000,000 C; 18 hours; bill: timber 80, stone 160, cement 120, steel 40, machinery 10 lots.
- **Operation:** 3,000 posts; 4,000 C upkeep/day plus funded payroll; inputs/day: water 4, power 8; outputs or capacity: admin capacity 40.
- **Site/environment:** Capital or regional seat; environment weight 0.
- **3D asset:** Modern civic government complex. Operational animation: Window lighting. Base asset bld_government_center; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 51. Emergency Reserve Hub — reserve_hub
- **Availability:** Logistics · civilian_expansion · stage 2; Public owner; 1 plot(s).
- **Build:** 2,800,000 C; 8 hours; bill: timber 40, stone 80, cement 60, steel 20, machinery 5 lots.
- **Operation:** 1,000 posts; 1,500 C upkeep/day plus funded payroll; inputs/day: water 1, power 4; outputs or capacity: storage lots 6000.
- **Site/environment:** Road-connected government site; environment weight 0.
- **3D asset:** Protected reserve warehouses. Operational animation: Loading door lights. Base asset bld_reserve_hub; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 52. Defense Headquarters — military_hq
- **Availability:** Defense · war_release · stage 3; Public owner; 2 plot(s).
- **Build:** 8,000,000 C; 20 hours; bill: timber 80, stone 160, cement 120, steel 40, machinery 10 lots.
- **Operation:** 2,500 posts; 6,500 C upkeep/day plus funded payroll; inputs/day: water 4, power 8; outputs or capacity: command slots 12.
- **Site/environment:** Protected serviced region; environment weight 0.
- **3D asset:** Modern command campus and communications masts. Operational animation: Status lights. Base asset bld_military_hq; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 53. Ground Forces Base — military_base
- **Availability:** Defense · war_release · stage 3; Public owner; 2 plot(s).
- **Build:** 6,000,000 C; 16 hours; bill: timber 80, stone 160, cement 120, steel 40, machinery 10 lots.
- **Operation:** 3,000 posts; 5,000 C upkeep/day plus funded payroll; inputs/day: water 5, power 10; outputs or capacity: ground slots 8.
- **Site/environment:** Road-connected eligible region; environment weight 1.
- **3D asset:** Administrative halls, maintenance sheds, parade yard. Operational animation: Garage lights; vehicle loop. Base asset bld_military_base; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 54. Ground Equipment Factory — land_equipment_plant
- **Availability:** Defense industry · war_release · stage 3; Enterprise owner; 2 plot(s).
- **Build:** 9,000,000 C; 24 hours; bill: timber 80, stone 160, cement 120, steel 40, machinery 10 lots.
- **Operation:** 4,500 posts; 5,500 C upkeep/day plus funded payroll; inputs/day: steel 15, machinery 3, fuel 4, water 7, power 25; outputs or capacity: land equipment 6.
- **Site/environment:** Industrial serviced zone; environment weight 3.
- **3D asset:** Modern specialized assembly plant and test yard. Operational animation: Loading bay motion. Base asset bld_land_equipment_plant; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 55. Support Equipment Works — support_equipment_plant
- **Availability:** Defense industry · war_release · stage 3; Enterprise owner; 2 plot(s).
- **Build:** 6,000,000 C; 18 hours; bill: timber 80, stone 160, cement 120, steel 40, machinery 10 lots.
- **Operation:** 3,500 posts; 4,000 C upkeep/day plus funded payroll; inputs/day: steel 9, machinery 2, water 5, power 15; outputs or capacity: support equipment 8.
- **Site/environment:** Industrial serviced zone; environment weight 2.
- **3D asset:** Vehicle service and assembly halls. Operational animation: Door and status lights. Base asset bld_support_equipment_plant; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 56. Air Equipment Factory — air_equipment_plant
- **Availability:** Defense industry · war_release · stage 4; Enterprise owner; 3 plot(s).
- **Build:** 18,000,000 C; 42 hours; bill: timber 120, stone 240, cement 180, steel 60, machinery 15 lots.
- **Operation:** 4,000 posts; 10,000 C upkeep/day plus funded payroll; inputs/day: steel 15, machinery 5, components 5, water 10, power 45; outputs or capacity: air equipment 4.
- **Site/environment:** Advanced industrial zone; environment weight 3.
- **3D asset:** Large aviation assembly halls. Operational animation: Hangar lights. Base asset bld_air_equipment_plant; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 57. Naval Equipment Shipyard — naval_equipment_yard
- **Availability:** Defense industry · war_release · stage 4; Enterprise owner; 3 plot(s).
- **Build:** 20,000,000 C; 48 hours; bill: timber 120, stone 240, cement 180, steel 60, machinery 15 lots.
- **Operation:** 4,500 posts; 11,000 C upkeep/day plus funded payroll; inputs/day: steel 22, machinery 5, components 4, water 15, power 40; outputs or capacity: naval equipment 4.
- **Site/environment:** Coast and service connections; environment weight 3.
- **3D asset:** Modern dry dock and assembly buildings. Operational animation: Crane loop. Base asset bld_naval_equipment_yard; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 58. Defense Supply Works — defense_supply_works
- **Availability:** Defense industry · war_release · stage 3; Enterprise owner; 2 plot(s).
- **Build:** 5,000,000 C; 16 hours; bill: timber 80, stone 160, cement 120, steel 40, machinery 10 lots.
- **Operation:** 3,000 posts; 3,000 C upkeep/day plus funded payroll; inputs/day: consumer goods 20, steel 2, fuel 2, water 4, power 10; outputs or capacity: defense supplies 80.
- **Site/environment:** Industrial serviced zone; environment weight 2.
- **3D asset:** Generic supply packaging halls and warehouses. Operational animation: Conveyor loop. Base asset bld_defense_supply_works; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 59. Military Logistics Depot — military_depot
- **Availability:** Defense · war_release · stage 3; Public owner; 1 plot(s).
- **Build:** 3,000,000 C; 10 hours; bill: timber 40, stone 80, cement 60, steel 20, machinery 5 lots.
- **Operation:** 1,200 posts; 1,800 C upkeep/day plus funded payroll; inputs/day: water 1, power 4; outputs or capacity: military storage lots 3000, military handling 100.
- **Site/environment:** Road-connected eligible region; environment weight 0.
- **3D asset:** Warehouses, logistics yard and fueling service area. Operational animation: Loading indicators. Base asset bld_military_depot; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 60. Defense Airfield — airfield
- **Availability:** Defense · war_release · stage 4; Public owner; 3 plot(s).
- **Build:** 13,000,000 C; 30 hours; bill: timber 120, stone 240, cement 180, steel 60, machinery 15 lots.
- **Operation:** 2,500 posts; 8,000 C upkeep/day plus funded payroll; inputs/day: water 4, power 12; outputs or capacity: air slots 6.
- **Site/environment:** Flat serviced zone and valid air node; environment weight 1.
- **3D asset:** Runway, maintenance hangars and control building. Operational animation: Aircraft silhouette taxi loop. Base asset bld_airfield; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 61. Naval Base — naval_base
- **Availability:** Defense · war_release · stage 4; Public owner; 3 plot(s).
- **Build:** 14,000,000 C; 30 hours; bill: timber 120, stone 240, cement 180, steel 60, machinery 15 lots.
- **Operation:** 3,000 posts; 8,000 C upkeep/day plus funded payroll; inputs/day: water 6, power 15; outputs or capacity: naval slots 6.
- **Site/environment:** Navigable coast; environment weight 1.
- **3D asset:** Wharves, administrative docks and maintenance halls. Operational animation: Vessel bobbing. Base asset bld_naval_base; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 62. Regional Defense Post — defense_post
- **Availability:** Defense · war_release · stage 3; Public owner; 1 plot(s).
- **Build:** 3,000,000 C; 10 hours; bill: timber 40, stone 80, cement 60, steel 20, machinery 5 lots.
- **Operation:** 1,000 posts; 1,800 C upkeep/day plus funded payroll; inputs/day: water 1, power 3; outputs or capacity: defense service 15.
- **Site/environment:** Eligible regional plot; environment weight 0.
- **3D asset:** Compact fictional defense facility. Operational animation: Status lights. Base asset bld_defense_post; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 63. Reconstruction Center — reconstruction_center
- **Availability:** Public services · civilian_expansion · stage 3; Public owner; 1 plot(s).
- **Build:** 3,500,000 C; 10 hours; bill: timber 40, stone 80, cement 60, steel 20, machinery 5 lots.
- **Operation:** 1,500 posts; 2,000 C upkeep/day plus funded payroll; inputs/day: water 2, power 5; outputs or capacity: repair service 50.
- **Site/environment:** Road-connected region; environment weight 0.
- **3D asset:** Construction service yard and prefabrication sheds. Operational animation: Crane and equipment idle loop. Base asset bld_reconstruction_center; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

### 64. Diplomatic Center — diplomatic_center
- **Availability:** Public services · civilian_expansion · stage 3; Public owner; 1 plot(s).
- **Build:** 4,000,000 C; 12 hours; bill: timber 40, stone 80, cement 60, steel 20, machinery 5 lots.
- **Operation:** 1,200 posts; 2,500 C upkeep/day plus funded payroll; inputs/day: water 2, power 5; outputs or capacity: diplomatic service 10.
- **Site/environment:** Capital serviced zone; environment weight 0.
- **3D asset:** Contemporary diplomatic complex, fictional flags. Operational animation: Flag movement. Base asset bld_diplomatic_center; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.

