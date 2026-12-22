"""Dal PDF al testo: qui contano le posizioni sul foglio, quindi i PDF hanno caratteri di larghezza diversa."""

import time
from io import BytesIO

import pytest
from PIL import Image
from pypdf import PdfWriter
from pypdf.generic import ArrayObject, DictionaryObject, NameObject, NumberObject, StreamObject
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from lettore import testo
from lettore.modelli import ErroreLettura
from lettore.regole import leggi
from lettore.testo import estrai_testo

COLONNE = [40, 110, 330, 400, 470]
TITOLI = ["Articolo", "Descrizione", "U.M.", "Ordinata", "Consegnata"]


def disegna(*scritte, linee=(), gira=False) -> bytes:
    """Ogni scritta e' (x, y, testo) oppure (x, y, testo, "destra") se finisce in x."""
    file = BytesIO()
    tela = Canvas(file)
    tela.setFont("Helvetica", 9)
    if gira:  # come fanno certe stampanti: il foglio e' in verticale e viene mostrato in orizzontale
        tela.setPageRotation(90)
        tela.translate(595, 0)
        tela.rotate(90)
    for x, y, scritta, *destra in scritte:
        (tela.drawRightString if destra else tela.drawString)(x, y, scritta)
    for y in linee:
        tela.line(40, y, 540, y)
    tela.save()
    return file.getvalue()


def titoli(y):
    return [(x, y, titolo) for x, titolo in zip(COLONNE, TITOLI, strict=True)]


def test_i_numeri_allineati_a_destra_restano_nella_loro_colonna():
    pdf = disegna(*titoli(700),
                  (40, 685, "VT-10"), (110, 685, "Vite"), (330, 685, "PZ"),
                  (440, 685, "1.250", "destra"), (520, 685, "1.000", "destra"),
                  (40, 670, "PF-9"), (110, 670, "Piastra illuminata lillipuziana 20x20"), (330, 670, "PZ"),
                  (440, 670, "8", "destra"), (520, 670, "4", "destra"))
    righe = leggi(estrai_testo(pdf)).righe
    assert [(r.codice_fornitore, r.descrizione, r.quantita) for r in righe] == [
        ("VT-10", "Vite", 1000), ("PF-9", "Piastra illuminata lillipuziana 20x20", 4)]


@pytest.mark.parametrize("con_le_linee", [True, False])
def test_celle_centrate_in_verticale(con_le_linee):
    """Word e i browser centrano il codice accanto a una descrizione di due righe, che comincia piu' in alto."""
    alto = 16 if con_le_linee else 22  # senza linee disegnate a separare gli articoli resta solo lo spazio
    y1, y2 = 680, 680 - alto - 8
    pdf = disegna(*titoli(700),
                  (110, y1, "Boccola in bronzo"), (330, y1, "PZ"), (520, y1, "40", "destra"), (40, y1, "B-1"),
                  (110, y2, "Distanziale tornito"), (110, y2 - 11, "con foro passante"),
                  (40, y2 - 5.5, "D-7"), (330, y2 - 5.5, "PZ"), (520, y2 - 5.5, "16", "destra"),
                  linee=[692, y1 - 5, y2 - 18] if con_le_linee else ())
    righe = leggi(estrai_testo(pdf)).righe
    assert [(r.codice_fornitore, r.descrizione, r.quantita) for r in righe] == [
        ("B-1", "Boccola in bronzo", 40), ("D-7", "Distanziale tornito con foro passante", 16)]


def test_il_grassetto_finto_non_raddoppia_le_lettere():
    assert estrai_testo(disegna((40, 700, "Bolla n. 1100"), (40.3, 700, "Bolla n. 1100"))) .strip() == "Bolla n. 1100"


def test_pagina_girata():
    assert "Bolla n. 12" in estrai_testo(disegna((40, 500, "Bolla n. 12 del 05/11/2026"), gira=True))


