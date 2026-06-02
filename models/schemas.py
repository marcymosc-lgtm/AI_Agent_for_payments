from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List, Literal
from enum import Enum


class SearchFilters(BaseModel):
    max_price: Optional[float] = None
    min_price: Optional[float] = None
    category: Optional[str] = None
    brand: Optional[str] = None
    size: Optional[str] = None
    color: Optional[str] = None
    min_rating: Optional[float] = None
    keywords: List[str] = Field(default_factory=list)

    def is_empty(self) -> bool:
        return all(v is None or v == [] for v in self.model_dump().values())


class Product(BaseModel):
    id: str
    name: str
    category: str
    subcategory: str
    price: float
    currency: str
    brand: str
    tags: List[str]
    sizes: List[str]
    colors: List[str]
    rating: float
    reviews: int
    stock: int
    description: str
    image_url: str
    source: str
    relevance_score: float = 0.0


class AgentStep(str, Enum):
    GREETING = "greeting"
    COLLECTING_QUERY = "collecting_query"
    REFINING_FILTERS = "refining_filters"
    SEARCHING = "searching"
    SHOWING_RESULTS = "showing_results"
    SELECTING = "selecting"
    CONFIRMING = "confirming"
    PAYMENT = "payment"
    COMPLETED = "completed"


class ConversationMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class AgentState(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    step: AgentStep = AgentStep.GREETING
    conversation_history: List[ConversationMessage] = Field(default_factory=list)
    raw_query: str = ""
    filters: SearchFilters = Field(default_factory=SearchFilters)
    search_results: List[Product] = Field(default_factory=list)
    candidates_considered: int = 0   # quanti prodotti valutati nell'ultima ricerca
    matches_viable: int = 0          # quanti hanno superato i filtri (score > 0)
    selected_product: Optional[Product] = None
    checkout_url: Optional[str] = None
    turn_count: int = 0
    payment_attempts: int = 0       # numero di tentativi di pagamento effettuati
    max_payment_attempts: int = 5   # limite massimo tentativi
    delivery_address: Optional[str] = None  # indirizzo di consegna confermato
    api_source: str = "DummyJSON API"
