"""Quando il documento lascia due possibilita', il campo resta vuoto oppure c'e' un avviso: mai una scelta zitta."""

from datetime import date
from decimal import Decimal

import pytest

from lettore.controlli import controlla
from lettore.regole import leggi

TESTATA = "Ferramenta Provaverde Srl\nDDT n. 1234 del 03/12/2026\nVs. ordine n. 55/2026\n\n"
TITOLI = "Codice      Descrizione         UM    Quantità\n"


def righe_e_avvisi(tabella: str) -> tuple[list, list[str]]:
    bolla = leggi(TESTATA + tabella)
    righe = [(riga.codice_fornitore, riga.descrizione, riga.quantita) for riga in bolla.righe]
    return righe, [str(segnalazione) for segnalazione in controlla(bolla, TESTATA + tabella)]


# --- Intestazione ---

@pytest.mark.parametrize("testo, atteso", [
    ("Vs. ordine n. 55/2026 del 20/11/2026\nVs. ordine n. 61/2026 del 25/11/2026", None),
    ("Vs. ordine n. 55/2026 - 61/2026", None),
    ("Vs. ordine n. 55/2026, 61/2026", None),
    ("Vs. ordine n. 55/2026 del 20/11/2026 e n. 61/2026", None),
    ("Vs. ordine n. 55/2026 - 20/11/2026", "55/2026"),
    ("Vs. ordine n. 55/2026 - Cantiere Borgo Finto", "55/2026"),
    ("Ordine n. 9911 del 21/11/2026\nVs. rif. 55/2026", None),  # il primo puo' essere il numero del fornitore
    ("N. ordine      Data ordine      Vs. riferimento\n9911           20/11/2026       55/2026", None),
    ("N. ordine      Data ordine      Ordine cliente\n9911           20/11/2026", None),  # la casella e' vuota
    ("Codice cliente      Rif. ordine\n003715              55/2026", "55/2026"),
    ("Vs. ordine          Porto\nVs. rif. 55/2026    Franco", "55/2026"),
    ("Vs. ordine n. 55 OF del 20/11/2026", None),
    ("Vs. ordine n. 55 - B", None),
    ("Codice    Descrizione    Quantità\nVT-10     Vite                 40\nVs. rif. OdA 55/2026 del 20/11/2026", "55/2026"),
    ("Your order 55/2026 OF 22-10-2026", "55/2026"),
    ("Vs. ordine n. 26 000055", None),  # preso a meta' sarebbe sbagliato
    ("Vs. ordine n. 55 OF", None),
])
def test_ordine(testo, atteso):
    assert leggi("DDT n. 1234 del 03/12/2026\n" + testo).numero_ordine == atteso


def test_ordine_diverso_tra_gli_articoli():
    riga = "VT-10       Vite M8             PZ         200\n            Vs. ordine "
    assert [avviso for avviso in righe_e_avvisi(TITOLI + riga + "61/2026\n")[1] if "61/2026" in avviso]
    assert not righe_e_avvisi(TITOLI + riga + "55\n")[1]  # e' lo stesso, scritto senza l'anno


@pytest.mark.parametrize("testo, numero", [
    ("Materiale ricevuto con DDT n. 77 del 10/11/2026\nDDT n. 1234 del 03/12/2026", "1234"),
    ("Rientro da c/lavorazione DDT n. 77 del 10/11/2026\nDDT n. 1234 del 03/12/2026", "1234"),
    ("Ritorno merce DDT n. 77 del 10/11/2026\nDDT n. 1234 del 03/12/2026", None),  # quale dei due?
    ("Numero DDT     Data\n1234 bis       03/12/2026", None),
    ("Numero DDT     Data\n1234 A         03/12/2026", None),
    ("Numero DDT     Data\n001 / 1234     03/12/2026", None),
    ("DOCUMENTO DI TRASPORTO\nN. 1 di 2\nNumero: 1234   Data: 03/12/2026", "1234"),
])
def test_numero(testo, numero):
    assert leggi(testo).numero == numero


