"""Bolle scritte a mano, diverse da quelle del generatore: contano le regole, non le coordinate."""

from datetime import date
from decimal import Decimal

import pytest

from lettore.modelli import Riga
from lettore.regole import leggi

BOLLA = """
Ferramenta Provaverde Srl                          Bolla n. 77/B del 05/11/2026
Vettore: Corriere Finto Srl                        Destinatario: INOX PIAVE SRL
Vs. ordine n. 31/2026 del 20/10/2026

Codice       Descrizione                 Q.tà ordinata   Quantità   UM
AB-1         Staffa a muro                         100         40   pz
             zincata
             Lotto 99812
AB 2         Tassello 8x40                       2.000      1.500   pz

Totale quantità: 1.540
"""


def test_legge_intestazione():
    bolla = leggi(BOLLA)
    assert bolla.numero == "77/B"
    assert bolla.fornitore == "Ferramenta Provaverde Srl"
    assert bolla.data == date(2026, 11, 5)
    assert bolla.numero_ordine == "31/2026"
    assert bolla.totale_quantita == 1540


def test_legge_le_righe_consegnate_e_non_quelle_ordinate():
    assert leggi(BOLLA).righe == [
        Riga(codice_fornitore="AB-1", descrizione="Staffa a muro zincata", quantita=Decimal(40)),
        Riga(codice_fornitore="AB 2", descrizione="Tassello 8x40", quantita=Decimal(1500)),
    ]


def test_quantita_ordinata_dopo_quella_consegnata():
    [riga] = leggi("Codice   Descrizione     Quantità   Q.tà ordinata\n"
                   "AB-1     Staffa                40             100\n").righe
    assert riga.quantita == 40


def test_una_riga_incompleta_non_sparisce():
    righe = leggi("Codice    Descrizione          Quantità\n"
                  "A-1       Vite\n"
                  "          Pannello su misura          3\n").righe
    assert righe == [Riga(codice_fornitore="A-1", descrizione="Vite", quantita=None),
                     Riga(codice_fornitore="", descrizione="Pannello su misura", quantita=Decimal(3))]


def test_tra_quantita_e_prezzo_non_si_sceglie_a_caso():
    [riga] = leggi("Codice    Descrizione    Quantità\nA-1       Vite                 40   12,50\n").righe
    assert riga.quantita is None


def test_etichetta_sopra_e_valore_sotto():
    bolla = leggi("Numero      Data          Vs. ordine    Data ordine\n"
                  "12          05/11/2026    A7            01/10/2026\n")
    assert (bolla.numero, bolla.data, bolla.numero_ordine) == ("12", date(2026, 11, 5), "A7")


def test_casella_vuota_non_prende_il_valore_accanto():
    bolla = leggi("Numero      Data          Vs. ordine    Data ordine\n"
                  "12          05/11/2026                  01/10/2026\n")
    assert bolla.numero_ordine is None


def test_la_tabella_continua_nella_seconda_pagina():
    pagina = "Codice    Descrizione    Quantità\n{}      Vite           {}\nsegue\nVia Finta 1\n"
    righe = leggi(pagina.format("A-1", "       5") + pagina.format("A-2", "       6")).righe
    assert [(r.codice_fornitore, r.quantita) for r in righe] == [("A-1", 5), ("A-2", 6)]


def test_quantita_illeggibile_resta_vuota():
    righe = leggi("Codice    Descrizione    Quantità\nA-1       Vite                4O\n").righe
    assert righe == [Riga(codice_fornitore="A-1", descrizione="Vite", quantita=None)]


def test_testo_che_non_e_una_bolla():
    bolla = leggi("Ricetta della torta\nFarina 300 grammi, 3 uova.")
    assert bolla.numero is None and bolla.fornitore is None and bolla.righe == []


def righe_di(testo):
    return [(r.codice_fornitore, r.descrizione, r.quantita) for r in leggi(testo).righe]


def test_titoli_su_due_linee():
    assert righe_di("Cod.        Denominazione           U.M.     Q.tà        Q.tà       Q.tà\n"
                    "articolo                                     ordinata    evasa      residua\n"
                    "5131        Piatto di base          PZ         20          15          5\n") == [
        ("5131", "Piatto di base", 15)]


def test_descrizione_lontana_dal_titolo_centrato():
    assert righe_di("CODICE                         DESCRIZIONE DEI BENI                    UM    QTA    PREZZO\n"
                    "750-4K4    VITE DIN 7504                                               NR    500    0,32\n") == [
        ("750-4K4", "VITE DIN 7504", 500)]


def test_codice_sopra_e_descrizione_sotto():
    assert righe_di("Pos    Materiale / Denominazione                 Quantità   UM\n"
                    "10     KV 60 5471                                      12   PZ\n"
                    "       Spazzola a tazza filo inox\n"
                    "       M14\n"
                    "       Lotto: 228813\n"
                    "20     KV 60 5472                                       3   PZ\n"
                    "       Rullo satinante\n") == [
        ("KV 60 5471", "Spazzola a tazza filo inox M14", 12), ("KV 60 5472", "Rullo satinante", 3)]


