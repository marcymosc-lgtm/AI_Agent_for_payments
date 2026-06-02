# AI Shopping Agent — Livello 2

Agente conversazionale di shopping con ricerca multi-filtro, memoria multi-turn e pagamento Stripe.

## Stack

| Layer | Tecnologia |
|---|---|
| LLM | Claude (Anthropic) via `claude-sonnet-4-20250514` |
| Agent Framework | LangGraph (StateGraph) |
| Payment | Stripe Checkout (sandbox) |
| Search | Scoring engine custom su catalogo JSON |
| UI | Streamlit |
| Models | Pydantic v2 |
| Config | pydantic-settings + dotenv |

## Struttura

```
shopping_agent/
├── agent/
│   └── agent.py           # Grafo LangGraph + nodi + router
├── config/
│   └── settings.py        # Pydantic settings
├── integrations/
│   ├── search_engine.py   # Scoring multi-criterio sul catalogo
│   └── stripe_client.py   # Checkout Session + PaymentIntent
├── models/
│   └── schemas.py         # AgentState, Product, SearchFilters, ...
├── ui/
│   └── streamlit_app.py   # UI dark luxury + gestione sessione
├── products.json          # Catalogo mock 25 prodotti
├── requirements.txt
└── .env.example
```

## Setup (5 minuti)

```bash
# 1. Clone / copia il progetto
cd shopping_agent

# 2. Virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 3. Installa dipendenze
pip install -r requirements.txt

# 4. Configura le API keys
cp .env.example .env
# Edita .env con le tue chiavi Anthropic e Stripe (sandbox)

# 5. Avvia l'app
cd ui
streamlit run streamlit_app.py
```

## Flusso dell'Agente (Grafo LangGraph)

```
[greeting] ──→ [collect_and_extract] ──→ [search]
                       ↑                     │
                       │                     ↓
              [refine_filters] ←── [show_results] ──→ [SELECTING*]
                                                           │
                                                           ↓ (utente sceglie)
                                              [confirm] ──→ [payment] ──→ END
```

`*` SELECTING è gestito dalla UI Streamlit, non da un nodo del grafo.

## Grafo degli Stati (AgentState)

```python
class AgentState(BaseModel):
    step: AgentStep                          # step corrente del grafo
    conversation_history: List[Message]      # memoria multi-turn completa
    raw_query: str                           # query originale utente
    filters: SearchFilters                   # filtri estratti e mergiati
    search_results: List[Product]            # top-K prodotti trovati
    selected_product: Optional[Product]      # prodotto scelto dall'utente
    checkout_url: Optional[str]              # URL Stripe Checkout
    turn_count: int                          # numero turni conversazione
```

## Scoring Algorithm (search_engine.py)

Il ranking è multi-criterio con pesi configurabili:

| Criterio | Peso | Note |
|---|---|---|
| Keyword matching | 40% | Match su nome, desc, tags, brand |
| Filtro prezzo | 20% | Fuori budget → score 0 (scartato) |
| Brand match | 15% | Exact/partial match |
| Rating | 15% | Normalizzato 1-5 → 0-1 |
| Taglia | 5% | Match taglia richiesta |
| Colore | 5% | Match colore richiesto |

## Stripe Sandbox — Carte di Test

| Numero carta | Risultato |
|---|---|
| 4242 4242 4242 4242 | ✅ Pagamento riuscito |
| 4000 0000 0000 9995 | ❌ Carta rifiutata |
| 4000 0025 0000 3155 | 🔐 Richiede 3D Secure |

Data scadenza: qualsiasi data futura · CVC: qualsiasi 3 cifre

## Roadmap Livello 3

- [ ] Amazon Product Advertising API reale (sostituisce JSON mock)
- [ ] Autenticazione utente (Supabase o Auth0)
- [ ] Persistenza ordini su PostgreSQL
- [ ] Dashboard ordini e storico acquisti
- [ ] Raccomandazioni personalizzate su storico
- [ ] Zalando Partner API
- [ ] Webhook Stripe per conferma pagamento real-time
- [ ] Deploy su Railway / Fly.io
