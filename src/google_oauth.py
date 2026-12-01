"""Integração oficial Google OAuth 2.0 para o Qyxel Leads.

Suporta configuração flexível via Streamlit Secrets ou variáveis de ambiente:
- st.secrets["google"]["client_id"] / ["client_secret"] / ["redirect_uri"]
- st.secrets["auth"]["google"]["client_id"] / ["client_secret"] / st.secrets["auth"]["redirect_uri"]
- st.secrets["GOOGLE_CLIENT_ID"] / ["GOOGLE_CLIENT_SECRET"] / ["GOOGLE_REDIRECT_URI"]
- Variáveis de ambiente GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET / GOOGLE_REDIRECT_URI
"""

from __future__ import annotations

import json
import os
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

DEFAULT_REDIRECT_URI = "https://qyxel-leads.streamlit.app"
GOOGLE_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_ENDPOINT = "https://www.googleapis.com/oauth2/v3/userinfo"


def _read_secret_nested(*keys: str) -> str:
    """Lê um valor de st.secrets de forma segura sem levantar exceção se secrets não existir."""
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


def get_google_oauth_config() -> dict[str, Any]:
    """Retorna as credenciais Google OAuth 2.0 ativas e se a integração está pronta."""
    client_id = (
        _read_secret_nested("google", "client_id")
        or _read_secret_nested("auth", "google", "client_id")
        or _read_secret_nested("GOOGLE_CLIENT_ID")
        or os.getenv("GOOGLE_CLIENT_ID", "").strip()
    )
    client_secret = (
        _read_secret_nested("google", "client_secret")
        or _read_secret_nested("auth", "google", "client_secret")
        or _read_secret_nested("GOOGLE_CLIENT_SECRET")
        or os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
    )
    redirect_uri = (
        _read_secret_nested("google", "redirect_uri")
        or _read_secret_nested("auth", "google", "redirect_uri")
        or _read_secret_nested("auth", "redirect_uri")
        or _read_secret_nested("GOOGLE_REDIRECT_URI")
        or os.getenv("GOOGLE_REDIRECT_URI", "").strip()
        or DEFAULT_REDIRECT_URI
    )

    configured = bool(client_id and client_secret)
    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": redirect_uri.rstrip("/"),
        "configured": configured,
    }


def is_google_oauth_configured() -> bool:
    """Indica se o Google OAuth 2.0 oficial possui client_id e client_secret configurados."""
    return bool(get_google_oauth_config().get("configured", False))


def build_google_auth_url(state: str = "qyxel_auth") -> str:
    """Monta a URL oficial de autorização OAuth 2.0 do Google."""
    cfg = get_google_oauth_config()
    if not cfg["configured"]:
        return ""

    params = {
        "client_id": cfg["client_id"],
        "redirect_uri": cfg["redirect_uri"],
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "online",
        "prompt": "select_account",
        "state": state,
    }
    return f"{GOOGLE_AUTH_ENDPOINT}?{urlencode(params)}"


def exchange_code_for_userinfo(code: str) -> dict[str, Any]:
    """Troca o authorization code do Google pelo perfil verificado (email, name, sub, picture)."""
    cfg = get_google_oauth_config()
    if not cfg["configured"]:
        return {"success": False, "error": "Google OAuth não configurado no servidor."}
    if not code or not code.strip():
        return {"success": False, "error": "Código de autorização Google inválido."}

    token_payload = urlencode(
        {
            "code": code.strip(),
            "client_id": cfg["client_id"],
            "client_secret": cfg["client_secret"],
            "redirect_uri": cfg["redirect_uri"],
            "grant_type": "authorization_code",
        }
    ).encode("utf-8")

    try:
        token_req = Request(
            GOOGLE_TOKEN_ENDPOINT,
            data=token_payload,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        with urlopen(token_req, timeout=12) as resp:
            token_data = json.loads(resp.read().decode("utf-8"))

        access_token = token_data.get("access_token", "")
        if not access_token:
            return {"success": False, "error": "Não foi possível obter o token de acesso do Google."}

        info_req = Request(
            GOOGLE_USERINFO_ENDPOINT,
            headers={"Authorization": f"Bearer {access_token}"},
            method="GET",
        )
        with urlopen(info_req, timeout=12) as info_resp:
            profile = json.loads(info_resp.read().decode("utf-8"))

        email = str(profile.get("email", "")).strip().lower()
        name = str(profile.get("name", "")).strip() or email.split("@")[0].replace(".", " ").title()
        sub = str(profile.get("sub", "")).strip()
        picture = str(profile.get("picture", "")).strip()

        if not email:
            return {"success": False, "error": "O Google não retornou um e-mail válido."}

        return {
            "success": True,
            "email": email,
            "name": name,
            "sub": sub,
            "picture": picture,
            "email_verified": bool(profile.get("email_verified", True)),
        }
    except HTTPError as exc:
        return {"success": False, "error": f"Falha ao validar login com o Google (HTTP {exc.code})."}
    except URLError:
        return {"success": False, "error": "Não foi possível conectar aos servidores do Google."}
    except Exception as exc:
        return {"success": False, "error": f"Erro ao processar autenticação Google: {exc}"}
