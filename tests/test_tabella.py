"""Gli articoli: impaginazioni viste su bolle di fornitori diversi, ridotte all'osso."""

from time import perf_counter

import pytest

from lettore.regole import leggi

TITOLI = "Codice      Descrizione                         UM    Quantità\n"


def righe_di(testo):
    return [(r.codice_fornitore, r.descrizione, r.quantita) for r in leggi(testo).righe]


# --- Titoli ---

@pytest.mark.parametrize("titolo", [
    "Q.tà", "Quantita'", "PEZZI", "Q.tà consegnata", "Q.CONSEGN.", "Evaso", "Qty shipped", "Menge / Quantità"])
def test_come_si_puo_chiamare_la_quantita(titolo):
    assert righe_di(f"Codice    Descrizione    {titolo}\nA-1       Vite           40\n") == [("A-1", "Vite", 40)]


@pytest.mark.parametrize("titolo", [
    "Ordinata", "Q.ORDINATA", "Residuo", "Da consegnare", "Colli", "Pezzi", "Prezzo", "Riga"])
def test_colonne_che_non_sono_la_quantita(titolo):
    [riga] = leggi(f"Codice    Descrizione    {titolo:<15}Q.tà\nA-1       Vite           7              40\n").righe
    assert riga.quantita == 40


def test_due_quantita_diverse_non_si_sa_quale_scegliere():
    testo = "Codice    Descrizione    Quantità    Q.tà\nA-1       Vite                 {}       40\n"
    assert righe_di(testo.format(" 8")) == [("A-1", "Vite", None)]
    assert righe_di(testo.format("40")) == [("A-1", "Vite", 40)]


def test_titoli_con_le_lettere_staccate():
    assert righe_di("C O D I C E    D E S C R I Z I O N E    Q . T A'\nA-1            Vite                     40\n") == [
        ("A-1", "Vite", 40)]


def test_due_titoli_finiti_uno_sull_altro():
    """La colonna e' stretta e "Importo" e' stampato attaccato: sotto potrebbero esserci gli euro."""
    assert righe_di("Codice    Descrizione    Q.tà consegnataImporto\n"
                    "A-1       Vite                          2.383,47\n") == [("A-1", "Vite", None)]


def test_titoli_a_sinistra_e_numeri_a_destra():
    """Il numero e' piu' vicino al titolo dopo che al suo: lo si capisce guardando tutta la tabella."""
    assert righe_di("Codice    Descrizione    Q.tà               Colli              Note\n"
                    "A-1       Vite                          40                  2\n"
                    "A-2       Dado                         125                  1\n") == [
        ("A-1", "Vite", 40), ("A-2", "Dado", 125)]


def test_il_codice_e_la_descrizione_nella_stessa_cella():
    assert righe_di("Articolo                         Quantità\n"
                    "VT-0830 Vite testa esagonale           40\n") == [("VT-0830", "Vite testa esagonale", 40)]


def test_il_primo_articolo_non_e_un_titolo():
    assert righe_di("Descrizione        Articolo     UM     Qta\n\n\nPasta decapante    PASTA-DEC    PZ\n\n\n"
                    "Vite               VT-10        PZ      40\n") == [
        ("PASTA-DEC", "Pasta decapante", None), ("VT-10", "Vite", 40)]


# --- Dove finisce la tabella ---

def test_una_scritta_del_piede_in_mezzo_agli_articoli():
    assert righe_di(TITOLI + "A-1         Vite                                PZ          40\n"
                             "            Peso kg 35\n"
                             "DD-08       Dado                                PZ          12\n"
                             "Peso kg 47\n") == [("A-1", "Vite", 40), ("DD-08", "Dado", 12)]


def test_il_fondo_del_foglio_non_e_un_articolo():
    assert righe_di(TITOLI + "A-1         Vite                                PZ          40\n\n\n"
                             "ASPETTO DEI BENI    N. COLLI    PESO KG    TOT. QUANTITÀ\n"
                             "BANCALE             4           82,80                 40\n") == [("A-1", "Vite", 40)]


