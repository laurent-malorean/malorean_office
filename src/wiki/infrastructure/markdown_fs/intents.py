"""Le journal des gestes en cours d'un workspace (port Intents) : <workspace>/.intentions-en-cours.json, hors du wiki
et de son historique, comme le journal d'un déplacement. Un geste noté y reste jusqu'à ce qu'il soit effacé : un geste
interrompu par un arrêt du wiki s'y retrouve au lancement suivant."""

from __future__ import annotations

import json
import uuid
from collections.abc import Mapping

from wiki.infrastructure.markdown_fs.files import WikiFiles, _write_atomically

_JOURNAL = ".intentions-en-cours.json"


class IntentFiles(WikiFiles):
    def note_intent(self, workspace: str, intent: Mapping[str, str]) -> str:
        intent_id = uuid.uuid4().hex
        with self._write_lock_of(workspace):
            intents = self._intents(workspace)
            intents[intent_id] = dict(intent)
            self._save_intents(workspace, intents)
        return intent_id

    def pending_intents(self, workspace: str) -> list[tuple[str, dict[str, str]]]:
        return list(self._intents(workspace).items())

    def clear_intent(self, workspace: str, intent_id: str) -> None:
        with self._write_lock_of(workspace):
            intents = self._intents(workspace)
            intents.pop(intent_id, None)
            self._save_intents(workspace, intents)

    def _intents_file(self, workspace: str):
        return self._workspace_dir(workspace).parent / _JOURNAL

    def _intents(self, workspace: str) -> dict[str, dict[str, str]]:
        path = self._intents_file(workspace)
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}

    def _save_intents(self, workspace: str, intents: dict) -> None:
        path = self._intents_file(workspace)
        if intents:
            _write_atomically(path, json.dumps(intents, ensure_ascii=False))
        elif path.exists():
            path.unlink()
