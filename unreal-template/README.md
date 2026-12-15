# STUDIO CREATE — projet de démarrage Unreal (V0)

**Statut : NON EXÉCUTÉ.** Ce modèle et ses scripts n'ont encore été ouverts dans aucun
Unreal Engine : aucun PC compatible n'était disponible (voir `docs/create/ARCHITECTURE.md`).

- Cible : Unreal Engine 5.6 à 5.8, installé séparément par l'utilisateur (licence Epic).
- Aucun asset tiers : uniquement les formes de base du moteur (`/Engine/BasicShapes`).
- Le moteur n'est ni inclus ni redistribué.
- `Content/Python/studio_create_unreal/` : exécutants minces des commandes JSON produites
  par `studio-create` (toute la logique est testée en CI côté Python pur).

Créer une copie de travail : `studio-create new-project "<dossier neuf>"` (refuse un dossier
non vide), puis l'ouvrir dans Unreal.

## Îlot `ilot-v0` (UE5-00, NON EXÉCUTÉ)

- **Générer la commande :** `studio-create ilot-export "<projet>" [--front-door closed]` écrit la commande `build_ilot` et ses données. Les données vont dans `Saved/StudioCreate/ilot/<empreinte>/` : DataTable CSV, StateTree, fiches MetaHuman.
- **Exécuter dans Unreal :** `UnrealEditor-Cmd <projet>.uproject -run=pythonscript -script="Content/Python/studio_create_unreal/build_ilot.py <commande.json>"`.
- **Ce qui est testé :** seulement le flux de contrôle de `build_ilot.py`, contre un faux module `unreal`. Les appels d'API restent à vérifier sur le PC cible (étape UE5-02).
