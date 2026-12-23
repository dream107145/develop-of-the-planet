"""Small static fixture arithmetic checks. NOT a simulation or playtest."""
from decimal import Decimal as D

def check():
    # Chartered physical stock and plot counts.
    stock = sum([3000,500,800,250,400,40,100,150,100])
    plots = sum([21,10,10,10,3,1,1,1])
    assert stock == 5340 and stock <= 15000
    assert plots == 57 and plots <= 100
    private_posts = 21000+80000+20000+30000+3000+2000
    public_posts = 20000
    assert private_posts == 156000 and private_posts+public_posts <= 500000
    water = D(1000)+150+D("10.5")+3+4+1
    power = D(1000)+50+50+D("10.5")+6+8+5
    assert water == D("1168.5") and power == D("1129.5")
    assert 1500-water >= 100 and 1500-power >= 100
    # Candidate starting daily consolidated flow, not full tick execution.
    firm = private_posts*20+85400
    govt = public_posts*20+2000
    tax = (firm+govt)*D("0.12")
    essential = 1000*(1700+350+420)+700000
    procurement = 30000
    hh_delta = firm+govt-tax-essential
    firm_delta = essential+procurement-firm
    gov_delta = tax-govt-procurement
    assert tax == 432888
    assert (hh_delta,firm_delta,gov_delta)==(4512,-5400,888)
    assert hh_delta+firm_delta+gov_delta==0
    assert sum([25,20,15,15,10,10,5])==100
    genesis=1000*(120_000_000+60_000_000+40_000_000)
    assert genesis==220_000_000_000
    reserve=genesis//10
    assert reserve==22_000_000_000
    # Nominal cost screen at reference prices (no depreciation, fees, utilization).
    recipes={
     "farm": (100*1700,8000*20+15*350+5*420+1500),
     "iron":(100*1500,4000*20+5*350+15*420+1000),
     "steel":(40*9000,80*1500+20*2500+5*350+20*420+6000*20+2500),
     "cement":(60*3300,80*800+8*2500+5*350+15*420+4000*20+1800),
     "machinery":(12*30000,20*9000+5*2500+5*350+30*420+5000*20+3000),
     "medicine":(20*10000,10*900+4*2500+5*350+12*420+3000*20+2000),
     "consumer":(100*1000,20*900+2*2500+5*350+10*420+3000*20+1000),
    }
    for label,(revenue,cost) in recipes.items():
        assert revenue>cost, (label,revenue,cost)
        print(f"{label:10s}: nominal reference contribution {revenue-cost:,} C/day")
    print(f"Starter stock {stock:,} lots; plots {plots}; nominal staffed posts {private_posts+public_posts:,}")
    print(f"Water demand {water} / 1500; power demand {power} / 1500 daily service lots")
    print(f"Daily candidate actor cash changes: households {hh_delta:+}; firms {firm_delta:+}; treasury {gov_delta:+}; sum 0")
    print(f"Genesis envelope {genesis:,} C + separate prefunded reserve {reserve:,} C")
    print("STATIC ARITHMETIC CHECKS PASSED. No in-game simulation executed.")
if __name__=="__main__":
    check()
