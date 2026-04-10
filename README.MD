# TalkToFRED — Conversational BI for Federal Reserve Economic Data

## Hackathon Submission Report

---

## Problem Statement

Financial intelligence is traditionally locked behind expensive platforms like Bloomberg Terminal ($24,000/year) and requires SQL expertise to query economic datasets. Business users, analysts, and executives need a way to ask plain-English questions about interest rates, inflation, unemployment, and exchange rates — and get instant, chart-backed, AI-summarized answers without writing a single line of SQL.

---

## Solution Overview

**TalkToFRED** is a fully Snowflake-native Conversational BI application that turns natural language questions into real-time economic insights. It combines:

- **Cortex Analyst** for natural language to SQL translation
- **A semantic model (YAML)** that maps economic concepts to database columns
- **Cortex COMPLETE()** for LLM-powered executive narrative generation
- **Streamlit in Snowflake** for an interactive chat-based UI with smart visualizations

**Zero external APIs. Zero data ingestion. 100% Snowflake-native.**

---

## Approach

### Idea
Rather than building a traditional dashboard with static charts, we built a **conversational interface** where users simply ask questions like "What is the current Federal Funds Rate?" or "Compare mortgage rates vs Fed Funds Rate over 5 years" and receive:
1. The correct SQL (auto-generated)
2. An intelligent chart (auto-selected based on data shape)
3. An AI-written executive summary (via Cortex COMPLETE)

### Why This Approach?
- **No ETL needed** — data is already in Snowflake via Marketplace shared databases
- **No SQL expertise needed** — Cortex Analyst translates natural language to SQL
- **Self-service** — business users get answers in seconds, not days
- **Auditable** — every answer shows the SQL that produced it

---

## Architecture

![](/imgs/talktofred_architecture.png)

<!-- ```
Snowflake Marketplace
    ├── FRED (Federal Reserve Economic Data) — 77M+ rows, 499K+ series
    └── Federal Exchange Rates — 100+ currencies, daily since 2004
            │
            ▼
    Semantic Model (YAML on @HACKATHON.PUBLIC.CORTEX_STAGE)
    ├── Dimensions: series_id, series_name, units, frequency
    ├── Measures: value (avg), latest_value (max)
    ├── Filters: 7 named filters (DFF, CPIAUCSL, UNRATE, DGS10, T10Y2Y, MORTGAGE30US, USRECD)
    └── Verified Queries: 5 pre-built SQL templates
            │
            ▼
    Cortex Analyst API (/api/v2/cortex/analyst/message)
    ├── Receives natural language question
    ├── Maps to semantic model
    └── Generates optimized SQL
            │
            ▼
    Snowflake Query Engine (HACKATHON_WH)
    └── Executes generated SQL, returns DataFrame
            │
            ├──▶ Cortex COMPLETE('mistral-large2') → Executive narrative
            │
            ▼
    Streamlit App (HACKATHON.PUBLIC.FRED_ECONOMIC_ANALYST)
    ├── Chat interface with conversation history
    ├── Smart chart selection (line, area, bar, donut) via Altair
    ├── Data table view
    ├── LLM Summarization panel
    ├── SQL transparency (expandable)
    └── HTML export (chat + charts + data + narratives)
            │
            ▼
        End User
``` -->


---

## Implementation Details

### 1. Semantic Model (Block 1)
- Created `fred_semantic_model.yaml` covering two tables:
  - **FRED_OBSERVATIONS**: 7 economic indicators with filters, synonyms, and verified queries
  - **EXCHANGE_RATES**: 6 major currency pairs (EUR, GBP, JPY, CNY, CAD, INR)
- Uploaded to `@HACKATHON.PUBLIC.CORTEX_STAGE`
- Synonyms (e.g., "rate", "reading", "indicator") ensure natural language maps correctly

### 2. Query Validation (Block 2)
- Tested 15 diverse natural language queries spanning both tables
- **15/15 passed** — Cortex Analyst correctly identified the right table, applied correct filters, and generated valid SQL
- Query types tested: point-in-time lookups, time-series trends, multi-series comparisons, aggregations, period filtering

### 3. Streamlit Application (Block 3)
**Key features:**
- **`_snowflake.send_snow_api_request()`** for native Cortex Analyst API calls (no external HTTP)
- **Smart chart engine**: Detects data shape and auto-selects chart type:
  - Date + values → Area chart with interactive zoom
  - Date + multiple series → Multi-line chart with color legend
  - Year + values → Bar chart
  - Categories (≤10) → Donut chart
  - Categories (≤30) → Horizontal bar chart
- **All charts use Altair** with labeled axes, tooltips, and interactivity
- **LLM Summarization**: Sends query results to `SNOWFLAKE.CORTEX.COMPLETE('mistral-large2')` for 2-3 sentence executive summaries
- **HTML Export**: Downloads full chat history as an interactive HTML file with embedded Vega-Lite charts, SQL blocks, data tables, and narratives
- **Conversation memory**: Multi-turn chat with full context

### 4. Documentation Notebook (Block 4)
- `/FRED_Economic_Intelligence.ipynb` with 6 cells:
  - Problem statement, data sources, 2 SQL verification queries, design decisions, 15-query test log

---

## Key Artifacts

| Artifact | Location |
|----------|----------|
| Semantic Model | `@HACKATHON.PUBLIC.CORTEX_STAGE/fred_semantic_model.yaml` |
| Streamlit App | `HACKATHON.PUBLIC.FRED_ECONOMIC_ANALYST` |
| Documentation Notebook | `/FRED_Economic_Intelligence.ipynb` |
| Warehouse | `HACKATHON_WH` |

---

## What Makes This Unique

| Feature | Benefit |
|---------|---------|
| **Zero ingestion** | Marketplace data is live — no pipelines to maintain |
| **Conversational, not dashboard** | Users ask what they need, not hunt through tabs |
| **LLM narratives** | Non-technical users get plain-English insights |
| **Full transparency** | Every answer shows the SQL — auditable and trustworthy |
| **Exportable** | Download entire conversations as interactive HTML |
| **Smart visualizations** | Charts adapt to data shape — no manual configuration |
| **100% Snowflake-native** | No external APIs, services, or infrastructure |

## Natural Language Query Results

![](/imgs/query_1.jpeg)
![](/imgs/query_2.jpeg)
![](/imgs/query_3.jpeg)
![](/imgs/query_4.jpeg)
![](/imgs/query_5.jpeg)
![](/imgs/query_6.jpeg)
![](/imgs/query_7.jpeg)
![](/imgs/query_8.jpeg)
![](/imgs/query_9.jpeg)
![](/imgs/query_10.jpeg)
![](/imgs/query_11.jpeg)
![](/imgs/query_12.jpeg)
![](/imgs/query_13.jpeg)
![](/imgs/query_14.jpeg)
![](/imgs/query_15.jpeg)