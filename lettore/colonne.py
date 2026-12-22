"""Trova la tabella degli articoli e capisce che cosa c'e' in ogni colonna.

Prima si guardano i titoli; se un titolo e' sconosciuto, quello che c'e' sotto dice comunque se sono codici,
parole o numeri. Quando restano due possibilita' non si sceglie: il campo resta vuoto, e i controlli avvisano.
"""

import re
import unicodedata
from itertools import pairwise, zip_longest

from .celle import (PAROLE, Cella, Colonna, Valori, celle, distanza, dividi_per_colonna, e_una_nota, e_una_posizione,
                    leggi_quantita, quasi_tutti, sembra_un_codice)
from .parole import (CERTIFICATO, DOCUMENTO, DUE_TITOLI, FINE_TABELLA, INIZIO_PIEDE, LOTTO, POSIZIONE, RECAPITI,
                     SCRITTA_NON_ARRIVATI, TITOLI, UNITA)
from .valori import NUMERO, leggi_numero


def trova_tabelle(linee: list[str]) -> list[tuple[int, int, list[Colonna]]]:
    """Per ogni tabella: la linea dei titoli, la prima linea sotto i titoli e le colonne."""
    tabelle = []
    i = 0
    while i < len(linee):
        if trovata := leggi_intestazione(linee, i):
            colonne, quante = trovata
            tabelle.append((i, i + quante, colonne))
            i += quante
        else:
            i += 1
    return tabelle or tabella_senza_titoli(linee)


def tabella_senza_titoli(linee: list[str]) -> list[tuple[int, int, list[Colonna]]]:
    """Le bolle scritte a mano libera spesso non hanno titoli: si cerca la prima riga "codice, parole, numero"."""
    for i, linea in enumerate(linee):
        trovate = celle(linea)
        if len(trovate) == 3 and sembra_un_codice(trovate[0][2]) and re.search(r"[^\W\d_]{3}", trovate[1][2]) \
                and leggi_quantita(trovate[2][2]) is not None:
            nomi = ("codice", "descrizione", "quantita")
            return [(i, i, [(nome, inizio, fine) for nome, (inizio, fine, _) in zip(nomi, trovate, strict=True)])]
    return []


def leggi_intestazione(linee: list[str], da: int) -> tuple[list[Colonna], int] | None:
    """Le colonne della tabella che comincia alla linea data, e quante linee occupano i titoli."""
    if not linee[da].strip():
        return None
    dopo = next((i for i in range(da + 1, len(linee)) if linee[i].strip()), len(linee))
    qui, sotto = titoli_da(linee[da:da + 5]), titoli_da(linee[dopo:dopo + 5])
    # Se da sola non basta e dalla linea sotto si riconosce altrettanto, e' solo una scritta sopra la tabella.
    if qui and (not sotto or quanti_noti(qui[0]) > quanti_noti(sotto[0]) or titoli_da(linee[da:da + 1])):
        return qui
    return None


def titoli_da(linee: list[str]) -> tuple[list[Colonna], int] | None:
    """Un titolo puo' stare su due linee: "Q.tà" sopra e "consegnata" sotto sono uno solo.

    Bastano due titoli conosciuti, di cui uno che serve: gli altri restano "ignota".
    """
    titoli: list[Cella] = []
    trovata = None
    staccata = False  # c'e' una linea vuota prima di questa
    for quante, linea in enumerate(linee, 1):
        if not re.search(r"\w", linea):  # vuota, oppure solo segni come "%"
            staccata = staccata or not linea.strip()
            if staccata and not trovata and quante < len(linee) and not linee[quante].strip():
                break  # due linee vuote: quello che c'e' sopra e' un riquadro, non parte dei titoli
            continue
        nuovi = [cella for cella in celle(separa_titoli(linea)) if re.search(r"\w", cella[2])]
        if re.search(r"\d", re.sub(CERTIFICATO, "", linea)) \
                or any(re.fullmatch(DOCUMENTO, testo, re.IGNORECASE) for _, _, testo in nuovi):
            break
        if trovata and not continuano(nuovi, titoli, staccata):
            break
        if len(nuovi) == 1 and titoli and all(distanza(nuovi[0][:2], sopra[:2]) > 2 for sopra in titoli):
            break  # una scritta che non c'entra con quelle sopra
        titoli = unisci_titoli(titoli, nuovi)
        colonne = [(che_cosa_contiene(testo), inizio, fine) for inizio, fine, testo in sorted(titoli)]
        if e_una_tabella(colonne) and not e_un_piede(colonne, linea):
            trovata = colonne, quante
    return trovata