def test_tabella_senza_titoli():
    assert righe_di("Vi consegniamo:\n"
                    "TR1802    Fazzoletto di rinforzo ..............   124 PZ\n"
                    "TA99      Supporto corrimano . . . . . . . . . .   11 PZ\n") == [
        ("TR1802", "Fazzoletto di rinforzo", 124), ("TA99", "Supporto corrimano", 11)]


def test_titolo_sconosciuto_si_capisce_da_quello_che_c_e_sotto():
    assert righe_di("Sigla int.    Lavorazione eseguita        Pezzi resi\n"
                    "A-10          Satinatura lamiera                 12\n"
                    "A-11          Decapaggio telaio                   3\n") == [
        ("A-10", "Satinatura lamiera", 12), ("A-11", "Decapaggio telaio", 3)]


def test_la_seconda_pagina_ripete_l_intestazione():
    pagina = ("Ferramenta Provaverde Srl      Bolla n. 12\n\n"
              "Codice    Descrizione    Quantità\nA-{0}       Vite                  {0}\n")
    assert righe_di(pagina.format(5) + "\f" + pagina.format(6)) == [("A-5", "Vite", 5), ("A-6", "Vite", 6)]


def test_la_seconda_pagina_non_ripete_i_titoli():
    testo = "Codice    Descrizione    Quantità\nA-1       Vite                  5\n\fA-2       Dado                  6\n"
    assert righe_di(testo) == [("A-1", "Vite", 5), ("A-2", "Dado", 6)]


def test_numero_e_data_insieme():
    bolla = leggi("Numero/Data:                4782000172 / 23.02.2026\nRiferimento cliente/Data:   000241 / 01.02.2026\n")
    assert (bolla.numero, bolla.data, bolla.numero_ordine) == ("4782000172", date(2026, 2, 23), "000241")


def test_un_documento_di_altri_non_e_questa_bolla():
    bolla = leggi("Materiale ricevuto con Vs. DDT n. 117 del 21/03/2026\nBolla n. 9 del 30 marzo 2026\n")
    assert (bolla.numero, bolla.data) == ("9", date(2026, 3, 30))


def test_l_ordine_interno_del_fornitore_non_e_il_nostro():
    assert leggi("Bolla n. 9 del 30/03/2026\nNs. ordine CO-8832 del 22/08/2026\n").numero_ordine is None
    assert leggi("Bolla n. 9 del 30/03/2026\nVs. ordine telefonico del 22/08/2026\n").numero_ordine is None


def test_ordine_con_uno_spazio_o_in_una_colonna():
    assert leggi("Rif. Vs. ord. OF 0293/26 del 26/3/26\n").numero_ordine == "OF 0293/26"
    assert leggi("Codice    Vs. ordine    Descrizione    Quantità\n"
                 "A-1       OF01/25       Vite                  5\n").numero_ordine == "OF01/25"


def test_artigiano_senza_ragione_sociale():
    testo = "DOCUMENTO DI TRASPORTO\nOfficina Artigiana Provarossa\nVia Finta, 3\nSpett.le Inox Piave Srl\n"
    assert leggi(testo).fornitore == "Officina Artigiana Provarossa"


def test_il_totale_sta_sotto_la_colonna():
    assert leggi("Codice    Descrizione    Quantità    Importo\nA-1       Vite                  5       12,00\n"
                 "          Totale                5       12,00\n").totale_quantita == 5


@pytest.mark.parametrize("scritta, numero, giorno", [
    ("Consegna n. 88 del 5.11.26", "88", 5),
    ("N. documento: 498/26    Data: 04/11/26", "498/26", 4),
    ("DDT 2026\nNumero    2026/0390    Data    03/11/2026", "2026/0390", 3),  # il primo e' l'anno
    ("D.D.T. n. 215 - Noventa di Piave, 9 novembre 2026", "215", 9),
    ("Bolla n. 12\nMotta di Livenza, lì 7 novembre 2026", "12", 7),
    ("Documento di\n                 3924/2026    Data    08/11/2026\ntrasporto n.", "3924/2026", 8),  # etichetta a capo
    ("Lieferschein Nr. / Bolla n.: 81-554    Datum / Data: 06.11.2026", "81-554", 6),
    ("Lieferschein-Nr. / Data\nL 226417 / 02.11.2026", "L 226417", 2),
    ("Delivery note no. / Date\nDN-55019 / 04 Nov 2026", "DN-55019", 4),
    ("DDT n. 1234/A emesso il 03/11/2026\nVs. ordine n. 51/2026        del 20/10/2026", "1234/A", 3),
    ("DDT n. 1234/A        del 03/11/2026\nVs. ordine n. 51/2026        del 20/10/2026", "1234/A", 3),
    ("N. documento      Data\nDS 10442          02/11/2026", "DS 10442", 2),
    ("Numero fattura    Data\n1035/FA           02/11/2026", "1035/FA", 2),
    # Una fila di etichette e sotto una fila di valori, spostati a destra.
    ("N. doc.    Data doc.    Causale\n      77/B      02/11/2026     Vendita", "77/B", 2),
    # Il valore e' poco spostato, e in mezzo c'e' una linea di un altro riquadro.
    ("                    N.           DATA\nLavorazioni\n                       72/26        03/11/2026", "72/26", 3),
])
def test_numero_e_data(scritta, numero, giorno):
    bolla = leggi(scritta + "\n")
    assert (bolla.numero, bolla.data) == (numero, date(2026, 11, giorno))


