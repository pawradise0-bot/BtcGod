# Bitcoin Market Intelligence Agent — Specifica Tecnica per Claude Code

## OBIETTIVO DEL PROGETTO

Creare un agente automatizzato che esegue scraping periodico di dati Bitcoin da fonti multiple, li normalizza in un formato strutturato, e produce un report di sintesi utilizzabile per decisioni di trading. L'agente deve girare in modo autonomo con scheduling configurabile (da 30 minuti a 5 ore) e ottimizzare l'uso dei token.

---

## ARCHITETTURA PROPOSTA

```
┌─────────────────────────────────────────────────────┐
│                   SCHEDULER (cron)                   │
│         Intervallo configurabile: 30min - 5h        │
└──────────────────────┬──────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────┐
│              SCRAPING ENGINE (Python)                │
│                                                     │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐         │
│  │ API      │  │ Web      │  │ Fallback │         │
│  │ Fetchers │  │ Scrapers │  │ Handlers │         │
│  └──────────┘  └──────────┘  └──────────┘         │
└──────────────────────┬──────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────┐
│            DATA NORMALIZER & STORAGE                │
│                                                     │
│  Raw JSON → Normalized Schema → SQLite/JSON files   │
└──────────────────────┬──────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────┐
│            REPORT GENERATOR                         │
│                                                     │
│  Dati aggregati → Report Markdown/JSON              │
│  (opzionale: invio via Claude API per analisi)      │
└─────────────────────────────────────────────────────┘
```

---

## STACK TECNOLOGICO

| Componente | Tecnologia | Motivo |
|-----------|------------|--------|
| Linguaggio | Python 3.11+ | Librerie mature per scraping e data |
| HTTP Client | `httpx` (async) | Più veloce e moderno di `requests` |
| Web Scraping | `playwright` o `selenium` | Per pagine con rendering JS (heatmaps) |
| Parsing HTML | `beautifulsoup4` + `lxml` | Estrazione dati da HTML |
| Storage | SQLite + JSON files | Leggero, nessun server DB necessario |
| Scheduling | `cron` (Linux) o `schedule` (Python) | Affidabilità nativa OS |
| Config | `.env` + `config.yaml` | Separazione credenziali e configurazione |
| Logging | `loguru` | Logging strutturato con rotazione |

---

## STRUTTURA DEL PROGETTO

```
bitcoin-intel-agent/
├── config/
│   ├── config.yaml          # Configurazione generale
│   ├── sources.yaml          # Registry fonti dati (da data-sources.md)
│   └── .env                  # API keys (NON committare)
├── src/
│   ├── __init__.py
│   ├── main.py               # Entry point
│   ├── scheduler.py          # Gestione scheduling
│   ├── scrapers/
│   │   ├── __init__.py
│   │   ├── base.py           # Classe base scraper
│   │   ├── api_scraper.py    # Scraper per API REST
│   │   ├── web_scraper.py    # Scraper per pagine web (JS rendering)
│   │   ├── coinglass.py      # Scraper specifico CoinGlass
│   │   ├── cryptoquant.py    # Scraper specifico CryptoQuant
│   │   ├── fear_greed.py     # Scraper Fear & Greed (Alternative.me)
│   │   ├── etf_flows.py      # Scraper ETF flows (Farside/SoSoValue)
│   │   ├── whale_alert.py    # Scraper Whale Alert
│   │   └── glassnode.py      # Scraper Glassnode
│   ├── normalizer.py         # Normalizzazione dati
│   ├── storage.py            # Gestione database/file
│   ├── reporter.py           # Generazione report
│   └── utils.py              # Utility condivise
├── data/
│   ├── raw/                  # Dati grezzi per run
│   ├── processed/            # Dati normalizzati
│   ├── reports/              # Report generati
│   └── db/
│       └── bitcoin_intel.db  # Database SQLite
├── tests/
│   ├── test_scrapers.py
│   ├── test_normalizer.py
│   └── test_reporter.py
├── scripts/
│   ├── setup.sh              # Setup iniziale
│   ├── install_cron.sh       # Installazione cron job
│   └── test_sources.sh       # Test connettività fonti
├── requirements.txt
├── README.md
└── .gitignore
```

---

## CONFIGURAZIONE (config.yaml)

