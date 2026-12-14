# veille-hebdo — cron qui exécute l'agent `le-carnet`

Workflow (Mistral Workflows SDK) déployé en managé sous le nom **`veille-hebdo`**. Chaque exécution construit l'agent **le-carnet dans le processus worker** (définition importée depuis `le_carnet/main.py` à la racine du dépôt — build context = racine) et ouvre une session avec une consigne de veille ; le résumé est le résultat du workflow.

## Pourquoi l'agent en local plutôt que `Agent.load_from(agent_name="le-carnet")`

L'API Sessions (`POST /v2/agents/sessions`) résout un nom d'agent dans l'application de l'appelant (`mistral-agents-sdk-unified-harness`) : un run de workflow (compte de service) ne voit pas l'agent déployé par nom (erreur 400 « Unknown agent name »). En revanche, un agent construit localement avec `agents.Agent(...)` tourne dans le worker du workflow, authentifié par le token de compte de service injecté (`MISTRAL_SA_TOKEN_PATH`, exposé en `MISTRAL_API_KEY`), et le connecteur `web_search` utilise la clé Tavily du workspace. L'agent déployé `le-carnet` reste utilisable interactivement (Studio / Le Chat) ; le cron exécute la même définition d'agent dans le worker.

## Workflow

- Nom enregistré : **`veille-hebdo-le-carnet`**
- Entrée (`VeilleInput`) : `sujet`, `consigne` (veille hebdo par défaut : normes API/ASME/ISO/DNV, publications RDM pétrolière, REX, fabricants — sources publiques, ≥ 2 sources croisées, source+date citées).
- Activité `lancer_session_veille` : construit l'agent via `_load_carnet_agent()` (import de `../le_carnet/main.py`), `start_session(idempotency_key="veille-hebdo:le-carnet:<semaine ISO>")` puis `session.run(...)` ; gère `agents.Busy` ; retourne `{agent, session_id, semaine, resume}`. `datetime.now()` est calculé dans l'activité car le bac à sable Temporal l'interdit dans le code workflow.
- Idempotence : la clé contient la semaine ISO — une réexécution dans la même semaine rejoue la même session.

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
#                           revision=<sha>,
#                           build_directory=".",            # racine : le worker importe ../le_carnet
#                           dockerfile_path="veille_hebdo/Dockerfile",
#                           hardened=false)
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