@pytest.mark.parametrize("testo", ["Emesso il 03/12/2026", "Data 2026-12-03"])
def test_data_scritta_in_un_altro_modo(testo):
    assert leggi(f"DDT n. 1234\n{testo}\nVs. ordine      Data\n55/2026         20/11/2026").data == date(2026, 12, 3)


@pytest.mark.parametrize("testo", [
    "Vs. ordine      Data\n55/2026         20/11/2026\n\n" + TITOLI + "VT-10       Vite M8             PZ         200",
    "Vs. ordine n. 55/2026\n\n" + TITOLI + "VT-10       Vite M8             PZ         200\n\n"
    "Data 04/12/2026   Firma del destinatario",
])
def test_data_di_qualcos_altro(testo):
    testo = "Ferramenta Provaverde Srl\nDDT n. 1234\n" + testo
    bolla = leggi(testo)
    assert bolla.data is None or [s for s in controlla(bolla, testo) if s.campo == "data"]


@pytest.mark.parametrize("noi", ["Inox-Piave S.r.l.", "INOXPIAVE SRL", "Inox Piave s.r.l."])
def test_noi_non_siamo_il_fornitore(noi):
    assert leggi(f"{noi}\nVia Prima 1\n\nFerramenta Provaverde Srl\nDDT n. 1234").fornitore == "Ferramenta Provaverde Srl"


@pytest.mark.parametrize("testo", [
    "Vs. ordine\n55/2026\n61/2026",
    "Vs. ordine: 55/2026\n            61/2026",
    "Vs. ordine      Data          Porto\n55/2026         01/10/2026    Franco\n61/2026         05/10/2026",
])
def test_due_ordini_uno_sotto_l_altro(testo):
    bolla = leggi(testo)
    assert bolla.numero_ordine is None or "61/2026" in str(controlla(bolla, testo))


def test_un_pezzo_di_descrizione_non_e_un_ordine():
    _, avvisi = righe_e_avvisi(TITOLI + "VT-10       Vite M8             PZ         200\n"
                                        "            Vs. ord. 55/2026\n"
                                        "RS-08       Rondella 8x16       PZ         100\n")
    assert avvisi == []


def test_due_ditte_sopra_gli_articoli():
    testo = "Bianchi Group S.p.A.\n" + TESTATA + TITOLI + "VT-10       Vite M8             PZ         200\n"
    assert [s for s in controlla(leggi(testo), testo) if s.campo == "fornitore"]


# --- Tabella ---

def test_nota_e_poi_codici_senza_lettere():
    righe, avvisi = righe_e_avvisi(TITOLI + "4711        Vite M8             PZ         200\n"
                                            "            Peso kg 3,4\n"
                                            "4712        Dado M8             PZ         350\n"
                                            "GUANTI      Guanti nitrile      PZ         100\n")
    assert len(righe) == 3 or [a for a in avvisi if "4712" in a] and [a for a in avvisi if "GUANTI" in a]


@pytest.mark.parametrize("scritta", ["*** MATERIALE ANCORA IN ORDINE ***", "Resta da consegnare", "Saldo ordine",
                                     "Articoli mancanti", "Merce che seguirà", "Backorder", "Articoli non evasi",
                                     "Materiale reso:"])
@pytest.mark.parametrize("titoli", ["", TITOLI])
def test_merce_non_arrivata(scritta, titoli):
    righe, _ = righe_e_avvisi(TITOLI + f"VT-10       Vite M8             PZ         200\n\n{scritta}\n{titoli}"
                                       "RS-08       Rosetta             PZ         100\n")
    assert righe == [("VT-10", "Vite M8", 200)]


def test_nota_non_consegnato():
    _, avvisi = righe_e_avvisi(TITOLI + "VT-10       Vite M8             PZ         200\n            NON CONSEGNATO\n")
    assert [avviso for avviso in avvisi if avviso.startswith("righe.0")]


def test_una_quantita_in_piu():
    """Due lotti dello stesso articolo: ne sono arrivati 200, non 120."""
    lotti = "VT-10     Vite M8        A1            120\n                         A2             80\n"
    titoli = "Codice    Descrizione    Lotto    Quantità\n"
    assert righe_e_avvisi(titoli + lotti)[0] == [("VT-10", "Vite M8", None)]
    righe, avvisi = righe_e_avvisi(titoli + lotti + "DD-08     Dado M8        A3            350\n")
    assert righe[0][2] is None or [avviso for avviso in avvisi if "80" in avviso]


