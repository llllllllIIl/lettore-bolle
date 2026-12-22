"""La bolla come la usa tutto il programma: lettori, controlli, pagina e invio."""

from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, PlainSerializer, WithJsonSchema
from pydantic.alias_generators import to_camel

# In Python la quantita' e' un Decimal, cosi' 0.1 + 0.2 fa 0.3 e i totali tornano.
# Nel JSON diventa un numero normale, come chiede Commessa Pronta.
Quantita = Annotated[
    Decimal,
    PlainSerializer(float, when_used="json"),
    WithJsonSchema({"type": "number"}),
]


class Modello(BaseModel):
    # Nel JSON i nomi sono in camelCase (numeroOrdine), nel codice no (numero_ordine).
    # "forbid": un campo in piu' e' un errore, non viene ignorato in silenzio.
    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="forbid",
        # Nello schema dato al modello AI ogni campo e' obbligatorio: se non lo trova scrive null.
        json_schema_serialization_defaults_required=True,
    )


# In tutti i campi None vuol dire: sul documento non c'e', oppure non e' stato trovato.
# Un lettore lascia vuoto quello che non capisce, non tira a indovinare.


class Riga(Modello):
    codice_fornitore: str
    descrizione: str = ""
    quantita: Quantita | None = None


class Bolla(Modello):
    numero: str | None = None
    fornitore: str | None = None
    data: date | None = None
    numero_ordine: str | None = None
    righe: list[Riga] = []
    # Stampati in fondo ad alcune bolle: servono solo per controllare i conti.
    totale_quantita: Quantita | None = None
    numero_righe: int | None = None


class ErroreLettura(Exception):
    """Il documento non si puo' leggere. Il messaggio e' per chi usa il programma."""


class LettoreSpento(ErroreLettura):
    """Il modello AI non e' raggiungibile: non dice niente su quanto sa leggere."""
