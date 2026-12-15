"""Registre des integrations du socle de production 3D (rectification strategique UE5 + MetaHuman).

Une integration n'est **jamais** declaree fonctionnelle sans preuve : le statut ``VERIFIE``
exige au moins un fichier de preuve versionne (controle par ``validate`` et par les tests).

Statuts :
- ``VERIFIE``             : execute ici ou sur materiel reel, preuve versionnee ;
- ``PREPARE_HORS_UNREAL`` : code et donnees prets et testes **sans** Unreal ; rien n'est
                            prouve cote Unreal ;
- ``NON_TESTE``           : etudie (faisabilite, licence, automatisation), jamais execute ;
- ``BLOQUE``              : un acces, un materiel, un cout ou un droit manque (``blocked_by``).

Les faits viennent de recherches web du 05/12/2026 (resultats de recherche) : les pages
dev.epicgames.com et metahuman.com ne sont pas joignables depuis le conteneur. Chaque fait
marque ``a_confirmer`` doit etre relu sur la page officielle avant toute decision.
"""

from __future__ import annotations

from pathlib import Path

STATUSES = ("VERIFIE", "PREPARE_HORS_UNREAL", "NON_TESTE", "BLOQUE")
ROLES = {
    "unreal": "moteur principal : environnements, simulation, rendu",
    "metahuman": "systeme principal de creation, personnalisation et animation des humains",
    "blender": "complementaire : modelisation et preparation d'assets",
    "godot": "prototypage economique et validation (algorithmes, contrats, comportements)",
}
NO_UE_PC = "aucun PC Windows/Linux avec GPU et Unreal Engine installe (bloqueur C-B1)"
NO_BUDGET = "aucune depense autorisee (location GPU, instance cloud)"

