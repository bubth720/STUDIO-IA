"""Contrat ilot-v0 (premier ilot jouable, issue #24) : determinisme, coherence, accessibilite."""

import json

import pytest

from studio_create import ilot


def test_same_seed_same_bytes_other_seed_differs():
    a, b = ilot.generate(), ilot.generate()
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    assert a["layout_sha256"] == ilot.layout_sha256(a)
    assert ilot.generate(ilot.IlotParams(seed=7))["layout_sha256"] != a["layout_sha256"]


@pytest.mark.parametrize("seed", [0, 1, 7, 2412, 99991, 2**31 - 1])
def test_every_seed_is_valid(seed):
    ilot.validate_layout(ilot.generate(ilot.IlotParams(seed=seed)))


def test_contract_shape():
    L = ilot.generate()
    assert L["generator"] == "ilot-v0" and L["derived_from"] == "city-v0" and L["units"] == "m"
    assert [b["id"] for b in L["buildings"]] == ["bld-A", "bld-B", "bld-C"]
    assert [b["id"] for b in L["buildings"] if b["accessible"]] == ["bld-B"]
    assert len(L["npcs"]) == 3
    assert all("fictif" in n["name"] or "fictive" in n["name"] for n in L["npcs"])


@pytest.mark.parametrize("bad", [{"seed": -1}, {"front_door": "ajar"}, {"time_of_day": "dusk"}])
def test_invalid_params_refused(bad):
    with pytest.raises(ilot.IlotError):
        ilot.generate(ilot.IlotParams(**bad))


def test_validator_refuses_incoherent_layouts():
    L = ilot.generate()
    bad = json.loads(json.dumps(L))
    bad["buildings"][0]["footprint"]["max"][1] = 2.0  # sur le trottoir
    with pytest.raises(ilot.IlotError, match="empiète"):
        ilot.validate_layout(bad)
    bad = json.loads(json.dumps(L))
    bad["doors"][0]["center"] = [0.0, -3.0]  # porte hors du mur
    with pytest.raises(ilot.IlotError, match="mur"):
        ilot.validate_layout(bad)
    bad = json.loads(json.dumps(L))
    bad["points"]["banc"] = [-12.0, -5.0]  # dans le batiment A
    with pytest.raises(ilot.IlotError, match="volume plein"):
        ilot.validate_layout(bad)
    bad = json.loads(json.dumps(L))
    bad["npcs"][0]["schedule"].reverse()
    with pytest.raises(ilot.IlotError, match="horaire"):
        ilot.validate_layout(bad)


def test_closed_front_door_forces_a_longer_route_closing_both_blocks():
    L = ilot.generate()
    opened = ilot.reachable(L, "depart-lina", "cafe-comptoir")
    closed = ilot.reachable(
        ilot.with_doors(L, porte_cafe_avant="closed"), "depart-lina", "cafe-comptoir"
    )
    both = ilot.with_doors(L, porte_cafe_avant="closed", porte_cafe_cote="closed")
    assert opened is not None and closed is not None and closed > opened + 5.0
    assert ilot.reachable(both, "depart-lina", "cafe-comptoir") is None


def test_every_scheduled_destination_is_reachable_with_the_saved_doors():
    L = ilot.generate()
    for n in L["npcs"]:
        src = n["start"]
        for s in n["schedule"]:
            assert ilot.reachable(L, src, s["go"]) is not None, (n["id"], src, s["go"])
            src = s["go"]
