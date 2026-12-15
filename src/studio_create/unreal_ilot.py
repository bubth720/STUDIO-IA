"""Portage de l'ilot ``ilot-v0`` vers Unreal Engine (commande ``build_ilot``).

Le contrat reste ``ilot-v0`` (metres, axes Godot). Ce module le traduit, sans Unreal, en :
- une liste plate d'actions (meme format que ``build_city`` de CREATE, plus ``door``,
  ``nav_bounds``, ``target_point`` et ``npc``) en **centimetres, axes Unreal** ;
- les horaires des PNJ en lignes de DataTable (CSV importable) et une specification
  d'arbre d'etats (StateTree) ;
- une fiche de personnage MetaHuman par PNJ (personnages **fictifs**, aucun visage reel).

Conversion d'axes : Godot (X est, Y haut, Z sud, main droite) -> Unreal (X avant, Y droite,
Z haut, main gauche) avec X_ue = 100 * x, Y_ue = 100 * z, Z_ue = 100 * y. Echanger deux
axes change la main : la scene n'est donc pas mise en miroir (X est, Y sud vu de dessus).

Verifiable sans Unreal : ``solids_from_actions`` relit les volumes bloquants exportes et
``check_export`` recalcule les chemins sur la meme grille que le contrat. Ce que fera
reellement Unreal (cuisson du NavMesh, rendu) reste **NON TESTE** tant qu'aucun editeur
n'a execute la commande.
"""

from __future__ import annotations

import csv
import io
import math

from studio_create import ilot

EXPORT_VERSION = "ilot-ue-v0"
CM = 100.0
AGENT_HEIGHT_M = 1.8  # au-dessus, un volume ne gene pas la marche (plafond, linteau)
FLOOR_EPS_M = 0.05  # sol, chaussee, trottoirs : marchables
SUN_PITCH = {"morning": -20.0, "noon": -60.0, "evening": -8.0}
NPC_HEIGHT_CM = {"pnj-lina": 168, "pnj-marc": 182, "pnj-zoe": 162}
FPS = 30


def to_ue(x: float, y: float, z: float) -> list[float]:
    """Point Godot (m) -> point Unreal (cm)."""
    return [round(x * CM, 1), round(z * CM, 1), round(y * CM, 1)]


def to_godot(X: float, Y: float, Z: float) -> list[float]:
    """Inverse de ``to_ue`` (cm Unreal -> m Godot), arrondi au mm comme le contrat."""
    return [round(X / CM, 3), round(Z / CM, 3), round(Y / CM, 3)]