INTEGRATIONS: list[dict] = [
    {
        "id": "metahuman-creator",
        "role": "metahuman",
        "status": "BLOQUE",
        "blocked_by": [NO_UE_PC],
        "feasibility": "Creator integre a l'editeur depuis UE 5.6 (plus de service web) : "
        "creation locale, presets, assemblage.",
        "automation": "API Python/Blueprint de MetaHuman Creator (UE 5.7+, a_confirmer : une "
        "page Epic indique 5.8) : creer, editer, conformer, sculpter, assembler, "
        "exporter. Exemples livres dans Engine/Plugins/MetaHuman/MetaHumanCharacter/"
        "Content/Python/examples.",
        "limits": "GPU requis ; Creator dans l'editeur (pas en execution du jeu) ; besoin "
        "d'un compte Epic pour installer le moteur.",
        "licence": "Depuis UE 5.6 : EULA Unreal Engine. Juin 2025 : utilisation possible dans "
        "d'autres moteurs/logiciels, y compris commercial ; gratuit sous 1 M$ de "
        "revenus (a_confirmer sur metahuman.com/license).",
        "studio_persona": "unreal_ilot.metahuman_spec : fiches de personnages fictifs (taille, "
        "corpulence, animations requises), sans visage reel.",
        "evidence": [],
        "sources": [
            "https://dev.epicgames.com/documentation/metahuman/metahuman-creator-python-scripting-in-unreal-engine",
            "https://dev.epicgames.com/documentation/metahuman/metahuman-5-7-release-notes",
            "https://www.metahuman.com/en-US/license",
            "https://www.cgchannel.com/2025/06/you-can-now-sell-metahumans-or-use-them-in-unity-or-godot/",
        ],
    },
    {
        "id": "metahuman-animator",
        "role": "metahuman",
        "status": "BLOQUE",
        "blocked_by": [NO_UE_PC],
        "feasibility": "Animation faciale depuis l'audio (hors ligne et temps reel), depuis une "
        "video mono (webcam), ou Live Link Face (telephone).",
        "automation": "Scripts Python pour MetaHuman Animator (traitement par lots de "
        "performances).",
        "limits": "UE 5.8 : animation faciale hors ligne et temps reel aussi sous Linux et "
        "macOS (editeur seulement) ; temps reel sous Linux via Live Link Face "
        "uniquement ; animation du CORPS sous Windows seulement (a_confirmer).",
        "licence": "EULA Unreal Engine (MetaHuman inclus). Voix et visage : uniquement des "
        "personnes consentantes ou des voix de synthese sous licence.",
        "studio_persona": "A relier aux voix fictives de JARVIS/PERSONA (aucune voix reelle).",
        "evidence": [],
        "sources": [
            "https://dev.epicgames.com/documentation/metahuman/audio-driven-animation",
            "https://dev.epicgames.com/documentation/metahuman/python-scripting-for-metahuman-animator",
            "https://dev.epicgames.com/documentation/metahuman/metahuman-5-8-release-notes-in-unreal-engine",
        ],
    },
    {
        "id": "unreal-python",
        "role": "unreal",
        "status": "PREPARE_HORS_UNREAL",
        "blocked_by": [NO_UE_PC],
        "feasibility": "Plugin Python Editor Script : execution sans fenetre par "
        "UnrealEditor-Cmd -run=pythonscript (deja utilise par le pont CREATE).",
        "automation": "studio-create doctor / new-project / build-city / ilot-export ; scripts "
        "build_city.py, build_ilot.py, render.py (NON EXECUTES dans Unreal).",
        "limits": "API d'editeur uniquement (pas dans un jeu livre). Flux de controle de "
        "build_ilot.py teste contre un faux module unreal : ne prouve pas l'API.",
        "licence": "EULA Unreal Engine : gratuit pour l'usage interne et le contenu lineaire ; "
        "redevance de 5 % au-dela de 1 M$ de revenus bruts par produit interactif.",
        "studio_persona": "Pont studio_create.bridge (aucun port reseau, lancement explicite).",
        "evidence": ["pole-studio/studio-ia/tests/test_unreal_ilot.py"],
        "sources": ["https://www.unrealengine.com/en-US/license"],
    },
    {
        "id": "pcg",
        "role": "unreal",
        "status": "NON_TESTE",
        "blocked_by": [NO_UE_PC],
        "feasibility": "Framework PCG declare pret pour la production dans UE 5.7 (mode "
        "editeur PCG, calcul GPU) ; editeur de vegetation encore experimental.",
        "automation": "Graphes PCG pilotables par parametres ; plugin d'interoperabilite "
        "Python PCG present (API a_confirmer). Nos generateurs city-v0/ilot-v0 "
        "restent la source deterministe ; PCG ajoute le detail (facades, "
        "mobilier urbain, vegetation).",
        "limits": "Determinisme a verifier (graine PCG vs layout_sha256) ; un graphe PCG est "
        "un asset binaire, pas un fichier texte diffable.",
        "licence": "Inclus dans le moteur (EULA Unreal Engine).",
        "studio_persona": "Contrats city-v0 et ilot-v0 inchanges : ils deviennent les entrees "
        "des graphes PCG.",
        "evidence": [],
        "sources": [
            "https://www.unrealengine.com/news/unreal-engine-5-7-is-now-available",
            "https://dev.epicgames.com/documentation/en-us/unreal-engine/API/PluginIndex/PCG",
        ],
    },
    {
        "id": "nanite-lumen",
        "role": "unreal",
        "status": "BLOQUE",
        "blocked_by": [NO_UE_PC, NO_BUDGET],
        "feasibility": "Rendu par defaut d'UE5 sur GPU DX12 / Vulkan SM6. Lumen materiel "
        "(ray tracing) exige SM6.",
        "automation": "Reglages par fichiers .ini et variables console ; rendu par Movie "
        "Render Queue.",
        "limits": "Impossible sur ce conteneur (CPU, llvmpipe). Sous Linux : pilotes "
        "proprietaires recents, retours de plantages Vulkan sur certaines cartes.",
        "licence": "Inclus dans le moteur.",
        "studio_persona": "Aucune preuve possible sans GPU ; le diagnostic materiel existe "
        "(hardware.summary).",
        "evidence": [],
        "sources": [
            "https://dev.epicgames.com/documentation/unreal-engine/hardware-and-software-specifications-for-unreal-engine",
            "https://dev.epicgames.com/documentation/unreal-engine/linux-development-requirements-for-unreal-engine",
        ],
    },
    {
        "id": "control-rig",
        "role": "metahuman",
        "status": "NON_TESTE",
        "blocked_by": [NO_UE_PC],
        "feasibility": "Rigs de corps et de visage MetaHuman animables dans Sequencer.",
        "automation": "unreal.ControlRigSequencerLibrary (find_or_create_control_rig_track, "
        "get_control_rigs, cuisson) depuis Python.",
        "limits": "Retours de forums : cuisson vers Control Rig du visage MetaHuman par Python "
        "en echec dans certains cas ; API variable selon la version.",
        "licence": "Inclus dans le moteur.",
        "studio_persona": "Les animations idle/walk/run des fiches MetaHuman passeront par "
        "le reciblage (retarget) puis Control Rig pour les retouches.",
        "evidence": [],
        "sources": [
            "https://dev.epicgames.com/documentation/unreal-engine/python-scripting-for-animating-with-control-rig-in-unreal-engine",
            "https://dev.epicgames.com/documentation/metahuman/animate-using-sequencer",
        ],
    },
    {
        "id": "sequencer-mrq",
        "role": "unreal",
        "status": "PREPARE_HORS_UNREAL",
        "blocked_by": [NO_UE_PC],
        "feasibility": "Level Sequence + Movie Render Queue : sequences d'images PNG, puis "
        "assemblage FFmpeg (assemble.py, deja teste).",
        "automation": "build_city/build_ilot creent camera et sequence ; render.py lance la "
        "file MRQ ; rendu en ligne de commande possible (a_confirmer).",
        "limits": "render.py est prevu depuis l'editeur ouvert (executeur PIE) : rendu sans "
        "editeur ouvert non valide (bloqueur C-B3).",
        "licence": "Contenu lineaire : pas de redevance (a_confirmer dans l'EULA).",
        "studio_persona": "unreal_ilot._camera/_sequence : plan en plongee de 14,5 s a 30 i/s, "
        "le meme cadrage que le film Godot ILOT-01.",
        "evidence": ["pole-studio/studio-ia/tests/test_unreal_ilot.py"],
        "sources": [
            "https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-pixel-streaming-reference"
        ],
    },
    {
        "id": "navigation-ia",
        "role": "unreal",
        "status": "PREPARE_HORS_UNREAL",
        "blocked_by": [NO_UE_PC],
        "feasibility": "NavMesh (NavMeshBoundsVolume) + StateTree pour les PNJ ; Mass AI / "
        "MassCrowd / ZoneGraph pour les foules.",
        "automation": "Export ilot-v0 : volume de navigation, points cibles, horaires en "
        "DataTable (CSV), specification StateTree avec longueurs attendues.",
        "limits": "MassCrowd officiellement experimental ; retours de regressions ZoneGraph "
        "entre versions ; un StateTree se construit dans l'editeur (pas de format "
        "texte importable verifie).",
        "licence": "Inclus dans le moteur.",
        "studio_persona": "Equivalence verifiee HORS Unreal : chemins recalcules depuis les "
        "volumes exportes = chemins du contrat (porte ouverte, fermee, deux "
        "portes fermees). La cuisson du NavMesh Unreal reste NON TESTEE.",
        "evidence": ["pole-studio/studio-ia/tests/test_unreal_ilot.py"],
        "sources": [
            "https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/MassCrowd",
            "https://dev.epicgames.com/documentation/unreal-engine/overview-of-state-tree-in-unreal-engine",
        ],
    },
    {
        "id": "gpu-cloud",
        "role": "unreal",
        "status": "BLOQUE",
        "blocked_by": [NO_BUDGET],
        "feasibility": "Instances GPU Windows ou Linux (AWS, Azure, CoreWeave...) ; Pixel "
        "Streaming (WebRTC) vers navigateur ou telephone ; -RenderOffScreen.",
        "automation": "Scripts de demarrage/arret, rendu MRQ en ligne de commande, Pixel "
        "Streaming pour piloter depuis l'interface Studio Persona.",
        "limits": "Payant a l'heure ; Deadline Cloud MRQ : Windows seulement (a_confirmer) ; "
        "images Linux UE a construire depuis les sources (compte Epic + GitHub lie).",
        "licence": "EULA Unreal Engine pour le moteur ; conditions du fournisseur cloud.",
        "studio_persona": "Comparatif et devis Runpod/Vast deja faits (M12) ; aucune location "
        "sans accord ecrit.",
        "evidence": [],
        "sources": [
            "https://aws.amazon.com/blogs/gametech/unreal-engine-pixel-streaming-in-aws-with-ubuntu-os",
            "https://docs.aws.amazon.com/deadline-cloud/latest/userguide/epic-unreal-engine.html",
        ],
    },
    {
        "id": "godot-prototype",
        "role": "godot",
        "status": "VERIFIE",
        "blocked_by": [],
        "feasibility": "Prototype ILOT-01 : import, collisions, navigation, PNJ, rejeu "
        "deterministe, apercu rendu (CPU).",
        "automation": "build.sh complet sans reseau ni GPU.",
        "limits": "Rendu CPU (llvmpipe) : la fluidite GPU et telephone n'est pas mesuree.",
        "licence": "Godot : MIT.",
        "studio_persona": "Banc de validation des contrats et comportements avant Unreal.",
        "evidence": ["prototypes/ilot-01/preuves"],
        "sources": [],
    },
    {
        "id": "blender-assets",
        "role": "blender",
        "status": "VERIFIE",
        "blocked_by": [],
        "feasibility": "Generation et retouche d'assets GLB depuis le contrat ilot-v0.",
        "automation": "Blender 4.2 en ligne de commande (build_ilot_assets.py).",
        "limits": "Assets de demonstration ; import FBX/GLB dans Unreal NON TESTE.",
        "licence": "Blender : GPL (les fichiers produits restent a l'auteur).",
        "studio_persona": "Complementaire : modelisation et preparation avant import Unreal.",
        "evidence": [
            "prototypes/ilot-01/blender/build_ilot_assets.py",
            "prototypes/ilot-01/preuves",
        ],
        "sources": [],
    },
]


