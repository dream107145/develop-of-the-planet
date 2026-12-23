from simulation_lab.experiments import covered, plan, solvent
from simulation_lab.planet import Planet


def test_scripted_planet_reconciles_and_repeats():
    def run():
        p = Planet(3, plan(10, 3))
        p.run(8)  # checks money, goods and escrow at the end
        return p

    a, b = run(), run()
    assert a.w.state_hash == b.w.state_hash
    assert a.w.trades  # countries really traded
    for c in a.w.countries.values():
        assert covered(c.history) and solvent(c.history)
        assert c.completed > 0


def test_different_seeds_differ():
    hashes = set()
    for seed in (1, 2):
        p = Planet(seed, plan(6, 0))
        p.run(3)
        hashes.add(p.w.state_hash)
    assert len(hashes) == 2
