from datetime import date
from decimal import Decimal

import pytest

from lettore.valori import date_nel_testo, leggi_data, leggi_numero, numeri_nel_testo, scrivi_numero


@pytest.mark.parametrize("testo, atteso", [
    ("12", "12"),
    ("12,50", "12.5"),
    ("1.250", "1250"),
    ("1.250,75", "1250.75"),
    ("12.50", "12.5"),  # i fornitori esteri: due cifre dopo il punto non sono migliaia
    ("1,000.00", "1000"),
    ("12 pz", None),
    ("", None),
])
def test_numeri_italiani(testo, atteso):
    assert leggi_numero(testo) == (Decimal(atteso) if atteso else None)


@pytest.mark.parametrize("testo, attesa", [
    ("03/12/2026", date(2026, 12, 3)),
    ("3-12-26", date(2026, 12, 3)),
    ("3 dicembre 2026", date(2026, 12, 3)),
    ("31/02/2026", None),
    ("3 brumaio 2026", None),
])
def test_date_italiane(testo, attesa):
    assert leggi_data(testo) == attesa


def test_nel_testo_si_prendono_solo_i_valori_interi():
    testo = "Vite M8x30 A2-70 codice 933A2-08030 pz 1.500 del 03/12/2026"
    assert numeri_nel_testo(testo) == {Decimal(1500)}
    assert date_nel_testo(testo) == {date(2026, 12, 3)}


def test_scrivere_i_numeri():
    # Lo zero e' la somma di nessuna riga: Python lo calcola come intero e non come Decimal.
    assert [scrivi_numero(n) for n in (None, 0, Decimal("1250.50"))] == ["", "0", "1250,50"]
