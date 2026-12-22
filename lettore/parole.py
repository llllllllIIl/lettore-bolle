"""Le parole che si trovano sulle bolle: etichette, titoli delle colonne, annotazioni.

Una dicitura nuova si aggiunge qui. Sono espressioni regolari e non distinguono le maiuscole, tranne dove c'e'
"(?-i:": per esempio "1234 B" e' un numero solo, mentre "1234 a" no.
"""

import re

from .impostazioni import NOSTRA_AZIENDA
from .valori import DATA, MESE

# --- Valori ---

# Una parola con almeno una cifra che non sia una data: 1234/A, OF-2026-031.
CODICE = rf"(?!{DATA})(?=\S*\d)\w(?:[\w./-]*\w)?"
# Anche con una sigla davanti: "OF 293/26". "tel 0438" e "pag 1" non sono sigle.
# Se dopo c'e' la data, "L 226417 / 27.10.2026", tutto quello che sta prima e' il numero.
# "1234 bis" e "26 000055" vanno avanti dopo lo spazio: meglio nessun numero che mezzo.
INTERO = (r"(?! (?:bis|ter|serie|di \d|"
          r"(?-i:(?:- ?)?(?!(?:IN|IL|DI|DA|A|E|VS|NS|OF) (?!del|DEL)\S)[A-Z]{1,2})(?![\w.'])|"
          rf"(?:- ?)?(?!{DATA})\d+(?![\w./-])|/ ?(?!{DATA})\d{{3,}}(?![\w./-])))")
NUMERO_BOLLA = (r"(?:[a-z]{1,3}\s+(?=\S+\s*/\s*\d\d?[\s./-])|(?!DEL|DAL|PAG|TEL)(?-i:[A-Z]{1,3}) (?=\d{4}))?"
                + CODICE + INTERO)
# "55/2026 del 20/11 e 61/2026" sono due ordini.
UNO_SOLO = rf"(?!(?: del {DATA})? ?(?:[-–,;+&]|\be\b) ?(?:n[.r°º]* ?)?{CODICE})"
NUMERO_ORDINE = (rf"(?:(?!(?:del|dal|di|nr?|vs|ns|rif|tel|fax|pag|cod|mag|via|int|oda|ord)\b)[a-z]{{1,3}}\s+)?{CODICE}"
                 + INTERO + UNO_SOLO)
DATA_INTRODOTTA = rf"(?:[–—-]\s*)?(?:(?:del|(?:emess[oa]\s+)?(?:il|in data)|data)\b[\s:]*)?{DATA}"
# "1234 / A" e "51 / 2026" sono un numero solo: fermarsi a meta' sarebbe sbagliato.
FINE_VALORE = (rf"(?=[\s;):]|[.,](?!\d)|$)(?!\s+/\s*(?:[a-z]{{1,2}}|(?:20)?\d\d)(?![\w./-])(?!\s+{MESE}))"
               r"(?!\s*\((?:ns|nostr|intern))")
PUNTINI = r"(?:\.\s?){4,}"  # quelli che accompagnano l'occhio dalla descrizione alla quantita'

# --- Etichette ---
# Sono in ordine: si prova la prima su tutto il testo, poi la seconda, e cosi' via.
# Quelle piu' precise vengono prima, cosi' "N." da solo si usa quando non c'e' di meglio.

N = r"(?:[\s-]*(?:numero|number|nummer|num\.?|n\.?\s?ro\.?|no\.|n[r.°º]*(?!\w)))"
E_DATA = r"(?:\s*(?:e|/)\s*(?:data|date|datum))?"
DOCUMENTO = (r"(?:d\.?\s?d\.?\s?t\b\.?|bolla(?:\s+(?:di consegna|accompagnatoria))?|"
             r"doc(?:umento|\b\.?)(?:\s+(?:di\s+)?trasp(?:orto|\.))?(?:\s*\(d\.?d\.?t\.?\))?|"
             r"lieferschein|(?:delivery|d[ei]spatch)\s+note)")
