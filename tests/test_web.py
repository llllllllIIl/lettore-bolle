import re
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from io import BytesIO

import pytest
from pypdf import PdfWriter

from conftest import PAGINA_NUOVA, crea_pdf
from lettore import testo, web
from lettore.impostazioni import ESEMPI

PDF = crea_pdf(
    "Ferramenta Provaverde Srl             Bolla n. 2412 del 05/11/2026",
    "Vs. ordine 31/2026",
    "Codice   Descrizione         Quantità",
    "AB-1     Staffa a muro             40",
    "Totale righe: 1",
)
MODULO = {
    "numero": "2412", "fornitore": "Ferramenta Provaverde Srl", "data": "2026-11-05", "numero_ordine": "31/2026",
    "codice": ["AB-1", ""], "descrizione": ["Staffa a muro", ""], "quantita": ["40", ""],
}


def carica(sito, pdf=PDF, **dati):
    return sito.post("/bolle", files={"pdf": ("bolla.pdf", pdf)}, data=dati)


def conferma(sito, **cambi):
    return sito.post("/bolle/1", data=MODULO | {"azione": "conferma"} | cambi)


def conferma_di_nuovo(sito, **cambi):
    """Come fa una persona: legge gli avvisi nuovi della prima risposta e conferma ancora."""
    pagina = conferma(sito, **cambi).text
    assert "avvisi nuovi" in pagina
    visti = [unescape(v) for v in re.findall(r'name="avvisi_visti" value="([^"]*)"', pagina)]
    return conferma(sito, avvisi_visti=visti, **cambi)


def stato(id=1):
    return web.archivio.prendi(id)["stato"]


def test_caricare_non_manda_niente(sito, commessa_pronta):
    pagina = carica(sito)
    assert pagina.url.path == "/bolle/1"
    assert 'value="2412"' in pagina.text and "Tutti i valori letti sono stati ritrovati" in pagina.text
    assert stato() == "da_rivedere" and commessa_pronta.server.richieste == []


def test_parte_solo_dopo_la_conferma(sito, commessa_pronta):
    carica(sito)
    sito.post("/bolle/1", data=MODULO | {"azione": "ricontrolla"})
    assert commessa_pronta.server.richieste == []
    assert "Registrata in Commessa Pronta" in conferma(sito).text
    assert stato() == "mandata" and len(commessa_pronta.registrate) == 1


def test_vengono_mandate_le_correzioni(sito, commessa_pronta):
    carica(sito)
    conferma_di_nuovo(sito, codice=["AB-1", "AB-2"], descrizione=["Staffa a muro", "Dado"], quantita=["40", "1.250,5"])
    [(_, mandata)] = commessa_pronta.server.richieste
    assert mandata["righe"][1] == {"codiceFornitore": "AB-2", "descrizione": "Dado", "quantita": 1250.5}


def test_un_avviso_mai_visto_ferma_la_conferma(sito, commessa_pronta):
    carica(sito)
    pagina = conferma(sito, quantita=["4000", ""])  # voleva scrivere 400
    assert "avvisi nuovi" in pagina.text and "non trovata vicino a questo codice" in pagina.text
    assert stato() == "da_rivedere" and commessa_pronta.server.richieste == []


def test_si_vedono_tutti_gli_avvisi_dello_stesso_campo(sito):
    carica(sito, crea_pdf("Ferramenta Provaverde Srl             Bolla n. 2412 del 05/11/2026", "Vs. ordine 31/2026",
                          "Codice   Descrizione         Quantità",
                          "AB-1     Staffa a muro             40",
                          "AB-2     Dado                      15",
                          "AB-3     Rosetta                   15"))
    pagina = sito.post("/bolle/1", data=MODULO | {"azione": "ricontrolla"}).text  # restano fuori due righe
    da_leggere = re.sub(r"<pre.*?</pre>|<input[^>]*>", "", pagina, flags=re.DOTALL)
    assert "c'è anche AB-2" in unescape(da_leggere) and "c'è anche AB-3" in unescape(da_leggere)


def test_senza_un_dato_obbligatorio_non_parte(sito, commessa_pronta):
    carica(sito)
    pagina = conferma(sito, quantita=["quaranta", ""])
    assert "Non è stata mandata" in pagina.text and "manca o non è un numero" in pagina.text
    assert stato() == "da_rivedere" and commessa_pronta.server.richieste == []


def test_coda_e_rimando(sito, commessa_pronta):
    commessa_pronta.modo = "guasta"
    carica(sito)
    conferma(sito)
    assert stato() == "in_coda"
    commessa_pronta.modo = "normale"
    sito.post("/coda/manda")
    assert stato() == "mandata" and len(commessa_pronta.registrate) == 1


def test_risposta_persa_poi_rimando(sito, commessa_pronta):
    commessa_pronta.modo = "perde_risposta"
    carica(sito)
    conferma(sito)
    assert stato() == "in_coda" and len(commessa_pronta.registrate) == 1
    commessa_pronta.modo = "normale"
    assert "Non è stato creato un doppione" in sito.post("/bolle/1/manda").text
    assert stato() == "gia_presente" and len(commessa_pronta.registrate) == 1


