"""Cliente leve de persistência Supabase via REST API (PostgREST sobre HTTPS).

Vantagens no Streamlit Cloud:
- Zero dependências binárias (sem problemas de compilação psycopg2 ou IPv6)
- Opera 100% sobre HTTPS (porta 443) com a chave service_role protegida nos Secrets
- Fallback automático para SQLite local quando credenciais Supabase não estão definidas
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

logger = logging.getLogger(__name__)


def _read_secret(*keys: str) -> str:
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


def get_supabase_config() -> dict[str, Any]:
    """Lê URL e service_role key do Supabase via st.secrets ou variáveis de ambiente."""
    url = (
        _read_secret("supabase", "url")
        or _read_secret("SUPABASE_URL")
        or os.getenv("SUPABASE_URL", "").strip()
    ).rstrip("/")
    key = (
        _read_secret("supabase", "service_key")
        or _read_secret("supabase", "key")
        or _read_secret("SUPABASE_SERVICE_KEY")
        or _read_secret("SUPABASE_KEY")
        or os.getenv("SUPABASE_SERVICE_KEY", "").strip()
        or os.getenv("SUPABASE_KEY", "").strip()
    )
    return {
        "url": url,
        "key": key,
        "configured": bool(url and key and url.startswith("http")),
    }


def is_supabase_configured() -> bool:
    return bool(get_supabase_config().get("configured", False))


def _request(
    method: str,
    table: str,
    params: dict[str, str] | None = None,
    payload: dict[str, Any] | list[dict[str, Any]] | None = None,
    prefer: str = "return=representation",
) -> tuple[bool, Any]:
    """Executa chamada REST ao PostgREST do Supabase."""
    cfg = get_supabase_config()
    if not cfg["configured"]:
        return False, "Supabase não configurado."

    base_url = f"{cfg['url']}/rest/v1/{table}"
    if params:
        base_url = f"{base_url}?{urlencode(params)}"

    headers = {
        "apikey": cfg["key"],
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "QyxelLeadsServer/1.0",
    }
    # Chaves legadas (JWT eyJ...) usam Authorization Bearer; chaves novas sb_secret_ usam apenas apikey
    if cfg["key"].startswith("eyJ") and cfg["key"].count(".") == 2:
        headers["Authorization"] = f"Bearer {cfg['key']}"
    if prefer:
        headers["Prefer"] = prefer

    data_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = Request(base_url, data=data_bytes, headers=headers, method=method.upper())

    try:
        with urlopen(req, timeout=12) as resp:
            raw = resp.read().decode("utf-8").strip()
            if not raw:
                return True, []
            return True, json.loads(raw)
    except HTTPError as exc:
        err_body = ""
        try:
            err_body = exc.read().decode("utf-8")
        except Exception:
            pass
        logger.warning("Supabase HTTP %s em %s %s: %s", exc.code, method, table, err_body)
        return False, {"status": exc.code, "body": err_body}
    except (URLError, Exception) as exc:
        logger.warning("Erro de conexão Supabase em %s %s: %s", method, table, exc)
        return False, str(exc)


def sb_select(
    table: str,
    filters: dict[str, str] | None = None,
    select: str = "*",
    order: str | None = None,
    limit: int | None = None,
) -> list[dict[str, Any]] | None:
    params: dict[str, str] = {"select": select}
    if filters:
        params.update(filters)
    if order:
        params["order"] = order
    if limit is not None:
        params["limit"] = str(limit)
    ok, data = _request("GET", table, params=params, prefer="")
    if ok and isinstance(data, list):
        return data
    return None


def sb_insert(
    table: str,
    payload: dict[str, Any] | list[dict[str, Any]],
    upsert: bool = False,
    on_conflict: str | None = None,
    ignore_duplicates: bool = False,
) -> tuple[bool, Any]:
    params: dict[str, str] = {}
    prefer_parts = ["return=representation"]
    if upsert:
        prefer_parts.append("resolution=merge-duplicates")
    elif ignore_duplicates:
        prefer_parts.append("resolution=ignore-duplicates")
    if on_conflict:
        params["on_conflict"] = on_conflict
    return _request("POST", table, params=params or None, payload=payload, prefer=",".join(prefer_parts))


def sb_update(table: str, filters: dict[str, str], payload: dict[str, Any]) -> tuple[bool, Any]:
    return _request("PATCH", table, params=filters, payload=payload, prefer="return=representation")
