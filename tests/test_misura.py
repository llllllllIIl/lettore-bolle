import pytest

from lettore import regole
from lettore.controlli import controlla
from lettore.generatore import genera
from lettore.impostazioni import ESEMPI, QUANTE_BOLLE
from lettore.misura import misura, misura_nuove, tabella
from lettore.modelli import Bolla, ErroreLettura, LettoreSpento
from lettore.testo import estrai_testo


@pytest.fixture(scope="module")
def regole_misurate():
    return misura(regole.leggi, ESEMPI)


def test_il_generatore_e_ripetibile(tmp_path):
    genera(tmp_path)
    risposte = sorted(ESEMPI.glob("*.json"))
    assert len(risposte) == len(list(ESEMPI.glob("*.pdf"))) == QUANTE_BOLLE
    for risposta in risposte:
        assert (tmp_path / risposta.name).read_bytes() == risposta.read_bytes().replace(b"\r\n", b"\n")


def test_le_risposte_giuste_sono_scritte_nei_pdf():
    """Se il generatore stampasse una cosa e ne salvasse un'altra, la misura non varrebbe niente."""
    for pdf in ESEMPI.glob("*.pdf"):
        giusta = Bolla.model_validate_json(pdf.with_suffix(".json").read_text(encoding="utf-8"))
        messaggi = [s.messaggio for s in controlla(giusta, estrai_testo(pdf.read_bytes()))]
        assert not [m for m in messaggi if "trovat" in m], pdf.name


def test_precisione_del_lettore_a_regole(regole_misurate):
    """Se una modifica peggiora il lettore, si vede qui. I numeri sono quelli scritti nel README."""
    sviluppo, prova = regole_misurate["sviluppo"], regole_misurate["prova"]
    assert (sviluppo.bolle, prova.bolle) == (40, 20)
    assert sviluppo.sbagliate == []
    assert prova.sbagliate == []


def test_bolle_disegnate_da_altri():
    """Impaginazioni di altri quattro autori. Le regole sono state corrette guardandole: qui si controlla solo di
    non tornare indietro, non quanto il lettore e' preciso."""
    assert misura(regole.leggi, ESEMPI.parent / "altrui", sviluppo=0)["prova"].sbagliate == []


def test_la_misura_conta_davvero_gli_errori():
    """Un lettore che sbaglia sempre il numero e perde l'ultima riga, per controllare chi misura."""
    def distratto(testo):
        bolla = regole.leggi(testo)
        bolla.numero = "sbagliato"
        bolla.righe = bolla.righe[:-1]
        return bolla

    sviluppo = misura(distratto, ESEMPI)["sviluppo"]
    assert sviluppo.giusti["numero"] == 0 and sviluppo.giusti["fornitore"] == 40
    assert sviluppo.totali["quantita"] - sviluppo.giusti["quantita"] == 40
    assert len(sviluppo.sbagliate) == 40


def test_misura_su_bolle_nuove():
    gruppi = misura_nuove(regole.leggi, 8)
    assert list(gruppi) == ["prova"] and gruppi["prova"].bolle == 8


def test_lettore_che_si_arrende_o_spento():
    def si_arrende(_):
        raise ErroreLettura("non ci riesco")

    def spento(_):
        raise LettoreSpento("spento")

    assert "0/40" in tabella(misura(si_arrende, ESEMPI))
    with pytest.raises(LettoreSpento):
        misura(spento, ESEMPI)
