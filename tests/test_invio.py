from datetime import date
from decimal import Decimal

from conftest import CADE
from lettore import impostazioni
from lettore.invio import manda
from lettore.modelli import Bolla, Riga

BOLLA = Bolla(
    numero="2412", fornitore="Ferramenta Provaverde Srl", data=date(2026, 11, 5), numero_ordine="31/2026",
    righe=[Riga(codice_fornitore="AB-1", descrizione="Staffa", quantita=Decimal("12.50"))],
    totale_quantita=Decimal("12.50"), numero_righe=1,
)


def test_201_e_corpo_come_da_contratto(commessa_pronta):
    assert manda(BOLLA) == ("mandata", "Registrata in Commessa Pronta.")
    assert commessa_pronta.server.richieste == [("/api/bolle", {
        "numero": "2412", "fornitore": "Ferramenta Provaverde Srl", "data": "2026-11-05", "numeroOrdine": "31/2026",
        "righe": [{"codiceFornitore": "AB-1", "descrizione": "Staffa", "quantita": 12.5}],
    })]


def test_201_con_eccezioni(commessa_pronta):
    commessa_pronta.eccezioni = [{"id": 1, "tipo": "ArticoloSconosciuto", "dettaglio": "AB-1"}]
    esito = manda(BOLLA)
    assert esito.stato == "mandata" and "ArticoloSconosciuto: AB-1" in esito.messaggio


def test_201_con_un_corpo_inatteso(finto_server, monkeypatch):
    monkeypatch.setattr(impostazioni, "COMMESSA_PRONTA_URL", finto_server(lambda _: (201, [])).indirizzo)
    assert manda(BOLLA).stato == "mandata"


def test_400_torna_da_rivedere_con_il_motivo(commessa_pronta):
    commessa_pronta.modo = "rifiuta"
    assert manda(BOLLA) == ("da_rivedere", "Commessa Pronta ha rifiutato la bolla: Il fornitore non esiste.")


def test_errore_del_server_resta_in_coda(commessa_pronta):
    commessa_pronta.modo = "guasta"
    assert manda(BOLLA).stato == "in_coda"


def test_server_spento_resta_in_coda(commessa_pronta):
    commessa_pronta.server.spegni()
    assert manda(BOLLA).stato == "in_coda"


def test_server_che_non_risponde_in_tempo(finto_server, monkeypatch):
    from threading import Event
    fine = Event()
    lento = finto_server(lambda _: fine.wait(5) and CADE)
    monkeypatch.setattr(impostazioni, "COMMESSA_PRONTA_URL", lento.indirizzo)
    monkeypatch.setattr(impostazioni, "ATTESA_INVIO", 0.2)
    assert manda(BOLLA).stato == "in_coda"
    fine.set()


def test_risposta_persa_e_rimando_non_creano_doppioni(commessa_pronta):
    commessa_pronta.modo = "perde_risposta"  # la bolla arriva, ma noi non lo sappiamo
    assert manda(BOLLA).stato == "in_coda"
    commessa_pronta.modo = "normale"
    assert manda(BOLLA).stato == "gia_presente"
    assert len(commessa_pronta.registrate) == 1
