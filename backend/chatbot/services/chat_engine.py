"""
chat_engine.py
==============

The core "brain" of the Nexdha Chatbot.

This module implements a fully OFFLINE, rule-based response engine.
It does NOT call any external AI API (no OpenAI, no Gemini, no
Claude, no HuggingFace) and requires NO API key whatsoever.

Design goal
-----------
The engine is built behind a small abstract interface (`BaseChatEngine`)
so that a future AI-powered engine (local model, HuggingFace pipeline,
an LLM API, etc.) can be dropped in later WITHOUT changing anything in
the API layer (views/serializers/urls). Any replacement engine only
needs to implement `generate_response(message: str) -> str`.

How matching works
-------------------
1. The incoming message is normalized (lower-cased, punctuation
   stripped, whitespace collapsed).
2. A prioritized list of "intents" is scanned in order. Each intent
   defines:
       - keywords: exact/substring keyword triggers
       - patterns: regular expressions for more flexible matching
   The first intent whose keywords/patterns match the message wins.
3. If no intent matches, an intelligent fallback response is returned,
   which also tries to nudge the user toward things the bot CAN help
   with.

Adding a new intent is intentionally easy: add one entry to the
`INTENTS` list below with keywords/patterns and one or more candidate
responses. No other code needs to change.
"""

import random
import re
from abc import ABC, abstractmethod
from typing import Dict, List, Optional

from django.conf import settings

from chatbot.services.logger import get_logger

logger = get_logger('chat_engine')


# ======================================================================
# ABSTRACT BASE ENGINE
# ======================================================================
class BaseChatEngine(ABC):
    """
    Abstract interface every chat engine must implement.

    To plug in an AI model later (local or API-based), create a new
    class, e.g. `AIChatEngine(BaseChatEngine)`, implement
    `generate_response`, and swap the instance returned by
    `get_chat_engine()` at the bottom of this file. The REST API layer
    never needs to change because it only depends on this interface.
    """

    @abstractmethod
    def generate_response(self, message: str, context: Optional[dict] = None) -> str:
        """Return a bot reply (str) for the given user message."""
        raise NotImplementedError


# ======================================================================
# COMPANY DATA (pulled from settings so it's configurable in one place)
# ======================================================================
COMPANY = getattr(settings, 'COMPANY_INFO', {})


# ======================================================================
# INTENT DEFINITIONS
# ======================================================================
# Each intent is checked in the order defined here. Put more specific
# intents (e.g. "business_hours") before more generic ones if their
# keywords could overlap.
#
# Structure:
# {
#     "name": "intent_name",
#     "keywords": [list of substrings to look for],
#     "patterns": [list of compiled regex OR raw regex strings],
#     "responses": [list of possible replies -> picked at random],
# }
INTENTS: List[Dict] = [
    # ------------------------------------------------------------------
    {
        "name": "greeting",
        "keywords": [
            "hello", "hi", "hey", "good morning", "good afternoon",
            "good evening", "greetings", "yo", "namaste", "hii", "helo",
        ],
        "patterns": [
            r"\bhi+\b", r"\bhey+\b", r"\bhello+\b",
        ],
        "responses": [
            "Hello! Welcome to {company}. How can I help you today?",
            "Hi there! I'm the {company} assistant. What can I do for you?",
            "Hey! Great to see you. Ask me anything about {company}.",
        ],
    },
    # ------------------------------------------------------------------
    {
        "name": "farewell",
        "keywords": [
            "bye", "goodbye", "see you", "good night", "take care",
            "farewell", "catch you later", "gtg", "logging off",
        ],
        "patterns": [r"\bbye+\b"],
        "responses": [
            "Goodbye! Have a wonderful day ahead.",
            "See you soon! Feel free to come back anytime you need help.",
            "Take care! {company} is always here if you need anything else.",
        ],
    },
    # ------------------------------------------------------------------
    {
        "name": "thanks",
        "keywords": [
            "thank you", "thanks", "thank u", "appreciate it",
            "thanks a lot", "much appreciated", "ty",
        ],
        "patterns": [r"\bthanks?\b", r"\bthank\s*you\b"],
        "responses": [
            "You're most welcome! Let me know if there's anything else I can help with.",
            "Happy to help! Reach out anytime.",
            "Anytime! That's what I'm here for.",
        ],
    },
    # ------------------------------------------------------------------
    {
        "name": "business_hours",
        "keywords": [
            "business hours", "working hours", "office hours", "opening time",
            "closing time", "when are you open", "when do you open",
            "what time do you open", "timings", "office timing",
        ],
        "patterns": [
            r"\bhours?\b.*\b(open|work|business|office)\b",
            r"\b(open|work)(ing)?\s*time\b",
        ],
        "responses": [
            "Our business hours are {business_hours}.",
            "You can reach us during {business_hours}. {support_hours}.",
        ],
    },
    # ------------------------------------------------------------------
    {
        "name": "contact",
        "keywords": [
            "contact", "phone number", "email", "reach you", "call you",
            "get in touch", "support number", "helpline", "address",
            "where are you located", "location",
        ],
        "patterns": [
            r"\bcontact\b", r"\bphone\b", r"\be-?mail\b",
            r"\bget in touch\b", r"\bwhere\s+are\s+you\b",
        ],
        "responses": [
            (
                "You can reach {company} at:\n"
                "Email: {contact_email}\n"
                "Phone: {contact_phone}\n"
                "Address: {address}"
            ),
        ],
    },
    # ------------------------------------------------------------------
    {
        "name": "company_faq",
        "keywords": [
            "about company", "about nexdha", "what is nexdha", "who are you",
            "tell me about your company", "company info", "what does nexdha do",
            "who is nexdha", "your company",
        ],
        "patterns": [
            r"\babout\s+(the\s+)?company\b",
            r"\bwhat\s+is\s+" + re.escape(COMPANY.get('name', 'nexdha')).lower() + r"\b",
            r"\bwho\s+are\s+you\b",
        ],
        "responses": [
            "{company_description}",
        ],
    },
    # ------------------------------------------------------------------
    {
        "name": "product_faq",
        "keywords": [
            "product", "products", "services", "what do you offer",
            "what can you do", "features", "what does this app do",
            "solutions",
        ],
        "patterns": [
            r"\bproducts?\b", r"\bservices?\b", r"\bwhat\s+do\s+you\s+offer\b",
        ],
        "responses": [
            "{company_products}",
        ],
    },
    # ------------------------------------------------------------------
    {
        "name": "help",
        "keywords": [
            "help", "assist", "support", "can you help", "i need help",
            "what can you help with",
        ],
        "patterns": [r"\bhelp\b", r"\bassist\b"],
        "responses": [
            (
                "I can help you with:\n"
                "- Company information\n"
                "- Our products & services\n"
                "- Contact details\n"
                "- Business hours\n"
                "Just ask me a question about any of these!"
            ),
        ],
    },
    # ------------------------------------------------------------------
    {
        "name": "bot_identity",
        "keywords": [
            "your name", "who made you", "are you a bot", "are you human",
            "are you a robot", "what are you",
        ],
        "patterns": [r"\bare\s+you\s+(a\s+)?(bot|robot|human|ai)\b", r"\byour\s+name\b"],
        "responses": [
            "I'm the {company} Chatbot — a rule-based virtual assistant built to answer your questions instantly, 24/7.",
        ],
    },
]


