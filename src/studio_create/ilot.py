"""Ilot V0 (``ilot-v0``) : premier ilot jouable, contrat adapte de City Builder V0.

Reprend les principes de ``city-v0`` : graine, disposition deterministe a l'octet pres
(``layout_sha256``), identifiants stables, controle des collisions entre volumes. Change :
- unites en **metres**, axes **Godot** (X est, Y haut, Z sud) ; le plan 2D est (x, z) ;
- une seule rue, 3 facades (A, B = cafe accessible, C), passages et cour arriere ;
- portes avec un etat (``open``/``closed``), points nommes et 3 PNJ fictifs avec horaires.

Les assets (Blender) et la scene (Godot) lisent ce JSON ; rien n'est code en dur ailleurs.
Aucune donnee reelle : noms, facades et horaires sont fictifs.
"""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import asdict, dataclass

ILOT_GENERATOR = "ilot-v0"
WALL = 0.3  # epaisseur des murs du cafe (m)
CAFE_CEILING = 3.2  # hauteur sous plafond du rez-de-chaussee accessible (m)
AGENT_RADIUS = 0.3  # rayon des PNJ et du joueur (m) : identique dans Godot
PALETTE = {
    "brique": [0.62, 0.30, 0.22],
    "enduit_ocre": [0.86, 0.72, 0.48],
    "enduit_bleu": [0.55, 0.66, 0.76],
    "pierre": [0.74, 0.71, 0.64],
    "enduit_vert": [0.58, 0.70, 0.55],
}


class IlotError(ValueError):
    """Parametres invalides ou ilot incoherent : jamais de demi-ilot."""


@dataclass(frozen=True)
class IlotParams:
    seed: int = 2412
    front_door: str = "open"  # etat de la porte avant du cafe dans la sauvegarde initiale
    side_door: str = "open"
    time_of_day: str = "morning"

    def validate(self) -> "IlotParams":
        if type(self.seed) is not int or not 0 <= self.seed <= 2**31 - 1:
            raise IlotError("seed : entier attendu entre 0 et 2^31-1.")
        for k in ("front_door", "side_door"):
            if getattr(self, k) not in ("open", "closed"):
                raise IlotError(f"{k} : 'open' ou 'closed'.")
        if self.time_of_day not in ("morning", "noon", "evening"):
            raise IlotError("time_of_day : morning, noon ou evening.")
        return self


def _rect(x0: float, z0: float, x1: float, z1: float) -> dict:
    return {"min": [round(x0, 3), round(z0, 3)], "max": [round(x1, 3), round(z1, 3)]}


def _overlap(a: dict, b: dict) -> bool:
    return (
        a["min"][0] < b["max"][0]
        and b["min"][0] < a["max"][0]
        and a["min"][1] < b["max"][1]
        and b["min"][1] < a["max"][1]
    )


def _inside(p, r: dict, margin: float = 0.0) -> bool:
    return (
        r["min"][0] + margin <= p[0] <= r["max"][0] - margin
        and r["min"][1] + margin <= p[1] <= r["max"][1] - margin
    )


