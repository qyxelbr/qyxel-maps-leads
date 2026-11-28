"""Unit tests for Qyxel Maps Leads core utilities and exporters."""

from __future__ import annotations

from io import BytesIO

import openpyxl
import pandas as pd

from src.exporter import EXPORT_COLUMNS, export_to_csv_bytes, export_to_excel_bytes
from src.utils import normalize_phone_br, parse_brazilian_address, parse_rating_reviews


def test_normalize_phone_mobile_with_country_code() -> None:
    res = normalize_phone_br("+55 (11) 98765-4321")
    assert res["formatted"] == "(11) 98765-4321"
    assert res["whatsapp_url"] == "https://wa.me/5511987654321"
    assert res["is_mobile"] is True


def test_normalize_phone_landline_with_trunk_zero() -> None:
    res = normalize_phone_br("041 3232-1020")
    assert res["formatted"] == "(41) 3232-1020"
    assert res["whatsapp_url"] == "https://wa.me/554132321020"
    assert res["is_mobile"] is False


def test_normalize_phone_0800() -> None:
    res = normalize_phone_br("0800 123 4567")
    assert res["formatted"] == "0800 123 4567"
    assert res["whatsapp_url"] == ""
    assert res["is_mobile"] is False


def test_parse_brazilian_address_dash_bairro() -> None:
    addr = "Av. Paulista, 1000 - Bela Vista, São Paulo - SP, 01310-100, Brasil"
    res = parse_brazilian_address(addr)
    assert res["bairro"] == "Bela Vista"
    assert res["cep"] == "01310-100"
    assert "Av. Paulista" in res["endereco_completo"]


def test_parse_brazilian_address_comma_bairro() -> None:
    addr = "R. XV de Novembro, 500, Centro, Curitiba - PR, 80020-310"
    res = parse_brazilian_address(addr)
    assert res["bairro"] == "Centro"
    assert res["cep"] == "80020-310"


def test_parse_rating_reviews() -> None:
    rating, reviews = parse_rating_reviews("4,8", "(1.234)")
    assert rating == 4.8
    assert reviews == 1234


def test_export_excel_and_csv() -> None:
    df = pd.DataFrame(
        [
            {
                "Nome": "Clínica Sorriso",
                "Categoria": "Clínica odontológica",
                "Telefone": "(41) 99999-8888",
                "WhatsApp": "https://wa.me/5541999998888",
                "Tipo Telefone": "Celular / WhatsApp",
                "Nota": 4.9,
                "Avaliações": 120,
                "Endereço": "Rua das Flores, 100 - Centro, Curitiba - PR, 80020-000",
                "Bairro": "Centro",
                "CEP": "80020-000",
                "Website": "https://clinicasorriso.example.com",
                "Google Maps": "https://www.google.com/maps/place/example",
            }
        ]
    )

    xlsx_bytes = export_to_excel_bytes(df, nicho="Clínica Odontológica", cidade="Curitiba - PR")
    wb = openpyxl.load_workbook(BytesIO(xlsx_bytes))
    assert wb.sheetnames == ["Leads", "Resumo"]

    ws = wb["Leads"]
    headers = [ws.cell(row=1, column=i).value for i in range(1, len(EXPORT_COLUMNS) + 1)]
    assert headers == EXPORT_COLUMNS

    wa_cell = ws.cell(row=2, column=4)
    assert wa_cell.value == "Abrir WhatsApp"
    assert wa_cell.hyperlink is not None
    assert wa_cell.hyperlink.target == "https://wa.me/5541999998888"

    csv_bytes = export_to_csv_bytes(df)
    csv_text = csv_bytes.decode("utf-8-sig")
    assert "Clínica Sorriso" in csv_text
    assert "https://wa.me/5541999998888" in csv_text
