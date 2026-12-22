"""Le impostazioni si cambiano con variabili d'ambiente: nel codice non ci sono segreti."""

import os
from pathlib import Path

RADICE = Path(__file__).parent.parent

# Bolle di esempio: le prime 40 si guardano mentre si sviluppa, le altre 20 servono solo a misurare.
ESEMPI = RADICE / "esempi" / "bolle"
QUANTE_BOLLE, SVILUPPO = 60, 40

# Dove si salvano le bolle caricate e la coda.
CARTELLA_DATI = Path(os.environ.get("LETTORE_DATI", RADICE / "dati"))
PORTA = int(os.environ.get("LETTORE_PORTA", "8091"))

# Sulle bolle in arrivo noi siamo il destinatario: cosi' il lettore non ci scambia per il fornitore.
NOSTRA_AZIENDA = os.environ.get("NOSTRA_AZIENDA", "Inox Piave")

COMMESSA_PRONTA_URL = os.environ.get("COMMESSA_PRONTA_URL", "http://127.0.0.1:5081")
ATTESA_INVIO = 10  # secondi

# Modello locale con API compatibile OpenAI, per esempio LM Studio.
AI_URL = os.environ.get("LETTORE_AI_URL", "http://127.0.0.1:1234/v1")
AI_MODELLO = os.environ.get("LETTORE_AI_MODELLO", "")
