"""Dalle linee della tabella, gia' divise in colonne, agli articoli.

Un articolo puo' stare su piu' linee: la descrizione va a capo, sotto ci sono il lotto o altre annotazioni.
"""

import re
from itertools import groupby

from .celle import Valori, cambia_stile, e_una_nota, leggi_quantita, sembra_un_codice
from .modelli import Riga
from .parole import CODICE_SOTTO, CON_I_DECIMALI


def leggi_articoli(divise: list[Valori], dove: dict[str, int]) -> list[Riga]:
    """Divide la tabella dove ci sono linee vuote, finche' in ogni blocco resta un articolo solo."""
    if "quantita" in dove:
        divise = sistema_le_migliaia(divise, dove["quantita"])
    righe = []
    for lontano in spezza(divise, 3):
        for blocco in dividi_in_blocchi(lontano, 2, dove):
            for pezzo in dividi_in_blocchi(blocco, 1, dove) if quanti_articoli(blocco, dove) > 1 else [blocco]:
                pezzo = [valori for valori in pezzo if valori]
                if quanti_articoli(pezzo, dove) > 1:
                    righe += leggi_righe_fitte(pezzo, dove)
                elif articolo := leggi_blocco(pezzo, dove):
                    righe.append(articolo)
    return righe


def dividi_in_blocchi(divise: list[Valori], vuote: int, dove: dict[str, int]) -> list[list[Valori]]:
    """Sui moduli prestampati anche il seguito di una descrizione sta su una riga sua: si riattacca all'articolo.

    Se pero' altre descrizioni vanno a capo senza staccarsi, un testo staccato e' un'altra cosa.
    """
    pezzi = spezza(divise, vuote)
    testo = dove.get("descrizione")
    attaccate = any(leggi_blocco(pezzo, dove) and sum(testo in valori for valori in pezzo) > 1 for pezzo in pezzi)
    blocchi: list[list[Valori]] = []
    aperto = False  # l'ultimo articolo puo' ancora continuare
    for pezzo in pezzi:
        if leggi_blocco(pezzo, dove):
            blocchi.append(pezzo)
            aperto = True
        elif aperto and not attaccate and e_il_seguito(pezzo, blocchi[-1], testo):
            blocchi[-1] = blocchi[-1] + pezzo
        else:
            aperto = False
    return blocchi


def e_il_seguito(pezzo: list[Valori], blocco: list[Valori], colonna: int | None) -> bool:
    prima, dopo = ([valori[colonna] for valori in linee if colonna in valori] for linee in (blocco, pezzo))
    if not prima or not dopo:
        return False
    if len(prima) == 1 and sembra_un_codice(prima[0][2]):  # finora c'e' solo il codice
        return not e_una_nota(dopo[0][2], "")
    frase_nuova = re.match(r"[A-ZÀ-Ù][a-zà-ù]{2}", dopo[0][2])
    return abs(dopo[0][0] - prima[0][0]) <= 3 and not frase_nuova and not e_una_nota(dopo[0][2], prima[-1][2])


def spezza(divise: list[Valori], vuote: int) -> list[list[Valori]]:
    """Divide dove ci sono almeno tante linee vuote di fila."""
    blocchi: list[list[Valori]] = [[]]
    for pieno, gruppo in groupby(divise, bool):
        linee = list(gruppo)
        if pieno or len(linee) < vuote:
            blocchi[-1] += linee
        else:
            blocchi.append([])
    return [blocco for blocco in blocchi if any(blocco)]


def quanti_articoli(blocco: list[Valori], dove: dict[str, int]) -> int:
    return sum(leggi_articolo(valori, dove) is not None for valori in blocco)


