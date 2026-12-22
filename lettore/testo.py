"""Dal PDF al testo, mantenendo le colonne al loro posto.

In un PDF non ci sono parole ne' tabelle: ci sono lettere, ognuna con la sua posizione sul foglio.
Qui le lettere vicine tornano a essere parole, e le parole vicine una cella.
"""

import re
import subprocess
import sys
import unicodedata
from io import BytesIO
from typing import NamedTuple

import pdfplumber
from pypdf import PdfReader

from .impostazioni import RADICE
from .modelli import ErroreLettura

FINE_PAGINA = "\f"  # il carattere "salto pagina": i controlli lo usano per ritrovare le pagine
ILLEGGIBILE = "Il file non è un PDF leggibile, oppure è protetto."
NON_LETTO = 3  # il codice di uscita quando al posto del testo c'e' il motivo
PAGINE_MASSIME = 20
# Un PDF di pochi KB puo' contenere milioni di scritte e tenere occupato il programma per minuti.
# Una bolla vera sta molto sotto questi limiti.
ISTRUZIONI_MASSIME = 1_000_000  # byte di comandi di stampa, in tutto il documento
LETTERE_MASSIME = 100_000  # byte di testo, che e' la parte lenta: una bolla di tre pagine ne ha circa 10.000
CELLE_MASSIME = 40  # su una linea
RICHIAMO = rb"/([^\s/<>\[\]()]+)\s+Do\b"  # "stampa qui il modulo con questo nome"
LINEA_MASSIMA = 1_000  # caratteri
LINEE_MASSIME = 1_000  # in tutto il documento
TEMPO_MASSIMO = 10  # secondi: una bolla normale ne chiede meno di uno

# Distanze tra due lettere, in proporzione all'altezza del carattere.
STESSA_PAROLA = 0.15
STESSA_CELLA = 0.4  # senza uno spazio scritto nel PDF
UNO_SPAZIO = 0.8  # con uno spazio scritto: a caratteri fissi e' largo 0,6
# E tra due linee. Dentro una cella la distanza normale e' circa 1,2, ma qualche foglio arriva a 1,8.
FORSE_STACCATE = 1.45
STACCATE = 1.95
LONTANE = 3.6
SCRITTA_GRANDE = 1.25  # rispetto al resto della pagina


class CellaSulFoglio(NamedTuple):
    """Una cella del foglio: dove comincia, dove finisce, che cosa c'e' scritto e quanto e' grande."""
    x0: float
    x1: float
    testo: str
    corpo: float


def estrai_con_limite(pdf: bytes) -> str:
    """Come estrai_testo, ma in un processo a parte che si puo' fermare.

    I limiti qui sopra non bastano: in un PDF anche un font puo' essere scritto apposta per non finire mai.
    """
    try:
        esito = subprocess.run([sys.executable, "-m", __name__], input=pdf, capture_output=True, cwd=RADICE,
                               timeout=TEMPO_MASSIMO)
    except subprocess.TimeoutExpired as errore:
        raise ErroreLettura("Il PDF è troppo pesante da leggere: non sembra una bolla.") from errore
    scritto = esito.stdout.decode("utf-8")
    if esito.returncode:
        raise ErroreLettura(scritto if esito.returncode == NON_LETTO else ILLEGGIBILE)
    return scritto


def estrai_testo(pdf: bytes) -> str:
    """Il testo del PDF con ogni cella al suo posto: quello che e' incolonnato sul foglio lo e' anche qui."""
    try:
        controlla_misure(pdf)
        with pdfplumber.open(BytesIO(pdf)) as documento:
            pagine = [leggi_pagina(pagina) for pagina in documento.pages]
            if max(len(celle) for linee in pagine for celle in [[], *linee]) > CELLE_MASSIME:
                raise ErroreLettura("Il PDF ha righe divise in troppi pezzi: non sembra una bolla.")
            testo = FINE_PAGINA.join(scrivi_pagina(linee, quanto_vale_un_carattere(pagine)) for linee in pagine)
    except ErroreLettura:
        raise
    except Exception as errore:  # un file rovinato puo' far sollevare errori di ogni tipo
        raise ErroreLettura(ILLEGGIBILE) from errore
    if not testo.strip():
        raise ErroreLettura(
            "Il PDF non contiene testo dritto: probabilmente è una scansione, oppure la pagina è girata.")
    if max(len(linea) for linea in testo.splitlines()) > LINEA_MASSIMA:
        raise ErroreLettura("Il PDF ha righe di testo troppo lunghe: non sembra una bolla.")
    if testo.count("\n") > LINEE_MASSIME:
        raise ErroreLettura(f"Il PDF ha più di {LINEE_MASSIME} linee di testo: non sembra una bolla.")
    # Un carattere rovinato nel PDF puo' diventare mezzo carattere Unicode, che non si riesce a salvare.
    return testo.encode("utf-8", "replace").decode("utf-8")


