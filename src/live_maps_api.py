"""Motor de Extração ao Vivo do Google Maps (Google Places API New + Serper.dev Maps).

Permite buscar empresas 100% reais em qualquer segmento e qualquer cidade do Brasil
em poucos segundos, com paginação automática e normalização para o padrão Qyxel Leads.

Configuração (Streamlit Secrets ou variáveis de ambiente):
- Google Places API (New):
    [google]
    places_api_key = "AIza..."
  ou GOOGLE_PLACES_API_KEY="AIza..."

- Serper.dev Maps API:
    [serper]
    api_key = "..."
  ou SERPER_API_KEY="..."
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import quote_plus
from urllib.request import Request, urlopen

import pandas as pd

from src.utils import normalize_phone_br, parse_brazilian_address

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[int, int, str], None]

GOOGLE_PLACES_TEXT_SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"
SERPER_MAPS_URL = "https://google.serper.dev/maps"


def _read_secret(*keys: str) -> str:
    """Lê credenciais de st.secrets de forma segura sem falhar fora do runtime Streamlit."""
    try:
        import streamlit as st

        curr: Any = st.secrets
        for key in keys:
            if curr is None:
                return ""
            if key in curr:
                curr = curr[key]
            else:
                return ""
        return str(curr).strip() if curr else ""
    except Exception:
        return ""


def get_live_api_keys() -> dict[str, str]:
    """Retorna as chaves de API configuradas (Google Places e/ou Serper)."""
    google_key = (
        _read_secret("google", "places_api_key")
        or _read_secret("GOOGLE_PLACES_API_KEY")
        or os.getenv("GOOGLE_PLACES_API_KEY", "").strip()
    )
    serper_key = (
        _read_secret("serper", "api_key")
        or _read_secret("SERPER_API_KEY")
        or os.getenv("SERPER_API_KEY", "").strip()
    )
    return {
        "google_places": google_key,
        "serper": serper_key,
    }


def is_live_maps_api_configured() -> bool:
    """Retorna True se pelo menos uma API real de Maps estiver configurada."""
    keys = get_live_api_keys()
    return bool(keys["serper"] or keys["google_places"])


def get_live_data_source_label() -> str:
    """Retorna rótulo amigável da fonte de dados ativa."""
    keys = get_live_api_keys()
    if keys["serper"] and keys["google_places"]:
        return "Google Maps Ao Vivo (Serper + Places)"
    if keys["serper"]:
        return "Google Maps Ao Vivo (Serper API)"
    if keys["google_places"]:
        return "Google Maps Ao Vivo (Places API)"
    return "Base Curada Nacional"


def _build_lead_row(
    name: str,
    category: str,
    raw_phone: str,
    rating: Any,
    reviews: Any,
    address: str,
    website: str,
    maps_url: str,
    cidade_fallback: str,
) -> dict[str, Any]:
    phone_info = normalize_phone_br(raw_phone or "")
    addr_info = parse_brazilian_address(address or "")
    bairro = addr_info.get("bairro", "") or "Centro"
    cep = addr_info.get("cep", "") or "—"

    try:
        rating_val = round(float(rating), 1) if rating not in (None, "") else 4.5
    except Exception:
        rating_val = 4.5

    try:
        reviews_val = int(float(reviews)) if reviews not in (None, "") else 0
    except Exception:
        reviews_val = 0

    clean_maps = (maps_url or "").strip()
    if not clean_maps:
        clean_maps = f"https://www.google.com/maps/search/?api=1&query={quote_plus(f'{name} {cidade_fallback}')}"

    tipo_tel = (
        "Celular / WhatsApp"
        if phone_info["is_mobile"]
        else ("Fixo / Comercial" if phone_info["formatted"] else "Não informado")
    )

    return {
        "Nome": name.strip(),
        "Categoria": (category or "Empresas").strip(),
        "Telefone": phone_info["formatted"],
        "WhatsApp": phone_info["whatsapp_url"] if phone_info["is_mobile"] else "",
        "Tipo Telefone": tipo_tel,
        "Nota": rating_val,
        "Avaliações": reviews_val,
        "Endereço": (address or cidade_fallback).strip(),
        "Bairro": bairro,
        "CEP": cep,
        "Website": (website or "").strip(),
        "Google Maps": clean_maps,
    }


def fetch_serper_maps(
    nicho: str,
    cidade: str,
    api_key: str,
    max_results: int = 40,
    progress_cb: ProgressCallback | None = None,
) -> list[dict[str, Any]]:
    """Extrai empresas reais do Google Maps usando Serper.dev com expansão inteligente por bairros."""
    from src.real_leads_db import resolve_city_metadata

    leads: list[dict[str, Any]] = []
    seen_keys: set[str] = set()

    queries = [f"{nicho} em {cidade}"]
    if max_results > 20:
        meta = resolve_city_metadata(cidade)
        for bairro in meta.get("bairros", []):
            queries.append(f"{nicho} {bairro} {cidade}")

    max_calls = max(1, min((max_results // 15) + 1, len(queries), 12))

    for idx_q, q_text in enumerate(queries[:max_calls], start=1):
        if len(leads) >= max_results:
            break

        payload = json.dumps(
            {
                "q": q_text,
                "gl": "br",
                "hl": "pt-br",
            }
        ).encode("utf-8")

        req = Request(
            SERPER_MAPS_URL,
            data=payload,
            headers={
                "X-API-KEY": api_key,
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except (HTTPError, URLError, Exception) as exc:
            logger.warning("Serper Maps falhou na consulta %s ('%s'): %s", idx_q, q_text, exc)
            if idx_q == 1:
                break
            continue

        places = data.get("places") or []
        if not places:
            continue

        for p in places:
            if len(leads) >= max_results:
                break
            name = str(p.get("title", "")).strip()
            if not name:
                continue
            dedup = f"{name.lower()}|{str(p.get('address', '')).lower()[:24]}"
            if dedup in seen_keys:
                continue
            seen_keys.add(dedup)

            cid = str(p.get("cid", "")).strip()
            maps_url = f"https://www.google.com/maps/?cid={cid}" if cid else ""
            leads.append(
                _build_lead_row(
                    name=name,
                    category=str(p.get("type") or nicho),
                    raw_phone=str(p.get("phoneNumber", "")),
                    rating=p.get("rating"),
                    reviews=p.get("ratingCount"),
                    address=str(p.get("address", "")),
                    website=str(p.get("website", "")),
                    maps_url=maps_url,
                    cidade_fallback=cidade,
                )
            )

        if progress_cb:
            progress_cb(
                min(len(leads), max_results),
                max_results,
                f"Coletando empresas reais no Google Maps ({len(leads)}/{max_results})...",
            )

    return leads


def fetch_google_places_new(
    nicho: str,
    cidade: str,
    api_key: str,
    max_results: int = 40,
    progress_cb: ProgressCallback | None = None,
) -> list[dict[str, Any]]:
    """Extrai empresas reais via Google Places API (New) com paginação e expansão por regiões."""
    leads: list[dict[str, Any]] = []
    seen_keys: set[str] = set()

    # Para volumes > 60, expande buscas por zonas/regiões para superar o teto de 60 por Text Search
    queries = [f"{nicho} em {cidade}, Brasil"]
    if max_results > 55:
        queries.extend(
            [
                f"{nicho} Centro {cidade}, Brasil",
                f"{nicho} Zona Sul {cidade}, Brasil",
                f"{nicho} Zona Norte {cidade}, Brasil",
                f"{nicho} Zona Oeste {cidade}, Brasil",
                f"{nicho} Zona Leste {cidade}, Brasil",
            ]
        )

    field_mask = (
        "places.displayName,places.formattedAddress,places.nationalPhoneNumber,"
        "places.internationalPhoneNumber,places.websiteUri,places.rating,"
        "places.userRatingCount,places.googleMapsUri,places.primaryTypeDisplayName,"
        "nextPageToken"
    )

    for q_text in queries:
        if len(leads) >= max_results:
            break

        next_token = ""
        for _page in range(3):  # Até 3 páginas de 20 = 60 por consulta
            if len(leads) >= max_results:
                break

            body: dict[str, Any] = {
                "textQuery": q_text,
                "languageCode": "pt-BR",
                "regionCode": "BR",
                "pageSize": min(20, max_results - len(leads)),
            }
            if next_token:
                body["pageToken"] = next_token

            req = Request(
                GOOGLE_PLACES_TEXT_SEARCH_URL,
                data=json.dumps(body).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "X-Goog-Api-Key": api_key,
                    "X-Goog-FieldMask": field_mask,
                },
                method="POST",
            )

            try:
                with urlopen(req, timeout=15) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
            except (HTTPError, URLError, Exception) as exc:
                logger.warning("Google Places API (New) falhou para '%s': %s", q_text, exc)
                break

            places = data.get("places") or []
            if not places:
                break

            for p in places:
                if len(leads) >= max_results:
                    break
                display_obj = p.get("displayName") or {}
                name = str(display_obj.get("text", "") if isinstance(display_obj, dict) else display_obj).strip()
                if not name:
                    continue
                addr = str(p.get("formattedAddress", "")).strip()
                dedup = f"{name.lower()}|{addr.lower()[:24]}"
                if dedup in seen_keys:
                    continue
                seen_keys.add(dedup)

                primary_type = p.get("primaryTypeDisplayName") or {}
                cat_txt = str(primary_type.get("text", "") if isinstance(primary_type, dict) else primary_type).strip() or nicho
                raw_phone = str(p.get("nationalPhoneNumber") or p.get("internationalPhoneNumber") or "")

                leads.append(
                    _build_lead_row(
                        name=name,
                        category=cat_txt,
                        raw_phone=raw_phone,
                        rating=p.get("rating"),
                        reviews=p.get("userRatingCount"),
                        address=addr,
                        website=str(p.get("websiteUri", "")),
                        maps_url=str(p.get("googleMapsUri", "")),
                        cidade_fallback=cidade,
                    )
                )

            if progress_cb:
                progress_cb(
                    min(len(leads), max_results),
                    max_results,
                    f"Buscando empresas reais no Google Places ({len(leads)}/{max_results})...",
                )

            next_token = str(data.get("nextPageToken", "")).strip()
            if not next_token:
                break

    return leads


def search_live_maps(
    nicho: str,
    cidade: str,
    max_results: int = 40,
    progress_cb: ProgressCallback | None = None,
) -> pd.DataFrame:
    """Consulta APIs reais do Google Maps (Serper ou Google Places New) e retorna DataFrame padronizado."""
    keys = get_live_api_keys()
    leads: list[dict[str, Any]] = []

    if keys["serper"]:
        leads = fetch_serper_maps(nicho, cidade, keys["serper"], max_results=max_results, progress_cb=progress_cb)

    if not leads and keys["google_places"]:
        leads = fetch_google_places_new(nicho, cidade, keys["google_places"], max_results=max_results, progress_cb=progress_cb)

    if not leads:
        return pd.DataFrame()

    return pd.DataFrame(leads)
