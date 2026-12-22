"""Confronta un lettore con la risposta giusta delle bolle di esempio, campo per campo."""

from collections import Counter
from collections.abc import Callable
from itertools import zip_longest
from pathlib import Path
from tempfile import TemporaryDirectory

from .controlli import controlla
from .impostazioni import SVILUPPO
from .modelli import Bolla, ErroreLettura, LettoreSpento, Riga
from .testo import estrai_testo

CAMPI_BOLLA = [campo for campo in Bolla.model_fields if campo != "righe"]
CAMPI_RIGA = list(Riga.model_fields)
SOLO_CONTROLLO = {"totale_quantita", "numero_righe"}  # non si mandano a Commessa Pronta


class Conteggio:
    def __init__(self):
        self.giusti = Counter()
        self.totali = Counter()
        self.bolle = 0
        self.sbagliate: list[str] = []  # almeno un dato da mandare e' sbagliato
        self.senza_avviso: list[str] = []  # e in piu' nessun controllo se n'e' accorto

    def segna(self, campo: str, giusto: bool) -> None:
        self.totali[campo] += 1
        self.giusti[campo] += giusto

    def confronta(self, nome: str, giusta: Bolla, letta: Bolla, testo: str) -> None:
        for campo in CAMPI_BOLLA:
            self.segna(campo, getattr(giusta, campo) == getattr(letta, campo))
        # Le righe si confrontano per posizione. Contano come errore sia quelle perse
        # sia quelle inventate, per questo si va fino in fondo alla lista piu' lunga.
        for attesa, avuta in zip_longest(giusta.righe, letta.righe):
            for campo in CAMPI_RIGA:
                self.segna(campo, bool(attesa and avuta) and getattr(attesa, campo) == getattr(avuta, campo))
        self.bolle += 1
        if giusta.model_dump(exclude=SOLO_CONTROLLO) != letta.model_dump(exclude=SOLO_CONTROLLO):
            self.sbagliate.append(nome)
            if not controlla(letta, testo):
                self.senza_avviso.append(nome)


def misura(leggi: Callable[[str], Bolla], cartella: Path, sviluppo: int = SVILUPPO) -> dict[str, Conteggio]:
    gruppi = {"sviluppo": Conteggio(), "prova": Conteggio()}
    for i, pdf in enumerate(sorted(cartella.glob("*.pdf"))):
        giusta = Bolla.model_validate_json(pdf.with_suffix(".json").read_text(encoding="utf-8"))
        testo = estrai_testo(pdf.read_bytes())
        try:
            letta = leggi(testo)
        except LettoreSpento:
            raise  # senza modello non c'e' niente da misurare: meglio nessun numero che uno zero falso
        except ErroreLettura:
            letta = Bolla()  # il lettore si e' arreso: conta come tutto non letto
        gruppi["sviluppo" if i < sviluppo else "prova"].confronta(pdf.stem, giusta, letta, testo)
    return {nome: gruppo for nome, gruppo in gruppi.items() if gruppo.bolle}


def misura_nuove(leggi: Callable[[str], Bolla], quante: int) -> dict[str, Conteggio]:
    """Venti bolle di prova sono poche e possono essere un campione fortunato: qui se ne creano quante si vuole."""
    from .generatore import genera  # reportlab serve solo a chi genera
    with TemporaryDirectory() as cartella:
        genera(Path(cartella), range(1000, 1000 + quante))
        return misura(leggi, Path(cartella), sviluppo=0)


def tabella(gruppi: dict[str, Conteggio]) -> str:
    def linea(titolo: str, valori: list[str]) -> str:
        return f"{titolo:<26}" + "".join(f"{valore:>24}" for valore in valori)

    def percentuale(gruppo: Conteggio, campo: str) -> str:
        giusti, totali = gruppo.giusti[campo], gruppo.totali[campo]
        return f"{giusti}/{totali} {giusti / totali if totali else 0:7.1%}"

    tutti = list(gruppi.values())
    linee = [linea("campo", [f"{nome} ({gruppo.bolle} bolle)" for nome, gruppo in gruppi.items()])]
    for campo in CAMPI_BOLLA + CAMPI_RIGA:
        linee.append(linea(campo, [percentuale(gruppo, campo) for gruppo in tutti]))
    linee += [
        "",
        linea("bolle da mandare giuste", [f"{g.bolle - len(g.sbagliate)}/{g.bolle}" for g in tutti]),
        linea("bolle sbagliate", [str(len(g.sbagliate)) for g in tutti]),
        linea("  di cui senza avvisi", [str(len(g.senza_avviso)) for g in tutti]),
    ]
    return "\n".join(linee)