def controlla_misure(pdf: bytes) -> None:
    pagine = PdfReader(BytesIO(pdf)).pages
    if len(pagine) > PAGINE_MASSIME:
        raise ErroreLettura(f"Il PDF ha più di {PAGINE_MASSIME} pagine: non sembra una bolla.")
    gia_pesati: dict[int, tuple[int, int]] = {}
    pesi = [pesa(pagina.get_contents(), pagina.get("/Resources"), (), gia_pesati) for pagina in pagine]
    if sum(istruzioni for istruzioni, _ in pesi) > ISTRUZIONI_MASSIME \
            or sum(lettere for _, lettere in pesi) > LETTERE_MASSIME:
        raise ErroreLettura("Il PDF contiene troppi elementi: non sembra una bolla.")


def pesa(contenuto, risorse, aperti: tuple, gia_pesati: dict[int, tuple[int, int]]) -> tuple[int, int]:
    """Quanti byte di istruzioni e di lettere verranno stampati, contando ogni volta i moduli richiamati.

    Un modulo si conta tutte le volte ma si pesa una volta sola, altrimenti sarebbe lento anche questo controllo.
    """
    if contenuto is None:  # una pagina vuota
        return 0, 0
    istruzioni = contenuto.get_data()
    totale, lettere = len(istruzioni), conta_lettere(istruzioni)
    moduli = (risorse.get_object() if risorse else {}).get("/XObject", {})
    richiami = re.findall(RICHIAMO, istruzioni)
    for nome in set(richiami):
        modulo = moduli.get_object().get("/" + nome.decode("latin-1")) if moduli else None
        modulo = modulo.get_object() if modulo is not None else None
        if modulo is None or modulo.get("/Subtype") != "/Form":  # un'immagine
            continue
        if len(aperti) > 5 or any(modulo is altro for altro in aperti):  # un modulo che richiama se stesso
            return ISTRUZIONI_MASSIME + 1, 0
        if id(modulo) not in gia_pesati:
            gia_pesati[id(modulo)] = pesa(modulo, modulo.get("/Resources", risorse), (*aperti, modulo), gia_pesati)
        suo, sue = gia_pesati[id(modulo)]
        quante = richiami.count(nome)
        totale, lettere = totale + quante * suo, lettere + quante * sue
    return totale, lettere


