from datetime import date
from decimal import Decimal

import pytest

from lettore.controlli import contiene, controlla
from lettore.modelli import Bolla, Riga

TESTO = """Bolla n. 2412 del 05/11/2026   Ferramenta Provaverde Srl
Vs. ordine 31/2026
Codice   Descrizione     Quantità
AB-1     Staffa a muro         40
         zincata
AB-2     Tassello 8x40      1.500
Totale quantità: 1.540
"""


def bolla_giusta(**cambi) -> Bolla:
    dati = dict(
        numero="2412", fornitore="Ferramenta Provaverde Srl", data=date(2026, 11, 5), numero_ordine="31/2026",
        righe=[Riga(codice_fornitore="AB-1", descrizione="Staffa a muro zincata", quantita=Decimal(40)),
               Riga(codice_fornitore="AB-2", descrizione="Tassello 8x40", quantita=Decimal(1500))],
        totale_quantita=Decimal(1540), numero_righe=2,
    )
    return Bolla(**dati | cambi)


def campi_segnalati(bolla: Bolla) -> set[str]:
    return {s.campo for s in controlla(bolla, TESTO)}


def test_bolla_giusta_senza_avvisi():
    assert controlla(bolla_giusta(), TESTO) == []


def test_valori_inventati_sono_segnalati():
    inventata = bolla_giusta(numero="24", fornitore="Altra Ditta Srl", data=date(2026, 5, 11), numero_ordine="32/2026")
    segnalazioni = controlla(inventata, TESTO)
    assert {s.campo for s in segnalazioni} == {"numero", "fornitore", "data", "numero_ordine"}
    assert {s.messaggio for s in segnalazioni} == {"non trovato nel documento"}


def test_il_numero_si_cerca_intero():
    assert contiene(TESTO, "2412") and not contiene(TESTO, "24")
    assert contiene("Bolla n. 1234/A", "1234/A") and not contiene("Bolla n. 1234/A", "1234")


def test_una_pagina_senza_testo_viene_segnalata():
    [segnalazione] = controlla(bolla_giusta(), TESTO + "\f  \n")
    assert segnalazione.campo == "pagine" and "pagina 2" in segnalazione.messaggio


def test_quantita_scambiate_tra_due_righe():
    bolla = bolla_giusta()
    bolla.righe[0].quantita, bolla.righe[1].quantita = bolla.righe[1].quantita, bolla.righe[0].quantita
    # I due numeri nel documento ci sono e il totale torna: se ne accorge solo il controllo riga per riga.
    assert campi_segnalati(bolla) == {"righe.0.quantita", "righe.1.quantita"}


def test_i_conti_devono_tornare():
    bolla = bolla_giusta()
    del bolla.righe[1]
    messaggi = {s.campo: s.messaggio for s in controlla(bolla, TESTO)}
    assert messaggi == {
        "totale_quantita": "il documento dichiara 1540, la somma delle righe è 40",
        "numero_righe": "il documento dichiara 2 righe, ne sono state lette 1",
        "righe": "nel documento c'è anche AB-2: guarda se è una riga da aggiungere",
    }


def test_una_riga_dimenticata_si_vede_anche_senza_totali():
    bolla = bolla_giusta(righe=bolla_giusta().righe[:1], totale_quantita=None, numero_righe=None)
    [segnalazione] = controlla(bolla, TESTO)
    assert segnalazione.campo == "righe" and "AB-2" in segnalazione.messaggio


def test_dati_obbligatori():
    bloccanti = {s.campo for s in controlla(Bolla(), TESTO) if s.blocca}
    assert bloccanti == {"numero", "fornitore", "data", "righe"}
    zero = bolla_giusta(righe=[Riga(codice_fornitore="AB-1", descrizione="Staffa", quantita=Decimal(0))])
    assert "righe.0.quantita" in {s.campo for s in controlla(zero, TESTO) if s.blocca}


def test_senza_numero_ordine_si_avvisa_ma_si_puo_mandare():
    [segnalazione] = controlla(bolla_giusta(numero_ordine=None), TESTO)
    assert segnalazione.campo == "numero_ordine" and not segnalazione.blocca