FATTURA = r"fattura(?:\s+accompagnatoria)?"  # quella accompagnatoria viaggia con la merce al posto della bolla
ETICHETTE_NUMERO = [
    rf"(?:\b{DOCUMENTO}{N}|(?<!\w){N}\s*(?:del\s+)?{DOCUMENTO}){E_DATA}",
    rf"\b{DOCUMENTO}(?=\s+(?!20\d\d\b(?![/-])){CODICE})",  # "DDT 1234/A", ma non "DDT 2026"
    rf"\b(?:{FATTURA}{N}|(?<!\w){N}\s*(?:della\s+)?{FATTURA}){E_DATA}",
    rf"^{N}{E_DATA}",
    rf"\bconsegna{N}",
    rf"\b{DOCUMENTO}",
]
# "Reso con Vs. DDT n. 117" non e' il numero di questa bolla.
DOCUMENTO_DI_ALTRI = (r"\b(?:v[so]s?\b|vostr[oaie]\b|rif\b|riferimento|reso\b|sostitui|ricevut|rientro|collegat|"
                      r"annull|c/\s?lav|conto lav)")
ETICHETTE_DATA = [
    rf"\bdata\s+(?:del\s+)?(?:{DOCUMENTO}|emissione)",
    r"^(?:in\s+)?(?:data|datum|date)(?!\s*(?:e ora|ord|cons|trasp|part|rit|iniz|scad|pag|sped|stampa))\b",
    r"\bl[iì]['’]?(?=\s+\d)",
    r"(?:^|[-–]\s+)[^\W\d][^\d:,]*,(?=\s+\d)",  # "Treviso, 3 dicembre 2026"
    r"^del\b",
]
ACQUISTO = r"(?:\s+(?:di\s+|d['’]\s*)?(?:acquisto|lavorazione|lavoro|fornitura))?"
ORDINE = rf"(?:ordine|ord\b\.?|o\.?d\.?a\b\.?){ACQUISTO}"
VOSTRO = r"\b(?:v[so]s?\.?|vostro|cliente|cli\.?)"
ETICHETTE_ORDINE = [
    rf"(?:{VOSTRO}\s*(?:rif(?:erimento|\.)?\s*)?{ORDINE}|\b{ORDINE}\s*(?:client[ei]|v[so]s?\b\.?|vostro)|"
    rf"\bihre bestellung|\b(?:your|purchase) order){N}?{E_DATA}",
    rf"\b(?:{ORDINE}{N}|ordine{ACQUISTO}){E_DATA}",
    rf"(?:{VOSTRO}\s*rif(?:erimento|\.)?|\brif(?:erimento|\.)?\s+client[ei]){N}?{E_DATA}",
]
# "Ns. conferma d'ordine 4411" e' il numero che gli ha dato il fornitore.
ORDINE_DI_ALTRI = r"\b(?:ns|nos|nostr[oaie]|intern[oa]|conf|conferma|data|del|riga|pos)\b|\bn/"
QUANTITA = r"(?:quantità|quantita'?|quant\.?|q\.?t[àa]'?|pezzi|pz\b\.?)"
ETICHETTE_TOTALE = [rf"\btot(?:ale|\.)?\s+{QUANTITA}(?:\s+consegnat[aei])?", rf"\b{QUANTITA}\s+total[ei]",
                    r"^totale(?=:)"]
RIGHE = r"(?:righe|articoli|posizioni|voci|lines)"
ETICHETTE_RIGHE = [rf"(?:\b(?:total[ei]?|tot\.?|number of)|(?<!\w){N})\s*{RIGHE}\b(?:\s+documento)?{N}?",
                   rf"^{RIGHE}(?:\s+(?:documento|totali))?\b{N}?"]

# --- Fornitore ---

SOCIETA = (r"\b(?:s\.?\s?r\.?\s?l\.?\s?s?|s\.?\s?p\.?\s?a|s\.?\s?n\.?\s?c|s\.?\s?a\.?\s?s|soc(?:ietà|\.)\s+coop\w*|"
           r"gmbh|ohg|ltd|b\.\s?v|(?-i:KG|AG|BV))\b\.?")
DOPO_LA_SOCIETA = r"\s*(?:&|(?:di|de[il]|e|unipersonale|a r\.?\s?l)\b)"  # "Snc di Rossi & C." e' tutto nome
# Di chi e' il riquadro che ha una di queste scritte sopra o accanto: non del fornitore.
RIQUADRO_DI_ALTRI = (r"vettore|trasportat|corriere|spedizion|destinat|destinaz|spett|luogo|cliente|"
                     r"cessionario|carrier|empfänger|(?:ship|deliver) to")