```yaml
# config.yaml
agent:
  name: "Bitcoin Intel Agent"
  version: "1.0.0"

scheduling:
  # Modalità: "conservative" (5h) | "standard" (2h) | "aggressive" (30min)
  mode: "standard"
  intervals:
    critical: 30     # minuti - Liquidazioni, F&G
    high: 120        # minuti - On-chain, ETF
    medium: 240      # minuti - Conferma dati
    low: 720         # minuti - Cicli macro

# Limiti per ottimizzare i token
token_optimization:
  # Se true, usa solo API quando disponibili (meno token)
  prefer_api: true
  # Se true, comprime i dati prima di inviarli a Claude
  compress_data: true
  # Massimo caratteri per report inviato a Claude API
  max_report_chars: 8000

storage:
  type: "sqlite"  # "sqlite" | "json"
  retention_days: 30
  db_path: "data/db/bitcoin_intel.db"

logging:
  level: "INFO"
  rotation: "10 MB"
  retention: "7 days"

alerts:
  # Soglie per alert immediati
  fear_greed_extreme_fear: 20
  fear_greed_extreme_greed: 80
  liquidation_spike_usd: 500000000  # $500M
  etf_large_inflow_usd: 300000000   # $300M
  etf_large_outflow_usd: -200000000 # -$200M
```

---

## FONTI DATI — DETTAGLIO IMPLEMENTAZIONE

### TIER 1: API GRATUITE (Priorità massima — basso consumo token)

```yaml
# sources.yaml — Tier 1
sources:
  - id: "fear_greed_alt"
    name: "Alternative.me Fear & Greed"
    type: "api"
    url: "https://api.alternative.me/fng/"
    method: "GET"
    params:
      limit: 1
    auth: null  # Nessuna API key richiesta
    interval: "critical"
    parser: "json"
    fields:
      - path: "data[0].value"
        name: "fear_greed_value"
        type: "int"
      - path: "data[0].value_classification"
        name: "fear_greed_class"
        type: "string"
      - path: "data[0].timestamp"
        name: "timestamp"
        type: "unix"

  - id: "coingecko_btc"
    name: "CoinGecko BTC Price"
    type: "api"
    url: "https://api.coingecko.com/api/v3/simple/price"
    method: "GET"
    params:
      ids: "bitcoin"
      vs_currencies: "usd"
      include_24hr_vol: true
      include_24hr_change: true
      include_market_cap: true
    auth: null
    interval: "critical"
    parser: "json"

  - id: "whale_alert"
    name: "Whale Alert"
    type: "api"
    url: "https://api.whale-alert.io/v1/transactions"
    method: "GET"
    params:
      min_value: 1000000
      currency: "btc"
    auth:
      type: "query_param"
      key_name: "api_key"
      env_var: "WHALE_ALERT_API_KEY"
    interval: "high"
    parser: "json"
```

### TIER 2: WEB SCRAPING (Quando API non disponibili)

```yaml
  - id: "coinglass_liquidations"
    name: "CoinGlass Liquidation Data"
    type: "web"
    url: "https://www.coinglass.com/liquidations"
    requires_js: true
    interval: "critical"
    selectors:
      total_24h_liquidations: ".liquidation-total"
      long_liquidations: ".long-liq-value"
      short_liquidations: ".short-liq-value"
    notes: "Richiede Playwright per rendering JS. Valutare API Pro."

  - id: "coinglass_oi"
    name: "CoinGlass Open Interest"
    type: "web"
    url: "https://www.coinglass.com/BitcoinOpenInterest"
    requires_js: true
    interval: "critical"

  - id: "coinglass_funding"
    name: "CoinGlass Funding Rate"
    type: "web"
    url: "https://www.coinglass.com/FundingRate"
    requires_js: true
    interval: "critical"

  - id: "farside_etf"
    name: "Farside ETF Flows"
    type: "web"
    url: "https://farside.co.uk/btc/"
    requires_js: false
    interval: "high"
    notes: "Tabella HTML statica, parsing con BeautifulSoup"

  - id: "cfgi_sentiment"
    name: "CFGI Multi-TF Sentiment"
    type: "web"
    url: "https://cfgi.io/bitcoin-fear-greed-index/"
    requires_js: true
    interval: "medium"
```

---

## SCHEMA DATI NORMALIZZATO

Tutti i dati raccolti vengono normalizzati in questo schema prima dello storage:

```python
# Schema per ogni data point
{
    "timestamp": "2026-03-19T14:30:00Z",  # ISO 8601 UTC
    "source_id": "coinglass_liquidations",
    "category": "derivatives",  # derivatives | onchain | sentiment | etf | price
    "data": {
        # Varia per categoria — vedi sotto
    },
    "metadata": {
        "scrape_duration_ms": 1200,
        "scrape_method": "api",  # api | web_static | web_js
        "data_freshness": "real-time",  # real-time | delayed | daily
        "confidence": 0.95  # 0-1, basato su successo scraping
    }
}
```