@pytest.mark.parametrize("campo, valore, messaggio", [
    ("codice_fornitore", "", "manca"),
    ("codice_fornitore", "AB-9", "non trovato nel documento"),
    ("descrizione", "", "manca"),
    ("descrizione", "Staffa a pavimento", "non trovato nel documento"),
    ("quantita", None, "manca o non è un numero"),
    ("quantita", Decimal(41), "non trovata vicino a questo codice nel documento"),
])
def test_ogni_dato_di_una_riga_si_controlla(campo, valore, messaggio):
    riga = bolla_giusta().righe[0].model_copy(update={campo: valore})
    messaggi = {s.campo: s.messaggio for s in controlla(bolla_giusta(righe=[riga, bolla_giusta().righe[1]]), TESTO)}
    assert messaggi[f"righe.0.{campo}"] == messaggio


@pytest.mark.parametrize("linea, dimenticata", [
    ("AB-7     Dado M8                8", True),
    ("AB-7                            8", True),
    ("Colla    Tubetto da 50 ml       8", True),  # anche un codice senza cifre, se la linea e' fatta come le altre
    ("AB-7     Prezzo valido fino al 2026", False),  # nessun numero sotto le quantita'
    ("AB-7     Dado M8       8", False),
    ("Colli e bancali in tutto        4", False),  # nessun codice
    ("         AB-7                   8", False),  # il codice non sta sotto gli altri codici
])
def test_righe_dimenticate_in_fondo(linea, dimenticata):
    avvisi = [s.messaggio for s in controlla(bolla_giusta(), TESTO + "\n\n" + linea + "\n")]
    assert avvisi == ([f"nel documento c'è anche {linea.split()[0]}: guarda se è una riga da aggiungere"]
                      if dimenticata else [])


def test_lo_stesso_codice_due_volte():
    testo = TESTO.replace("Totale", "AB-1     Staffa zincata        12\nTotale").replace("1.540", "1.552")
    altra = Riga(codice_fornitore="AB-1", descrizione="Staffa zincata", quantita=Decimal(12))
    cambi = dict(totale_quantita=None, numero_righe=None)
    assert controlla(bolla_giusta(righe=[*bolla_giusta().righe, altra], **cambi), testo) == []
    [segnalazione] = controlla(bolla_giusta(**cambi), testo)
    assert segnalazione.messaggio == "nel documento c'è anche AB-1: guarda se è una riga da aggiungere"


def test_un_altro_lotto_dello_stesso_articolo():
    testo = TESTO.replace("         zincata\n", "         zincata\n         Lotto B               12\n")
    [segnalazione] = controlla(bolla_giusta(), testo)
    assert segnalazione.messaggio == "nel documento c'è anche 12: guarda se è una riga da aggiungere"


@pytest.mark.parametrize("testo, sospetta", [
    ("Bolla n. 2412\nVs. ordine 31/2026 del 05/11/2026\nAB-1     Staffa", True),
    ("Bolla n. 2412\nVs. ordine 31/2026\n\ndel 05/11/2026\nAB-1     Staffa", True),
    ("Bolla n. 2412\nAB-1     Staffa\nFirma e data 05/11/2026", True),
    ("Bolla n. 2412\nVs. ordine 31/2026\nEmessa il 05/11/2026\nAB-1     Staffa", False),
    ("Bolla n. 2412 del 05/11/2026, vs. ordine 31/2026\nAB-1     Staffa", False),
    ("Bolla n. 2412\nEmessa il 05/11/2026\nAB-1     Staffa\nRitiro 05/11/2026", False),
])
def test_la_data_dell_ordine_o_della_firma(testo, sospetta):
    righe = [Riga(codice_fornitore=codice, descrizione="Staffa", quantita=Decimal(1)) for codice in ("AB-1", "")]
    for bolla in bolla_giusta(righe=righe), bolla_giusta(righe=righe, numero_ordine=None), bolla_giusta(righe=[]):
        avvisi = [s for s in controlla(bolla, testo) if s.campo == "data"]
        if not sospetta or bolla.numero_ordine and bolla.righe:
            assert bool(avvisi) == sospetta


def test_ordini_e_ditte_scritti_due_volte():
    """"31" e' l'ordine 31/2026, e la ditta scritta per intero e' sempre lei."""
    doppi = "Vs. ordine 31\nFerramenta Provaverde Srl Unipersonale\nInox Piave Srl\n"
    assert controlla(bolla_giusta(), doppi + TESTO) == []
    altri = doppi + "Vs. ordine 77/2026\nBulloneria Fintaschi Srl\n"
    assert [s.campo for s in controlla(bolla_giusta(), altri + TESTO)] == ["fornitore", "numero_ordine"]
    assert [s.campo for s in controlla(bolla_giusta(), TESTO + altri)] == ["numero_ordine"]  # sotto gli articoli