def leggi_blocco(blocco: list[Valori], dove: dict[str, int]) -> Riga | None:
    """Un articolo solo, con il codice, la descrizione e la quantita' ad altezze anche diverse.

    Succede con le celle centrate in verticale, quando la descrizione va a capo.
    """
    def colonna(nome: str) -> list[str]:
        return [valori[dove[nome]][2] for valori in blocco if dove.get(nome) in valori]

    blocco = riporta_sotto_la_descrizione(blocco, dove)
    codici, testi = colonna("codice"), colonna("descrizione")
    if testi and dove.get("codice") == dove.get("descrizione"):
        codici, testi = stacca_il_codice(testi)
    if len(testi) > 1 and len(blocco[0]) == 1 and cambia_stile(testi[0], testi[1]) and not e_una_nota(testi[1], ""):
        testi = testi[1:]  # "DADI E ROSETTE" sopra gli articoli e' il titolo di un gruppo
    sulla_linea = next((articolo for valori in blocco if (articolo := leggi_articolo(valori, dove))), None)
    codice = scegli_il_codice(codici, testi) or (sulla_linea.codice_fornitore if sulla_linea else "")
    descrizione = unisci_la_descrizione(testi, sulla_linea.descrizione if sulla_linea else "")
    quantita = [numero for testo in colonna("quantita") if (numero := leggi_quantita(testo)) is not None]
    if not sulla_linea and not codice and not (descrizione and quantita):
        return None
    return Riga(codice_fornitore=codice, descrizione=descrizione, quantita=quantita[0] if len(quantita) == 1 else None)


def stacca_il_codice(testi: list[str]) -> tuple[list[str], list[str]]:
    """Codice e descrizione nella stessa colonna, uno accanto all'altro oppure uno sopra l'altro."""
    divisi = [dividi_codice(testo) for testo in testi]
    primo = next((i for i, (codice, _) in enumerate(divisi) if codice), 0)  # quello che c'e' prima e' un titolo
    codice, resto = divisi[primo]
    return [codice], [resto, *testi[primo + 1:]] if resto else testi[primo + 1:]


def scegli_il_codice(codici: list[str], testi: list[str]) -> str:
    if codice := next((testo for testo in codici if sembra_un_codice(testo) and not e_una_nota(testo, "")), ""):
        return codice
    # "Cod. SC-4030" scritto sotto la descrizione.
    sotto = [trovato.group(1) for testo in testi if (trovato := re.fullmatch(CODICE_SOTTO, testo, re.IGNORECASE))]
    return sotto[0] if len(sotto) == 1 else ""


def unisci_la_descrizione(testi: list[str], sulla_linea: str) -> str:
    """Le linee della descrizione fino alla prima annotazione. Quella accanto al codice vale anche se lo sembra."""
    descrizione = ""
    for testo in testi:
        if not e_una_nota(testo, descrizione) or not descrizione and testo == sulla_linea:
            descrizione = f"{descrizione} {testo}".strip()
        elif descrizione:
            break
    return descrizione


def riporta_sotto_la_descrizione(blocco: list[Valori], dove: dict[str, int]) -> list[Valori]:
    """La descrizione puo' stare sotto il codice, larga quanto tutte e due le colonne: anche il seguito e' suo."""
    codice, descrizione = dove.get("codice"), dove.get("descrizione")
    inizio, sistemato = None, []
    for valori in blocco:
        if descrizione in valori:
            inizio = valori[descrizione][0]
        elif len(valori) == 1 and codice in valori and valori[codice][0] == inizio:
            valori = {descrizione: valori[codice]}
        sistemato.append(valori)
    return sistemato


