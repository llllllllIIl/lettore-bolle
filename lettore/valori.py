"""Numeri e date come si scrivono sulle bolle italiane."""

import re
from datetime import date
from decimal import Decimal

# "450.00" e "1,000.00" sono scritti all'inglese: con due cifre dopo il punto non ci sono dubbi.
# Nemmeno con "0.350", perche' le migliaia non cominciano da zero.
NUMERO = (r"\d{1,3}(?:,\d{3})+\.\d\d(?!\d)|0\.\d{3}(?![\d.,])|[1-9]\d{0,2}(?:\.\d{3})+(?:,\d+)?|"
          r"\d+(?:,\d+|\.\d{1,2}(?!\d))?")
MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"]
# Quelli dei fornitori esteri, dove cominciano in un altro modo.
MESI_ESTERI = {"jan": 1, "mär": 3, "may": 5, "mai": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10, "okt": 10,
               "dec": 12, "dez": 12}
# 2026-12-03, 03/12/2026, 03.12.26, 3 dicembre 2026, 3-dic-26
MESE = rf"(?:{'|'.join([*MESI, *MESI_ESTERI])})[a-zä]*\.?"
DATA = (r"(?<!\d)(?:20\d\d-\d\d-\d\d|"
        rf"\d{{1,2}}(?:/\d{{1,2}}/|\.\d{{1,2}}\.|-\d{{1,2}}-|\.?\s+{MESE}\s+|-{MESE}-)(?:\d{{4}}|\d{{2}}))(?!\d)")


def leggi_numero(testo: str) -> Decimal | None:
    """Il punto separa le migliaia e la virgola i decimali: '1.250,50' vale 1250.50."""
    testo = testo.strip()
    if not re.fullmatch(NUMERO, testo):
        return None
    if re.fullmatch(r"[\d,]+\.\d{1,2}|0\.\d{3}", testo):
        return Decimal(testo.replace(",", ""))
    return Decimal(testo.replace(".", "").replace(",", "."))


def leggi_data(testo: str) -> date | None:
    parti = re.fullmatch(r"(\d+)[/.\s-]+(\w+)[/.\s-]+(\d+)", testo.strip().lower())
    if not parti:
        return None
    giorno, mese, anno = parti.groups()
    if len(giorno) == 4:
        giorno, anno = anno, giorno
    if mese.isalpha():
        mese = MESI.index(mese[:3]) + 1 if mese[:3] in MESI else MESI_ESTERI.get(mese[:3], 0)
    anno = int(anno) + (2000 if len(anno) == 2 else 0)
    try:
        return date(anno, int(mese), int(giorno))
    except ValueError:  # per esempio il 31 febbraio
        return None


def numeri_nel_testo(testo: str) -> set[Decimal]:
    # (?<!...) e (?!...): "40x40" e "A2-70" sono pezzi di descrizione, non quantita'.
    trovati = re.findall(rf"(?<![\w.,/-])(?:{NUMERO})(?![\w/-]|[.,]\d)", testo)
    return {leggi_numero(numero) for numero in trovati}


def date_nel_testo(testo: str) -> set[date]:
    trovate = (leggi_data(m.group()) for m in re.finditer(DATA, testo, re.IGNORECASE))
    return {data for data in trovate if data}


def scrivi_numero(valore: Decimal | int | None) -> str:
    return "" if valore is None else f"{Decimal(valore):f}".replace(".", ",")