def unisci_titoli(sopra: list[Cella], nuovi: list[Cella]) -> list[Cella]:
    """Ogni scritta nuova va avanti con il titolo che ha proprio sopra; se non ne ha, e' un altro titolo."""
    titoli = list(sopra)
    for inizio, fine, testo in nuovi:
        distanze = [distanza((inizio, fine), cella[:2]) for cella in sopra]
        if not sopra or min(distanze) > 2:
            titoli.append((inizio, fine, testo))
        else:
            posto = distanze.index(min(distanze))
            i, f, prima = titoli[posto]
            titoli[posto] = (min(i, inizio), max(f, fine), f"{prima} {testo}")
    return titoli


def continuano(nuovi: list[Cella], titoli: list[Cella], staccata: bool) -> bool:
    """La linea dopo fa ancora parte dei titoli, o e' gia' il primo articolo?"""
    if any(che_cosa_contiene(testo) == "ignota" and "-" in testo for _, _, testo in nuovi):  # un codice
        return False
    corti = all(len(testo.split()) <= 2 and any(distanza((inizio, fine), sopra[:2]) <= 2 for sopra in titoli)
                for inizio, fine, testo in nuovi)
    return corti or not staccata and all(che_cosa_contiene(testo) != "ignota" for _, _, testo in nuovi)


def e_una_tabella(colonne: list[Colonna]) -> bool:
    nomi = {nome for nome, _, _ in colonne}
    parole = PAROLE & nomi
    numeri = {"quantita", "consegnata", "pezzi"} & nomi
    if len(colonne) == 2:
        return bool(parole and numeri)
    descrizione = parole & {"descrizione", "codice e descrizione"}
    return len(colonne) > 2 and quanti_noti(colonne) >= 2 and bool(numeri or descrizione)


def separa_titoli(linea: str) -> str:
    return re.sub(DUE_TITOLI, "  ", linea, flags=re.IGNORECASE)


def quanti_noti(colonne: list[Colonna]) -> int:
    return sum(nome != "ignota" for nome, _, _ in colonne)


def e_un_piede(colonne: list[Colonna], linea: str) -> bool:
    """"Aspetto dei beni | N. colli | Tot. quantità" sembra una tabella, ma e' il fondo del foglio."""
    return not PAROLE & {nome for nome, _, _ in colonne} and chiude_la_tabella(linea)


def che_cosa_contiene(titolo: str) -> str:
    """Se il titolo e' in due lingue, "Bezeichnung / Descrizione", basta riconoscerne una."""
    if re.search(r"[a-zà-ù]{3}[A-Z][a-zà-ù]{3}", titolo):  # "Q.tà consegnataImporto": sono due titoli
        return "altra"
    parti = [titolo, *titolo.split("/")]
    return next((nome for parte in parti if (nome := classifica(parte)) != "ignota"), "ignota")


def classifica(titolo: str) -> str:
    titolo = semplifica(titolo)
    if re.fullmatch(r"\w(?: \w){3,}", titolo):  # "D E S C R I Z I O N E"
        titolo = titolo.replace(" ", "")
    titolo = re.sub(r"^(?:n|nr|num|numero) (?=[a-z]{2})(?!ord)", "", titolo)  # in "N. disegno" conta "disegno"
    return next((nome for nome, forma in TITOLI if re.search(forma, titolo)), "ignota")


def semplifica(titolo: str) -> str:
    """'Q.tà cons.' diventa 'qta cons': cosi' i titoli si confrontano senza badare a come sono scritti."""
    senza_accenti = unicodedata.normalize("NFKD", titolo.lower()).encode("ascii", "ignore").decode()
    senza_punti = re.sub(r"[.']", "", re.sub(r"\.(?=[a-z]{3})", " ", senza_accenti))  # "Q.ordinata" sono due parole
    return " ".join(re.sub(r"[^a-z0-9]+", " ", senza_punti).split())


