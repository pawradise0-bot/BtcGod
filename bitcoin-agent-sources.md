# Bitcoin Market Intelligence Agent — Data Sources Registry

## Project Overview

This document catalogs all data sources the automated scraping agent must monitor to build a comprehensive picture of Bitcoin market conditions. Each source is categorized by data type, with URL, specific endpoints, data points to extract, and priority level.

---

## 1. DERIVATI & LIQUIDAZIONI (Priorità: CRITICA)

### 1.1 CoinGlass — Hub Principale Derivati
| Campo | Dettaglio |
|-------|-----------|
| **URL Base** | `https://www.coinglass.com` |
| **Liquidation Heatmap** | `https://www.coinglass.com/pro/futures/LiquidationHeatMap` |
| **Liquidation Map** | `https://www.coinglass.com/pro/futures/LiquidationMap` |
| **Liquidazioni in tempo reale** | `https://www.coinglass.com/liquidations` |
| **Liquidity Heatmap (Order Book)** | `https://www.coinglass.com/LiquidityHeatmap` |
| **Open Interest** | `https://www.coinglass.com/BitcoinOpenInterest` |
| **Funding Rate** | `https://www.coinglass.com/FundingRate` |
| **Long/Short Ratio** | `https://www.coinglass.com/LongShortRatio` |
| **ETF Bitcoin** | `https://www.coinglass.com/etf/bitcoin` |
| **Fear & Greed Index** | `https://www.coinglass.com/pro/i/FearGreedIndex` |
| **API** | Disponibile (piani Pro) |

**Dati da estrarre:**
- Zone di liquidazione ad alta densità (livelli di prezzo)
- Volume liquidazioni 24h (long vs short)
- Open interest aggregato e per exchange
- Funding rate medio e per exchange
- Rapporto long/short
- ETF inflow/outflow giornalieri

---

### 1.2 Hyblock Capital — Liquidazioni Avanzate
| Campo | Dettaglio |
|-------|-----------|
| **URL** | `https://www.hyblock.co` |
| **Tipo** | Mappe di liquidità avanzate, posizionamento whale |
| **Target** | Trader professionisti |

**Dati da estrarre:**
- Livelli di liquidazione stimati
- Posizionamento whale (large players)
- Distribuzione della leva

---

### 1.3 TradingDifferent — Heatmap Multi-Asset
| Campo | Dettaglio |
|-------|-----------|
| **URL** | `https://tradingdifferent.com/dashboard/liquidation-heatmap` |
| **Tipo** | Algoritmo proprietario, dati aggregati da più liquidity provider |
| **Copertura** | Crypto, Forex, Indici, Azioni, ETF |

**Dati da estrarre:**
- Liquidation pools (zone magnetiche per il prezzo)
- Aree di rimbalzo stimate

---

### 1.4 CoinAnk — Alternativa Completa
| Campo | Dettaglio |
|-------|-----------|
| **URL Base** | `https://coinank.com` |
| **Liquidation Heatmap** | `https://coinank.com/chart/derivatives/liq-heat-map` |
| **Liquidation Map** | `https://coinank.com/chart/derivatives/liq-map` |
| **Funding Rate Heatmap** | Disponibile |
| **RSI Heatmap** | Disponibile |
| **Orderbook Depth Delta** | Disponibile |

**Dati da estrarre:**
- Heatmap di liquidazione (confronto con CoinGlass)
- Funding rate heatmap per exchange
- Orderbook depth delta

---

### 1.5 Bitcoin CounterFlow — Analisi Strutturale
| Campo | Dettaglio |
|-------|-----------|
| **URL** | `https://bitcoincounterflow.com/liquidation-heatmap/` |
| **Tipo** | Heatmap + indicatori di contesto |

**Dati da estrarre:**
- Zone di liquidazione
- Integrazione con volatilità, funding rate, open interest
- Segnali di pullback vs inversione strutturale

---

## 2. ON-CHAIN ANALYTICS (Priorità: ALTA)

### 2.1 CryptoQuant — Flussi Exchange & Miner
| Campo | Dettaglio |
|-------|-----------|
| **URL** | `https://cryptoquant.com` |
| **BTC Summary** | `https://cryptoquant.com/asset/btc/summary` |
| **API** | Disponibile (piani a pagamento) |

