"""
services/email_parser.py

Three-strategy cascade for extracting reservation data from emails:
  1. TheFork structured regex (fastest, most reliable)
  2. Generic regex patterns
  3. spaCy NLP entity extraction (fallback)

All three return a ReservationData dataclass or None.
"""
import re
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from dateutil import parser as dateutil_parser

logger = logging.getLogger(__name__)


@dataclass
class ReservationData:
    """Parsed reservation data from an email."""
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None
    party_size: Optional[int] = None
    reserved_at: Optional[datetime] = None
    source: str = "email"
    raw_email_id: Optional[str] = None
    notes: str = ""
    confidence: float = 0.0  # 0.0-1.0

    def is_valid(self) -> bool:
        """Minimum viable reservation requires party_size and reserved_at."""
        return self.party_size is not None and self.reserved_at is not None


# ─── TheFork patterns ────────────────────────────────────────────────────────

THEFORK_PATTERNS = {
    "party_size": [
        re.compile(r"(\d+)\s*(?:personas?|pax|guests?|person)", re.IGNORECASE),
        re.compile(r"para\s+(\d+)", re.IGNORECASE),
        re.compile(r"(\d+)\s*covers?", re.IGNORECASE),
    ],
    "date_time": [
        # "15/03/2024 20:30"
        re.compile(r"(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\s+(\d{2}:\d{2})", re.IGNORECASE),
        # "15 de marzo de 2024 a las 20:30"
        re.compile(
            r"(\d{1,2})\s+de\s+(\w+)\s+de\s+(\d{4})\s+a\s+las?\s+(\d{2}:\d{2})",
            re.IGNORECASE,
        ),
        # "March 15, 2024 at 8:30 PM"
        re.compile(
            r"(\w+\s+\d{1,2},?\s+\d{4})\s+at\s+(\d{1,2}:\d{2}\s*[AP]M?)",
            re.IGNORECASE,
        ),
    ],
    "name": [
        re.compile(r"(?:nombre|name|reserva\s+a\s+nombre\s+de)[:\s]+([A-ZÁ-Ú][a-záéíóúñ]+(?:\s+[A-ZÁ-Ú][a-záéíóúñ]+)*)", re.IGNORECASE),
        re.compile(r"Estimad[oa]\s+([A-ZÁ-Ú][a-záéíóúñ]+(?:\s+[A-ZÁ-Ú][a-záéíóúñ]+)*)", re.IGNORECASE),
        re.compile(r"Dear\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)", re.IGNORECASE),
    ],
    "phone": [
        re.compile(r"(?:tel[eé]fono?|phone|móvil)[:\s]+(\+?[\d\s\-]{9,15})", re.IGNORECASE),
        re.compile(r"(\+34\s?\d{3}\s?\d{3}\s?\d{3})", re.IGNORECASE),
        re.compile(r"(\+\d{1,3}[\s\-]?\d{6,12})", re.IGNORECASE),
    ],
}

SPANISH_MONTHS = {
    "enero": "01", "febrero": "02", "marzo": "03", "abril": "04",
    "mayo": "05", "junio": "06", "julio": "07", "agosto": "08",
    "septiembre": "09", "octubre": "10", "noviembre": "11", "diciembre": "12",
}


def _extract_party_size(text: str) -> Optional[int]:
    for pattern in THEFORK_PATTERNS["party_size"]:
        m = pattern.search(text)
        if m:
            try:
                val = int(m.group(1))
                if 1 <= val <= 50:
                    return val
            except (ValueError, IndexError):
                continue
    return None


def _extract_datetime(text: str) -> Optional[datetime]:
    for pattern in THEFORK_PATTERNS["date_time"]:
        m = pattern.search(text)
        if m:
            try:
                # Try "dd/mm/yyyy HH:MM" style
                if len(m.groups()) == 2:
                    date_str = f"{m.group(1)} {m.group(2)}"
                    return dateutil_parser.parse(date_str, dayfirst=True)
                # Try "15 de marzo de 2024 a las 20:30" style
                elif len(m.groups()) == 4:
                    month_num = SPANISH_MONTHS.get(m.group(2).lower(), m.group(2))
                    date_str = f"{m.group(1)}/{month_num}/{m.group(3)} {m.group(4)}"
                    return dateutil_parser.parse(date_str, dayfirst=True)
            except (ValueError, OverflowError):
                continue

    # Last resort: let dateutil try to parse anything date-like
    try:
        # Find potential date strings
        date_pattern = re.compile(
            r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}[/-]\d{2}[/-]\d{2})\b"
        )
        dm = date_pattern.search(text)
        if dm:
            return dateutil_parser.parse(dm.group(1), dayfirst=True)
    except (ValueError, OverflowError):
        pass

    return None


