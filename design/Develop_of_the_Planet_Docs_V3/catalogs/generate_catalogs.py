"""Regenerate V3 JSON and Markdown catalogs from TSV."""
import csv,json
from pathlib import Path
from decimal import Decimal
ROOT=Path(__file__).resolve().parent
DOC=ROOT.parent
D=Decimal
def table(name):
    with (ROOT/name).open(encoding='utf-8') as f:
        return list(csv.DictReader(f,delimiter='|'))
def qty(text):
    if text in ('-','none',''): return {}
    return {k:format(D(v).normalize(),'f') for k,v in (x.split(':') for x in text.split(','))}
def bill(row):
    if row['materials']!='auto': return qty(row['materials'])
    p=int(row['plots'])
    return {k:str(q*p) for k,q in [('timber',40),('stone',80),('cement',60),('steel',20),('machinery',5)]}
def write_json(name,data):
    (ROOT/name).write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
buildings=[]
for r in table('buildings_source.tsv'):
    b={'id':r['id'],'name':r['name'],'category':r['category'],'minimum_civilization_stage':int(r['stage']),'phase':'economic_core' if len(buildings)<17 else ('war_release' if r['category'] in ('Defense','Defense industry') else 'civilian_expansion'),'owner_type':r['owner'].lower(),'footprint_plots':int(r['plots']),'construction_cost_c':int(D(r['cost_m'])*1000000),'construction_hours':int(r['hours']),'construction_material_lots':bill(r),'worker_posts':int(r['workers']),'upkeep_c_day':int(r['upkeep']),'inputs_per_day':qty(r['inputs']),'outputs_or_capacity':qty(r['outputs']),'site_rule':r['site'],'pollution_weight_per_fully_utilized_day':int(r['environment']),'visual_description':r['visual'],'operational_animation':r['animation'],'asset_base':f"bld_{r['id']}",'construction_states':['site','foundation','frame','enclosure','completed'],'visual_condition_states':['normal','damaged','repairing','inactive'],'max_level':3,'upgrade_policy_id':'standard_capacity_v3'}
    buildings.append(b)
units=[]
for r in table('military_source.tsv'):
    u={'id':r['id'],'name':r['name'],'domain':r['domain'].lower(),'game_role':r['role'],'minimum_civilization_stage':int(r['stage']),'installed_equipment_lots':qty(r['equipment']),'staffed_posts':int(r['posts']),'assembly_hours':int(r['assemble_h']),'assembly_service_cost_c':int(r['fee_c']),'upkeep_c_day_excluding_payroll':int(r['upkeep_c_day']),'defense_supplies_lots_day_active':r['supplies_day'],'fuel_lots_day_active':r['fuel_day'],'base_attack_score':int(r['power']),'base_defense_score':int(r['defense']),'movement_edges_per_hour':r['speed_edges_h'],'support_capacity':qty(r['support']),'visual_description':r['visual'],'animations':r['animation'],'asset_base':f"mil_{r['id']}",'command_slots':1,'base_slots':1}
    units.append(u)
write_json('buildings.json',buildings)
write_json('military_formations.json',units)
def fmt(v):
    return ', '.join(f"{k.replace('_',' ')} {val}" for k,val in v.items()) or '—'
