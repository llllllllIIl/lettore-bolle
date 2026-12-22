"""Manda una bolla confermata a Commessa Pronta e traduce la risposta in uno stato."""

from typing import NamedTuple

import httpx

from . import impostazioni
from .modelli import Bolla


class Esito(NamedTuple):
    stato: str
    messaggio: str


def manda(bolla: Bolla) -> Esito:
    corpo = bolla.model_dump(mode="json", by_alias=True, exclude={"totale_quantita", "numero_righe"})
    try:
        with httpx.Client(timeout=impostazioni.ATTESA_INVIO, trust_env=False) as client:
            risposta = client.post(f"{impostazioni.COMMESSA_PRONTA_URL}/api/bolle", json=corpo)
    except httpx.HTTPError:
        # Non sappiamo se la richiesta e' arrivata. Rimandarla non e' un rischio: se era
        # arrivata, Commessa Pronta riconosce il doppione e risponde 409.
        return Esito("in_coda", "Commessa Pronta non risponde. La bolla resta in coda.")

    if risposta.status_code == 201:
        eccezioni = corpo_json(risposta).get("eccezioni", [])
        if eccezioni:
            elenco = "; ".join(f"{e['tipo']}: {e['dettaglio']}" for e in eccezioni)
            return Esito("mandata", f"Arrivata, ma da controllare in Commessa Pronta. {elenco}")
        return Esito("mandata", "Registrata in Commessa Pronta.")
    if risposta.status_code == 409:
        return Esito("gia_presente", "Commessa Pronta aveva già una bolla con questo fornitore, numero e anno. "
                                     "Non è stato creato un doppione.")
    if risposta.status_code == 400:
        motivo = corpo_json(risposta).get("detail", "dati non validi")
        return Esito("da_rivedere", f"Commessa Pronta ha rifiutato la bolla: {motivo}")
    return Esito("in_coda", f"Commessa Pronta ha risposto con un errore ({risposta.status_code}). La bolla resta in coda.")


def corpo_json(risposta: httpx.Response) -> dict:
    try:
        dati = risposta.json()
    except ValueError:
        return {}
    return dati if isinstance(dati, dict) else {}
