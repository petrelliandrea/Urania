<p align="center">
  <img src="urania/data/branding/urania_256.png" width="128" alt="Icona di Urania">
</p>

<h1 align="center">Urania</h1>

Programma indipendente di astrologia in Python con interfaccia grafica, per
Windows, macOS e Linux: archivi dei dati di nascita, Tema di Nascita, coppia,
rivoluzioni, transiti e direzioni.

<p align="center">
  <b><a href="https://github.com/petrelliandrea/Urania/releases/latest">Scarica Urania per Windows e Mac</a></b>
</p>

![La finestra di Urania con un tema natale, nel tema «Notte stellata»](docs/finestra.png)

![Il foglio che si stampa o si salva in PDF](docs/foglio.png)

*Le immagini mostrano un soggetto di fantasia.*

## Cosa fa

### Tema di nascita

- Sole-Plutone, Nodo lunare (medio o vero), Luna Nera (apogeo medio),
  Ascendente, Medio Cielo, Vertex, Parte di Fortuna.
- A scelta, con due spunte nella barra in alto: **Chirone, X e Y** e
  **Asteroidi** (Cerere, Pallade, Giunone, Vesta). X e Y sono i pianeti di
  Lisa Morpurgo (Proserpina ed Eolo), che la scuola morpurghiana identifica con
  Eris e Rumina.
- Domificazione: Placido, Koch, Regiomontano, Campano, case uguali, segni
  interi, Porfirio, Topocentrico.
- Aspetti maggiori e minori con tre set di orbite: A (fisso), B e C
  modificabili.
- Schede Posizioni (longitudine, latitudine, moto giornaliero), Case, Aspetti
  (distanza, scarto, orbita ammessa, fase), Griglia degli aspetti e tabulato
  testuale.
- Tema del momento.

### Coppia e gruppo

- Tema Comparato: sinastria a doppia ruota, aspetti tra i due temi, griglia
  incrociata, pianeti dell'uno nelle case dell'altro; Comparazione Veloce.
- Tema Integrato di R. Hand (midpoint, con domificazione per la residenza
  comune) e Tema Integrato SpazioTempo.
- Tema integrato di gruppo, fino a cinque persone.

### Previsioni

- **Rivoluzioni**: Solare, Lunare, di Mercurio, Venere e Marte, per l'anno e la
  località di residenza scelti. Il grafico ha un secondo anello interno con le
  case del tema di nascita e la tabella riporta gli aspetti tra i pianeti della
  rivoluzione e quelli di nascita.
- **Transiti**: tema di transito a doppia ruota, con scarto, fase, inizio,
  momento esatto e fine di ogni aspetto; ricerca delle date esatte in avanti o
  a ritroso; tabulazione dell'anno; ricerca estesa su un periodo a scelta
  (Transi-Master), anche su punti zodiacali liberi; calendario mensile;
  effemeridi grafiche (Graphi-Scope); Transi-Scanner e Trans-Analysis.
- **Tema Progresso** (un giorno = un anno), con Sole Medio o Sole Vero.
- **Direzioni**: primarie mondane (Placido), secondarie (anche della Luna) e
  simboliche, dall'età scelta in avanti.
- Rivoluzioni e transiti anche sui temi integrati e di gruppo.
- Lunazioni ed eclissi dell'anno, Tema della Luna Nuova (anche quella prima
  della nascita).

### Analisi

- Stelle fisse e Parti arabe (con selezione e parti proprie), griglia e alberi
  dei Midpoint, Distanze zodiacali, Coordinate planetarie (ascensione retta,
  declinazione, azimut, altezza), Bioritmi.
- Tema di armonica: classica, domificata e Anno di Armonica.
- Forza dei pianeti (punteggio proprio di Urania) e Modello planetario di
  M. E. Jones.
- Trutina di Hermes (concepimento e ora rettificata), Variazione ora evento.
- Spazio Locale (rosa dei venti, tabella e direzioni sulla mappa),
  Rilocazione, Astrocartografia su mappa del mondo.
- Ayanamsa, Arco Sole-Luna (metodo Jonas), Calcolo effemeridi.

### Grafico e stampa

- **Gradi dei pianeti nella fascia dei segni**, all'altezza del pianeta, come
  li si scrive di solito a mano sulle stampe; l'interno della ruota resta
  sgombro.
- **Linee degli aspetti a scelta**: tra pianeti, anche asteroidi, solo
  maggiori, nessuna. Stampa, PDF e PNG seguono la stessa scelta.
