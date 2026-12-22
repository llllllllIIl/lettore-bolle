"""La pagina di revisione: si carica un PDF, si controlla, si corregge e si conferma."""

from datetime import date
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit

from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as ErroreHttp
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .archivio import Archivio
from .controlli import controlla
from .impostazioni import CARTELLA_DATI, ESEMPI
from .invio import manda
from .lettori import LETTORI
from .modelli import Bolla, ErroreLettura, Riga
from .testo import estrai_con_limite
from .valori import leggi_numero, scrivi_numero

QUI = Path(__file__).parent
STATI = {
    "da_rivedere": "Da rivedere",
    "in_coda": "In coda",
    "mandata": "Mandata",
    "gia_presente": "Già presente",
}
PESO_MASSIMO = 10 * 1024 * 1024

app = FastAPI(title="Lettore Bolle", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/statici", StaticFiles(directory=QUI / "statici"), name="statici")
pagine = Jinja2Templates(directory=QUI / "pagine")
archivio = Archivio(CARTELLA_DATI / "bolle.sqlite")
un_invio_alla_volta = Lock()
pagine.env.filters["numero"] = scrivi_numero


@app.middleware("http")
async def proteggi(request: Request, call_next):
    # Un altro sito aperto nello stesso browser potrebbe mandare moduli a 127.0.0.1:
    # si accettano solo quelli partiti dalle nostre pagine.
    origine = request.headers.get("origin")
    if request.method == "POST" and origine and urlsplit(origine).netloc != request.headers.get("host"):
        return PlainTextResponse("Richiesta arrivata da un altro sito.", status_code=403)
    risposta = await call_next(request)
    # frame-ancestors: un altro sito non puo' mostrare questa pagina dentro la sua e farci premere "Conferma".
    risposta.headers["Content-Security-Policy"] = (
        "default-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'self'")
    risposta.headers["X-Content-Type-Options"] = "nosniff"
    return risposta


app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


@app.exception_handler(ErroreHttp)
@app.exception_handler(RequestValidationError)
def pagina_di_errore(request: Request, errore: Exception):
    codice = getattr(errore, "status_code", 422)
    if codice == 404:
        return mostra_elenco(request, "Questa bolla non c'è: forse è stata eliminata.", 404)
    return mostra_elenco(request, "Il modulo ricevuto non è valido: non è stato salvato niente.", codice)


@app.get("/")
def elenco(request: Request):
    return mostra_elenco(request)


def mostra_elenco(request: Request, errore: str = "", codice: int = 200):
    gruppi = {stato: [] for stato in STATI}
    for salvata in archivio.elenco():
        bolla = Bolla.model_validate_json(salvata["dati"])
        avvisi = len(controlla(bolla, salvata["testo"])) if salvata["stato"] == "da_rivedere" else 0
        gruppi[salvata["stato"]].append({"salvata": salvata, "bolla": bolla, "avvisi": avvisi})
    return pagine.TemplateResponse(
        request, "elenco.html", {"gruppi": gruppi, "stati": STATI, "errore": errore}, status_code=codice)


@app.post("/bolle")
def carica(request: Request, pdf: UploadFile = File(), lettore: str = Form("regole")):
    contenuto = pdf.file.read(PESO_MASSIMO + 1)
    if len(contenuto) > PESO_MASSIMO:
        return mostra_elenco(request, "Il file supera i 10 MB.", 413)
    if lettore not in LETTORI:
        raise HTTPException(400)
    return leggi_e_salva(request, pdf.filename or "senza nome.pdf", contenuto, lettore)


@app.post("/esempio")
def carica_esempio(request: Request):
    """Per provare il programma senza avere una bolla: carica la prima di esempio non ancora caricata."""
    # Si comincia da quella che corrisponde a un ordine della demo di Commessa Pronta.
    per_commessa_pronta = ESEMPI.parent.glob(f"commessa-pronta-{date.today().year}.pdf")
    for percorso in [*per_commessa_pronta, *sorted(ESEMPI.glob("*.pdf"))]:
        contenuto = percorso.read_bytes()
        if archivio.cerca_pdf(contenuto) is None:
            return leggi_e_salva(request, percorso.name, contenuto, "regole")
    return mostra_elenco(request, "Le bolle di esempio sono già tutte caricate.")


def leggi_e_salva(request: Request, nome: str, pdf: bytes, lettore: str):
    gia_caricata = archivio.cerca_pdf(pdf)
    if gia_caricata:
        return vai(f"/bolle/{gia_caricata}?gia_caricata=1")
    try:
        testo = estrai_con_limite(pdf)
        bolla = LETTORI[lettore](testo)
    except ErroreLettura as errore:
        return mostra_elenco(request, str(errore), 422)
    return vai(f"/bolle/{archivio.aggiungi(nome, pdf, testo, lettore, bolla)}")


@app.get("/bolle/{id}")
def rivedi(request: Request, id: int, gia_caricata: bool = False):
    salvata = prendi(id)
    bolla = Bolla.model_validate_json(salvata["dati"])
    segnalazioni = controlla(bolla, salvata["testo"])
    avvisi = {}
    for s in segnalazioni:  # lo stesso campo ne puo' avere piu' di uno, e si devono vedere tutti
        avvisi[s.campo] = f"{avvisi[s.campo]}; {s.messaggio}" if s.campo in avvisi else s.messaggio
    return pagine.TemplateResponse(request, "revisione.html", {
        "salvata": salvata,
        "bolla": bolla,
        "stati": STATI,
        "gia_caricata": gia_caricata,
        "segnalazioni": segnalazioni,
        "avvisi": avvisi,
        "si_puo_mandare": not any(s.blocca for s in segnalazioni),
        "aperta": salvata["stato"] == "da_rivedere",
    })


@app.get("/bolle/{id}/pdf")
def originale(id: int):
    return Response(prendi(id)["pdf"], media_type="application/pdf")


@app.post("/bolle/{id}")
def salva(
    id: int,
    azione: str = Form(),
    numero: str = Form(""),
    fornitore: str = Form(""),
    data: date | None = Form(None),
    numero_ordine: str = Form(""),
    codice: list[str] = Form([]),
    descrizione: list[str] = Form([]),
    quantita: list[str] = Form([]),
    avvisi_visti: list[str] = Form([]),
):
    """Salva le correzioni. Con "conferma", e solo con quella, la bolla va in coda e parte."""
    if not len(codice) == len(descrizione) == len(quantita):
        raise HTTPException(400)
    salvata = prendi(id)
    letta = Bolla.model_validate_json(salvata["dati"])
    bolla = Bolla(
        numero=numero.strip() or None,
        fornitore=fornitore.strip() or None,
        data=data,
        numero_ordine=numero_ordine.strip() or None,
        righe=[
            Riga(codice_fornitore=c.strip(), descrizione=" ".join(d.split()), quantita=leggi_numero(q))
            for c, d, q in zip(codice, descrizione, quantita)
            if c.strip() or d.strip() or q.strip()  # una riga svuotata e' una riga tolta
        ],
        totale_quantita=letta.totale_quantita,
        numero_righe=letta.numero_righe,
    )
    segnalazioni = controlla(bolla, salvata["testo"])
    if azione != "conferma":
        archivio.salva_revisione(id, bolla, "da_rivedere")
    elif any(s.blocca for s in segnalazioni):
        archivio.salva_revisione(id, bolla, "da_rivedere", "Non è stata mandata: manca un dato obbligatorio.")
    elif any(str(s) not in avvisi_visti for s in segnalazioni):
        # Anche chi corregge puo' sbagliare tasto: non parte niente con un avviso che nessuno ha ancora visto.
        archivio.salva_revisione(id, bolla, "da_rivedere", "Non è ancora stata mandata: dopo le correzioni ci sono "
                                                           "avvisi nuovi. Se i valori sono giusti, conferma di nuovo.")
    else:
        # Prima si salva in coda, poi si manda: se il programma si chiude a meta', la bolla non si perde.
        archivio.salva_revisione(id, bolla, "in_coda")
        spedisci(id)
    return vai(f"/bolle/{id}")


@app.post("/bolle/{id}/manda")
def rimanda(id: int):
    spedisci(id)
    return vai(f"/bolle/{id}")


@app.post("/coda/manda")
def rimanda_tutte():
    for salvata in archivio.elenco():
        if salvata["stato"] == "in_coda":
            spedisci(salvata["id"])
    return vai("/")


@app.post("/bolle/{id}/riapri")
def riapri(id: int):
    """Se il numero era letto male, il doppione segnalato da Commessa Pronta era un'altra bolla."""
    archivio.cambia_stato(id, da="gia_presente", a="da_rivedere")
    return vai(f"/bolle/{id}")


@app.post("/bolle/{id}/elimina")
def elimina(id: int):
    archivio.elimina(id)
    return vai("/")


def spedisci(id: int) -> None:
    # Con due clic ravvicinati il secondo aspetta qui, poi rilegge lo stato e trova la bolla gia' mandata.
    with un_invio_alla_volta:
        salvata = prendi(id)
        if salvata["stato"] == "in_coda":
            esito = manda(Bolla.model_validate_json(salvata["dati"]))
            archivio.cambia_stato(id, da="in_coda", a=esito.stato, messaggio=esito.messaggio)


def prendi(id: int):
    salvata = archivio.prendi(id)
    if salvata is None:
        raise HTTPException(404)
    return salvata


def vai(indirizzo: str) -> RedirectResponse:
    # 303: ricaricando la pagina il browser non ripete l'invio del modulo.
    return RedirectResponse(indirizzo, status_code=303)
