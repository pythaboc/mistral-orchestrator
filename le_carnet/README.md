# le-carnet — agent managé Mistral

Agent « Le Carnet » déployé dans Mistral Studio (déploiement managé, worker `agents run-worker`), en miroir de `le_bureau/`. Apparaît sous **Créer → Agents gérés → Déploiements** (`le-carnet`), avec ses sessions sous **Sessions**.

## Architecture

- **Racine** `le-carnet` (mistral-large-4) : assistant de recherche et de notes de calcul en mécanique pétrolière. Ne répond jamais de mémoire sur un point technique sensible sans vérification.
- **Sous-agents** (héritent du modèle de la racine) :
  - `chercheur` — recherche web sourcée via le connecteur `web_search` (≥ 2 sources indépendantes par chiffre, sources primaires vs secondaires, données introuvables signalées).
  - `analyste` — calculs, contrôle dimensionnel, tableaux + formules littérales + hypothèses.
  - `verificateur` — contrôle qualité, marquage [✓]/[⚠]/[✖], incertitudes en tête.

## Deux volets

1. **Recherche** : veille et états de l'art, bibliographie structurée par sujet, journal de recherche vivant.
2. **Notes de calcul** : structure traçable imposée (données sourcées → hypothèses → formules → calculs avec unités → marges → vérifications → conclusion → visa ingénieur), relecture critique de notes fournies, templates (RDM, pression, fatigue, boulonnage, levage, tiges de forage, cuvelage…), fiches reproductibles, code uniquement sur demande via `run_typescript`.

## Règles de fond

Sources publiques uniquement (normes API/ASME/ISO, ouvrages, fabricants). Rien de classifié/confidentiel. Sécurité industrielle, PI et conformité export. Toute réponse chiffrée porte l'avertissement : les chiffres doivent être revus par l'ingénieur (le Carnet informe, l'ingénieur décide).

## Complémentarité

`le-bureau` (même dépôt, déploiement `le-bureau`) répond aux questions techniques ponctuelles (conception, dimensionnement, matériaux, équipements sous pression, piping, machines tournantes, intégrité, maintenance). Le Carnet se concentre sur la tenue des recherches et des notes ; en cas de dimensionnement approfondi, même discipline de vérification ou orientation vers Le Bureau.

## Développement local

```bash
cd le_carnet
uv sync
uv run agents info        # vérifie l'entrypoint sans clé API
uv run --env-file .env agents chat   # chat local (nécessite MISTRAL_API_KEY)
```

## Déploiement

Le déploiement managé se fait depuis la racine du dépôt `pythaboc/mistral-orchestrator`, sur le commit poussé de la branche `vibe/le-carnet-agent-44997d`, avec `build_directory = "le_carnet"` (voir `deploy_workflow_deployment`). Le connecteur `web_search` n'a pas besoin de sign-in ; le déploiement est `hardened` car un connecteur tourne en OBO lors des sessions utilisateur.
