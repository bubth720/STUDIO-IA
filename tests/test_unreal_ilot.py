"""Portage ilot-v0 -> Unreal (build_ilot) et registre des integrations UE5/MetaHuman.

Tous ces tests tournent SANS Unreal Engine. Ils prouvent la conversion, l'equivalence des
obstacles exportes avec le contrat, les donnees de comportement et le flux de controle du
script Unreal (contre un faux module ``unreal``). Ils ne prouvent PAS que l'API Unreal
accepte ces appels, ni la cuisson du NavMesh, ni un rendu : NON TESTE tant qu'aucun
editeur n'a execute la commande.
"""

import csv
import importlib
import io
import json
import sys
from pathlib import Path
from unittest import mock

import pytest

from studio_create import bridge, ilot, integrations
from studio_create import unreal_ilot as U
from studio_create.cli import main

# Racine du monorepo PERSONA-3D (preuves versionnees : prototypes/ilot-01/...) ; None quand
# studio-ia est teste seul (depot STUDIO-IA) : les preuves n'y existent pas.
_MONO = Path(__file__).resolve().parents[3]
REPO = _MONO if (_MONO / "fusion" / "modules.json").is_file() else None
UE_SCRIPTS = (
    Path(__file__).resolve().parents[1]
    / "unreal-template"
    / "Content"
    / "Python"
    / "studio_create_unreal"
)


def test_axes_godot_to_unreal_east_south_up_and_round_trip():
    assert U.to_ue(1.0, 0.0, 0.0) == [100.0, 0.0, 0.0]  # est -> +X
    assert U.to_ue(0.0, 0.0, 1.0) == [0.0, 100.0, 0.0]  # sud -> +Y (droite d'Unreal)
    assert U.to_ue(0.0, 1.0, 0.0) == [0.0, 0.0, 100.0]  # haut -> +Z
    for p in ([-5.3, 2.4, -10.7], [17.0, 0.0, 2.0], [0.15, 3.2, -0.3]):
        assert U.to_godot(*U.to_ue(*p)) == p


@pytest.mark.parametrize("seed", [0, 7, 2412, 99991])
@pytest.mark.parametrize("front,side", [("open", "open"), ("closed", "open"), ("closed", "closed")])
def test_exported_obstacles_give_the_contract_paths(seed, front, side):
    layout = ilot.generate(ilot.IlotParams(seed=seed, front_door=front, side_door=side))
    check = U.check_export(layout)
    assert check["ok"], check["routes"]


def test_lina_route_lengths_survive_the_export():
    base = ilot.generate()
    expect = {"open": 13.58, "closed": 22.85}
    for st, length in expect.items():
        rows = U.check_export(ilot.with_doors(base, porte_cafe_avant=st))["routes"]
        assert rows[0]["export_m"] == length
    both = ilot.with_doors(base, porte_cafe_avant="closed", porte_cafe_cote="closed")
    assert U.check_export(both)["routes"][0]["export_m"] is None


def test_the_offline_check_detects_a_missing_closed_door():
    layout = ilot.generate(ilot.IlotParams(front_door="closed"))
    acts = [a for a in U.actions(layout) if a.get("id") != "porte-cafe-avant"]
    check = U.check_export(layout, acts)
    assert not check["ok"]
    assert check["routes"][0]["export_m"] < check["routes"][0]["contract_m"]


def test_export_is_deterministic_with_unique_ids_and_in_bounds():
    a, b = U.export(ilot.generate()), U.export(ilot.generate())
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    ids = [x["id"] for x in a["actions"] if "id" in x]
    assert len(ids) == len(set(ids))
    bd = ilot.generate()["bounds"]
    for x in a["actions"]:
        if x["op"] in ("box", "door"):
            X, Y, _ = x["center"]
            assert bd["min"][0] * 100 <= X <= bd["max"][0] * 100
            assert bd["min"][1] * 100 <= Y <= bd["max"][1] * 100
            assert all(s > 0 for s in x["size"])
    ops = [x["op"] for x in a["actions"]]
    assert ops[0] == "new_level" and ops[-1] == "save_level"
    assert ops.count("nav_bounds") == 1 and ops.count("npc") == 3
    assert a["unreal_executed"] is False


def test_door_rules_closed_blocks_open_and_decor_do_not():
    acts = {
        x["id"]: x
        for x in U.actions(ilot.generate(ilot.IlotParams(front_door="closed")))
        if x["op"] == "door"
    }
    assert acts["porte-cafe-avant"]["collision"] == "block"
    assert acts["porte-cafe-cote"]["collision"] == "none"
    assert acts["porte-A"]["collision"] == "none" and acts["porte-A"]["decor"]


def test_schedule_csv_is_a_datatable_import_and_matches_the_contract():
    layout = ilot.generate()
    rows = list(csv.DictReader(io.StringIO(U.schedule_csv(layout))))
    assert list(rows[0])[0] == "---"
    assert len(rows) == sum(len(n["schedule"]) for n in layout["npcs"])
    lina = [r for r in rows if r["NpcId"] == "pnj-lina"]
    assert [r["TargetPoint"] for r in lina] == [
        "point-cafe-comptoir",
        "point-cafe-table",
        "point-banc",
    ]
    assert lina[0]["SpeedCmS"] == "180.0"


def test_state_tree_spec_carries_acceptance_lengths_and_blocked_state():
    spec = U.state_tree_spec(ilot.generate())
    lina = next(t for t in spec["trees"] if t["npc"] == "pnj-lina")
    assert lina["states"][0]["expected_grid_path_m"] == 13.58
    assert lina["states"][-1]["name"] == "bloque"
    assert spec["status"] == "SPECIFICATION_NON_EXECUTEE"