NOI = r"[\W_]*".join(re.escape(lettera) for lettera in NOSTRA_AZIENDA if lettera.isalnum())  # anche "INOX-PIAVE"
NON_FORNITORE = (rf"{NOI}|{RIQUADRO_DI_ALTRI}|\b{DOCUMENTO}|"
                 r"stampato|software|gestionale|certificat|per conto|deposito|prodotti|mittente|cedente|"
                 r"d\.?p\.?r\b|foglio|pag\b|copia\b|originale|\bdat(?:a|um|e)\b|numero|ordine|causale|"
                 r"rivendit|concessionari|distribut|agent[ei]\b|banca\b|iban|"
                 r"del gruppo|società d|soggetta|sede\b|capitale")
RECAPITO = (r"\b(?:via|viale|v\.le|piazza|p\.zza|borgo|loc\.|località|strada|corso|zona ind|tel\b|p\.?\s?iva|"
            r"partita iva)|"
            r"\b\d{5}\s+[^\W\d]")

# --- Tabella ---

CERTIFICATO = r"\b3\.[12]\b"  # "Certif. 3.1": l'unico titolo di colonna con un numero
# Righe con un prezzo e una quantita', ma non e' merce.
SPESE = r"contributo\b|spese\b|addebito\b|trasporto\b"

# I titoli delle colonne si confrontano senza accenti ne' punti: "Q.tà cons." diventa "qta cons".
# Contano nell'ordine: "Q.tà ordinata" e' una quantita', ma non quella consegnata, e va scartata prima.
TITOLI = [
    ("forse la quantita", r"^tot\w* (cons|sped|evas|fornit)"),  # puo' sommare anche le consegne di prima
    ("mancante", r"\bmancant\w*"),
    ("ordine", r"\b(vs|vostr\w*|client\w*) (rif )?(ord(ine)?|oda)\b|\bord(ine)? client\w*|^n\w* ord(ine)?$"),
    ("codice e descrizione", r"^(cod|art|mat)\w*\b.* (descr\w*|denominazione|definizione|designazione)$"),
    ("prezzo", r"\b(prezz\w*|cost[oi]|import\w*|listino|sc|sconto|iva|euro|eur|valore|(?<!quantita )(?<!qta )netto|"
               r"price|amount|preis|peso|weight|gewicht)\b"),
    ("altra", r"\b(ordin\w*|ord|oda|richiest\w*|rich|contratt\w*|previst\w*|impegnat\w*|teoric\w*|resid\w*|res|saldo|"
              r"inevas\w*|consegnare|evadere|spedire|apert[ao]|gia|prec\w*|da (cons|evad|sped)\w*|bestell\w*|"
              r"ruckstand|ordered|back ?order|data|date|"
              r"coll[io]|conf\w*|scat\w*|carton[ei]|barre|rotol[io]|imball\w*|pallet|bancal\w*|"
              r"lott[oi]|colat[ae]|commess\w*|vs|vostr\w*|client\w*|"
              r"(?:rif|riferimento) (?!art|cod|mat|prod)\w+|"  # "Rif. lavorazione" non e' il codice dell'articolo
              r"ean|dog(?:an\w*)?|zoll\w*|taric|hs|lungh\w*|largh\w*|spess\w*|sp|rev|norma)\b"),
    ("consegnata", r"\b(consegn\w*|cons|spedit\w*|sped|inviat\w*|prelevat\w*|evas\w*|ev|fornit[aeio]|"
                   r"delivered|shipped|geliefert|liefermenge)\b"),
    ("quantita", r"^(tot\w* )?(quantita|quant|qta|qt|qty|qnt|q ta|menge|quantity)\b"),
    # E' la quantita', ma non se accanto c'e' "Quantita'": sono 6 pezzi per 412 kg.
    ("pezzi", r"^(tot\w* )?(pezzi|pz|pcs)\b"),
    ("altro codice", r"^cod\w* (a barre|produttore|prod|costruttore|magazzino|mag)$|^(barcode|dis|disegno)$"),
    ("codice", r"^(ns |nostro )?(cod\w*|sigla|sku|dis|disegno|p n|part n\w*|item n\w*|artikel ?n\w*|art nr?)\b|"
               r"\b(rif|riferimento) (art\w*|cod\w*)"),
    ("descrizione", r"^(descr\w*|denominazione|definizione|natura|designazione|merce|beni|oggetto|lavorazion[ei]|"
                    r"particolare|bezeichnung|beschreibung|goods)\b"),
    # Possono essere il codice o la descrizione: dipende dalle altre colonne.
    ("articolo", r"^(art\w*|item)$"),
    ("materiale", r"^(mat|materiale|prodotto|rif|riferimento)$"),
    ("altra", r"\b(um\w?|u m|unita|un|unmis|mis|me|einheit|uom|unit|pos\w*|riga|rg|progr\w*|note|cert\w*)\b"),
    # Possono essere la quantita', se non c'e' di meglio.
    ("forse la quantita", r"^(kg|m|mt|ml|mq|n|nr|num|numero|tot\w*)\b"),
]
# "Cod. art. Descrizione merce": due titoli stretti scritti attaccati.
DUE_TITOLI = (r"(?<=[^\s/])(?<! e) (?=(?:descrizione|denominazione|definizione|designazione|natura|beschreibung|"
              r"bezeichnung|description)\b)")
