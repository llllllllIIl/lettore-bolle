"""Controlli sulla bolla letta. Valgono per tutti e due i lettori e per le correzioni a mano.

Non correggono niente: indicano a chi rivede dove guardare.
"""

import re
from collections import Counter
from decimal import Decimal
from itertools import pairwise
from typing import NamedTuple

from .celle import celle, leggi_quantita, sembra_un_codice
from .modelli import Bolla, Riga
from .parole import ETICHETTE_ORDINE, NON_ARRIVATO, NON_FORNITORE, NUMERO_ORDINE, SOCIETA
from .testo import FINE_PAGINA
from .valori import date_nel_testo, numeri_nel_testo, scrivi_numero

NON_TROVATO = "non trovato nel documento"


class Segnalazione(NamedTuple):
    campo: str  # "data" oppure "righe.2.quantita"
    messaggio: str
    blocca: bool = False  # True: senza questo dato Commessa Pronta non accetterebbe la bolla

    def __str__(self) -> str:
        return f"{self.campo}: {self.messaggio}"


def controlla(bolla: Bolla, testo: str) -> list[Segnalazione]:
    segnalazioni = controlla_pagine(testo) + controlla_intestazione(bolla, testo)
    pezzi = dividi_per_riga(bolla.righe, testo)
    for i, (riga, (sopra, pezzo)) in enumerate(zip(bolla.righe, pezzi)):
        for campo, messaggio, blocca in controlla_riga(riga, sopra, pezzo, testo):
            segnalazioni.append(Segnalazione(f"righe.{i}.{campo}", messaggio, blocca))
    return segnalazioni + controlla_conti(bolla) + cerca_righe_dimenticate(bolla.righe, testo)


def controlla_pagine(testo: str) -> list[Segnalazione]:
    """Se una pagina e' una scansione le sue righe mancano, e dal resto della bolla non si capirebbe."""
    vuote = [str(n) for n, pagina in enumerate(testo.split(FINE_PAGINA), 1) if not pagina.strip()]
    if not vuote:
        return []
    return [Segnalazione("pagine", f"nessun testo a pagina {', '.join(vuote)}: guarda se ci sono righe da aggiungere")]


def controlla_intestazione(bolla: Bolla, testo: str) -> list[Segnalazione]:
    segnalazioni = []
    for campo in ("numero", "fornitore", "numero_ordine"):
        valore = getattr(bolla, campo)
        if not valore:
            segnalazioni.append(Segnalazione(campo, "manca", blocca=campo != "numero_ordine"))
        elif not contiene(testo, valore):
            segnalazioni.append(Segnalazione(campo, NON_TROVATO))
        elif campo == "numero_ordine":
            segnalazioni += [Segnalazione(campo, f"c'è anche l'ordine {altro}: guarda se vale per qualche riga")
                             for altro in altri_ordini(valore, testo)]
        elif campo == "fornitore":
            segnalazioni += [Segnalazione(campo, f"c'è anche {ditta}: guarda quale delle due ha spedito la merce")
                             for ditta in altre_ditte(bolla, testo)]
    if not bolla.data:
        segnalazioni.append(Segnalazione("data", "manca", blocca=True))
    elif bolla.data not in date_nel_testo(testo):
        segnalazioni.append(Segnalazione("data", NON_TROVATO))
    elif e_di_qualcos_altro(bolla, testo):
        segnalazioni.append(Segnalazione("data", "forse è quella dell'ordine o della firma: controllala"))
    if not bolla.righe:
        segnalazioni.append(Segnalazione("righe", "nessuna riga letta", blocca=True))
    return segnalazioni


def altri_ordini(numero: str, testo: str) -> list[str]:
    """Quelli scritti accanto a un'etichetta come "Vs. ordine", o incolonnati sotto il numero letto.

    "51" e "51/2026" sono lo stesso.
    """
    trovati = re.findall(rf"(?:{ETICHETTE_ORDINE[0]})[ .:]*({NUMERO_ORDINE})", testo, re.IGNORECASE)
    for linea, sotto in pairwise(linea for linea in testo.splitlines() if linea.strip()):
        if qui := re.search(rf"(?<!\S){re.escape(numero)}(?!\S)", linea):
            incolonnato = re.compile(rf"(?<!\S)(?<!\S ){NUMERO_ORDINE}(?=\s\s|\s+del\s|$)", re.IGNORECASE)
            trovati += [altro.group()] if (altro := incolonnato.match(sotto, qui.start())) else []
    return sorted({altro for altro in trovati if not altro.startswith(numero) and not numero.startswith(altro)})


