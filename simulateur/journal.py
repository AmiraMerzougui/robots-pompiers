"""Journal des événements, affiché par la vue graphique ou par la console."""
from __future__ import annotations

import logging
from typing import Callable

# info : affectations et changements d'état ; debug : détail du protocole.
journal = logging.getLogger("simulateur")


class JournalVers(logging.Handler):
    """Transmet chaque message du journal à une fonction."""

    def __init__(self, ecrire: Callable[[str], None]) -> None:
        super().__init__()
        self._ecrire = ecrire

    def emit(self, record: logging.LogRecord) -> None:
        self._ecrire(record.getMessage())