def test_metahuman_specs_are_fictional_characters_only():
    for c in U.export(ilot.generate())["characters"]:
        assert c["fictional"] is True and c["real_person_likeness"] is False
        assert c["status"] == "A_CREER_NON_TESTE"
        assert set(c["animations_required"]) == {"idle", "walk", "run"}


def test_bridge_refuses_an_ilot_export_whose_offline_check_failed(tmp_path):
    package = U.export(ilot.generate())
    package["offline_check"]["ok"] = False
    with pytest.raises(bridge.BridgeError, match="contrôle"):
        bridge.write_command(tmp_path, "build_ilot", package)


def test_cli_ilot_export_writes_command_and_data_without_launching(tmp_path, capsys):
    assert main(["ilot-export", str(tmp_path), "--front-door", "closed"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["launched"] is False and out["unreal_executed"] is False
    assert out["offline_check"]["ok"]
    cmd = json.loads(Path(out["command_file"]).read_text(encoding="utf-8"))
    assert cmd["command"] == "build_ilot" and cmd["schema_version"] == 1
    data = Path(out["data_dir"])
    for name in (
        "ilot.json",
        "state_trees.json",
        "metahuman_characters.json",
        "DT_IlotSchedule.csv",
    ):
        assert (data / name).is_file()


def test_cli_ilot_export_launch_without_unreal_is_refused(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HOME", str(tmp_path / "vide"))
    monkeypatch.setenv(bridge.ENV_ROOTS, "")
    assert main(["ilot-export", str(tmp_path / "p"), "--launch"]) == 1
    assert "non prêt" in capsys.readouterr().err


def test_doctor_reports_optional_ue5_plugins_without_changing_status(tmp_path):
    from test_create import fake_install

    root = fake_install(tmp_path / "UE_5.8")
    for name in ("PCG", "StateTree", "MetaHumanCharacter"):
        d = root / "Engine" / "Plugins" / "Simulated" / name
        d.mkdir(parents=True)
        (d / f"{name}.uplugin").write_text("{}")
    rep = bridge.inspect_install(root)
    assert rep["status"] == "COMPATIBLE_NOT_TESTED"
    assert rep["optional_plugins"]["PCG"] and rep["optional_plugins"]["MetaHuman"]
    assert rep["optional_plugins"]["MassAI"] == []


# ------------------------------------------------------------------ script Unreal (faux module)
@pytest.fixture
def fake_unreal(monkeypatch):
    ue = mock.MagicMock(name="unreal")
    ue.EditorAssetLibrary.does_asset_exist.return_value = False
    monkeypatch.setitem(sys.modules, "unreal", ue)
    monkeypatch.syspath_prepend(str(UE_SCRIPTS))
    for name in ("build_city", "build_ilot"):
        sys.modules.pop(name, None)
    module = importlib.import_module("build_ilot")
    yield ue, module
    for name in ("build_city", "build_ilot"):
        sys.modules.pop(name, None)


def _command(tmp_path, layout) -> Path:
    package = U.export(layout)
    return bridge.write_command(tmp_path, "build_ilot", package), package


def test_unreal_script_dispatches_every_exported_action(tmp_path, fake_unreal):
    ue, module = fake_unreal
    path, package = _command(tmp_path, ilot.generate())
    counts = module.run(str(path))
    expected = {}
    for a in package["actions"]:
        expected[a["op"]] = expected.get(a["op"], 0) + 1
    assert counts == expected
    sub = ue.get_editor_subsystem.return_value
    by_class = [c.args[0] for c in sub.spawn_actor_from_class.call_args_list]
    assert by_class.count(ue.NavMeshBoundsVolume) == 1
    assert by_class.count(ue.TargetPoint) == expected["target_point"]
    meshes = expected["box"] + expected["door"] + expected["npc"] + expected["lamp"]
    assert sub.spawn_actor_from_object.call_count == meshes
    open_doors = [a for a in package["actions"] if a["op"] == "door" and a["state"] == "open"]
    assert ue.Rotator.call_args_list.count(mock.call(0.0, 0.0, -90.0)) == len(open_doors) == 2


def test_unreal_script_refuses_unknown_action_and_wrong_command(tmp_path, fake_unreal):
    _, module = fake_unreal
    path, package = _command(tmp_path, ilot.generate())
    bad = json.loads(path.read_text(encoding="utf-8"))
    bad["actions"].insert(1, {"op": "explode"})
    p2 = tmp_path / "bad.json"
    p2.write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(RuntimeError, match="inconnue"):
        module.run(str(p2))
    bad["command"] = "build_city"
    p2.write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(RuntimeError, match="invalide"):
        module.run(str(p2))


# ------------------------------------------------------------------ registre des integrations
def test_integration_registry_is_consistent_with_versioned_evidence():
    assert integrations.validate(REPO) == []  # REPO None : structure seule, sans les preuves
    required = {
        "metahuman-creator",
        "metahuman-animator",
        "unreal-python",
        "pcg",
        "nanite-lumen",
        "control-rig",
        "sequencer-mrq",
        "navigation-ia",
        "gpu-cloud",
    }
    assert required <= {i["id"] for i in integrations.INTEGRATIONS}


def test_no_unreal_or_metahuman_integration_is_declared_working():
    for it in integrations.INTEGRATIONS:
        if it["role"] in ("unreal", "metahuman"):
            assert it["status"] != "VERIFIE", it["id"]
    fake = [dict(integrations.INTEGRATIONS[0], status="VERIFIE", evidence=[])]
    assert any("sans preuve" in p for p in integrations.validate(REPO, fake))


def test_cli_integrations_lists_statuses(capsys):
    assert main(["integrations"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["counts"]["VERIFIE"] == 2 and set(out["roles"]) == {
        "unreal",
        "metahuman",
        "blender",
        "godot",
    }
