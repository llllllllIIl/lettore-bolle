"""Crea 60 bolle finte in PDF e, accanto, la lettura giusta in JSON.

Le prime 40 servono a sviluppare il lettore a regole, le ultime 20 a misurarlo.
Nelle ultime 20 compaiono anche fornitori e diciture che nelle prime 40 non ci sono:
altrimenti la misura direbbe solo che il lettore conosce a memoria il generatore.
"""

import random
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas

from .impostazioni import QUANTE_BOLLE, SVILUPPO
from .modelli import Bolla, Riga

DESTINATARIO = ("Inox Piave Srl", "Via dell'Industria 100", "31000 Località Inventata (TV)")
VETTORI = ["Trasporti Sassobianco Srl", "Autotrasporti Lungalinea Snc"]
MESI = ("gennaio febbraio marzo aprile maggio giugno luglio agosto "
        "settembre ottobre novembre dicembre").split()

# Codice, descrizione, unita', quantita' minima e massima.
LAMIERE = [
    ("LA304-15-2B", "Lamiera AISI 304 2B sp. 1,5 mm 1500x3000", "pz", 1, 40),
    ("LA304-20-2B", "Lamiera AISI 304 2B sp. 2 mm 1500x3000", "pz", 1, 40),
    ("LA316-30-LU", "Lamiera AISI 316L lucida sp. 3 mm 1000x2000 con pellicola protettiva", "pz", 1, 20),
    ("LA304-SAT-10", "Lamiera AISI 304 satinata grana 220 sp. 1 mm 1250x2500 con pellicola", "pz", 1, 60),
    ("NAS-304-08", "Nastro AISI 304 sp. 0,8 mm larghezza 120 mm", "kg", 20, 900),
]
TUBI = [
    ("T4040.2", "Tubo quadro 40x40x2 AISI 304 satinato", "m", 6, 240),
    ("T6030.2", "Tubo rettangolare 60x30x2 AISI 304", "m", 6, 240),
    ("TT-48.3-304", "Tubo tondo 48,3x2 AISI 304 saldato per corrimano, barre da 6 metri", "m", 6, 300),
    ("BT 12/316", "Barra tonda diametro 12 AISI 316", "m", 3, 90),
    ("PI-40-5", "Piatto 40x5 AISI 304", "m", 6, 120),
]
VITERIA = [
    ("933A2-08030", "Vite TE M8x30 UNI 5739 A2-70", "pz", 100, 5000),
    ("933A4-10040", "Vite TE M10x40 UNI 5739 A4-80", "pz", 50, 3000),
    ("934A2-08", "Dado esagonale M8 A2", "pz", 100, 8000),
    ("125A2-10", "Rondella piana 10 A2", "pz", 100, 8000),
    ("7991/M6X20", "Vite testa svasata piana con esagono incassato M6x20 A2", "pz", 100, 4000),
    ("RIV-4X10", "Rivetto a strappo 4x10 inox", "pz", 200, 9000),
]
GUARNIZIONI = [
    ("GU-EPDM-15", "Guarnizione EPDM 15x3 adesiva", "m", 10, 400),
    ("OR 3062", "O-ring 3062 NBR 70", "pz", 10, 900),
    ("SIL-60-TR", "Profilo silicone trasparente 60 shore", "m", 5, 150),
    ("PF.0042", "Piedino regolabile M12 base 60 mm", "pz", 4, 200),
    ("CER-180-SX", "Cerniera inox 180 gradi sinistra con perno smontabile e boccola in nylon", "pz", 2, 80),
]
SALDATURA = [
    ("TIG308L-16", "Bacchetta TIG 308L diametro 1,6 mm", "kg", 5, 60),
    ("MIG316-10", "Filo MIG 316LSi diametro 1 mm bobina da 15 kg", "kg", 15, 300),
    ("DIS-125-60", "Disco lamellare 125 grana 60", "pz", 10, 300),
    ("PASTA-DEC", "Pasta decapante", "kg", 1, 25),
]