def validate(repo_root: Path | None = None, items: list[dict] | None = None) -> list[str]:
    """Problemes du registre (liste vide = coherent)."""
    problems = []
    ids = set()
    for it in items if items is not None else INTEGRATIONS:
        if it["id"] in ids:
            problems.append(f"{it['id']} : identifiant duplique")
        ids.add(it["id"])
        if it["status"] not in STATUSES:
            problems.append(f"{it['id']} : statut inconnu {it['status']}")
        if it["role"] not in ROLES:
            problems.append(f"{it['id']} : role inconnu {it['role']}")
        if it["status"] == "VERIFIE":
            if not it["evidence"]:
                problems.append(f"{it['id']} : VERIFIE sans preuve")
            elif repo_root is not None:
                missing = [e for e in it["evidence"] if not (repo_root / e).exists()]
                if missing:
                    problems.append(f"{it['id']} : preuve absente {missing}")
        if it["status"] == "BLOQUE" and not it["blocked_by"]:
            problems.append(f"{it['id']} : BLOQUE sans cause")
        if it["role"] in ("unreal", "metahuman") and it["status"] == "VERIFIE":
            problems.append(f"{it['id']} : aucune execution Unreal n'a encore eu lieu")
    return problems


def summary() -> dict:
    counts = {s: sum(1 for i in INTEGRATIONS if i["status"] == s) for s in STATUSES}
    return {
        "roles": ROLES,
        "counts": counts,
        "integrations": [
            {k: i[k] for k in ("id", "role", "status", "blocked_by")} for i in INTEGRATIONS
        ],
    }