def test_due_conferme_insieme_mandano_una_volta(sito, commessa_pronta):
    commessa_pronta.modo = "lenta"
    carica(sito)
    with ThreadPoolExecutor(4) as gruppo:
        list(gruppo.map(lambda _: conferma(sito), range(4)))
    assert len(commessa_pronta.server.richieste) == 1 and stato() == "mandata"


def test_bolla_confermata_non_si_cambia_piu(sito, commessa_pronta):
    carica(sito)
    conferma(sito)
    conferma(sito, numero="9999")  # una pagina rimasta aperta, o un secondo clic arrivato tardi
    sito.post("/bolle/1/elimina")
    assert len(commessa_pronta.server.richieste) == 1 and stato() == "mandata"
    assert '"numero":"2412"' in web.archivio.prendi(1)["dati"]


def test_doppione_si_puo_riaprire(sito, commessa_pronta):
    commessa_pronta.registrate.append(("Ferramenta Provaverde Srl", "2412", "2026"))
    carica(sito)
    conferma(sito)
    assert stato() == "gia_presente"
    sito.post("/bolle/1/riapri")
    conferma_di_nuovo(sito, numero="2412/B")
    assert stato() == "mandata"


def test_lo_stesso_file_non_entra_due_volte(sito):
    assert carica(sito).url.path == carica(sito).url.path == "/bolle/1"
    assert len(web.archivio.elenco()) == 1
    # Chi prova a rileggerlo con l'altro lettore deve sapere che questa e' ancora la lettura di prima.
    pagina = carica(sito, lettore="ai").text
    assert "era già stato caricato" in pagina and "letta con le regole" in pagina


def pdf_protetto():
    originale = PdfWriter(clone_from=BytesIO(PDF))
    originale.encrypt("password", algorithm="RC4-128")
    file = BytesIO()
    originale.write(file)
    return file.getvalue()


@pytest.mark.parametrize("contenuto, messaggio", [
    (b"non sono un pdf", "non è un PDF leggibile"),
    (PDF[:200], "non è un PDF leggibile"),
    (pdf_protetto(), "è protetto"),
    (crea_pdf(), "non contiene testo"),
    (crea_pdf(*[PAGINA_NUOVA] * testo.PAGINE_MASSIME), "più di 20 pagine"),
    (crea_pdf("Totale righe: " + "9" * 5000), "righe di testo troppo lunghe"),
    (b"%PDF-" + b"0" * web.PESO_MASSIMO, "supera i 10 MB"),
])
def test_file_sbagliati(sito, contenuto, messaggio):
    risposta = carica(sito, contenuto)
    assert risposta.status_code in (413, 422) and messaggio in risposta.text
    assert web.archivio.elenco() == []


def test_pdf_piccolo_ma_pieno_di_scritte(sito, monkeypatch):
    monkeypatch.setattr(testo, "ISTRUZIONI_MASSIME", 100)
    assert "troppi elementi" in carica(sito).text


def test_carattere_rovinato_nel_pdf(sito, monkeypatch):
    monkeypatch.setattr(testo, "scrivi_pagina", lambda *_: "Bolla n. 12 del 05/11/2026 \ud800")
    assert carica(sito).status_code == 200


def test_il_testo_del_pdf_non_diventa_html(sito):
    pagina = carica(sito, crea_pdf("<script>alert(1)</script> Srl", "Bolla n. 1 del 05/11/2026")).text
    assert "<script>" not in pagina and "&lt;script&gt;" in pagina


def test_moduli_da_altri_siti_rifiutati(sito, commessa_pronta):
    carica(sito)
    risposta = sito.post("/bolle/1", data=MODULO | {"azione": "conferma"}, headers={"Origin": "https://altro.example"})
    assert risposta.status_code == 403 and commessa_pronta.server.richieste == []
    assert sito.get("/", headers={"Host": "altro.example"}).status_code == 400
    assert "frame-ancestors 'self'" in sito.get("/bolle/1").headers["Content-Security-Policy"]


def test_pdf_originale_ed_esempi(sito):
    prima = (ESEMPI / "bolla-01.pdf").read_bytes()
    carica(sito, prima)
    assert sito.get("/bolle/1/pdf").content == prima
    assert sito.post("/esempio").url.path == "/bolle/2"
    assert sito.post("/esempio").url.path == "/bolle/3"


def test_le_bolle_per_commessa_pronta_si_leggono_senza_avvisi(sito):
    for anno in (26, 27):
        pagina = carica(sito, (ESEMPI.parent / f"commessa-pronta-20{anno}.pdf").read_bytes()).text
        assert "Tutti i valori letti" in pagina and f'value="F{anno}-114"' in pagina


def test_gli_errori_sono_pagine_leggibili(sito):
    carica(sito)
    non_esiste = sito.get("/bolle/99")
    assert non_esiste.status_code == 404 and "forse è stata eliminata" in non_esiste.text
    for cambi in ({"data": "ieri"}, {"quantita": ["40"]}):
        risposta = sito.post("/bolle/1", data=MODULO | {"azione": "conferma"} | cambi)
        assert risposta.status_code in (400, 422) and "non è stato salvato niente" in risposta.text
    assert stato() == "da_rivedere"
