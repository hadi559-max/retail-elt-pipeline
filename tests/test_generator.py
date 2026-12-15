import numpy as np

from pipeline.generator.catalog import TERRITORIES
from pipeline.generator.world import CA_ZIP3, _ship_to, territory_zip_map


def test_every_state_maps_to_exactly_one_territory_outside_california():
    m = territory_zip_map()
    non_ca = m[m.state != "CA"]
    assert not non_ca.state.duplicated().any()
    assert set(m.territory_id) == set(TERRITORIES)


def test_california_is_split_by_zip_prefix():
    rng = np.random.default_rng(0)
    for terr, key in (("T11", "CA-N"), ("T12", "CA-S")):
        lo, hi = CA_ZIP3[key]
        for _ in range(50):
            state, zip3 = _ship_to(terr, rng)
            if state == "CA":
                assert lo <= int(zip3) <= hi