def altre_ditte(bolla: Bolla, testo: str) -> list[str]:
    """Le ragioni sociali sopra gli articoli che non sono il fornitore, noi o chi trasporta."""
    linee = testo.splitlines()
    codice = bolla.righe[0].codice_fornitore if bolla.righe else ""
    primo = next((i for i, linea in enumerate(linee) if codice and contiene(linea, codice)), 0)
    nomi = {testo for linea in linee[:primo] for _, _, testo in celle(linea)
            if re.search(rf"\w{{3}}.*{SOCIETA}", testo, re.IGNORECASE)
            and not re.search(f"{NON_FORNITORE}|transport|peso", testo, re.IGNORECASE)}
    return sorted(nome for nome in nomi if not contiene(nome, bolla.fornitore) and not contiene(bolla.fornitore, nome))


def e_di_qualcos_altro(bolla: Bolla, testo: str) -> bool:
    """La data compare una volta sola, e accanto ha il numero dell'ordine oppure sta sotto gli articoli."""
    linee = [linea for linea in testo.splitlines() if linea.strip()]
    con_la_data = [i for i, linea in enumerate(linee) if bolla.data in date_nel_testo(linea)]
    if len(con_la_data) != 1 or not bolla.numero or contiene(linee[con_la_data[0]], bolla.numero):
        return False
    qui = con_la_data[0]
    vicino = linee[qui - 1:qui + 1] if re.match(r"\s*(?:del|data)\b", linee[qui], re.IGNORECASE) else [linee[qui]]
    articoli = [i for i, linea in enumerate(linee) for riga in bolla.righe
                if riga.codice_fornitore and contiene(linea, riga.codice_fornitore)]
    return bool(bolla.numero_ordine) and contiene("\n".join(vicino), bolla.numero_ordine) \
        or bool(articoli) and qui > max(articoli)


def controlla_riga(riga: Riga, sopra: str, pezzo: str, testo: str) -> list[Segnalazione]:
    segnalazioni = []
    if not riga.codice_fornitore:
        segnalazioni.append(Segnalazione("codice_fornitore", "manca", blocca=True))
    elif not contiene(testo, riga.codice_fornitore):
        segnalazioni.append(Segnalazione("codice_fornitore", NON_TROVATO))
    # Una descrizione a capo ha altre celle in mezzo, quindi si cercano le singole parole.
    if not riga.descrizione:
        segnalazioni.append(Segnalazione("descrizione", "manca"))
    elif not all(contiene(sopra + pezzo, parola) for parola in riga.descrizione.split()):
        segnalazioni.append(Segnalazione("descrizione", NON_TROVATO))
    if scritta := re.search(NON_ARRIVATO, riga.descrizione, re.IGNORECASE):
        segnalazioni.append(Segnalazione("quantita", f"c'è scritto «{scritta.group()}…»: guarda se è arrivata"))
    if riga.quantita is None:
        segnalazioni.append(Segnalazione("quantita", "manca o non è un numero", blocca=True))
    elif riga.quantita <= 0:
        segnalazioni.append(Segnalazione("quantita", "deve essere maggiore di zero", blocca=True))
    elif riga.quantita not in numeri_nel_testo(sopra + pezzo):
        segnalazioni.append(Segnalazione("quantita", "non trovata vicino a questo codice nel documento"))
    elif riga.quantita % 1 and re.search(r"(?<!\S)(?:pz|pcs|nr)\b", pezzo.split("\n")[0], re.IGNORECASE):
        segnalazioni.append(Segnalazione("quantita", "sono pezzi, ma c'è la virgola: forse separa le migliaia"))
    return segnalazioni


