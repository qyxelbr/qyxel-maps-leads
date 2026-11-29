"""Testes para o módulo de e-mails transacionais e comprovantes PIX."""

from src.auth import create_payment_order, get_user_payments
from src.mailer import (
    get_smtp_config,
    send_activation_confirmation_email,
    send_pix_order_receipt,
)


def test_smtp_config_defaults() -> None:
    cfg = get_smtp_config()
    assert "host" in cfg
    assert "port" in cfg
    assert "is_configured" in cfg
    assert cfg["host"] in ("smtp.hostinger.com", "localhost") or len(cfg["host"]) > 0


def test_create_payment_order() -> None:
    order_id = create_payment_order("test_mailer@qyxel.com.br", "pro", "R$ 97,00")
    assert order_id.startswith("QL-")
    
    # Valida se pedido consta na listagem
    pays = get_user_payments("test_mailer@qyxel.com.br")
    orders = [p["order_id"] for p in pays]
    assert order_id in orders


def test_send_pix_order_receipt_flow() -> None:
    res = send_pix_order_receipt(
        to_email="cliente@exemplo.com.br",
        order_id="QL-9999",
        plan_name="PRO",
        amount_str="R$ 97,00",
        pix_code="00020126360014br.gov.bcb.pix...",
    )
    assert res["success"] is True
    assert "cliente@exemplo.com.br" in res["message"]


def test_send_activation_confirmation_email_flow() -> None:
    res = send_activation_confirmation_email(
        to_email="cliente@exemplo.com.br",
        plan_name="PRO",
        order_id="QL-9999",
    )
    assert res["success"] is True