def leggi_righe_fitte(blocco: list[Valori], dove: dict[str, int]) -> list[Riga]:
    """Piu' articoli attaccati: ognuno comincia dalla linea con il codice, e quelle sotto lo continuano."""
    righe: list[Riga] = []
    inizio = None  # dove comincia il testo dell'ultimo articolo, finche' puo' andare a capo
    descrizione = dove.get("descrizione")
    # Se il blocco comincia con una descrizione senza codice le celle sono centrate, e attaccate cosi' non si
    # capisce di chi e' ogni linea.
    centrate = leggi_articolo(blocco[0], dove) is None
    for valori in blocco:
        articolo = leggi_articolo(valori, dove)
        if articolo:
            righe.append(articolo)
            inizio = valori[descrizione if articolo.descrizione else dove["codice"]][0]
            if centrate and not articolo.descrizione:
                inizio = None
        elif inizio is not None:
            da, _, testo = valori.get(descrizione, (0, 0, ""))
            if not testo or e_una_nota(testo, righe[-1].descrizione):
                inizio = None
            elif not righe[-1].descrizione:  # il codice sopra e la descrizione sotto
                righe[-1].descrizione = testo
                inizio = da
            elif abs(da - inizio) <= 3:
                righe[-1].descrizione += " " + testo  # descrizione andata a capo
            else:
                inizio = None
    return righe


def leggi_articolo(valori: Valori, dove: dict[str, int]) -> Riga | None:
    codice, descrizione, scritta = (valori[dove[nome]][2] if dove.get(nome) in valori else ""
                                    for nome in ("codice", "descrizione", "quantita"))
    if codice and dove["codice"] == dove.get("descrizione"):
        codice, descrizione = dividi_codice(codice)
    quantita = leggi_quantita(scritta)
    # Se manca un pezzo la riga si tiene lo stesso: chi rivede deve vedere il buco, non perdere l'articolo.
    a_meta = descrizione and (quantita is not None or re.search(r"\d", codice) or sembra_un_codice(codice))
    if (codice and scritta or a_meta) and not e_una_nota(codice, ""):
        return Riga(codice_fornitore=codice, descrizione=descrizione, quantita=quantita)
    return None


def dividi_codice(testo: str) -> tuple[str, str]:
    """'VT-0830 Vite TE M8x30' ha il codice e la descrizione nella stessa cella."""
    codice, _, resto = testo.partition(" ")
    if re.search(r"[^\W\d_]{4}", resto) and sembra_un_codice(codice) and re.search(r"\d", codice):
        return codice, resto
    return (testo, "") if sembra_un_codice(testo) else ("", testo)


def sistema_le_migliaia(divise: list[Valori], colonna: int) -> list[Valori]:
    """"1,000" e' uno o mille? Se accanto c'e' "40" la colonna non ha decimali, e se c'e' "12.50" la virgola
    separa le migliaia: allora e' mille. Se il dubbio resta, meglio vuoto che sbagliato."""
    def a_pezzi(valori: Valori) -> bool:  # "12,500 kg" insieme a "40 pz" invece e' normale
        return not any(re.search(rf"(?:^|\d\s*){CON_I_DECIMALI}$", testo, re.IGNORECASE)
                       for _, _, testo in valori.values())

    testi = [valori[colonna][2] for valori in divise if colonna in valori]
    if any(re.search(r"(?<!\d)0\.\d{3}(?!\d)", testo) for testo in testi):
        # Il punto separa i decimali: "12.500" e' 12,5.
        return [valori | {colonna: (*valori[colonna][:2], re.sub(r"\.(?=\d{3}(?!\d))", ",", valori[colonna][2]))}
                if colonna in valori else valori for valori in divise]
    pezzi = [valori[colonna][2] for valori in divise if colonna in valori and a_pezzi(valori)]
    alla_inglese = any(re.search(r"\.\d{1,2}(?!\d)", testo) for testo in testi)
    interi = any(re.search(r",\d{3}(?!\d)", testo) for testo in pezzi) \
        and any(re.fullmatch(r"\d+", testo) for testo in pezzi)
    if not alla_inglese and not interi:
        return divise
    sistemate = []
    for valori in divise:
        if colonna in valori:
            inizio, fine, testo = valori[colonna]
            if alla_inglese or a_pezzi(valori):
                testo = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", testo)
            valori = valori | {colonna: (inizio, fine, testo)}
            if re.search(r"[.,]\d{3}(?!\d)", testo):
                del valori[colonna]
        sistemate.append(valori)
    return sistemate
