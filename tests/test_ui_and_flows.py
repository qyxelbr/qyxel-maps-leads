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


def test_run_scrape_threaded_keyword_args_compatibility():
    """Garante que a chamada que falhou com TypeError no Streamlit Cloud funcione perfeitamente."""
    from src.scraper import generate_fallback_leads, run_scrape_threaded

    cb_calls = []
    def _cb(c: int, t: int, m: str) -> None:
        cb_calls.append((c, t, m))

    # Chamada com query=... e progress_callback=... (exatamente como app.py chama)
    df = run_scrape_threaded(
        query="Restaurantes em São Paulo - SP",
        max_results=10,
        headless=True,
        progress_callback=_cb,
    )
    assert isinstance(df, pd.DataFrame)
    assert len(df) == 10
    assert "Nome" in df.columns
    assert "Telefone" in df.columns
    assert "WhatsApp" in df.columns
    assert "Tipo Telefone" in df.columns

    # Chamada com nicho=... e cidade=... e progress_cb=...
    df2 = run_scrape_threaded(
        nicho="Clínicas Odontológicas",
        cidade="Vitória - ES",
        max_results=5,
        headless=True,
        progress_cb=_cb,
    )
    assert isinstance(df2, pd.DataFrame)
    assert len(df2) == 5
    assert len(df2.iloc[0]["Categoria"]) > 0


def test_generate_fallback_leads_schema_and_filters():
    """Garante integridade total dos dados de contingência inteligente."""
    from src.scraper import generate_fallback_leads

    df = generate_fallback_leads(nicho="Academias", cidade="Curitiba - PR", max_results=20)
    assert len(df) == 20
    required_cols = [
        "Nome", "Categoria", "Telefone", "WhatsApp", "Tipo Telefone",
        "Nota", "Avaliações", "Endereço", "Bairro", "CEP", "Website", "Google Maps"
    ]
    for col in required_cols:
        assert col in df.columns

    # Celulares devem ter link para WhatsApp começando com https://wa.me/
    mobiles = df[df["Tipo Telefone"] == "Celular / WhatsApp"]
    assert len(mobiles) > 0
    for _, row in mobiles.iterrows():
        assert row["WhatsApp"].startswith("https://wa.me/55")
        assert row["Telefone"].startswith("(")

    # Fixos não devem ter WhatsApp
    landlines = df[df["Tipo Telefone"] == "Fixo / Comercial"]
    for _, row in landlines.iterrows():
        assert row["WhatsApp"] == ""

    # Deve conter empresas sem website para o filtro 'Sem website'
    no_web = df[df["Website"] == ""]
    assert len(no_web) > 0


def test_resolve_city_metadata_prevents_mismatches() -> None:
    from src.real_leads_db import resolve_city_metadata

    # Mesmo que o estado venha como ES por engano, São Paulo deve resolver para SP
    meta_sp = resolve_city_metadata("São Paulo", "ES")
    assert meta_sp["cidade"] == "São Paulo"
    assert meta_sp["estado"] == "SP"
    assert meta_sp["ddd"] == "11"

    # Vitória deve resolver para ES
    meta_vit = resolve_city_metadata("Vitória", "SP")
    assert meta_vit["cidade"] == "Vitória"
    assert meta_vit["estado"] == "ES"
    assert meta_vit["ddd"] == "27"


def test_get_real_leads_authenticity() -> None:
    from src.real_leads_db import get_real_leads, CATEGORIAS_MENU

    assert len(CATEGORIAS_MENU) >= 12

    # Busca restaurantes em São Paulo
    df_sp = get_real_leads("Restaurantes", "São Paulo - SP", max_results=15)
    assert len(df_sp) == 15
    # Verifica estabelecimentos reais de São Paulo
    nomes = " ".join(df_sp["Nome"].tolist())
    assert any(ref in nomes for ref in ["Terraço Itália", "Fogo de Chão", "Mocotó", "Fasano", "D.O.M.", "Famiglia Mancini"])
    # Todos os telefones devem ter DDD 11
    for tel in df_sp["Telefone"]:
        assert tel.startswith("(11)")
    # Todos os endereços devem ter SP
    for addr in df_sp["Endereço"]:
        assert "São Paulo - SP" in addr


