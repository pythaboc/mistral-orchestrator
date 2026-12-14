"""veille-hebdo — workflow planifié (cron Studio) qui ouvre une session de l'agent managé « le-carnet ».

Usage :
    - déploiement managé « veille-hebdo » (build_directory = "veille_hebdo"), worker `python main.py` ;
    - schedule cron créé avec create_workflow_schedule sur le workflow "veille-hebdo-le-carnet" ;
    - chaque exécution démarre une session de l'agent déployé `le-carnet`
      (agents.Agent.load_from(agent_name=...)) avec la consigne de veille, et retourne le résumé.
"""

import asyncio

from pydantic import BaseModel, Field

import mistralai.workflows as workflows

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

    agent_name: str = Field(default="le-carnet", description="Nom de l'agent managé déployé à appeler.")
    sujet: str = Field(default="Mécanique appliquée au secteur pétrolier (oil & gas)")
    consigne: str = Field(default=DEFAULT_CONSIGNE, description="Message envoyé à l'agent pour cette veille.")


@workflows.activity()
async def lancer_session_veille(agent_name: str, sujet: str, consigne: str) -> dict:
    """Ouvre une session sur l'agent déployé et attend la fin du tour.

    Tourne dans une activité (pas dans le workflow) : le bac à sable Temporal
    interdit datetime.now() dans le code workflow, seule l'activité peut le faire.
    """
    from datetime import datetime, timezone
    import os

    from mistralai import agents

    semaine = datetime.now(timezone.utc).strftime("%G-W%V")
    message = f"[Veille hebdomadaire — {sujet} — semaine {semaine}]\n{consigne}"
    idempotency_key = f"veille-hebdo:{agent_name}:{semaine}"

    # En déploiement managé, la plateforme injecte un token de compte de service
    # via MISTRAL_SA_TOKEN_PATH ; en local, on retombe sur MISTRAL_API_KEY.
    sa_path = os.environ.get("MISTRAL_SA_TOKEN_PATH")
    api_key = None
    if sa_path and os.path.exists(sa_path):
        with open(sa_path) as fh:
            api_key = fh.read().strip()
    if not api_key:
        api_key = os.environ.get("MISTRAL_API_KEY")
    client = agents.Client(api_key=api_key) if api_key else None

    agent = agents.Agent.load_from(agent_name=agent_name, client=client)  # suit les redéploiements
    session = await agent.start_session(idempotency_key=idempotency_key)
    state = await session.run(message, idempotency_key=f"{idempotency_key}:run")
    if isinstance(state, agents.Busy):  # un autre tour tournait déjà : on attend le nôtre
        state = await state.turn.result()
    text = getattr(state, "text", None) or repr(state)
    session_id = getattr(session, "id", None) or getattr(state, "session_id", None)
    return {
        "agent": agent_name,
        "session_id": session_id,
        "semaine": semaine,
        "resume": text,
    }


@workflows.workflow.define(name="veille-hebdo-le-carnet")
class VeilleHebdoLeCarnet:
    @workflows.workflow.entrypoint
    async def run(self, input: VeilleInput) -> dict:
        # Le code workflow doit rester déterministe : tout l'appel agent vit dans l'activité.
        return await lancer_session_veille(input.agent_name, input.sujet, input.consigne)


if __name__ == "__main__":
    asyncio.run(workflows.run_worker([VeilleHebdoLeCarnet]))
