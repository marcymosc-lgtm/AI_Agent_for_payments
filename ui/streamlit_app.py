"""
AI Shopping Lab — Tech University UI
Accademia IT · Dipartimento di Intelligenza Artificiale Applicata
"""
import sys
import os
import re
import urllib.parse
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
from agent.agent import run_agent_turn
from models.schemas import AgentState, AgentStep, Product
from integrations.api_client import get_api_status

st.set_page_config(
    page_title="AI Shopping Lab — Accademia IT",
    page_icon="◈",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ─────────────────────────────────────────────────────────────
# CONSTANTS
# ─────────────────────────────────────────────────────────────
SAVED_ADDRESS = "Via Roma 1, 00100 Roma, Italia"

# Carta di test Stripe (sandbox) — usata sia nel widget di pagamento
# sia mostrata nel pannello "Parametri Sessione".
CARD_NUMBER = "4242 4242 4242 4242"
CARD_EXPIRY = "12 / 30"
CARD_CVC = "123"

# ─────────────────────────────────────────────────────────────
# DESIGN SYSTEM — Tech University Dark
# ─────────────────────────────────────────────────────────────
st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;600&family=IBM+Plex+Sans:wght@300;400;500;600&display=swap');

  :root {
    --bg:          #0d1117;
    --surface:     #161b22;
    --surface2:    #21262d;
    --surface3:    #2d333b;
    --blue:        #2f81f7;
    --blue-dim:    #1f6feb;
    --blue-glow:   rgba(47,129,247,0.15);
    --cyan:        #39c5cf;
    --green:       #3fb950;
    --yellow:      #d29922;
    --red:         #f85149;
    --purple:      #bc8cff;
    --text:        #e6edf3;
    --text-muted:  #8b949e;
    --text-dim:    #484f58;
    --border:      #30363d;
    --border-blue: #1f6feb;
    --mono:        'IBM Plex Mono', monospace;
    --sans:        'IBM Plex Sans', system-ui, sans-serif;
  }

  html, body, .stApp { background: var(--bg) !important; color: var(--text) !important; font-family: var(--sans); }
  #MainMenu, footer, header { visibility: hidden; }
  .block-container { padding: 0 1.5rem 2rem !important; max-width: 1400px !important; }
  section[data-testid="stSidebar"] { display: none !important; }

  /* ── HEADER ── */
  .lab-header {
    border-bottom: 1px solid var(--border);
    padding: 1.2rem 0 1rem;
    margin-bottom: 1.5rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 0.5rem;
  }
  .lab-logo {
    font-family: var(--mono);
    font-size: 1.15rem;
    font-weight: 600;
    color: var(--blue);
    letter-spacing: 0.05em;
  }
  .lab-logo span { color: var(--text-muted); font-weight: 400; }
  .lab-subtitle {
    font-family: var(--mono);
    font-size: 0.7rem;
    color: var(--text-dim);
    letter-spacing: 0.12em;
    text-transform: uppercase;
  }
  .header-badges { display: flex; gap: 0.5rem; align-items: center; flex-wrap: wrap; }
  .badge {
    font-family: var(--mono);
    font-size: 0.62rem;
    font-weight: 600;
    padding: 0.2rem 0.55rem;
    border-radius: 4px;
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }
  .badge-beta   { background: rgba(210,153,34,0.15); border: 1px solid var(--yellow); color: var(--yellow); }
  .badge-live   { background: rgba(63,185,80,0.12);  border: 1px solid var(--green);  color: var(--green); }
  .badge-offline{ background: rgba(248,81,73,0.12);  border: 1px solid var(--red);    color: var(--red); }
  .badge-model  { background: rgba(47,129,247,0.12); border: 1px solid var(--blue);   color: var(--blue); }

  /* ── SECTION LABELS ── */
  .section-label {
    font-family: var(--mono);
    font-size: 0.65rem;
    font-weight: 600;
    color: var(--text-dim);
    letter-spacing: 0.18em;
    text-transform: uppercase;
    margin-bottom: 0.75rem;
    padding-bottom: 0.4rem;
    border-bottom: 1px solid var(--border);
  }

  /* ── CHAT ── */
  .chat-box {
    min-height: 280px;
    max-height: 420px;
    overflow-y: auto;
    padding: 0.5rem 0 1rem;
    margin-bottom: 0.75rem;
  }
  .msg-row { display: flex; gap: 0.6rem; margin-bottom: 0.9rem; align-items: flex-start; }
  .msg-row.user-row { flex-direction: row-reverse; }

  .msg-tag {
    font-family: var(--mono);
    font-size: 0.6rem;
    font-weight: 600;
    padding: 0.18rem 0.45rem;
    border-radius: 3px;
    white-space: nowrap;
    margin-top: 0.15rem;
    flex-shrink: 0;
  }
  .tag-agent { background: var(--blue-glow); border: 1px solid var(--border-blue); color: var(--blue); }
  .tag-user  { background: rgba(188,140,255,0.1); border: 1px solid rgba(188,140,255,0.4); color: var(--purple); }

  .msg-bubble {
    padding: 0.65rem 1rem;
    border-radius: 8px;
    font-size: 0.88rem;
    line-height: 1.65;
    max-width: 82%;
  }
  .bubble-agent { background: var(--surface); border: 1px solid var(--border); color: var(--text); border-top-left-radius: 2px; }
  .bubble-user  { background: var(--surface2); border: 1px solid var(--border); color: var(--text); border-top-right-radius: 2px; }

  /* ── PRODUCT CARDS ── */
  .product-grid { display: flex; gap: 0.75rem; flex-wrap: wrap; margin-top: 0.75rem; }
  .product-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-top: 2px solid var(--blue-dim);
    border-radius: 8px;
    width: 172px;
    flex-shrink: 0;
    overflow: hidden;
    transition: border-color 0.15s;
  }
  .product-card:hover { border-color: var(--blue); border-top-color: var(--blue); }
  .product-img {
    width: 100%;
    height: 130px;
    object-fit: cover;
    background: var(--surface2);
    display: block;
  }
  .product-body { padding: 0.65rem; }
  .product-score {
    font-family: var(--mono);
    font-size: 0.6rem;
    font-weight: 600;
    color: var(--cyan);
    letter-spacing: 0.05em;
    margin-bottom: 0.3rem;
  }
  .product-cat {
    font-family: var(--mono);
    font-size: 0.58rem;
    color: var(--text-dim);
    text-transform: uppercase;
    letter-spacing: 0.1em;
    margin-bottom: 0.15rem;
  }
  .product-name {
    font-size: 0.8rem;
    font-weight: 600;
    color: var(--text);
    line-height: 1.3;
    margin-bottom: 0.2rem;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }
  .product-brand { font-size: 0.7rem; color: var(--blue); margin-bottom: 0.4rem; }
  .product-price {
    font-family: var(--mono);
    font-size: 1rem;
    font-weight: 600;
    color: var(--text);
    margin-bottom: 0.15rem;
  }
  .product-rating { font-size: 0.7rem; color: var(--text-muted); }

  /* ── FILTERS CHIPS ── */
  .filter-chips { display: flex; flex-wrap: wrap; gap: 0.35rem; margin: 0.5rem 0 1rem; }
  .chip {
    font-family: var(--mono);
    font-size: 0.65rem;
    padding: 0.2rem 0.6rem;
    border-radius: 20px;
    background: var(--surface2);
    border: 1px solid var(--border);
    color: var(--text-muted);
  }
  .chip b { color: var(--cyan); }

  /* ── SESSION PANEL ── */
  .session-panel {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 1rem;
    font-family: var(--mono);
    font-size: 0.72rem;
  }
  .panel-row { display: flex; justify-content: space-between; margin-bottom: 0.4rem; color: var(--text-muted); }
  .panel-row span:last-child { color: var(--text); }
  .panel-divider { border: none; border-top: 1px solid var(--border); margin: 0.6rem 0; }

  /* ── ADDRESS PANEL ── */
  .address-panel {
    background: var(--surface);
    border: 1px solid var(--border-blue);
    border-radius: 10px;
    padding: 1.8rem 1.5rem;
    text-align: center;
    max-width: 480px;
    margin: 1rem auto;
  }
  .address-box {
    background: var(--surface2);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 0.85rem 1.1rem;
    margin: 1rem 0;
    text-align: left;
  }
  .address-label {
    font-family: var(--mono);
    font-size: 0.58rem;
    color: var(--text-dim);
    text-transform: uppercase;
    letter-spacing: 0.14em;
    margin-bottom: 0.4rem;
  }
  .address-value {
    font-size: 0.88rem;
    color: var(--text);
    font-weight: 500;
  }

  /* ── PAYMENT ── */
  .payment-panel {
    background: var(--surface);
    border: 1px solid var(--blue-dim);
    border-radius: 10px;
    padding: 2rem 1.5rem;
    text-align: center;
    max-width: 480px;
    margin: 1rem auto;
  }
  .payment-label {
    font-family: var(--mono);
    font-size: 0.65rem;
    color: var(--text-dim);
    text-transform: uppercase;
    letter-spacing: 0.15em;
    margin-bottom: 0.5rem;
  }
  .payment-amount {
    font-family: var(--mono);
    font-size: 2.8rem;
    font-weight: 600;
    color: var(--text);
    margin-bottom: 0.3rem;
  }
  .payment-product { font-size: 0.9rem; color: var(--text-muted); margin-bottom: 0.8rem; }
  .stripe-tag {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    background: rgba(99,91,255,0.12);
    border: 1px solid rgba(99,91,255,0.4);
    border-radius: 6px;
    padding: 0.3rem 0.8rem;
    font-family: var(--mono);
    font-size: 0.7rem;
    color: #a89fff;
    margin-bottom: 0.8rem;
  }

  /* ── CARD WIDGET ── */
  .card-widget {
    background: linear-gradient(135deg, #1a2035 0%, #252d45 100%);
    border: 1px solid rgba(47,129,247,0.4);
    border-radius: 12px;
    padding: 1.1rem 1.3rem;
    margin: 0.9rem 0;
    text-align: left;
    font-family: 'IBM Plex Mono', monospace;
    position: relative;
    overflow: hidden;
  }
  .card-widget::before {
    content: '';
    position: absolute;
    top: -30px; right: -30px;
    width: 100px; height: 100px;
    border-radius: 50%;
    background: rgba(47,129,247,0.08);
  }
  .card-chip {
    font-size: 0.58rem;
    color: rgba(230,237,243,0.45);
    text-transform: uppercase;
    letter-spacing: 0.14em;
    margin-bottom: 0.55rem;
  }
  .card-number {
    font-size: 1.05rem;
    letter-spacing: 0.18em;
    color: #e6edf3;
    margin-bottom: 0.55rem;
  }
  .card-footer {
    display: flex;
    gap: 2rem;
    align-items: center;
  }
  .card-field-label { font-size: 0.52rem; color: rgba(230,237,243,0.4); text-transform: uppercase; letter-spacing: 0.1em; }
  .card-field-value { font-size: 0.8rem; color: rgba(230,237,243,0.75); }
  .card-badge {
    margin-left: auto;
    font-size: 0.65rem;
    background: rgba(63,185,80,0.15);
    border: 1px solid rgba(63,185,80,0.35);
    border-radius: 4px;
    padding: 0.15rem 0.45rem;
    color: #3fb950;
  }

  /* ── SUCCESS ── */
  .success-panel {
    background: rgba(63,185,80,0.06);
    border: 1px solid var(--green);
    border-radius: 12px;
    padding: 2.5rem 2rem;
    text-align: center;
    max-width: 520px;
    margin: 2rem auto;
  }
  .success-icon { font-size: 3rem; margin-bottom: 0.5rem; }
  .success-panel h2 { font-family: var(--mono); color: var(--green); font-size: 1.7rem; margin: 0 0 0.3rem; }
  .success-panel .product-line { font-weight: 600; color: var(--text); font-size: 1rem; margin: 0.6rem 0 0.2rem; }
  .success-panel .brand-line { color: var(--text-muted); font-size: 0.85rem; margin-bottom: 0.6rem; }
  .success-address {
    background: var(--surface2);
    border-radius: 6px;
    padding: 0.55rem 0.9rem;
    font-family: var(--mono);
    font-size: 0.72rem;
    color: var(--text-muted);
    margin: 0.8rem 0 1rem;
    text-align: left;
  }
  .success-note { font-size: 0.78rem; color: var(--text-muted); }
  .success-fine { font-family: var(--mono); font-size: 0.65rem; color: var(--text-dim); margin-top: 0.6rem; }

  /* ── STREAMLIT OVERRIDES ── */
  div[data-testid="stChatInput"] > div {
    background: #ffffff !important;
    border: 1px solid #d0d7de !important;
    border-radius: 8px !important;
  }
  div[data-testid="stChatInput"] textarea,
  div[data-testid="stChatInput"] input {
    font-family: var(--sans) !important;
    font-size: 0.88rem !important;
    color: #111111 !important;
    background: #ffffff !important;
    caret-color: #111111 !important;
  }
  div[data-testid="stChatInput"] textarea::placeholder {
    color: #6e7681 !important;
  }
  .stTextInput input {
    background: var(--surface2) !important;
    color: var(--text) !important;
    border: 1px solid var(--border) !important;
    border-radius: 6px !important;
    font-family: var(--mono) !important;
    font-size: 0.82rem !important;
  }
  .stTextInput input:focus {
    border-color: var(--blue) !important;
    box-shadow: 0 0 0 2px var(--blue-glow) !important;
  }
  .stButton > button {
    background: var(--blue-dim) !important;
    color: white !important;
    border: none !important;
    border-radius: 6px !important;
    font-family: var(--mono) !important;
    font-size: 0.72rem !important;
    font-weight: 600 !important;
    letter-spacing: 0.05em !important;
    transition: background 0.15s !important;
  }
  .stButton > button:hover { background: var(--blue) !important; }
  .stLinkButton > a {
    background: var(--green) !important;
    color: #0d1117 !important;
    border: none !important;
    border-radius: 6px !important;
    font-family: var(--mono) !important;
    font-weight: 600 !important;
    font-size: 0.82rem !important;
  }
  .stLinkButton > a:hover { background: #56d364 !important; }
  .stSpinner > div { border-top-color: var(--blue) !important; }
  hr { border-color: var(--border) !important; }
  .stMarkdown p { margin: 0; }
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────
# UTILITIES
# ─────────────────────────────────────────────────────────────

def _md_to_html(text: str) -> str:
    """Convert basic markdown to HTML for chat bubbles."""
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\*(.+?)\*",     r"<em>\1</em>", text)
    text = re.sub(r"`(.+?)`",       r'<code style="font-family:var(--mono);background:var(--surface3);padding:0.1em 0.3em;border-radius:3px;">\1</code>', text)
    text = text.replace("\n", "<br>")
    return text


# Parole / radici che indicano una risposta affermativa al prodotto mostrato
_AFFIRMATIVE_TOKENS = {
    "sì", "si", "yes", "ok", "okay", "certo", "certamente", "esatto", "esattamente",
    "perfetto", "perfetta", "giusto", "giusta", "confermo", "confermato",
    "bene", "benissimo", "ottimo", "ottima", "corretto", "corretta",
    "quello", "quella", "voglio", "prendo", "acquisto", "acquista",
    "desidero", "desidero", "procedi", "vai", "avanti", "proceed",
    "trovato", "trovata", "cercavo", "cercava",
}

def _is_affirmative(text: str) -> bool:
    """Return True if the message is a purchase-confirmation (yes to the shown product)."""
    words = set(re.findall(r"\w+", text.lower()))
    return bool(words & _AFFIRMATIVE_TOKENS)


# ─────────────────────────────────────────────────────────────
# SESSION STATE
# ─────────────────────────────────────────────────────────────

def init_session():
    if "agent_state" not in st.session_state:
        st.session_state.agent_state = run_agent_turn(AgentState(), user_message=None)
    if "api_status" not in st.session_state:
        st.session_state.api_status = get_api_status()
    if "show_address" not in st.session_state:
        st.session_state.show_address = False
    if "show_custom_address" not in st.session_state:
        st.session_state.show_custom_address = False
    if "show_card" not in st.session_state:
        st.session_state.show_card = False          # pannello "conferma carta" visibile
    if "card_confirmed" not in st.session_state:
        st.session_state.card_confirmed = False      # carta confermata → mostra nel pannello dx


def reset_session():
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.rerun()


# ─────────────────────────────────────────────────────────────
# COMPONENTS
# ─────────────────────────────────────────────────────────────

def render_header(api_status: dict):
    api_badge = (
        '<span class="badge badge-live">● LIVE API</span>'
        if api_status.get("online")
        else '<span class="badge badge-offline">● OFFLINE — LOCAL FALLBACK</span>'
    )
    st.markdown(f"""
    <div class="lab-header">
      <div>
        <div class="lab-logo">◈ AI SHOPPING LAB <span>/ Accademia IT</span></div>
        <div class="lab-subtitle">Dipartimento di Intelligenza Artificiale Applicata · Progetto Beta v0.2</div>
      </div>
      <div class="header-badges">
        <span class="badge badge-beta">BETA</span>
        {api_badge}
        <span class="badge badge-model">claude-sonnet-4-6</span>
        <span class="badge" style="background:rgba(57,197,207,0.1);border:1px solid var(--cyan);color:var(--cyan);">
          {api_status.get("products", 0)} prodotti
        </span>
      </div>
    </div>
    """, unsafe_allow_html=True)


def render_chat(state: AgentState):
    st.markdown('<div class="section-label">Conversazione</div>', unsafe_allow_html=True)
    chat_html = '<div class="chat-box">'
    for msg in state.conversation_history:
        if msg.role == "assistant":
            chat_html += f"""
            <div class="msg-row">
              <span class="msg-tag tag-agent">AI</span>
              <div class="msg-bubble bubble-agent">{_md_to_html(msg.content)}</div>
            </div>"""
        else:
            chat_html += f"""
            <div class="msg-row user-row">
              <span class="msg-tag tag-user">YOU</span>
              <div class="msg-bubble bubble-user">{_md_to_html(msg.content)}</div>
            </div>"""
    chat_html += "</div>"
    st.markdown(chat_html, unsafe_allow_html=True)


def render_filter_chips(state: AgentState):
    filters = state.filters
    chips = []
    if filters.max_price:
        chips.append(f"<b>budget ≤</b> €{filters.max_price:.0f}")
    if filters.min_price:
        chips.append(f"<b>budget ≥</b> €{filters.min_price:.0f}")
    if filters.brand:
        chips.append(f"<b>brand:</b> {filters.brand}")
    if filters.category:
        chips.append(f"<b>cat:</b> {filters.category}")
    if filters.min_rating:
        chips.append(f"<b>rating ≥</b> {filters.min_rating}")
    if filters.size:
        chips.append(f"<b>taglia:</b> {filters.size}")
    if filters.color:
        chips.append(f"<b>colore:</b> {filters.color}")
    for kw in filters.keywords[:4]:
        chips.append(f"<b>kw:</b> {kw}")

    if chips:
        html = "".join(f'<span class="chip">{c}</span>' for c in chips)
        st.markdown(f'<div class="filter-chips">{html}</div>', unsafe_allow_html=True)


def render_product_cards(state: AgentState):
    if not state.search_results:
        return

    single_mode = len(state.search_results) == 1
    label = "Prodotto trovato" if single_mode else f"Risultati ricerca — {len(state.search_results)} prodotti trovati"
    st.markdown(f'<div class="section-label">{label}</div>', unsafe_allow_html=True)
    render_filter_chips(state)

    cols = st.columns(min(len(state.search_results), 5))
    for i, product in enumerate(state.search_results):
        with cols[i]:
            score_pct = int(product.relevance_score * 100)
            # Fallback: se la foto reale non carica, mostra un placeholder col brand
            brand_fallback = (
                f"https://placehold.co/400x400/161b22/8b949e?text="
                f"{urllib.parse.quote_plus(product.brand)}"
            )
            img_tag = (
                f'<img src="{product.image_url}" class="product-img" '
                f'onerror="this.onerror=null;this.src=\'{brand_fallback}\'" />'
                if product.image_url
                else '<div style="height:130px;background:var(--surface2)"></div>'
            )
            st.markdown(f"""
            <div class="product-card">
              {img_tag}
              <div class="product-body">
                <div class="product-score">▲ {score_pct}% match</div>
                <div class="product-cat">{product.category}</div>
                <div class="product-name">{product.name}</div>
                <div class="product-brand">{product.brand}</div>
                <div class="product-price">€{product.price:.2f}</div>
                <div class="product-rating">★ {product.rating}/5 · stock: {product.stock}</div>
              </div>
            </div>
            """, unsafe_allow_html=True)

            # In single-mode: show Yes / No buttons instead of plain "Acquista"
            if single_mode:
                if st.button("✓  Sì, è quello che cercavo", key=f"yes_{product.id}", use_container_width=True):
                    st.session_state.agent_state = state.model_copy(update={
                        "selected_product": product,
                        "step": AgentStep.CONFIRMING,
                        "delivery_address": None,
                    })
                    st.session_state.show_address = True
                    st.session_state.show_custom_address = False
                    st.session_state.show_card = False
                    st.session_state.card_confirmed = False
                    st.rerun()
                if st.button("✕  No, cercane un altro", key=f"no_{product.id}", use_container_width=True):
                    _handle_product_rejected(state)
            else:
                # Multi-product mode: keep original "Acquista →" button
                if st.button("Acquista →", key=f"buy_{product.id}", use_container_width=True):
                    st.session_state.agent_state = state.model_copy(update={
                        "selected_product": product,
                        "step": AgentStep.CONFIRMING,
                        "delivery_address": None,
                    })
                    st.session_state.show_address = True
                    st.session_state.show_custom_address = False
                    st.session_state.show_card = False
                    st.session_state.card_confirmed = False
                    st.rerun()


def render_address_confirmation(state: AgentState):
    """Step 1: ask for delivery address before payment."""
    product = state.selected_product
    if not product:
        return

    st.markdown(f"""
    <div class="address-panel">
      <div class="payment-label">Conferma consegna</div>
      <div style="font-weight:600;font-size:1.05rem;color:var(--text);margin:0.4rem 0">
        {product.name}
      </div>
      <div style="color:var(--text-muted);font-size:0.82rem;margin-bottom:1.2rem">
        {product.brand} · <span style="font-family:var(--mono)">€{product.price:.2f}</span>
      </div>

      <div style="color:var(--text-muted);font-size:0.85rem;margin-bottom:0.6rem">
        Te lo mando al solito indirizzo salvato?
      </div>
      <div class="address-box">
        <div class="address-label">📍 Indirizzo salvato</div>
        <div class="address-value">{SAVED_ADDRESS}</div>
      </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        if st.button("✓  Sì, spedisci qui", key="confirm_saved_address", use_container_width=True):
            _proceed_to_card_confirmation(state, SAVED_ADDRESS)

        if st.button("✏️  Inserisci altro indirizzo", key="change_address", use_container_width=True):
            st.session_state.show_custom_address = True
            st.rerun()

    # Custom address input
    if st.session_state.get("show_custom_address"):
        st.markdown("<br>", unsafe_allow_html=True)
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            custom_addr = st.text_input(
                "Nuovo indirizzo di consegna:",
                placeholder="Es. Via Verdi 5, 20121 Milano, Italia",
                key="custom_addr_input",
                label_visibility="visible",
            )
            if st.button("Conferma indirizzo →", key="confirm_custom_addr", use_container_width=True):
                if custom_addr.strip():
                    _proceed_to_card_confirmation(state, custom_addr.strip())
                else:
                    st.warning("Inserisci un indirizzo valido.")


def render_card_confirmation(state: AgentState):
    """Step 2: confirm the saved payment card (after address, before Stripe session)."""
    product = state.selected_product
    if not product:
        return

    last4 = CARD_NUMBER.replace(" ", "")[-4:]
    st.markdown(f"""
    <div class="address-panel">
      <div class="payment-label">Conferma pagamento</div>
      <div style="font-weight:600;font-size:1.05rem;color:var(--text);margin:0.4rem 0">
        {product.name}
      </div>
      <div style="color:var(--text-muted);font-size:0.82rem;margin-bottom:1.2rem">
        {product.brand} · <span style="font-family:var(--mono)">€{product.price:.2f}</span>
      </div>

      <div style="color:var(--text-muted);font-size:0.85rem;margin-bottom:0.6rem">
        Procedo con la solita carta salvata?
      </div>
      <div class="address-box">
        <div class="address-label">💳 Carta salvata</div>
        <div class="address-value" style="font-family:var(--mono);letter-spacing:0.08em">
          •••• •••• •••• {last4} &nbsp;·&nbsp; scad. {CARD_EXPIRY}
        </div>
      </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        if st.button("✓  Sì, usa questa carta", key="confirm_saved_card", use_container_width=True):
            _confirm_card_and_pay(state)
        if st.button("← Cambia indirizzo", key="back_to_address", use_container_width=True):
            st.session_state.show_card = False
            st.session_state.show_address = True
            st.rerun()


def _proceed_to_card_confirmation(state: AgentState, address: str):
    """Address confirmed → store it and ask to confirm the saved card (no agent run yet)."""
    st.session_state.agent_state = state.model_copy(update={"delivery_address": address})
    st.session_state.show_address = False
    st.session_state.show_custom_address = False
    st.session_state.show_card = True
    st.rerun()


def _confirm_card_and_pay(state: AgentState):
    """Card confirmed → reveal card in the session panel and run agent (confirm + payment)."""
    st.session_state.show_card = False
    st.session_state.card_confirmed = True
    with st.spinner("Elaborazione ordine..."):
        st.session_state.agent_state = run_agent_turn(state, user_message=None)
    st.rerun()


def _handle_product_rejected(state: AgentState):
    """User said 'No' — clear filters/results, prompt for a new description."""
    from models.schemas import ConversationMessage, SearchFilters
    nudge = ConversationMessage(
        role="assistant",
        content="Nessun problema! Dimmi cosa cerchi di diverso — più dettagli mi dai, meglio trovo 🔍",
    )
    st.session_state.agent_state = state.model_copy(update={
        "conversation_history": list(state.conversation_history) + [nudge],
        "search_results": [],        # hide old card
        "filters": SearchFilters(),  # reset filters so next search starts fresh
        "step": AgentStep.REFINING_FILTERS,  # router waits for next user message
    })
    st.rerun()


def _build_dots(attempts: int, max_att: int) -> str:
    dots_html = ""
    for i in range(1, max_att + 1):
        if i < attempts:
            color, sym = "var(--red)", "✕"
        elif i == attempts:
            color, sym = "var(--blue)", "●"
        else:
            color, sym = "var(--border)", "○"
        dots_html += f'<span style="color:{color};font-size:1.1rem;margin:0 3px">{sym}</span>'
    return dots_html


def render_payment_section(state: AgentState):
    """Step 2: show card pre-fill + confirm button."""
    product = state.selected_product
    if not product:
        return

    attempts  = state.payment_attempts
    max_att   = state.max_payment_attempts
    address   = state.delivery_address or SAVED_ADDRESS
    limit_reached = attempts >= max_att and not state.checkout_url
    dots_html = _build_dots(attempts, max_att)

    # ── Limit reached ──────────────────────────────────────────
    if limit_reached:
        st.markdown(f"""
        <div class="payment-panel" style="border-color:var(--red)">
          <div class="payment-label" style="color:var(--red)">Limite tentativi raggiunto</div>
          <div style="font-size:2rem;margin:0.5rem 0">⛔</div>
          <div class="payment-product">Hai esaurito i {max_att} tentativi di pagamento.</div>
          <div style="margin-top:1rem">{dots_html}</div>
        </div>
        """, unsafe_allow_html=True)
        st.markdown("<br>", unsafe_allow_html=True)
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            if st.button("⟳  Nuova sessione", key="new_session_btn", use_container_width=True):
                reset_session()
        return

    # ── Normal payment panel ────────────────────────────────────
    attempts_note = (
        f"Tentativo {attempts} di {max_att} · {max_att - attempts} rimanenti"
        if max_att - attempts > 0
        else f"Ultimo tentativo ({max_att} di {max_att})"
    )

    st.markdown(f"""
    <div class="payment-panel">
      <div class="payment-label">Riepilogo ordine</div>
      <div class="payment-amount">€{product.price:.2f}</div>
      <div class="payment-product">{product.name} — {product.brand}</div>

      <!-- Delivery address row -->
      <div style="background:var(--surface2);border:1px solid var(--border);border-radius:6px;
                  padding:0.6rem 0.9rem;margin:0.5rem 0 0.9rem;text-align:left">
        <div style="font-family:var(--mono);font-size:0.58rem;color:var(--text-dim);
                    text-transform:uppercase;letter-spacing:0.12em;margin-bottom:0.3rem">
          📍 Indirizzo consegna
        </div>
        <div style="font-size:0.82rem;color:var(--text)">{address}</div>
      </div>

      <!-- Pre-filled card widget -->
      <div class="card-widget">
        <div class="card-chip">Carta di test — Stripe Sandbox</div>
        <div class="card-number">{CARD_NUMBER}</div>
        <div class="card-footer">
          <div>
            <div class="card-field-label">Scad.</div>
            <div class="card-field-value">{CARD_EXPIRY}</div>
          </div>
          <div>
            <div class="card-field-label">CVC</div>
            <div class="card-field-value">{CARD_CVC}</div>
          </div>
          <div class="card-badge">✓ pronta</div>
        </div>
      </div>

      <div class="stripe-tag">🔒 Pagamento sicuro via Stripe Checkout</div>
      <div style="margin:0.5rem 0">{dots_html}</div>
      <div style="font-family:var(--mono);font-size:0.62rem;color:var(--text-muted)">
        {attempts_note}
      </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        if state.checkout_url:
            st.link_button("✓  Conferma acquisto →", state.checkout_url, use_container_width=True)
        if st.button("← Torna ai risultati", key="back_btn", use_container_width=True):
            st.session_state.agent_state = state.model_copy(update={
                "step": AgentStep.SELECTING,
                "selected_product": None,
                "checkout_url": None,
                "delivery_address": None,
            })
            st.session_state.show_address = False
            st.session_state.show_custom_address = False
            st.session_state.show_card = False
            st.session_state.card_confirmed = False
            st.rerun()


def render_success_page(state: AgentState, api_status: dict):
    """Post-purchase 'Prodotto acquistato' screen."""
    render_header(api_status)
    product = state.selected_product
    address = state.delivery_address or SAVED_ADDRESS

    product_html = ""
    if product:
        product_html = f"""
          <div class="product-line">{product.name}</div>
          <div class="brand-line">{product.brand} · <span style="font-family:var(--mono)">€{product.price:.2f}</span></div>
        """

    st.markdown(f"""
    <div class="success-panel">
      <div class="success-icon">✓</div>
      <h2>Prodotto acquistato!</h2>
      {product_html}
      <div class="success-address">
        📍 Consegna a: {address}
      </div>
      <div class="success-note">Transazione elaborata con successo via Stripe Sandbox.</div>
      <div class="success-fine">Ambiente di test — nessun addebito reale effettuato.</div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        if st.button("◈  Nuova sessione", use_container_width=True):
            st.query_params.clear()
            reset_session()


def render_session_panel(state: AgentState):
    step = AgentStep(state.step) if isinstance(state.step, str) else state.step

    step_colors = {
        "greeting": "#8b949e",
        "collecting_query": "#d29922",
        "searching": "#2f81f7",
        "showing_results": "#3fb950",
        "selecting": "#3fb950",
        "refining_filters": "#39c5cf",
        "confirming": "#bc8cff",
        "payment": "#bc8cff",
        "completed": "#3fb950",
    }
    sc = step_colors.get(step.value, "#8b949e")

    addr_display = (state.delivery_address[:22] + "…") if state.delivery_address and len(state.delivery_address) > 22 else (state.delivery_address or "—")

    # La carta compare nel pannello SOLO dopo che l'utente l'ha confermata (al pagamento)
    card_row = (
        f'<div class="panel-row"><span>CARTA</span>'
        f'<span style="font-size:0.66rem;letter-spacing:0.04em;color:var(--green)">{CARD_NUMBER}</span></div>'
        if st.session_state.get("card_confirmed", False) else ""
    )

    st.markdown(f"""
    <div class="session-panel">
      <div class="section-label" style="margin-bottom:0.6rem">Parametri Sessione</div>
      <div class="panel-row">
        <span>STEP</span>
        <span style="color:{sc};font-weight:600">{step.value}</span>
      </div>
      <div class="panel-row"><span>TURNI</span><span>{state.turn_count}</span></div>
      <div class="panel-row"><span>RISULTATI</span><span>{len(state.search_results)}</span></div>
      <div class="panel-row"><span>PAGAMENTI</span><span style="color:{'var(--red)' if state.payment_attempts >= state.max_payment_attempts else 'var(--text)'}">{state.payment_attempts}/{state.max_payment_attempts}</span></div>
      {card_row}
      <div class="panel-row"><span>INDIRIZZO</span><span style="font-size:0.65rem;color:var(--cyan)">{addr_display}</span></div>
      <div class="panel-row"><span>MODELLO</span><span style="color:var(--blue)">sonnet-4-6</span></div>
      <div class="panel-row"><span>CATALOGO</span><span style="color:var(--cyan)">Locale · 1000</span></div>
      <hr class="panel-divider">
    </div>
    """, unsafe_allow_html=True)

    if not state.filters.is_empty():
        render_filter_chips(state)

    st.markdown("<br>", unsafe_allow_html=True)
    if st.button("⟳  Reset sessione", use_container_width=True):
        reset_session()
    if state.search_results:
        if st.button("↻  Aggiorna catalogo", use_container_width=True):
            from integrations.api_client import get_all_products
            get_all_products(force_refresh=True)
            st.session_state.api_status = get_api_status()
            st.rerun()


# ─────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────

def main():
    init_session()
    state = st.session_state.agent_state
    step = AgentStep(state.step) if isinstance(state.step, str) else state.step
    api_status = st.session_state.api_status

    # ── Payment success redirect ──────────────────────────────
    params = st.query_params
    if params.get("payment") == "success":
        render_success_page(state, api_status)
        return

    render_header(api_status)

    col_main, col_panel = st.columns([3, 1], gap="medium")

    with col_main:
        render_chat(state)

        # Chat input — hide during address/payment flow
        if step not in (AgentStep.PAYMENT, AgentStep.CONFIRMING, AgentStep.COMPLETED):
            user_input = st.chat_input("Descrivi cosa cerchi... (es. scarpe running Nike sotto 150€, auto elettrica)")
            if user_input:
                # ── Auto-trigger purchase when user types an affirmative reply ──
                if step == AgentStep.SELECTING and state.search_results and _is_affirmative(user_input):
                    from models.schemas import ConversationMessage
                    product = state.search_results[0]
                    st.session_state.agent_state = state.model_copy(update={
                        "conversation_history": list(state.conversation_history) + [
                            ConversationMessage(role="user", content=user_input)
                        ],
                        "selected_product": product,
                        "step": AgentStep.CONFIRMING,
                        "delivery_address": None,
                        "turn_count": state.turn_count + 1,
                    })
                    st.session_state.show_address = True
                    st.session_state.show_custom_address = False
                    st.session_state.show_card = False
                    st.session_state.card_confirmed = False
                    st.rerun()
                else:
                    with st.spinner("Elaborazione in corso..."):
                        st.session_state.agent_state = run_agent_turn(state, user_message=user_input)
                    st.rerun()

        # Product cards
        if step == AgentStep.SELECTING:
            render_product_cards(state)

        # Address confirmation (shown before running the agent)
        elif step == AgentStep.CONFIRMING and st.session_state.get("show_address", False):
            render_address_confirmation(state)

        # Card confirmation (after address, before payment)
        elif step == AgentStep.CONFIRMING and st.session_state.get("show_card", False):
            render_card_confirmation(state)

        # Payment panel (agent already ran: checkout_url is available)
        elif step in (AgentStep.PAYMENT, AgentStep.CONFIRMING, AgentStep.COMPLETED):
            render_payment_section(state)

    with col_panel:
        render_session_panel(state)


if __name__ == "__main__":
    main()