### Schema per categoria:

```python
# DERIVATIVES
"data": {
    "total_liquidations_24h_usd": 245000000,
    "long_liquidations_24h_usd": 180000000,
    "short_liquidations_24h_usd": 65000000,
    "liquidation_heatmap_zones": [
        {"price_low": 82000, "price_high": 83000, "intensity": "high", "type": "longs"},
        {"price_low": 88000, "price_high": 89000, "intensity": "medium", "type": "shorts"}
    ],
    "open_interest_total_usd": 32000000000,
    "open_interest_change_24h_pct": 2.5,
    "funding_rate_avg": 0.0045,
    "funding_rate_binance": 0.005,
    "long_short_ratio": 1.15
}

# SENTIMENT
"data": {
    "fear_greed_value": 35,
    "fear_greed_class": "Fear",
    "fear_greed_15m": 28,
    "fear_greed_1h": 32,
    "fear_greed_4h": 40,
    "fear_greed_daily": 35
}

# ETF
"data": {
    "total_net_flow_usd": 150000000,
    "flows_by_etf": {
        "IBIT": 95000000,
        "FBTC": 42000000,
        "GBTC": -12000000,
        "ARKB": 25000000
    },
    "total_aum_usd": 110000000000
}

# ON-CHAIN
"data": {
    "exchange_inflow_btc": 15000,
    "exchange_outflow_btc": 18000,
    "exchange_netflow_btc": -3000,
    "exchange_reserves_btc": 2100000,
    "miner_position_index": 0.8,
    "sopr": 1.02,
    "mvrv_zscore": 2.1,
    "whale_transactions": [
        {"amount_btc": 500, "direction": "exchange_to_wallet", "exchange": "Binance"}
    ]
}

# PRICE
"data": {
    "price_usd": 84500,
    "volume_24h_usd": 28000000000,
    "change_24h_pct": -1.2,
    "market_cap_usd": 1670000000000
}
```

---

## LOGICA DI SCHEDULING E OTTIMIZZAZIONE TOKEN

### Strategia di scheduling a 3 livelli:

```python
# Pseudocodice per lo scheduler
SCHEDULES = {
    "conservative": {  # ~5 call/giorno, minimo consumo token
        "critical": every(5, hours),
        "high": every(12, hours),
        "medium": every(24, hours),
        "low": every(48, hours),
    },
    "standard": {  # ~25 call/giorno, buon bilanciamento
        "critical": every(2, hours),
        "high": every(4, hours),
        "medium": every(8, hours),
        "low": every(24, hours),
    },
    "aggressive": {  # ~100+ call/giorno, massima reattività
        "critical": every(30, minutes),
        "high": every(1, hours),
        "medium": every(2, hours),
        "low": every(12, hours),
    },
}
```

### Ottimizzazione token:

1. **API-first**: Usa sempre API quando disponibili (JSON strutturato, nessun parsing HTML)
2. **Delta-only reporting**: Invia a Claude solo i cambiamenti significativi, non tutti i dati
3. **Compressione dati**: Rimuovi campi ridondanti prima dell'analisi
4. **Cache intelligente**: Se un dato non è cambiato, non ri-analizzarlo
5. **Batch processing**: Raggruppa più fonti in un singolo report

### Stima consumo token per run:

| Modalità | Run/giorno | Token input/run | Token output/run | Token/giorno | Costo stimato* |
|----------|-----------|----------------|-----------------|-------------|---------------|
| Conservative | 5 | ~3,000 | ~1,500 | ~22,500 | ~$0.07 |
| Standard | 25 | ~3,000 | ~1,500 | ~112,500 | ~$0.34 |
| Aggressive | 100 | ~2,000 | ~1,000 | ~300,000 | ~$0.90 |

*Stime basate su Claude Sonnet 4.6 pricing. Se si usa Claude per analisi dei dati raccolti.

---

## REPORT OUTPUT

Ogni run produce un report strutturato:

```json
{
    "report_id": "BTC-INTEL-20260319-143000",
    "generated_at": "2026-03-19T14:30:00Z",
    "market_snapshot": {
        "price_usd": 84500,
        "change_24h_pct": -1.2,
        "fear_greed": 35,
        "fear_greed_class": "Fear"
    },
    "derivatives_overview": {
        "total_liquidations_24h": "$245M",
        "dominant_liquidation_side": "longs",
        "open_interest": "$32B",
        "funding_rate": "0.0045%",
        "key_liquidation_zones": {
            "below_price": [{"zone": "$82K-$83K", "intensity": "HIGH"}],
            "above_price": [{"zone": "$88K-$89K", "intensity": "MEDIUM"}]
        }
    },
    "institutional_flow": {
        "etf_net_flow_today": "+$150M",
        "top_inflow": "IBIT: +$95M",
        "top_outflow": "GBTC: -$12M"
    },
    "onchain_signals": {
        "exchange_netflow": "-3,000 BTC (outflow = accumulo)",
        "sopr": "1.02 (profitti leggeri)",
        "mvrv_zscore": "2.1 (zona neutrale)"
    },
    "alerts": [
        {
            "level": "WARNING",
            "message": "Cluster di liquidazione longs ad alta intensità a $82K-$83K"
        }
    ],
    "summary": "Mercato in fase di Fear con liquidazioni concentrate sui longs. Zone magnetiche principali: $82K-$83K (sotto) e $88K-$89K (sopra). ETF in inflow netto positivo (+$150M, trainato da IBIT). On-chain mostra deflusso netto dagli exchange (-3K BTC), segnale di accumulo."
}
```

---

## ISTRUZIONI PER CLAUDE CODE

### Step 1: Setup Ambiente
```
Crea il progetto con la struttura indicata sopra.
Inizializza un virtualenv Python 3.11+.
Installa le dipendenze: httpx, beautifulsoup4, lxml, playwright, schedule, loguru, pyyaml, python-dotenv, aiosqlite.
Configura playwright con chromium headless.
```

### Step 2: Implementa Scrapers (in ordine di priorità)
```
1. fear_greed.py — API Alternative.me (più semplice, test immediato)
2. coinglass.py — Web scraping con Playwright per liquidazioni, OI, funding
3. etf_flows.py — Web scraping Farside (HTML statico)
4. whale_alert.py — API Whale Alert
5. cryptoquant.py — API CryptoQuant (se API key disponibile)
6. glassnode.py — API Glassnode (se API key disponibile)
```

### Step 3: Implementa Normalizer e Storage
```
Crea il normalizer che converte i dati grezzi nello schema definito.
Implementa storage SQLite con tabelle per ogni categoria.
Aggiungi retention policy (pulizia dati vecchi).
```

### Step 4: Implementa Reporter
```
Crea il generatore di report nel formato JSON definito.
Implementa la logica di "delta detection" per evidenziare cambiamenti significativi.
Aggiungi sistema di alert basato sulle soglie configurate.
```

### Step 5: Implementa Scheduler
```
Crea lo scheduler con i 3 livelli (conservative/standard/aggressive).
Implementa graceful shutdown e error recovery.
Aggiungi retry logic con backoff esponenziale.
```

### Step 6: Testing e Deployment
```
Scrivi test per ogni scraper (mock + integration).
Configura cron job per l'avvio automatico.
Aggiungi health check e monitoring.
```

---

## GESTIONE ERRORI E RESILIENZA

```python
# Ogni scraper deve implementare:
class BaseScraper:
    max_retries: int = 3
    retry_delay_base: float = 2.0  # secondi, raddoppia ad ogni retry
    timeout: float = 30.0  # secondi

    async def scrape(self) -> dict:
        for attempt in range(self.max_retries):
            try:
                data = await self._fetch()
                validated = self._validate(data)
                return validated
            except (TimeoutError, ConnectionError) as e:
                delay = self.retry_delay_base * (2 ** attempt)
                logger.warning(f"Retry {attempt+1}/{self.max_retries} per {self.name}, attesa {delay}s")
                await asyncio.sleep(delay)
            except ValidationError as e:
                logger.error(f"Dati invalidi da {self.name}: {e}")
                return self._fallback_data()
        logger.error(f"Scraping fallito per {self.name} dopo {self.max_retries} tentativi")
        return None
```

---

## NOTE IMPORTANTI

1. **Rispettare i rate limits**: Ogni fonte ha limiti diversi. Non fare richieste più frequenti di quanto consentito.
2. **User-Agent**: Usare un User-Agent realistico per il web scraping.
3. **Rotazione IP**: Non necessaria per le frequenze proposte, ma considerare se si scala.
4. **API Keys**: Conservare in `.env`, mai nel codice o in git.
5. **Legalità**: Lo scraping di dati pubblici è generalmente consentito, ma rispettare i ToS dei siti.
6. **CoinGlass API Pro**: Valutare l'acquisto per dati più affidabili e strutturati su liquidazioni.

---

*Specifica tecnica v1.0 — 19 Marzo 2026*