def _extract_name(text: str) -> Optional[str]:
    for pattern in THEFORK_PATTERNS["name"]:
        m = pattern.search(text)
        if m:
            name = m.group(1).strip()
            if 2 <= len(name) <= 100:
                return name
    return None


def _extract_phone(text: str) -> Optional[str]:
    for pattern in THEFORK_PATTERNS["phone"]:
        m = pattern.search(text)
        if m:
            phone = re.sub(r"[\s\-]", "", m.group(1))
            if 9 <= len(phone) <= 15:
                return phone
    return None


# ─── Strategy 1: TheFork / structured emails ─────────────────────────────────

def parse_thefork(subject: str, body: str) -> Optional[ReservationData]:
    """
    TheFork emails are highly structured.
    Look for confirmation keywords in subject first.
    """
    thefork_subjects = [
        "reserva confirmada", "reservation confirmed", "nueva reserva",
        "confirmación de reserva", "confirmacion de reserva",
    ]
    is_thefork = any(kw in subject.lower() for kw in thefork_subjects)
    full_text = f"{subject}\n{body}"

    party_size = _extract_party_size(full_text)
    reserved_at = _extract_datetime(full_text)

    if not party_size or not reserved_at:
        return None

    return ReservationData(
        customer_name=_extract_name(full_text),
        customer_phone=_extract_phone(full_text),
        party_size=party_size,
        reserved_at=reserved_at,
        source="thefork" if is_thefork else "email",
        confidence=0.9 if is_thefork else 0.7,
    )


# ─── Strategy 2: Generic regex ───────────────────────────────────────────────

def parse_generic(subject: str, body: str) -> Optional[ReservationData]:
    """Looser regex pass for non-TheFork reservation emails."""
    full_text = f"{subject}\n{body}"

    # Must have both party_size and some date to be useful
    party_size = _extract_party_size(full_text)
    reserved_at = _extract_datetime(full_text)

    if not party_size or not reserved_at:
        return None

    return ReservationData(
        customer_name=_extract_name(full_text),
        customer_phone=_extract_phone(full_text),
        party_size=party_size,
        reserved_at=reserved_at,
        source="email",
        confidence=0.5,
    )


# ─── Strategy 3: spaCy NLP ───────────────────────────────────────────────────

def parse_nlp(subject: str, body: str) -> Optional[ReservationData]:
    """
    Use spaCy NER to extract person names and dates.
    Requires es_core_news_sm model installed.
    Only used as a last resort.
    """
    try:
        import spacy
        nlp = spacy.load("es_core_news_sm")
    except (ImportError, OSError):
        try:
            import spacy
            nlp = spacy.load("en_core_web_sm")
        except (ImportError, OSError):
            logger.warning("spaCy model not available, NLP parsing skipped")
            return None

    full_text = f"{subject}\n{body[:2000]}"  # Limit NLP processing
    doc = nlp(full_text)

    name = None
    reserved_at = None

    for ent in doc.ents:
        if ent.label_ == "PER" and not name:
            name = ent.text.strip()
        elif ent.label_ in ("DATE", "TIME") and not reserved_at:
            try:
                reserved_at = dateutil_parser.parse(ent.text, dayfirst=True)
            except (ValueError, OverflowError):
                pass

    party_size = _extract_party_size(full_text)

    if not party_size or not reserved_at:
        return None

    return ReservationData(
        customer_name=name,
        customer_phone=_extract_phone(full_text),
        party_size=party_size,
        reserved_at=reserved_at,
        source="email",
        confidence=0.3,
    )


# ─── Main entry point ────────────────────────────────────────────────────────

def parse_email(subject: str, body: str, email_id: str) -> Optional[ReservationData]:
    """
    Cascade through three strategies.
    Returns the first successful parse, or None if all fail.
    """
    strategies = [parse_thefork, parse_generic, parse_nlp]

    for strategy in strategies:
        try:
            result = strategy(subject, body)
            if result and result.is_valid():
                result.raw_email_id = email_id
                logger.info(
                    "Email parsed via %s (confidence=%.1f): party=%s at=%s",
                    strategy.__name__,
                    result.confidence,
                    result.party_size,
                    result.reserved_at,
                )
                return result
        except Exception as e:
            logger.warning("Strategy %s failed: %s", strategy.__name__, e)
            continue

    logger.warning("All parsing strategies failed for email_id=%s subject='%s'", email_id, subject[:80])
    return None
