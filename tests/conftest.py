import json
import os
import tempfile
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from threading import Thread

import pytest

# Prima di importare il programma: i test non devono toccare le bolle vere.
os.environ["LETTORE_DATI"] = tempfile.mkdtemp(prefix="lettore-bolle-")

from fastapi.testclient import TestClient  # noqa: E402
from reportlab.pdfgen.canvas import Canvas  # noqa: E402

from lettore import impostazioni, web  # noqa: E402
from lettore.archivio import Archivio  # noqa: E402
from lettore.testo import estrai_testo  # noqa: E402

CADE = "chiude la connessione senza rispondere"


class FintoServer:
    """Un server HTTP vero su una porta libera. `rispondi` riceve il corpo e da' (codice, json)."""

    def __init__(self, rispondi):
        self.richieste = []
        finto = self

        class Gestore(BaseHTTPRequestHandler):
            def do_POST(self):
                corpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                finto.richieste.append((self.path, corpo))
                self.concludi(rispondi(corpo))

            def do_GET(self):
                self.concludi((200, {"data": [{"id": "text-embedding-finto"}, {"id": "modello-finto"}]}))

            def concludi(self, risposta):
                if risposta == CADE:
                    self.close_connection = True
                    return
                codice, dati = risposta
                corpo = json.dumps(dati).encode()
                self.send_response(codice)
                self.send_header("Content-Length", str(len(corpo)))
                self.end_headers()
                self.wfile.write(corpo)

            def log_message(self, *_):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Gestore)
        self.indirizzo = f"http://127.0.0.1:{self.server.server_port}"
        Thread(target=self.server.serve_forever, args=(0.01,), daemon=True).start()

    def spegni(self):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def finto_server():
    accesi = []

    def accendi(rispondi):
        accesi.append(FintoServer(rispondi))
        return accesi[-1]

    yield accendi
    for server in accesi:
        server.spegni()


class FintaCommessaPronta:
    """Le risposte del contratto: 201 la prima volta, 409 per un doppione, 400 se glielo si chiede."""

    def __init__(self, accendi):
        self.registrate = []
        self.modo = "normale"  # oppure "perde_risposta", "rifiuta", "guasta", "lenta"
        self.eccezioni = []
        self.server = accendi(self.rispondi)

    def rispondi(self, bolla):
        if self.modo == "lenta":
            time.sleep(0.2)
        if self.modo == "guasta":
            return 500, {}
        if self.modo == "rifiuta":
            return 400, {"title": "Dati non validi", "detail": "Il fornitore non esiste."}
        chiave = (bolla["fornitore"], bolla["numero"], bolla["data"][:4])
        if chiave in self.registrate:
            return 409, {"title": "Bolla già presente"}
        self.registrate.append(chiave)
        if self.modo == "perde_risposta":
            return CADE
        return 201, {"id": len(self.registrate), "stato": "Registrata", "eccezioni": self.eccezioni}


@pytest.fixture
def commessa_pronta(finto_server, monkeypatch):
    finta = FintaCommessaPronta(finto_server)
    monkeypatch.setattr(impostazioni, "COMMESSA_PRONTA_URL", finta.server.indirizzo)
    return finta


@pytest.fixture
def sito(tmp_path, monkeypatch):
    monkeypatch.setattr(web, "archivio", Archivio(tmp_path / "bolle.sqlite"))
    monkeypatch.setattr(web, "estrai_con_limite", estrai_testo)  # un processo nuovo per ogni PDF e' lento
    return TestClient(web.app, base_url="http://127.0.0.1")


PAGINA_NUOVA = "pagina nuova"


def crea_pdf(*linee: str) -> bytes:
    """Un PDF di prova con le linee date, a caratteri fissi cosi' le colonne restano allineate."""
    file = BytesIO()
    tela = Canvas(file)
    tela.setFont("Courier", 8)
    y = 800
    for linea in linee:
        if linea == PAGINA_NUOVA:
            tela.showPage()
            tela.setFont("Courier", 8)
            y = 800
        else:
            tela.drawString(30, y, linea)
            y -= 12
    tela.save()
    return file.getvalue()