# ======================================================================
# FALLBACK RESPONSES
# ======================================================================
FALLBACK_RESPONSES = [
    (
        "I'm not sure I understood that. Could you rephrase your question? "
        "You can ask me about our company, products, contact details, or business hours."
    ),
    (
        "Hmm, I don't have an answer for that yet. Try asking about {company}'s "
        "products, services, or how to contact us."
    ),
    (
        "I couldn't quite catch that. I'm best at answering questions about "
        "{company} — try greetings, FAQs, contact info, or business hours."
    ),
]


def _normalize(text: str) -> str:
    """Lowercase, strip, and collapse whitespace/punctuation for matching."""
    text = text.lower().strip()
    text = re.sub(r"[^\w\s]", " ", text)   # remove punctuation
    text = re.sub(r"\s+", " ", text)       # collapse whitespace
    return text


def _format(template: str) -> str:
    """Fill a response template with company configuration values."""
    return template.format(
        company=COMPANY.get('name', 'Nexdha'),
        company_description=COMPANY.get('description', ''),
        company_products=COMPANY.get('products', ''),
        contact_email=COMPANY.get('contact_email', ''),
        contact_phone=COMPANY.get('contact_phone', ''),
        website=COMPANY.get('website', ''),
        address=COMPANY.get('address', ''),
        business_hours=COMPANY.get('business_hours', ''),
        support_hours=COMPANY.get('support_hours', ''),
    )


def detect_intent(message: str) -> str:
    """
    Return the name of the first matching intent for the given message,
    or 'fallback' if nothing matches. Exposed separately from
    `generate_response` so it can be unit tested and reused (e.g. for
    analytics/logging of what users are asking about).
    """
    normalized = _normalize(message)

    for intent in INTENTS:
        # 1. Keyword match - whole-word/phrase boundaries, NOT naive
        # substring matching (otherwise short keywords like "hi" or
        # "yo" would incorrectly match inside words such as "this" or
        # "you").
        for keyword in intent.get("keywords", []):
            keyword_pattern = r"\b" + re.escape(keyword) + r"\b"
            if re.search(keyword_pattern, normalized):
                return intent["name"]

        # 2. Regex pattern match (more flexible)
        for pattern in intent.get("patterns", []):
            if re.search(pattern, normalized):
                return intent["name"]

    return "fallback"


def _get_intent_by_name(name: str) -> Optional[Dict]:
    for intent in INTENTS:
        if intent["name"] == name:
            return intent
    return None


class RuleBasedChatEngine(BaseChatEngine):
    """
    Deterministic, offline, keyword + pattern-matching chat engine.

    This is the DEFAULT engine used by the Nexdha Chatbot API.
    """

    def generate_response(self, message: str, context: Optional[dict] = None) -> str:
        if not message or not message.strip():
            return "Please type something so I can help you!"

        intent_name = detect_intent(message)
        logger.info("Detected intent '%s' for message: %r", intent_name, message)

        if intent_name == "fallback":
            template = random.choice(FALLBACK_RESPONSES)
            return _format(template)

        intent = _get_intent_by_name(intent_name)
        template = random.choice(intent["responses"])
        return _format(template)


# ======================================================================
# ENGINE FACTORY
# ======================================================================
# The API/service layer should ALWAYS obtain the engine through this
# function rather than importing RuleBasedChatEngine directly. This is
# the single line that would need to change to plug in an AI model
# later, e.g.:
#
#   def get_chat_engine() -> BaseChatEngine:
#       return AIChatEngine()
#
_engine_instance: Optional[BaseChatEngine] = None


def get_chat_engine() -> BaseChatEngine:
    """Return a singleton instance of the currently active chat engine."""
    global _engine_instance
    if _engine_instance is None:
        _engine_instance = RuleBasedChatEngine()
    return _engine_instance
