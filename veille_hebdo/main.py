"""veille-hebdo — workflow planifié (cron Studio) qui exécute l'agent « le-carnet ».

Chaque exécution construit l'agent le-carnet **dans le processus worker** (même
définition que `le_carnet/main.py`, importée depuis le dépôt) et ouvre une session
avec la consigne de veille. Le résultat (résumé + session_id) est retourné comme
résultat du workflow.

Pourquoi l'agent en local et pas `Agent.load_from(agent_name="le-carnet")` :
le lookup par nom de l'API Sessions est scopé à l'application appelante
(mistral-agents-sdk-unified-harness) et ne voit pas l'agent déployé ; en revanche
un agent construit localement tourne dans le worker avec le token du compte de
service injecté (MISTRAL_SA_TOKEN_PATH), et le connecteur web_search utilise la
clé Tavily du workspace.
"""

import asyncio
import importlib.util
import os

from pydantic import BaseModel, Field

import mistralai.workflows as workflows

# En déploiement managé, la plateforme injecte un token de compte de service via
# MISTRAL_SA_TOKEN_PATH ; on l'expose comme MISTRAL_API_KEY pour le SDK agents.
_sa_path = os.environ.get("MISTRAL_SA_TOKEN_PATH")
if _sa_path and os.path.exists(_sa_path) and not os.environ.get("MISTRAL_API_KEY"):
    with open(_sa_path) as _fh:
        os.environ["MISTRAL_API_KEY"] = _fh.read().strip()

DEFAULT_CONSIGNE = """Fais la veille hebdomadaire en mécanique appliquée au secteur pétrolier (oil & gas).

Périmètre :
1. Normes et référentiels : nouvelles révisions ou publications de normes pertinentes (API, ASME, ISO, DNV, CEN) applicables aux équipements pétroliers (pression, piping, forage, structures).
2. Publications récentes : articles, conférences, rapports techniques sur la RDM appliquée au forage, à la production et aux équipements sous pression.
3. Retours d'expérience : incidents/REX industriels marquants du trimestre dans le secteur.
4. Fabricants : évolutions majeures de datasheets ou de gammes (pompes, vannes, équipements sous pression).

Règles (identiques à celles de l'agent le-carnet) :
- Sources publiques UNIQUEMENT ; rien de classifié ou propriétaire.
- Recouper chaque information par au moins 2 sources indépendantes ; citer source et date.
- Distinguer « source primaire » (norme, datasheet officielle, organisme technique) et « source secondaire » (forum, blog, IA).
- Signaler explicitement ce qui est introuvable plutôt que d'inventer.

Restitution :
1. Synthèse exécutive (5 à 10 lignes).
2. Tableau des trouvailles : sujet / information clé / source / date / niveau de confiance.
3. Points de vigilance et risques.
4. Questions ouvertes pour la semaine prochaine.
5. Avertissement final : résultats à revoir et valider par l'ingénieur (le Carnet informe, l'ingénieur décide).
"""


class VeilleInput(BaseModel):
    """Entrée du workflow : le schedule cron transmet ce payload à chaque exécution."""

    sujet: str = Field(default="Mécanique appliquée au secteur pétrolier (oil & gas)")
    consigne: str = Field(default=DEFAULT_CONSIGNE, description="Message envoyé à l'agent pour cette veille.")


def _load_carnet_agent():
    """Importe la définition de l'agent le-carnet depuis ../le_carnet/main.py (dépôt)."""
    here = os.path.dirname(os.path.abspath(__file__))
    for candidate in (os.path.join(here, "..", "le_carnet", "main.py"), "/app/le_carnet/main.py"):
        if os.path.exists(candidate):
            spec = importlib.util.spec_from_file_location("le_carnet_main", candidate)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module.agent
    raise RuntimeError("le_carnet/main.py introuvable : déployer avec build_directory = racine du dépôt")


@workflows.activity()
async def lancer_session_veille(sujet: str, consigne: str) -> dict:
    """Construit l'agent le-carnet dans le worker et ouvre une session de veille.

    Tourne dans une activité (pas dans le workflow) : le bac à sable Temporal
    interdit datetime.now() dans le code workflow, seule l'activité peut le faire.
    """
    from datetime import datetime, timezone

    from mistralai import agents

    semaine = datetime.now(timezone.utc).strftime("%G-W%V")
    message = f"[Veille hebdomadaire — {sujet} — semaine {semaine}]\n{consigne}"
    idempotency_key = f"veille-hebdo:le-carnet:{semaine}"

    agent = _load_carnet_agent()
    session = await agent.start_session(idempotency_key=idempotency_key)
    state = await session.run(message, idempotency_key=f"{idempotency_key}:run")
    if isinstance(state, agents.Busy):  # un autre tour tournait déjà : on attend le nôtre
        state = await state.turn.result()
    text = getattr(state, "text", None) or repr(state)
    session_id = getattr(session, "id", None) or getattr(state, "session_id", None)
    return {
        "agent": "le-carnet",
        "session_id": session_id,
        "semaine": semaine,
        "resume": text,
    }


@workflows.workflow.define(name="veille-hebdo-le-carnet")
class VeilleHebdoLeCarnet:
    @workflows.workflow.entrypoint
    async def run(self, input: VeilleInput) -> dict:
        # Le code workflow doit rester déterministe : tout l'appel agent vit dans l'activité.
        return await lancer_session_veille(input.sujet, input.consigne)


if __name__ == "__main__":
    asyncio.run(workflows.run_worker([VeilleHebdoLeCarnet]))
