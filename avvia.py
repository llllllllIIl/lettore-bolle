"""Un comando solo: la prima volta prepara l'ambiente, poi apre il programma."""

import os
import subprocess
import venv
from pathlib import Path

RADICE = Path(__file__).parent
AMBIENTE = RADICE / ".venv"
PYTHON = AMBIENTE / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
PRONTO = AMBIENTE / "pronto"  # si crea solo a installazione finita: se si interrompe, si ricomincia

if not PRONTO.exists():
    print("Prima volta: preparo l'ambiente, ci vuole un minuto.")
    venv.create(AMBIENTE, with_pip=True)
    subprocess.run([PYTHON, "-m", "pip", "install", "-q", "-r", RADICE / "requirements.txt"], check=True)
    PRONTO.touch()

try:
    subprocess.run([PYTHON, "-m", "lettore", "avvia"], cwd=RADICE)
except KeyboardInterrupt:
    pass
