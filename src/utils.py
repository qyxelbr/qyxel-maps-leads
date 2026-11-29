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


def enrich_lead_intelligence(df: "pd.DataFrame") -> "pd.DataFrame":
    """Enriquece o DataFrame com inteligência comercial, lead score e link de abordagem WhatsApp."""
    import pandas as pd
    from urllib.parse import quote_plus

    if df.empty:
        return df

    out = df.copy()

    def _calc_score(row: pd.Series) -> str:
        has_wa = bool(str(row.get("WhatsApp", "")).strip())
        no_site = not bool(str(row.get("Website", "")).strip())
        is_mobile = row.get("Tipo Telefone", "") == "Celular / WhatsApp"

        if is_mobile and has_wa and no_site:
            return "🥇 Lead Ouro"
        elif is_mobile and has_wa:
            return "🥈 Lead Prata"
        else:
            return "🥉 Lead Bronze"

    def _calc_opportunity(row: pd.Series) -> str:
        score = _calc_score(row)
        if "Ouro" in score:
            return "Sem website no Maps (alta oportunidade para agências, web e tráfego)"
        elif "Prata" in score:
            return "Presença digital ativa com WhatsApp verificado"
        else:
            return "Contato comercial tradicional"

    def _calc_wa_script(row: pd.Series) -> str:
        wa_url = str(row.get("WhatsApp", "")).strip()
        if not wa_url or not wa_url.startswith("http"):
            return ""
        name = str(row.get("Nome", "sua empresa")).strip()
        msg = f"Olá! Localizei a {name} no Google Maps. Gostaria de falar com o responsável pelo atendimento comercial."
        sep = "&" if "?" in wa_url else "?"
        return f"{wa_url}{sep}text={quote_plus(msg)}"

    if "Score Lead" not in out.columns:
        out["Score Lead"] = out.apply(_calc_score, axis=1)
    if "Oportunidade Comercial" not in out.columns:
        out["Oportunidade Comercial"] = out.apply(_calc_opportunity, axis=1)
    if "WhatsApp Abordagem" not in out.columns:
        out["WhatsApp Abordagem"] = out.apply(_calc_wa_script, axis=1)

    return out