FORNITORI = [
    ("Acciai Montebruma Srl", "Via Prima 1 - 31000 Borgo Finto (TV)", LAMIERE),
    ("Tubificio Valdorata S.p.A.", "Via Seconda 22 - 33000 Pieve Inventata (PN)", TUBI),
    ("VITERIA SERRAVENTO S.R.L.", "Via Terza 3/B - 35000 Campo Immaginario (PD)", VITERIA),
    ("Guarnizioni Altabrina Snc", "Viale Quarto 44 - 36000 Colle Fittizio (VI)", GUARNIZIONI),
    ("Forniture Saldolampo Srl", "Via Quinta 5 - 31000 Borgo Finto (TV)", SALDATURA),
    ("Centro Inox Pontelargo S.a.s.", "Via Sesta 66 - 30000 Riva Finta (VE)", LAMIERE + TUBI),
]
FORNITORI_DI_PROVA = [
    ("Metalli Tre Torri di Ventobuono & C. S.n.c.", "Via Settima 7 - 37000 Rocca Finta (VR)", TUBI),
    ("Bulloneria Collescuro S.r.l. Unipersonale", "Via Ottava 8 - 32000 Valle Finta (BL)", VITERIA),
]

DICITURE = {
    "titolo": ["DDT n.", "Bolla di consegna n.", "Documento di trasporto n."],
    "numero": ["Numero", "N. documento", "Numero DDT"],
    "data": ["Data", "Data documento", "Data DDT"],
    "ordine": ["Vs. ordine", "Rif. Vs. ordine", "Ordine cliente"],
    "codice": ["Codice", "Cod. articolo", "Articolo"],
    "descrizione": ["Descrizione", "Descrizione dei beni"],
    "quantita": ["Quantità", "Q.tà", "Qta"],
    "unita": ["UM", "U.M."],
    "totale": ["Totale quantità", "Quantità totale"],
    "righe": ["Numero righe", "Totale righe"],
}
DICITURE_DI_PROVA = {
    "titolo": ["D.D.T. nr.", "Bolla accompagnatoria n°"],
    "numero": ["Nr. bolla", "Doc. N°"],
    "data": ["Data emissione", "Data bolla"],
    "ordine": ["Vostro ordine n.", "Vs. rif. OdA"],
    "codice": ["Cod. art.", "Rif. articolo"],
    "descrizione": ["Denominazione", "Natura dei beni"],
    "quantita": ["Q.tà consegnata", "Quant."],
    "unita": ["Un. mis."],
    "totale": ["Tot. quantità"],
    "righe": ["N. righe"],
}


class Foglio:
    """Una pagina A4 in cui le misure sono in millimetri e la y parte dall'alto."""

    def __init__(self, percorso: Path, carattere: str = "Helvetica"):
        # invariant: niente data di creazione, cosi' rigenerando si ottengono gli stessi file.
        self.tela = Canvas(str(percorso), pagesize=(210 * mm, 297 * mm), invariant=1)
        self.carattere = carattere

    def scrivi(self, x, y, testo, corpo=9, grassetto=False, a_destra=False):
        self.tela.setFont(self.carattere + ("-Bold" if grassetto else ""), corpo)
        disegna = self.tela.drawRightString if a_destra else self.tela.drawString
        disegna(x * mm, (297 - y) * mm, testo)

    def linea(self, x1, y1, x2, y2):
        self.tela.setLineWidth(0.4)
        self.tela.line(x1 * mm, (297 - y1) * mm, x2 * mm, (297 - y2) * mm)

    def riquadro(self, x, y, larghezza, altezza):
        self.tela.setLineWidth(0.4)
        self.tela.rect(x * mm, (297 - y - altezza) * mm, larghezza * mm, altezza * mm)

    def nuova_pagina(self):
        self.tela.showPage()

    def salva(self):
        self.tela.save()