def conta_lettere(istruzioni: bytes) -> int:
    """Il testo dentro un PDF si scrive (Vite) oppure <56697465>. Tra parentesi ci possono stare altre parentesi."""
    lettere = sum(len(scritta) // 2 for scritta in re.findall(rb"<([0-9A-Fa-f\s]+)>", istruzioni))
    aperte = inizio = 0
    for segno in re.finditer(rb"\\.|[()]", istruzioni, re.DOTALL):
        if segno.group() == b"(":
            inizio = inizio if aperte else segno.end()
            aperte += 1
        elif segno.group() == b")" and aperte:
            aperte -= 1
            lettere += 0 if aperte else segno.start() - inizio
    return lettere if not aperte else lettere + len(istruzioni) - inizio


def leggi_pagina(pagina) -> list[list[CellaSulFoglio]]:
    """Le linee del foglio dall'alto in basso, ognuna divisa in celle.

    Le linee vuote separano i blocchi: una dove c'e' un po' di spazio in piu', due dove ce n'e' di piu' o
    c'e' una riga disegnata, tre dove il foglio e' proprio vuoto.
    """
    lettere = [l for l in pagina.chars if l["upright"] and l["size"] > 0]  # senza le scritte girate sul margine
    lettere.sort(key=altezza, reverse=True)
    linee: list[list[dict]] = []
    for lettera in lettere:
        prima = linee[-1][0] if linee else None
        if prima and altezza(prima) - altezza(lettera) <= 0.25 * min(prima["size"], lettera["size"]):
            linee[-1].append(lettera)
        else:
            linee.append([lettera])
    divise = [(linea[0], celle) for linea in linee if (celle := dividi_in_celle(linea))]
    unisci_scritte_grandi(divise)
    bordi = sorted((b for b in pagina.edges if b["orientation"] == "h"), key=lambda b: b["top"], reverse=True)
    scritte, sopra = [], None
    for prima, celle in divise:
        if not celle:
            continue
        if sopra:
            tra_le_due = []
            while bordi and bordi[-1]["top"] < meta(prima):
                tra_le_due.append(bordi.pop())
            distanza = (altezza(sopra) - altezza(prima)) / prima["size"]
            riga_disegnata = any(meta(sopra) < b["top"] and b["x0"] < celle[-1].x1 and b["x1"] > celle[0].x0
                                 for b in tra_le_due)
            vuote = (distanza > FORSE_STACCATE) + (distanza > STACCATE) + (distanza > LONTANE)
            scritte += [[]] * (max(vuote, 2) if riga_disegnata else vuote)
        scritte.append(celle)
        sopra = prima
    return scritte


def altezza(lettera: dict) -> float:
    """L'altezza sul foglio della riga su cui poggia la lettera. Cresce verso l'alto."""
    return lettera["matrix"][5]


def meta(lettera: dict) -> float:
    """Dove sta il centro di una lettera, contando dal bordo in alto."""
    return (lettera["top"] + lettera["bottom"]) / 2


def dividi_in_celle(lettere: list[dict]) -> list[CellaSulFoglio]:
    celle: list[CellaSulFoglio] = []
    spazio = False
    prima = None
    for lettera in sorted(lettere, key=lambda l: l["x0"]):
        # Il grassetto finto e' la stessa lettera stampata due volte, quasi nello stesso punto.
        if prima and lettera["text"] == prima["text"] and lettera["x0"] - prima["x0"] < 0.1 * lettera["size"]:
            continue
        prima = lettera
        if lettera["text"].isspace():
            spazio = True
            continue
        testo = lettera["text"]
        if "\ufb00" <= testo <= "\ufb06":  # certi caratteri stampano "ff", "fi" e "fl" come un segno solo
            testo = unicodedata.normalize("NFKC", testo)
        if celle:
            cella = celle[-1]
            vuoto = (lettera["x0"] - cella.x1) / lettera["size"]
            if vuoto <= (UNO_SPAZIO if spazio else STESSA_CELLA):
                separa = " " if spazio or vuoto > STESSA_PAROLA else ""
                celle[-1] = cella._replace(x1=lettera["x1"], testo=cella.testo + separa + testo)
                spazio = False
                continue
        celle.append(CellaSulFoglio(lettera["x0"], lettera["x1"], testo, lettera["size"]))
        spazio = False
    return celle


def unisci_scritte_grandi(divise: list[tuple[dict, list[CellaSulFoglio]]]) -> None:
    """Il nome della ditta, in grande, puo' andare a capo: e' una scritta sola anche se accanto c'e' altro testo."""
    corpi = sorted(cella.corpo for _, celle in divise for cella in celle)
    for i, (linea, celle) in enumerate(divise):
        for n, cella in enumerate(celle):
            if cella.corpo < SCRITTA_GRANDE * corpi[len(corpi) // 2]:
                continue
            for linea_sotto, celle_sotto in divise[i + 1:i + 8]:
                if altezza(linea) - altezza(linea_sotto) > FORSE_STACCATE * cella.corpo:
                    break
                seguito = next((altra for altra in celle_sotto if abs(altra.corpo - cella.corpo) < 0.1
                                and altra.x0 < cella.x1 and altra.x1 > cella.x0), None)
                if seguito:
                    celle_sotto.remove(seguito)
                    cella = celle[n] = cella._replace(testo=f"{cella.testo} {seguito.testo}")
                    linea = linea_sotto


def quanto_vale_un_carattere(pagine: list[list[list[CellaSulFoglio]]]) -> float:
    """Uguale per tutte le pagine, cosi' le colonne restano allineate. E' poco, cosi' il testo ci sta sempre."""
    larghezze = sorted((cella.x1 - cella.x0) / len(cella.testo)
                       for pagina in pagine for linea in pagina for cella in linea if len(cella.testo) > 3)
    return max(larghezze[len(larghezze) // 10], 1) if larghezze else 5


def scrivi_pagina(linee: list[list[CellaSulFoglio]], passo: float) -> str:
    return "\n".join(scrivi_linea(celle, passo) for celle in linee)


def scrivi_linea(celle: list[CellaSulFoglio], passo: float) -> str:
    linea = ""
    for x0, x1, testo, _ in celle:
        # I numeri di solito sono allineati a destra, il resto a sinistra: si tiene fermo quel bordo.
        colonna = round(x1 / passo) - len(testo) if re.fullmatch(r"[\d.,]+", testo) else round(x0 / passo)
        linea = linea.ljust(max(colonna, len(linea) + 2 if linea else 0)) + testo
    return linea


if __name__ == "__main__":  # il processo a parte di estrai_con_limite
    try:
        sys.stdout.buffer.write(estrai_testo(sys.stdin.buffer.read()).encode("utf-8"))
    except ErroreLettura as motivo:
        sys.stdout.buffer.write(str(motivo).encode("utf-8"))
        sys.exit(NON_LETTO)