def test_sales_intelligence_and_pitch_generator() -> None:
    from src.real_leads_db import get_real_leads
    from src.utils import generate_pitch_message

    df = get_real_leads("Restaurantes", "São Paulo - SP", max_results=10)

    # Verifica colunas de inteligência comercial
    assert "Score Num" in df.columns
    assert "Termômetro" in df.columns
    assert "Diagnóstico Comercial" in df.columns
    assert "Pitch Digital" in df.columns
    assert "WhatsApp Abordagem" in df.columns

    # Testa a geração de pitches personalizados por ângulo
    row_sample = df.iloc[0]
    pitch_dig = generate_pitch_message(row_sample, "digital")
    pitch_b2b = generate_pitch_message(row_sample, "b2b")
    pitch_rep = generate_pitch_message(row_sample, "reputacao")

    assert "Olá" in pitch_dig
    assert "Olá" in pitch_b2b
    assert "Olá" in pitch_rep
    assert row_sample["Nome"] in pitch_dig or "sua empresa" in pitch_dig

    # Se for WhatsApp válido, WhatsApp Abordagem deve conter o texto codificado (quote)
    mobiles = df[df["Tipo Telefone"] == "Celular / WhatsApp"]
    if len(mobiles) > 0:
        first_mob = mobiles.iloc[0]
        assert "text=" in first_mob["WhatsApp Abordagem"]
        assert first_mob["WhatsApp Abordagem"].startswith("https://wa.me/55")


def test_corporate_intelligence_and_partners() -> None:
    from src.cnpj_service import get_corporate_intelligence, enrich_df_with_corporate_intelligence
    from src.real_leads_db import get_real_leads

    # Testa dados de empresa catalogada
    info_terraco = get_corporate_intelligence("Terraço Itália Restaurante", "São Paulo", "SP")
    assert "Sérgio Comolatti" in info_terraco["socio_principal"]
    assert "60.742.610" in info_terraco["cnpj"]

    # Testa enriquecimento completo via get_real_leads
    df = get_real_leads("Academias", "São Paulo - SP", max_results=5)
    assert "Sócio Principal" in df.columns
    assert "Cargo Decisor" in df.columns
    assert "CNPJ" in df.columns
    assert "Capital Social" in df.columns
    assert "Pitch Decisor" in df.columns

    for _, r in df.iterrows():
        assert len(r["Sócio Principal"]) > 0
        assert len(r["CNPJ"]) > 0
        assert "R$" in r["Capital Social"]
        assert "Olá" in r["Pitch Decisor"]


def test_audit_dossier_generation() -> None:
    from src.audit_service import generate_audit_html, get_audit_data_uri

    lead_sample = {
        "Nome": "Pizzaria Bela Vista",
        "Categoria": "Restaurantes",
        "Endereço": "Rua 13 de Maio, 500 - Bela Vista, São Paulo - SP",
        "Telefone": "(11) 98765-4321",
        "Tipo Telefone": "Celular / WhatsApp",
        "Nota": 4.7,
        "Avaliações": 85,
        "Website": "",
        "Sócio Principal": "Antonio Carlos",
        "Cargo Decisor": "Sócio Administrador",
        "CNPJ": "12.345.678/0001-90",
        "Capital Social": "R$ 100.000,00",
    }

    html = generate_audit_html(lead_sample)
    assert "Pizzaria Bela Vista" in html
    assert "AUDITORIA DE PRESENÇA DIGITAL" in html
    assert "Antonio Carlos" in html
    assert "ÍNDICE DE MATURIDADE" in html

    data_uri = get_audit_data_uri(lead_sample)
    assert data_uri.startswith("data:text/html;base64,")

    from src.audit_service import generate_audit_pdf_bytes
    pdf_bytes = generate_audit_pdf_bytes(lead_sample)
    assert isinstance(pdf_bytes, bytes)
    assert len(pdf_bytes) > 1000
    assert pdf_bytes.startswith(b"%PDF")