- **Grafico ingrandibile**: rotella del mouse o due dita sul trackpad,
  trascinamento per spostarsi, doppio clic per tornare al grafico intero.
- **Foglio A4 orizzontale** da stampare o salvare in PDF e PNG: nome e dati,
  longitudini planetarie, griglia "aspetti & orbite", ruota con i gradi delle
  cuspidi. Il tabulato si salva anche come testo.

### Temi grafici e finestra

- **Sette temi a scelta** dal menu *Visualizza > Tema*: Chiaro, Scuro (o come
  il sistema), Cartoncino, Notte stellata, Pergamena, Pastello, Grande e
  nitido. I fogli stampati restano uguali con qualsiasi tema.
- **Pannelli staccabili**: Archivio, Posizioni, Case, Aspetti, Griglia,
  Tabulato e Dati si possono staccare, spostare, impilare o chiudere; la
  disposizione viene ricordata.
- Testo ingrandibile dal menu *Visualizza > Dimensione del testo*.

### Archivi e dati di nascita

- Più archivi, con ricerca per nome, data di nascita, pianeta in segno o in
  casa, aspetto; copia e spostamento dei soggetti tra archivi, fusione di
  archivi, elenco su file.
- Dati di nascita con calendario gregoriano o giuliano e controllo delle date
  inesistenti; fuso e ora legale calcolati automaticamente dal database IANA,
  oppure scostamento manuale / ora locale media (LMT).
- Archivio di circa 277.000 località del mondo (62.000 italiane, frazioni
  comprese) con coordinate e fuso orario: basta scrivere le prime lettere, e le
  città estere si trovano anche con il nome italiano (Parigi, Londra, Mosca).
  Si possono aggiungere località personali.
- **Ora legale italiana del 1944** distinta tra Nord (Repubblica Sociale) e
  Sud, in base alla sigla della provincia scritta nella località.
- **Importa gli archivi di Explorer IV** (file `.ST1` `.ST2` `.ST3`): dal menu
  *File* si sceglie la cartella che li contiene.

### Facile da usare, dati al sicuro

- Schermata iniziale con quattro pulsanti grandi, barra delle azioni
  principali, guida rapida (F1).
- Una copia dell'archivio al giorno (le ultime 14) nella cartella "copie di
  sicurezza", con ripristino dal menu *File*.
- Un errore imprevisto non chiude il programma e viene registrato in
  `errori.txt`.
- **Avviso di nuova versione**: all'avvio, al massimo una volta al giorno, il
  programma chiede a GitHub se è uscita una versione più nuova e in quel caso
  propone di scaricarla. Non invia nessun dato dell'archivio e si disattiva dal
  menu *Aiuto*.

## Temi disponibili

Si scelgono dal menu *Visualizza > Tema*; un clic sull'immagine la ingrandisce.

<table>
  <tr>
    <td align="center"><img src="docs/temi/chiaro.png" width="175" alt="Tema Chiaro"><br>Chiaro</td>
    <td align="center"><img src="docs/temi/scuro.png" width="175" alt="Tema Scuro"><br>Scuro</td>
    <td align="center"><img src="docs/temi/cartoncino.png" width="175" alt="Tema Cartoncino"><br>Cartoncino</td>
    <td align="center"><img src="docs/temi/notte-stellata.png" width="175" alt="Tema Notte stellata"><br>Notte stellata</td>
  </tr>
  <tr>
    <td align="center"><img src="docs/temi/pergamena.png" width="175" alt="Tema Pergamena"><br>Pergamena</td>
    <td align="center"><img src="docs/temi/pastello.png" width="175" alt="Tema Pastello"><br>Pastello</td>
    <td align="center"><img src="docs/temi/grande-e-nitido.png" width="175" alt="Tema Grande e nitido"><br>Grande e nitido</td>
    <td></td>
  </tr>
</table>

Con *Come il sistema* il programma segue l'impostazione chiara o scura del
computer.

## Calcolo Effemeridi

Urania non ha effemeridi annuali da preparare: le posizioni vengono calcolate
al momento per qualsiasi data.

- Sole, Luna, pianeti, nodi e Luna Nera: dal 3000 a.C. al 3000 d.C. (6000 anni).
- Asteroidi e Chirone: dal 600 al 2399 d.C. (1800 anni, tre file da 600 anni
  in `urania/data/ephe`).
