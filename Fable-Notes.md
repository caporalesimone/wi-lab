# Fable Notes - lavoro aperto e piano dei rilasci di Wi-Lab

Solo ciò che serve per lavorare sui punti ancora aperti. Quello che è fatto è nel codice, nei test,
nel [CHANGELOG](CHANGELOG.md) e in [docs/](docs/): qui non si ripete.

<a id="cap-1"></a>
## 1. Come lavorare

### 1.1 Da dove ripartire (stato del 2026-11-29)

- Versione in corso: **4.0.0**, datata 2026-11-29 nel CHANGELOG, **PR verso `main` in apertura**.
  Branch `fix/reservation-lifecycle`, spinto su `origin`. Dopo il merge: tag `4.0.0`. La prossima è
  la **4.1.0**.
- **Decisione del 2026-11-28: la 4.1.0 non esiste più.** Né la 4.0.0 né la 4.1.0 erano mai state
  rilasciate: il progetto è tornato a 4.0.0 e il CHANGELOG ha una sola sezione 4.0.0 con il risultato
  finale (dove le due erano in conflitto vale la scelta più recente). Nella storia del repository
  restano commit che dicono "4.1.0": vanno ignorati. Tutti i rilasci del piano sono scalati di uno
  (la vecchia 4.2.0 è la 4.1.0, e così via). Il 2026-11-29 è stata inserita la 4.5.0 delle statistiche
  d'uso: il QoS è slittato alla 4.6.0. La 4.0.0 rompe la compatibilità
  con la 3.x ed è una versione di passaggio verso il refactoring della 5.0.0.
