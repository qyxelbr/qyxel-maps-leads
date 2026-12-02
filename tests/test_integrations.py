"""Testes unitários das novas integrações: Receita Federal (CNPJ/QSA), Mercado Pago PIX Automático e Resend."""

from __future__ import annotations

import io
import json
from unittest.mock import MagicMock, patch

from src.cnpj_service import (
    format_cnpj,
    is_valid_cnpj,
    lookup_real_receita_federal,
)
from src.mailer import get_resend_config, send_email_smtp, send_welcome_email
from src.pix_gateway import (
    check_mercadopago_payment_status,
    create_mercadopago_pix_payment,
    is_auto_pix_configured,
)


def _mock_http_response(payload: dict, status: int = 200):
    resp = MagicMock()
    resp.status = status
    resp.read.return_value = json.dumps(payload).encode("utf-8")
    resp.__enter__.return_value = resp
    resp.__exit__.return_value = None
    return resp


def test_cnpj_validation_and_format():
    assert is_valid_cnpj("39.903.641/0001-91") is True
    assert is_valid_cnpj("00.000.000/0001-91") is True
    assert is_valid_cnpj("11.111.111/1111-11") is False
    assert is_valid_cnpj("39.903.641/0001-00") is False
    assert format_cnpj("39903641000191") == "39.903.641/0001-91"


def test_lookup_real_receita_federal_with_explicit_cnpj_mocked():
    fake_brasilapi = {
        "cnpj": "39903641000191",
        "razao_social": "QYXEL SOLUCOES DIGITAIS LTDA",
        "nome_fantasia": "QYXEL",
        "descricao_situacao_cadastral": "ATIVA",
        "data_inicio_atividade": "2020-11-25",
        "porte": "ME",
        "capital_social": 50000,
        "cnae_fiscal_descricao": "Desenvolvimento de software",
        "municipio": "VILA VELHA",
        "uf": "ES",
        "ddd_telefone_1": "27992567995",
        "email": "contato@qyxel.com.br",
        "qsa": [
            {"nome_socio": "WALLAN SILVA", "qualificacao_socio": "49-Sócio-Administrador"},
        ],
    }
    with patch("src.cnpj_service.urllib.request.urlopen", return_value=_mock_http_response(fake_brasilapi)):
        res = lookup_real_receita_federal(explicit_cnpj="39.903.641/0001-91")

    assert res["found"] is True
    assert res["is_simulated"] is False
    assert res["cnpj"] == "39.903.641/0001-91"
    assert res["socio_principal"] == "Wallan Silva"
    assert res["cargo_socio"] == "Sócio-Administrador"
    assert res["situacao_cadastral"] == "ATIVA"
    assert "R$ 50.000,00" in res["capital_social"]


def test_mercadopago_pix_create_and_verify(monkeypatch):
    monkeypatch.setenv("MERCADOPAGO_ACCESS_TOKEN", "APP_USR-test-token-123")
    assert is_auto_pix_configured() is True

    fake_create = {
        "id": 987654321,
        "status": "pending",
        "date_of_expiration": "2026-12-01T15:00:00Z",
        "point_of_interaction": {
            "transaction_data": {
                "qr_code": "00020126580014BR.GOV.BCB.PIX-MOCK-MP",
                "qr_code_base64": "iVBORw0KGgo=",
                "ticket_url": "https://www.mercadopago.com.br/payments/987654321",
            }
        },
    }
    with patch("src.pix_gateway.urllib.request.urlopen", return_value=_mock_http_response(fake_create)):
        created = create_mercadopago_pix_payment(
            amount=47.0,
            description="Qyxel Leads - PRO",
            payer_email="cliente@teste.com",
            external_reference="ORD-1234",
        )
    assert created["success"] is True
    assert created["payment_id"] == "987654321"
    assert created["qr_code"].startswith("000201")
    assert created["qr_code_base64"] == "iVBORw0KGgo="

    fake_approved = {
        "id": 987654321,
        "status": "approved",
        "status_detail": "accredited",
        "date_approved": "2026-12-01T13:30:00Z",
        "external_reference": "ORD-1234",
    }
    with patch("src.pix_gateway.urllib.request.urlopen", return_value=_mock_http_response(fake_approved)):
        checked = check_mercadopago_payment_status("987654321")
    assert checked["success"] is True
    assert checked["approved"] is True
    assert checked["status"] == "approved"


def test_resend_email_priority_and_welcome(monkeypatch):
    monkeypatch.setenv("RESEND_API_KEY", "re_test_key_999")
    monkeypatch.setenv("RESEND_FROM", "Qyxel Leads <contato@qyxel.com.br>")
    cfg = get_resend_config()
    assert cfg["is_configured"] is True
    assert cfg["from_email"] == "Qyxel Leads <contato@qyxel.com.br>"

    with patch("src.mailer.urllib.request.urlopen", return_value=_mock_http_response({"id": "re_msg_123"})):
        res = send_welcome_email("novo@cliente.com.br", "Wallan")
    assert res["success"] is True
    assert res["provider"] == "resend"
    assert res["id"] == "re_msg_123"


def test_mercadopago_search_by_external_reference(monkeypatch):
    from src.pix_gateway import search_mercadopago_payment_by_ref

    monkeypatch.setenv("MERCADOPAGO_ACCESS_TOKEN", "APP_USR-test-token")
    fake_search = {"results": [{"id": 555666, "status": "approved"}]}
    with patch("src.pix_gateway.urllib.request.urlopen", return_value=_mock_http_response(fake_search)):
        res = search_mercadopago_payment_by_ref("QL-9999")
    assert res["success"] is True
    assert res["approved"] is True
    assert res["payment_id"] == "555666"
