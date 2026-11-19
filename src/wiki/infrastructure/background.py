"""Tâches longues (transcription de PDF) lancées en arrière-plan, une à la fois : un petit ordinateur
(Raspberry Pi) n'en mène pas plusieurs de front sans manquer de mémoire."""

from __future__ import annotations

import contextvars
import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

_log = logging.getLogger("wiki")


class ThreadBackground:
    def __init__(self) -> None:
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="arriere-plan")

    def run(self, task: Callable[[], None]) -> None:
        # Avec le contexte de qui l'a lancée : l'écriture finale porte son nom dans l'historique.
        self._executor.submit(contextvars.copy_context().run, self._safely, task)

    @staticmethod
    def _safely(task: Callable[[], None]) -> None:
        try:
            task()
        except Exception:
            _log.exception("tâche en arrière-plan en échec")
