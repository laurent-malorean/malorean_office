"""Un geste sur plusieurs fichiers (supprimer une entreprise, changer les colonnes d'un tableau…) : noté dans le journal des gestes
en cours avant d'être fait, oublié une fois fini. Chaque étape se refait sans dommage : interrompu, il est terminé au lancement
suivant (intents.py FinishIntents). Ses écritures, faites d'affilée par le même auteur, forment une seule version de l'historique."""

from __future__ import annotations

from collections.abc import Mapping

from wiki.application.ports import TrashEntry, WorkspaceRepository


def run_intent(repository: WorkspaceRepository, workspace: str, intent: Mapping[str, str], steps) -> TrashEntry | None:
    """Un geste sur plusieurs fichiers : noté, fait (steps(dépôt, workspace, geste), chaque étape refaite sans dommage), puis
    oublié ; s'il est interrompu, FinishIntents le termine au lancement suivant."""
    intent_id = repository.note_intent(workspace, intent)
    result = steps(repository, workspace, intent)
    repository.clear_intent(workspace, intent_id)
    return result
