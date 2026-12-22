"""Lettore a regole: cerca le etichette, poi legge la tabella colonna per colonna.

Non conosce i singoli fornitori ne' le coordinate del foglio: il valore sta a destra o sotto la sua
etichetta. Le etichette sono in parole.py, la tabella in tabella.py.
"""

import re
from collections.abc import Iterator

from .celle import Cella, celle, distanza
from .modelli import Bolla
from .parole import (DATA_INTRODOTTA, DOCUMENTO_DI_ALTRI, DOPO_LA_SOCIETA, ETICHETTE_DATA, ETICHETTE_NUMERO,
                     ETICHETTE_ORDINE, ETICHETTE_RIGHE, ETICHETTE_TOTALE, FINE_VALORE, NON_FORNITORE, NUMERO_BOLLA,
                     NUMERO_ORDINE, ORDINE, ORDINE_DI_ALTRI, PUNTINI, RECAPITO, RIQUADRO_DI_ALTRI, SOCIETA, VOSTRO, N)
from .tabella import leggi_tabelle
from .testo import FINE_PAGINA
from .valori import DATA, NUMERO, leggi_data, leggi_numero


def leggi(testo: str) -> Bolla:
    """Dal testo incolonnato del PDF alla bolla. Quello che non si capisce resta vuoto."""
    testo = re.sub(PUNTINI, lambda puntini: " " * len(puntini.group()), testo)
    # "Vs. ordine 51      del 20/10/2026": e' la data dell'ordine, quindi si riattacca all'ordine.
    testo = re.sub(rf"({ORDINE}(?: \S+)*) ( +)(del {DATA})", r"\1 \3\2", testo, flags=re.IGNORECASE)
    linee = unisci_etichette(testo.replace(FINE_PAGINA, f"\n\n{FINE_PAGINA}\n").split("\n"))
    tabelle = leggi_tabelle(linee)
    # Nella tabella un "N." o un "Ordine" sono titoli di colonna: li' le etichette non si cercano.
    sopra = linee[:tabelle.inizio]
    sotto = [linea for i, linea in enumerate(linee) if i >= tabelle.inizio and i not in tabelle.linee]
    # I totali stanno sull'ultima pagina: sulle altre l'etichetta c'e', ma la casella e' vuota.
    dal_fondo = [pagina.split("\n") for pagina in reversed("\n".join(sotto).split(FINE_PAGINA))] + [sopra]

    # "DDT n. 77" e "DDT n. 1234": uno e' un altro documento, ma non si sa quale.
    piu_di_uno = len(set(tutti([sopra], ETICHETTE_NUMERO[:1], NUMERO_BOLLA, DOCUMENTO_DI_ALTRI))) > 1
    numero = None if piu_di_uno else cerca([sopra, sotto], ETICHETTE_NUMERO, NUMERO_BOLLA, DOCUMENTO_DI_ALTRI)
    # "DDT n. 1234 del 03/12/2026", "Numero/Data: 1234 / 03.12.2026"
    dopo_il_numero = [rf"(?<![\w./-]){re.escape(numero)}(?![\w./-])[\s,/]*"] if numero else []
    data = cerca([sopra, sotto], [ETICHETTE_DATA[0], *dopo_il_numero, *ETICHETTE_DATA[1:]], DATA_INTRODOTTA, ORDINE)
    totale = cerca(dal_fondo, ETICHETTE_TOTALE, NUMERO)
    quante = cerca(dal_fondo, ETICHETTE_RIGHE, r"\d+")
    return Bolla(
        numero=numero,
        fornitore=leggi_fornitore(sopra),
        data=leggi_data(re.search(DATA, data, re.IGNORECASE).group()) if data else None,
        numero_ordine=leggi_ordine(tabelle.ordini, sopra, sotto),
        righe=tabelle.righe,
        totale_quantita=tabelle.totale if tabelle.totale is not None else leggi_numero(totale or ""),
        numero_righe=int(quante) if quante else None,
    )


