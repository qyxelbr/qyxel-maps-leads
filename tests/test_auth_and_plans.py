"""Automated tests for Qyxel Leads authentication, plan limits and PIX generation."""

from __future__ import annotations

import time
import pytest

from src.auth import authenticate_user, get_plan_limits, get_user_by_email, register_user, upgrade_user_plan
import app


def test_auth_registration_and_login():
    timestamp = int(time.time() * 1000)
    test_email = f"tester_{timestamp}@qyxel.com.br"
    test_pass = "senha_forte_123"
    test_name = "Wallan Tester"

    # Register
    res = register_user(test_name, test_email, test_pass)
    assert res["success"] is True
    assert res["user"]["email"] == test_email
    assert res["user"]["name"] == test_name
    assert res["user"]["plan"] == "free"

    # Duplicate registration should fail
    dup = register_user("Another", test_email, "1234567")
    assert dup["success"] is False
    assert "já está cadastrado" in dup["error"]

    # Authentication success
    auth_ok = authenticate_user(test_email, test_pass)
    assert auth_ok["success"] is True
    assert auth_ok["user"]["name"] == test_name

    # Authentication failure
    auth_fail = authenticate_user(test_email, "senha_errada")
    assert auth_fail["success"] is False


def test_plan_limits():
    free_lim = get_plan_limits("free")
    assert free_lim["max_leads"] == 10
    assert free_lim["allow_export"] is False
    assert free_lim["masked"] is True

    starter_lim = get_plan_limits("starter")
    assert starter_lim["max_leads"] == 100
    assert starter_lim["allow_export"] is True
    assert starter_lim["masked"] is False

    pro_lim = get_plan_limits("pro")
    assert pro_lim["max_leads"] == 250
    assert pro_lim["allow_export"] is True
    assert pro_lim["masked"] is False

    ent_lim = get_plan_limits("enterprise")
    assert ent_lim["max_leads"] == 500
    assert ent_lim["allow_export"] is True


def test_upgrade_user_plan():
    timestamp = int(time.time() * 1000)
    user_email = f"upgrade_{timestamp}@qyxel.com.br"
    register_user("User Upgrade", user_email, "secret123")

    # Upgrade to PRO
    assert upgrade_user_plan(user_email, "pro") is True
    u = get_user_by_email(user_email)
    assert u is not None
    assert u["plan"] == "pro"


def test_pix_generation_and_checksum():
    pix_payload = app.generate_pix_payload(amount=97.0, txid="PRO97")
    assert "0014br.gov.bcb.pix" in pix_payload
    assert "39903641000191" in pix_payload
    assert "97.00" in pix_payload
    assert pix_payload.startswith("000201")
    assert len(pix_payload) > 100
    crc = pix_payload[-4:]
    assert len(crc) == 4


def test_payments_and_admin_validation():
    from src.auth import get_all_payments_admin, get_user_payments, update_payment_status

    user_email = "guest@qyxel.com.br"
    user_pays = get_user_payments(user_email)
    assert len(user_pays) >= 2
    assert any(p["order_id"] == "QL-1042" for p in user_pays)

    # Test status update
    assert update_payment_status("QL-1042", "Confirmado") is True
    updated = get_user_payments(user_email)
    p1042 = next(p for p in updated if p["order_id"] == "QL-1042")
    assert p1042["status"] == "Confirmado"


def test_google_smart_detection_and_onboarding(monkeypatch):
    from src.auth import (
        complete_google_registration,
        handle_google_identity,
        update_user_profile,
    )
    from src.google_oauth import build_google_auth_url, is_google_oauth_configured

    ts = int(time.time() * 1000)
    g_email = f"google_user_{ts}@gmail.com"

    # 1. Conta Google nova: detecta que não existe e devolve pending_google
    id_res = handle_google_identity(g_email, "Maria Oliveira", google_sub=f"sub_{ts}", avatar_url="https://example.com/pic.png")
    assert id_res["success"] is True
    assert id_res["exists"] is False
    assert id_res["pending_google"]["email"] == g_email
    assert id_res["pending_google"]["name"] == "Maria Oliveira"

    # 2. Completa onboarding simples e cria conta gratuita
    reg = complete_google_registration(
        name="Maria Oliveira",
        email=g_email,
        whatsapp="(11) 99999-8888",
        business_role="Agência de Marketing / Tráfego",
        google_sub=f"sub_{ts}",
        avatar_url="https://example.com/pic.png",
    )
    assert reg["success"] is True
    assert reg["user"]["plan"] == "free"
    assert reg["user"]["auth_provider"] == "google"
    assert reg["user"]["whatsapp"] == "(11) 99999-8888"

    # 3. Se tentar entrar com senha em conta Google-only, avisa corretamente
    pw_try = authenticate_user(g_email, "qualquer123")
    assert pw_try["success"] is False
    assert pw_try["error_code"] == "google_only"

    # 4. Novo clique em Continuar com Google: agora detecta que JÁ existe e loga direto
    upgrade_user_plan(g_email, "pro")
    id_existing = handle_google_identity(g_email, "Maria Oliveira", google_sub=f"sub_{ts}")
    assert id_existing["success"] is True
    assert id_existing["exists"] is True
    assert id_existing["user"]["plan"] == "pro"

    # 5. Tentativa de login com e-mail inexistente retorna error_code='not_found'
    nf = authenticate_user(f"nao_existe_{ts}@empresa.com.br", "123456")
    assert nf["success"] is False
    assert nf["error_code"] == "not_found"

    # 6. Atualização de perfil persiste no banco
    assert update_user_profile(g_email, "Maria Silva", "(11) 98888-7777", "Representante / Vendas B2B") is True
    u_ref = get_user_by_email(g_email)
    assert u_ref is not None
    assert u_ref["name"] == "Maria Silva"
    assert u_ref["whatsapp"] == "(11) 98888-7777"

    # 7. Montagem da URL OAuth 2.0 oficial quando env vars estão presentes
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client-id.apps.googleusercontent.com")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "test-secret")
    monkeypatch.setenv("GOOGLE_REDIRECT_URI", "https://qyxel-leads.streamlit.app")
    assert is_google_oauth_configured() is True
    url = build_google_auth_url(state="qyxel_login")
    assert "accounts.google.com/o/oauth2/v2/auth" in url
    assert "test-client-id.apps.googleusercontent.com" in url
    assert "prompt=select_account" in url


