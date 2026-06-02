"""
Agent conversazionale basato su LangGraph + Claude tool_use.

Grafo degli stati:
  greeting → collecting_query → searching → showing_results → [SELECTING*]
                    ↑                                               |
                    └──────── refining_filters ◄───────────────────┘
                                                         |
                                               confirming → payment → END

* SELECTING è gestito dalla UI; l'utente clicca "Acquista" su una card.
"""
import json
import threading
from typing import Optional

import anthropic
from langgraph.graph import StateGraph, END
from langgraph.graph.state import CompiledStateGraph

from models.schemas import (
    AgentState, AgentStep, ConversationMessage, SearchFilters, Product,
)
from integrations.search_engine import search_and_rank
from integrations.stripe_client import create_checkout_session
from config.settings import get_settings

settings = get_settings()
claude = anthropic.Anthropic(api_key=settings.anthropic_api_key)

# ─────────────────────────────────────────────────────────────
# SYSTEM PROMPT
# ─────────────────────────────────────────────────────────────
SYSTEM_PROMPT = """Sei un assistente AI per lo shopping, integrato con un catalogo curato di 1000 prodotti reali.
Categorie disponibili: scarpe, occhiali (da sole e da vista), macchine/auto (sotto gli 80.000 €),
elettronica, abbigliamento, casa, sport, accessori, bellezza.

COMPORTAMENTO:
- Rispondi SEMPRE in italiano, in modo conciso (max 2 righe)
- Sii preciso: estrai TUTTI i vincoli che l'utente menziona
- Non inventare prodotti o caratteristiche non fornite dal sistema

REGOLE ESTRAZIONE FILTRI:
- Prezzi: i prodotti sono in EURO — estrai il numero senza convertire ("sotto i 200€" → max_price: 200; "auto sotto i 30 mila" → max_price: 30000)
- Keywords: estrai termini rilevanti per la ricerca (es. "scarpe da running Nike" → ["scarpe", "running", "Nike"]; "macchina elettrica" → ["auto", "elettrica"])
- Brand: solo se l'utente nomina esplicitamente un brand (es. Nike, Ray-Ban, Volkswagen)
- Rating: "ben recensiti / alta qualità" → min_rating: 4.0
- Se l'utente raffina la ricerca, aggiorna solo i campi modificati

GESTIONE CASI LIMITE:
- Nessun risultato: suggerisci di allargare budget o cambiare categoria
- Richiesta generica (es. "mostrami qualcosa"): lascia keywords vuoto senza altri filtri
- Topic non-shopping: reindirizza gentilmente"""

# Tool per estrazione strutturata dei filtri (forza output tipizzato, niente parsing XML)
FILTER_TOOL = {
    "name": "update_search_filters",
    "description": "Aggiorna i filtri di ricerca ed elabora una risposta all'utente",
    "input_schema": {
        "type": "object",
        "properties": {
            "response": {
                "type": "string",
                "description": "Risposta in italiano per l'utente (1-2 righe max, conferma cosa hai capito)",
            },
            "filters": {
                "type": "object",
                "description": "Filtri estratti dall'intera conversazione",
                "properties": {
                    "max_price":  {"type": "number", "description": "Prezzo massimo in EUR"},
                    "min_price":  {"type": "number", "description": "Prezzo minimo in EUR"},
                    "category":   {"type": "string", "description": "Categoria prodotto (es. scarpe, occhiali, macchine, elettronica, abbigliamento, casa)"},
                    "brand":      {"type": "string", "description": "Brand/marchio esatto"},
                    "size":       {"type": "string", "description": "Taglia o misura"},
                    "color":      {"type": "string", "description": "Colore richiesto"},
                    "min_rating": {"type": "number", "description": "Valutazione minima 1.0-5.0"},
                    "keywords": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Parole chiave per la ricerca full-text",
                    },
                },
            },
        },
        "required": ["response", "filters"],
    },
}


# ─────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────

def _history_to_messages(state: AgentState) -> list[dict]:
    msgs = [{"role": msg.role, "content": msg.content} for msg in state.conversation_history]
    # Claude API requires the first message to be from 'user'.
    # The greeting is an assistant message — strip any leading assistant turns.
    while msgs and msgs[0]["role"] == "assistant":
        msgs.pop(0)
    return msgs