def unisci_etichette(linee: list[str]) -> list[str]:
    """Un'etichetta su due linee ha il suo valore a meta': "Documento di", poi "3924/2026", poi "trasporto n."."""
    linee = list(linee)
    for i in range(len(linee) - 2):
        sopra, mezzo, sotto = (celle(linea) for linea in linee[i:i + 3])
        if not sopra or not mezzo or not sotto or sopra[0][0] != sotto[0][0] \
                or mezzo[0][0] <= max(sopra[0][1], sotto[0][1]):
            continue
        etichetta = f"{sopra[0][2]} {sotto[0][2]}"
        if re.fullmatch(f"{ETICHETTE_NUMERO[0]}|{ETICHETTE_ORDINE[0]}", etichetta, re.IGNORECASE):
            linee[i + 1] = (" " * sopra[0][0] + etichetta + "  ").ljust(mezzo[0][0]) + linee[i + 1][mezzo[0][0]:]
            for k, prima in ((i, sopra[0]), (i + 2, sotto[0])):
                linee[k] = " " * prima[1] + linee[k][prima[1]:]
    return linee


def leggi_ordine(nella_colonna: set[str], sopra: list[str], sotto: list[str]) -> str | None:
    """Una bolla puo' riguardare piu' ordini, scritti in una colonna o sopra ogni gruppo di articoli: allora
    non se ne sceglie uno."""
    def ordini(dove: list[str], etichette: list[str]) -> set[str]:
        return set(tutti([dove], etichette, NUMERO_ORDINE, ORDINE_DI_ALTRI))

    trovati = {trovato.group() for scritto in nella_colonna
               if (trovato := re.match(NUMERO_ORDINE, scritto, re.IGNORECASE))}
    if not trovati:
        # Con "Ordine 9911" e "Vs. rif. 55/2026", o "Ordine cliente" e la casella vuota, il primo puo' essere il
        # numero che gli ha dato il fornitore.
        cliente, generica, riferimento = ETICHETTE_ORDINE
        casella_vuota = any(re.search(cliente, cella[2], re.IGNORECASE) for linea in sopra for cella in celle(linea))
        altre = [riferimento] if casella_vuota else [generica, riferimento]
        trovati = ordini(sopra, [cliente]) or ordini(sopra, altre) or ordini(sotto, ETICHETTE_ORDINE)
    return trovati.pop() if len(trovati) == 1 else None


def cerca(parti: list[list[str]], etichette: list[str], forma: str, di_altri: str = r"(?!)") -> str | None:
    """Il primo valore, guardando le parti del documento nell'ordine dato."""
    return next(tutti(parti, etichette, forma, di_altri), None)


def tutti(parti: list[list[str]], etichette: list[str], forma: str, di_altri: str) -> Iterator[str]:
    """I valori della forma giusta a destra di un'etichetta o, se l'etichetta e' da sola, sotto.

    `di_altri` dice quali parole, prima dell'etichetta, avvertono che il valore non e' quello che si cerca.
    """
    for linee in parti:
        linee = [linea for linea in linee if re.search(r"\w", linea)]
        divise = [celle(linea) for linea in linee]
        for etichetta in etichette:
            for i, linea in enumerate(divise):
                for posto, (_, fine, testo) in enumerate(linea):
                    for trovata in re.finditer(etichetta, testo, re.IGNORECASE):
                        if e_di_altri(trovata, di_altri):
                            continue
                        candidati = accanto_o_sotto(trovata, linee[i][fine:], linea, posto, divise[i + 1:i + 4])
                        valori = (leggi_valore(candidato, forma) for candidato in candidati)
                        if valore := next(filter(None, valori), None):
                            yield valore


def e_di_altri(etichetta: re.Match, di_altri: str) -> bool:
    prima = re.split(r"\d|[;,(]|\s[-–]\s", etichetta.string[:etichetta.start()])[-1]
    return re.search(di_altri, prima, re.IGNORECASE) is not None \
        and not re.match(VOSTRO, etichetta.group(), re.IGNORECASE)


