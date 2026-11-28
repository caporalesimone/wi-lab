# Fable Notes - lavoro aperto su Wi-Lab

Solo ciò che serve per lavorare sui punti ancora aperti. Quello che è fatto è nel codice, nei test,
nel [CHANGELOG](CHANGELOG.md) e in [docs/](docs/): qui non si ripete.

<a id="cap-1"></a>
## 1. Come lavorare

### 1.1 Da dove ripartire (stato del 2026-11-28)

- Versione in corso: **4.1.0**, non rilasciata. Branch `fix/reservation-lifecycle`, mai spinto.
- **Obiettivo: congelare il comportamento della 4.1.0** per poter iniziare il client. Dopo il
  congelamento si fanno solo correzioni che non cambiano il contratto (capitolo 2).
- **Macchina:** Ubuntu Server 26.04.1, kernel 7.0.0-44, unica macchina, fa da server e da sviluppo.
  NetworkManager disinstallato, `wpa_supplicant` mascherato, `ens18` di systemd-networkd, radio
  `unmanaged`. Due antenne `mt7921u`. La unit systemd installata è quella nuova
  (`RestartPreventExitStatus=78`, `TimeoutStopSec=60s`). Wi-Lab è escluso da needrestart.
- **Lavoro del 2026-11-28 (committato, servizio riavviato alle 14:08 con questo codice):**
  revisione delle API per il rilascio (Swagger riscritto, schema d'errore con nome, `operationId`
  stabili, token sul catalogo QoS), documenti di `docs/` riscritti in ASD-STE100 e verificati sul
  codice, `docs/swagger.md` confluito in `docs/ap-creation-procedure.md`, `CLAUDE.md` creato, scansione
  del codice ([capitolo 6](#cap-6)) con 11 correzioni. Verifiche: 1162 unit verdi, `make lint` e
  `make type-check` puliti. **Non eseguiti:** nessun e2e, nessun long run, nessuna prova sulla
  macchina delle correzioni di oggi; frontend non toccato.
- **Ultimi e2e (2026-11-27, sul codice di ieri):** 65 passed, 2 xfail, 11 skipped; long run di 2 ore:
  1332 reti, 0 avvii falliti.

In quest'ordine:

1. **Blocco A** (paragrafo 2.1): i punti ad alta priorità della scansione, poi RELEASE-API.
2. **Blocco B** (paragrafo 2.2), nelle 4.1.x.
3. Le prove sulla macchina del capitolo 4 quando c'è qualcuno vicino alla macchina o una VM di prova.

### 1.2 Regole

- **CHANGELOG** (regole adottate il 2026-11-27, ARCH-11 E): sezioni nell'ordine Breaking Changes,
  Features, Bug Fixes, Maintenance, CI/CD, Tests, poi il capitolo di migrazione delle API; frasi brevi
  scritte per chi usa o installa Wi-Lab; test elencati solo se dicono qualcosa di utile; ogni
  correzione aggiunge una riga nella sezione `[4.1.0]` nello stesso commit, con l'ID tra parentesi;
  ciò che cambia per i client va anche nel capitolo "API changes from 4.0.0"; la data si aggiorna
  quando si modifica una versione già datata. Prima del rilascio aggiornare la tabella Statistics.
- **Dopo il congelamento** una correzione non cambia endpoint, campi, codici, stati, validazione né
  requisiti di installazione. Se li cambia, va nella versione successiva.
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
- **Frontend:** riscritto in un container Docker separato, Wi-Lab solo API, niente CORS; account da
  decidere. Tutto in [TODOs/frontend/](TODOs/frontend/) (container, nuova applicazione, account; ciò che era REV-15 è in [missing-functions.md](TODOs/frontend/missing-functions.md)).
- **HAP-5 non confermata (2026-11-27):** su 4.378 avvii nel journal del 26-27/11, quelli in parallelo con
  l'altra antenna falliscono come quelli isolati (±1 s: 5,0 % contro 7,1 %; ±3 s: 6,5 % contro 5,8 %).
  Gli avvii non si serializzano. Il 6 % di primi tentativi falliti sono i segfault di hostapd 2.11
  ([TODOs/reliability/hostapd-segfault-fix.md](TODOs/reliability/hostapd-segfault-fix.md)), recuperati dal retry.
- **WD-7, trasmissione reale (2026-11-27):** con `mt7921u` i beacon partono dal firmware e
  `tx_packets` non li conta (3 pacchetti in 10 s con l'AP attivo), `survey dump` è vuoto in modalità AP.
  Il controllo serve per driver che contano i beacon (Realtek): va in
  [TODOs/reliability/beacon-check.md](TODOs/reliability/beacon-check.md), con un'opzione per driver.
- **Tipi stretti; QoS e TX power non stabili nella 4.1.0:** come nel CHANGELOG (capitolo API).
- **TX power (2026-11-28):** gli endpoint `.../txpower` sono stati tolti. L'MT7921U in modalità AP ignora
  il livello (sempre circa 18 dBm), `iw` riporta sempre 3 dBm, e cambiarlo su un AP attivo ha staccato
  l'adattatore e bloccato la VM. Resta `radio.tx_power_level` nel create, dichiarato non stabile.
- **Configurazione:** tutti i campi obbligatori tranne `hostapd_debug_dir` e `antennas`;
  `protected_commands_password` e `cors_origins` obbligatori ma possono essere `null`.
- **STAB-7:** lockfile con pip; uv eventualmente dopo la 4.1.0.
- **API-7 e "estendere una reservation":** rimandati ([TODOs/api/patch-access-point.md](TODOs/api/patch-access-point.md), [TODOs/reservations/extend.md](TODOs/reservations/extend.md)).

Gravità: **Critica** sicurezza o perdita del servizio · **Alta** una rete o un adattatore resta rotto
senza che il client lo sappia · **Media** comportamento sbagliato in un caso realistico · **Bassa**
rumore o casi insoliti. Confidenza: **Confermato** dal codice · **Probabile** codice più comportamento
noto di uno strumento esterno · **Ipotesi** da provare sulla macchina prima di agire.

---

<a id="cap-2"></a>
## 2. Punti aperti

La 4.1.0 deve fissare il comportamento che il client vede: endpoint, campi, codici, stati, validazione e
requisiti di installazione.

- **Blocco A (2.1):** cambia qualcosa che il client o chi installa vede. Va chiuso prima di congelare.
- **Blocco B (2.2):** stabilizzazione, pulizia e prestazioni, senza cambiare il contratto: nelle 4.1.x.

### 2.1 Blocco A: da chiudere per la 4.1.0

| Ordine | Id | Gravità | Cosa fare | Perché prima del congelamento |
|:---:|---|---|---|---|
| A1 | [FS-12](#fs-12) | Media | **Alta priorità.** Un ripristino del watchdog la cui pulizia fallisce si ripete ogni 5 s, gonfia `restarts.ap`, consuma il budget e finisce in quarantena con reset USB. | `restarts.ap` è un valore su cui il client fa confronti; la quarantena toglie l'antenna. |
| A2 | [FS-13](#fs-13) | Media | **Alta priorità.** `KillMode=mixed` nella unit: oggi `systemctl stop` uccide hostapd e dnsmasq prima che il servizio inizi il proprio arresto. | Cambia la unit installata (requisito di installazione). |
| A3 | [FS-14](#fs-14) | Media | **Alta priorità.** Host guard e isolamento installati dopo che l'AP serve già i client: spostarli prima di hostapd. | Cambia l'ordine degli stadi e quindi i valori possibili di `error.stage` nel tempo. |
| A4 | [FS-22](#fs-22) | Bassa | **Alta priorità, da decidere.** Ultime incongruenze del contratto: `POST /reservations` risponde `200` e non `201`; QoS sotto `/reservations/{id}` e non `/access-point/{id}`; testi delle API con "adapter"/"network"; codice `1001` ancora nell'enum; budget di retry consigliati al client. | Dopo il congelamento non si possono più cambiare. |
| A5 | [FS-16](#fs-16) | Bassa | Uscita `78` per un `config.yaml` sbagliato, invece del riavvio ogni 10 s. | Cambia il comportamento visto da chi installa. |
| A6 | RELEASE-API | — | **Ultima attività: è il congelamento.** Fatto il 2026-11-28: revisione di endpoint, parametri, codici, `detail.code`, `Retry-After`, esempi, Swagger, `docs/ap-creation-procedure.md`, `docs/error-codes.md`, capitolo API del CHANGELOG. **Manca:** riavviare il servizio con il codice di oggi, e2e completi (standard, lunghi, riavvio, USB), long run, tabella Statistics (commit), `requirements.lock`, rilettura dello Swagger nel browser. | Da qui in poi il contratto non cambia. |

### 2.2 Blocco B: dopo la 4.1.0, solo stabilizzazione

Nessuno di questi punti cambia endpoint, campi o codici documentati. Se lavorandoci si scopre che uno li
cambia, si ferma e si rimanda alla versione successiva.

| Ordine | Id | Gravità | Cosa fare |
|:---:|---|---|---|
| B1 | [NET-14](#net-14) | Media | Provare con un client vero le tre garanzie del firewall (pulizia all'avvio, NAT solo dalla subnet, Internet disattivato che taglia le connessioni aperte). Nel codice dalla 4.0.0. |
| B2 | [ARCH-11](#arch-11) | Bassa | Cosa resta da portare da `feature/device-capabilities`: CI (riepilogo, pulizia delle run, documentazione nelle release, frontend), `swagger.html` autonomo, suggerimento sul driver nei crash. |
| B3 | [HAP-7](#hap-7) | Bassa | Verificare se l'output debug di hostapd influisce sulla stabilità a lungo termine. |
| B4 | [API-7](#api-7) | Bassa | `PATCH .../network` o `PUT` per Internet e TX power. **Rimandato** ([TODOs/api/patch-access-point.md](TODOs/api/patch-access-point.md)). |
| B5 | [NET-13](#net-13) | Bassa | Evitare che lo stop del profilo QoS impedisca lo stop della rete. |
| B6 | [RACE-3](#race-3) | Bassa | Sincronizzare le operazioni QoS per interfaccia. |
| B7 | [NET-12](#net-12) | Bassa | Sincronizzare la fine del profilo QoS con lo stato QoS. |
| B8 | [WD-8](#wd-8) | Media | Conservare e riapplicare il profilo QoS dopo il ripristino della rete. |
| B9 | [Fable Scan](#cap-6) | Bassa | I punti aperti a bassa priorità della scansione del 2026-11-28: FS-15, FS-17 … FS-21, FS-23, FS-24. |

**TX power (fuori dal congelamento, come il QoS):**

| Ordine | Id | Gravità | Cosa fare |
|:---:|---|---|---|
| T1 | [HAP-6](#hap-6) | Media | Il comando TX power viene ancora inviato una volta dopo ogni avvio, a un driver che lo ignora: verificare se peggiora la stabilità; se sì, non inviarlo. |

**QoS (NET-13, RACE-3, NET-12, WD-8):** sperimentale e non testato, in fondo di proposito; fuori dal
congelamento: il client non deve costruirci sopra finché non è dichiarato stabile.

---

<a id="cap-3"></a>
## 3. Schede

Nell'ordine del capitolo 2. Ogni scheda ha la stessa struttura: **Problema**, **Come si riproduce**,
**Come correggerlo**. I percorsi dei file sono relativi alla radice del repository.

<a id="net-14"></a>
### B1. NET-14 - Garanzie del firewall da provare con un client vero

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
### B2. ARCH-11 - Cosa portare dal branch `feature/device-capabilities`

**Gravità:** Bassa · **Confidenza:** Confermato (`git show feature/device-capabilities:<file>`) ·
**File:** radice del repository, `.github/workflows/`, `scripts/`

> **Stato (2026-11-28):** Fatti A1 (`CLAUDE.md`, con la regola ASD-STE100), A2, A3, A4, A5, C1
> (descrizioni dei gruppi e introduzione dello Swagger riscritte, senza foglio di stile), D1, E; D4 era
> già coperto; D5 è diventato [NET-14](#net-14). **Restano** A6, il blocco B (CI), C2, D2, D3: ognuna
> da accettare o rifiutare.

`feature/device-capabilities` non verrà unito: è nato prima di questo branch (49 commit da `67508ca`).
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
| A6 | Test indipendenti dal sistema operativo (anche Windows). | Proposta: **no** | Il codice usa `/proc`, `/sys`, `/run` e comandi Linux; il servizio gira solo su Ubuntu. |

**B. CI e rilasci** (`.github/workflows/`)

Oggi `ci.yml` ha due job, su ogni pull request e su `main`:

- **backend** (Python 3.12, `requirements-dev.txt`, che include `requirements.lock`): validazione di
  `config.example.yaml`, `make lint`, `make type-check`, `make test-local` (con il report di copertura
  nel log), export della documentazione API (`scripts/export_api_docs.py`) caricata come artifact
  `wi-lab-api-docs-<sha>` (conservazione predefinita di GitHub, 90 giorni).
- **frontend** (Node 20): `npm ci` e `npm run build:prod`. Le spec (`make frontend-test`) non girano.

Non ci sono workflow di rilascio. L'altro branch aveva in più:

| # | Proposta | Cosa cambia qui | Costo e dipendenze | Stato |
|---|---|---|---|---|
| B1 | **Riepilogo della run** (`scripts/ci_summary.py`, 140 righe con i suoi test): test passati e falliti (da `--junitxml`) e copertura in Markdown nella pagina della run (`$GITHUB_STEP_SUMMARY`), invece di cercarli nel log. | Job backend: `pytest --junitxml=junit.xml`, poi `ci_summary.py junit` e `coverage report --format=markdown`; job frontend: lo stesso per le spec. | Piccolo. Lo script va portato con i suoi test; per il frontend serve prima che le spec producano un file di risultati (oggi Node `--test` stampa TAP: `--test-reporter=junit`). | Da decidere |
| B2 | **Pulizia delle run delle pull request** (`scripts/cleanup_pr_runs.py`): a ogni run di una PR tiene le 3 più recenti di quella PR e cancella le altre con i loro artifact. Mai le run di `main`, dei rilasci e manuali; niente cron. | Nuovo job `cleanup-runs` dopo gli altri, solo su `pull_request` dello stesso repository, con `permissions: actions: write`. | Piccolo. Serve solo se le PR accumulano molte run (spazio degli artifact). | Da decidere |
| B3 | **Documentazione API nei rilasci** (`release-docs.yml`): alla pubblicazione di una release GitHub allega `wi-lab-api-docs-<versione>.zip` (`openapi.json`, `swagger.html`, `redoc.html` che si aprono senza server); manuale con `workflow_dispatch`. Nella CI l'artifact prende il nome dalla versione e dura 90 giorni. | Nuovo workflow con `permissions: contents: write`; nella CI cambia solo il nome dell'artifact. | Piccolo; ha senso dal primo rilascio fatto con GitHub Releases (la 4.1.0). Va con C2 se il `swagger.html` deve essere autonomo. | Da decidere |
| B4 | **Frontend in CI**: spec e build del container. | Job frontend: `make frontend-test` (oggi solo build). Con il nuovo frontend ([TODOs/frontend/docker-container.md](TODOs/frontend/docker-container.md)): build dell'immagine su ogni PR, pubblicazione su `ghcr.io` ai tag. | Le spec subito (minuti di Docker in più). L'immagine dipende dal container del nuovo frontend: il TODO lo prevede già. | Spec: da decidere; immagine: con il nuovo frontend |

**C. Documentazione delle API**

| # | Proposta | Stato |
|---|---|---|
| C1 | `OPENAPI_TAGS` con una descrizione per gruppo e `System` primo. | ✅ 2026-11-28 (senza `docs_style.py`: non serve) |
| C2 | `swagger.html` esportato autonomo, con i riferimenti allo schema già risolti. | Da decidere |

**D. Correzioni e funzioni dell'altro branch**

| # | Proposta | Stato |
|---|---|---|
| D1 | `make reload-drivers` e `scripts/reload-drivers.sh`. | ✅ 2026-11-27, adattato: le antenne sono quelle della discovery, mai il driver dell'interfaccia di rete dell'host, rifiutato a servizio attivo (codice 3). Non provato sulla macchina (serve fermare il servizio). |
| D2 | Un hostapd ucciso da un segnale riportato come crash con un suggerimento sul driver (`122215e`). | Da decidere. Qui `HostapdSegfault` esiste; manca il suggerimento nel messaggio (ora può citare `make reload-drivers`). |
| D3 | Capability in `config.yaml` e `required_capabilities` nella reservation. | No nella 4.1: cambio di API; qui le antenne si scelgono con `GET /antennas/{interface}`. |
| D4 | Avviso "TX power non garantito". | Già coperto: TX power dichiarato in debug (gruppo T). |

**E. Regole sul CHANGELOG:** ✅ adottate il 2026-11-27 (paragrafo 1.2) e applicate a tutto il file.
L'altro branch usa CRLF; qui `.gitattributes` impone LF: si tiene LF.

---

<a id="hap-7"></a>
### B3. HAP-7 - Ipotesi: `hostapd -d` per tutta la vita dell'AP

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

<a id="api-7"></a>
### B4. API-7 - Azioni modellate come percorsi

**Gravità:** Bassa · **Confidenza:** Confermato · **File:** [wilab/api/routes/internet.py](wilab/api/routes/internet.py)

**Problema.** `POST /internet/enable` e `POST /internet/disable` sono due endpoint per un booleano.

**Come si riproduce.** Leggere l'elenco dei percorsi.

**Come correggerlo.** Aggiungere il nuovo endpoint (non breaking) e poi togliere i vecchi (breaking). Decisione del 2026-11-25: rimandato, annotato in [TODOs/api/patch-access-point.md](TODOs/api/patch-access-point.md).

```python
class InternetRequest(BaseModel):
    enabled: bool

@router.put("/{reservation_id}/internet")
def set_internet(body: InternetRequest, ...):
    with hold_reservation(reservation_mgr, reservation):
        status = (manager.enable_internet if body.enabled else manager.disable_internet)(reservation.device_id)
        return {"internet_enabled": status.internet_enabled}
```

---

<a id="net-13"></a>
### B5. NET-13 - QoS: lo stop del profilo può far fallire lo stop della rete

**Gravità:** Bassa · **Confidenza:** Confermato · **File:** [wilab/network/qos_profile.py:182-197](wilab/network/qos_profile.py#L182-L197), [wilab/wifi/manager.py:439-447](wilab/wifi/manager.py#L439-L447)

**Problema.** `stop_profile` aspetta il thread per 5 s. Un thread fermo dentro un comando `tc` lento
(ogni comando ha un timeout minimo di 5 s, e un passo ne esegue diversi) fa sollevare `RuntimeError`,
e `_stop_network` riporta uno stop fallito. Il tentativo successivo riesce, ma passando dal percorso
`503`.

**Come si riproduce.** Test: `execute_tc` finto che dorme 6 s; avviare un profilo e chiamare subito
`stop_network`.

**Come correggerlo.** Aspettare quanto può durare un passo, e non far dipendere lo stop della rete dal
thread: le regole vengono comunque cancellate da `clear_qos`.

```diff
--- a/wilab/network/qos_profile.py
+++ b/wilab/network/qos_profile.py
         ap.stop_event.set()
         if ap.thread is not None:
-            ap.thread.join(timeout=5)
+            ap.thread.join(timeout=30)
             if ap.thread.is_alive():
-                raise RuntimeError(f"QoS profile on {interface} did not stop")
+                # The thread is inside a slow tc command. It exits at its next
+                # check of stop_event; the rules are cleared below anyway.
+                logger.warning("QoS profile thread on %s is still stopping", interface)
```

`_run_profile` deve controllare `ap.stop_event` anche dopo `_apply_step`, per non applicare un passo
dopo la pulizia.

---

<a id="race-3"></a>
### B6. RACE-3 - Lo stato di `QosManager` non ha lock

**Gravità:** Bassa · **Confidenza:** Confermato · **File:** [wilab/network/qos.py:50-136](wilab/network/qos.py#L50-L136)

**Problema.** `_state` è scritto dal thread del profilo e dal percorso di stop. `stop_profile` aspetta
il thread prima di pulire, e questo copre il caso normale; NET-12 e NET-13 sono i due buchi.

**Come si riproduce.** Vedi NET-12 e NET-13.

**Come correggerlo.** Un lock per interfaccia in `QosManager`, preso da `apply_qos` e `clear_qos`:

```python
# wilab/network/qos.py
def _lock_for(self, interface: str) -> threading.Lock:
    with self._ifb_lock:
        return self._locks.setdefault(interface, threading.Lock())
```

con `self._locks: dict[str, threading.Lock] = {}` in `__init__` e `with self._lock_for(interface):`
attorno al corpo dei due metodi pubblici. Così due modifiche alle regole `tc` della stessa interfaccia
non si intrecciano mai.

---

<a id="net-12"></a>
### B7. NET-12 - QoS: gara alla fine di un profilo `once`

**Gravità:** Bassa · **Confidenza:** Confermato · **File:** [wilab/network/qos_profile.py:264-274](wilab/network/qos_profile.py#L264-L274)

**Problema.** Quando un profilo `once` finisce, il thread si segna come inattivo e **poi** cancella le
regole. Un nuovo profilo avviato in quella finestra viene accettato (il precedente risulta inattivo) e
può vedersi togliere le regole dal vecchio thread: lo stato dice "profilo attivo" e `tc` è vuoto.

**Come si riproduce.** Test: `clear_qos` finto che si ferma su un `Event`; far terminare un profilo
`once`, avviarne un altro mentre `clear_qos` è fermo, poi sbloccare.

**Come correggerlo.** Cancellare prima, segnare inattivo dopo, sotto il lock del gestore.

```diff
--- a/wilab/network/qos_profile.py
+++ b/wilab/network/qos_profile.py
         finally:
-            # Mark inactive
-            ap.active = False
-            # For 'once' mode, clear QoS when the sequence finishes naturally
-            if not ap.stop_event.is_set():
-                try:
-                    qos_manager.clear_qos(interface)
-                except Exception as exc:
-                    logger.warning("Failed to clear QoS after profile end on %s: %s", interface, exc)
+            with self._lock:
+                # Clear first: a new profile is accepted only after ap.active is False.
+                if not ap.stop_event.is_set():
+                    try:
+                        qos_manager.clear_qos(interface)
+                    except Exception as exc:
+                        logger.warning("Failed to clear QoS after profile end on %s: %s", interface, exc)
+                ap.active = False
```

`start_profile` prende lo stesso lock, quindi aspetta la fine della pulizia.

---

<a id="wd-8"></a>
### B8. WD-8 - Una rete ripristinata perde il profilo QoS

**Gravità:** Media · **Confidenza:** Confermato · **File:** [wilab/wifi/watchdog.py:121-132](wilab/wifi/watchdog.py#L121-L132), [wilab/wifi/manager.py:439-447](wilab/wifi/manager.py#L439-L447)

**Problema.** Il ripristino è stop più start. Lo stop cancella il QoS; lo start non lo rimette. Un
client che esegue un profilo "4G urbano" per un test lungo si ritrova un collegamento perfetto dopo un
ripristino, e lo stato del profilo dice "inattivo". La perdita dei sign-in del captive portal è
documentata; quella del QoS no.

**Come si riproduce.** Test: rete attiva con un profilo in esecuzione, simulare la morte di hostapd,
lasciare che il watchdog ripristini. `qos_profile_manager.is_active(interface)` è `False`.

**Come correggerlo.** Salvare il profilo prima dello stop e riavviarlo dopo un ripristino riuscito.

```diff
--- a/wilab/wifi/watchdog.py
+++ b/wilab/wifi/watchdog.py
@@ def _restore_ap(
         device = reservation.device_id
+        profiles = self.manager.qos_profile_manager
+        running = profiles.get_state(status.interface) if profiles is not None else None
+        profile_id = running.profile_id if running is not None and running.active else None
@@
             self.manager.start_network(
                 device, request, reservation.expires_at, allow_internal_retry=False,
             )
+            if profile_id is not None and profiles is not None and self.manager.qos_manager is not None:
+                profile = profiles.get_profile(profile_id)
+                if profile is not None:
+                    # The sequence restarts from its first step.
+                    profiles.start_profile(status.interface, profile, self.manager.qos_manager)
```

I profili "inline" generati (`<id>:generated_static`) non sono nel catalogo: per ripristinarli bisogna
conservare l'oggetto `QosProfile` in `_ActiveProfile` invece del solo identificativo. Documentare che
il profilo riparte dal primo passo.

---

<a id="hap-6"></a>
### T1. HAP-6 - Ipotesi: il TX power viene cambiato subito dopo l'avvio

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

| Id | Prova | Conferma |
|---|---|---|
| H-05 | 24 ore con e senza comando TX power; contare i timeout del firmware nel log del kernel. | HAP-6 |
| H-06 | `kill -9` del servizio con reti e QoS attivi; verificare `tc`, file e subnet dopo il riavvio. | NET-9, NET-14 |
| H-07 | 24 ore con e senza `hostapd -d` sullo stesso traffico; confrontare `restarts.ap`. | HAP-7 |
| H-11 | `systemd-tmpfiles --cat-config` e rete attiva oltre il limite di età. | STAB-2 |
| H-12 | Rete attiva per 7 giorni con un client che ogni minuto si collega, ottiene un indirizzo, raggiunge Internet e registra l'esito. | obiettivo generale |

H-12 è la prova di accettazione: nessuna correzione vale se una rete non resta su per una settimana.

### 4.2 Prove sulla macchina: root o intervento fisico (con conferma, sistema libero)

Le eseguo io con `sudo`; telefono e ricollegamento fisico di un'antenna richiedono una persona vicino
alla macchina. Il distacco simulato con un AP attivo può bloccare la VM (23/11).

| ID | Intervento | Esito atteso |
|---|---|---|
| NET-14 | Client vero: download e `ssh` aperti, poi Internet disattivato; `kill -9` del servizio e regole dopo il riavvio. | Scheda [NET-14](#net-14). |
| WD-5 | Antenna scollegata per più di 2 minuti senza reservation, poi ricollegata (stesso nome e, se capita, un altro). | La voce sparisce da `/status` dopo circa 2 minuti, `degraded` finisce; l'antenna ricollegata torna come nuova. |
| WD-5 (AP attivo) | `WILAB_E2E=1 WILAB_E2E_USB=1 WILAB_E2E_USB_ACTIVE_AP=1 .venv/bin/pytest tests/e2e-tests/test_e2e_device_loss.py::test_antenna_gone_with_active_network`, mai eseguito. | Può bloccare la VM e staccare la USB (23/11): serve chi la ricollega. |
| WD-8 | Rete attiva con profilo QoS: `kill -9` di hostapd. | `restoring_ap`, poi rete attiva con il profilo QoS di nuovo attivo (dopo la correzione). |
| STAB-8 | Due reti attive; `time systemctl stop wi-lab`. | Arresto in meno di 60 s, nessun "stop-sigterm timed out" nel journal. |
| STAB-5 | Spostare l'orologio della VM di +2 h con una reservation attiva. | La reservation non scade in anticipo. |
| BUG-5 | Collegare un'antenna nuova a servizio avviato. | Compare in `/status` entro 30 s, oppure il motivo dello scarto è nel journal. |
| ARCH-11 D1 | `make stop`, `make reload-drivers`, `make start`. | `OK mt7921u: reloaded (...)`; le due antenne tornano nella discovery. |
| FS-13 | Dopo `KillMode=mixed`: due reti attive, `systemctl stop wi-lab`, poi `systemctl kill -s KILL wi-lab`. | Nel journal `Shutting down all networks` prima di `AP-DISABLED`; nessun hostapd o dnsmasq orfano dopo il kill. |
| FS-1, FS-2 | Con una rete attiva tenere il lock xtables (`flock /run/xtables.lock sleep 20`) e chiamare `internet/disable`, poi `internet/enable`. | `500`, nessuna regola `wilab-block-` isolata in `iptables -S FORWARD`, lo stato non cambia; la ripetizione dopo il lock riesce. |
| Telefono | SSID `Caffè ☕` e `my"net\` visibili; rete nascosta non ASCII; password di 8 e 63 caratteri; `wpa2-wpa3` con client WPA3 e WPA2 e `wpa1`; velocità a 20, 40 e 80 MHz sui 5 GHz con un client Wi-Fi 5 e uno Wi-Fi 6; `nslookup`; `/docs` e `ssh` verso il gateway rifiutati; isolamento tra reti; captive portal su `http://<gateway>:8081/`. | Connessione e DHCP funzionanti; host non raggiungibile dalla rete di test. |

### 4.3 Run sulla macchina via API (tester)

- **Monitoraggio continuo in ogni run:** `GET /api/v2/status` ogni 10-30 s (`status`, ogni voce di
  `degraded_reasons`, `recovery_state` e `runtime_state` delle antenne); `restarts` di
  `GET .../network` prima e dopo ogni test: ogni aumento corrisponde a un `restoring_ap` visto.
- **Long run** (`WILAB_LONG_RUN=1 .venv/bin/pytest tests/long-run -s`, 2 ore): da rieseguire prima del
  rilascio; ora finisce con il confronto di memoria, descrittori e thread del servizio (PERF-7).
- **HAP-6, HAP-7:** run lunghe identiche con la configurazione cambiata tra una run e l'altra;
  confronto di `404 reservation_invalidated` e `restarts.ap`.

---

<a id="cap-5"></a>
<a id="nm-1"></a>
## 5. NM-1 - Prova dei rami dell'installer che disattivano NetworkManager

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
delle API per il rilascio. Nessun bug critico o alto. Le correzioni semplici sono state fatte subito
(6.1); il resto è nella tabella 6.2, con le schede in fondo (6.3).

Verifiche dopo le correzioni: 1162 unit verdi, `make lint` e `make type-check` puliti. **Nessuna
correzione è stata provata sulla macchina** (servizio non riavviato, nessun e2e).

### 6.1 Corretti il 2026-11-28

| Id | Gravità | Cosa era | File |
|---|---|---|---|
| FS-1 | Media | Un `internet/disable` fallito a metà lasciava una sola regola `DROP`: traffico tagliato, stato "enabled", e ogni disable successivo rispondeva `500` fino al delete della rete. Ora la parte inserita viene tolta e il disable ripetuto installa il blocco intero. | `wilab/network/nat.py` |
| FS-2 | Media | Un `internet/enable` fallito restava in `_nat_networks`: entro 30 s il watchdog completava le regole e dava Internet con lo stato "disabled". Ora un enable fallito toglie le sue regole e non resta tracciato. | `wilab/network/nat.py` |
| FS-3 | Media | Buco di STAB-5: una rete creata o ripristinata dopo un salto in avanti dell'orologio scadeva subito, con la reservation ancora valida. Ora l'avvio usa la scadenza monotòna della reservation, e così `_time_left` del create. | `wilab/wifi/manager.py`, `wilab/wifi/watchdog.py`, `wilab/api/routes/network.py` |
| FS-4 | Media | Controlli di salute: il risultato nasceva già vecchio (timbrato prima dei comandi) e ogni lettore di un risultato vecchio lo ricalcolava in coda agli altri, bloccando `/status` proprio con l'host in difficoltà. Ora si timbra dopo e un lettore non aspetta un ricalcolo in corso. `HostapdManager.is_running` non solleva più `KeyError` durante uno stop. | `wilab/health.py`, `wilab/wifi/hostapd.py` |
| FS-5 | Bassa | `IsolationManager.remove_network` ignorava un `-D` fallito e dimenticava la subnet: regole `wilab-isolation` restavano nel firewall fino al riavvio. Ora solo "regola assente" è ignorato; il resto fa ripetere lo stop. | `wilab/network/isolation.py` |
| FS-6 | Bassa | Un `config.yaml` con errore di sintassi YAML o non leggibile finiva in un traceback. Ora esce con un messaggio chiaro. (Il codice di uscita è [FS-16](#fs-16).) | `wilab/config.py` |
| FS-7 | Bassa | In `verify_network` un controllo NAT fallito (nessuna default route, lock xtables) nascondeva i controlli di isolamento e host guard. Ora sono indipendenti. | `wilab/wifi/manager.py` |
| FS-8 | Bassa | `ControlSocket.request` inviava prima di impostare il timeout: con hostapd bloccato e coda piena il thread restava fermo. | `wilab/wifi/hostapd_ctrl.py` |
| FS-9 | Bassa | La discovery aggiungeva un'antenna al pool e solo dopo ne resettava la radio: un create arrivato nel mezzo si vedeva abbattere l'AP. Ora il reset viene prima. | `wilab/api/discovery.py` |
| FS-10 | Bassa | `SubnetAllocator.allocate` eseguiva `ip route` sotto il proprio lock, e un ritiro di antenna lo aspettava tenendo il lock delle reservation. | `wilab/network/subnet_allocator.py` |
| FS-11 | Bassa | Allo stop del servizio `watchdog.stopping` veniva impostato solo dopo l'attesa di uvicorn e della discovery (fino a 20 s): il watchdog poteva ripristinare un AP appena ucciso da systemd. Ora è la prima cosa. Il resto è [FS-13](#fs-13). | `wilab/api/context.py` |
| API | — | `GET /qos/profiles` senza token; `404` con `reason: not_found` su un percorso con reservation (ora `500`); `{{reservation_id}}` con doppie graffe in tre esempi; `operationId` generati da FastAPI; nessuno schema per le risposte `{"detail": "..."}`; schema d'errore anonimo ripetuto in ogni operazione; `422` documentato su operazioni senza corpo; riferimenti agli endpoint TX power rimossi; `reported_channel_width` al posto di `radio.channel_width.reported`. | `wilab/api/`, `wilab/models.py` |

### 6.2 Aperti

Priorità **Alta** = da chiudere prima del congelamento (sono anche nel Blocco A, paragrafo 2.1).

| Id | Priorità | Gravità | Confidenza | Cosa fare |
|---|---|---|---|---|
| [FS-12](#fs-12) | **Alta** | Media | Confermato (riprodotto) | Watchdog: un ripristino con pulizia fallita non deve ripetersi ogni 5 s né contare come riavvio. |
| [FS-13](#fs-13) | **Alta** | Media | Confermato (journal) / Probabile | `KillMode=mixed` nella unit systemd. |
| [FS-14](#fs-14) | **Alta** | Media | Confermato | Host guard e isolamento prima di hostapd. |
| [FS-22](#fs-22) | **Alta** | Bassa | Confermato | Decidere le ultime incongruenze del contratto delle API. |
| [FS-16](#fs-16) | Media | Bassa | Confermato | Uscita `78` per errori di configurazione. |
| [FS-15](#fs-15) | Bassa | Media | Confermato | QoS: applicare il primo passo prima di rispondere `200`. |
| [FS-17](#fs-17) | Bassa | Media | Ipotesi | Il watchdog può restare senza lock mentre i `GET` aspettano un `iw` bloccato. |
| [FS-18](#fs-18) | Bassa | Bassa | Confermato (misurato) | Ogni stop di un AP aspetta fino a 2 s in `HostapdMonitor.close()`. |
| [FS-19](#fs-19) | Bassa | Bassa | Confermato | Timeout di comandi sulla radio classificati come errori di configurazione. |
| [FS-20](#fs-20) | Bassa | Bassa | Confermato (calcolo) | Un ripristino su canale DFS può superare `STALE_AFTER` e dare `loop_stalled`. |
| [FS-21](#fs-21) | Bassa | Bassa | Confermato | Traceback e messaggi su più righe perdono la priorità nel journal. |
| [FS-23](#fs-23) | Bassa | Bassa | Ipotesi | Casi non confermati: regole di blocco dopo una pulizia d'avvio fallita, host senza IPv6, coda di netem, link simbolici in `/tmp`, comandi del precheck, `jitter_ms` ignorato. |
| [FS-24](#fs-24) | Bassa | Bassa | Confermato | Strumenti rimasti indietro: `diagnose-ap.py`, `issue_txpower_diagnosis.sh`, budget fisso negli e2e, helper e marker non usati. |

### 6.3 Schede

<a id="fs-12"></a>
#### FS-12 - Watchdog: un ripristino con pulizia fallita si ripete ogni 5 s

**Priorità:** Alta · **Gravità:** Media · **Confidenza:** Confermato (riprodotto con la fixture `faulty` di
`test_watchdog.py`) · **File:** [wilab/wifi/watchdog.py](wilab/wifi/watchdog.py) (`_tick`, `_restart`,
`_restore_ap`, `_owe`, `_retry_pending`), [wilab/wifi/manager.py](wilab/wifi/manager.py) (`_stop_network`)

**Problema.** hostapd muore e `release_device` fallisce con l'antenna presente (lock xtables, hostapd
bloccato nel kernel). `_restore_ap` chiama `_owe`, che dovrebbe riprovare dopo 15 s e, al secondo
fallimento, mettere in quarantena senza reset USB (REV-10). Ma uno stop fallito lascia la rete in
`manager.active`, e al giro dopo `_tick` scarta il ripristino dovuto (`status is not None` vale "la
rete è tornata") e rifà tutto da capo. In più `_restart` chiama `reservation.record_restart("ap")`
prima del ripristino e `watch.restores.append` dopo, anche quando non è stato ripristinato nulla.

**Effetto.** Nessun backoff: uno smontaggio ogni 5 s. `restarts.ap` cresce di 1 a giro (il client lo
confronta prima e dopo un test). Il budget si consuma con pulizie fallite; quando la pulizia
riesce il budget è finito e l'antenna va in quarantena con `radio_fault=True`, cioè con il reset USB
che REV-10 voleva evitare. Il ramo "seconda pulizia fallita" di `_retry_pending` non viene mai raggiunto.

**Come si riproduce.** Test: `release_device` che solleva sempre, 8 giri da 5 s: `ap_restarts == 8`,
`len(watch.restores) == 8`. Al primo giro con pulizia riuscita: quarantena, `start_network` mai chiamato.
I test esistenti chiamano `_restore_ap` e `_retry_pending` direttamente e non vedono `_tick`.

**Come correggerlo.** Ricordare in `_Pending` la rete fallita e scartare il ripristino dovuto solo se
`status is not None and status is not pending.network`. Spostare `record_restart` e
`restores.append` dopo un `release_device` riuscito (o saltarli quando `_restore_ap` finisce in `_owe`
o annullato). Aggiungere un test che passa da `tick`. Tocca la macchina a stati: dopo, `test_soak.py`
e gli e2e del watchdog.

<a id="fs-13"></a>
#### FS-13 - `systemctl stop` uccide hostapd e dnsmasq prima dell'arresto del servizio

**Priorità:** Alta · **Gravità:** Media · **Confidenza:** Confermato dal journal (stop del 2026-11-28
00:02:09: `AP-DISABLED` 26 ms prima di `Shutting down all networks`); il ripristino del watchdog in
quella finestra è Probabile · **File:** [install/systemd/wi-lab.service.template](install/systemd/wi-lab.service.template)

**Problema.** Senza `KillMode=`, systemd manda SIGTERM a tutto il cgroup insieme: hostapd e dnsmasq
muoiono mentre il servizio non ha ancora iniziato il proprio arresto ordinato (regole, indirizzi, file).
La parte nel codice è fatta (FS-11: `watchdog.stopping` impostato per primo).

**Come correggerlo.** `KillMode=mixed` nella sezione `[Service]`: SIGTERM solo al processo principale,
che ferma i figli nell'ordine giusto; alla fine systemd manda SIGKILL a ciò che resta. È una modifica
della unit installata: va annotata nel CHANGELOG come "Reinstall the systemd unit" e provata sulla
macchina (riga FS-13 del paragrafo 4.2), compreso `systemctl kill -s KILL wi-lab`, dove i figli
orfani devono essere ripuliti dall'avvio successivo (`cleanup_runtime`).

<a id="fs-14"></a>
#### FS-14 - Host guard e isolamento arrivano dopo che l'AP serve i client

**Priorità:** Alta · **Gravità:** Media (sicurezza, finestra di 0,5-1 s a ogni avvio e a ogni
ripristino) · **Confidenza:** Confermato · **File:** [wilab/wifi/startup.py](wilab/wifi/startup.py)

**Problema.** L'ordine degli stadi è blocco Internet (se disattivato) → hostapd → gateway → dnsmasq →
captive portal → NAT → isolamento → host guard. Un client che si riassocia subito, o con indirizzo
statico, raggiunge l'API e SSH sull'indirizzo del gateway finché non arriva la guard, e le altre subnet
finché non arriva l'isolamento (con policy FORWARD `ACCEPT`). Lo stop fa il contrario di proposito
(tiene entrambe finché hostapd può girare, REV-7). `docs/networking.md` ora descrive l'ordine reale.

**Come correggerlo.** Spostare "isolate network" e "protect host" prima di "start AP", come già fatto
per il blocco Internet: funzionano con l'interfaccia giù, la porta del portale viene dalla
configurazione, e il rollback le toglie con `release_device`. Aggiornare i test che controllano
l'ordine degli stadi, la tabella degli stadi in `docs/architecture.md` e `docs/networking.md` §5.

<a id="fs-22"></a>
#### FS-22 - Ultime incongruenze del contratto delle API (da decidere)

**Priorità:** Alta (dopo il congelamento non si cambiano più) · **Gravità:** Bassa · **Confidenza:**
Confermato · **File:** [wilab/api/](wilab/api/)

Ognuna è una decisione, non un bug. Le proposte sono mie.

| # | Incongruenza | Proposta |
|---|---|---|
| 1 | `POST /reservations` crea una risorsa e risponde `200`; il create dell'AP risponde `202`. | Lasciare `200` (documentato, usato da frontend e test) oppure passare a `201` ora. Proposta: lasciare. |
| 2 | I profili QoS agiscono sull'access point ma stanno sotto `/reservations/{id}/qos/profile`; Internet sta sotto `/access-point/{id}/internet/...`. Decisione del 26/11: restano lì perché sperimentali. | Spostarli a `/access-point/{id}/qos/profile` quando il QoS diventa stabile ([TODOs/testing/qos-v2.md](TODOs/testing/qos-v2.md)). |
| 3 | I testi delle API (descrizioni, messaggi d'errore, esempi) usano ancora "adapter", "device" e "network" dove `CLAUDE.md` fissa "antenna" e "access point" (per esempio il messaggio di `1006`: "Another operation on this adapter…"). I messaggi sono "solo per la visualizzazione", ma alcuni test li confrontano. | Un passaggio unico su `wilab/api/` e sui test che confrontano i messaggi. I nomi dei `reason` (`device_busy`, `no_device_available`) restano: sono contratto. |
| 4 | `ApiErrorCode.RETRY_LATER = 1001` è nell'enum ma non viene mai risposto (va contro "niente residui"). `1004` è già stato tolto. | Toglierlo dall'enum e lasciarlo solo nella tabella "Reserved codes" di `docs/error-codes.md` (adeguare `test_error_codes.py`). |
| 5 | `docs/ap-creation-procedure.md` §3.1 dà al client dei massimi di ripetizione (30 volte per `1006`, 12 per `503 / 1012`, 60 per `1002`, 3 dopo una risposta persa) e timeout HTTP (30 s; 60 s per stop e release). Sono raccomandazioni scritte durante la revisione, non limiti del server. | Confermarli o cambiarli prima di scrivere il client. |
| 6 | `internet/enable` e `internet/disable` sono due percorsi per un booleano ([API-7](#api-7), rimandato). | Resta rimandato. |
| 7 | Con `delay_ms: 0` il QoS ignora `jitter_ms` in silenzio, e `delay_distribution` senza jitter (ora documentato in `docs/qos.md`). | Rispondere `422`, con il QoS v2. |

<a id="fs-16"></a>
#### FS-16 - Un `config.yaml` sbagliato fa riavviare il servizio ogni 10 s

**Priorità:** Media · **Gravità:** Bassa · **Confidenza:** Confermato · **File:** [main.py](main.py),
[wilab/config.py](wilab/config.py), unit systemd (`RestartPreventExitStatus=78`)

**Problema.** Ogni errore di configurazione è `SystemExit(<testo>)`, cioè codice 1: con
`Restart=always` la unit riparte per sempre, mentre il codice 78 esiste proprio per gli errori che un
riavvio non risolve. (Il traceback sugli errori YAML è corretto: FS-6.)

**Come correggerlo.** In `main()`: intercettare il `SystemExit` di `load_config` con messaggio di
testo, scriverlo a `CRITICAL` e uscire con `EXIT_PRECHECK_FAILED` (78). Adeguare
`docs/troubleshooting.md` e una riga di CHANGELOG. È visibile a chi installa: prima del congelamento.

<a id="fs-15"></a>
#### FS-15 - QoS: `POST .../qos/profile` risponde `200 active: true` prima di applicare qualcosa

**Priorità:** Bassa (QoS sperimentale) · **Gravità:** Media · **Confidenza:** Confermato · **File:**
[wilab/network/qos_profile.py](wilab/network/qos_profile.py), [wilab/api/routes/qos_profile.py](wilab/api/routes/qos_profile.py)

**Problema.** `start_profile` avvia solo il thread. Se il primo `tc` fallisce (modulo `sch_netem` o `ifb`
assente, interfaccia sparita, timeout), il thread scrive un `ERROR`, segna `active = False` e pulisce:
il client ha già il `200` e lo scopre solo con un `GET`. Per il QoS inline il primo passo è tutto il
profilo. Ora è documentato in `docs/qos.md`.

**Come correggerlo.** Applicare il passo 0 in modo sincrono in `start_profile` e sollevare in caso di
errore (la route risponde `500`), poi passare al thread. Con NET-12, NET-13 e RACE-3.

<a id="fs-17"></a>
#### FS-17 - Ipotesi: il watchdog resta senza lock mentre i `GET` aspettano `iw`

**Priorità:** Bassa · **Gravità:** Media · **Confidenza:** Ipotesi · **File:** [wilab/wifi/watchdog.py](wilab/wifi/watchdog.py)
(`tick`: `lock.acquire(blocking=False)`), [wilab/wifi/manager.py](wilab/wifi/manager.py) (`get_status`)

**Problema.** `GET /access-point/{id}` esegue fino a tre comandi `iw` sotto il lock dell'antenna; con un
driver bloccato ognuno dura fino a 10 s. Il client interroga ogni 1-2 s e i `GET` si passano il lock;
watchdog e scadenze provano il lock in un solo istante ogni 5 s e possono trovarlo sempre occupato,
proprio sull'AP che andrebbe ripristinato.

**Come correggerlo.** In `tick()` aspettare il lock per 1-2 s invece di zero, e riusare per 1,5 s le
letture di larghezza di canale e TX power come già fa l'elenco dei client (PERF-2). Prima va
riprodotto: test con `iw` finto lento e un thread che interroga.

<a id="fs-18"></a>
#### FS-18 - Ogni stop di un AP aspetta fino a 2 s in `HostapdMonitor.close()`

**Priorità:** Bassa · **Gravità:** Bassa · **Confidenza:** Confermato (misurato: 0,8-1,9 s) · **File:**
[wilab/wifi/hostapd_ctrl.py](wilab/wifi/hostapd_ctrl.py)

**Problema.** `close()` chiude i socket e poi fa `join`: il thread è fermo in `receive(PING_INTERVAL)` e
su Linux la chiusura del socket da un altro thread non lo sveglia. Stop, release, rollback e
ripristino tengono il lock dell'antenna circa 1 s in più.

**Come correggerlo.** Svegliare il thread prima del `join` (`shutdown(SHUT_RDWR)` sul socket degli
eventi, o un datagramma a sé stesso). Verificare con gli e2e di start/stop.

<a id="fs-19"></a>
#### FS-19 - Timeout di comandi sulla radio riportati come errori di configurazione

**Priorità:** Bassa · **Gravità:** Bassa · **Confidenza:** Confermato · **File:** [wilab/wifi/interface.py](wilab/wifi/interface.py),
[wilab/wifi/startup.py](wilab/wifi/startup.py)

**Problema.** `validate_interface_exists` trasforma ogni `CommandError` (anche `CommandTimeout` e
`CommandStuck` di `ip link show`) in "Interface X does not exist": `start_failed`, stadio `interface`,
messaggio falso. Anche un timeout di `ip addr add` (stadio `gateway`) è `CONFIGURATION`. Lo stesso
blocco del driver tre righe dopo, dentro `hostapd.start`, è un guasto radio con retry e quarantena.

**Come correggerlo.** Trattare `CommandTimeout`/`CommandStuck` su un comando rivolto all'interfaccia
radio come `TRANSIENT_RADIO` nei due punti.

<a id="fs-20"></a>
#### FS-20 - Un ripristino su canale DFS può superare `STALE_AFTER`

**Priorità:** Bassa · **Gravità:** Bassa · **Confidenza:** Confermato (calcolo) · **File:** [wilab/heartbeat.py](wilab/heartbeat.py),
[wilab/wifi/watchdog.py](wilab/wifi/watchdog.py)

**Problema.** Il watchdog ripristina con `allow_internal_retry=True` dentro `tick()`: su DFS fino a
3 × 75 s, più dei 180 s di `STALE_AFTER`. `/status` diventa `degraded` con `loop_stalled` e il journal
ha un `ERROR` per un ripristino legittimo.

**Come correggerlo.** Battere il heartbeat da dentro il ripristino, a ogni tentativo.

<a id="fs-21"></a>
#### FS-21 - Traceback e messaggi su più righe perdono la priorità nel journal

**Priorità:** Bassa · **Gravità:** Bassa · **Confidenza:** Confermato (`journalctl -u wi-lab -p err | grep -c Traceback` dà 0, contro 32 senza `-p`) · **File:** [wilab/log.py](wilab/log.py)

**Problema.** Il prefisso `<N>` è messo una volta per record e journald divide sulle righe: le righe
dopo la prima non hanno priorità.

**Come correggerlo.** Un `Formatter` che mette il prefisso a ogni riga quando scrive nel journal.

<a id="fs-23"></a>
#### FS-23 - Casi plausibili non confermati

**Priorità:** Bassa · **Confidenza:** Ipotesi (ognuno da riprodurre prima di toccare il codice)

- **Regole di blocco dopo una pulizia d'avvio fallita** (`nat.py`, `remove_stale_rules` avvisa
  soltanto): una regola `wilab-block-<if>` sopravvissuta bloccherebbe una nuova rete con Internet
  attivo, perché `unblock_internet` esce subito per una rete non tracciata.
- **Host con IPv6 disattivato** (`host_guard.py`, `precheck.py`): la guard usa `ip6tables` e il
  precheck controlla solo che il comando esista; con `ipv6.disable=1` ogni create fallirebbe allo
  stadio `host_guard`.
- **netem senza `limit`** (`qos.py`): coda predefinita di 1000 pacchetti; un passo con solo ritardo e
  senza limite di banda scarta sopra circa 1000/ritardo pacchetti al secondo. I profili del catalogo
  non ci arrivano.
- **Pulizia delle vecchie cartelle in `/tmp`** (`runtime_cleanup.py`): root cancella dentro
  `/tmp/wilab-*` dopo `is_dir()`, che segue i link simbolici; oggi protegge solo
  `fs.protected_symlinks=1`. Aggiungere `is_symlink()` o togliere la pulizia delle vecchie cartelle.
- **Comandi del precheck** (`precheck.py`): mancano `sysctl` e `kill` (procps, sempre presenti su
  Ubuntu Server).

<a id="fs-24"></a>
#### FS-24 - Strumenti e test rimasti indietro

**Priorità:** Bassa · **Confidenza:** Confermato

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