NON_ARRIVATO = (r"\b(?:non (?:ancora )?(?:consegnat|disponibil|evas|spedit)|mancant|back\s?order|in arrivo|"
                r"da (?:consegnare|evadere|spedire)(?! (?:a|al|in|presso|entro)\b))")
# "Articoli mancanti", "MATERIALE ANCORA IN ORDINE": quello che c'e' sotto non e' in questa consegna.
SCRITTA_NON_ARRIVATI = (r"\W*(?:(?:articoli|merce|material[ei]|righe|prodotti|resta(?:no)?|ancora|che) )*"
                        rf"(?:{NON_ARRIVATO}|inevas|residu|arretrat|in ordine\b|saldo ordine|seguir|"
                        r"(?:ritirat[oaie] )?(?:in )?res[oi]\W*$)")
# Subito sopra i titoli di una tabella basta trovarla in mezzo a una frase.
NON_CONSEGNATI = (rf"^{SCRITTA_NON_ARRIVATI}|da (?:consegnare|evadere|spedire)|inevas|residu|a rendere|arretrat|"
                  r"^\W*imball")
POSIZIONE = r"^\s*\d{1,3}\)(?=\s)"  # "1)" davanti al codice
# In fondo al foglio, sotto gli articoli: recapiti, non merce.
RECAPITI = (r"\S@\S|\bwww\.|\s\spag(?:ina|\.)?\s*\d|"
            r"(?:^|\s\s)(?:tel|t|fax)\b[\s.:+]*\d(?:[\s/.-]?\d){6}|\b\d{5} [^\d()]+ \([a-z]{2}\)")
UNITA = r"(?:pz|pcs|st|n[r°]?|kg|m[tlq]?|cf|conf|fg|br)\.?"
CON_I_DECIMALI = r"(?:kg|m[tlq]?|lt?|metri|ton)\.?"  # le unita' che possono avere "12,500"
CODICE_SOTTO = r"(?:ns\.?\s*)?(?:cod(?:ice|\.)?|art(?:icolo|\.)|ref\.?)[\s.:]*(?:art(?:icolo|\.)?[\s.:]*)?(\S*\d\S*)"

FINE_TABELLA = (r"\W*(?:materiale|merce|articoli)\s+(?:ancora\s+)?(?:in ordine|non (?:compres|consegnat)|"
                r"da consegnare)|tot(?:ale?|\.)\s*(?:$|:|\d|lines|quant|q\.?t|pezzi|pz|righe|articoli|colli|kg|peso|"
                r"euro|€|merce|imponibile|documento|generale)|quantit[àa]'?\s+total[ei]|causale|"
                r"segue(?:\s+(?:a\s+)?pag|\W*$)")