- X e Y di Morpurgo: dal 1600 al 2400, senza file (orbite di Eris e Rumina dal
  servizio Horizons del JPL, in `urania/morpurgo.py`; scarto dalle posizioni
  del JPL inferiore a un secondo d'arco).

Le date e le ore di rivoluzioni e transiti sono espresse nell'ora civile del
fuso della località (ora legale inclusa), ricavata dall'archivio località.

## Build da sorgente

Serve Python 3.11 o successivo.

**1. Scaricare i sorgenti e preparare l'ambiente**

    git clone https://github.com/petrelliandrea/Urania.git
    cd Urania
    python -m venv .venv

**2. Installare le librerie e avviare**

Windows:

    .venv\Scripts\pip install -r requirements.txt
    .venv\Scripts\python -m urania

macOS e Linux:

    .venv/bin/pip install -r requirements.txt
    .venv/bin/python -m urania

**3. Creare il programma da distribuire** (facoltativo)

- Windows: `tools\build_windows.bat` crea la cartella `dist\Urania` con
  `Urania.exe`. Per l'installatore si apre `dist\Urania.iss` con
  [Inno Setup](https://jrsoftware.org/isinfo.php) e si sceglie
  *Build > Compile*: si ottiene `Installa Urania.exe`.
- macOS: `bash tools/build_mac.sh` crea `dist/Urania.app` e `dist/Urania.dmg`.

I pacchetti non sono firmati: al primo avvio Windows mostra l'avviso SmartScreen
(*Ulteriori informazioni > Esegui comunque*) e macOS chiede clic destro > *Apri*.

Gli archivi dell'utente restano fuori dalla cartella del programma: in
`%APPDATA%\Urania` su Windows e in `~/Library/Application Support/Urania` su
macOS.

## Licenza

Il codice di Urania è rilasciato con licenza **MIT** (file `LICENSE`).

I programmi pronti all'uso (installatore per Windows e dmg per Mac) contengono
anche librerie di altri autori. Per via di Swiss Ephemeris, nel loro insieme
sono distribuiti secondo la **GNU AGPL-3.0**: chi li ridistribuisce deve
rendere disponibile anche il codice sorgente, cioè questa repo.

| Componente | Licenza |
|---|---|
| Swiss Ephemeris (libreria `pysweph`, file `seas_*.se1`) | AGPL-3.0 |
| Qt / PySide6 | LGPL-3.0 |
| Python | PSF |
| tzdata (fusi orari IANA) | Apache-2.0 |
| Località: [GeoNames](https://www.geonames.org) | CC BY 4.0 |
| Orbite di Eris e Rumina: JPL Horizons | pubblico dominio |
| PyInstaller (solo l'avviatore) | GPL-2.0 con eccezione per i programmi confezionati |

I testi completi sono in `urania/data/licenze`; nel programma installato si
aprono dal pulsante *Licenze* della finestra *Informazioni*.

## Note

- I calcoli astronomici usano Swiss Ephemeris (libreria `pysweph`) con le
  effemeridi analitiche di Moshier: nessun file dati esterno.
- I file `urania/data/ephe/seas_*.se1` (asteroidi e Chirone) vengono dal
  repository ufficiale di Swiss Ephemeris.
- L'archivio località `urania/data/geo.db` è ricavato da GeoNames
  (<https://www.geonames.org>, licenza CC BY 4.0). Si rigenera con
  `python tools/build_geo.py <cartella sorgenti> urania/data/geo.db`
  (le istruzioni sono in testa allo script).
- Fuso e ora legale vengono dal database IANA, che per l'Italia usa una sola
  regola nazionale: per le nascite del 1943-45, quando l'ora legale differiva
  tra Nord e Sud, conviene controllare lo scostamento a mano.
- Parte di Fortuna: formula ASC + Luna − Sole, uguale di giorno e di notte.
- **Confronto con i programmi più vecchi.** Sole, Luna e pianeti possono
  differire di qualche primo d'arco dalle stampe di programmi meno recenti, che
  usavano effemeridi meno precise: è normale. Due punti seguono di proposito le
  formule tradizionali:
  - *Nodo medio*: nodo medio delle effemeridi più l'equazione annua
    (−0,15° sen M, M = anomalia media del Sole), fino a 9' di differenza
    rispetto al nodo medio semplice;
  - *Luna Nera*: apogeo lunare medio contato lungo l'orbita della Luna, non
    proiettato sull'eclittica (fino a 7' di differenza).
- I primi sono arrotondati; un punto a 29°59'40" resta a 29°59' del suo segno.
- I nomi degli aspetti minori associati alle orbite del set A (decile,
  novile, settile…) sono una ricostruzione.
- Urania è un progetto indipendente: non è collegato a Explorer IV né ai suoi
  autori, e ne legge soltanto gli archivi.