def delimita(colonne: list[Colonna], linee: list[str]) -> tuple[list[Colonna], list[str], dict[str, int]]:
    """Dove finisce la tabella. Una linea come "Peso kg 35" la chiude solo se sotto non ci sono altri articoli."""
    linee = togli_posizioni_senza_titolo([prepara(linea, colonne) for linea in linee], colonne)
    linee = linee[:dove_comincia_quello_che_manca(linee, colonne)]
    chiusure = [i for i, linea in enumerate(linee) if chiude_la_tabella(linea)]
    fine = chiusure[0] if chiusure else len(linee)
    while True:
        larghe = allarga(colonne, linee[:fine])
        dove = trova_colonne(larghe, [dividi_per_colonna(linea, larghe) for linea in linee[:fine]])
        ancora = [i for i in range(fine, len(linee)) if e_un_articolo_intero(linee[i], larghe, dove)]
        if not ancora:
            return larghe, linee[:fine], dove
        fine = next((i for i in chiusure if i > ancora[-1]), len(linee))


def dove_comincia_quello_che_manca(linee: list[str], colonne: list[Colonna]) -> int:
    """Sotto "Articoli mancanti" ci sono altri articoli, ma non sono arrivati.

    "Non consegnato" attaccato sotto un articolo e spostato a destra parla invece solo di quello.
    """
    for i, linea in enumerate(linee):
        trovate = celle(linea)
        if len(trovate) == 1 and re.match(SCRITTA_NON_ARRIVATI, trovate[0][2], re.IGNORECASE) \
                and (trovate[0][0] <= colonne[0][1] or i and not linee[i - 1].strip()):
            return i
    return len(linee)


def prepara(linea: str, colonne: list[Colonna]) -> str:
    """Toglie quello che non e' una cella: le righe di trattini e la posizione "1)" davanti al codice.

    E riattacca l'unita' di misura al suo numero, "40   PZ", se non ha una colonna sua.
    """
    if not re.search(r"[^\W_]", linea) or re.search(RECAPITI, linea, re.IGNORECASE):
        return ""
    if re.match(rf"\s*(?:{LOTTO})\S*\s+\S+(?: {UNITA})?$", linea, re.IGNORECASE):
        return ""  # "Partita 0042   7 PZ": quanti pezzi vengono da ogni partita
    linea = re.sub(POSIZIONE, lambda posizione: " " * len(posizione.group()), linea)
    for numero, unita in reversed([*pairwise(celle(linea))]):
        ha_una_colonna = any(nome in ("altra", "ignota") and distanza(unita[:2], (inizio, fine)) < 0
                             for nome, inizio, fine in colonne)
        if unita[0] - numero[1] < 5 and not ha_una_colonna and leggi_numero(numero[2]) is not None \
                and re.fullmatch(UNITA, unita[2], re.IGNORECASE):
            linea = linea[:numero[1]] + " " + unita[2].ljust(unita[1] - numero[1] - 1) + linea[unita[1]:]
    return linea


def togli_posizioni_senza_titolo(linee: list[str], colonne: list[Colonna]) -> list[str]:
    """1, 2, 3... oppure 10, 20, 30... scritti a sinistra di tutte le colonne. A pagina 2 possono partire da 18."""
    linee = list(linee)
    prime = [(i, trovate[0]) for i, linea in enumerate(linee) if len(trovate := celle(linea)) > 2]
    davanti = [(i, fine, int(testo)) for i, (_, fine, testo) in prime
               if fine < colonne[0][1] and re.fullmatch(r"\d{1,4}", testo)]
    # Se c'e' una cella per ogni titolo, la posizione il titolo ce l'ha: e' solo scritta piu' a sinistra.
    if colonne[0][0] not in PAROLE and any(len(celle(linee[i])) == len(colonne) for i, _, _ in davanti):
        return linee
    ultima = 0
    for (i, fine, numero), dopo in zip_longest(davanti, davanti[1:]):
        if numero - ultima in (1, 10) or not ultima and dopo and dopo[2] - numero in (1, 10):
            linee[i] = " " * fine + linee[i][fine:]
            ultima = numero
    return linee


def chiude_la_tabella(linea: str) -> bool:
    testi = [testo for _, _, testo in celle(linea)]
    return any(re.match(FINE_TABELLA, testo, re.IGNORECASE) for testo in testi) or \
        bool(testi) and re.match(INIZIO_PIEDE, testi[0], re.IGNORECASE) is not None