@pytest.mark.parametrize("scritta", ["Articoli ancora da consegnare:", "Imballi a rendere"])
def test_tabella_di_merce_che_non_e_in_questa_consegna(scritta):
    tabella = TITOLI + "A-{0}         Vite                                PZ          40\n"
    assert righe_di(f"{tabella.format(1)}Causale: vendita\n\n\n{scritta}\n\n{tabella.format(2)}") == [("A-1", "Vite", 40)]


# --- Righe ---

def test_le_celle_centrate_in_verticale():
    assert righe_di(TITOLI + "\n\n            Vite testa esagonale\n"
                             "A-1                                             PZ          40\n"
                             "            zincata\n\n\n"
                             "A-2         Dado                                PZ          12\n") == [
        ("A-1", "Vite testa esagonale zincata", 40), ("A-2", "Dado", 12)]


def test_modulo_prestampato_con_una_riga_per_ogni_scritta():
    """Il seguito della descrizione e' staccato come se fosse un altro articolo; il lotto non ne fa parte."""
    assert righe_di(TITOLI + "\n\nA-1         Ruota con freno, supporto           PZ          40\n\n\n"
                             "            inox\n\n\n            Lotto: 26/501\n\n\n"
                             "A-2         Dado                                PZ          12\n") == [
        ("A-1", "Ruota con freno, supporto inox", 40), ("A-2", "Dado", 12)]


def test_il_codice_su_una_riga_e_la_descrizione_su_quella_dopo():
    assert righe_di("Codice/Descrizione          UM    Q.tà\n\n\nLP06139                     PZ      17\n\n\n"
                    "Fondo cassetta sp. 1,5\n\n\nLP04042                     PZ       7\n\n\nPannello forato\n") == [
        ("LP06139", "Fondo cassetta sp. 1,5", 17), ("LP04042", "Pannello forato", 7)]


def test_la_descrizione_sotto_il_codice_larga_due_colonne():
    assert righe_di(TITOLI + "\n\nLP06892                                         PZ          11\n"
                             "Pannello forato con bordo pieno su\ntutti i lati\n") == [
        ("LP06892", "Pannello forato con bordo pieno su tutti i lati", 11)]


def test_i_numeri_di_riga_non_sono_codici():
    attese = [("BS 918", "Fermacavo", 40), ("BS 998", "Rosetta", 36)]
    assert righe_di("       Articolo          UM    Quantità\n"
                    "       BS 918\n1                        PZ          40\n       Fermacavo\n\n\n"
                    "       BS 998\n2                        PZ          36\n       Rosetta\n") == attese
    assert righe_di("Codice       Descrizione    Quantità\n"
                    "1) BS 918    Fermacavo            40\n"
                    "2) BS 998    Rosetta              36\n") == attese


@pytest.mark.parametrize("nota", [
    "Lotto 26A6332", "Colata n. 118044", "Charge/Lotto 26847", "Batch no. / Lotto 527175",
    "Rif. Vs. ord. OF 31/26 pos. 50",
    "Certificato 3.1 EN 10204", "in acconto, segue saldo", "Campionatura approvata", "Disegno 1234 rev. B", "Made in Italy",
    "Peso teorico kg 35,3", "Vs. disegno 1187 rev. C", "scad. 12/2028", "*** OMAGGIO ***", "Matr. 26/11837",
    "UN 1263 PITTURE, 3, III",
    "Sostituisce il codice VT0830", "Collo 2611-05646   Colata 410602A", "Paket / Pack 1/3: 10 Stk, 714 kg",
    "Taglie: 8 = 30",
    "Zeugnis / Certificate EN 10204-3.1", "Sconto merce - omaggio", "ADR: UN 1263 PITTURE, 3, III", "Materiale conforme EN 10088-2",
    "(gradini antiscivolo da montare a Vs. cura)",
])
def test_le_annotazioni_non_fanno_parte_della_descrizione(nota):
    assert righe_di(TITOLI + f"A-1         Vite TE M8x30                       PZ          40\n            {nota}\n") == [
        ("A-1", "Vite TE M8x30", 40)]