**Dati da estrarre:**
- Exchange inflow/outflow (depositi e prelievi BTC dagli exchange)
- Exchange reserves (BTC totali sugli exchange)
- Miner Position Index (MPI) — pressione di vendita dei miner
- Whale deposits (depositi di grande entità)
- Stablecoin flows (USDT/USDC in entrata sugli exchange = potere d'acquisto)
- Funding rate e open interest (conferma cross-data)

---

### 2.2 Glassnode — Cicli Macro & Metriche Istituzionali
| Campo | Dettaglio |
|-------|-----------|
| **URL** | `https://glassnode.com` |
| **Studio** | `https://studio.glassnode.com` |
| **ETF Net Flows** | `https://studio.glassnode.com/charts/institutions.UsSpotEtfFlowsNet?a=BTC` |
| **API** | Disponibile (piani a pagamento) |

**Dati da estrarre:**
- SOPR (Spent Output Profit Ratio) — profitto/perdita realizzato
- MVRV Z-Score — sopra/sottovalutazione
- NVT Ratio — rapporto valore di rete/transazioni
- Accumulation Trend Score (0-1)
- Long-Term Holder vs Short-Term Holder supply
- Exchange balances
- ETF Net Flows

---

### 2.3 Nansen — Smart Money Tracking
| Campo | Dettaglio |
|-------|-----------|
| **URL** | `https://nansen.ai` |
| **Tipo** | 500M+ wallet etichettati, tracking "smart money" |

**Dati da estrarre:**
- Movimenti smart money (fondi, VC, market maker)
- Accumulation/distribution per coorte
- Rotazione settoriale del capitale

---

### 2.4 Arkham Intelligence — Wallet Intelligence
| Campo | Dettaglio |
|-------|-----------|
| **URL** | `https://platform.arkhamintelligence.com` |
| **Tipo** | 800M+ etichette wallet, motore AI "Ultra" |

**Dati da estrarre:**
- Movimenti di entità note (exchange, fondi, whale)
- Alert su transazioni anomale
- KOL wallet tracking

---

### 2.5 Whale Alert — Transazioni di Grande Entità
| Campo | Dettaglio |
|-------|-----------|
| **URL** | `https://whale-alert.io` |
| **API** | Disponibile (piani free e premium) |

**Dati da estrarre:**
- Transazioni BTC superiori a X soglia
- Direzione (exchange → wallet = accumulo, wallet → exchange = potenziale vendita)
- Average Buy Profit Ratio
- HODL Time medio
- Realized Profit/Loss

---

### 2.6 Dune Analytics — Query Personalizzate
| Campo | Dettaglio |
|-------|-----------|
| **URL** | `https://dune.com` |
| **Tipo** | Query SQL su 100+ chain, 100K+ dashboard pubbliche |
| **API** | Disponibile |

**Dati da estrarre:**
- Dashboard specifiche per BTC flows
- Dati personalizzabili via query SQL

---

## 3. SENTIMENT & FEAR/GREED (Priorità: MEDIA-ALTA)

### 3.1 Alternative.me — Fear & Greed Index (Originale)
| Campo | Dettaglio |
|-------|-----------|
| **URL** | `https://alternative.me/crypto/fear-and-greed-index/` |
| **API** | `https://api.alternative.me/fng/` (GRATUITA) |

**Dati da estrarre:**
- Valore corrente (0-100)
- Classificazione (Extreme Fear / Fear / Neutral / Greed / Extreme Greed)
- Storico (ieri, settimana scorsa, mese scorso)

**Componenti del calcolo:**
- Volatilità (25%)
- Volume/Momentum (25%)
- Social Media / Twitter (15%)
- Dominance BTC (10%)
- Google Trends (10%)
- Sondaggi (15%)

---

### 3.2 CoinMarketCap Fear & Greed Index
| Campo | Dettaglio |
|-------|-----------|
| **URL** | `https://coinmarketcap.com/charts/fear-and-greed-index/` |
| **API** | `https://pro-api.coinmarketcap.com/v3/fear-and-greed/historical` |

**Dati da estrarre:**
- Valore corrente
- Price momentum top 10 crypto
- Volatilità implicita (BVIV/EVIV)
- Put/Call ratio opzioni
- Stablecoin Supply Ratio (SSR)

---

### 3.3 CFGI.io — Multi-Timeframe Fear & Greed
| Campo | Dettaglio |
|-------|-----------|
| **URL** | `https://cfgi.io/bitcoin-fear-greed-index/` |
| **Tipo** | Fear & Greed su timeframe multipli |

**Dati da estrarre:**
- Indice 15 minuti
- Indice 1 ora
- Indice 4 ore
- Indice giornaliero
- Data ultimo Extreme Fear / Extreme Greed

---

## 4. ETF FLOW & DATI ISTITUZIONALI (Priorità: ALTA)

### 4.1 Farside Investors — Riferimento ETF Flows
| Campo | Dettaglio |
|-------|-----------|
| **URL** | `https://farside.co.uk/btc/` |
| **Tipo** | Flussi netti giornalieri ETF BTC spot USA |

**Dati da estrarre:**
- Net inflow/outflow giornaliero per ETF (IBIT, FBTC, GBTC, ARKB, etc.)
- Totale aggregato giornaliero

---

### 4.2 SoSoValue — Dashboard ETF Completa
| Campo | Dettaglio |
|-------|-----------|
| **URL** | `https://sosovalue.com/assets/etf/us-btc-spot` |
| **Mobile** | `https://m.sosovalue.com/assets/etf/us-btc-spot` |

**Dati da estrarre:**
- Daily Net Inflow/Outflow per ETF
- Cumulative Total Net Inflow
- Total Value Traded
- Total ETF Net Assets
- AUM e NAV per ETF

---

### 4.3 Bitbo / Bitcoin Treasuries
| Campo | Dettaglio |
|-------|-----------|
| **ETF Flows** | `https://bitbo.io/treasuries/etf-flows/` |
| **US ETF AUM** | `https://treasuries.bitbo.io/us-etfs/` |
| **Treasuries** | `https://bitcointreasuries.com` |
| **Dashboard** | `https://charts.bitbo.io` |

**Dati da estrarre:**
- Bilanci BTC per ETF (aggiornamento giornaliero)
- Treasury aziendali (MicroStrategy, Tesla, etc.)
- Treasury di paesi (El Salvador, etc.)
- Rainbow Chart, power-law corridor

---

### 4.4 The Block — ETF Data
| Campo | Dettaglio |
|-------|-----------|
| **URL** | `https://www.theblock.co/data/crypto-markets/bitcoin-etf/spot-bitcoin-etf-flows` |

**Dati da estrarre:**
- Grafici flussi ETF giornalieri

---

### 4.5 btcetffundflow.com — Tracker Dedicato
| Campo | Dettaglio |
|-------|-----------|
| **URL** | `https://btcetffundflow.com/us` |

**Dati da estrarre:**
- Net flows real-time
- AUM per ETF spot USA e Hong Kong

---

## 5. DASHBOARD & CHARTING (Priorità: MEDIA)

### 5.1 Bitbo Charts
| Campo | Dettaglio |
|-------|-----------|
| **URL** | `https://charts.bitbo.io` |
| **Fear & Greed** | `https://charts.bitbo.io/fear-greed/` |

**Dati da estrarre:**
- Rainbow Chart
- Fear & Greed overlay su prezzo BTC
- Power-law corridor
- 350DMA × Golden Ratio
- Pi Cycle Top Indicator

---

### 5.2 Bitcoin Magazine Pro
| Campo | Dettaglio |
|-------|-----------|
| **URL** | `https://www.bitcoinmagazinepro.com/charts/` |
| **Fear & Greed** | `https://www.bitcoinmagazinepro.com/charts/bitcoin-fear-and-greed-index/` |

**Dati da estrarre:**
- Fear & Greed con overlay prezzo storico
- Metriche on-chain proprietarie

---

### 5.3 TradingView
| Campo | Dettaglio |
|-------|-----------|
| **URL** | `https://www.tradingview.com` |
| **Tipo** | Analisi tecnica, indicatori personalizzabili |

**Utilizzo:**
- Conferma tecnica dei segnali derivanti dalle altre fonti
- Pattern recognition
- Alert personalizzati

---

## 6. RIEPILOGO PRIORITÀ DI SCRAPING

| Priorità | Fonte | Frequenza Consigliata | Note |
|----------|-------|----------------------|------|
| 🔴 CRITICA | CoinGlass (Liquidations + OI + Funding) | Ogni 30 min | Hub principale |
| 🔴 CRITICA | Alternative.me Fear & Greed API | Ogni 30 min | API gratuita, leggera |
| 🟠 ALTA | CryptoQuant (Exchange flows) | Ogni 1-2 ore | Richiede API key |
| 🟠 ALTA | Farside / SoSoValue (ETF flows) | Ogni 4-6 ore | Aggiornamento giornaliero |
| 🟠 ALTA | Glassnode (SOPR, MVRV) | Ogni 4-6 ore | Metriche lente |
| 🟡 MEDIA | CoinAnk (conferma dati) | Ogni 2-4 ore | Cross-check |
| 🟡 MEDIA | CFGI.io (multi-TF sentiment) | Ogni 1 ora | Multi-timeframe |
| 🟡 MEDIA | Whale Alert | Ogni 1-2 ore | Alert grandi tx |
| 🟢 BASSA | Bitbo Charts (cicli macro) | Ogni 12-24 ore | Indicatori lenti |
| 🟢 BASSA | Bitcoin Treasuries | Ogni 24 ore | Cambia raramente |

---

## 7. NOTE SULLE API DISPONIBILI (GRATUITE)

| Fonte | Endpoint | Limiti |
|-------|----------|--------|
| Alternative.me F&G | `GET https://api.alternative.me/fng/` | Gratuita, no key |
| CoinGecko | `GET https://api.coingecko.com/api/v3/...` | 10-30 call/min free |
| CoinMarketCap | `GET https://pro-api.coinmarketcap.com/...` | 333 call/giorno free |
| CoinGlass | API Pro (a pagamento) | Vari piani |
| CryptoQuant | API (a pagamento) | Vari piani |
| Glassnode | API (free tier limitato) | Metriche base gratuite |
| Whale Alert | `GET https://api.whale-alert.io/v1/...` | 10 call/min free |

---

*Documento generato il 19 Marzo 2026 — Aggiornare periodicamente per verificare disponibilità URL e limiti API.*
