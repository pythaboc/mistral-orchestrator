# veille-hebdo — cron qui lance l'agent managé `le-carnet`

Workflow (Mistral Workflows SDK v4) déployé en managé sous le nom **`veille-hebdo`** (`build_directory = "veille_hebdo"`). Chaque exécution ouvre une **session de l'agent managé `le-carnet`** (`agents.Agent.load_from(agent_name="le-carnet")`) avec une consigne de veille, attend la fin du tour, et retourne le résumé + le `session_id`.

## Pourquoi un workflow et pas un cron direct sur l'agent

Les agents gérés (Agents SDK) ne sont pas eux-mêmes des workflows enregistrables : `create_workflow_schedule` cible un **workflow**. Ce petit workflow sert donc de « pont cron → agent » : le schedule appelle le workflow, le workflow démarre la session `le-carnet`. La session, elle, est durable côté Mistral (reprise après crash, visible dans Studio → Agents gérés → Sessions).

## Workflow

- Nom enregistré : **`veille-hebdo-le-carnet`**
- Entrée (`VeilleInput`) : `agent_name` (défaut `le-carnet`), `sujet`, `consigne` (veille hebdo par défaut : normes API/ASME/ISO/DNV, publications RDM pétrolière, REX, fabricants — sources publiques, ≥ 2 sources croisées, source+date citées).
- Activité `lancer_session_veille` : `start_session(idempotency_key="veille-hebdo:<agent>:<semaine ISO>")` puis `session.run(...)` ; gère `agents.Busy` ; retourne `{agent, session_id, resume}`.
- Idempotence : la clé contient la semaine ISO, donc une réexécution dans la même semaine rejoue la même session au lieu d'en créer une nouvelle.

## Déploiement local

```bash
cd veille_hebdo
uv sync
python main.py          # worker local (lit MISTRAL_API_KEY injectée ou dans .env)
```

## Déploiement managé + schedule

```bash
# depuis la racine du dépôt, commit poussé sur la branche :
# deploy_workflow_deployment(deployment_name="veille-hebdo",
#                           github_url="https://github.com/pythaboc/mistral-orchestrator",
#                           revision=<sha>, build_directory="veille_hebdo", hardened=false)
# puis, après un run de test :
# create_workflow_schedule(workflow_identifier="veille-hebdo-le-carnet",
#                          deployment_name="veille-hebdo",
#                          schedule={input: {consigne: "..."},
#                                    cron_expressions: ["0 7 * * 1"],   # lundi 7h
#                                    time_zone_name: "Europe/Paris",
#                                    policy: {overlap: 1}})
```

Le run planifié s'exécute comme le compte de service du déploiement (`workflow_executor`) : il sait appeler l'API agents. Le connecteur `web_search` de `le-carnet` n'a pas de compte par utilisateur : en run planifié, il tourne comme le déploiement (clé Tavily du workspace), donc pas besoin de hardened ici.

## Test manuel d'une exécution

```bash
# API/SDK : POST /v1/workflows/veille-hebdo-le-carnet/execute {"input": {"consigne": "Test court..."}}
# ou via MCP : execute_workflow(workflow_identifier="veille-hebdo-le-carnet", deployment_name="veille-hebdo", input={...})
```
