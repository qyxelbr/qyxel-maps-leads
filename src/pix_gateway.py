"""Gateway de PIX Automático via Mercado Pago (API REST v1).

Gera QR Code PIX dinâmico vinculado ao pedido e permite verificação instantânea
do pagamento (`GET /v1/payments/{id}`) com liberação automática do plano no Supabase,
sem necessidade de servidor de webhook externo.

Configuração no Streamlit Cloud Secrets:
    [mercadopago]
    access_token = "APP_USR-..."
"""

from __future__ import annotations

import json
import os
import urllib.error
from urllib.parse import quote
import urllib.request
import uuid
from typing import Any

try:
    import streamlit as st
except ImportError:
    st = None  # type: ignore


def get_mercadopago_token() -> str:
    """Lê o Access Token de Produção do Mercado Pago (st.secrets ou env)."""
    token = os.environ.get("MERCADOPAGO_ACCESS_TOKEN", "").strip()
    if token:
        return token

    if st is not None and hasattr(st, "secrets"):
        try:
            direct = st.secrets.get("MERCADOPAGO_ACCESS_TOKEN", "")
            if direct:
                return str(direct).strip()
            if "mercadopago" in st.secrets:
                sec = st.secrets["mercadopago"]
                val = sec.get("access_token", "") or sec.get("token", "")
                if val:
                    return str(val).strip()
        except Exception:
            pass
    return ""


def is_auto_pix_configured() -> bool:
    """Retorna True se o token do Mercado Pago estiver configurado."""
    return bool(get_mercadopago_token())


def create_mercadopago_pix_payment(
    amount: float,
    description: str,
    payer_email: str,
    external_reference: str,
    payer_name: str = "Cliente Qyxel",
    timeout_seconds: float = 12.0,
) -> dict[str, Any]:
    """Cria cobrança PIX dinâmica no Mercado Pago e retorna QR Code + Copia e Cola."""
    token = get_mercadopago_token()
    if not token:
        return {"success": False, "error": "Mercado Pago não configurado."}

    safe_email = (payer_email or "").strip()
    if not safe_email or "@" not in safe_email:
        safe_email = "cliente@qyxel.com.br"

    parts = [p for p in (payer_name or "Cliente Qyxel").strip().split() if p]
    first_name = parts[0] if parts else "Cliente"
    last_name = " ".join(parts[1:]) if len(parts) > 1 else "Qyxel"

    body = {
        "transaction_amount": round(float(amount), 2),
        "description": description[:200],
        "payment_method_id": "pix",
        "external_reference": str(external_reference),
        "payer": {
            "email": safe_email,
            "first_name": first_name[:60],
            "last_name": last_name[:60],
        },
    }

    req = urllib.request.Request(
        "https://api.mercadopago.com/v1/payments",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "X-Idempotency-Key": f"{external_reference}-{uuid.uuid4().hex[:8]}",
            "User-Agent": "QyxelLeads/2.0",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            tx_data = (
                (data.get("point_of_interaction") or {}).get("transaction_data") or {}
            )
            qr_code = str(tx_data.get("qr_code") or "").strip()
            qr_b64 = str(tx_data.get("qr_code_base64") or "").strip()
            if not qr_code:
                return {"success": False, "error": "Mercado Pago não retornou código PIX."}
            return {
                "success": True,
                "payment_id": str(data.get("id", "")),
                "status": str(data.get("status", "pending")),
                "qr_code": qr_code,
                "qr_code_base64": qr_b64,
                "ticket_url": str(tx_data.get("ticket_url") or ""),
                "expires_at": str(data.get("date_of_expiration") or ""),
            }
    except urllib.error.HTTPError as e:
        err_body = ""
        try:
            err_body = e.read().decode("utf-8", errors="ignore")[:300]
        except Exception:
            pass
        return {
            "success": False,
            "error": f"Erro Mercado Pago ({e.code}): {err_body or e.reason}",
        }
    except Exception as e:
        return {"success": False, "error": f"Falha de conexão com Mercado Pago: {e}"}


def check_mercadopago_payment_status(
    payment_id: str | int,
    timeout_seconds: float = 10.0,
) -> dict[str, Any]:
    """Consulta o status em tempo real de um pagamento PIX no Mercado Pago."""
    token = get_mercadopago_token()
    pid = str(payment_id or "").strip()
    if not token or not pid:
        return {"success": False, "approved": False, "status": "unknown", "error": "Credenciais ou ID ausentes."}

    req = urllib.request.Request(
        f"https://api.mercadopago.com/v1/payments/{pid}",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "User-Agent": "QyxelLeads/2.0",
        },
        method="GET",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            status = str(data.get("status", "pending")).lower()
            return {
                "success": True,
                "payment_id": pid,
                "status": status,
                "approved": status == "approved",
                "status_detail": str(data.get("status_detail", "")),
                "date_approved": str(data.get("date_approved") or ""),
                "external_reference": str(data.get("external_reference") or ""),
            }
    except urllib.error.HTTPError as e:
        return {
            "success": False,
            "approved": False,
            "status": "error",
            "error": f"Erro HTTP {e.code} ao consultar pagamento.",
        }
    except Exception as e:
        return {
            "success": False,
            "approved": False,
            "status": "error",
            "error": str(e),
        }


def search_mercadopago_payment_by_ref(
    external_reference: str,
    timeout_seconds: float = 10.0,
) -> dict[str, Any]:
    """Busca pagamento PIX no Mercado Pago pelo order_id (external_reference)."""
    token = get_mercadopago_token()
    ref = str(external_reference or "").strip()
    if not token or not ref:
        return {"success": False, "approved": False, "status": "unknown"}

    url = (
        f"https://api.mercadopago.com/v1/payments/search"
        f"?external_reference={quote(ref)}&sort=date_created&criteria=desc&limit=5"
    )
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "User-Agent": "QyxelLeads/2.0",
        },
        method="GET",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            results = data.get("results") or []
            for item in results:
                status = str(item.get("status", "")).lower()
                if status == "approved":
                    return {
                        "success": True,
                        "approved": True,
                        "payment_id": str(item.get("id", "")),
                        "status": "approved",
                    }
            latest_status = str(results[0].get("status", "pending")).lower() if results else "not_found"
            return {"success": True, "approved": False, "status": latest_status}
    except Exception as e:
        return {"success": False, "approved": False, "status": "error", "error": str(e)}