def _box(
    ident: str,
    rect: dict,
    y0: float,
    y1: float,
    material: str,
    color,
    collision: str = "block",
    kind: str = "solid",
) -> dict:
    """Pave sur un rectangle (x, z) du contrat entre les hauteurs y0 et y1 (m)."""
    (x0, z0), (x1, z1) = rect["min"], rect["max"]
    return {
        "op": "box",
        "id": ident,
        "kind": kind,
        "center": to_ue((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2),
        "size": [round((x1 - x0) * CM, 1), round((z1 - z0) * CM, 1), round((y1 - y0) * CM, 1)],
        "material": material,
        "color": [round(c, 3) for c in color],
        "collision": collision,
    }


def _cafe_walls(layout: dict, b: dict) -> list[dict]:
    """Murs du cafe decoupes a TOUTES ses portes (les battants sont des actions ``door``)."""
    W = ilot.WALL
    (x0, z0), (x1, z1) = b["footprint"]["min"], b["footprint"]["max"]
    ceil = b["ceiling_m"]
    walls = {
        "S": ("x", z1 - W, z1, x0, x1),
        "N": ("x", z0, z0 + W, x0, x1),
        "W": ("z", x0, x0 + W, z0, z1),
        "E": ("z", x1 - W, x1, z0, z1),
    }
    out = []
    for side, (axis, a0, a1, s0, s1) in walls.items():
        doors = sorted(
            (d for d in layout["doors"] if d["building"] == b["id"] and d["wall"] == side),
            key=lambda d: d["center"][0 if axis == "x" else 1],
        )
        cur, k = s0, 0
        for d in doors + [None]:
            c = (d["center"][0 if axis == "x" else 1] - d["width"] / 2) if d else s1
            end = min(c, s1)
            if end > cur:
                r = ilot._rect(cur, a0, end, a1) if axis == "x" else ilot._rect(a0, cur, a1, end)
                out.append(
                    _box(f"{b['id']}-mur-{side}-{k}", r, 0.0, ceil, b["material"], b["color"])
                )
                k += 1
            if d:
                half = d["width"] / 2
                c0 = d["center"][0 if axis == "x" else 1]
                r = (
                    ilot._rect(c0 - half, a0, c0 + half, a1)
                    if axis == "x"
                    else ilot._rect(a0, c0 - half, a1, c0 + half)
                )
                out.append(
                    _box(f"{d['id']}-linteau", r, d["height"], ceil, b["material"], b["color"])
                )
                cur = c0 + half
    # dalle de plafond + etages pleins au-dessus du rez-de-chaussee accessible
    out.append(
        _box(f"{b['id']}-etages", b["footprint"], ceil, b["height_m"], b["material"], b["color"])
    )
    out.append(
        _box(
            f"{b['id']}-sol", b["interior"], 0.0, 0.02, "parquet", [0.55, 0.38, 0.22], kind="floor"
        )
    )
    return out


def _door(d: dict, layout: dict) -> dict:
    """Battant de porte. Fermee : bloque (collision + navigation). Ouverte : visuel seul,
    pivote de 90 degres vers l'interieur autour de la charniere, sans collision (comme Godot)."""
    W = ilot.WALL
    b = next(x for x in layout["buildings"] if x["id"] == d["building"])
    (x0, z0), (x1, z1) = b["footprint"]["min"], b["footprint"]["max"]
    cx, cz = d["center"]
    half = d["width"] / 2
    if d["wall"] in ("S", "N"):
        zc = (z1 - W / 2) if d["wall"] == "S" else (z0 + W / 2)
        rect = ilot._rect(cx - half, zc - W / 2, cx + half, zc + W / 2)
        hinge = [cx - half, zc]
    else:
        xc = (x1 - W / 2) if d["wall"] == "E" else (x0 + W / 2)
        rect = ilot._rect(xc - W / 2, cz - half, xc + W / 2, cz + half)
        hinge = [xc, cz - half]
    decor = bool(d.get("decor"))
    closed = d["state"] == "closed"
    action = _box(
        d["id"],
        rect,
        0.0,
        d["height"],
        "bois",
        [0.36, 0.22, 0.12],
        collision="block" if closed and not decor else "none",
        kind="door",
    )
    action.update(
        op="door",
        state=d["state"],
        wall=d["wall"],
        decor=decor,
        hinge=to_ue(hinge[0], 0.0, hinge[1]),
        open_yaw_deg=-90.0 if d["wall"] in ("S", "E") else 90.0,
    )
    return action


def actions(layout: dict, level_id: str | None = None) -> list[dict]:
    """Liste plate et deterministe d'actions Unreal pour une disposition ``ilot-v0``."""
    ilot.validate_layout(layout)
    level = level_id or f"Ilot_{layout['params']['seed']}"
    out: list[dict] = [{"op": "new_level", "level_id": level}]
    bd = layout["bounds"]
    out.append(_box("sol", bd, -0.1, 0.0, "ground", [0.10, 0.11, 0.10], kind="floor"))
    z = layout["zones"]
    out.append(_box("chaussee", z["route"], 0.0, 0.01, "road", [0.03, 0.03, 0.035], kind="floor"))
    for name in ("trottoir_nord", "trottoir_sud"):
        out.append(
            _box(
                name.replace("_", "-"),
                z[name],
                0.0,
                0.02,
                "pierre",
                [0.6, 0.58, 0.54],
                kind="floor",
            )
        )
    for b in layout["buildings"]:
        if b.get("accessible"):
            out += _cafe_walls(layout, b)
        else:
            out.append(_box(b["id"], b["footprint"], 0.0, b["height_m"], b["material"], b["color"]))
    for d in layout["doors"]:
        out.append(_door(d, layout))
    pr = layout["props"]
    for item, h, mat, col in (
        [(x, 0.45, "bois", [0.4, 0.28, 0.16]) for x in pr["benches"]]
        + [(pr["counter"], pr["counter"]["height"], "bois", [0.45, 0.30, 0.18])]
        + [(t, 0.75, "bois", [0.5, 0.34, 0.2]) for t in pr["tables"]]
    ):
        out.append(_box(item["id"], item["rect"], 0.0, h, mat, col, kind="prop"))
    for lamp in pr["lamps"]:
        x, zz = lamp["position"]
        out.append({"op": "lamp", "id": lamp["id"], "location": to_ue(x, 0.0, zz), "height": 450})
    out.append(
        {
            "op": "lighting",
            "time_of_day": layout["lighting"]["time_of_day"],
            "sun_pitch_deg": SUN_PITCH[layout["lighting"]["time_of_day"]],
        }
    )
    # volume de navigation : toute l'emprise, de -1 m a +4 m (rez-de-chaussee seulement)
    nav = {"min": bd["min"], "max": bd["max"]}
    box = _box("nav-bounds", nav, -1.0, 4.0, "none", [0, 0, 0], collision="none", kind="nav")
    out.append(
        {
            "op": "nav_bounds",
            "id": "nav-bounds",
            "center": box["center"],
            "size": box["size"],
            "agent_radius_cm": round(layout["agent_radius"] * CM, 1),
            "agent_height_cm": round(AGENT_HEIGHT_M * CM, 1),
            "cell_size_cm": 10.0,
        }
    )
    for name, (x, zz) in sorted(layout["points"].items()):
        out.append(
            {
                "op": "target_point",
                "id": f"point-{name}",
                "name": name,
                "location": to_ue(x, 0.0, zz),
            }
        )
    for n in layout["npcs"]:
        x, zz = layout["points"][n["start"]]
        out.append(
            {
                "op": "npc",
                "id": n["id"],
                "location": to_ue(x, 0.0, zz),
                "speed_cm_s": round(n["speed"] * CM, 1),
                "color": n["color"],
                "character": metahuman_spec(n)["asset_id"],
                "behaviour": f"ST_{_pascal(n['id'])}",
            }
        )
    cam = _camera(layout)
    out.append(cam)
    out.append(_sequence(cam))
    out.append({"op": "save_level", "level_id": level})
    return out


def _pascal(ident: str) -> str:
    return "".join(p.capitalize() for p in ident.replace("_", "-").split("-"))


def _camera(layout: dict) -> dict:
    """Plan fixe en plongee sur le cafe et la rue (meme cadrage que le film Godot)."""
    eye, target = (0.0, 16.0, 22.0), (0.0, 0.0, -3.0)
    dx, dy, dz = (target[i] - eye[i] for i in range(3))
    # Unreal : yaw autour de Z (de X vers Y), pitch positif vers le haut
    X, Y, Z = dx, dz, dy
    yaw = math.degrees(math.atan2(Y, X))
    pitch = math.degrees(math.atan2(Z, math.hypot(X, Y)))
    key = {"frame": 0, "location": to_ue(*eye), "rotation": [round(pitch, 2), round(yaw, 2), 0.0]}
    return {
        "op": "camera",
        "name": "Plongee",
        "camera": {
            "focal_mm": 24.0,
            "aperture": 4.0,
            "focus_cm": round(math.dist(eye, target) * CM, 1),
        },
        "keyframes": [key],
    }


def _sequence(cam: dict, seconds: float = 14.5) -> dict:
    total = int(round(seconds * FPS))
    return {
        "op": "sequence",
        "name": "IlotPlongee",
        "fps": f"{FPS}/1",
        "total_frames": total,
        "cuts": [
            {
                "camera": cam["name"],
                "start_frame": 0,
                "end_frame": total,
                "keyframes": [
                    dict(cam["keyframes"][0], frame=0),
                    dict(cam["keyframes"][0], frame=total),
                ],
            }
        ],
    }


# ------------------------------------------------------------------ verification hors Unreal
def solids_from_actions(acts: list[dict]) -> list[dict]:
    """Rectangles (m, plan x/z Godot) des volumes bloquants a hauteur d'agent, relus de l'export."""
    out = []
    for a in acts:
        if a["op"] not in ("box", "door") or a.get("collision") != "block":
            continue
        (X, Y, Z), (sX, sY, sZ) = a["center"], a["size"]
        bottom, top = (Z - sZ / 2) / CM, (Z + sZ / 2) / CM
        if top <= FLOOR_EPS_M or bottom >= AGENT_HEIGHT_M:
            continue
        p0 = to_godot(X - sX / 2, Y - sY / 2, 0.0)
        p1 = to_godot(X + sX / 2, Y + sY / 2, 0.0)
        out.append({"min": [p0[0], p0[2]], "max": [p1[0], p1[2]]})
    return out


def check_export(
    layout: dict,
    acts: list[dict] | None = None,
    routes=(
        ("depart-lina", "cafe-comptoir"),
        ("depart-marc", "porte-A"),
        ("depart-zoe", "banc"),
        ("cafe-comptoir", "cafe-table"),
    ),
) -> dict:
    """Compare, pour chaque trajet, la longueur sur la grille du contrat et celle obtenue
    avec les seuls volumes exportes vers Unreal. Egalite exacte attendue."""
    acts = acts if acts is not None else actions(layout)
    solids = solids_from_actions(acts)
    pts = {a["name"]: to_godot(*a["location"]) for a in acts if a["op"] == "target_point"}
    rows = []
    for src, dst in routes:
        ref = ilot.reachable(layout, src, dst)
        got = ilot.grid_path(
            layout["bounds"],
            solids,
            layout["agent_radius"],
            [pts[src][0], pts[src][2]],
            [pts[dst][0], pts[dst][2]],
        )
        rows.append(
            {"from": src, "to": dst, "contract_m": ref, "export_m": got, "same": ref == got}
        )
    return {"routes": rows, "ok": all(r["same"] for r in rows), "solids": len(solids)}


# ------------------------------------------------------------------ comportements et personnages
def schedule_rows(layout: dict) -> list[dict]:
    rows = []
    for n in layout["npcs"]:
        for k, s in enumerate(n["schedule"]):
            rows.append(
                {
                    "---": f"{n['id']}-{k}",
                    "NpcId": n["id"],
                    "AtSeconds": s["at"],
                    "TargetPoint": f"point-{s['go']}",
                    "State": s["state"],
                    "SpeedCmS": round(n["speed"] * CM, 1),
                }
            )
    return rows


def schedule_csv(layout: dict) -> str:
    """CSV au format d'import des DataTable Unreal (1re colonne = nom de ligne)."""
    rows = schedule_rows(layout)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def state_tree_spec(layout: dict) -> dict:
    """Specification d'un arbre d'etats par PNJ (a construire dans l'editeur StateTree).

    Chaque etat = « attendre l'heure, aller au point, rester ». ``bloque`` si le chemin
    n'existe pas (porte fermee) : meme logique que la simulation Godot. Les longueurs
    attendues (grille du contrat) servent de critere d'acceptation du futur test Unreal.
    """
    trees = []
    for n in layout["npcs"]:
        states, prev = [], n["start"]
        for s in n["schedule"]:
            states.append(
                {
                    "name": s["state"],
                    "enter_at_s": s["at"],
                    "task": "MoveTo",
                    "target_point": f"point-{s['go']}",
                    "acceptance_radius_cm": 30.0,
                    "on_fail": "bloque",
                    "expected_grid_path_m": ilot.reachable(layout, prev, s["go"]),
                }
            )
            prev = s["go"]
        trees.append(
            {
                "asset": f"ST_{_pascal(n['id'])}",
                "npc": n["id"],
                "schema": "StateTreeComponentSchema",
                "states": states
                + [{"name": "bloque", "task": "Idle", "note": "destination inaccessible"}],
            }
        )
    return {
        "export_version": EXPORT_VERSION,
        "status": "SPECIFICATION_NON_EXECUTEE",
        "trees": trees,
    }


def metahuman_spec(npc: dict) -> dict:
    """Fiche de personnage MetaHuman : a creer dans MetaHuman Creator (dans Unreal), a
    partir de presets Epic. Personnage fictif ; aucune photo, scan ou voix de personne reelle."""
    height = NPC_HEIGHT_CM.get(npc["id"], 172)
    return {
        "asset_id": f"MH_{_pascal(npc['id'])}",
        "npc": npc["id"],
        "display_name": npc["name"],
        "fictional": True,
        "real_person_likeness": False,
        "height_cm": height,
        "body": "grand" if height >= 180 else ("petit" if height <= 163 else "moyen"),
        "source": "presets MetaHuman Creator (Epic), sans photo ni scan",
        "animations_required": ["idle", "walk", "run"],
        "fallback": "mannequin PERSONA (GLB CC0) deja utilise par le prototype Godot",
        "status": "A_CREER_NON_TESTE",
    }


def export(layout: dict, level_id: str | None = None) -> dict:
    """Paquet complet ``build_ilot`` (sans E/S) : actions + donnees + controle hors Unreal."""
    acts = actions(layout, level_id)
    return {
        "export_version": EXPORT_VERSION,
        "layout_sha256": layout["layout_sha256"],
        "units": "cm",
        "axes": "UNREAL_X_FORWARD_Y_RIGHT_Z_UP (X=est, Y=sud)",
        "actions": acts,
        "schedule_rows": schedule_rows(layout),
        "state_trees": state_tree_spec(layout),
        "characters": [metahuman_spec(n) for n in layout["npcs"]],
        "offline_check": check_export(layout, acts),
        "unreal_executed": False,
    }