class Caso:
    """Tutto quello che va stampato su una bolla, scelto a caso ma ripetibile."""

    def __init__(self, indice: int):
        self.caso = random.Random(f"bolle-{indice}")
        self.di_prova = indice >= SVILUPPO
        scegli = self.caso.choice
        self.nome, self.indirizzo, articoli = scegli(FORNITORI + FORNITORI_DI_PROVA * self.di_prova)
        self.data = date(2026, 9, 1) + timedelta(days=self.caso.randrange(110))
        self.data_ordine = self.data - timedelta(days=self.caso.randrange(7, 40))
        progressivo = self.caso.randrange(12, 4800)
        self.numero = scegli([f"{progressivo}", f"{progressivo}/A", f"2026/{progressivo:06}", f"DT26-{progressivo:05}"])
        quale = self.caso.randrange(10, 320)
        self.ordine = scegli([f"OF-2026-{quale:03}", f"{quale}/2026", f"OA26-{quale:04}"])
        if self.caso.random() < 0.1:
            self.ordine = None
        self.vettore = scegli(VETTORI)
        self.formato_data = scegli(["{0.day:02}/{0.month:02}/{0.year}", "{0.day:02}-{0.month:02}-{0.year}",
                                    "{0.day:02}.{0.month:02}.{0:%y}"])
        self.migliaia = scegli(["", "."])
        self.decimali = scegli([0, 2, 3])
        lunga = indice % 4 == 2 and self.caso.random() < 0.4
        quante_righe = self.caso.randrange(18, 30) if lunga else self.caso.randrange(1, 9)
        self.righe = []
        for _ in range(quante_righe):
            codice, descrizione, unita, minimo, massimo = scegli(articoli)
            quantita = Decimal(self.caso.randrange(minimo, massimo + 1))
            if unita != "pz" and self.caso.random() < 0.5:
                quantita += Decimal(self.caso.randrange(1, 20)) / 20
            self.righe.append((codice, descrizione, unita, quantita))
        self.totale = sum(riga[3] for riga in self.righe)
        # Ogni tanto sbaglia anche il fornitore: il totale stampato non e' la somma delle righe.
        if self.caso.random() < 0.08:
            self.totale += self.caso.randrange(1, 10)

    def dicitura(self, campo: str) -> str:
        return self.caso.choice(DICITURE[campo] + DICITURE_DI_PROVA[campo] * self.di_prova)

    def scrivi_data(self, giorno: date) -> str:
        return self.formato_data.format(giorno)

    def scrivi_quantita(self, quantita: Decimal, unita: str = "pz") -> str:
        decimali = self.decimali if unita != "pz" else 0
        if quantita % 1:
            decimali = max(decimali, 2)
        inglese = f"{quantita:,.{decimali}f}"
        return inglese.replace(",", "_").replace(".", ",").replace("_", self.migliaia)

    def a_capo(self, descrizione: str, larghezza: int) -> list[str]:
        righe = [""]
        for parola in descrizione.split():
            if len(righe[-1]) + len(parola) >= larghezza:
                righe.append("")
            righe[-1] = f"{righe[-1]} {parola}".strip()
        return righe

    def risposta(self, con_totale: bool, con_righe: bool) -> Bolla:
        return Bolla(
            numero=self.numero, fornitore=self.nome, data=self.data, numero_ordine=self.ordine,
            righe=[Riga(codice_fornitore=c, descrizione=d, quantita=q) for c, d, _, q in self.righe],
            totale_quantita=self.totale if con_totale else None,
            numero_righe=len(self.righe) if con_righe else None,
        )


def piede(foglio: Foglio, caso: Caso, y: float):
    """La parte che c'e' su tutte le bolle e che non interessa: date, numeri e ditte di troppo."""
    foglio.scrivi(15, y, "Causale del trasporto: Vendita", 8)
    foglio.scrivi(80, y, f"Aspetto dei beni: {caso.caso.choice(['Pallet', 'Scatole', 'Fasci'])}", 8)
    foglio.scrivi(147, y, f"N. colli: {caso.caso.randrange(1, 12)}", 8)
    foglio.scrivi(15, y + 6, f"Vettore: {caso.vettore}", 8)
    foglio.scrivi(80, y + 6, f"Inizio trasporto: {caso.scrivi_data(caso.data + timedelta(days=1))} ore 08:30", 8)
    foglio.scrivi(147, y + 6, f"Peso lordo kg {caso.caso.randrange(20, 2400)}", 8)
    foglio.scrivi(15, y + 16, "Firma conducente", 8)
    foglio.scrivi(80, y + 16, "Firma destinatario", 8)