def test_un_pdf_pieno_di_testo_viene_rifiutato_subito(monkeypatch):
    monkeypatch.setattr(testo, "LETTERE_MASSIME", 100)
    with pytest.raises(ErroreLettura, match="troppi elementi"):
        estrai_testo(disegna(*[(40, 700 - 10 * i, "Vite a testa esagonale") for i in range(10)]))


def pesante(istruzioni: bytes, modulo: bytes = b"") -> bytes:
    """Un PDF scritto a mano: una pagina con queste istruzioni e un modulo M da richiamare con "/M Do"."""
    pdf = PdfWriter()
    pagina = pdf.add_blank_page(595, 842)
    font = DictionaryObject({NameObject("/F1"): DictionaryObject({
        NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica")})})
    m = StreamObject()
    m.set_data(modulo)
    m.update({NameObject("/Type"): NameObject("/XObject"), NameObject("/Subtype"): NameObject("/Form"),
              NameObject("/BBox"): ArrayObject(map(NumberObject, (0, 0, 595, 842))),
              NameObject("/Resources"): DictionaryObject({NameObject("/Font"): font})})
    contenuto = StreamObject()
    contenuto.set_data(istruzioni)
    pagina[NameObject("/Contents")] = pdf._add_object(contenuto)
    pagina[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): font, NameObject("/XObject"): DictionaryObject({NameObject("/M"): pdf._add_object(m)})})
    file = BytesIO()
    pdf.write(file)
    return file.getvalue()


@pytest.mark.parametrize("istruzioni, modulo", [
    (b"BT /F1 9 Tf 40 700 Td (" + b"x" * 1100 + b") Tj ET", b""),
    (b"BT /F1 9 Tf 40 700 Td <" + b"78" * 1100 + b"> Tj ET", b""),
    (b"BT /F1 9 Tf 40 700 Td (a(b(" + b"x" * 1100 + b"))) Tj ET", b""),  # parentesi dentro le parentesi
    (b"/M Do " * 30, b"BT /F1 9 Tf 40 700 Td (" + b"x" * 50 + b") Tj ET"),  # il modulo e' piccolo, ma stampato 30 volte
    (b"BT /F1 9 Tf 40 700 Td (\\)" + b"x" * 1100 + b") Tj ET", b""),  # "\\)" non chiude la scritta
    (b"BT /F1 9 Tf 40 700 Td (" + b"x" * 1100, b""),  # non si chiude mai
])
def test_si_conta_quello_che_verrebbe_stampato(monkeypatch, istruzioni, modulo):
    monkeypatch.setattr(testo, "LETTERE_MASSIME", 1000)
    with pytest.raises(ErroreLettura, match="troppi elementi"):
        estrai_testo(pesante(istruzioni, modulo))


def test_un_modulo_dentro_il_pdf_si_legge():
    """Molti programmi mettono li' il testo della bolla."""
    assert "Bolla n. 12" in estrai_testo(pesante(b"/M Do", b"BT /F1 9 Tf 40 700 Td (Bolla n. 12) Tj ET"))


def test_si_contano_solo_le_scritte():
    """Una bolla ha molti piu' comandi che lettere: bordi, posizioni, colori."""
    assert testo.conta_lettere(b") 0 0 1 rg 40 700 595 842 re f BT (Vite (inox)) Tj <4D38> Tj ET") == 13


def test_un_modulo_che_richiama_se_stesso():
    pdf = PdfWriter(clone_from=BytesIO(pesante(b"/M Do", b"/M Do")))
    risorse = pdf.pages[0]["/Resources"]
    risorse["/XObject"]["/M"]["/Resources"][NameObject("/XObject")] = risorse["/XObject"]
    file = BytesIO()
    pdf.write(file)
    with pytest.raises(ErroreLettura, match="troppi elementi"):
        estrai_testo(file.getvalue())


def test_ogni_modulo_si_pesa_una_volta_sola(monkeypatch):
    """Sei moduli uno dentro l'altro, ognuno richiamato con otto nomi: a pesarli ogni volta sarebbero 37.000."""
    pdf = PdfWriter(clone_from=BytesIO(pesante(b"/M Do")))
    font = pdf.pages[0]["/Resources"]["/Font"]
    dentro = None
    for livello in range(6):
        modulo = StreamObject()
        modulo.set_data(b" ".join(b"/M%d Do" % n for n in range(8)) if livello else b"BT /F1 9 Tf (Vite inox) Tj ET")
        risorse = DictionaryObject({NameObject("/Font"): font})
        if livello:
            risorse[NameObject("/XObject")] = DictionaryObject({NameObject(f"/M{n}"): dentro for n in range(8)})
        modulo.update({NameObject("/Type"): NameObject("/XObject"), NameObject("/Subtype"): NameObject("/Form"),
                       NameObject("/BBox"): ArrayObject(map(NumberObject, (0, 0, 595, 842))),
                       NameObject("/Resources"): risorse})
        dentro = pdf._add_object(modulo)
    pdf.pages[0]["/Resources"]["/XObject"][NameObject("/M")] = dentro
    file = BytesIO()
    pdf.write(file)
    pesati = []
    conta_lettere = testo.conta_lettere
    monkeypatch.setattr(testo, "conta_lettere", lambda istruzioni: pesati.append(1) or conta_lettere(istruzioni))
    with pytest.raises(ErroreLettura, match="troppi elementi"):
        estrai_testo(file.getvalue())
    assert len(pesati) == 7  # la pagina e i suoi sei moduli


def test_un_logo_e_una_pagina_vuota_non_danno_fastidio():
    file = BytesIO()
    tela = Canvas(file)
    tela.drawInlineImage(Image.new("RGB", (4, 4)), 40, 760, 30, 30)
    tela.drawImage(ImageReader(Image.new("RGB", (4, 4))), 80, 760, 30, 30)
    tela.drawString(40, 700, "Bolla n. 12")
    tela.save()
    pdf = PdfWriter(clone_from=file)
    pdf.add_blank_page()
    con_pagina_vuota = BytesIO()
    pdf.write(con_pagina_vuota)
    assert estrai_testo(con_pagina_vuota.getvalue()).split() == ["Bolla", "n.", "12"]


def test_le_scritte_girate_sul_margine_non_si_leggono():
    file = BytesIO()
    tela = Canvas(file)
    tela.drawString(40, 700, "Bolla n. 12")
    tela.rotate(90)
    tela.drawString(700, -100, "Modulo 7 rev. 2")
    tela.save()
    assert estrai_testo(file.getvalue()).split() == ["Bolla", "n.", "12"]


def test_troppi_pezzi_su_una_linea():
    with pytest.raises(ErroreLettura, match="troppi pezzi"):
        estrai_testo(disegna(*[(10 + 12 * i, 700, "x") for i in range(45)]))


def test_il_nome_in_grande_va_a_capo():
    file = BytesIO()
    tela = Canvas(file)
    tela.setFont("Helvetica-Bold", 16)
    tela.drawString(40, 780, "Guarnizioni Provarossa")
    tela.drawString(40, 762, "Triveneto S.r.l.")
    tela.setFont("Helvetica", 9)
    for y, scritta in ((778, "Via Finta, 3"), (766, "31015 Conegliano (TV)"), (754, "Tel. 0438 000000")):
        tela.drawString(330, y, scritta)
    tela.save()
    assert leggi(estrai_testo(file.getvalue())).fornitore == "Guarnizioni Provarossa Triveneto S.r.l."


@pytest.mark.parametrize("scritte, vuote", [
    ([], 0),
    ([(700, 540)], 2),  # una riga disegnata separa, anche se le due scritte sono vicine
    ([(700, 38)], 0),  # ma non se sta da un'altra parte
])
def test_le_righe_disegnate_separano(scritte, vuote):
    file = BytesIO()
    tela = Canvas(file)
    tela.setFont("Helvetica", 9)
    tela.drawString(40, 703, "Boccola")
    tela.drawString(40, 691, "Distanziale")
    tela.line(39, 600, 39, 800)  # un bordo verticale non separa niente
    for y, fine in scritte:
        tela.line(20, y, fine, y)
    tela.save()
    assert estrai_testo(file.getvalue()).count("\n") - 1 == vuote


def test_due_scritte_grandi_lontane_restano_due():
    file = BytesIO()
    tela = Canvas(file)
    for y, corpo, scritta in ((780, 16, "Officina Provarossa"), (700, 16, "Bolla n. 12"), (690, 9, "Via Finta 3"),
                              (680, 9, "Conegliano"), (670, 9, "Tel. 0438 000000")):
        tela.setFont("Helvetica", corpo)
        tela.drawString(40, y, scritta)
    tela.save()
    assert "Officina Provarossa Bolla" not in estrai_testo(file.getvalue())


def test_le_lettere_legate_tornano_due():
    """Certi caratteri stampano "fi" come un segno solo: cercando "filettata" non si troverebbe."""
    lettera = {"text": "\ufb01", "x0": 10, "x1": 15, "size": 9}
    assert testo.dividi_in_celle([lettera])[0].testo == "fi"
    assert testo.dividi_in_celle([lettera | {"text": "²"}])[0].testo == "²"  # "mm²" invece resta com'e'


def test_tutte_le_pagine_hanno_le_stesse_colonne():
    file = BytesIO()
    tela = Canvas(file)
    for descrizione in ("Vite", "Illuminazione lillipuziana illimitata"):  # la seconda pagina ha lettere piu' strette
        tela.setFont("Helvetica", 9)
        tela.drawString(40, 700, "VT-10")
        tela.drawString(110, 700, descrizione)
        tela.drawString(400, 700, "PZ")
        tela.showPage()
    tela.save()
    prima, seconda = estrai_testo(file.getvalue()).split(testo.FINE_PAGINA)
    assert prima.index("PZ") == seconda.index("PZ")


def test_il_processo_a_parte_legge_come_quello_normale():
    pdf = disegna((40, 700, "Bolla n. 12 – quantità 40 €"))
    assert testo.estrai_con_limite(pdf) == estrai_testo(pdf)
    with pytest.raises(ErroreLettura) as errore:
        testo.estrai_con_limite(b"non sono un pdf")
    assert str(errore.value) == testo.ILLEGGIBILE  # e non gli avvisi di pypdf


def test_un_font_che_non_finisce_mai(monkeypatch):
    """Meno di 1 KB, ma la tabella dei caratteri dice di averne 268 milioni."""
    tabella = b"1 begincodespacerange <00000000> <FFFFFFFF> endcodespacerange " \
              b"1 beginbfrange <00000000> <0FFFFFFF> <0000> endbfrange"
    scritto = PdfWriter(clone_from=BytesIO(disegna((40, 700, "Bolla n. 12"))))
    caratteri = StreamObject()
    caratteri.set_data(tabella)
    for font in scritto.pages[0]["/Resources"]["/Font"].values():
        font.get_object()[NameObject("/ToUnicode")] = scritto._add_object(caratteri)
    file = BytesIO()
    scritto.write(file)
    monkeypatch.setattr(testo, "TEMPO_MASSIMO", 3)
    inizio = time.monotonic()
    with pytest.raises(ErroreLettura, match="troppo pesante"):
        testo.estrai_con_limite(file.getvalue())
    assert time.monotonic() - inizio < 6


def test_troppe_linee(monkeypatch):
    monkeypatch.setattr(testo, "LINEE_MASSIME", 5)
    with pytest.raises(ErroreLettura, match="più di 5 linee"):
        estrai_testo(disegna(*[(40, 700 - 12 * i, "Vite") for i in range(10)]))
