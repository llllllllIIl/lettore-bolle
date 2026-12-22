"""Le bolle caricate e la coda di invio, in un file SQLite."""

import hashlib
import sqlite3
from contextlib import closing
from pathlib import Path

from .modelli import Bolla

TABELLA = """
CREATE TABLE IF NOT EXISTS bolle (
    id        INTEGER PRIMARY KEY,
    impronta  TEXT NOT NULL UNIQUE,  -- sha256 del PDF: lo stesso file non entra due volte
    nome_file TEXT NOT NULL,
    pdf       BLOB NOT NULL,
    testo     TEXT NOT NULL,
    lettore   TEXT NOT NULL,
    dati      TEXT NOT NULL,         -- la bolla in JSON, con le correzioni di chi rivede
    stato     TEXT NOT NULL DEFAULT 'da_rivedere'
              CHECK (stato IN ('da_rivedere', 'in_coda', 'mandata', 'gia_presente')),
    messaggio TEXT NOT NULL DEFAULT ''
)
"""


class Archivio:
    def __init__(self, percorso: Path):
        percorso.parent.mkdir(parents=True, exist_ok=True)
        self.percorso = percorso
        self._esegui(TABELLA)

    def _esegui(self, sql: str, valori: tuple = ()) -> list[sqlite3.Row]:
        # Una connessione per operazione: il server web usa piu' thread e SQLite non le condivide.
        with closing(sqlite3.connect(self.percorso)) as db, db:
            db.row_factory = sqlite3.Row
            return db.execute(sql, valori).fetchall()

    def cerca_pdf(self, pdf: bytes) -> int | None:
        trovate = self._esegui("SELECT id FROM bolle WHERE impronta = ?", (impronta(pdf),))
        return trovate[0]["id"] if trovate else None

    def aggiungi(self, nome_file: str, pdf: bytes, testo: str, lettore: str, bolla: Bolla) -> int:
        self._esegui(
            "INSERT OR IGNORE INTO bolle (impronta, nome_file, pdf, testo, lettore, dati) VALUES (?, ?, ?, ?, ?, ?)",
            (impronta(pdf), nome_file, pdf, testo, lettore, bolla.model_dump_json()),
        )
        return self.cerca_pdf(pdf)

    def prendi(self, id: int) -> sqlite3.Row | None:
        trovate = self._esegui("SELECT * FROM bolle WHERE id = ?", (id,))
        return trovate[0] if trovate else None

    def elenco(self) -> list[sqlite3.Row]:
        return self._esegui("SELECT id, nome_file, testo, dati, stato, messaggio FROM bolle ORDER BY id DESC")

    # Lo stato di partenza sta dentro il WHERE: se due richieste arrivano insieme, la seconda
    # non trova piu' la bolla in quello stato e non cambia niente.

    def salva_revisione(self, id: int, bolla: Bolla, stato: str, messaggio: str = "") -> None:
        self._esegui(
            "UPDATE bolle SET dati = ?, stato = ?, messaggio = ? WHERE id = ? AND stato = 'da_rivedere'",
            (bolla.model_dump_json(), stato, messaggio, id),
        )

    def cambia_stato(self, id: int, da: str, a: str, messaggio: str = "") -> None:
        self._esegui("UPDATE bolle SET stato = ?, messaggio = ? WHERE id = ? AND stato = ?", (a, messaggio, id, da))

    def elimina(self, id: int) -> None:
        self._esegui("DELETE FROM bolle WHERE id = ? AND stato = 'da_rivedere'", (id,))


def impronta(pdf: bytes) -> str:
    return hashlib.sha256(pdf).hexdigest()