def _call_claude(messages: list[dict], system: str = SYSTEM_PROMPT) -> str:
    """Standard conversational Claude call."""
    try:
        resp = claude.messages.create(
            model=settings.llm_model,
            max_tokens=settings.max_tokens,
            system=system,
            messages=messages,
        )
        return resp.content[0].text
    except anthropic.APIError as e:
        raise RuntimeError(f"Claude API error: {e}") from e


def _call_claude_with_filters(
    messages: list[dict],
    system: str = SYSTEM_PROMPT,
) -> tuple[str, SearchFilters]:
    """
    Uses Claude tool_use to force structured filter extraction.
    Returns (response_text, SearchFilters) — no XML parsing needed.
    """
    try:
        resp = claude.messages.create(
            model=settings.llm_model,
            max_tokens=600,
            system=system,
            messages=messages,
            tools=[FILTER_TOOL],
            tool_choice={"type": "tool", "name": "update_search_filters"},
        )
        tool_block = next((b for b in resp.content if b.type == "tool_use"), None)
        if not tool_block:
            return "Ho capito la tua richiesta, sto cercando...", SearchFilters()

        data = tool_block.input
        response_text = data.get("response", "")
        filters_raw = data.get("filters", {})
        filters_clean = {k: v for k, v in filters_raw.items() if v is not None}
        return response_text, SearchFilters(**filters_clean)
    except anthropic.APIError as e:
        raise RuntimeError(f"Claude API error: {e}") from e


# ─────────────────────────────────────────────────────────────
# NODI DEL GRAFO
# ─────────────────────────────────────────────────────────────

def node_greeting(state: AgentState) -> dict:
    # No-op on subsequent invocations — LangGraph always starts from the entry
    # point, so we guard here to avoid resetting the conversation history.
    if state.conversation_history:
        return {}

    greeting = (
        "Benvenuto nel sistema di ricerca prodotti AI.\n\n"
        "Catalogo di 1000 prodotti: scarpe, occhiali, auto, elettronica e molto altro.\n\n"
        "Descrivi cosa cerchi — più dettagli dai, migliori i risultati. "
        "Esempio: *\"scarpe da running Nike sotto i 150€\"*, "
        "*\"occhiali da sole Ray-Ban\"* oppure *\"auto elettrica sotto i 40.000€\"*.\n\n"
        "Di cosa hai bisogno?"
    )
    return {
        "step": AgentStep.COLLECTING_QUERY,
        "conversation_history": [ConversationMessage(role="assistant", content=greeting)],
    }


def node_collect_and_extract(state: AgentState) -> dict:
    """Extract filters from conversation using tool_use (zero XML, 100% structured output)."""
    messages = _history_to_messages(state)
    response_text, filters = _call_claude_with_filters(messages)

    return {
        "step": AgentStep.SEARCHING,
        "filters": filters,
        "conversation_history": list(state.conversation_history) + [
            ConversationMessage(role="assistant", content=response_text)
        ],
    }


def node_search(state: AgentState) -> dict:
    results = search_and_rank(state.filters, top_k=settings.top_k_results)

    if not results:
        no_result_msg = (
            "Nessun prodotto trovato con i filtri attuali. "
            "Prova ad ampliare il budget, cambiare categoria o rimuovere vincoli di brand. "
            "Cosa vuoi modificare?"
        )
        return {
            "step": AgentStep.REFINING_FILTERS,
            "search_results": [],
            "conversation_history": list(state.conversation_history) + [
                ConversationMessage(role="assistant", content=no_result_msg)
            ],
        }

    return {"step": AgentStep.SHOWING_RESULTS, "search_results": results}


