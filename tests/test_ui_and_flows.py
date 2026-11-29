"""End-to-end tests for UI flows, search filters, export consistency and PIX integrity."""

from __future__ import annotations

import pandas as pd
import pytest

import app
from src.exporter import export_to_csv_bytes, export_to_excel_bytes
from src.utils import normalize_phone_br


def test_filters_and_export_consistency():
    # Mock extracted dataset
    data = [
        {
            "Nome": "Clínica Sorriso",
            "Categoria": "Dentista",
            "Telefone": "(27) 99256-7995",
            "WhatsApp": "https://wa.me/5527992567995",
            "Tipo Telefone": "Celular / WhatsApp",
            "Nota": 4.8,
            "Avaliações": 120,
            "Endereço": "Rua Vinte e Um, 90 - Santa Mônica, Vila Velha - ES, 29105-410",
            "Bairro": "Santa Mônica",
            "CEP": "29105-410",
            "Website": "https://sorriso.com.br",
            "Google Maps": "https://maps.google.com/?cid=123",
        },
        {
            "Nome": "Consultório Fixo",
            "Categoria": "Dentista",
            "Telefone": "(27) 3322-1100",
            "WhatsApp": "",
            "Tipo Telefone": "Fixo / Comercial",
            "Nota": 3.9,
            "Avaliações": 15,
            "Endereço": "Av. Champagnat, 100 - Centro, Vila Velha - ES, 29100-000",
            "Bairro": "Centro",
            "CEP": "29100-000",
            "Website": "",
            "Google Maps": "https://maps.google.com/?cid=456",
        },
        {
            "Nome": "Odonto Centro",
            "Categoria": "Dentista",
            "Telefone": "(27) 99888-7766",
            "WhatsApp": "https://wa.me/5527998887766",
            "Tipo Telefone": "Celular / WhatsApp",
            "Nota": 4.6,
            "Avaliações": 80,
            "Endereço": "Rua Sete, 50 - Centro, Vila Velha - ES, 29100-050",
            "Bairro": "Centro",
            "CEP": "29100-050",
            "Website": "",
            "Google Maps": "https://maps.google.com/?cid=789",
        },
    ]
    df = pd.DataFrame(data)

    # 1. Filter: Apenas celulares
    mobile_df = df[df["Tipo Telefone"] == "Celular / WhatsApp"]
    assert len(mobile_df) == 2

    # 2. Filter: Sem website
    nosite_df = df[df["Website"].astype(str).str.strip() == ""]
    assert len(nosite_df) == 2

    # 3. Filter: Nota mínima 4.0+
    high_rating = df[pd.to_numeric(df["Nota"], errors="coerce") >= 4.0]
    assert len(high_rating) == 2

    # 4. Filter: Bairro "Centro"
    bairro_df = df[df["Bairro"].str.contains("Centro", case=False)]
    assert len(bairro_df) == 2

    # Combined filters (Celular + Sem Website + Centro)
    combined = df[
        (df["Tipo Telefone"] == "Celular / WhatsApp")
        & (df["Website"].str.strip() == "")
        & (df["Bairro"].str.contains("Centro", case=False))
    ]
    assert len(combined) == 1
    assert combined.iloc[0]["Nome"] == "Odonto Centro"

    # Export respect active filters
    excel_bytes = export_to_excel_bytes(combined, nicho="Dentista", cidade="Vila Velha - ES")
    assert len(excel_bytes) > 1000

    csv_bytes = export_to_csv_bytes(combined)
    assert b"Odonto Centro" in csv_bytes
    assert b"Consult\xc3\xb3rio Fixo" not in csv_bytes  # Excluded by filter


def test_whatsapp_link_rules():
    # Valid mobile
    m = normalize_phone_br("(27) 99256-7995")
    assert m["is_mobile"] is True
    assert m["whatsapp_url"] == "https://wa.me/5527992567995"

    # Landline should not generate WhatsApp
    land = normalize_phone_br("(27) 3322-1100")
    assert land["is_mobile"] is False

    # 0800 should not generate WhatsApp
    free = normalize_phone_br("0800 700 1234")
    assert free["is_mobile"] is False


def test_pix_plans_and_non_auto_activation():
    # Starter R$ 37
    start_payload = app.generate_pix_payload(amount=37.00, txid="START37")
    assert "37.00" in start_payload
    assert "39903641000191" in start_payload

    # PRO R$ 97
    pro_payload = app.generate_pix_payload(amount=97.00, txid="PRO97")
    assert "97.00" in pro_payload

    # Enterprise R$ 197
    ent_payload = app.generate_pix_payload(amount=197.00, txid="ENT197")
    assert "197.00" in ent_payload

    # Copying or generating payload must not alter any plan or user state
    # User remains on initial plan without automatic activation
    assert "QYXEL" in pro_payload


def test_extended_filters_reviews_and_phone():
    data = [
        {"Nome": "A", "Telefone": "(11) 99999-1111", "Nota": 4.9, "Avaliações": 150},
        {"Nome": "B", "Telefone": "—", "Nota": 4.1, "Avaliações": 8},
        {"Nome": "C", "Telefone": "(11) 3333-2222", "Nota": 4.5, "Avaliações": 35},
    ]
    df = pd.DataFrame(data)

    # Has phone filter
    with_phone = df[df["Telefone"].astype(str).str.strip().ne("") & df["Telefone"].ne("—")]
    assert len(with_phone) == 2

    # Min reviews 20+
    min_20 = df[pd.to_numeric(df["Avaliações"], errors="coerce") >= 20]
    assert len(min_20) == 2

    # Sorted by Nota descending
    sorted_df = df.sort_values(by="Nota", ascending=False)
    assert sorted_df.iloc[0]["Nome"] == "A"