def test_una_frase_a_meta_continua():
    """Da sola "disegno 5089" sarebbe un'annotazione."""
    assert righe_di(TITOLI + "A-1         Supporto come da                    PZ          40\n"
                             "            disegno 5089\n") == [("A-1", "Supporto come da disegno 5089", 40)]


def test_il_titolo_di_un_gruppo_non_e_una_descrizione():
    assert righe_di(TITOLI + "\n\n            DADI E ROSETTE\n"
                             "A-1         Dado esagonale                      PZ          40\n") == [
        ("A-1", "Dado esagonale", 40)]


def test_un_codice_andato_a_capo_a_meta():
    assert righe_di(TITOLI + "VTE-0830-   Vite                                PZ          40\nZN\n") == [("", "Vite", 40)]


@pytest.mark.parametrize("unita, altra, attesa", [
    ("PZ", "26", 1000),  # "26" non ha decimali, quindi non li ha nemmeno "1,000"
    ("KG", "26", 1),  # i chili invece possono averli anche se i pezzi non li hanno
    ("PZ", "26,000", 1),
])
def test_uno_o_mille(unita, altra, attesa):
    righe = righe_di(TITOLI + f"A-1         Disco                               {unita}       1,000\n"
                              f"A-2         Nastro                              PZ      {altra:>6}\n")
    assert [quantita for _, _, quantita in righe] == [attesa, 26]


def test_numeri_all_inglese():
    righe = righe_di(TITOLI + "A-1         O-ring                              pcs     450.00\n"
                              "A-2         Nastro                              pcs      1,000\n"
                              "A-3         Fascetta                            pcs   2,000.00\n"
                              "A-4         Cavo                                pcs      1.000\n")  # uno o mille?
    assert [quantita for _, _, quantita in righe] == [450, 1000, 2000, None]


def test_l_unita_di_misura_staccata_dal_numero():
    """Senza una colonna sua, "PZ" si riattacca: altrimenti sembra un'altra cella e sposta quelle vicine."""
    assert righe_di("Pos.    Materiale                     Quantità     Peso netto\n        Descrizione\n"
                    "10      1001213                       8   PZ       423,6   KG\n        Lamiera inox 2B\n") == [
        ("1001213", "Lamiera inox 2B", 8)]


def test_quanti_pezzi_vengono_da_ogni_partita():
    assert righe_di(TITOLI + "A-1         Lamiera inox                        PZ          12\n\n"
                             "  Partita 0004228689      7 PZ\n\n  Partita 0004398631      5 PZ\n") == [
        ("A-1", "Lamiera inox", 12)]


def test_il_codice_scritto_sotto_la_descrizione():
    assert righe_di("Descrizione                      Quantità\n\n"
                    "Scatola avana 400x300              100 pz\nCod. SC-4030\n\n\n"
                    "Film estensibile                     6 pz\nCod. FE-23\n") == [
        ("SC-4030", "Scatola avana 400x300", 100), ("FE-23", "Film estensibile", 6)]


def test_un_riquadro_sopra_la_tabella_non_e_un_titolo():
    """Se la casella "Vs. ordine" e' vuota, sotto la sua etichetta ci sono subito i titoli."""
    bolla = leggi("Causale       Vs. ordine          Pagamento\n\n\n"
                  "Articolo      Merce               UM    Quantità\n\n\n"
                  "VT-10         Vite inox           PZ          40\n")
    assert [(r.codice_fornitore, r.descrizione, r.quantita) for r in bolla.righe] == [("VT-10", "Vite inox", 40)]
    assert bolla.numero_ordine is None


