# Consolidation STUDIO-IA (décembre 2026) : une seule version candidate

Rapport du 15/12/2026. Branche `consolidation/lot-01`, PR en brouillon vers `main`.

**Ne pas fusionner sans votre accord explicite.**

## Verdict

- La branche réunit **tout** le travail de STUDIO-IA dans une seule version, retestée à neuf avec les commandes de la CI (`verify.yml`). Tout est vert.
- Cette version est **identique, fichier pour fichier**, au module `pole-studio/studio-ia` du monorepo PERSONA-3D (PR #28 de PERSONA-3D). Les deux copies, qui avaient divergé, sont réalignées.
- Aucune inférence neuronale n'a été faite : tout tourne sur processeur, sans GPU.
- **Coût : 0 €.**

## 1. Ce que contient la version

| Source | Contenu | Comment |
|---|---|---|
| PR #1 à #10 | Socle CPU, restauration NCNN expérimentale, anti-banding, contrôles temporels M005, registre, qualification | Déjà réunies dans la PR #11 : ancêtres vérifiés (`git merge-base --is-ancestor`) |
| PR #11 (`982958e`) | LOT 01 (consolidation), LOT 02 (choix des modèles, licences), LOT 03 (catalogue NCNN fermé, MKV, PTS, profils de contenu) | Base de la branche |
| `claude/studio-windows-v0` (`3ba6fdd`, **jamais proposée en PR**) | `studio_create` (scènes, pont Unreal, assemblage), panneau matériel, test IA réel avec consentement, gabarit Unreal | Fusion sans conflit |
| `codex/studio-ia-m004-baseline-20261109` | Commit **vide** qui servait seulement à relancer la CI | Rien à reprendre |
| PERSONA-3D `pole-studio/studio-ia` | Travail fait depuis dans le monorepo : îlot `ilot-v0`, export vers Unreal (`unreal_ilot`, `build_ilot`), registre des intégrations UE5 / MetaHuman, test sauté sous root, lignes trop longues | 10 fichiers recopiés tels quels |

## 2. Corrections de la consolidation

1. **Formatage `ruff format` de 3 fichiers** (`cli.py`, `ilot.py`, `test_ilot.py`), exigé par la CI de STUDIO-IA mais pas contrôlé dans PERSONA-3D. Aucun changement de comportement : les tests de l'îlot (43) restent verts, avec la même empreinte. La correction est reportée dans PERSONA-3D.
2. **`test_unreal_ilot.py` est maintenant portable.** Les preuves de l'îlot (`prototypes/ilot-01/preuves`) n'existent que dans le monorepo. Hors monorepo, le test vérifie la structure du registre sans ces preuves, et le dit. Dans le monorepo, il vérifie aussi les preuves, comme avant. La correction est reportée dans PERSONA-3D.
3. **`test_unwritable_destination` est sauté sous root**, car root ignore `chmod`. C'était le seul échec signalé dans la PR #11, et il ne venait pas du produit. Cette correction vient de PERSONA-3D.

## 3. Preuves (conteneur Linux neuf, Python 3.12, FFmpeg 6.1.1, sans GPU)

| Étape de la CI | Résultat |
|---|---|
| `Installer-sources.sh` (installation utilisateur) | PASS en 10 s |
| `pip install -e ".[dev,gui,build]"` | PASS |
| `ruff check` et `ruff format --check` | PASS |
| `mypy` (13 modules du cœur) | PASS |
| `pytest` | **279 passed, 2 skipped** (sautés : `chmod` sous root ; Video2X absent). La PR #11 seule donnait 236 passed et 1 failed |
| `run_temporal_checks.py` | `PASS_CPU_ONLY` |
| `run_e2e.py` (chaîne réelle de restauration FFmpeg) | PASS |
| `package.py` puis `check_archive.py` (archive Linux extraite et relancée) | PASS |
| Côté PERSONA-3D, après report des corrections | studio-ia 279 passed ; app 299 passed ; cloud-ue5 67 passed |

La CI Windows n'a pas pu être relancée, car la facturation GitHub Actions est bloquée.

## 4. Après votre accord

1. Fusionner **cette seule PR** dans `main`, en fusion classique et non en *squash*.
2. Fermer sans fusion les PR #1 à #11 : leur contenu sera dans `main`.
3. Garder la règle « studio-ia = même contenu dans STUDIO-IA et dans PERSONA-3D ». Je recommande de développer dans PERSONA-3D, qui est le monorepo de référence, puis de recopier vers STUDIO-IA lors de chaque consolidation.

## 5. Toujours BLOQUÉ

- **Restauration neuronale GPU :** la porte G2 reste fermée (pas de GPU Vulkan qualifié).
- **RIFE / interpolation M005 :** non acceptée en production.
- **Licences :** celle des poids Real-ESRGAN est à confirmer (voir `reports/lot02`).
- **Unreal / MetaHuman :** jamais exécutés (voir PERSONA-3D UE5-01).