def e_un_articolo_intero(linea: str, colonne: list[Colonna], dove: dict[str, int]) -> bool:
    if not {"codice", "quantita"} <= dove.keys():
        return False
    valori = dividi_per_colonna(linea, colonne)
    if dove["codice"] not in valori or dove["quantita"] not in valori:
        return False
    codice, quantita = valori[dove["codice"]], valori[dove["quantita"]]
    al_posto_giusto = all(distanza(cella[:2], colonne[dove[nome]][1:]) <= 2
                          for nome, cella in (("codice", codice), ("quantita", quantita)))
    return al_posto_giusto and re.search(r"\d", codice[2]) is not None and sembra_un_codice(codice[2]) \
        and leggi_quantita(quantita[2]) is not None


def allarga(colonne: list[Colonna], linee: list[str]) -> list[Colonna]:
    """Il titolo dice dove comincia a cercare; quanto e' larga la colonna lo dicono le celle che ha sotto."""
    stese = stendi(colonne, linee)
    larghe = list(colonne)
    # Prima le righe piene, dove non ci sono dubbi: una cella per ogni titolo.
    for linea in sorted(linee, key=lambda linea: len(celle(linea)) != len(colonne)):
        trovate = celle(linea)
        fuori_posto = any(distanza(cella[:2], colonna[1:]) >= 0
                          and any(distanza(cella[:2], altra[1:]) < 0 for altra in colonne)
                          for cella, colonna in zip(trovate, colonne))  # sta sotto il titolo di un'altra
        una_per_titolo = len(trovate) == len(colonne) and not fuori_posto
        for posto, cella in enumerate(trovate):
            sotto = [posto] if una_per_titolo else \
                [i for i, colonna in enumerate(larghe) if distanza(cella[:2], colonna[1:]) < 0] or \
                [i for i, colonna in enumerate(stese) if distanza(cella[:2], colonna[1:]) < 0]
            if len(sotto) == 1:
                nome, inizio, fine = larghe[sotto[0]]
                larghe[sotto[0]] = (nome, min(inizio, cella[0]), max(fine, cella[1]))
    return larghe


def stendi(colonne: list[Colonna], linee: list[str]) -> list[Colonna]:
    """Con i titoli a sinistra e i numeri a destra, un numero puo' stare piu' vicino al titolo dopo che al suo.

    Si provano tre ipotesi per tutta la tabella: la colonna e' larga come il titolo, arriva fino al titolo
    dopo, oppure comincia dove finisce quello prima. Vince quella che lascia meno numeri fuori posto.
    """
    fino_al_dopo = [(nome, inizio, max(fine, dopo[1] - 2)) for (nome, inizio, fine), dopo in pairwise(colonne)]
    fino_al_dopo.append((colonne[-1][0], colonne[-1][1], colonne[-1][2] + 12))
    dal_prima = [(nome, min(inizio, prima[2] + 2), fine) for prima, (nome, inizio, fine) in pairwise(colonne)]
    dal_prima.insert(0, colonne[0])
    numeri = [cella[:2] for linea in linee for cella in celle(linea) if leggi_quantita(cella[2]) is not None]

    def fuori_posto(ipotesi: list[Colonna]) -> int:
        return sum(max(0, min(distanza(numero, colonna[1:]) for colonna in ipotesi)) for numero in numeri)

    return min((colonne, fino_al_dopo, dal_prima), key=fuori_posto)