@pytest.mark.parametrize("fondo", [
    "Tel. 0421 000000        clienti@provarossa.example", "31015 Conegliano (TV)       T 0438 000000",
    "Quantità totale                                             40", "Gross weight:   114",
    "NUMERO DEI COLLI   PESO COMPLESSIVO KG   ASPETTO ESTERIORE\n4                  86,5                  SCATOLE",
    "Aliquota IVA       Imponibile            Scadenza\n22%                391,14                30/11/2026",
    "Transport durch / Trasporto a cura       Fracht / Porto\nVettore                                  Franco"])
def test_il_fondo_del_foglio_non_e_merce(fondo):
    assert righe_di(TITOLI + "A-1         Vite                                PZ          40\n\n\n" + fondo + "\n") == [
        ("A-1", "Vite", 40)]


@pytest.mark.parametrize("riga", [
    "A-2         Punta HSS                           PZ           0,00",  # ordinata, ma non ancora arrivata
    "ADR01       Contributo trasporto ADR            NR           1",
    "            Spese di imballo                    NR           1"])
def test_non_tutte_le_righe_sono_merce_arrivata(riga):
    assert righe_di(TITOLI + riga + "\nA-1         Vite                                PZ          40\n") == [("A-1", "Vite", 40)]


def test_merce_ancora_da_consegnare():
    """Sullo stesso foglio, sotto gli articoli arrivati, qualcuno elenca quelli che mancano."""
    assert righe_di(TITOLI + "A-1         Vite                                PZ          40\n"
                             "            *** MATERIALE ANCORA IN ORDINE ***\n"
                             "A-2         Dado                                PZ\n") == [("A-1", "Vite", 40)]


def test_peso_netto_e_numero_di_pezzi():
    """Titoli su tre linee sfalsate: le lamiere si vendono a peso, quindi la quantita' sono i 714 chili."""
    assert righe_di("       Codice materiale             N.ro     Peso lordo     Quantità\n"
                    "Pos.                                                                    U.M.\n"
                    "       Descrizione                  pezzi    kg             (netto)\n\n"
                    "10     10222336                     20       744            714         KG\n"
                    "       Lamiera inox 304L 2B\n") == [("10222336", "Lamiera inox 304L 2B", 714)]


def test_un_titolo_con_un_numero():
    assert righe_di("Descrizione       Cod. art.     Certif. 3.1     Quantità\n"
                    "Piatto 80x10      PL3168010     9467            4\n") == [("PL3168010", "Piatto 80x10", 4)]


def test_un_riferimento_non_e_un_codice():
    assert righe_di("Descrizione           Quantità     Rif. lavoraz.\n"
                    "Parapetti zincati     930,0        F828\n") == [("", "Parapetti zincati", 930)]


def test_la_colonna_articolo_puo_avere_la_descrizione():
    assert righe_di("Articolo                          Quantità\n\n"
                    "Occhiale antigraffio                 20 pz\nCod. OCC-T-45\n\n\n"
                    "Detergente lavamani                   1 pz\n") == [
        ("OCC-T-45", "Occhiale antigraffio", 20), ("", "Detergente lavamani", 1)]


def test_una_frase_sopra_l_articolo_non_e_la_descrizione():
    assert righe_di("Codice materiale          Quantità\nDescrizione\n\n"
                    "Le posizioni seguenti completano la fornitura.\n"
                    "20298596                  1.203\nNastro inox 316L\n") == [("20298596", "Nastro inox 316L", 1203)]


def test_i_due_punti_nella_descrizione():
    assert righe_di(TITOLI + "A-1         Seghetto: lame per inox             PZ           4\n") == [
        ("A-1", "Seghetto: lame per inox", 4)]