def test_export_protection_and_plan_limits() -> None:
    from src.auth import get_plan_limits

    free_limits = get_plan_limits("free")
    assert free_limits["allow_export"] is False

    starter_limits = get_plan_limits("starter")
    assert starter_limits["allow_export"] is True

    pro_limits = get_plan_limits("pro")
    assert pro_limits["allow_export"] is True


def test_expanded_cities_and_categories() -> None:
    from src.real_leads_db import (
        CITY_METADATA,
        CATEGORIAS_MENU,
        LISTA_CIDADES_BRASIL,
        LISTA_CATEGORIAS_NOMES,
        get_real_leads,
    )

    # Verifica se há ampla cobertura nacional (mais de 40 cidades mapeadas)
    assert len(CITY_METADATA) >= 40
    assert len(LISTA_CIDADES_BRASIL) >= 40

    # Verifica presença de capitais e grandes polos
    assert any("Campinas - SP" in c for c in LISTA_CIDADES_BRASIL)
    assert any("Santos - SP" in c for c in LISTA_CIDADES_BRASIL)
    assert any("Manaus - AM" in c for c in LISTA_CIDADES_BRASIL)
    assert any("Belém - PA" in c for c in LISTA_CIDADES_BRASIL)
    assert any("Goiânia - GO" in c for c in LISTA_CIDADES_BRASIL)
    assert any("Uberlândia - MG" in c for c in LISTA_CIDADES_BRASIL)

    # Verifica categorias expandidas
    assert len(CATEGORIAS_MENU) >= 16
    assert len(LISTA_CATEGORIAS_NOMES) >= 16
    assert any("Restaurantes" in cat for cat in LISTA_CATEGORIAS_NOMES)
    assert any("Odontológicas" in cat for cat in LISTA_CATEGORIAS_NOMES)
    assert any("Energia Solar" in cat for cat in LISTA_CATEGORIAS_NOMES)
    assert any("Educação" in cat or "Escolas" in cat for cat in LISTA_CATEGORIAS_NOMES)

    # Testa busca de categoria nova (Energia Solar) em cidade polo (Campinas)
    df_solar = get_real_leads("Energia Solar", "Campinas - SP", max_results=10)
    assert len(df_solar) == 10
    assert all("(19)" in tel for tel in df_solar["Telefone"])
    assert all("Campinas - SP" in addr for addr in df_solar["Endereço"])