def test_zero_virgola_non_sono_migliaia():
    righe, avvisi = righe_e_avvisi(TITOLI + "NS-10       Nastro              KG       0.350\n")
    assert righe == [("NS-10", "Nastro", Decimal("0.350"))] and not avvisi


def test_se_c_e_zero_punto_anche_gli_altri_sono_decimali():
    righe, _ = righe_e_avvisi(TITOLI + "NS-10       Nastro              KG       0.350\n"
                                       "NS-20       Nastro largo        KG      12.500\n")
    assert [quantita for _, _, quantita in righe] == [Decimal("0.35"), Decimal("12.5")]


def test_pezzi_con_la_virgola():
    _, avvisi = righe_e_avvisi(TITOLI + "VT-10       Vite M8             PZ       1,500\n")
    assert [avviso for avviso in avvisi if avviso.startswith("righe.0.quantita")]


@pytest.mark.parametrize("titoli, codice", [
    ("Cod. a barre     Codice    Descrizione    Quantità", "VT-10"),
    ("Disegno          Codice    Descrizione    Quantità", "VT-10"),
    ("Cod. produttore  Codice    Descrizione    Quantità", "VT-10"),
    ("Codice articolo  Codice    Descrizione    Quantità", ""),
])
def test_due_colonne_di_codici(titoli, codice):
    righe, _ = righe_e_avvisi(titoli + "\n8001234567890    VT-10     Vite M8             200\n"
                                       "8001234567891    DD-08     Dado M8             350\n")
    assert righe[0] == (codice, "Vite M8", 200)


@pytest.mark.parametrize("titolo, quantita", [("Prelevato", 200), ("Inviata", 200), ("Ok", None), ("Mancanti", None)])
def test_colonna_accanto_alla_quantita(titolo, quantita):
    righe, _ = righe_e_avvisi(f"Codice    Descrizione    Q.tà    {titolo}\n"
                              "VT-10     Vite M8         300          200\n"
                              "DD-08     Dado M8         350          350\n")
    assert righe[0][2] == quantita


def test_due_numeri_sotto_un_titolo_solo():
    """La quantita' puo' essere quella accanto al prezzo: "Resi" non si puo' prendere per esclusione."""
    righe, avvisi = righe_e_avvisi("Codice    Descrizione    Valori              Resi\n"
                                   "A-1       Vite           40     12,50         7\n"
                                   "A-2       Dado           30     11,50         5\n")
    assert [quantita for _, _, quantita in righe] == [None, None] and len(avvisi) == 2


def test_intestazione_ripetuta_sopra_un_articolo():
    righe, _ = righe_e_avvisi(TITOLI + "VT-10       Vite M8             PZ         200\nsegue\n\f"
                              "Ferramenta Provaverde Srl      DDT n. 1234 del 03/12/2026   Pag. 2\n"
                              "DD-08       Dado M8             PZ         350\n")
    assert righe == [("VT-10", "Vite M8", 200), ("DD-08", "Dado M8", 350)]


def test_totale_consegnato_e_progressivo():
    righe, _ = righe_e_avvisi("Codice    Descrizione    Quantità    Totale consegnato\n"
                              "VT-10     Vite M8             200                  300\n")
    assert righe[0][2] in (200, None)


def test_il_costo_non_e_una_quantita():
    righe, _ = righe_e_avvisi("Codice    Descrizione    Costo un.    Totale\n"
                              "VT-10     Vite M8             0,12     24,00\n")
    assert righe[0][2] is None


def test_posizione_a_sinistra_del_suo_titolo():
    righe, _ = righe_e_avvisi("         Riga     Codice               Descrizione                UM      Qta        Conf.\n"
                              "       1         12045    Disco lamellare 125 grana 60           MT   200         4\n"
                              "       2         12046    Disco lamellare 125 grana 80           MT   100         2\n")
    assert [(codice, quantita) for codice, _, quantita in righe] == [("12045", 200), ("12046", 100)]
