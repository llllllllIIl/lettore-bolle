"""I due lettori hanno la stessa forma: ricevono il testo del PDF e restituiscono una Bolla."""

from . import ai, regole

LETTORI = {"regole": regole.leggi, "ai": ai.leggi}