def accanto_o_sotto(etichetta: re.Match, coda: str, linea: list[Cella], posto: int,
                    linee_sotto: list[list[Cella]]) -> list[str]:
    """I testi dove puo' esserci il valore: il resto della linea e, se la cella finisce li', le celle sotto."""
    # "Datum / Data: 06.11.2026": anche la traduzione e' etichetta.
    resto = re.sub(r"^\s*/[^\d:]*(?::|$)", "", etichetta.string[etichetta.end():])
    candidati = [resto + coda]
    if resto.strip(" :."):
        return candidati
    qui = linea[posto][:2]
    for vicine in linee_sotto:
        candidati += sotto_l_etichetta(posto, linea, vicine)
        if any(altra[0] > qui[0] - 15 for altra in vicine if distanza(altra[:2], qui) < 0):
            break  # se il primo valore sotto non va bene, la casella e' vuota
    return candidati


def leggi_valore(testo: str, forma: str) -> str | None:
    testo = re.sub(rf"^[\s:.]*(?:{N}[\s:.]*(?=\S*\d))?", "", testo, flags=re.IGNORECASE)
    valore = re.match(rf"(?:{forma}){FINE_VALORE}", testo, re.IGNORECASE)
    return valore.group() if valore else None


def sotto_l_etichetta(posto: int, etichette: list[Cella], celle_sotto: list[Cella]) -> list[str]:
    vicino = 8 if len(etichette) > 1 else 0
    return [cella[2] for cella in celle_sotto
            if (d := distanza(cella[:2], etichette[posto][:2])) <= vicino
            and d == min(distanza(cella[:2], altra[:2]) for altra in etichette)]


def leggi_fornitore(linee: list[str]) -> str | None:
    """La prima ragione sociale sopra la tabella che non siamo noi e non e' chi trasporta.

    Gli artigiani spesso non hanno una sigla come "Srl": allora vale il primo nome con sotto un indirizzo.
    """
    divise = [celle(linea) for linea in linee if re.search(r"\w", linea)]
    artigiano = None
    for i, linea in enumerate(divise):
        for posto, cella in enumerate(linea):
            nome = cella[2]
            accanto = [linea[posto - 1][2]] if posto else []
            sopra = [testo for vicina in divise[max(i - 3, 0):i][::-1] for testo in in_colonna(vicina, cella)]
            if re.search(NON_FORNITORE, nome, re.IGNORECASE) \
                    or any(re.match(RIQUADRO_DI_ALTRI, testo, re.IGNORECASE) for testo in accanto + sopra):
                continue
            if sigla := re.search(SOCIETA, nome, re.IGNORECASE):
                societa = ragione_sociale(nome, sigla, sopra)
                # Se prima c'era un altro nome, questo vale solo se e' lo stesso scritto per intero.
                return societa if not artigiano or societa.lower().startswith(artigiano.lower()) else artigiano
            sotto = [testo for vicina in divise[i + 1:i + 5] for testo in in_colonna(vicina, cella)][:3]
            if not artigiano and sembra_un_artigiano(nome, sotto):
                artigiano = nome
    return artigiano


def ragione_sociale(nome: str, sigla: re.Match, sopra: list[str]) -> str:
    """Il nome fino alla sigla: "Bianchi Srl - Viteria" e' "Bianchi Srl", ma "Bianchi Snc di Bianchi M." e' intero."""
    resto = re.split(r"\s[-–|]\s", nome[sigla.end():])[0].strip()
    intero = nome[:sigla.end()].rstrip()
    if re.match(DOPO_LA_SOCIETA, resto, re.IGNORECASE):
        intero = f"{intero} {resto}"
    if sigla.start() == 0 and sopra:  # la sigla e' andata a capo
        intero = f"{sopra[0]} {intero}"
    return intero


def sembra_un_artigiano(nome: str, sotto: list[str]) -> bool:
    """Un nome con sotto un indirizzo, se in mezzo non c'e' la ragione sociale."""
    indirizzo = next((n for n, testo in enumerate(sotto) if re.search(RECAPITO, testo, re.IGNORECASE)), None)
    return indirizzo is not None and not re.search(r"[\d:/@]", nome) and re.search(r"[^\W\d_]{4}", nome) is not None \
        and not re.search(SOCIETA, " ".join(sotto[:indirizzo]), re.IGNORECASE)


def in_colonna(altre: list[Cella], cella: Cella) -> list[str]:
    """Il testo delle celle di un'altra linea che stanno proprio sopra o sotto quella data."""
    return [altra[2] for altra in altre if distanza(altra[:2], cella[:2]) < 0]
