"""Uso: python -m lettore avvia | leggi FILE.pdf | misura | genera"""

import argparse
import sys
from pathlib import Path

from .impostazioni import ESEMPI, PORTA
from .lettori import LETTORI
from .modelli import ErroreLettura
from .testo import estrai_testo


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m lettore")
    comandi = parser.add_subparsers(dest="comando", required=True)
    comandi.add_parser("avvia", help="apre la pagina di revisione")
    comandi.add_parser("genera", help="ricrea le 60 bolle di esempio")
    leggi = comandi.add_parser("leggi", help="legge un PDF e stampa il JSON")
    leggi.add_argument("file", type=Path)
    misura = comandi.add_parser("misura", help="precisione per campo sulle bolle di esempio")
    for comando in (leggi, misura):
        comando.add_argument("--lettore", choices=LETTORI, default="regole")
    quali = misura.add_mutually_exclusive_group()
    quali.add_argument("--nuove", type=int, metavar="N", help="misura su N bolle create al momento")
    quali.add_argument("--cartella", type=Path, help="misura sui PDF di una cartella, ognuno con il suo JSON giusto")
    scelte = parser.parse_args()

    try:
        return esegui(scelte)
    except (ErroreLettura, OSError) as errore:
        print(errore, file=sys.stderr)
        return 1


def esegui(scelte: argparse.Namespace) -> int:
    # Gli import stanno qui perche' ogni comando carichi solo quello che gli serve.
    if scelte.comando == "avvia":
        import uvicorn
        uvicorn.run("lettore.web:app", host="127.0.0.1", port=PORTA)
    elif scelte.comando == "genera":
        from .generatore import genera, genera_per_commessa_pronta
        genera(ESEMPI)
        genera_per_commessa_pronta(ESEMPI.parent)
        print(f"Create le bolle di esempio in {ESEMPI}")
    elif scelte.comando == "leggi":
        from .controlli import controlla
        testo = estrai_testo(scelte.file.read_bytes())
        bolla = LETTORI[scelte.lettore](testo)
        print(bolla.model_dump_json(by_alias=True, indent=2))
        for segnalazione in controlla(bolla, testo):
            print(f"Attenzione, {segnalazione}", file=sys.stderr)
    elif scelte.comando == "misura":
        from .misura import misura, misura_nuove, tabella
        leggi = LETTORI[scelte.lettore]
        print(f"Lettore: {scelte.lettore}\n")
        if scelte.cartella:
            gruppi = misura(leggi, scelte.cartella, sviluppo=0)
        else:
            gruppi = misura_nuove(leggi, scelte.nuove) if scelte.nuove else misura(leggi, ESEMPI)
        print(tabella(gruppi))
    return 0


if __name__ == "__main__":
    sys.exit(main())