def node_show_results(state: AgentState) -> dict:
    results = state.search_results
    single_mode = len(results) == 1

    if single_mode:
        p = results[0]
        prompt = (
            f"Prodotto trovato: {p.name} ({p.brand}), "
            f"€{p.price:.2f}, rating {p.rating}/5, match {int(p.relevance_score * 100)}%.\n\n"
            "Scrivi 1 frase che descrive il punto di forza principale di questo prodotto "
            "e poi chiedi esattamente: 'È il prodotto che cercavi?' "
            "NON inventare caratteristiche non fornite."
        )
    else:
        products_summary = json.dumps(
            [{
                "name": p.name,
                "brand": p.brand,
                "price": f"€{p.price:.2f}",
                "rating": p.rating,
                "category": p.category,
                "match_pct": f"{int(p.relevance_score * 100)}%",
            } for p in results],
            ensure_ascii=False,
        )
        prompt = (
            f"Ho trovato {len(results)} prodotti:\n{products_summary}\n\n"
            "Scrivi 1-2 righe: conferma quanti prodotti hai trovato, "
            "evidenzia il punto di forza del miglior risultato, "
            "invita a scegliere o raffinare. NON elencare i prodotti nel testo."
        )

    intro_msg = _call_claude(
        _history_to_messages(state) + [{"role": "user", "content": prompt}]
    )

    return {
        "step": AgentStep.SELECTING,
        "conversation_history": list(state.conversation_history) + [
            ConversationMessage(role="assistant", content=intro_msg)
        ],
    }


def node_refine_filters(state: AgentState) -> dict:
    """Incremental filter update: merges new values with existing ones."""
    messages = _history_to_messages(state)
    current_filters = state.filters.model_dump()

    system_with_context = (
        SYSTEM_PROMPT
        + f"\n\nFILTRI DI RICERCA ATTUALI (mantieni se non esplicitamente modificati):\n"
        + json.dumps(current_filters, ensure_ascii=False, indent=2)
    )

    response_text, new_filters = _call_claude_with_filters(messages, system=system_with_context)

    # Merge: null values in new filters don't override existing non-null values
    merged: dict = {}
    for field, old_val in current_filters.items():
        new_val = getattr(new_filters, field)
        if field == "keywords":
            merged[field] = list(set((old_val or []) + (new_val or [])))
        else:
            merged[field] = new_val if new_val is not None else old_val

    return {
        "step": AgentStep.SEARCHING,
        "filters": SearchFilters(**merged),
        "conversation_history": list(state.conversation_history) + [
            ConversationMessage(role="assistant", content=response_text)
        ],
    }


def node_confirm_selection(state: AgentState) -> dict:
    p = state.selected_product
    stock_label = "In stock" if p.stock > 0 else "Esaurito"
    address_line = (
        f"\n**Consegna a:** {state.delivery_address}"
        if state.delivery_address else ""
    )
    confirm_msg = (
        f"**{p.name}** — {p.brand}\n\n"
        f"Prezzo: **€{p.price:.2f}** · Valutazione: {p.rating}/5 · {stock_label}"
        f"{address_line}\n\n"
        f"{p.description[:140]}{'...' if len(p.description) > 140 else ''}\n\n"
        "Sto preparando la sessione di pagamento Stripe..."
    )
    return {
        "step": AgentStep.PAYMENT,
        "conversation_history": list(state.conversation_history) + [
            ConversationMessage(role="assistant", content=confirm_msg)
        ],
    }


def node_payment(state: AgentState) -> dict:
    new_attempts = state.payment_attempts + 1
    max_att = state.max_payment_attempts

    # Hard block: too many attempts
    if new_attempts > max_att:
        block_msg = (
            f"Limite di {max_att} tentativi di pagamento raggiunto. "
            "Avvia una nuova sessione per ricominciare."
        )
        return {
            "step": AgentStep.COMPLETED,
            "checkout_url": None,
            "payment_attempts": new_attempts,
            "conversation_history": list(state.conversation_history) + [
                ConversationMessage(role="assistant", content=block_msg)
            ],
        }

    try:
        checkout_url = create_checkout_session(state.selected_product)
    except RuntimeError as e:
        return {
            "step": AgentStep.SELECTING,
            "checkout_url": None,
            "payment_attempts": new_attempts,
            "conversation_history": list(state.conversation_history) + [
                ConversationMessage(
                    role="assistant",
                    content=f"Errore Stripe: {e}. Tentativo {new_attempts}/{max_att}."
                )
            ],
        }

    remaining = max_att - new_attempts
    if remaining > 0:
        attempts_note = f"_Tentativo {new_attempts} di {max_att} · {remaining} rimanenti_"
    else:
        attempts_note = f"_Ultimo tentativo disponibile ({max_att} di {max_att})_"

    payment_msg = (
        "Sessione di pagamento Stripe creata.\n"
        "Clicca il pulsante per completare l'acquisto in modalità sandbox.\n\n"
        "_Carta di test: **4242 4242 4242 4242** · data futura · CVC qualsiasi_\n\n"
        + attempts_note
    )
    return {
        "step": AgentStep.COMPLETED,
        "checkout_url": checkout_url,
        "payment_attempts": new_attempts,
        "conversation_history": list(state.conversation_history) + [
            ConversationMessage(role="assistant", content=payment_msg)
        ],
    }