def classica(percorso: Path, caso: Caso) -> Bolla:
    """Riquadri in alto con l'etichetta sopra e il valore sotto, tabella con le righe disegnate."""
    f = Foglio(percorso)
    f.scrivi(15, 18, caso.nome, 14, grassetto=True)
    f.scrivi(15, 24, caso.indirizzo)
    f.scrivi(15, 29, "P.IVA 00000000000 - Tel. 0000 000000")
    f.scrivi(120, 18, "DOCUMENTO DI TRASPORTO", 11, grassetto=True)
    f.scrivi(120, 23, "(D.P.R. 472 del 14/08/1996)", 7)
    f.scrivi(120, 34, "Spett.le", 8)
    for i, testo in enumerate(DESTINATARIO):
        f.scrivi(120, 39 + i * 5, testo, 10, grassetto=i == 0)
    caselle = [(15, caso.dicitura("numero"), caso.numero), (55, caso.dicitura("data"), caso.scrivi_data(caso.data)),
               (95, caso.dicitura("ordine"), caso.ordine or ""),
               (145, "Data ordine", caso.scrivi_data(caso.data_ordine) if caso.ordine else "")]
    f.riquadro(13, 58, 184, 12)
    for x, etichetta, valore in caselle:
        f.scrivi(x, 62, etichetta, 7)
        f.scrivi(x, 68, valore, 10, grassetto=True)
    y = 80
    f.scrivi(15, y, caso.dicitura("codice"), 8, grassetto=True)
    f.scrivi(55, y, caso.dicitura("descrizione"), 8, grassetto=True)
    f.scrivi(152, y, caso.dicitura("unita"), 8, grassetto=True)
    f.scrivi(195, y, caso.dicitura("quantita"), 8, grassetto=True, a_destra=True)
    f.linea(13, y + 2, 197, y + 2)
    for codice, descrizione, unita, quantita in caso.righe:
        y += 8
        f.scrivi(15, y, codice)
        f.scrivi(152, y, unita)
        f.scrivi(195, y, caso.scrivi_quantita(quantita, unita), a_destra=True)
        for i, pezzo in enumerate(caso.a_capo(descrizione, 52)):
            y += 4 if i else 0
            f.scrivi(55, y, pezzo)
        f.linea(13, y + 2.5, 197, y + 2.5)
    f.scrivi(15, 230, f"{caso.dicitura('righe')}: {len(caso.righe)}")
    piede(f, caso, 245)
    f.salva()
    return caso.risposta(con_totale=False, con_righe=True)


def in_linea(percorso: Path, caso: Caso) -> Bolla:
    """Numero e data in una frase; nella tabella la quantita' viene prima del codice."""
    f = Foglio(percorso)
    f.scrivi(195, 18, caso.nome, 13, grassetto=True, a_destra=True)
    f.scrivi(195, 24, caso.indirizzo, a_destra=True)
    f.scrivi(15, 40, "Destinatario:")
    for i, testo in enumerate(DESTINATARIO):
        f.scrivi(40, 40 + i * 5, testo)
    f.scrivi(15, 62, f"{caso.dicitura('titolo')} {caso.numero} del {caso.scrivi_data(caso.data)}", 12, grassetto=True)
    if caso.ordine:
        f.scrivi(15, 69, f"{caso.dicitura('ordine')} {caso.ordine} del {caso.scrivi_data(caso.data_ordine)}")
    y = 82
    f.linea(15, y - 5, 195, y - 5)
    f.scrivi(35, y, caso.dicitura("quantita"), grassetto=True, a_destra=True)
    f.scrivi(40, y, caso.dicitura("unita"), grassetto=True)
    f.scrivi(55, y, caso.dicitura("codice"), grassetto=True)
    f.scrivi(90, y, caso.dicitura("descrizione"), grassetto=True)
    f.linea(15, y + 2, 195, y + 2)
    for codice, descrizione, unita, quantita in caso.righe:
        y += 7
        f.scrivi(35, y, caso.scrivi_quantita(quantita, unita), a_destra=True)
        f.scrivi(40, y, unita.upper())
        f.scrivi(55, y, codice)
        for i, pezzo in enumerate(caso.a_capo(descrizione, 60)):
            y += 4.5 if i else 0
            f.scrivi(90, y, pezzo)
    f.linea(15, y + 4, 195, y + 4)
    f.scrivi(15, y + 10, f"{caso.dicitura('totale')}: {caso.scrivi_quantita(caso.totale)}", grassetto=True)
    piede(f, caso, 250)
    f.salva()
    return caso.risposta(con_totale=True, con_righe=False)