def controlla_conti(bolla: Bolla) -> list[Segnalazione]:
    segnalazioni = []
    somma = sum((riga.quantita or Decimal(0) for riga in bolla.righe), Decimal(0))
    if bolla.totale_quantita is not None and bolla.totale_quantita != somma:
        messaggio = (f"il documento dichiara {scrivi_numero(bolla.totale_quantita)}, "
                     f"la somma delle righe è {scrivi_numero(somma)}")
        segnalazioni.append(Segnalazione("totale_quantita", messaggio))
    if bolla.numero_righe is not None and bolla.numero_righe != len(bolla.righe):
        messaggio = f"il documento dichiara {bolla.numero_righe} righe, ne sono state lette {len(bolla.righe)}"
        segnalazioni.append(Segnalazione("numero_righe", messaggio))
    return segnalazioni


def cerca_righe_dimenticate(righe: list[Riga], testo: str) -> list[Segnalazione]:
    """Le linee non lette che hanno un numero incolonnato con le quantita'.

    Conta soprattutto la posizione: se si usassero le regole del lettore, sfuggirebbe quello che e' sfuggito a lui.
    """
    linee = [celle(linea) for linea in testo.splitlines()]
    codici = Counter(riga.codice_fornitore.lower() for riga in righe if riga.codice_fornitore)
    quantita = {riga.quantita for riga in righe} - {None}
    con_il_codice = {i: cella for i, linea in reversed([*enumerate(linee)])
                     for cella in reversed(linea) if cella[2].lower() in codici}  # la prima di ogni linea
    lette = sorted(con_il_codice)
    inizi = {inizio for inizio, _, _ in con_il_codice.values()}
    fini = {fine for i in lette for _, fine, testo in linee[i] if leggi_quantita(testo) in quantita}
    nel_documento = Counter(codice.lower() for i, (_, _, codice) in con_il_codice.items()
                            if any(fine in fini and leggi_quantita(testo) for _, fine, testo in linee[i]))
    dimenticate = [codice.upper() for codice, volte in nel_documento.items() if volte > codici[codice]]
    for i in sorted(set(range(len(linee))) - set(lette)):
        numeri = [testo for _, fine, testo in linee[i] if fine in fini and leggi_quantita(testo)]
        codice = next((testo for inizio, _, testo in linee[i] if inizio in inizi), "")
        if numeri and codice and (len(linee[i]) > 2 or sembra_un_codice(codice)):
            dimenticate.append(codice)
        elif numeri and lette[0] < i < lette[-1] + 3:  # un altro lotto dello stesso articolo?
            dimenticate.append(numeri[0])
    return [Segnalazione("righe", f"nel documento c'è anche {scritta}: guarda se è una riga da aggiungere")
            for scritta in dimenticate]


def contiene(testo: str, valore: str) -> bool:
    """Cerca il valore intero: '24' non si trova dentro '2412' ne' '24/A'. Maiuscole e spazi non contano."""
    parole = r"\s+".join(re.escape(parola) for parola in valore.split())
    return re.search(rf"(?<![\w/-]){parole}(?![\w/-]|\.\w)", testo, re.IGNORECASE) is not None


def dividi_per_riga(righe: list[Riga], testo: str) -> list[tuple[str, str]]:
    """Per ogni riga, il pezzo di documento che parte dal suo codice e le due linee sopra.

    Serve a non accettare una quantita' che nel documento c'e', ma appartiene a un altro articolo.
    Le linee sopra servono quando il codice e' piu' in basso del resto: celle centrate, o codice sotto la descrizione.
    """
    linee = [linea for linea in testo.splitlines() if linea.strip()]
    inizi, da_qui = [], 0
    for riga in righe:
        dove = next((i for i in range(da_qui, len(linee)) if contiene(linee[i], riga.codice_fornitore)), None)
        inizi.append(dove)
        da_qui = da_qui if dove is None else dove + 1
    pezzi = []
    for n, inizio in enumerate(inizi):
        if inizio is None:
            pezzi.append(("", ""))
            continue
        prossimo = next((i for i in inizi[n + 1:] if i is not None), len(linee))
        precedente = next((i for i in reversed(inizi[:n]) if i is not None), -1)
        sopra = "\n".join([*linee[max(precedente + 1, inizio - 2, 0):inizio], ""])
        pezzi.append((sopra, "\n".join(linee[inizio:min(prossimo, inizio + 4)])))
    return pezzi
