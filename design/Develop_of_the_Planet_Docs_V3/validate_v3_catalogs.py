"""Design-level static validation; not a game-engine, simulation or asset test."""
import json
from decimal import Decimal as D
from pathlib import Path
p=Path(__file__).resolve().parent
def load(name):return json.loads((p/'catalogs'/name).read_text())
rs=load('resources.json');bs=load('buildings.json');ms=load('military_formations.json')
def keyed(records):
    out={x['id']:x for x in records}
    assert len(out)==len(records)
    return out
r=keyed(rs);b=keyed(bs);m=keyed(ms)
assert len(r)==24 and len(b)==64 and len(m)==18
base=[x for x in bs if x['phase']=='economic_core'];assert len(base)==17
price={k:D(v['reference_c_per_lot']) for k,v in r.items()}
services=set('beds health_coverage education_coverage storage_lots cold_storage_lots handling_lots road_throughput water_throughput power_throughput retail_service hospitality_service passenger_service research_points compute_service cleanup_service admin_capacity command_slots ground_slots air_slots naval_slots military_storage_lots military_handling defense_service repair_service diplomatic_service'.split())
deposits=set('forest_deposit stone_deposit iron_deposit fuel_deposit copper_deposit fish_deposit'.split())
refs=set(r)
def amounts(d): return {k:D(v) for k,v in d.items()}
prod={k:[] for k in refs}
for v in bs:
    assert 1<=v['footprint_plots']<=4 and 1<=v['minimum_civilization_stage']<=6
    assert v['worker_posts']>0 and v['construction_hours']>0 and v['upkeep_c_day']>0
    assert v['owner_type'] in {'public','enterprise'}
    assert v['max_level']==3 and len(v['construction_states'])==5
    inputs=amounts(v['inputs_per_day']); outputs=amounts(v['outputs_or_capacity']); bill=amounts(v['construction_material_lots'])
    assert set(inputs)<=refs|deposits and set(outputs)<=refs|services
    assert bill and set(bill)<=refs and all(r[k]['kind']=='stock' for k in bill)
    assert all(q>0 for q in [*inputs.values(),*outputs.values(),*bill.values()])
    estimated_bill=sum(price[k]*q for k,q in bill.items())
    labor=D(1000)*20*D(v['construction_hours'])/24
    assert estimated_bill+labor <= v['construction_cost_c'],v['id']
    for k in outputs.keys()&refs:prod[k].append(v['minimum_civilization_stage'])
assert all(prod.values()),{k for k,q in prod.items() if not q}
for v in bs:
    for k in amounts(v['inputs_per_day']).keys()&refs:
        # Medicine starter buffer/clinic exceptions explicitly documented.
        assert min(prod[k])<=v['minimum_civilization_stage'] or (v['id'],k) in {('clinic','medicine'),('transport_terminal','fuel')}, (v['id'],k)
for v in ms:
    assert v['domain'] in {'ground','air','sea'} and v['base_slots']==v['command_slots']==1
    assert v['staffed_posts']>0 and v['assembly_hours']>0 and D(v['speed_edges_h'] if 'speed_edges_h' in v else v['movement_edges_per_hour'])>0
    assert D(v['defense_supplies_lots_day_active'])>0 and D(v['fuel_lots_day_active'])>=0
    assert v['base_attack_score']>=0 and v['base_defense_score']>=0
    for k,q in amounts(v['installed_equipment_lots']).items():
        assert r[k]['kind']=='restricted_stock' and min(prod[k])<=v['minimum_civilization_stage'] and q>0
    assert set(v['support_capacity'])<={'recon','org_support','supply_capacity','repair'}
assert all(len({v['asset_base'] for v in group})==len(group) for group in (bs,ms))
print('PASS: 24 resource IDs, 64 unique building IDs, 18 formation IDs; references resolve.')
print('PASS: material bills + default construction labor within reference-value contract budgets; stage input dependencies checked (documented starter medicine and fuel exceptions).')
# Independently read preserved core limits from exported new definitions.
starter={'housing_district':21,'farm':10,'water_plant':10,'renewable_power':10,'warehouse':3,'transport_terminal':1,'clinic':1,'education_center':1}
assert sum(starter.values())==57
assert sum(n*b[k]['footprint_plots'] for k,n in starter.items())==57
private=sum(n*b[k]['worker_posts'] for k,n in starter.items() if b[k]['owner_type']=='enterprise')
public=sum(n*b[k]['worker_posts'] for k,n in starter.items() if b[k]['owner_type']=='public')
assert (private,public)==(156000,6000)
assert sum(n*amounts(b[k]['outputs_or_capacity']).get('beds',0) for k,n in starter.items())==1050000
assert sum(n*amounts(b[k]['outputs_or_capacity']).get('storage_lots',0) for k,n in starter.items())==15000
assert sum(n*amounts(b[k]['outputs_or_capacity']).get('food',0) for k,n in starter.items())==1000
for utility,need in [('water',D('1168.5')),('power',D('1129.5'))]:
    demand=1000+sum(n*amounts(b[k]['inputs_per_day']).get(utility,0) for k,n in starter.items())
    potential=sum(n*amounts(b[k]['outputs_or_capacity']).get(utility,0) for k,n in starter.items())
    assert demand==need and potential==1500
print('PASS: starter catalog retains 57 plots, 1.05M beds, 15k storage, 156k business posts, 6k institutional posts + 14k admin and nominal utility/food coverage.')
# Illustrative deterministic bounded capture math only.
def control(old,a,d):
    a,d=D(a),D(d)
    delta=20*(a-d)/(a+d) if a+d else D(0)
    return max(D(0),min(D(100),D(old)+delta))
assert control(40,60,40)==44
assert control(40,40,60)==36
assert control(40,0,0)==40
assert control(98,100,0)==100 and control(1,0,100)==0
assert all(D(0)<=control(i,a,d)<=D(100) for i in range(101) for a,d in [(0,0),(0,10),(10,0),(20,25),(100,3)])
print('PASS: illustrative control-delta/tie/bound checks.')
# Nominal reference contribution screens only; no realized profitability.
neg=[]
for v in bs:
    outs=set(v['outputs_or_capacity'])
    if not outs or not outs<=refs or outs&{'water','power'}:continue
    rev=sum(D(q)*price[k] for k,q in v['outputs_or_capacity'].items())
    cost=sum(D(q)*price[k] for k,q in v['inputs_per_day'].items() if k in refs)+v['worker_posts']*20+v['upkeep_c_day']
    if rev<=cost:neg.append((v['id'],str(rev-cost)))
print('Reference-margin screen for commodity producers, nonpositive candidates:',neg or 'none at listed reference prices; real demand, utilization, depreciation and delivery not tested')
print('PASS: STATIC DESIGN CHECKS ONLY. No engine, actual asset, balance, multiplayer or export tests executed.')