def gestionale(percorso: Path, caso: Caso) -> Bolla:
    """La stampa di un vecchio gestionale: caratteri fissi, colate sotto le righe, piu' pagine."""
    f = Foglio(percorso, "Courier")
    etichette = [caso.dicitura(c) for c in ("numero", "data", "ordine", "codice", "descrizione", "unita", "quantita")]
    numero, data, ordine, codice_, descrizione_, unita_, quantita_ = etichette
    per_pagina = 13
    pagine = [caso.righe[i:i + per_pagina] for i in range(0, len(caso.righe), per_pagina)]
    posizione = 0
    for n, righe in enumerate(pagine, 1):
        f.scrivi(12, 15, caso.nome.upper(), 10, grassetto=True)
        f.scrivi(150, 15, f"Pag. {n} di {len(pagine)}")
        f.scrivi(12, 20, caso.indirizzo)
        f.scrivi(12, 30, f"{numero}: {caso.numero}")
        f.scrivi(80, 30, f"{data}: {caso.scrivi_data(caso.data)}")
        if caso.ordine:
            f.scrivi(12, 35, f"{ordine}: {caso.ordine}")
        f.scrivi(80, 35, "Agente: 04")
        f.scrivi(12, 45, f"DESTINATARIO: {DESTINATARIO[0].upper()}")
        f.scrivi(12, 50, f"{DESTINATARIO[1]} {DESTINATARIO[2]}")
        f.scrivi(12, 58, "-" * 96)
        f.scrivi(12, 62, "Pos.")
        f.scrivi(24, 62, codice_)
        f.scrivi(60, 62, descrizione_)
        f.scrivi(140, 62, "Colli")
        f.scrivi(153, 62, unita_)
        f.scrivi(197, 62, quantita_, a_destra=True)
        f.scrivi(12, 66, "-" * 96)
        y = 66
        for codice, descrizione, unita, quantita in righe:
            posizione += 1
            y += 6
            f.scrivi(12, y, f"{posizione * 10:03}")
            f.scrivi(24, y, codice)
            f.scrivi(140, y, str(caso.caso.randrange(1, 5)))
            f.scrivi(153, y, unita.upper())
            f.scrivi(197, y, caso.scrivi_quantita(quantita, unita), a_destra=True)
            for i, pezzo in enumerate(caso.a_capo(descrizione, 40)):
                y += 4 if i else 0
                f.scrivi(60, y, pezzo)
            if caso.caso.random() < 0.3:
                y += 4
                f.scrivi(60, y, f"Colata {caso.caso.randrange(10000, 99999)}")
        f.scrivi(12, y + 6, "-" * 96)
        if n < len(pagine):
            f.scrivi(150, y + 11, "segue")
            f.nuova_pagina()
    f.scrivi(12, y + 11, f"{caso.dicitura('righe')}: {len(caso.righe)}")
    f.scrivi(197, y + 11, f"{caso.dicitura('totale')}: {caso.scrivi_quantita(caso.totale)}", a_destra=True)
    piede(f, caso, 258)
    f.salva()
    return caso.risposta(con_totale=True, con_righe=True).model_copy(update={"fornitore": caso.nome.upper()})