@pytest.mark.parametrize("scritta", ["DDT n. 1234 / A", "DDT n. 51 / 2026"])
def test_un_numero_scritto_a_pezzi_non_si_legge_a_meta(scritta):
    assert leggi(scritta + "\n").numero is None


@pytest.mark.parametrize("scritta, ordine", [
    ("Vs. rif. OA2501202", "OA2501202"),
    ("Rif. cliente: 31/26", "31/26"),
    ("Conferma vs. ordine 31/26", "31/26"),
    ("Vostro riferimento\n                       2026-0720\nordine", "2026-0720"),
    ("Order no. / N. ordine    2026-0533", "2026-0533"),
    ("Ns. conf. ordine CO-5987 del 22/03/25 - Vs. rif. OA2501202", "OA2501202"),
    ("Ordine n. 4411 (ns.)", None),
    ("Vs. ordine    Data ordine\nVerbale       01/10/2026\n31/26", None),  # la casella dice "Verbale": sotto c'e' altro
])
def test_numero_ordine(scritta, ordine):
    assert leggi(scritta + "\n").numero_ordine == ordine


def test_una_bolla_con_piu_ordini():
    """Non se ne puo' scegliere uno: meglio vuoto."""
    testo = ("Codice    Descrizione    Quantità\nVs. ordine n. 31/26\nVT-10     Vite                 40\n"
             "Vs. ordine n. {}\nVT-12     Vite                 12\n")
    assert leggi(testo.format("44/26")).numero_ordine is None
    assert leggi(testo.format("31/26")).numero_ordine == "31/26"
    colonna = "Codice    Vs. ordine    Quantità\nVT-10     31/26               40\nVT-12     {}               12\n"
    assert leggi(colonna.format("44/26")).numero_ordine is None


@pytest.mark.parametrize("testa, fornitore", [
    ("PROVAROSSA\nProvarossa Metalli S.r.l.\nVia Finta 3", "Provarossa Metalli S.r.l."),  # sopra c'e' solo il marchio
    ("Provarossa S.n.c. di Rossi M. & C. - Via Finta 3", "Provarossa S.n.c. di Rossi M. & C."),
    ("Provarossa Metalli S.r.l. Unipersonale", "Provarossa Metalli S.r.l. Unipersonale"),
    ("Rivenditore autorizzato Bulloni Finti S.p.A.\nProvarossa S.r.l.", "Provarossa S.r.l."),
    ("Vettore\nTrasporti Finti S.r.l.\nVia Finta 3", None),
    ("Mittente:             Destinatario:\nProvarossa Metalli    Inox Piave Srl\nVia Finta, 3          Via Vera 27",
     "Provarossa Metalli"),
    ("Schrauben Provarot GmbH\nIndustriestr. 4", "Schrauben Provarot GmbH"),
])
def test_fornitore(testa, fornitore):
    assert leggi(testa + "\n").fornitore == fornitore


@pytest.mark.parametrize("testa, fornitore", [
    ("Vettore    Trasporti Finti S.r.l.", None),  # l'etichetta e' nella cella accanto
    ("Officina Provarossa\nS.r.l.\nVia Finta 3", "Officina Provarossa S.r.l."),
    ("Officina Provarossa\nVia Finta 3\nBulloni Finti S.p.A.", "Officina Provarossa"),
    ("Lavorazioni meccaniche\nProvarossa S.r.l.\nVia Finta 3", "Provarossa S.r.l."),
    ("info@provarossa.example\nVia Finta 3", None),
    ("Capannone 4\nVia Finta 3", None),
    ("O.P.\nVia Finta 3", None),
])
def test_quale_scritta_e_il_nome(testa, fornitore):
    assert leggi(testa + "\n").fornitore == fornitore


def test_nella_tabella_le_etichette_non_si_cercano():
    """Li' "N." e "Ordine" sono titoli, e sotto ci sono i numeri delle righe."""
    bolla = leggi("Ferramenta Provaverde Srl\n\nN.    Codice    Descrizione       Quantità\n"
                  "1     VT-10     Ordine n. 5 viti        40\n2     VT-12     Vite                    12\n")
    assert (bolla.numero, bolla.numero_ordine) == (None, None)


def test_l_ordine_in_testa_vale_piu_di_quello_nelle_note():
    assert leggi("Vs. ordine n. 31/26\nCodice    Descrizione    Quantità\nVT-10     Vite                 40\n"
                 "Restano da consegnare gli articoli del Vs. ordine n. 12/26\n").numero_ordine == "31/26"
