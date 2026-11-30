"""Utilities for normalizing Brazilian phone numbers, addresses, and ratings."""

from __future__ import annotations

import logging
import re
from typing import Any, TypedDict
from urllib.parse import quote_plus
import pandas as pd

logger = logging.getLogger(__name__)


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


def generate_pitch_message(row: Any, angle: str = "digital") -> str:
    """Gera script de vendas personalizado e de alta conversão baseado nos dados reais da empresa."""
    nome = str(row.get("Nome", "sua empresa")).strip()
    categoria = str(row.get("Categoria", "serviços")).strip().lower()
    cidade = str(row.get("Cidade", "")).strip()
    bairro = str(row.get("Bairro", "")).strip()
    nota = str(row.get("Nota", "5.0")).strip()
    reviews = str(row.get("Avaliações", "0")).strip()
    website = str(row.get("Website", "")).strip()

    loc = f"{bairro}, {cidade}" if bairro and cidade else (bairro or cidade or "sua região")

    if angle == "b2b":
        return (
            f"Olá, equipe da {nome}! Vi o destaque de vocês em {loc}. "
            f"Trabalho com soluções e fornecimento direto para o setor de {categoria}. "
            f"Quem é o responsável por compras ou novos negócios com quem posso falar por aqui?"
        )

    if angle == "decisor":
        socio = str(row.get("Sócio Principal", "Responsável")).strip()
        cargo = str(row.get("Cargo Decisor", "Diretor")).strip()
        primeiro_nome = socio.split()[0]
        return (
            f"Olá {primeiro_nome}, tudo bem? Localizei seu contato como {cargo.lower()} da {nome}. "
            f"Analisei a presença digital de vocês em {loc} e identifiquei 2 pontos onde estão perdendo clientes qualificados "
            f"para a concorrência na região. Teria 3 minutos para eu lhe apresentar um breve diagnóstico?"
        )

    if angle == "reputation":
        return (
            f"Olá! Localizei o perfil da {nome} no Google Maps em {loc}. "
            f"Notei que vocês têm nota {nota}★ e {reviews} avaliações, e vejo uma oportunidade clara de atrair mais clientes "
            f"destacando vocês no topo das buscas locais. Quem responde pela presença digital da empresa?"
        )

    # Padrão: digital / vendas (detecta se tem ou não website)
    if not website:
        return (
            f"Olá! Localizei a {nome} no Google Maps em {loc} com excelente nota ({nota}★), "
            f"mas reparei que vocês ainda não possuem um website oficial ou cardápio digital próprio para pedidos diretos. "
            f"Vocês já recebem pedidos e cotações de clientes por este WhatsApp?"
        )

    return (
        f"Olá! Encontrei a {nome} com destaque no Google Maps ({nota}★ em {loc}). "
        f"Gostaria de tirar uma dúvida rápida sobre os serviços e atendimento de vocês. "
        f"Poderiam me informar por aqui?"
    )


def enrich_lead_intelligence(df: "pd.DataFrame") -> "pd.DataFrame":
    """Enriquece o DataFrame com inteligência comercial, lead score numérico, diagnósticos e scripts prontos."""
    import pandas as pd
    from urllib.parse import quote_plus

    if df.empty:
        return df

    out = df.copy()

    def _calc_score_data(row: pd.Series) -> dict[str, Any]:
        has_wa = bool(str(row.get("WhatsApp", "")).strip())
        no_site = not bool(str(row.get("Website", "")).strip())
        is_mobile = row.get("Tipo Telefone", "") == "Celular / WhatsApp"
        try:
            reviews = int(re.sub(r"\D", "", str(row.get("Avaliações", "0"))) or "0")
        except Exception:
            reviews = 0
        try:
            nota = float(str(row.get("Nota", "5.0")).replace(",", "."))
        except Exception:
            nota = 5.0

        if is_mobile and has_wa and no_site:
            score_num = 95 if reviews >= 10 else 90
            score_label = "🥇 Lead Ouro"
            termo = "🔥 Lead Fervendo"
            diag = "Sem website próprio no Maps · WhatsApp direto verificado · Alta chance de fechamento"
            gancho = "Oferecer website, cardápio online ou tráfego pago para captar clientes sem comissões."
        elif is_mobile and has_wa:
            score_num = 82 if nota >= 4.5 else 78
            score_label = "🥈 Lead Prata"
            termo = "⚡ Lead Quente"
            diag = f"Website ativo ({row.get('Website', '')}) · WhatsApp verificado · Nota {nota}★"
            gancho = "Apresentar melhorias de conversão, fornecimento ou expansão de vendas."
        else:
            score_num = 50
            score_label = "🥉 Lead Bronze"
            termo = "❄️ Contato Tradicional"
            diag = "Telefone fixo/comercial · Presença institucional padrão"
            gancho = "Atendimento via secretária ou telefone fixo comercial."

        return {
            "score_label": score_label,
            "termo": termo,
            "score_num": score_num,
            "diag": diag,
            "gancho": gancho,
        }

    # Calcula inteligência
    scores_data = out.apply(_calc_score_data, axis=1)

    out["Score Lead"] = [d["score_label"] for d in scores_data]
    out["Termômetro"] = [d["termo"] for d in scores_data]
    out["Score Num"] = [d["score_num"] for d in scores_data]
    out["Diagnóstico Comercial"] = [d["diag"] for d in scores_data]
    out["Gancho de Abordagem"] = [d["gancho"] for d in scores_data]
    out["Oportunidade Comercial"] = [d["diag"] for d in scores_data]

    # Gera scripts de vendas prontos por ângulo
    out["Pitch Digital"] = out.apply(lambda r: generate_pitch_message(r, "digital"), axis=1)
    out["Pitch B2B"] = out.apply(lambda r: generate_pitch_message(r, "b2b"), axis=1)
    out["Pitch Reputação"] = out.apply(lambda r: generate_pitch_message(r, "reputation"), axis=1)

    # Enriquecimento Corporativo (CNPJ, Sócios e Decisores)
    try:
        from src.cnpj_service import enrich_df_with_corporate_intelligence
        out = enrich_df_with_corporate_intelligence(out)
        out["Pitch Decisor"] = out.apply(lambda r: generate_pitch_message(r, "decisor"), axis=1)
    except Exception as e:
        logger.debug("Falha ao enriquecer dados corporativos: %s", e)

    def _calc_wa_url(row: pd.Series) -> str:
        wa_base = str(row.get("WhatsApp", "")).strip()
        if not wa_base or not wa_base.startswith("http"):
            return ""
        pitch = row.get("Pitch Digital", "")
        sep = "&" if "?" in wa_base else "?"
        return f"{wa_base}{sep}text={quote_plus(pitch)}"

    out["WhatsApp Abordagem"] = out.apply(_calc_wa_url, axis=1)

    return out