def generate(params: IlotParams | None = None) -> dict:
    p = (params or IlotParams()).validate()
    rng = random.Random(f"{ILOT_GENERATOR}:{p.seed}")
    styles = list(PALETTE)
    buildings = []
    for bid, (x0, x1), (hlo, hhi) in (
        ("bld-A", (-18.0, -7.0), (9.0, 13.0)),
        ("bld-B", (-5.0, 5.0), (7.0, 9.0)),
        ("bld-C", (7.0, 18.0), (10.0, 15.0)),
    ):
        # tirer toutes les valeurs dans le meme ordre : identifiants et valeurs stables
        height = round(rng.uniform(hlo, hhi), 1)
        style = styles[rng.randrange(len(styles))]
        floors = max(2, int(height // 3.2))
        bays = rng.randrange(3, 6)
        buildings.append(
            {
                "id": bid,
                "footprint": _rect(x0, -11.0, x1, 0.0),
                "height_m": height,
                "material": style,
                "color": PALETTE[style],
                "floors": floors,
                "window_bays": bays,
                "accessible": bid == "bld-B",
            }
        )
    cafe = buildings[1]
    cafe.update(
        name="Café du Passage (fictif)",
        interior=_rect(-5 + WALL, -11 + WALL, 5 - WALL, -WALL),
        ceiling_m=CAFE_CEILING,
    )
    doors = [
        {
            "id": "porte-cafe-avant",
            "building": "bld-B",
            "wall": "S",
            "center": [0.0, 0.0],
            "width": 1.6,
            "height": 2.4,
            "state": p.front_door,
        },
        {
            "id": "porte-cafe-cote",
            "building": "bld-B",
            "wall": "E",
            "center": [5.0, -6.0],
            "width": 1.4,
            "height": 2.3,
            "state": p.side_door,
        },
        {
            "id": "porte-A",
            "building": "bld-A",
            "wall": "S",
            "center": [-12.5, 0.0],
            "width": 1.2,
            "height": 2.3,
            "state": "closed",
            "decor": True,
        },
        {
            "id": "porte-C",
            "building": "bld-C",
            "wall": "S",
            "center": [12.5, 0.0],
            "width": 1.2,
            "height": 2.3,
            "state": "closed",
            "decor": True,
        },
    ]
    props = {
        "lamps": [
            {"id": f"lampadaire-{i}", "position": [x, 3.1]}
            for i, x in enumerate((-16.0, -8.0, 0.0, 8.0, 16.0))
        ],
        "benches": [{"id": "banc-1", "rect": _rect(-13.0, 2.4, -11.0, 2.9)}],
        "counter": {"id": "comptoir", "rect": _rect(-2.0, -10.4, 2.0, -9.6), "height": 1.05},
        "tables": [
            {"id": f"table-{i}", "rect": _rect(x - 0.4, -4.4, x + 0.4, -3.6)}
            for i, x in enumerate((-3.0, 3.0))
        ],
    }
    points = {
        "cafe-comptoir": [0.0, -8.6],
        "cafe-table": [-3.0, -5.2],
        "banc": [-12.0, 3.4],
        "porte-A": [-12.5, 0.6],
        "trottoir-est": [17.0, 2.0],
        "trottoir-ouest": [-19.5, 2.0],
        "cour": [0.0, -13.0],
        "depart-lina": [-4.0, 2.5],
        "depart-marc": [-20.0, 1.5],
        "depart-zoe": [14.0, 2.5],
        "joueur": [3.0, 6.0],
    }
    jitter = [round(rng.uniform(0.0, 0.5), 2) for _ in range(3)]
    npcs = [
        {
            "id": "pnj-lina",
            "name": "Lina (cliente, fictive)",
            "color": [0.95, 0.10, 0.85],
            "start": "depart-lina",
            "speed": 1.8,
            "schedule": [
                {"at": 1.0 + jitter[0], "go": "cafe-comptoir", "state": "va_au_cafe"},
                {"at": 20.0, "go": "cafe-table", "state": "au_cafe"},
                {"at": 32.0, "go": "banc", "state": "se_promene"},
            ],
        },
        {
            "id": "pnj-marc",
            "name": "Marc (livreur, fictif)",
            "color": [0.10, 0.55, 0.95],
            "start": "depart-marc",
            "speed": 1.9,
            "schedule": [
                {"at": 0.5 + jitter[1], "go": "porte-A", "state": "livre"},
                {"at": 12.0, "go": "cour", "state": "retour_cour"},
                {"at": 30.0, "go": "trottoir-ouest", "state": "repart"},
            ],
        },
        {
            "id": "pnj-zoe",
            "name": "Zoé (promeneuse, fictive)",
            "color": [0.98, 0.78, 0.10],
            "start": "depart-zoe",
            "speed": 1.1,
            "schedule": [
                {"at": 0.2 + jitter[2], "go": "banc", "state": "promenade"},
                {"at": 26.0, "go": "trottoir-est", "state": "promenade"},
            ],
        },
    ]
    layout = {
        "schema_version": 1,
        "generator": ILOT_GENERATOR,
        "derived_from": "city-v0",
        "units": "m",
        "axes": "GODOT_X_EAST_Y_UP_Z_SOUTH",
        "origin": "CAFE_FRONT_DOOR_GROUND",
        "params": asdict(p),
        "clock": {"start": "08:00:00", "seconds_per_game_second": 1.0},
        "bounds": _rect(-22.0, -16.0, 22.0, 14.0),
        "zones": {
            "route": _rect(-22.0, 4.0, 22.0, 11.0),
            "trottoir_nord": _rect(-22.0, 0.0, 22.0, 4.0),
            "trottoir_sud": _rect(-22.0, 11.0, 22.0, 14.0),
            "passages": [_rect(-7.0, -11.0, -5.0, 0.0), _rect(5.0, -11.0, 7.0, 0.0)],
            "cour": _rect(-18.0, -16.0, 18.0, -11.0),
        },
        "buildings": buildings,
        "doors": doors,
        "props": props,
        "points": points,
        "npcs": npcs,
        "agent_radius": AGENT_RADIUS,
        "lighting": {"time_of_day": p.time_of_day},
    }
    validate_layout(layout)
    layout["layout_sha256"] = layout_sha256(layout)
    return layout


def layout_sha256(layout: dict) -> str:
    body = {k: v for k, v in layout.items() if k != "layout_sha256"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode()).hexdigest()


# --------------------------------------------------------------- grille d'accessibilite
STEP = 0.1  # m


def _solids(layout: dict) -> list[dict]:
    """Rectangles infranchissables au sol (murs du cafe decoupes par les portes ouvertes)."""
    out = []
    for b in layout["buildings"]:
        f = b["footprint"]
        if not b.get("accessible"):
            out.append(f)
            continue
        (x0, z0), (x1, z1) = f["min"], f["max"]
        walls = {
            "S": ("x", z1 - WALL, z1, x0, x1),
            "N": ("x", z0, z0 + WALL, x0, x1),
            "W": ("z", x0, x0 + WALL, z0, z1),
            "E": ("z", x1 - WALL, x1, z0, z1),
        }
        for side, (axis, a0, a1, s0, s1) in walls.items():
            cuts = sorted(
                (d["center"][0] if axis == "x" else d["center"][1], d["width"])
                for d in layout["doors"]
                if d["building"] == b["id"] and d["wall"] == side and d["state"] == "open"
            )
            cur = s0
            for c, w in cuts + [(s1 + 1e9, 0.0)]:
                end = min(c - w / 2, s1)
                if end > cur:
                    out.append(_rect(cur, a0, end, a1) if axis == "x" else _rect(a0, cur, a1, end))
                cur = c + w / 2
    pr = layout["props"]
    out += [b["rect"] for b in pr["benches"]] + [pr["counter"]["rect"]]
    out += [t["rect"] for t in pr["tables"]]
    return out


def reachable(layout: dict, src: str, dst: str) -> float | None:
    """Longueur (m, approx. 8-connexe) du plus court chemin sur grille, rayon d'agent inclus."""
    return grid_path(
        layout["bounds"],
        _solids(layout),
        layout["agent_radius"],
        layout["points"][src],
        layout["points"][dst],
    )


def grid_path(bounds: dict, solids: list[dict], radius: float, src, dst) -> float | None:
    """Plus court chemin sur grille de STEP m entre deux points du plan (x, z).

    Separe de ``reachable`` pour qu'un export (ex. vers Unreal) puisse etre verifie en
    reconstruisant ses obstacles et en comparant la longueur obtenue au contrat.
    """
    import heapq

    b = bounds
    nx = int(round((b["max"][0] - b["min"][0]) / STEP))
    nz = int(round((b["max"][1] - b["min"][1]) / STEP))
    r = radius

    def cell(p):
        return (int((p[0] - b["min"][0]) / STEP), int((p[1] - b["min"][1]) / STEP))

    blocked = bytearray(nx * nz)
    for s in solids:
        i0, k0 = cell((s["min"][0] - r, s["min"][1] - r))
        i1, k1 = cell((s["max"][0] + r, s["max"][1] + r))
        for i in range(max(i0, 0), min(i1 + 1, nx)):
            for k in range(max(k0, 0), min(k1 + 1, nz)):
                blocked[i * nz + k] = 1
    a, t = cell(src), cell(dst)
    if blocked[a[0] * nz + a[1]] or blocked[t[0] * nz + t[1]]:
        return None
    dist = {a: 0.0}
    moves = [
        (1, 0, 1.0),
        (-1, 0, 1.0),
        (0, 1, 1.0),
        (0, -1, 1.0),
        (1, 1, 1.4142),
        (1, -1, 1.4142),
        (-1, 1, 1.4142),
        (-1, -1, 1.4142),
    ]
    heap = [(0.0, a)]
    while heap:
        d, c = heapq.heappop(heap)
        if c == t:
            return round(d * STEP, 2)
        if d > dist.get(c, 1e18):
            continue
        for di, dk, w in moves:
            n = (c[0] + di, c[1] + dk)
            if 0 <= n[0] < nx and 0 <= n[1] < nz and not blocked[n[0] * nz + n[1]]:
                nd = d + w
                if nd < dist.get(n, 1e18):
                    dist[n] = nd
                    heapq.heappush(heap, (nd, n))
    return None


def with_doors(layout: dict, **states: str) -> dict:
    """Copie de la disposition avec d'autres etats de portes (ex. porte_cafe_avant='closed')."""
    out = json.loads(json.dumps(layout))
    for d in out["doors"]:
        key = d["id"].replace("-", "_")
        if key in states:
            d["state"] = states[key]
    out.pop("layout_sha256", None)
    out["layout_sha256"] = layout_sha256(out)
    return out


def validate_layout(layout: dict) -> None:
    ids = set()
    z = layout["zones"]
    no_build = [z["route"], z["trottoir_nord"], z["trottoir_sud"], *z["passages"], z["cour"]]
    for b in layout["buildings"]:
        if b["id"] in ids:
            raise IlotError(f"Identifiant dupliqué : {b['id']}")
        ids.add(b["id"])
        fp = b["footprint"]
        if not (_inside(fp["min"], layout["bounds"]) and _inside(fp["max"], layout["bounds"])):
            raise IlotError(f"{b['id']} hors limites.")
        if b["height_m"] <= 0:
            raise IlotError(f"{b['id']} : hauteur nulle.")
        for zone in no_build:
            if _overlap(b["footprint"], zone):
                raise IlotError(
                    f"{b['id']} empiète sur la rue, un trottoir, un passage ou la cour."
                )
        for o in layout["buildings"]:
            if o["id"] != b["id"] and _overlap(b["footprint"], o["footprint"]):
                raise IlotError(f"{b['id']} chevauche {o['id']}.")
    by_id = {b["id"]: b for b in layout["buildings"]}
    for d in layout["doors"]:
        if d["id"] in ids:
            raise IlotError(f"Identifiant dupliqué : {d['id']}")
        ids.add(d["id"])
        f = by_id[d["building"]]["footprint"]
        x, zz = d["center"]
        hw = d["width"] / 2
        in_x = f["min"][0] + hw <= x <= f["max"][0] - hw
        in_z = f["min"][1] + hw <= zz <= f["max"][1] - hw
        side_ok = {
            "S": abs(zz - f["max"][1]) < 1e-6 and in_x,
            "N": abs(zz - f["min"][1]) < 1e-6 and in_x,
            "E": abs(x - f["max"][0]) < 1e-6 and in_z,
            "W": abs(x - f["min"][0]) < 1e-6 and in_z,
        }
        if not side_ok.get(d["wall"], False):
            raise IlotError(f"{d['id']} n'est pas sur le mur {d['wall']} de {d['building']}.")
        if d["state"] not in ("open", "closed") or d["width"] < 2 * layout["agent_radius"] + 0.4:
            raise IlotError(f"{d['id']} : état inconnu ou porte trop étroite.")
    for name, pt in layout["points"].items():
        if not _inside(pt, layout["bounds"]):
            raise IlotError(f"Point {name} hors limites.")
        for b in layout["buildings"]:
            inner = b.get("interior")
            in_room = inner and _inside(pt, inner, layout["agent_radius"])
            if _inside(pt, b["footprint"]) and not in_room:
                raise IlotError(f"Point {name} dans un volume plein ({b['id']}).")
    for n in layout["npcs"]:
        if n["id"] in ids:
            raise IlotError(f"Identifiant dupliqué : {n['id']}")
        ids.add(n["id"])
        times = [s["at"] for s in n["schedule"]]
        if times != sorted(times) or not all(s["go"] in layout["points"] for s in n["schedule"]):
            raise IlotError(f"{n['id']} : horaire non trié ou destination inconnue.")
        if n["start"] not in layout["points"] or not 0.3 <= n["speed"] <= 3.0:
            raise IlotError(f"{n['id']} : départ inconnu ou vitesse hors limites.")


def write(path, params: IlotParams | None = None) -> dict:
    layout = generate(params)
    from pathlib import Path

    Path(path).write_text(json.dumps(layout, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return layout


if __name__ == "__main__":  # python -m studio_create.ilot sortie.json [graine]
    import sys

    out = write(sys.argv[1], IlotParams(seed=int(sys.argv[2]) if len(sys.argv) > 2 else 2412))
    print(out["layout_sha256"])
