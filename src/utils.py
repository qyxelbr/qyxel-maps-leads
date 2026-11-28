"""Utilities for normalizing Brazilian phone numbers, addresses, and ratings."""

from __future__ import annotations

import re
from typing import TypedDict


class PhoneInfo(TypedDict):
    formatted: str
    digits: str
    whatsapp_url: str
    is_mobile: bool


class AddressInfo(TypedDict):
    endereco_completo: str
    bairro: str
    cep: str


def normalize_phone_br(raw_phone: str | None) -> PhoneInfo:
    """Normalize a Brazilian phone number and build a https://wa.me/55... link."""
    if not raw_phone:
        return {"formatted": "", "digits": "", "whatsapp_url": "", "is_mobile": False}

    cleaned = raw_phone.strip()
    digits = re.sub(r"\D", "", cleaned)

    if not digits:
        return {"formatted": "", "digits": "", "whatsapp_url": "", "is_mobile": False}

    # Handle toll-free / special service numbers (e.g., 0800, 0300, 4003)
    if digits.startswith(("0800", "0300", "0500", "0900")) or len(digits) == 8 and digits.startswith(("400", "300")):
        return {
            "formatted": cleaned,
            "digits": digits,
            "whatsapp_url": "",
            "is_mobile": False,
        }

    # Strip country code 55 if present
    if digits.startswith("55") and len(digits) in (12, 13):
        digits = digits[2:]

    # Strip trunk prefix 0 if present (e.g., 011987654321 -> 11987654321)
    if digits.startswith("0") and len(digits) in (11, 12):
        digits = digits[1:]

    if len(digits) == 11:
        ddd, number = digits[:2], digits[2:]
        is_mobile = number.startswith("9")
        formatted = f"({ddd}) {number[:5]}-{number[5:]}"
        return {
            "formatted": formatted,
            "digits": f"55{digits}",
            "whatsapp_url": f"https://wa.me/55{digits}",
            "is_mobile": is_mobile,
        }

    if len(digits) == 10:
        ddd, number = digits[:2], digits[2:]
        is_mobile = number[0] in ("6", "7", "8", "9")
        formatted = f"({ddd}) {number[:4]}-{number[4:]}"
        # Many Brazilian businesses register landlines on WhatsApp Business as well
        return {
            "formatted": formatted,
            "digits": f"55{digits}",
            "whatsapp_url": f"https://wa.me/55{digits}",
            "is_mobile": is_mobile,
        }

    return {
        "formatted": cleaned,
        "digits": digits,
        "whatsapp_url": "",
        "is_mobile": False,
    }


def parse_brazilian_address(raw_address: str | None) -> AddressInfo:
    """Extract CEP and Bairro (neighborhood) from a Google Maps Brazilian address."""
    if not raw_address:
        return {"endereco_completo": "", "bairro": "", "cep": ""}

    # Remove leading icons/whitespace or trailing ', Brasil'
    addr = re.sub(r"\s+", " ", raw_address).strip()
    addr_no_country = re.sub(r",?\s*Brasil\s*$", "", addr, flags=re.IGNORECASE).strip()

    # Extract CEP (XXXXX-XXX)
    cep = ""
    cep_match = re.search(r"\b(\d{5}-\d{3})\b", addr_no_country)
    if cep_match:
        cep = cep_match.group(1)

    # Remove CEP and City - UF tail to isolate street + neighborhood
    bairro = ""
    # Pattern 1: "Rua X, 123 - Bairro, Cidade - UF, 00000-000"
    m_dash = re.search(r"-\s*([^,-]+?)\s*,\s*[^,-]+?\s*-\s*[A-Z]{2}\b", addr_no_country)
    if m_dash:
        candidate = m_dash.group(1).strip()
        if not re.fullmatch(r"\d+[A-Za-z]?", candidate):
            bairro = candidate
    else:
        # Pattern 2: "Rua X, 123, Bairro, Cidade - UF"
        without_cep = re.sub(r",?\s*\d{5}-\d{3}\s*$", "", addr_no_country).strip()
        parts = [p.strip() for p in without_cep.split(",") if p.strip()]
        if len(parts) >= 4:
            # Usually: [Street, Number, Bairro, City - UF]
            candidate = parts[-2]
            if not re.fullmatch(r"\d+[A-Za-z]?", candidate) and " - " not in candidate:
                bairro = candidate

    return {
        "endereco_completo": addr,
        "bairro": bairro,
        "cep": cep,
    }


def parse_rating_reviews(rating_text: str | None, reviews_text: str | None) -> tuple[float | None, int]:
    """Parse Google Maps rating (e.g. '4,8') and review count (e.g. '(1.234)')."""
    rating: float | None = None
    if rating_text:
        m = re.search(r"(\d[.,]\d)", rating_text.strip())
        if m:
            try:
                rating = float(m.group(1).replace(",", "."))
            except ValueError:
                rating = None

    reviews = 0
    if reviews_text:
        digits = re.sub(r"\D", "", reviews_text)
        if digits:
            try:
                reviews = int(digits)
            except ValueError:
                reviews = 0

    return rating, reviews
