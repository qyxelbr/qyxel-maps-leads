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
    assert pro_lim["max_leads"] == 200
    assert pro_lim["allow_export"] is True
    assert pro_lim["masked"] is False

    ent_lim = get_plan_limits("enterprise")
    assert ent_lim["max_leads"] == 200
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