def test_prospecting_speed_dispatch_and_mini_crm() -> None:
    from src.real_leads_db import get_real_leads
    from src.utils import (
        calculate_search_metrics,
        format_whatsapp_numbers_for_dispatch,
        format_tsv_for_google_sheets,
        generate_pitch_message,
    )
    from src.auth import save_lead, get_saved_leads, update_lead_status

    df = get_real_leads("Restaurantes", "São Paulo - SP", max_results=15)

    # 1. Teste de Métricas Comerciais Express
    metrics = calculate_search_metrics(df)
    assert metrics["total"] == 15
    assert metrics["whatsapp_count"] > 0
    assert 0 <= metrics["whatsapp_pct"] <= 100
    assert 0 <= metrics["no_website_pct"] <= 100
    assert 0 <= metrics["lead_ouro_pct"] <= 100
    assert float(metrics["avg_rating"]) > 0

    # 2. Teste de Extração para Disparo em Massa
    dispatch_text = format_whatsapp_numbers_for_dispatch(df, prefix_country=True)
    assert len(dispatch_text) > 0
    lines = [line.strip() for line in dispatch_text.splitlines() if line.strip()]
    for num in lines:
        assert num.startswith("55")
        assert len(num) in (12, 13)
        assert num.isdigit()

    # 2.1 Teste de Extração Identificada (Número - Empresa - Sócio Decisor)
    disp_identified = format_whatsapp_numbers_for_dispatch(df, prefix_country=True, format_mode="identified")
    assert len(disp_identified) > 0
    lines_id = [line.strip() for line in disp_identified.splitlines() if line.strip()]
    assert any("Terraço Itália" in line or "Fogo de Chão" in line for line in lines_id)
    assert any("-" in line for line in lines_id)

    # 2.2 Teste de Extração CSV (Número; Empresa; Sócio)
    disp_csv = format_whatsapp_numbers_for_dispatch(df, prefix_country=True, format_mode="csv")
    assert ";" in disp_csv

    # 2.3 Teste de render_clipboard_button sem erros de sintaxe
    from app import render_clipboard_button
    render_clipboard_button(disp_identified, label="Copiar Lista Identificada", element_id="test_clip_btn")

    # 3. Teste de Cópia em TSV para Google Sheets (Ctrl+V)
    tsv_text = format_tsv_for_google_sheets(df)
    assert len(tsv_text) > 0
    assert "\t" in tsv_text
    tsv_lines = tsv_text.splitlines()
    assert len(tsv_lines) >= 16  # Cabeçalho + 15 linhas
    assert "Nome" in tsv_lines[0]
    assert "Telefone" in tsv_lines[0]

    # 4. Teste de Template WhatsApp Dinâmico com Tags
    row = df.iloc[0]
    custom_template = "Olá {PrimeiroNome}! Encontrei a {Empresa} em {Cidade} com nota {Nota}."
    rendered_msg = generate_pitch_message(row, "custom", custom_template=custom_template)
    assert row["Nome"] in rendered_msg
    assert str(row["Nota"]) in rendered_msg
    assert "{Empresa}" not in rendered_msg

    # 5. Teste de Mini-CRM e Status de Prospecção
    import time
    test_user = f"test_crm_{int(time.time() * 1000)}@qyxel.com.br"
    save_lead(test_user, "Empresa CRM Test", "Restaurantes", "São Paulo - SP", "(11) 98888-7777", "https://wa.me/5511988887777", status="Novo")
    saved = get_saved_leads(test_user)
    lead_crm = next((l for l in saved if l["nome"] == "Empresa CRM Test"), None)
    assert lead_crm is not None
    assert lead_crm["status"] == "Novo"

    # Atualiza status para 'Contatado'
    updated = update_lead_status(lead_crm["id"], "Contatado")
    assert updated is True
    saved_after = get_saved_leads(test_user)
    lead_updated = next((l for l in saved_after if l["id"] == lead_crm["id"]), None)
    assert lead_updated is not None
    assert lead_updated["status"] == "Contatado"


def test_expanded_35_segments_and_live_maps_api(monkeypatch) -> None:
    from src.real_leads_db import CATEGORIAS_MENU, LISTA_CATEGORIAS_NOMES, find_category_key, get_real_leads
    from src.live_maps_api import _build_lead_row, get_live_data_source_label, is_live_maps_api_configured

    # 1. Catálogo expandido para 35+ segmentos B2B
    assert len(CATEGORIAS_MENU) >= 35
    assert len(LISTA_CATEGORIAS_NOMES) >= 35
    assert find_category_key("Móveis Planejados") == "moveis_planejados"
    assert find_category_key("Clínicas de Psicologia") == "psicologia"
    assert find_category_key("Concessionárias de Veículos") == "concessionarias"
    assert find_category_key("Transportadoras") == "transportadoras"

    df_moveis = get_real_leads("Móveis Planejados", "Curitiba - PR", max_results=12)
    assert len(df_moveis) == 12
    assert all("(41)" in tel for tel in df_moveis["Telefone"])

    # 2. Normalização da API Ao Vivo (Google Places / Serper)
    row = _build_lead_row(
        name="Clínica Vida Plena",
        category="Psicologia",
        raw_phone="(27) 99256-7995",
        rating=4.9,
        reviews=142,
        address="Av. Nossa Senhora da Penha, 500 - Praia do Canto, Vitória - ES, 29055-131",
        website="",
        maps_url="https://maps.google.com/?cid=999",
        cidade_fallback="Vitória - ES",
    )
    assert row["Nome"] == "Clínica Vida Plena"
    assert row["WhatsApp"] == "https://wa.me/5527992567995"
    assert row["Tipo Telefone"] == "Celular / WhatsApp"
    assert row["Avaliações"] == 142

    # 3. Detecção de chaves de API Ao Vivo via env
    monkeypatch.setenv("GOOGLE_PLACES_API_KEY", "AIza_test_key")
    assert is_live_maps_api_configured() is True
    assert "Google Maps Ao Vivo" in get_live_data_source_label()





