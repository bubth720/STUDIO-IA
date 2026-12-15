"""STUDIO CREATE — executeur Unreal des commandes ``build_ilot`` (ilot ``ilot-v0``).

STATUT : NON EXECUTE. Ecrit pour l'API Python d'Unreal Engine 5.6 a 5.8 sans editeur a
disposition. Seul le **flux de controle** est teste, contre un faux module ``unreal``
(tests/test_unreal_ilot.py) ; chaque appel d'API reste a verifier sur le PC cible.

Usage (sans fenetre) :
    UnrealEditor-Cmd <projet>.uproject -run=pythonscript -script="<ce fichier> <commande.json>"

Toute la geometrie, la conversion d'axes, les horaires et les chemins attendus sont calcules
et testes hors d'Unreal (``studio_create.unreal_ilot``). Ce script n'execute que la liste
plate d'actions. Reprend ``build_city`` pour ``new_level``, ``lamp``, ``camera``,
``sequence`` et ``save_level`` ; ajoute ``box`` colore et a collision explicite, ``door``,
``nav_bounds``, ``target_point`` et ``npc`` (repere provisoire : le personnage MetaHuman
est cree a part, voir la fiche ``characters`` de la commande).
"""

import json
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_city as bc  # noqa: E402  (meme dossier Content/Python/studio_create_unreal)

CUBE = bc.CUBE
CYLINDER = bc.CYLINDER
NAV_BRUSH_CM = 200.0  # un NavMeshBoundsVolume par defaut mesure 200 cm de cote


def colour_material(name, color, cache):
    """MaterialInstanceConstant par nom de materiau, couleur prise dans l'action."""
    if name not in bc.COLOURS:
        bc.COLOURS[name] = tuple(color)
    return bc.material(name, cache)


def spawn_box(action, cache):
    x, y, z = action["center"]
    actor = bc.actor_subsystem().spawn_actor_from_object(
        unreal.load_asset(CUBE), unreal.Vector(x, y, z)
    )
    sx, sy, sz = (v / 100.0 for v in action["size"])
    actor.set_actor_scale3d(unreal.Vector(sx, sy, sz))
    comp = actor.static_mesh_component
    comp.set_material(0, colour_material(action["material"], action["color"], cache))
    blocking = action.get("collision") == "block"
    comp.set_collision_profile_name("BlockAll" if blocking else "NoCollision")
    # le sol et les dalles portent la navigation ; les autres volumes la bloquent si collision
    comp.set_editor_property(
        "can_ever_affect_navigation", blocking or action.get("kind") == "floor"
    )
    bc.tag(actor, action["id"])
    return actor


def spawn_door(action, cache):
    """Fermee : pave bloquant dans l'ouverture. Ouverte : pivote autour de la charniere,
    sans collision ni effet sur la navigation (meme regle que le prototype Godot)."""
    actor = spawn_box(action, cache)
    if action["state"] == "open":
        hx, hy, _ = action["hinge"]
        x, y, z = action["center"]
        yaw = action["open_yaw_deg"]
        import math

        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        dx, dy = x - hx, y - hy
        actor.set_actor_location(
            unreal.Vector(hx + c * dx - s * dy, hy + s * dx + c * dy, z), False, False
        )
        actor.set_actor_rotation(unreal.Rotator(0.0, 0.0, yaw), False)
    return actor


def spawn_nav_bounds(action):
    vol = bc.actor_subsystem().spawn_actor_from_class(
        unreal.NavMeshBoundsVolume, unreal.Vector(*action["center"])
    )
    sx, sy, sz = (v / NAV_BRUSH_CM for v in action["size"])
    vol.set_actor_scale3d(unreal.Vector(sx, sy, sz))
    bc.tag(vol, action["id"])
    return vol


def spawn_point(action):
    actor = bc.actor_subsystem().spawn_actor_from_class(
        unreal.TargetPoint, unreal.Vector(*action["location"])
    )
    bc.tag(actor, action["id"])
    return actor


def spawn_npc(action, cache):
    """Repere provisoire (cylindre a la couleur du PNJ). Le Blueprint de PNJ (MetaHuman +
    StateTree) remplacera ce repere ; son identifiant est garde dans les tags."""
    x, y, z = action["location"]
    actor = bc.actor_subsystem().spawn_actor_from_object(
        unreal.load_asset(CYLINDER), unreal.Vector(x, y, z + 90.0)
    )
    actor.set_actor_scale3d(unreal.Vector(0.6, 0.6, 1.8))
    comp = actor.static_mesh_component
    comp.set_material(0, colour_material(f"npc-{action['id']}", action["color"], cache))
    comp.set_collision_profile_name("NoCollision")
    bc.tag(actor, action["id"])
    actor.tags = list(actor.tags) + [
        unreal.Name(f"StudioCreate:character:{action['character']}"),
        unreal.Name(f"StudioCreate:behaviour:{action['behaviour']}"),
    ]
    return actor


def lighting(action):
    sun = bc.actor_subsystem().spawn_actor_from_class(
        unreal.DirectionalLight, unreal.Vector(0, 0, 10000)
    )
    sun.set_actor_rotation(unreal.Rotator(0.0, action["sun_pitch_deg"], 35.0), False)
    bc.tag(sun, "sun")
    for cls, name in (
        (unreal.SkyAtmosphere, "sky-atmosphere"),
        (unreal.SkyLight, "sky-light"),
        (unreal.ExponentialHeightFog, "height-fog"),
    ):
        bc.tag(bc.actor_subsystem().spawn_actor_from_class(cls, unreal.Vector(0, 0, 0)), name)


def run(command_path):
    with open(command_path, encoding="utf-8") as handle:
        command = json.load(handle)
    if command.get("schema_version") != 1 or command.get("command") != "build_ilot":
        raise RuntimeError("Fichier de commande build_ilot invalide.")
    level_editor = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    cache, cameras, level_id, counts = {}, {}, None, {}
    for action in command["actions"]:
        op = action["op"]
        counts[op] = counts.get(op, 0) + 1
        if op == "new_level":
            level_id = action["level_id"]
            path = f"/Game/Maps/{level_id}"
            if unreal.EditorAssetLibrary.does_asset_exist(path):
                level_editor.load_level(path)
                bc.remove_generated()
            else:
                level_editor.new_level(path)
        elif op == "box":
            spawn_box(action, cache)
        elif op == "door":
            spawn_door(action, cache)
        elif op == "lamp":
            bc.spawn_lamp(action)
        elif op == "lighting":
            lighting(action)
        elif op == "nav_bounds":
            spawn_nav_bounds(action)
        elif op == "target_point":
            spawn_point(action)
        elif op == "npc":
            spawn_npc(action, cache)
        elif op == "camera":
            bc.camera(action, cameras)
        elif op == "sequence":
            bc.sequence(action, cameras, level_id)
        elif op == "save_level":
            level_editor.save_current_level()
        else:
            raise RuntimeError(f"Action inconnue : {op}")
    bc.log(f"Ilot {level_id} construit : {json.dumps(counts, sort_keys=True)}")
    return counts


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Usage : build_ilot.py <commande.json>")
    run(sys.argv[1])