def test_le_righe_numerate_ripartono_a_pagina_due():
    """18 e 19 sono in fila; 689 e 979 no, quindi sono codici."""
    def due_righe(uno, due):
        return righe_di(f"         Articolo                Quantità\n\n{uno}      Semimaschera in silicone    4\n"
                        f"{due}      Cuffia antirumore           2\n")

    assert due_righe("18", "19") == [("", "Semimaschera in silicone", 4), ("", "Cuffia antirumore", 2)]


def test_t_puo_essere_un_telefono_o_una_lavorazione():
    assert righe_di("Descrizione         Sp. mm     Lavor.     Q.tà pz\n"
                    "Piastra di base     10         T          2\n") == [("", "Piastra di base", 2)]


DUE_ARTICOLI = [("A-1", "Vite", 40), ("A-2", "Dado", 15)]


@pytest.mark.parametrize("titoli", [
    # Un titolo e' andato a capo, meta' sopra e meta' sotto gli altri.
    "                                          Q.tà\n"
    "Rif.        Articolo      Descrizione                    UM\n"
    "                                          consegnata\n",
    # La fila di caselle sopra, "Data ord." compresa, non fa parte dei titoli.
    "Vs. ordine          Data ord.          Agente\n  001067            02.02.2025         009\n\n\n"
    "Rif.        Articolo      Descrizione     Q.tà           UM\n",
    # "DDT" sotto "Quantità" non e' un pezzo del titolo che si possa capire: meglio fermarsi alla linea sopra.
    "Rif.        Articolo      Descrizione     Quantità       UM\n",
])
def test_dove_cominciano_e_finiscono_i_titoli(titoli):
    assert righe_di(titoli + "\n1           A-1           Vite                 40         PZ\n"
                             "2           A-2           Dado                 15         PZ\n") == DUE_ARTICOLI


def test_due_quantita_con_il_titolo_a_capo():
    """"Quantità ordine" e "Quantità DDT": non si sa quale sia quella arrivata, e si vede."""
    righe = righe_di("Codice      Descrizione          Quantità     Quantità\n"
                     "                                 ordine       DDT\n\n"
                     "A-1         Vite                      200          100\n\n"
                     "A-2         Dado                      250          250\n")
    assert [quantita for _, _, quantita in righe] == [None, None]


def test_numero_disegno_e_il_disegno():
    assert righe_di("Pezzi     UM      Designazione                 N. disegno\n"
                    "15        PZ      Puleggia motrice             08981-68\n"
                    "36        PZ      Ghiera con 4 cave            04231-05\n") == [
        ("08981-68", "Puleggia motrice", 15), ("04231-05", "Ghiera con 4 cave", 36)]


def test_celle_centrate_e_articoli_attaccati():
    """Ogni codice sta a meta' altezza della sua descrizione: non si capisce di chi e' ogni linea."""
    righe = righe_di(TITOLI + "            Vite TE M8x30 UNI 5739\n"
                              "VT-0830                                         PZ         100\n"
                              "            acciaio inox A2-70\n"
                              "            Dado esagonale M8\n"
                              "DD-0800                                         PZ         250\n"
                              "            autobloccante A2\n")
    assert righe == [("VT-0830", "", 100), ("DD-0800", "", 250)]


@pytest.mark.parametrize("tabella", [
    # Due spazi dentro la prima descrizione: "10" e "5" sono lo sconto.
    "N.      Codice             Descrizione della merce                          A saldo       Sc.%      Q.tà cons.    Peso kg\n"
    "1       PI-40-5            Lamiera AISI 304 2B sp.   1,5 mm 1500x3000                   277           10       7.907"
    "         32,8\n"
    "2       LA304-15-2B        Pasta decapante                                            166            5       1.766"
    "         49,2\n",
    # Due titoli attaccati: 6 sono i colli.
    "Descrizione             Cod. art.        ColliQ.tà consegnata     Importo €       A saldo\n"
    "Guarnizione adesiva     VT-0830              6              8                          45\n",
])
def test_nel_dubbio_nessuna_quantita(tabella):
    assert {quantita for _, _, quantita in righe_di(tabella)} == {None}