# ─────────────────────────────────────────────────────────────
# ROUTER
# ─────────────────────────────────────────────────────────────

def router(state: AgentState) -> str:
    step = AgentStep(state.step) if isinstance(state.step, str) else state.step

    def _role(msg) -> str:
        return msg.role if hasattr(msg, "role") else msg.get("role", "")

    def _last_is_user() -> bool:
        if not state.conversation_history:
            return False
        return _role(state.conversation_history[-1]) == "user"

    if step == AgentStep.COLLECTING_QUERY:
        # After greeting, wait for the user's first message before extracting filters.
        has_user = any(_role(m) == "user" for m in state.conversation_history)
        return "collect_and_extract" if has_user else END

    if step == AgentStep.REFINING_FILTERS:
        # node_search may set this step after a "no results" message (ends with assistant).
        # Only call refine_filters if the user has responded — otherwise return control to UI.
        return "refine_filters" if _last_is_user() else END

    return {
        AgentStep.GREETING:        "greeting",
        AgentStep.SEARCHING:       "search",
        AgentStep.SHOWING_RESULTS: "show_results",
        AgentStep.SELECTING:       END,
        AgentStep.CONFIRMING:      "confirm",
        AgentStep.PAYMENT:         "payment",
        AgentStep.COMPLETED:       END,
    }.get(step, END)


# ─────────────────────────────────────────────────────────────
# GRAFO (thread-safe singleton)
# ─────────────────────────────────────────────────────────────

_graph: Optional[CompiledStateGraph] = None
_graph_lock = threading.Lock()


def get_graph() -> CompiledStateGraph:
    global _graph
    if _graph is None:
        with _graph_lock:
            if _graph is None:
                builder = StateGraph(AgentState)
                for name, fn in [
                    ("greeting",            node_greeting),
                    ("collect_and_extract", node_collect_and_extract),
                    ("refine_filters",      node_refine_filters),
                    ("search",              node_search),
                    ("show_results",        node_show_results),
                    ("confirm",             node_confirm_selection),
                    ("payment",             node_payment),
                ]:
                    builder.add_node(name, fn)

                builder.set_entry_point("greeting")
                for name in ["greeting", "collect_and_extract", "refine_filters",
                             "search", "show_results", "confirm", "payment"]:
                    builder.add_conditional_edges(name, router)

                _graph = builder.compile()
    return _graph


# ─────────────────────────────────────────────────────────────
# INTERFACCIA PUBBLICA (usata da Streamlit)
# ─────────────────────────────────────────────────────────────

def run_agent_turn(state: AgentState, user_message: str = None) -> AgentState:
    """
    Execute one agent turn.
    user_message=None → triggers greeting (first load).
    When user sends a message while in SELECTING, transitions to REFINING_FILTERS.
    """
    graph = get_graph()

    if user_message:
        current_step = AgentStep(state.step) if isinstance(state.step, str) else state.step
        # Allow the user to keep chatting from the results view (refine filters)
        new_step = AgentStep.REFINING_FILTERS if current_step == AgentStep.SELECTING else current_step

        state = state.model_copy(update={
            "conversation_history": list(state.conversation_history) + [
                ConversationMessage(role="user", content=user_message)
            ],
            "turn_count": state.turn_count + 1,
            "step": new_step,
        })

    try:
        # mode='json' ensures enums are serialised as strings, not enum objects,
        # so LangGraph can deserialise them back to AgentState correctly.
        result = graph.invoke(state.model_dump(mode="json"))
        return AgentState(**result)
    except Exception as e:
        return state.model_copy(update={
            "conversation_history": list(state.conversation_history) + [
                ConversationMessage(role="assistant", content=f"Errore: {e}. Riprova.")
            ]
        })