bdoc=['# Detailed building catalog V3','**64 building types — 17 preserved economic-core; 47 expanded.** All rates are proposed game balance, not real construction engineering. This is a complete candidate catalog for the defined product scope. The JSON is generated from buildings_source.tsv; regenerate after changing the catalog source. All values use the V2 economic units in 15 and V3 additions in 18. Quantities are nominal at full utilization. Construction cash is the total contract budget inclusive of material procurement and construction labor; do not charge materials twice. Asset names are requirements, not files delivered.','## Building records','Each entry contains the progression stage, footprint, owner, construction duration and budget, staffing, inputs, output/service capacity, maintenance, site, environment, material bill, and visual/animation brief. Stage is a minimum; phase gating still applies.']
for i,b in enumerate(buildings,1):
    bdoc.extend([f"### {i:02d}. {b['name']} — {b['id']}",
        f"- **Availability:** {b['category']} · {b['phase']} · stage {b['minimum_civilization_stage']}; {b['owner_type'].title()} owner; {b['footprint_plots']} plot(s).",
        f"- **Build:** {b['construction_cost_c']:,} C; {b['construction_hours']} hours; bill: {fmt(b['construction_material_lots'])} lots.",
        f"- **Operation:** {b['worker_posts']:,} posts; {b['upkeep_c_day']:,} C upkeep/day plus funded payroll; inputs/day: {fmt(b['inputs_per_day'])}; outputs or capacity: {fmt(b['outputs_or_capacity'])}.",
        f"- **Site/environment:** {b['site_rule']}; environment weight {b['pollution_weight_per_fully_utilized_day']}.",
        f"- **3D asset:** {b['visual_description']}. Operational animation: {b['operational_animation']}. Base asset {b['asset_base']}; construction states, condition variants and LODs per 21. Upgrade levels 1–3 use the shared standard_capacity_v3 policy in 18.",''])
(DOC/'19_DETAILED_BUILDING_CATALOG.md').write_text('\n'.join(bdoc)+'\n',encoding='utf-8')
udoc=['# Detailed military formation and object catalog V3','**18 formation templates**. All systems are abstract fictional game objects. No individual person objects, specific real-world weapons, or real military specifications. Attack and defense are game scores, not real capabilities. Staff are aggregated workforce posts, not rendered characters. Assembly spends purchased/owned generic equipment into an installed asset record and charges the service fee once; ongoing payroll applies separately. All values are candidates. Visual models are representation-only; server state controls outcomes.','## Formation records']
for i,u in enumerate(units,1):
    udoc.extend([f"### {i:02d}. {u['name']} — {u['id']}",
        f"- **Role:** {u['domain'].title()} · {u['game_role']}; stage {u['minimum_civilization_stage']}; 1 command slot and 1 corresponding base slot.",
        f"- **Assembly:** {u['assembly_hours']} hours; service fee {u['assembly_service_cost_c']:,} C; installed game equipment lots: {fmt(u['installed_equipment_lots'])}; {u['staffed_posts']:,} staffed cohort positions.",
        f"- **Operation:** upkeep {u['upkeep_c_day_excluding_payroll']:,} C/day plus payroll; active supplies {u['defense_supplies_lots_day_active']} lots/day, active fuel {u['fuel_lots_day_active']} lots/day.",
        f"- **Game stats:** base contribution {u['base_attack_score']}, defense {u['base_defense_score']}; movement {u['movement_edges_per_hour']} abstract route edges/hour; support {fmt(u['support_capacity'])}. All scores depend on funded staffing, readiness and condition (20).",
        f"- **Visual:** {u['visual_description']}; animations: {u['animations']}. Asset base {u['asset_base']}; map icon plus simplified 3D representative formation (21).",''])
udoc.extend(['## Additional map objects (not separate combat units)','| Object | Representation | Server data |','|---|---|---|','| Formation badge | Country color, role icon, aggregate count | formation ID, owner, domain, revision |','| Region boundary | Thin line / pattern | legal owner and controller |','| Contested region | Amber hatch and progress ring | conflict ID and control points |','| Occupation marker | Striped overlay and title tooltip | temporary controller, title unchanged |','| Defense site marker | Shield/facility icon | building ID and operational service |','| Supply route | Dashed abstract route line | reserved capacity and current transfer status |','| War objective marker | Target region label | eligible objective ID, deadlines |','| Treaty / reconstruction marker | Document or repair icon | approved treaty and funded project status |','Static military buildings are defined in 19; do not create duplicate economic building records from these markers.'])
(DOC/'22_DETAILED_MILITARY_OBJECT_CATALOG.md').write_text('\n'.join(udoc)+'\n',encoding='utf-8')
print(f'Generated {len(buildings)} buildings and {len(units)} formation templates.')