# Questi chiudono la tabella solo in testa alla riga: dentro una descrizione potrebbero starci.
INIZIO_PIEDE = (rf"annotazioni|note\b|aspetto|trasporto|vettore|porto\b|peso|firma|data\b|consegna\b|resa\b|"
                rf"{RIGHE}\s+total|a riportare|riporto|packag|gross|net weight|carrier|number of|received|"
                rf"(?:numero|n[r.°º]*)\s*(?:dei\s+|di\s+)?(?:colli|righe)|colli\b|aliquota|imponibile|"
                rf"transport\b|versand|anzahl|(?:recipienti|imballi|bombole)\s+vuot|vuoti\b")

# Le righe di testo sotto un articolo che non fanno parte della descrizione.
_FORSE_N = r"(?:(?:n[ro.°º]*|num\.?|numero)[\s.:]*)?"
_LOTTO = rf"(?:colat[ae]|col\.|lott[oi]\b|lot\b\.?|charge|heat|batch|partita)[\s.:]*{_FORSE_N}"
LOTTO = rf"{_FORSE_N}{_LOTTO}(?:/\s*{_LOTTO})?\S*\d"
NOTE = "|".join([
    LOTTO,
    r"(?:ns\.?|nostra)\s*conf|conf(?:erma|\.?\s*(?:d['’]\s*)?ord)",
    rf"(?:rif\S*\s+)?(?:v[so]s?\.?|vostro|ns\.?|nostro)?\s*(?:ord(?:ine|\.|\s+\S*\d)|o\.?d\.?a\b)",
    r"(?:v[so]s?|ns)\.\s*(?:mat|cod|art|comm|rif|dis|d\.?d\.?t)|d\.?d\.?t\b|rif\.|comm(?:essa|\.)\s",
    r"tagli[ae]\b|omaggio|sconto\b|sostitui|scad(?:enza|\.)|matr\.",
    r"(?:adr[\s:]*)?un \d{4}\b",  # "UN 1263" e' il numero delle merci pericolose
    r"cert(?:ificat[oi]|\.)|cod(?:ice|\.)|ubic|paese|origine|taric|hs code|nomenclatura|zolltarif|contributo",
    r"(?:(?:a|in|il) )?(?:saldo|acconto)\b|evaso|consegna\b|segue|urgente|campion",
    r"materiale (?:d|come|conf|a comp)|merce\b",
    r"zeugnis|schmelze|(?:paket|pack|pacco|collo)\b(?:\s*/\s*\w+)?[\s.:n°]*\d",
    r"n\.?\s?b\b|not[ae]\b|made in|country|prov(?:enienza|\.)|rimanenza|data\b|porto (?:franco|ass)|resa\b|aspetto",
    r"peso\s+(?:kg|netto|lordo|teor|tot)|tot(?:ale|\.)?\s*(?:kg|peso|colli|pezzi|:|\d)|colli\b",
])
# Queste invece possono anche continuare una frase: "come da" + "disegno 5089".
FORSE_NOTE = (r"(?:dis(?:egno|\.)|matricola|l\.|doc\.|riga|bolla|en 10204|trasporto|con cert\w*)[\s.:]|"
              r"(?:vostr|nostr)[aeio]\s+(?:comm|cod)|"
              r"(?:s/n|serial|n\S* serie|ean|barcode|nc|intrastat|ref\.|job|cantiere|"
              r"rohs|reach|dop|garanzia|dichiarazione|test report|residuo|rimangono|mancano|parziale|ultima|chiude|"
              r"in sostituzione|(?:ex|vecchio) cod\S*|prezzo|promo|gratis|gratuito|in omaggio|res[oa]|da restituire|"
              r"imballo|fragile|exp\.|tmc|kg [\d.,]+|p\.l\.|volume|iva|marca|produttore|orig\.|"
              r"(?:prodott|fabbricat)o in|"
              r"spedito|(?:già )?consegnato|pronta|prev\.)(?!\w)")
# Una frase non finisce cosi': sotto c'e' il seguito.
CONTINUA = (r"(?:[-–,+/&(]|\s(?:v[so]s?\.|ns\.|vostro|secondo|come|di|da|d['’]|con|in|per|e|a|del|dell[ao]?|su|"
            r"senza|tipo|x))$")