def moderna(percorso: Path, caso: Caso) -> Bolla:
    """Data in lettere, ordine scritto dentro la tabella, quantita' ordinata accanto alla consegnata."""
    f = Foglio(percorso)
    mese = MESI[caso.data.month - 1]
    f.scrivi(15, 25, "Documento di trasporto", 18)
    for i, (etichetta, valore) in enumerate([
        (caso.dicitura("numero"), caso.numero),
        (caso.dicitura("data"), f"{caso.data.day} {mese} {caso.data.year}"),
        ("Pagamento", "Bonifico 60 giorni"),
    ]):
        f.scrivi(15, 38 + i * 6, etichetta)
        f.scrivi(55, 38 + i * 6, valore, grassetto=True)
    f.scrivi(120, 38, "Mittente", 8)
    f.scrivi(120, 43, caso.nome, 10, grassetto=True)
    f.scrivi(120, 48, caso.indirizzo, 7)
    f.scrivi(120, 57, "Destinatario", 8)
    f.scrivi(120, 62, DESTINATARIO[0], 10, grassetto=True)
    f.scrivi(120, 67, f"{DESTINATARIO[1]}, {DESTINATARIO[2]}", 7)
    y = 82
    f.scrivi(15, y, caso.dicitura("codice"), 8)
    f.scrivi(50, y, caso.dicitura("descrizione"), 8)
    f.scrivi(140, y, caso.dicitura("unita"), 8)
    f.scrivi(170, y, "Ordinata", 8, a_destra=True)
    f.scrivi(195, y, "Consegnata", 8, a_destra=True)
    f.linea(15, y + 2, 195, y + 2)
    if caso.ordine:
        y += 7
        f.scrivi(50, y, f"{caso.dicitura('ordine')} {caso.ordine} del {caso.scrivi_data(caso.data_ordine)}")
    for codice, descrizione, unita, quantita in caso.righe:
        y += 7
        ordinata = quantita + caso.caso.choice([0, 0, 0, 10, 50])
        f.scrivi(15, y, codice, grassetto=True)
        f.scrivi(140, y, unita)
        f.scrivi(170, y, caso.scrivi_quantita(ordinata, unita), a_destra=True)
        f.scrivi(195, y, caso.scrivi_quantita(quantita, unita), grassetto=True, a_destra=True)
        for i, pezzo in enumerate(caso.a_capo(descrizione, 50)):
            y += 4.5 if i else 0
            f.scrivi(50, y, pezzo)
    f.linea(15, y + 3, 195, y + 3)
    piede(f, caso, 250)
    f.salva()
    return caso.risposta(con_totale=False, con_righe=False)


IMPAGINAZIONI = [classica, in_linea, gestionale, moderna]


def genera(cartella: Path, indici: range = range(QUANTE_BOLLE)) -> None:
    cartella.mkdir(parents=True, exist_ok=True)
    for indice in indici:
        nome = cartella / f"bolla-{indice + 1:02}"
        impaginazione = IMPAGINAZIONI[indice % len(IMPAGINAZIONI)]
        giusta = impaginazione(nome.with_suffix(".pdf"), Caso(indice))
        testo = giusta.model_dump_json(by_alias=True, indent=2)
        nome.with_suffix(".json").write_text(testo + "\n", encoding="utf-8", newline="\n")


def genera_per_commessa_pronta(cartella: Path) -> None:
    """Una bolla che combacia con un ordine dei dati dimostrativi di Commessa Pronta.

    Li' il numero degli ordini contiene l'anno in corso, quindi serve una bolla per ogni anno.
    """
    for data, data_ordine in ((date(2026, 12, 22), date(2026, 12, 10)), (date(2027, 1, 4), date(2026, 12, 22))):
        anno = data.year
        caso = Caso(0)
        caso.nome, caso.indirizzo = "Acciai Montelvo Srl", "Via Nona 9 - 31000 Borgo Finto (TV)"
        caso.numero, caso.data = "2405", data
        caso.ordine, caso.data_ordine = f"F{anno % 100}-114", data_ordine
        caso.righe = [("AM304-1020-10", "Lamiera AISI 304 2B 1000x2000 sp. 1,0", "pz", Decimal(10))]
        classica(cartella / f"commessa-pronta-{anno}.pdf", caso)
