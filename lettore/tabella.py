"""Gli articoli della bolla: mette insieme colonne.py, che trova la tabella, e articoli.py, che legge le righe."""

import re
from decimal import Decimal
from typing import NamedTuple

from .articoli import leggi_articoli
from .celle import Colonna, dividi_per_colonna, leggi_quantita
from .colonne import delimita, trova_tabelle
from .modelli import Riga
from .parole import NON_CONSEGNATI, RIGHE, SPESE
from .testo import FINE_PAGINA


class Tabelle(NamedTuple):
    righe: list[Riga]
    totale: Decimal | None  # il numero stampato sotto la colonna delle quantita'
    ordini: set[str]  # quello che c'e' nella colonna "Vs. ordine"
    linee: set[int]  # le linee con i titoli e con gli articoli
    inizio: int  # la prima linea della prima tabella


def leggi_tabelle(linee: list[str]) -> Tabelle:
    """Tutte le tabelle del documento, una dopo l'altra: di solito e' la stessa che continua."""
    tabelle = trova_tabelle(linee)
    tutte = Tabelle([], None, set(), set(), min((titoli for titoli, _, _ in tabelle), default=len(linee)))
    totale = None
    for n, (titoli, inizio, colonne) in enumerate(tabelle):
        tutte.linee.update(range(titoli, inizio))
        fine = tabelle[n + 1][0] if n + 1 < len(tabelle) else len(linee)
        if n + 1 < len(tabelle) and FINE_PAGINA in linee[inizio:fine]:
            fine = linee.index(FINE_PAGINA, inizio)  # nella pagina dopo c'e' prima l'intestazione del foglio
        sopra = next((linea for linea in reversed(linee[:titoli]) if linea.strip()), "")
        if re.search(NON_CONSEGNATI, sopra, re.IGNORECASE):
            continue
        colonne, corpo, dove = delimita(colonne, linee[inizio:fine])
        divise = [dividi_per_colonna(linea, colonne) for linea in corpo]
        # Una riga con zero pezzi consegnati e' merce che deve ancora arrivare.
        tutte.righe.extend(riga for riga in leggi_articoli(divise, dove)
                           if riga.quantita != 0 and not re.match(SPESE, riga.descrizione, re.IGNORECASE))
        tutte.ordini.update(valori[dove["ordine"]][2] for valori in divise if dove.get("ordine") in valori)
        con_la_quantita = [i for i, valori in enumerate(divise) if dove.get("quantita") in valori
                           and leggi_quantita(valori[dove["quantita"]][2]) is not None]
        tutte.linee.update(inizio + i for i, valori in enumerate(divise) if len(valori) > 2 or i in con_la_quantita)
        chiusura = linee[inizio + len(corpo)] if inizio + len(corpo) < fine else ""
        if (sotto := totale_sotto_le_quantita(chiusura, colonne, dove)) is not None:
            totale = sotto
    for riga in tutte.righe:
        if riga.codice_fornitore.endswith(("-", "/")):  # andato a capo a meta'
            riga.codice_fornitore = ""
    return tutte._replace(totale=totale)


def totale_sotto_le_quantita(linea: str, colonne: list[Colonna], dove: dict[str, int]) -> Decimal | None:
    if not re.search(rf"\btot(?:ale|\.)(?!.*\b(?:{RIGHE}|colli)\b)", linea, re.IGNORECASE):
        return None
    sotto = dividi_per_colonna(linea, colonne).get(dove.get("quantita"))
    return leggi_quantita(sotto[2]) if sotto else None