- **Obiettivo: chiudere in fretta la serie 4.** Il contratto delle API è congelato con la 4.0.0. La
  serie 4 ha ancora al massimo quattro rilasci di stabilizzazione (4.1 … 4.4), uno per le statistiche
  d'uso (4.5) e uno dedicato al QoS (4.6). Tutto ciò che cambia il comportamento visto dal client, o che è meno importante, è nella
  roadmap della serie 5. Il piano è il [capitolo 2](#cap-2).
- **Macchina:** Ubuntu Server 26.04.1, kernel 7.0.0-44, unica macchina, fa da server e da sviluppo.
  NetworkManager disinstallato, `wpa_supplicant` mascherato, `ens18` di systemd-networkd, radio
  `unmanaged`. Due antenne USB `mt7921u` più, dal 2026-11-29, la scheda interna `wls16`
  (`rtw89_8852be`, non USB): Wi-Lab ne gestisce tre. La unit systemd installata è quella del template
  (`KillMode=mixed`, reinstallata il 2026-11-28). Wi-Lab è escluso da needrestart.
- **Stato del codice (2026-11-29, 16:10):** tutto attivo (servizio riavviato alle 16:09).
  `requirements.lock` rigenerato il 2026-11-29 (uvicorn 0.55.0, `packaging` tolto dal runtime e
  dichiarato in `requirements-dev.txt` per il test del lock). Verifiche: 1255 unit verdi, `make lint` e
  `make type-check` puliti.
- **Prove del 2026-11-29** (ultimi 4 commit: `antenna_selection`, IP dell'API client, uptime,
  `reserved_seconds`; lock nuovo; servizio riavviato alle 16:09): E2E standard 71 passed, 10 skipped,
  0 failed in 10 minuti, nessun `ERROR` di Wi-Lab nel journal.
- **Prove del 2026-11-29 sera, su `d967b4e`** (stato unico `state`, `reservation_id` in
  `GET /antennas`; servizio riavviato prima di ogni gruppo; 1 h 28 min in tutto):
  - E2E completi con `WILAB_E2E_SLOW=1` e `WILAB_E2E_RESTART=1`: 75 passed, 6 skipped, 0 failed in
    25 minuti (5 USB esclusi di proposito, 1 lock xtables assente con nf_tables). 0 `ERROR` nel journal.
  - Long run di 60 minuti: 6 passed, 0 failed. Sequential 39 AP/0 errori, parallel 139/0, chaos 562
    azioni e 282 AP/0, hold 42 AP e 34 controlli/0, burst 394 AP con 12 kill tutti recuperati e 73
    cancel durante l'avvio/0, resources ok. 0 `ERROR` nel journal. È il primo long run dopo la
    correzione di `HostapdScanFailure`: nessun errore di scan.
  - Memoria (RSS) del servizio a fine run: 94 MB (H-12).
  - Non eseguiti: e2e USB.
- **Prove del 2026-11-28, sul codice di oggi** (servizio riavviato prima di ogni gruppo):
  - E2E standard: 65 passed, 11 skipped, 0 failed, nessun `ERROR` di Wi-Lab nel journal.
  - E2E completi con `WILAB_E2E_SLOW=1` e `WILAB_E2E_RESTART=1`: 68 passed, 8 skipped, 0 failed (5 USB
    esclusi di proposito, 1 lock xtables assente con nf_tables, 2 per budget del watchdog consumato
    nella stessa run: FS-24).
  - FS-13 (`KillMode=mixed`, due reti attive): lo stop ferma le reti in 2 s senza processi rimasti; il
    `kill -s KILL` riparte pulito, senza orfani né regole `wilab-`.
  - E2E completi, seconda run (con i 5 e2e nuovi e FS-24 corretto): 75 passed, 6 skipped, 0 failed
    (5 USB esclusi di proposito, 1 lock xtables assente con nf_tables).
  - Long run di 2 ore: 5 passed, 1 failed. Sequential 81 AP/0 errori, parallel 190/0, chaos 804 kill
    e 387 AP/0, hold 67/0, resources ok. Burst 549 AP, 1 errore: hostapd uscito per
    `Failed to request a scan of neighboring BSSes ret=-110` (5 GHz, canale 157, 80 MHz), non
    riconosciuto come guasto radio. Corretto: ora è `HostapdScanFailure`, guasto radio transitorio
    che il server ripete. Long run non ripetuto dopo la correzione.
  - Memoria (RSS) del servizio da 67 a 90 MB in 2 ore, sotto la soglia: da tenere d'occhio (H-12).
  - Non eseguiti: e2e USB (con e senza AP attivo).

Si lavora nell'ordine del capitolo 2: prima la chiusura della 4.0.0, poi un rilascio alla volta.

### 1.2 Regole

- **CHANGELOG** (regole adottate il 2026-11-27, ARCH-11 E): sezioni nell'ordine Breaking Changes,
  Features, Bug Fixes, Maintenance, CI/CD, Tests, poi il rimando alla documentazione delle API; frasi brevi
  scritte per chi usa o installa Wi-Lab; test elencati solo se dicono qualcosa di utile; il CHANGELOG
  mostra solo le differenze dall'ultima versione rilasciata: una riga, con l'ID tra parentesi, per ogni
  baco che quella versione aveva, nessuna per i difetti nati e corretti durante lo sviluppo; i dettagli delle API non vanno nel CHANGELOG ma in Swagger e in `docs/` (decisione del 2026-11-28); la data si aggiorna
  quando si modifica una versione già datata. Prima del rilascio aggiornare la tabella Statistics.
- **Serie 4 congelata (dalla 4.0.0):** una correzione non cambia endpoint, campi, codici, stati,
  validazione né requisiti di installazione. Se li cambia, va nella 5.0.0 (paragrafo 2.8). Due
  eccezioni: le aggiunte delle statistiche d'uso nella 4.5.0 (nessun campo esistente cambia) e le
  rotte del QoS, sperimentali, che la 4.6.0 può rivedere.
- **Un rilascio della serie 4 è piccolo:** contiene solo i punti della sua tabella nel capitolo 2. Un
  punto nuovo va nel primo rilascio non ancora chiuso, oppure nella serie 5 se non è urgente.
- **Una scheda chiusa si toglie da qui** (capitolo 2, capitolo 3 e la sua riga nel capitolo 4): resta
  nel CHANGELOG e nel codice. Una scheda fatta in parte ha un riquadro **Stato** che dice solo cosa manca.
- **Verifiche a ogni correzione:** `make test-local-quick`, `make lint` (zero errori: le regole sono
  in `pyproject.toml`), `make type-check`.
- **E2E solo dopo conferma** e su un sistema libero (nessuna attività nel journal del servizio).
  Il servizio gira da questa cartella: una modifica è attiva solo dopo `systemctl restart wi-lab`.
  Il budget del watchdog (`watchdog:` in `config.yaml`; su questa macchina 5 ripristini AP e 3
  riavvii DHCP all'ora per `mt7921u`) si azzera al riavvio: i test che lo usano si saltano da soli se
  è finito. Flag: `WILAB_E2E_SLOW`, `WILAB_E2E_RESTART`, `WILAB_E2E_USB`
  ([docs/e2e-testing.md](docs/e2e-testing.md)).
- **Distacco USB simulato:** con un AP attivo può bloccare la VM per circa 60 s e staccare la USB
  dalla VM (23/11); serve poi un ricollegamento fisico.
- **sudo:** password in `~/.wilabsudo` (0600), mai stampata: `sudo -k -S -p '' ... < ~/.wilabsudo`.
- `copilot.md` resta fuori dai commit.
- **Documenti in ASD-STE100** (inglese tecnico semplificato), regole in [CLAUDE.md](CLAUDE.md); questo
  file resta in italiano.

### 1.3 Decisioni

Prese (non vanno ridiscusse):

- **Nessun riavvio senza la volontà dell'utente (2026-11-27).** L'installer esclude Wi-Lab da
  needrestart (`/etc/needrestart/conf.d/wilab.conf`, stadio `06-needrestart.sh`): un aggiornamento
  automatico (libexpat1 il 2026-11-27) aveva riavviato il servizio e tolto ogni rete. Il servizio lo
  dice da sé: `restart_required` in `GET /status` (librerie sostituite in `/proc/self/maps`,
  `/run/reboot-required`, `/run/reboot-needed`, kernel più nuovo in `/lib/modules`), barra rossa nella
  pagina web, controllo `updates` in `/monitoring`. Non rende mai lo stato `degraded`.
- **Ubuntu Server 25.04 o più recente è un requisito** (README, controllato dall'installer), provato su
  26.04.1 LTS. Il controllo dei riavvii resta portabile (openSUSE, Arch), ma il supporto è Ubuntu.
- **Budget del watchdog in `config.yaml` (2026-11-27):** sezione `watchdog:` obbligatoria, prima di
  `antennas`, con `ap_restores` e `dhcp_restarts` (`limit`, `window_minutes`); `drivers` opzionale, con
  valori per driver del kernel (non per antenna). Finestra scorrevole: il conteggio si libera da sé.
  Nell'esempio `drivers` è commentato.
- **`health` in `GET /antennas/{interface}` (2026-11-27):** budget usati e limite del driver, quando si
  libera il prossimo, quarantene e ultimo reset USB, dall'avvio del servizio. Non in `GET /antennas`.
- **Piano dei rilasci (2026-11-28):** al massimo quattro rilasci di stabilizzazione nella serie 4
  (4.1 … 4.4), più la 4.5 delle statistiche d'uso e la 4.6 dedicata al QoS; i cambi di comportamento e i lavori meno urgenti nella
  serie 5, che è una roadmap ([capitolo 2](#cap-2)).
- **Frontend:** rifatto nella 5.0.0, ancora da pensare. Le idee raccolte finora sono in
  [TODOs/frontend/](TODOs/frontend/) (container, nuova applicazione, account; ciò che era REV-15 è in
  [missing-functions.md](TODOs/frontend/missing-functions.md)). Nella serie 4 il frontend non si tocca.
- **HAP-5 non confermata (2026-11-27):** su 4.378 avvii nel journal del 26-27/11, quelli in parallelo con
  l'altra antenna falliscono come quelli isolati (±1 s: 5,0 % contro 7,1 %; ±3 s: 6,5 % contro 5,8 %).
  Gli avvii non si serializzano. Il 6 % di primi tentativi falliti sono i segfault di hostapd 2.11
  ([TODOs/reliability/hostapd-segfault-fix.md](TODOs/reliability/hostapd-segfault-fix.md)), recuperati dal retry.
- **WD-7, trasmissione reale (2026-11-27):** con `mt7921u` i beacon partono dal firmware e
  `tx_packets` non li conta (3 pacchetti in 10 s con l'AP attivo), `survey dump` è vuoto in modalità AP.
  Il controllo serve per driver che contano i beacon (Realtek): va in
  [TODOs/reliability/beacon-check.md](TODOs/reliability/beacon-check.md), con un'opzione per driver.
- **`reservation_id` in `GET /antennas` (2026-11-29):** ogni antenna prenotata mostra il suo
  `reservation_id` a ogni API client con il token. Annulla SEC-2, accettato per la 4.0.0. L'interfaccia
  web mostra la card di un'antenna prenotata da altri come la propria, ma grigia, senza password, senza
  bottoni né comandi. Nella 5.0.0 va rivalutato: SEC-3 (paragrafo 2.8). La sezione `access_point` in
  `GET /antennas/{interface}`, aggiunta e tolta lo stesso giorno, non serve più.
- **`state` unico delle antenne (2026-11-29):** in `GET /antennas` e `GET /antennas/{interface}` un
  solo campo `state` sostituisce `access_point_active`, `recovery_state` e `runtime_state`. Valori in
  ordine di precedenza: `unavailable`, `recovering`, `cleaning_up` (nuovo: pulizia fallita, prima
  visibile solo in `degraded_reasons`), `stop_failed`, `starting`, `start_failed`, `restoring_ap`,
  `restoring_dhcp`, `dhcp_failed`, `restore_failed`, `active`, `reserved`, `free`. `free` coincide con
  `free_antennas`. Reservation e quarantena si leggono insieme (`state_snapshot`). `GET /access-point`
  resta con `active` e un suo `state` (stessi nomi): `runtime_state` è stato rinominato `state`, e
  al posto di `null` dice `active` (AP su, niente in corso) o `reserved` (nessun AP). Il polling del
  create finisce quando `state` non è più `starting`. `error` (sempre presente, oggetto solo con
  `start_failed`) ha ora un esempio e una spiegazione nello Swagger. La card della web UI mostra lo stato.
- **Tipi stretti; TX power non stabile nella 4.0.0:** come nel CHANGELOG (capitolo "API documentation").
- **QoS (2026-11-28):** sperimentale fino alla 4.6.0, che lo rende rilasciabile così com'è; il refactor
  completo è nella serie 5 (paragrafi 2.7 e 2.9). Tutto ciò che lo riguarda, difetti aperti compresi,
  è in [TODOs/testing/qos-v2.md](TODOs/testing/qos-v2.md): qui non si annota nulla del QoS.
- **TX power (2026-11-28):** gli endpoint `.../txpower` sono stati tolti. L'MT7921U in modalità AP ignora
  il livello (sempre circa 18 dBm), `iw` riporta sempre 3 dBm, e cambiarlo su un AP attivo ha staccato
  l'adattatore e bloccato la VM. Resta `radio.tx_power_level` nel create, dichiarato non stabile.
- **Configurazione:** tutti i campi obbligatori tranne `hostapd_debug_dir` e `antennas`;
  `protected_commands_password` e `cors_origins` obbligatori ma possono essere `null`.
- **STAB-7:** lockfile con pip; uv eventualmente nella serie 5.
- **API-7 (2026-11-28):** `PUT /access-point/{reservation_id}/internet` con `{"enabled": ...}` al posto di
  `internet/enable` e `internet/disable`, già nella 4.0.0 (prima del congelamento).
- **Estendere una reservation:** nella serie 5 ([TODOs/reservations/extend.md](TODOs/reservations/extend.md)).

Gravità: **Critica** sicurezza o perdita del servizio · **Alta** una rete o un adattatore resta rotto
senza che il client lo sappia · **Media** comportamento sbagliato in un caso realistico · **Bassa**
rumore o casi insoliti. Confidenza: **Confermato** dal codice · **Probabile** codice più comportamento
noto di uno strumento esterno · **Ipotesi** da provare sulla macchina prima di agire.

---

<a id="cap-2"></a>
## 2. Piano dei rilasci

| Rilascio | Tema | Cambia il contratto? |
|---|---|---|
| [4.0.0](#rel-400) | Chiusura: congelamento delle API (in corso) | Sì, è il congelamento |
| 4.0.1 | Patch: header `Idempotency-Key` obbligatorio in `POST /reservations` (API-11) | Sì: campo obbligatorio nuovo, codice `1014` |
| [4.1.0](#rel-410) | Watchdog e arresto del servizio | No |
| [4.2.0](#rel-420) | Firewall e host verificati | No |
| [4.3.0](#rel-430) | Journal, diagnostica e strumenti | No |
| [4.4.0](#rel-440) | Prova di accettazione | No |
| [4.5.0](#rel-450) | Statistiche d'uso degli access point | Solo aggiunte (campi ed endpoint di statistica) |
| [4.6.0](#rel-460) | QoS reso rilasciabile | Solo le rotte del QoS |
| [5.0.0](#rel-500) | Cambi di comportamento e nuova interfaccia web | Sì |
| [5.x.0](#rel-5x0) | Refactor completo del QoS | Sì (QoS) |

La serie 4 ha **al massimo** i rilasci 4.1 … 4.4, la 4.5 delle statistiche d'uso e la 4.6 del QoS: se un rilascio resta vuoto si salta, non
se ne aggiungono altri. La serie 5 è una roadmap: l'ordine e il contenuto si decidono quando la serie 4
è chiusa.

<a id="rel-400"></a>
### 2.1 4.0.0 - Chiusura (in corso)

Il lavoro è fatto; manca solo ciò che serve per rilasciare.

| Ordine | Cosa fare |
|:---:|---|
| 1 | ✅ E2E completi (standard, lunghi, riavvio) e long run di 2 ore: fatti il 2026-11-28 e ripetuti il 2026-11-29 su `d967b4e` (E2E completi e long run di 60 minuti, 0 failed; paragrafo 1.1). Resta a scelta: e2e USB. |
| 2 | Rilettura dello Swagger (`/docs`) nel browser. |
| 3 | ✅ Tabella Statistics del CHANGELOG, data del rilascio (2026-11-29), `requirements.lock`: fatti il 2026-11-29. |
| 4 | PR verso `main`, merge, tag `4.0.0`. |

**Massimi di retry consigliati al client** (`docs/ap-creation-procedure.md` §3.1 e §3.4: 30 ripetizioni
per `1006`, 12 per `503 / 1012`, 60 per `1002`, 3 dopo una risposta persa; timeout HTTP di 30 s, 60 s
per stop e release): sono raccomandazioni, non limiti del server. Restano come sono, salvo indicazione
diversa di chi scrive il client; cambiarli non tocca il contratto.

### 2.1b 4.0.1 - Chiave di idempotenza della prenotazione (API-11)

Deciso dall'utente il 2026-11-30, come patch della 4.0.0 e con la chiave **obbligatoria**, pur
essendo un cambio del contratto congelato. La chiave è nell'header `Idempotency-Key` (standard di
fatto, bozza IETF), non nel body: spostata prima del rilascio, con i nostri codici di errore. Se la risposta di `POST /reservations` si perde, il client
ripete lo stesso body con la stessa chiave e riceve la stessa prenotazione: nessuna antenna resta
occupata da un ID che nessuno conosce. Stessa chiave con body diverso, o con prenotazione finita:
`409 / 1014` con `ended_reason`. Richiesta concorrente con la stessa chiave: attende la prima fino a
10 s, poi `503 / 1006`. La chiave vive quanto la prenotazione più `ENDED_TTL` (1 h), solo in memoria.
Corretti anche i testi che dicevano che `reservation_id` non è più leggibile (`GET /antennas` lo mostra).
Da fare: E2E `test_the_same_idempotency_key_never_reserves_two_antennas`,
merge di `main` in `features/4.1.0` (conflitti attesi: snapshot del contratto, guida, `api.md` da aggiornare).

<a id="rel-410"></a>
### 2.2 4.1.0 - Watchdog e arresto del servizio

Ciò che può lasciare una rete rotta o lenta a ripartire quando il driver o hostapd si bloccano.

| Id | Gravità | Cosa fare |
|---|---|---|
| [FS-17](#fs-17) | Media | Il watchdog non deve restare senza lock mentre i `GET` aspettano un `iw` bloccato. Prima riprodurlo. |
| [FS-20](#fs-20) | Bassa | Un ripristino su canale DFS non deve dare `loop_stalled`. |
| [FS-18](#fs-18) | Bassa | Togliere l'attesa fino a 2 s a ogni stop di un AP. |
| Prove | — | Sulla macchina, per le correzioni della 4.0.0 mai viste dal vivo: FS-1 e FS-2 (lock xtables), STAB-8, STAB-5 (paragrafo 4.2). |

<a id="rel-420"></a>
### 2.3 4.2.0 - Firewall e host verificati

Le garanzie del firewall viste funzionare con un client vero, e i casi limite dell'host.

| Id | Gravità | Cosa fare |
|---|---|---|
| [NET-14](#net-14) | Media | Provare con un client vero le tre garanzie del firewall; aggiungere all'e2e del riavvio sporco il controllo delle regole iptables. |
| [FS-23](#fs-23) | Bassa | Riprodurre e chiudere i casi non confermati: regole di blocco dopo una pulizia d'avvio fallita, host senza IPv6, link simbolici in `/tmp`, comandi del precheck. |
| Prove | — | "Telefono" e H-06 (paragrafi 4.1 e 4.2). |

<a id="rel-430"></a>
### 2.4 4.3.0 - Journal, diagnostica e strumenti

Ciò che serve a chi deve capire un guasto.

| Id | Gravità | Cosa fare |
|---|---|---|
| [FS-21](#fs-21) | Bassa | Priorità del journal su ogni riga di un traceback (`journalctl -p err` deve mostrarli). |
| [FS-24](#fs-24) | Bassa | Strumenti rimasti indietro: `diagnose-ap.py`, `issue_txpower_diagnosis.sh`, budget fisso negli e2e, helper e marker non usati, `lint-fix`, `update_version.sh`. |
| [ARCH-11](#arch-11) D2 | Bassa | Ogni morte per segnale di hostapd (non solo SIGSEGV) come guasto radio, con il nome del segnale e il suggerimento sul driver (`make reload-drivers`). Dettaglio in ARCH-11. |
| [NM-1](#nm-1) | Bassa | Prova dei rami dell'installer che disattivano NetworkManager (serve una VM). |
| Prove | — | ARCH-11 D1 (`make reload-drivers`), BUG-5, WD-5 (paragrafo 4.2). |

<a id="rel-440"></a>
### 2.5 4.4.0 - Prova di accettazione

L'ultimo rilascio di stabilizzazione: dopo, la serie 4 riceve solo la 4.5.0 (statistiche d'uso) e la 4.6.0 (QoS).

| Id | Gravità | Cosa fare |
|---|---|---|
| H-12 | — | **Prova di accettazione della serie 4:** una rete attiva per 7 giorni con un client che ogni minuto si collega, ottiene un indirizzo e raggiunge Internet (paragrafo 4.1). |

<a id="rel-450"></a>
### 2.6 4.5.0 - Statistiche d'uso degli access point

Rilascio dedicato alle statistiche d'uso (proposta del 2026-11-29). `reserved_seconds` (4.0.0) conta
il tempo delle prenotazioni; questo rilascio conta il **tempo d'uso effettivo**: il tempo in cui un
access point trasmette sull'antenna. Si può prenotare senza creare reti, quindi i due valori
differiscono.

| Id | Gravità | Cosa fare |
|---|---|---|
| USAGE-1 | — | Tempo d'uso, numero di access point e start falliti per antenna, divisi per tipologia di rete: banda (2.4 / 5 GHz), larghezza, generazione Wi-Fi (4, 5, 6), cifratura (WPA2, WPA3…), Internet, captive portal e le altre combinazioni (scelta **TBD**). Dettagli, dimensioni e decisioni aperte in [TODOs/observability/access-point-usage.md](TODOs/observability/access-point-usage.md). |

Decisioni da prendere prima di iniziare: se i valori sopravvivono a un riavvio (file su disco) o no;
quali combinazioni mostrare in API e UI; se la riparazione del watchdog e il controllo radar contano
come tempo d'uso. Il contratto cambia **solo per aggiunte** (un campo `used_seconds` e
`GET /antennas/{interface}/usage`): nessun campo della 4.0.0 cambia.

<a id="rel-460"></a>
### 2.7 4.6.0 - QoS reso rilasciabile

Rilascio dedicato al QoS. **Non è il QoS v2:** è una patch che rende il QoS di oggi rilasciabile e
utilizzabile così com'è, togliendogli l'etichetta di sperimentale. Contiene tutte le correzioni dei
difetti noti e, con ogni probabilità, una revisione delle sue rotte API (l'unico cambio di contratto
ammesso nella serie 4, perché il QoS è dichiarato non stabile). Il contenuto si definisce quando ci si
arriva, a partire da [TODOs/testing/qos-v2.md](TODOs/testing/qos-v2.md).

<a id="rel-500"></a>
### 2.8 5.0.0 - Cambi di comportamento e nuova interfaccia web (roadmap)

Qui va tutto ciò che cambia quello che un client vede, e ciò che nella serie 4 non è urgente.

| Id | Cosa fare | Perché non nella serie 4 |
|---|---|---|
| CI | **Attività propedeutica, da ridefinire.** `ci.yml` è stato tolto il 2026-11-28 (commentato, GitHub avviava comunque una run; usava Python 3.12, il server usa 3.14): il vecchio workflow è l'esempio in [TODOs/infrastructure/ci-cd/ci.md](TODOs/infrastructure/ci-cd/ci.md). Da rifare: la CI e i rilasci (`.github/workflows/`) prima del resto della serie 5. Le proposte raccolte finora sono il blocco B e C2 di [ARCH-11](#arch-11) (riepilogo della run, pulizia delle run delle PR, documentazione API nei rilasci con `swagger.html` autonomo, spec e immagine del frontend); vanno riviste, non prese come sono. | Nella serie 4 la CI resta com'è. |
| Pydantic | **Estendere l'uso di pydantic.** Le risposte costruite come `dict` (oggetto antenna, `checks`, `degraded_reasons`, envelope degli errori) diventano modelli pydantic; lo stato interno resta in `@dataclass`. Dettagli in [TODOs/infrastructure/pydantic-models.md](TODOs/infrastructure/pydantic-models.md). | Refactor interno, nessuna urgenza; da fare con il contratto invariato. |
| SEC-3 | **`reservation_id` pubblico (decisione del 2026-11-29).** Dalla 4.0.0 `GET /antennas` mostra il `reservation_id` di ogni antenna prenotata a chiunque abbia il token: chiunque può leggere, cambiare o fermare l'AP di un altro client (annulla SEC-2). Serve all'interfaccia web per mostrare in sola lettura le antenne prenotate da altri. Nella 5.0.0 valutare come comportarsi: per esempio un ID pubblico in sola lettura distinto da un segreto per i comandi, oppure account e ruoli ([TODOs/frontend/accounts.md](TODOs/frontend/accounts.md)). | Cambia il contratto. Per ora va bene così. |
| UI-POLL | **Polling N+1 o eventi (2026-11-29).** Oggi la web UI legge `GET /status` e `GET /antennas` ogni 10 s, poi `GET /access-point/{reservation_id}` ogni 5 s per ogni antenna prenotata, sue e di altri (`reservation_id` pubblico, SEC-3): N+1 chiamate, ognuna legge `iw` e i lease e può rispondere `503 / 1006`. Con 2-3 antenne il costo è trascurabile (ciclo del 2026-11-29: nessun `503`). La nuova interfaccia della 5.0.0 deve scegliere fra tenere il polling N+1 e passare agli eventi ([TODOs/events/event-stream.md](TODOs/events/event-stream.md)). Scartata: mettere i dati dell'access point in `GET /antennas` (ripete `GET /access-point`; sezione `access_point` aggiunta e tolta il 2026-11-29). | Dipende dal disegno della nuova interfaccia. |
| UI | **Refactor dell'interfaccia web.** Ancora da pensare; le idee raccolte sono in [TODOs/frontend/](TODOs/frontend/). | Lavoro grande, da progettare. |
| [FS-22](#fs-22) | `POST /reservations` risponde `201` invece di `200`. | Cambia un codice di stato. |
| [FS-19](#fs-19) | Un timeout di un comando sulla radio è un guasto radio (retry del server, quarantena), non `start_failed`. | Cambia l'esito che il client legge per lo stesso guasto. |
| [HAP-6](#hap-6) | Non inviare più il comando TX power ai driver che lo ignorano; decidere il destino di `radio.tx_power_level`. | Tocca un campo del create. |
| [HAP-7](#hap-7) | Leggere gli eventi di hostapd dal socket di controllo invece che da `hostapd -d`. | Riscrittura senza un guasto dimostrato; prima l'esperimento H-07. |
| [ARCH-11](#arch-11) D3 | Capability delle antenne in `config.yaml` e `required_capabilities` nella reservation. | Cambia il corpo della reservation. |
| TODOs | Le funzioni nuove già proposte in [TODOs/](TODOs/) (estendere una reservation, eventi, multi-SSID, …). | Funzioni nuove, non stabilizzazione. |

<a id="rel-5x0"></a>
### 2.9 5.x.0 - Refactor completo del QoS (roadmap)

Un rilascio della serie 5, senza numero per ora, dedicato al refactor completo del QoS: motore, API,
catalogo e documentazione. La proposta è [TODOs/testing/qos-v2.md](TODOs/testing/qos-v2.md).

---

<a id="cap-3"></a>
## 3. Schede

Nell'ordine dei rilasci del capitolo 2; le schede della scansione del 2026-11-28 (FS) sono nel
[capitolo 6](#cap-6). Ogni scheda ha la stessa struttura: **Problema**, **Come si riproduce**,
**Come correggerlo**. I percorsi dei file sono relativi alla radice del repository.

<a id="net-14"></a>
### NET-14 (4.2.0) - Garanzie del firewall da provare con un client vero

**Gravità:** Media · **Confidenza:** Confermato (codice e test unit, 2026-11-27) · **File:**
[wilab/network/nat.py](wilab/network/nat.py), [wilab/network/captive.py](wilab/network/captive.py),
[wilab/network/host_guard.py](wilab/network/host_guard.py), [wilab/network/rules.py](wilab/network/rules.py),
[wilab/api/context.py](wilab/api/context.py) (`start`)

Era la riga D5 di ARCH-11 ("già presenti qui"). Sono tre garanzie per chi usa il laboratorio; il codice
le dà dalla 4.0.0, i test unit controllano le regole, ma nessun test le ha mai viste funzionare con un
client Wi-Fi.

| Garanzia | Come è fatta | Test che c'è | Cosa manca |
|---|---|---|---|
| **Pulizia all'avvio.** Un arresto sporco non lascia regole di Wi-Lab che cambiano la rete dell'host. | `AppContext.start`: `remove_stale_rules` (FORWARD e POSTROUTING, solo regole con commento `wilab-nat-`, `wilab-forward-`, `wilab-block-`, `wilab-isolation`, `wilab-protect-existing`), `remove_stale_captive_rules`, `remove_stale_guards` (anche IPv6), poi `cleanup_runtime`. Mai un flush di catene dell'host. | `test_nat.py`, `test_captive.py`, `test_host_guard.py` (solo regole di Wi-Lab, anche duplicate); e2e `test_e2e_unclean_restart.py` (`kill -9` del servizio: indirizzi, shaping e file di runtime). | L'e2e non controlla le regole iptables dopo il riavvio sporco. |
| **NAT solo dalla subnet della rete.** Un client di una rete non esce con l'indirizzo dell'host da un'altra interfaccia, e una regola di Docker non nasconde quella di Wi-Lab. | `MASQUERADE` con `-s <subnet> -o <upstream>`; FORWARD in uscita `-i <radio> -o <upstream>` e in entrata `RELATED,ESTABLISHED` verso la radio. | `test_nat.py::test_nat_rules_use_only_the_selected_network_subnet`; e2e `test_e2e_firewall.py::test_success_means_the_firewall_is_in_place`. | Nessuna. |
| **Internet disattivato taglia le connessioni aperte.** Un download in corso si ferma, non solo le connessioni nuove. | `block_internet` inserisce in cima a FORWARD (`-I FORWARD 1`): `REJECT --reject-with tcp-reset` per il TCP in uscita dalla radio, `REJECT` per il resto, `DROP` verso la radio. Stanno prima delle regole `ESTABLISHED` di Wi-Lab e di `wilab-protect-existing` (che è in coda). | `test_nat.py` (ordine e contenuto delle regole); e2e `test_e2e_network_check.py::test_disabled_internet_stays_disabled` (le regole restano). | **La prova con un client:** nessun test apre una connessione e la vede cadere. |

**Come si prova (sulla macchina, con un telefono o un portatile, conferma prima).** Rete con Internet
attivo; dal client un download lungo (`curl -o /dev/null https://.../file-grande`) e una sessione
`ssh` verso un host esterno. Poi `POST .../internet/disable`: entro 1 s il download si interrompe con
"connection reset" e la sessione `ssh` cade; `curl https://example.com` fallisce subito. `POST
.../internet/enable`: le connessioni nuove passano. Poi `systemctl kill --signal=SIGKILL wi-lab` con la
rete attiva: dopo il riavvio `iptables -S FORWARD`, `iptables -t nat -S POSTROUTING` e `ip6tables -S
INPUT` non hanno regole `wilab-` di reti che non esistono più.

**Come correggerlo.** Niente, se la prova passa. Se un client resta connesso dopo il disable,
cercare un'altra regola `ACCEPT ... ESTABLISHED` inserita in cima a FORWARD da un altro programma
(Docker, ufw) e documentare il caso in `docs/troubleshooting.md`.

---

<a id="arch-11"></a>
### ARCH-11 (4.3.0, 5.0.0) - Cosa portare dal branch delle capability (eliminato)

**Gravità:** Bassa · **Confidenza:** Confermato (letto sul branch prima della sua eliminazione) ·
**File:** radice del repository, `.github/workflows/`, `scripts/`

> **Stato (2026-11-28):** Fatti A1 (`CLAUDE.md`, con la regola ASD-STE100), A2, A3, A4, A5, C1
> (descrizioni dei gruppi e introduzione dello Swagger riscritte, senza foglio di stile), D1, E; D4 era
> già coperto; D5 è diventato [NET-14](#net-14). **Restano:** D2 nella 4.3.0; D3 nella 5.0.0; il blocco B e
> C2 sono l'attività CI della 5.0.0, da ridefinire. A6 è rifiutata.
>
> **2026-11-29:** i file di B e C2 (workflow, `ci_summary.py`, `cleanup_pr_runs.py`, il nuovo
> `export_api_docs.py` e i loro test) sono copiati, come esempi non attivi, in
> [TODOs/infrastructure/ci-cd/](TODOs/infrastructure/ci-cd/), con la tabella di cosa adattare in
> `ci.md`. Il branch è stato quindi eliminato senza perdere la CI.

Il branch delle capability non è mai stato unito: era nato prima di questo branch. **2026-11-29:**
tutto ciò che serve è stato salvato qui (CI in `TODOs/infrastructure/ci-cd/`, capability in
`TODOs/reservations/device-capabilities/`, D2 descritta sotto), poi il branch è stato eliminato, in
locale e su `origin`. I suoi commit non sono più raggiungibili.
Si sceglie cosa riportare, una voce alla volta; nessuna cambia il contratto delle API, tranne dove è
scritto.

**A. Regole del progetto e strumenti**

| # | Proposta | Stato | Note |
|---|---|---|---|
| A1 | `CLAUDE.md` con le regole del progetto. | ✅ 2026-11-28 | Regole ASD-STE100 per i documenti, terminologia fissa, regole del codice e delle API, verifiche, e2e solo con conferma, CHANGELOG. |
| A2 | Un solo `pyproject.toml` per pytest, ruff e mypy. | ✅ 2026-11-27 | Senza tabella `[project]`: la versione resta in `VERSION`. `pytest.ini` e `mypy.ini` tolti. |
| A3 | Regole di ruff fissate. | ✅ 2026-11-27 | `E4`, `E7`, `E9`, `F` più `G004` (log senza f-string, ARCH-10). Zero errori; `make lint` è in CI. |
| A4 | `update_version.sh` in `scripts/`, `run-tests.sh` tolto. | ✅ 2026-11-27 | Citazioni aggiornate (docs, istruzioni). |
| A5 | Report di copertura. | ✅ 2026-11-27 | Proposta "local": in `make test-local` e in CI, non in `make test-local-quick`. |
| A6 | Test indipendenti dal sistema operativo (anche Windows). | **No** | Il codice usa `/proc`, `/sys`, `/run` e comandi Linux; il servizio gira solo su Ubuntu. |

**B. CI e rilasci** (`.github/workflows/`): nella 5.0.0, attività propedeutica da ridefinire

Il vecchio `ci.yml` (tolto il 2026-11-28, ora esempio in `TODOs/infrastructure/ci-cd/ci.md`) aveva due job, su ogni pull request e su `main`:

- **backend** (Python 3.12, `requirements-dev.txt`, che include `requirements.lock`): validazione di
  `config.example.yaml`, `make lint`, `make type-check`, `make test-local` (con il report di copertura
  nel log), export della documentazione API (`scripts/export_api_docs.py`) caricata come artifact
  `wi-lab-api-docs-<sha>` (conservazione predefinita di GitHub, 90 giorni).
- **frontend** (Node 20): `npm ci` e `npm run build:prod`. Le spec (`make frontend-test`) non girano.

Non ci sono workflow di rilascio. L'altro branch aveva in più:

| # | Proposta | Cosa cambia qui | Costo e dipendenze | Stato |
|---|---|---|---|---|
| B1 | **Riepilogo della run** (`scripts/ci_summary.py`, 140 righe con i suoi test): test passati e falliti (da `--junitxml`) e copertura in Markdown nella pagina della run (`$GITHUB_STEP_SUMMARY`), invece di cercarli nel log. | Job backend: `pytest --junitxml=junit.xml`, poi `ci_summary.py junit` e `coverage report --format=markdown`; job frontend: lo stesso per le spec. | Piccolo. Lo script va portato con i suoi test; per il frontend serve prima che le spec producano un file di risultati (oggi Node `--test` stampa TAP: `--test-reporter=junit`). | 5.0.0 (CI) |
| B2 | **Pulizia delle run delle pull request** (`scripts/cleanup_pr_runs.py`): a ogni run di una PR tiene le 3 più recenti di quella PR e cancella le altre con i loro artifact. Mai le run di `main`, dei rilasci e manuali; niente cron. | Nuovo job `cleanup-runs` dopo gli altri, solo su `pull_request` dello stesso repository, con `permissions: actions: write`. | Piccolo. Serve solo se le PR accumulano molte run (spazio degli artifact). | 5.0.0 (CI) |
| B3 | **Documentazione API nei rilasci** (`release-docs.yml`): alla pubblicazione di una release GitHub allega `wi-lab-api-docs-<versione>.zip` (`openapi.json`, `swagger.html`, `redoc.html` che si aprono senza server); manuale con `workflow_dispatch`. Nella CI l'artifact prende il nome dalla versione e dura 90 giorni. | Nuovo workflow con `permissions: contents: write`; nella CI cambia solo il nome dell'artifact. | Piccolo; ha senso dal primo rilascio fatto con GitHub Releases (la 4.0.0). Va con C2 se il `swagger.html` deve essere autonomo. | 5.0.0 (CI) |
| B4 | **Frontend in CI**: spec e build del container. | Job frontend: `make frontend-test` (oggi solo build). Con il nuovo frontend ([TODOs/frontend/docker-container.md](TODOs/frontend/docker-container.md)): build dell'immagine su ogni PR, pubblicazione su `ghcr.io` ai tag. | Le spec subito (minuti di Docker in più). L'immagine dipende dal container del nuovo frontend: il TODO lo prevede già. | 5.0.0 (CI) |

**C. Documentazione delle API**

| # | Proposta | Stato |
|---|---|---|
| C1 | `OPENAPI_TAGS` con una descrizione per gruppo e `System` primo. | ✅ 2026-11-28 (senza `docs_style.py`: non serve) |
| C2 | `swagger.html` esportato autonomo, con i riferimenti allo schema già risolti. | 5.0.0 (CI) |

**D. Correzioni e funzioni dell'altro branch**

| # | Proposta | Stato |
|---|---|---|
| D1 | `make reload-drivers` e `scripts/reload-drivers.sh`. | ✅ 2026-11-27, adattato: le antenne sono quelle della discovery, mai il driver dell'interfaccia di rete dell'host, rifiutato a servizio attivo (codice 3). Non provato sulla macchina (serve fermare il servizio). |
| D2 | Un hostapd ucciso da un segnale riportato come crash con un suggerimento sul driver. | 4.3.0. Proposta completa sotto la tabella. |
| D3 | Capability in `config.yaml` e `required_capabilities` nella reservation. | 5.0.0: cambio di API; oggi le antenne si scelgono con `GET /antennas/{interface}`. Progetto completo, proposta su `kind` e test del branch salvati come documentazione in [TODOs/reservations/device-capabilities/](TODOs/reservations/device-capabilities/) (2026-11-29). **Barriera (2026-11-29):** l'utente non è sicuro che sia una buona scelta e l'idea è già fallita una volta: non implementarla senza una discussione approfondita prima (riquadro STOP nel README della cartella). |
| D4 | Avviso "TX power non garantito". | Già coperto: TX power dichiarato non stabile. |

**D2 in dettaglio (proposta del 2026-11-29, per la 4.3.0).** Sull'altro branch un commit aggiungeva
`CommandError.killed_by_signal` (nome del segnale da un `returncode` negativo con
`signal.Signals(-code).name`) e, in `HostapdManager.start`, un messaggio "hostapd crashed (SIGSEGV)
while starting on <if>. This is usually a driver or firmware fault of the adapter: check 'dmesg |
tail', then reload the driver or unplug and replug the adapter". Il codice non si copia: lì hostapd
partiva con `execute_command`, qui è un `ForegroundProcess` e il controllo è
`HostapdManager._check_process` (`wilab/wifi/hostapd.py`). Qui c'è già di più: `HostapdSegfault` è un
guasto radio (ripetizioni, poi quarantena e reset USB) e `docs/troubleshooting.md` Issue 7 spiega
causa, core dump e `make reload-drivers`.

**Il buco che resta:** `_check_process` riconosce solo `-SIGSEGV`. Un hostapd morto per SIGABRT
(`assert` interno), SIGBUS o SIGILL esce con `-6`, `-7`, `-4` e finisce nel ramo generico
`HostapdError("hostapd exited with code -6")`: trattato come errore di configurazione, quindi
`start_failed` con `stage: hostapd`, nessuna ripetizione, nessuna quarantena, messaggio muto. Lo
stesso numero grezzo appare nel watchdog per un AP attivo ("exited with code -11 on an active
network", `hostapd.py` intorno alla riga 744).

| # | Cambio | Effetto |
|---|---|---|
| a | In `_check_process` ogni codice negativo (morte per segnale) diventa `HostapdCrash(HostapdRadioFailure)`; `HostapdSegfault` ne diventa un caso particolare. Esclusi i segnali mandati da Wi-Lab (stop, annullamento: già `HostapdCancelled`). | SIGABRT, SIGBUS, SIGILL ripetuti e poi quarantena, come SIGSEGV. |
| b | Il messaggio nomina il segnale (`signal.Signals(-code).name`) e suggerisce: driver o firmware, `dmesg`, `make reload-drivers`. | Journal e `restarts.last_reason` leggibili; niente più "code -11". |
| c | Stesso nome del segnale nel messaggio del watchdog per un AP attivo. | Diagnosi uguale fra start e riparazione. |
| d | Test unit: SIGSEGV, SIGABRT, e SIGKILL di un annullamento (che non deve diventare guasto radio). | — |

Circa un'ora. (a) cambia il comportamento visto dal client in un caso raro (`start_failed` →
ripetizioni e poi `404 reservation_invalidated`) ma non endpoint, campi o codici: rispetta il
congelamento della serie 4. Il commit originale non serve più: tutto ciò che conta è qui.

**E. Regole sul CHANGELOG:** ✅ adottate il 2026-11-27 (paragrafo 1.2) e applicate a tutto il file.
L'altro branch usa CRLF; qui `.gitattributes` impone LF: si tiene LF.

---

<a id="hap-7"></a>
### HAP-7 (5.0.0) - Ipotesi: `hostapd -d` per tutta la vita dell'AP

**Gravità:** Bassa · **Confidenza:** Ipotesi · **File:** [wilab/wifi/hostapd.py:247](wilab/wifi/hostapd.py#L247)

**Problema.** L'output di debug serve solo a classificare gli eventi di avvio. Dopo, costa un risveglio
del thread lettore per ogni riga, per tutta la vita dell'AP, e modifica leggermente i tempi di hostapd.
Su un driver fragile ogni differenza di temporizzazione è un sospetto in più.

**Come si riproduce (esperimento).** Confrontare su 24 ore la stabilità di un AP avviato con `-d` e di
uno avviato senza, con lo stesso traffico.

**Come correggerlo.** Le stesse informazioni arrivano dal socket di controllo senza output di debug:
`hostapd_cli -p <dir> -i <if> -a <script>` oppure una connessione diretta al socket con il comando
`ATTACH` consegnano `AP-ENABLED`, `AP-DISABLED`, `AP-STA-CONNECTED`. È una riscrittura del modo in cui
si leggono gli eventi: da fare solo se l'esperimento mostra una differenza. Fino ad allora `-d` resta
utile, soprattutto con HAP-8.

---

<a id="hap-6"></a>
### HAP-6 (5.0.0) - Ipotesi: il TX power viene cambiato subito dopo l'avvio

**Gravità:** Media · **Confidenza:** Ipotesi · **File:** [wilab/wifi/txpower.py](wilab/wifi/txpower.py), [wilab/wifi/startup.py](wilab/wifi/startup.py)

**Problema.** `iw dev <if> set txpower fixed` viene eseguito subito dopo la readiness, a ogni avvio. Il
progetto documenta che l'MT7921U ignora il livello in modalità AP (misurato il 2026-11-28). Un comando che si
sa non funzionare, inviato a un driver che si sa fragile, a ogni avvio, è un rischio senza beneficio
quando il livello è 4 (il massimo, ed è il valore che il frontend manda di default).

**Come si riproduce (esperimento).** Confrontare la frequenza di guasti del watchdog e di
`Message ... timeout` in `journalctl -k` su 24 ore con il comando attivo e con il comando disattivato
per il livello 4.

**Come correggerlo.** Non inviare il comando quando il livello è 4 (il valore predefinito del driver),
oppure non inviarlo affatto sui driver che lo ignorano (un'opzione per driver, come i budget del
watchdog). Il codice è in `TxPowerControl` (`wilab/wifi/txpower.py`).

Attenzione: se una rete precedente sullo stesso adattatore aveva abbassato la potenza, il valore può
restare. `reset_interface` (STAB-4) dovrebbe quindi includere `iw dev <if> set txpower auto`, da
eseguire a interfaccia ferma, cioè nel momento meno delicato.

---

<a id="cap-4"></a>
## 4. Prove da fare

I test automatici dei punti chiusi sono tutti scritti (unit in `tests/unit-tests/`, e2e in
`tests/e2e-tests/`, long run in `tests/long-run/`). Restano le prove che chiedono la macchina, una
persona o una VM di prova.

### 4.1 Prove su hardware (manuali, da raccogliere in `diagnostics/`)

Da eseguire una volta per confermare i punti "Ipotesi", poi a ogni cambio di kernel, driver o adattatore.

| Id | Prova | Conferma | Rilascio |
|---|---|---|---|
| H-06 | `kill -9` del servizio con reti attive; verificare file, indirizzi, subnet e regole dopo il riavvio. | NET-9, NET-14 | 4.2.0 |
| H-11 | `systemd-tmpfiles --cat-config` e rete attiva oltre il limite di età. | STAB-2 | 4.2.0 |
| H-12 | Rete attiva per 7 giorni con un client che ogni minuto si collega, ottiene un indirizzo, raggiunge Internet e registra l'esito. | obiettivo generale | 4.4.0 |
| H-05 | 24 ore con e senza comando TX power; contare i timeout del firmware nel log del kernel. | HAP-6 | 5.0.0 |
| H-07 | 24 ore con e senza `hostapd -d` sullo stesso traffico; confrontare `restarts.ap`. | HAP-7 | 5.0.0 |

H-12 è la prova di accettazione della serie 4: nessuna correzione vale se una rete non resta su per
una settimana.

### 4.2 Prove sulla macchina: root o intervento fisico (con conferma, sistema libero)

Le eseguo io con `sudo`; telefono e ricollegamento fisico di un'antenna richiedono una persona vicino
alla macchina. Il distacco simulato con un AP attivo può bloccare la VM (23/11).

| ID | Intervento | Esito atteso | Rilascio |
|---|---|---|---|
| FS-1, FS-2 | Con una rete attiva tenere il lock xtables (`flock /run/xtables.lock sleep 20`) e chiamare `internet/disable`, poi `internet/enable`. | `500`, nessuna regola `wilab-block-` isolata in `iptables -S FORWARD`, lo stato non cambia; la ripetizione dopo il lock riesce. | 4.1.0 |
| STAB-8 | Due reti attive; `time systemctl stop wi-lab`. | Arresto in meno di 60 s, nessun "stop-sigterm timed out" nel journal. | 4.1.0 |
| STAB-5 | Spostare l'orologio della VM di +2 h con una reservation attiva; creare una rete dopo il salto. | La reservation non scade in anticipo e la rete creata dopo resta attiva (FS-3). | 4.1.0 |
| NET-14 | Client vero: download e `ssh` aperti, poi Internet disattivato; `kill -9` del servizio e regole dopo il riavvio. | Scheda [NET-14](#net-14). | 4.2.0 |
| Telefono | SSID `Caffè ☕` e `my"net\` visibili; rete nascosta non ASCII; password di 8 e 63 caratteri; `wpa2-wpa3` con client WPA3 e WPA2 e `wpa1`; velocità a 20, 40 e 80 MHz sui 5 GHz con un client Wi-Fi 5 e uno Wi-Fi 6; `nslookup`; `/docs` e `ssh` verso il gateway rifiutati; isolamento tra reti; captive portal su `http://<gateway>:8081/`. | Connessione e DHCP funzionanti; host non raggiungibile dalla rete di test. | 4.2.0 |
| ARCH-11 D1 | `make stop`, `make reload-drivers`, `make start`. | `OK mt7921u: reloaded (...)`; le due antenne tornano nella discovery. | 4.3.0 |
| BUG-5 | Collegare un'antenna nuova a servizio avviato. | Compare in `/status` entro 30 s, oppure il motivo dello scarto è nel journal. | 4.3.0 |
| WD-5 | Antenna scollegata per più di 2 minuti senza reservation, poi ricollegata (stesso nome e, se capita, un altro). | La voce sparisce da `/status` dopo circa 2 minuti, `degraded` finisce; l'antenna ricollegata torna come nuova. | 4.3.0 |
| WD-5 (AP attivo) | `WILAB_E2E=1 WILAB_E2E_USB=1 WILAB_E2E_USB_ACTIVE_AP=1 .venv/bin/pytest tests/e2e-tests/test_e2e_device_loss.py::test_antenna_gone_with_active_network`, mai eseguito. | Può bloccare la VM e staccare la USB (23/11): serve chi la ricollega. | 4.3.0 |

### 4.3 Run sulla macchina via API (tester)

- **Monitoraggio continuo in ogni run:** `GET /api/v2/status` ogni 10-30 s (`status`, ogni voce di
  `degraded_reasons`, `state` delle antenne); `restarts` di
  `GET .../network` prima e dopo ogni test: ogni aumento corrisponde a un `restoring_ap` visto.
- **Long run** (`WILAB_LONG_RUN=1 .venv/bin/pytest tests/long-run -s`, 2 ore): da rieseguire prima di
  ogni rilascio; ora finisce con il confronto di memoria, descrittori e thread del servizio (PERF-7).
- **HAP-6, HAP-7 (5.0.0):** run lunghe identiche con la configurazione cambiata tra una run e l'altra;
  confronto di `404 reservation_invalidated` e `restarts.ap`.

---

<a id="cap-5"></a>
<a id="nm-1"></a>
## 5. NM-1 (4.3.0) - Prova dei rami dell'installer che disattivano NetworkManager

**Stato (2026-11-27):** fatto nel codice e verificato su questa macchina (stadi 06 e 07 senza domande,
"Startup prechecks passed", nessun `nmcli`, riavvio della macchina con le radio `unmanaged` e nessuna
interfaccia P2P, unit con `RestartPreventExitStatus=78`). **Manca** la prova dei rami "chiedi e
disattiva", che qui non si possono provare: NetworkManager non è installato.

Serve una VM Ubuntu Server con NetworkManager attivo e un adattatore Wi-Fi, oppure, su questa macchina e
solo con la conferma dell'utente, `apt-get install network-manager` e `systemctl unmask
wpa_supplicant` prima della prova e la pulizia dopo. Lì:

1. Stadio `06-network-manager.sh` da una sessione SSH, risposta `y`: la sessione non cade,
   `systemctl is-enabled NetworkManager` dà `masked`, la default route è invariata. Risposta `n`:
   `NM_STATE "active_declined"`, l'installazione prosegue.
2. Stadio `07-wpa-supplicant.sh`, risposta `y`: `systemctl is-enabled wpa_supplicant` dà `masked` e
   `/run/wpa_supplicant/` non ha socket delle radio.
3. Con NetworkManager attivo, riavviare Wi-Lab: il journal ha il `WARNING` del precheck e il servizio
   funziona.
4. `uninstall.sh`: chiede se riattivare i due servizi mascherati e lo fa nell'ordine giusto.

---

<a id="cap-6"></a>
## 6. Fable Scan - 2026-11-28

Scansione di tutto il codice (`wilab/`, `main.py`, `scripts/`, unit systemd) in cerca di bug e di
punti deboli verso driver Wi-Fi, hostapd, dnsmasq e comandi dell'host instabili, più la revisione
delle API per il rilascio. Nessun bug critico o alto.

### 6.1 Corretti nella 4.0.0

FS-1 … FS-16 (tranne FS-15, che è del QoS) e i punti sui testi delle API e sul codice `1001` di FS-22
sono corretti. Dal 2026-11-28 il CHANGELOG elenca solo i bachi che la 3.0.0 aveva: le correzioni di
difetti nati durante lo sviluppo della 4.0.0 non hanno una riga (restano nella storia dei commit). Nessuna correzione è stata ancora provata
sulla macchina: le prove sono nel paragrafo 4.2.

### 6.2 Aperti

| Id | Rilascio | Gravità | Confidenza | Cosa fare |
|---|---|---|---|---|
| [FS-17](#fs-17) | 4.1.0 | Media | Ipotesi | Il watchdog può restare senza lock mentre i `GET` aspettano un `iw` bloccato. |
| [FS-18](#fs-18) | 4.1.0 | Bassa | Confermato (misurato) | Ogni stop di un AP aspetta fino a 2 s in `HostapdMonitor.close()`. |
| [FS-20](#fs-20) | 4.1.0 | Bassa | Confermato (calcolo) | Un ripristino su canale DFS può superare `STALE_AFTER` e dare `loop_stalled`. |
| [FS-23](#fs-23) | 4.2.0 | Bassa | Ipotesi | Casi non confermati: regole di blocco dopo una pulizia d'avvio fallita, host senza IPv6, link simbolici in `/tmp`, comandi del precheck. |
| [FS-21](#fs-21) | 4.3.0 | Bassa | Confermato | Traceback e messaggi su più righe perdono la priorità nel journal. |
| [FS-24](#fs-24) | 4.3.0 | Bassa | Confermato | Strumenti rimasti indietro: `diagnose-ap.py`, `issue_txpower_diagnosis.sh`, budget fisso negli e2e, helper e marker non usati. |
| [FS-19](#fs-19) | 5.0.0 | Bassa | Confermato | Timeout di comandi sulla radio classificati come errori di configurazione. |
| [FS-22](#fs-22) | 5.0.0 | Bassa | Confermato | `POST /reservations` risponde `200` e non `201`. |

### 6.3 Schede

<a id="fs-22"></a>
#### FS-22 (5.0.0) - `POST /reservations` risponde `200` e non `201`

**Gravità:** Bassa · **Confidenza:** Confermato · **File:** [wilab/api/routes/reservation.py](wilab/api/routes/reservation.py)

**Problema.** `POST /reservations` crea una risorsa e risponde `200`, mentre il create dell'AP risponde
`202`. Nella serie 4 resta `200`: è documentato e usato dal frontend e dai test.

**Come correggerlo.** Nella 5.0.0 rispondere `201`, con il capitolo di migrazione. Le altre due voci
della scheda originale sono altrove: i massimi di retry consigliati al client nel paragrafo 2.1;
`internet/enable|disable` è diventato `PUT .../internet` nella 4.0.0 (API-7).

<a id="fs-17"></a>
#### FS-17 (4.1.0) - Ipotesi: il watchdog resta senza lock mentre i `GET` aspettano `iw`

**Gravità:** Media · **Confidenza:** Ipotesi · **File:** [wilab/wifi/watchdog.py](wilab/wifi/watchdog.py)
(`tick`: `lock.acquire(blocking=False)`), [wilab/wifi/manager.py](wilab/wifi/manager.py) (`get_status`)

**Problema.** `GET /access-point/{id}` esegue fino a tre comandi `iw` sotto il lock dell'antenna; con un
driver bloccato ognuno dura fino a 10 s. Il client interroga ogni 1-2 s e i `GET` si passano il lock;
watchdog e scadenze provano il lock in un solo istante ogni 5 s e possono trovarlo sempre occupato,
proprio sull'AP che andrebbe ripristinato.

**Come correggerlo.** In `tick()` aspettare il lock per 1-2 s invece di zero, e riusare per 1,5 s le
letture di larghezza di canale e TX power come già fa l'elenco dei client (PERF-2). Prima va
riprodotto: test con `iw` finto lento e un thread che interroga.

<a id="fs-18"></a>
#### FS-18 (4.1.0) - Ogni stop di un AP aspetta fino a 2 s in `HostapdMonitor.close()`

**Gravità:** Bassa · **Confidenza:** Confermato (misurato: 0,8-1,9 s) · **File:**
[wilab/wifi/hostapd_ctrl.py](wilab/wifi/hostapd_ctrl.py)

**Problema.** `close()` chiude i socket e poi fa `join`: il thread è fermo in `receive(PING_INTERVAL)` e
su Linux la chiusura del socket da un altro thread non lo sveglia. Stop, release, rollback e
ripristino tengono il lock dell'antenna circa 1 s in più.

**Come correggerlo.** Svegliare il thread prima del `join` (`shutdown(SHUT_RDWR)` sul socket degli
eventi, o un datagramma a sé stesso). Verificare con gli e2e di start/stop.

<a id="fs-19"></a>
#### FS-19 (5.0.0) - Timeout di comandi sulla radio riportati come errori di configurazione

**Gravità:** Bassa · **Confidenza:** Confermato · **File:** [wilab/wifi/interface.py](wilab/wifi/interface.py),
[wilab/wifi/startup.py](wilab/wifi/startup.py)

**Problema.** `validate_interface_exists` trasforma ogni `CommandError` (anche `CommandTimeout` e
`CommandStuck` di `ip link show`) in "Interface X does not exist": `start_failed`, stadio `interface`,
messaggio falso. Anche un timeout di `ip addr add` (stadio `gateway`) è `CONFIGURATION`. Lo stesso
blocco del driver tre righe dopo, dentro `hostapd.start`, è un guasto radio con retry e quarantena.

**Come correggerlo.** Trattare `CommandTimeout`/`CommandStuck` su un comando rivolto all'interfaccia
radio come `TRANSIENT_RADIO` nei due punti. Il client vede un esito diverso per lo stesso guasto
(retry del server e, se falliscono tutti, `404 reservation_invalidated` invece di `start_failed`): per
questo è nella 5.0.0.

<a id="fs-20"></a>
#### FS-20 (4.1.0) - Un ripristino su canale DFS può superare `STALE_AFTER`

**Gravità:** Bassa · **Confidenza:** Confermato (calcolo) · **File:** [wilab/heartbeat.py](wilab/heartbeat.py),
[wilab/wifi/watchdog.py](wilab/wifi/watchdog.py)

**Problema.** Il watchdog ripristina con `allow_internal_retry=True` dentro `tick()`: su DFS fino a
3 × 75 s, più dei 180 s di `STALE_AFTER`. `/status` diventa `degraded` con `loop_stalled` e il journal
ha un `ERROR` per un ripristino legittimo.

**Come correggerlo.** Battere il heartbeat da dentro il ripristino, a ogni tentativo.

<a id="fs-21"></a>
#### FS-21 (4.3.0) - Traceback e messaggi su più righe perdono la priorità nel journal

**Gravità:** Bassa · **Confidenza:** Confermato (`journalctl -u wi-lab -p err | grep -c Traceback` dà 0, contro 32 senza `-p`) · **File:** [wilab/log.py](wilab/log.py)

**Problema.** Il prefisso `<N>` è messo una volta per record e journald divide sulle righe: le righe
dopo la prima non hanno priorità.

**Come correggerlo.** Un `Formatter` che mette il prefisso a ogni riga quando scrive nel journal.

<a id="fs-23"></a>
#### FS-23 (4.2.0) - Casi plausibili non confermati

**Confidenza:** Ipotesi (ognuno da riprodurre prima di toccare il codice)

- **Regole di blocco dopo una pulizia d'avvio fallita** (`nat.py`, `remove_stale_rules` avvisa
  soltanto): una regola `wilab-block-<if>` sopravvissuta bloccherebbe una nuova rete con Internet
  attivo, perché `unblock_internet` esce subito per una rete non tracciata.
- **Host con IPv6 disattivato** (`host_guard.py`, `precheck.py`): la guard usa `ip6tables` e il
  precheck controlla solo che il comando esista; con `ipv6.disable=1` ogni create fallirebbe allo
  stadio `host_guard`.
- **Pulizia delle vecchie cartelle in `/tmp`** (`runtime_cleanup.py`): root cancella dentro
  `/tmp/wilab-*` dopo `is_dir()`, che segue i link simbolici; oggi protegge solo
  `fs.protected_symlinks=1`. Aggiungere `is_symlink()` o togliere la pulizia delle vecchie cartelle.
- **Comandi del precheck** (`precheck.py`): mancano `sysctl` e `kill` (procps, sempre presenti su
  Ubuntu Server).

<a id="fs-24"></a>
#### FS-24 (4.3.0) - Strumenti e test rimasti indietro

**Confidenza:** Confermato

- `diagnostics/diagnose-ap.py` legge `networks[].net_id` da `config.yaml`, che ora ha `antennas:`:
  fallisce. Da riscrivere o togliere.
- `diagnostics/troubleshooting/issue_txpower_diagnosis.sh` ha un'interfaccia fissa
  (`wlx782051245264`) e sull'MT7921U mostra un valore di `iw` che inganna (sempre 3 dBm).
- `tests/e2e-tests/wilab_e2e.py`: `WATCHDOG_BUDGET = 3` fisso, mentre il limite viene da `watchdog:`
  in `config.yaml` (su questa macchina 5): la logica che salta i test a budget finito sbaglia.
  `Server.iw_txpower_dbm` e `pending()` non sono più usati; la docstring di `conftest.py` non cita
  `WILAB_E2E_RESTART`.
- `pyproject.toml` dichiara i marker `unit`, `integration`, `api`, che nessun test usa.
- `make lint-fix` copre solo `wilab/` e `tests/`; `make lint` anche `main.py` e `scripts/`.
- `scripts/update_version.sh` non aggiorna `package-lock.json` e stampa "Aligned versions" anche
  quando `sed` non ha trovato nulla.
- `precheck.py` dice che `wilab-protect-existing` resta "finché il servizio
  gira", ma `remove_stale_rules` la toglie a ogni avvio.
