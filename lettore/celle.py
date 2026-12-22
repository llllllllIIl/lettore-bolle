"""Le celle di una linea: dove stanno, in quale colonna cadono e che cosa sembrano (codice, quantita', nota)."""

import re
from collections.abc import Callable
from decimal import Decimal
from itertools import pairwise
from math import inf
from operator import itemgetter

from .parole import CONTINUA, FORSE_NOTE, NOTE, UNITA
from .valori import NUMERO, leggi_numero

Cella = tuple[int, int, str]  # inizio, fine e testo
Colonna = tuple[str, int, int]  # che cosa contiene, inizio e fine
Valori = dict[int, Cella]  # le celle di una linea, ognuna con la sua colonna; vuoto se la linea e' vuota

# Le colonne che non sono numeri.
PAROLE = {"codice", "altro codice", "descrizione", "codice e descrizione", "articolo", "materiale"}


def celle(linea: str) -> list[Cella]:
    """Inizio, fine e testo di ogni cella. Due spazi di fila separano una cella dall'altra."""
    return [(m.start(), m.end(), m.group()) for m in re.finditer(r"\S+(?: \S+)*", linea)]


def distanza(uno: tuple[int, int], altro: tuple[int, int]) -> int:
    """Quanti caratteri separano due celle in orizzontale. Se si sovrappongono e' negativa."""
    return max(uno[0] - altro[1], altro[0] - uno[1])


def dividi_per_colonna(linea: str, colonne: list[Colonna]) -> Valori:
    """Mette ogni cella nella sua colonna, tenendo l'ordine da sinistra a destra.

    Tra tutti i modi possibili sceglie quello che costa meno, cioe' con le celle piu' vicine ai titoli. Due celle
    nella stessa colonna si uniscono: "40 12,50" non e' un numero e viene segnalato, mentre tenerne una sola
    vorrebbe dire scegliere a caso tra quantita' e prezzo.
    """
    trovate = celle(linea)
    costo = itemgetter(0)
    # Si aggiunge una cella alla volta. Per ogni colonna si tiene solo il modo che costa meno tra quelli in cui
    # l'ultima cella sta li': quanto costa, e in quale colonna sta ogni cella.
    migliori: list[tuple[float, tuple[int, ...]]] = [(inf, ())] * len(colonne)
    for n, cella in enumerate(trovate):
        nuovi = []
        a_sinistra = (inf if n else 0.0, ())  # il migliore con la cella di prima in una colonna piu' a sinistra
        unire = costo_per_unire(cella[2])
        for i, colonna in enumerate(colonne):
            finora, scelte = migliori[i]
            finora, scelte = min(a_sinistra, (finora + unire(colonna[0]), scelte), key=costo)
            nuovi.append((finora + costo_della_distanza(cella, colonna), (*scelte, i)))
            a_sinistra = min(a_sinistra, migliori[i], key=costo)
        migliori = nuovi
    valori: Valori = {}
    for i, (inizio, fine, testo) in zip(min(migliori, key=costo)[1], trovate):
        valori[i] = (valori[i][0], fine, f"{valori[i][2]} {testo}") if i in valori else (inizio, fine, testo)
    return valori


def costo_della_distanza(cella: Cella, colonna: Colonna) -> float:
    """I numeri stanno sotto il loro titolo, le parole possono allargarsi: per loro la distanza conta meno."""
    nome, inizio, fine = colonna
    lontano = distanza(cella[:2], (inizio, fine))
    if lontano <= 0:  # si sovrappongono: a parita' di tutto, meglio dove si sovrappongono di piu'
        return 0.001 * lontano
    return lontano if e_larga(nome) else 3 * lontano


def costo_per_unire(testo: str) -> Callable[[str], int]:
    """Quanto costa mettere questa cella nella stessa colonna di quella prima: dipende da che colonna e'."""
    if leggi_quantita(testo) is not None:
        return lambda nome: 100 if e_larga(nome) else 6
    if re.fullmatch(UNITA, testo, re.IGNORECASE):  # "PZ" non e' il seguito della descrizione
        return lambda nome: 100
    return lambda nome: 12 if nome == "descrizione" else 100


def e_larga(nome: str) -> bool:
    return nome in PAROLE or nome == "ignota"


def leggi_quantita(testo: str) -> Decimal | None:
    """Un numero, anche con l'unita' di misura accanto: '40', '12,50 m', 'PZ 100'."""
    forma = rf"(?:{UNITA}\s+)?({NUMERO})(?:\s*{UNITA}|\s+[^\W\d_]{{1,5}}\.?)?"
    numero = re.fullmatch(forma, testo.strip(), re.IGNORECASE)
    return leggi_numero(numero.group(1)) if numero else None


def sembra_un_codice(testo: str) -> bool:
    """'LA304-15', 'OR 3062', 'KV 60 5471', 'PASTA-DEC'. Un numero corto e' una posizione o una quantita'."""
    if leggi_quantita(testo) is not None:
        return re.fullmatch(r"\d{5,}|\d+\.\d{1,2}", testo) is not None
    parole = testo.split()
    if len(parole) == 1:
        return len(testo) > 3 and re.search(r"\d|[A-Z]{2}", testo) is not None
    return any(re.search(r"\d", p) for p in parole) and all(re.search(r"\d", p) or len(p) <= 3 for p in parole)


def e_una_posizione(testi: list[str]) -> bool:
    """1, 2, 3... oppure 10, 20, 30... non sono codici e nemmeno quantita'."""
    numeri = [int(testo) for testo in testi if re.fullmatch(r"\d{1,4}", testo)]
    return bool(numeri) and len(numeri) == len(testi) and numeri[0] in (1, 10) \
        and all(dopo - prima == numeri[0] for prima, dopo in pairwise(numeri))


def quasi_tutti(testi: list[str], prova) -> bool:
    return bool(testi) and sum(bool(prova(testo)) for testo in testi) >= 0.8 * len(testi)


def e_una_nota(testo: str, descrizione: str) -> bool:
    """Sotto l'articolo c'e' il seguito della descrizione oppure un'annotazione: lotto, colata, ordine..."""
    if re.match(NOTE, testo.lstrip("(*- "), re.IGNORECASE) or re.fullmatch(r"\((?:\S+ ){3,}\S+\)", testo):
        return True
    if re.search(CONTINUA, descrizione, re.IGNORECASE):
        return False
    if descrizione and re.match(r"[^\d:]{3,30}:", testo):  # "Colore: grigio"
        return True
    return cambia_stile(descrizione, testo) or re.match(FORSE_NOTE, testo, re.IGNORECASE) is not None


def cambia_stile(prima: str, dopo: str) -> bool:
    """Una descrizione tutta maiuscola non va avanti in minuscolo. "25x25" e "mm" non contano."""
    return bool(re.search(r"[A-Z]{3}", prima) and prima == prima.upper() and re.search(r"[a-zà-ù]{4}", dopo))