@pytest.mark.parametrize("tabella", [
    "Codice    Descrizione    UM    Quantità              Prezzo                Totale\n"
    "A-1       Vite           PZ                  40                 0,12                 4,80\n"
    "A-2       Dado           PZ                  15                 0,08                 1,20\n",
    "Codice    Descrizione    UM                  Quantità                Prezzo                Totale\n"
    "A-1       Vite           PZ     40                    0,12                  4,80\n"
    "A-2       Dado           PZ     15                    0,08                  1,20\n",
])
def test_numeri_lontani_dal_loro_titolo(tabella):
    """Titoli a sinistra e numeri a destra, o il contrario: si decide guardando tutta la tabella insieme."""
    assert righe_di(tabella) == DUE_ARTICOLI


def test_riquadri_sopra_la_tabella():
    """Due linee vuote staccano "Rif. Vs. ordine" dai titoli."""
    assert righe_di("Causale                                           Rif. Vs. ordine\n\n\n"
                    "                              Descrizione                                U.M.      Quantità      Peso kg\n"
                    "Imbuto di scarico, sp. 2 mm                                               pz            60        153,7\n"
                    ) == [("", "Imbuto di scarico, sp. 2 mm", 60)]


def test_un_testo_staccato_non_e_il_seguito_se_le_altre_descrizioni_sono_attaccate():
    assert righe_di(TITOLI + "LA304-15    Lamiera sp. 1,5                     PZ           6\n\n\n"
                             "            pellicola protettiva\n\n\n"
                             "LA316-30    Lamiera sp. 3 con                   PZ          11\n"
                             "            pellicola protettiva\n") == [
        ("LA304-15", "Lamiera sp. 1,5", 6), ("LA316-30", "Lamiera sp. 3 con pellicola protettiva", 11)]


def test_il_piede_in_mezzo_e_in_fondo():
    """"Causale" non chiude la tabella, perche' sotto c'e' un altro articolo. "Firma conducente" si'."""
    assert righe_di(TITOLI + "VT-10       Vite                                PZ          40\n"
                             "    Causale del trasporto: Vendita                    N. colli: 3\n\n"
                             "DD-08       Dado                                PZ          15\n"
                             "            Firma conducente\n") == [("VT-10", "Vite", 40), ("DD-08", "Dado", 15)]


def test_la_virgola_dei_chili_non_separa_le_migliaia():
    """"1,000" pezzi accanto a "40" sono mille; "12,500" chili nella stessa colonna non si sa."""
    assert [quantita for _, _, quantita in righe_di(
        TITOLI + "A-1         Vite                                PZ       1,000\n"
                 "A-2         Dado                                PZ          40\n"
                 "A-3         Filo                                KG      12,500\n")] == [1000, 40, None]


def test_una_nota_scritta_per_far_perdere_tempo():
    """Un'espressione regolare sbagliata qui ci metteva 25 secondi."""
    inizio = perf_counter()
    assert len(righe_di(TITOLI + "A-1         Vite                PZ          40\n            Lotto" + ":" * 400 + "x")) == 1
    assert perf_counter() - inizio < 2


def test_uno_spazio_largo_dentro_la_descrizione():
    assert righe_di("Codice      Descrizione                    UM      Quantità\n"
                    "A-1         Vite TE         M8x30          PZ      40\n") == [("A-1", "Vite TE M8x30", 40)]


def test_una_frase_staccata_non_continua_la_descrizione():
    """Su un modulo a righe la descrizione va a capo staccata, ma "Pallet da restituire" e' un'altra cosa."""
    def sotto(testo):
        return righe_di(TITOLI + f"\nA-1         Vite TE M8x30                       PZ          40\n\n\n            {testo}\n")

    assert sotto("zincata bianca") == [("A-1", "Vite TE M8x30 zincata bianca", 40)]
    assert sotto("Pallet da restituire") == [("A-1", "Vite TE M8x30", 40)]