def trova_colonne(colonne: list[Colonna], divise: list[Valori]) -> dict[str, int]:
    """In quale colonna sta ogni dato: prima si guardano i titoli, poi quello che c'e' sotto."""
    titoli = {nome: [i for i, colonna in enumerate(colonne) if colonna[0] == nome] for nome, _, _ in colonne}
    sotto = [[valori[i][2] for valori in divise if i in valori] for i in range(len(colonne))]
    dove = {nome: titoli[nome][0] for nome in ("ordine", "descrizione") if nome in titoli}

    quantita = trova_quantita(titoli, sotto, divise)
    if quantita and tutte_uguali(quantita, sotto):  # se sono diverse non si sa quale sia
        dove["quantita"] = quantita[0]

    # Per capire se una colonna ha dei codici si guardano solo le linee con una quantita': le altre sono note.
    accanto = [[valori[i][2] for valori in divise if i in valori and dove.get("quantita") in valori]
               for i in range(len(colonne))]
    incerte = [i for i in titoli.get("ignota", []) + titoli.get("materiale", []) if i not in quantita]
    codici = trova_codici(titoli, sotto, accanto, incerte)
    if codici and tutte_uguali(codici, sotto):
        dove["codice"] = codici[0]
        if codici[0] in titoli.get("codice e descrizione", []):
            dove["descrizione"] = codici[0]

    if "descrizione" not in dove:
        codice = dove.get("codice")
        altre = [i for i in titoli.get("articolo", []) if i != codice and not e_una_posizione(sotto[i])] \
            or [i for i in incerte if i != codice and quasi_tutti(sotto[i], ha_una_parola)]
        if len(altre) == 1:
            dove["descrizione"] = altre[0]
        elif "codice" in dove:  # nella stessa colonna ci sono il codice e, sotto, la descrizione
            dove["descrizione"] = dove["codice"]
        elif len(titoli.get("materiale", [])) == 1:
            dove["codice"] = dove["descrizione"] = titoli["materiale"][0]
    return dove


def trova_quantita(titoli: dict[str, list[int]], sotto: list[list[str]], divise: list[Valori]) -> list[int]:
    """Le colonne che possono essere la quantita' consegnata. Piu' di una, o nessuna, vuol dire che non si sa."""
    # "Consegnata" dice di piu' di "Quantita'", che dice di piu' di "Pezzi".
    trovate = titoli.get("consegnata") or titoli.get("quantita") or titoli.get("pezzi")
    if not trovate:
        incerte = titoli.get("ignota", []) + ([] if "prezzo" in titoli else titoli.get("forse la quantita", []))
        # Con "40 12,50" sotto un titolo solo, la quantita' puo' essere anche li' dentro.
        if any(quasi_tutti(testi, ha_due_numeri) for testi in sotto):
            incerte = []
        trovate = [i for i in incerte if quasi_tutti(sotto[i], e_un_numero) and not e_una_posizione(sotto[i])]
    if trovate and "consegnata" not in titoli and ("mancante" in titoli or any(
            forse_consegnata(i, trovate[0], divise) for i in titoli.get("ignota", []))):
        return []  # allora e' quella ordinata
    return trovate


def trova_codici(titoli: dict[str, list[int]], sotto: list[list[str]], accanto: list[list[str]],
                 incerte: list[int]) -> list[int]:
    """Le colonne che possono essere il codice, dal titolo piu' chiaro a quello sconosciuto."""
    con_il_titolo = titoli.get("codice") or titoli.get("altro codice", [])
    codici = [i for i in con_il_titolo if not e_una_posizione(sotto[i])]
    if codici:
        return [i for i in codici if sotto[i]] or codici
    if "codice e descrizione" in titoli:
        return titoli["codice e descrizione"][:1]
    if articoli := [i for i in titoli.get("articolo", []) if not e_una_posizione(sotto[i])]:
        return articoli[:1]
    return [i for i in incerte if quasi_tutti(accanto[i], e_un_codice)]


def tutte_uguali(posti: list[int], sotto: list[list[str]]) -> bool:
    return all(sotto[i] == sotto[posti[0]] for i in posti)


def e_un_numero(testo: str) -> bool:
    return leggi_quantita(testo) is not None


def ha_due_numeri(testo: str) -> bool:
    return re.fullmatch(rf"(?:{NUMERO})\s+(?:{NUMERO})", testo) is not None


def ha_una_parola(testo: str) -> bool:
    return re.search(r"[^\W\d_]{3}", testo) is not None


def e_un_codice(testo: str) -> bool:
    return sembra_un_codice(testo) and not e_una_nota(testo, "")


def forse_consegnata(altra: int, quantita: int, divise: list[Valori]) -> bool:
    """Una colonna dal titolo sconosciuto quasi sempre uguale alla quantita' e mai piu' grande: forse questa e' la
    merce arrivata, e l'altra quella ordinata."""
    coppie = [(leggi_quantita(valori[altra][2]), leggi_quantita(valori[quantita][2]))
              for valori in divise if altra in valori and quantita in valori]
    return all(None not in coppia and coppia[0] <= coppia[1] for coppia in coppie) \
        and len(coppie) / 2 <= sum(uno == altro for uno, altro in coppie) < len(coppie)
