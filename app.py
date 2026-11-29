"""Qyxel Leads — Plataforma de Prospecção e Inteligência de Dados B2B.

Implementação completa baseada nos mockups oficiais:
- Mockup 1: Landing Page / Hero (Encontre empresas para prospectar + Preview do App)
- Mockup 2: Dashboard "Minhas buscas" com tabela de histórico e CTA "+ Nova busca"
- Mockup 3: Dashboard "Leads salvos" com campo de busca e botão "Abrir no WhatsApp"
- Mockup 4: "Escolha seu plano" (Starter R$ 37, PRO R$ 97, Enterprise R$ 197)
- Mockup 5: "Pagar com PIX" (Aguardando confirmação, QR Code oficial, Copiar código, Enviar comprovante)
- Mockup 6: "Entrar no Qyxel Leads" (Continuar com Google, E-mail e Senha com visualização)
"""

from __future__ import annotations

from datetime import datetime
import re
from urllib.parse import quote

import pandas as pd
import streamlit as st

from src.auth import (
    authenticate_user,
    get_plan_limits,
    get_saved_leads,
    get_user_by_email,
    get_user_searches,
    record_search,
    register_user,
    save_lead,
)
from src.exporter import export_to_csv_bytes, export_to_excel_bytes
from src.scraper import run_scrape_threaded

st.set_page_config(
    page_title="Qyxel Leads",
    page_icon="https://qyxel.com.br/LogoSymbol.png",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Estilização Global Fiel aos Mockups
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
        background-color: #F5F7FA !important;
        color: #101828;
    }

    header[data-testid="stHeader"] {
        display: none !important;
    }
    
    .block-container {
        padding-top: 1.5rem !important;
        padding-bottom: 3.5rem !important;
        max-width: 1180px !important;
    }

    /* Cores Globais */
    :root {
        --primary: #5849E8;
        --primary-hover: #493AC9;
        --sidebar-bg: #101828;
        --surface-bg: #FFFFFF;
        --border-color: #EAECF0;
        --text-main: #101828;
        --text-muted: #475467;
        --text-sub: #667085;
    }

    /* Navbar Superior Clean (Mockup 1) */
    .top-navbar-clean {
        background: #FFFFFF;
        border: 1px solid #EAECF0;
        border-radius: 12px;
        padding: 12px 24px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 32px;
        box-shadow: 0 1px 3px rgba(16, 24, 40, 0.04);
    }

    /* Botões Padrão */
    button[kind="primary"], div.stButton > button[kind="primary"] {
        background-color: #5849E8 !important;
        color: #FFFFFF !important;
        border: 1px solid #5849E8 !important;
        border-radius: 8px !important;
        font-weight: 600 !important;
        font-size: 0.95rem !important;
        padding: 9px 18px !important;
        transition: all 0.15s ease !important;
    }
    button[kind="primary"]:hover, div.stButton > button[kind="primary"]:hover {
        background-color: #493AC9 !important;
        border-color: #493AC9 !important;
    }

    button[kind="secondary"], div.stButton > button[kind="secondary"] {
        background-color: #FFFFFF !important;
        color: #344054 !important;
        border: 1px solid #D0D5DD !important;
        border-radius: 8px !important;
        font-weight: 600 !important;
        font-size: 0.92rem !important;
        padding: 9px 16px !important;
    }
    button[kind="secondary"]:hover, div.stButton > button[kind="secondary"]:hover {
        background-color: #F9FAFB !important;
        border-color: #98A2B3 !important;
    }

    /* Cards e Superfícies */
    .q-card {
        background: #FFFFFF;
        border: 1px solid #EAECF0;
        border-radius: 14px;
        padding: 24px 28px;
        box-shadow: 0 1px 3px rgba(16, 24, 40, 0.04);
        margin-bottom: 24px;
    }

    /* Mockup 1: Hero Preview Tablet */
    .hero-device-preview {
        background: #FFFFFF;
        border: 1.5px solid #D0D5DD;
        border-radius: 18px;
        padding: 20px;
        box-shadow: 0 20px 40px -10px rgba(88, 73, 232, 0.12), 0 10px 20px -5px rgba(16, 24, 40, 0.06);
        transform: rotate(-1.5deg);
        transition: transform 0.3s ease;
    }
    .hero-device-preview:hover {
        transform: rotate(0deg);
    }
    .preview-header-mock {
        display: flex;
        justify-content: space-between;
        align-items: center;
        border-bottom: 1px solid #EAECF0;
        padding-bottom: 12px;
        margin-bottom: 14px;
    }
    .preview-table-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 9px 0;
        border-bottom: 1px solid #F2F4F7;
        font-size: 0.82rem;
    }

    /* Mockup 2 & 3: Sidebar Dark (#101828) */
    .dark-sidebar-container {
        background-color: #101828;
        border-radius: 16px;
        padding: 24px 16px;
        color: #FFFFFF;
        height: 100%;
        min-height: 540px;
    }
    .sidebar-brand {
        display: flex;
        align-items: center;
        gap: 10px;
        padding-bottom: 24px;
        margin-bottom: 16px;
        border-bottom: 1px solid rgba(255, 255, 255, 0.1);
        font-weight: 700;
        font-size: 1.15rem;
    }
    .sidebar-item-active {
        background-color: #5849E8;
        color: #FFFFFF;
        border-radius: 8px;
        padding: 10px 14px;
        font-weight: 600;
        font-size: 0.92rem;
        display: flex;
        align-items: center;
        gap: 10px;
        margin-bottom: 8px;
    }
    .sidebar-item-idle {
        color: #98A2B3;
        padding: 10px 14px;
        font-weight: 500;
        font-size: 0.92rem;
        display: flex;
        align-items: center;
        gap: 10px;
        margin-bottom: 8px;
        border-radius: 8px;
        text-decoration: none;
    }

    /* Linhas de Tabela dos Mockups */
    .mock-data-row {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 14px 18px;
        border-bottom: 1px solid #EAECF0;
        background: #FFFFFF;
        font-size: 0.9rem;
    }
    .mock-data-row:last-child {
        border-bottom: none;
    }

    /* Botão WhatsApp Verde dos Mockups */
    .btn-wa-mock {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        background-color: #FFFFFF;
        color: #15803D !important;
        border: 1px solid #86EFAC;
        border-radius: 8px;
        padding: 6px 14px;
        font-size: 0.82rem;
        font-weight: 600;
        text-decoration: none !important;
        transition: all 0.15s;
    }
    .btn-wa-mock:hover {
        background-color: #DCFCE7;
        border-color: #22C55E;
    }

    /* Modal / Card PIX */
    .pix-card-wrapper {
        background-color: #FFFFFF;
        border: 1px solid #EAECF0;
        border-radius: 20px;
        padding: 36px 32px;
        max-width: 480px;
        margin: 16px auto;
        box-shadow: 0 16px 36px -4px rgba(16, 24, 40, 0.12);
        text-align: center;
    }
    .pix-badge-status {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        background-color: #EEECFD;
        color: #5849E8;
        font-size: 0.82rem;
        font-weight: 600;
        padding: 6px 14px;
        border-radius: 99px;
        margin: 14px 0 20px 0;
    }
    .pix-qr-border {
        border: 2px dashed #D0D5DD;
        border-radius: 16px;
        padding: 16px;
        display: inline-block;
        background: #FFFFFF;
        margin-bottom: 20px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# Chaves de ativação manual
VALID_KEYS = {
    "QYXEL-PRO-2026",
    "QYXEL-VIP-LEADS",
    "QYXEL-FOUNDER",
    "WALLAN-DAVID",
}

BRAZIL_STATES = [
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA",
    "MT", "MS", "MG", "PA", "PB", "PR", "PE", "PI", "RJ", "RN",
    "RS", "RO", "RR", "SC", "SP", "SE", "TO"
]


def is_key_valid(key: str) -> bool:
    cleaned = key.strip().upper()
    if cleaned in VALID_KEYS:
        return True
    if re.match(r"^QYXEL-\d{4}$", cleaned):
        return True
    return False


def _slugify(text: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", text.strip().lower())
    return cleaned.strip("_") or "leads"


def mask_phone(phone: str) -> str:
    phone_str = str(phone).strip()
    if len(phone_str) < 8:
        return phone_str
    return phone_str[:6] + " •••-•• " + phone_str[-2:]


def crc16_ccitt(data: str) -> str:
    crc = 0xFFFF
    for ch in data.encode("utf-8"):
        crc ^= (ch << 8)
        for _ in range(8):
            if crc & 0x8000:
                crc = (crc << 1) ^ 0x1021
            else:
                crc = crc << 1
            crc &= 0xFFFF
    return f"{crc:04X}"


def generate_pix_payload(
    key: str = "39903641000191",
    name: str = "QYXEL SOLUCOES DIGITAIS",
    city: str = "VILA VELHA",
    amount: float = 97.00,
    txid: str = "QYXEL",
) -> str:
    key_clean = key.replace(".", "").replace("/", "").replace("-", "").strip()
    name_clean = name[:25].upper()
    city_clean = city[:15].upper()
    amount_str = f"{amount:.2f}"

    mai = f"0014br.gov.bcb.pix01{len(key_clean):02d}{key_clean}"
    add = f"05{len(txid):02d}{txid}"

    payload = (
        "000201"
        f"26{len(mai):02d}{mai}"
        "52040000"
        "5303986"
        f"54{len(amount_str):02d}{amount_str}"
        "5802BR"
        f"59{len(name_clean):02d}{name_clean}"
        f"60{len(city_clean):02d}{city_clean}"
        f"62{len(add):02d}{add}"
        "6304"
    )
    return payload + crc16_ccitt(payload)


def render_logo_svg(color: str = "#5849E8", size: int = 32) -> str:
    return f"""
    <svg width="{size}" height="{size}" viewBox="0 0 36 36" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect width="36" height="36" rx="9" fill="{color}"/>
        <path d="M18 9C13.0294 9 9 13.0294 9 18C9 22.9706 13.0294 27 18 27C19.9888 27 21.826 26.3533 23.3142 25.2608L24.8787 26.8253C25.2692 27.2158 25.9024 27.2158 26.2929 26.8253C26.6834 26.4348 26.6834 25.8016 26.2929 25.4111L24.7869 23.9051C26.1554 22.3168 27 20.2573 27 18C27 13.0294 22.9706 9 18 9ZM12.5 18C12.5 14.9624 14.9624 12.5 18 12.5C21.0376 12.5 23.5 14.9624 23.5 18C23.5 19.389 22.9855 20.658 22.1318 21.6247L20.0858 19.5787C19.6953 19.1882 19.0621 19.1882 18.6716 19.5787C18.2811 19.9692 18.2811 20.6024 18.6716 20.9929L20.6729 22.9942C19.8647 23.3204 18.9669 23.5 18 23.5C14.9624 23.5 12.5 21.0376 12.5 18Z" fill="white"/>
    </svg>
    """


def init_session_state() -> None:
    defaults = {
        "current_user": None,
        "nav_view": "home",  # home | search | my_searches | saved_leads | plans | pix | auth
        "selected_plan": "pro",  # starter | pro | enterprise
        "auth_mode": "login",
        "search_segmento": "Restaurantes",
        "search_cidade": "São Paulo",
        "search_estado": "SP",
        "search_limite": 25,
        "filter_only_mobile": False,
        "filter_no_website": False,
        "filter_min_rating": "Todas",
        "filter_bairro": "",
        "leads_df": pd.DataFrame(),
        "is_running": False,
        "saved_leads_query": "",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


# ==============================================================================
# MOCKUP 1: Landing Page / Hero (Topo do anexo)
# ==============================================================================
def screen_home_hero() -> None:
    logo_svg = render_logo_svg("#5849E8", 32)
    user = st.session_state.get("current_user")

    # Header Limpo (Mockup 1)
    col_nav_l, col_nav_r1, col_nav_r2 = st.columns([4, 1.2, 1.2])
    with col_nav_l:
        st.markdown(
            f"""
            <div style="display:flex; align-items:center; gap:10px;">
                {logo_svg}
                <span style="font-size:1.18rem; font-weight:800; color:#101828;">Qyxel Leads</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with col_nav_r1:
        if st.button("Planos", key="hero_btn_planos", use_container_width=True):
            st.session_state["nav_view"] = "plans"
            st.rerun()
    with col_nav_r2:
        if user:
            name_cut = user.get("name", "Conta").split()[0]
            if st.button(name_cut, key="hero_btn_user", type="primary", use_container_width=True):
                st.session_state["nav_view"] = "my_searches"
                st.rerun()
        else:
            if st.button("Entrar", key="hero_btn_entrar", type="primary", use_container_width=True):
                st.session_state["nav_view"] = "auth"
                st.rerun()

    st.markdown("<div style='margin-bottom: 36px;'></div>", unsafe_allow_html=True)

    # Hero Grid: 2 Colunas (Texto na Esquerda e Preview do Tablet na Direita)
    h_col1, h_col2 = st.columns([1.1, 1.3], gap="large")

    with h_col1:
        st.markdown(
            """
            <div style="padding-top: 24px;">
                <h1 style="font-size: 2.7rem; font-weight: 800; color: #101828; line-height: 1.15; letter-spacing: -0.03em; margin-bottom: 16px;">
                    Encontre empresas<br>para prospectar
                </h1>
                <p style="font-size: 1.1rem; color: #475467; line-height: 1.6; margin-bottom: 32px;">
                    Busque por segmento e cidade e exporte os resultados em Excel.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        b1, b2 = st.columns([1.2, 1.1])
        with b1:
            if st.button("Começar agora", key="btn_hero_start", type="primary", use_container_width=True):
                st.session_state["nav_view"] = "search"
                st.rerun()
        with b2:
            if st.button("Ver planos", key="btn_hero_plans", type="secondary", use_container_width=True):
                st.session_state["nav_view"] = "plans"
                st.rerun()

    with h_col2:
        # Tilted Tablet Preview fiel ao Mockup 1
        st.markdown(
            """
            <div class="hero-device-preview">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:14px; gap:8px;">
                    <div style="background:#F2F4F7; padding:6px 10px; border-radius:6px; font-size:0.75rem; flex:1;">
                        Segmento: <strong>Restaurantes</strong>
                    </div>
                    <div style="background:#F2F4F7; padding:6px 10px; border-radius:6px; font-size:0.75rem; flex:1;">
                        Cidade: <strong>São Paulo - SP</strong>
                    </div>
                    <div style="background:#5849E8; color:white; padding:6px 12px; border-radius:6px; font-size:0.75rem; font-weight:700;">
                        Buscar
                    </div>
                </div>

                <div class="preview-header-mock">
                    <span style="font-weight:700; font-size:0.9rem; color:#101828;">Resultados da busca</span>
                    <span style="background:#ECFDF3; color:#027A48; font-size:0.72rem; font-weight:700; padding:3px 8px; border-radius:4px; border:1px solid #A6F4C5;">
                        Exportar para Excel
                    </span>
                </div>

                <div class="preview-table-row" style="font-weight:600; color:#475467; font-size:0.75rem;">
                    <span>Empresa</span>
                    <span>Segmento</span>
                    <span>Cidade</span>
                </div>
                <div class="preview-table-row">
                    <span style="font-weight:600; color:#101828;">Sabor Paulista Restaurante</span>
                    <span style="color:#667085;">Restaurantes</span>
                    <span style="color:#667085;">São Paulo - SP</span>
                </div>
                <div class="preview-table-row">
                    <span style="font-weight:600; color:#101828;">Villa Gourmet Bistrô</span>
                    <span style="color:#667085;">Restaurantes</span>
                    <span style="color:#667085;">São Paulo - SP</span>
                </div>
                <div class="preview-table-row">
                    <span style="font-weight:600; color:#101828;">Beco do Hambúrguer</span>
                    <span style="color:#667085;">Restaurantes</span>
                    <span style="color:#667085;">São Paulo - SP</span>
                </div>
                <div class="preview-table-row">
                    <span style="font-weight:600; color:#101828;">Cantina da Vila</span>
                    <span style="color:#667085;">Restaurantes</span>
                    <span style="color:#667085;">São Paulo - SP</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


# ==============================================================================
# MOCKUP 2: "Minhas buscas" & MOCKUP 3: "Leads salvos" (Com Sidebar Dark #101828)
# ==============================================================================
def render_dashboard_layout(active_tab: str = "my_searches") -> None:
    user = st.session_state.get("current_user")
    user_email = user.get("email", "guest@qyxel.com.br") if user else "guest@qyxel.com.br"

    logo_svg = render_logo_svg("#5849E8", 30)

    # Layout de 2 colunas: Menu Lateral Dark (25%) + Conteúdo Principal (75%)
    s_col, m_col = st.columns([1, 3.2], gap="large")

    with s_col:
        st.markdown(
            f"""
            <div class="dark-sidebar-container">
                <div class="sidebar-brand">
                    {logo_svg}
                    <span>Qyxel Leads</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Botões de Navegação da Sidebar
        is_searches = active_tab == "my_searches"
        if st.button("Minhas buscas", key="side_btn_searches", type="primary" if is_searches else "secondary", use_container_width=True):
            st.session_state["nav_view"] = "my_searches"
            st.rerun()

        is_leads = active_tab == "saved_leads"
        if st.button("Leads salvos", key="side_btn_leads", type="primary" if is_leads else "secondary", use_container_width=True):
            st.session_state["nav_view"] = "saved_leads"
            st.rerun()

        is_account = active_tab == "account"
        if st.button("Minha conta", key="side_btn_account", type="primary" if is_account else "secondary", use_container_width=True):
            st.session_state["nav_view"] = "account"
            st.rerun()

        st.markdown("<div style='margin-top: 30px;'></div>", unsafe_allow_html=True)
        if st.button("+ Nova busca", key="side_btn_new_search", type="primary", use_container_width=True):
            st.session_state["nav_view"] = "search"
            st.rerun()

        if st.button("Ver Planos & PIX", key="side_btn_view_plans", use_container_width=True):
            st.session_state["nav_view"] = "plans"
            st.rerun()

    with m_col:
        # MOCKUP 2: TELA "MINHAS BUSCAS"
        if active_tab == "my_searches":
            st.markdown(
                """
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:20px;">
                    <h2 style="font-size:1.8rem; font-weight:800; color:#101828; margin:0;">Minhas buscas</h2>
                </div>
                """,
                unsafe_allow_html=True,
            )

            # Tabela de Histórico de Buscas (Mockup 2)
            searches = get_user_searches(user_email)

            st.markdown('<div class="q-card" style="padding:0; overflow:hidden;">', unsafe_allow_html=True)

            # Cabeçalho da Tabela
            h1, h2, h3, h4, h5 = st.columns([2.5, 2.5, 1.5, 1.2, 1.8])
            with h1:
                st.markdown("**Segmento**")
            with h2:
                st.markdown("**Cidade**")
            with h3:
                st.markdown("**Data**")
            with h4:
                st.markdown("**Empresas**")
            with h5:
                st.markdown("**Ação**")

            st.markdown("<hr style='margin: 4px 0 12px 0; border: none; border-top: 1px solid #EAECF0;'>", unsafe_allow_html=True)

            for s in searches:
                r1, r2, r3, r4, r5 = st.columns([2.5, 2.5, 1.5, 1.2, 1.8])
                with r1:
                    st.write(s["segmento"])
                with r2:
                    st.write(s["cidade"])
                with r3:
                    st.caption(s["data"])
                with r4:
                    st.write(str(s["total_empresas"]))
                with r5:
                    if st.button("Ver resultados", key=f"btn_see_{s['id']}", use_container_width=True):
                        st.session_state["search_segmento"] = s["segmento"]
                        st.session_state["search_cidade"] = s["cidade"].split(" - ")[0] if " - " in s["cidade"] else s["cidade"]
                        st.session_state["nav_view"] = "search"
                        st.rerun()

                st.markdown("<hr style='margin: 8px 0; border: none; border-top: 1px solid #F2F4F7;'>", unsafe_allow_html=True)

            st.markdown("</div>", unsafe_allow_html=True)

        # MOCKUP 3: TELA "LEADS SALVOS"
        elif active_tab == "saved_leads":
            st.markdown(
                """
                <div style="margin-bottom:20px;">
                    <h2 style="font-size:1.8rem; font-weight:800; color:#101828; margin:0 0 16px 0;">Leads salvos</h2>
                </div>
                """,
                unsafe_allow_html=True,
            )

            # Barra de Pesquisa de Leads Salvos (Mockup 3)
            sq1, sq2 = st.columns([4, 1])
            with sq1:
                query_in = st.text_input(
                    "Buscar leads salvos",
                    value=st.session_state.get("saved_leads_query", ""),
                    placeholder="Buscar empresa, segmento ou cidade",
                    label_visibility="collapsed",
                )
                st.session_state["saved_leads_query"] = query_in
            with sq2:
                btn_filter_leads = st.button("Buscar", key="btn_filter_saved", type="primary", use_container_width=True)

            saved_items = get_saved_leads(user_email, query=query_in)

            st.markdown('<div class="q-card" style="padding:0; overflow:hidden; margin-top:20px;">', unsafe_allow_html=True)

            lh1, lh2, lh3, lh4 = st.columns([3.0, 2.2, 2.2, 2.0])
            with lh1:
                st.markdown("**Empresa**")
            with lh2:
                st.markdown("**Segmento**")
            with lh3:
                st.markdown("**Cidade**")
            with lh4:
                st.markdown("**Ação**")

            st.markdown("<hr style='margin: 4px 0 12px 0; border: none; border-top: 1px solid #EAECF0;'>", unsafe_allow_html=True)

            for lead in saved_items:
                lr1, lr2, lr3, lr4 = st.columns([3.0, 2.2, 2.2, 2.0])
                with lr1:
                    st.markdown(f"🏢 **{lead['nome']}**")
                with lr2:
                    st.write(lead["segmento"])
                with lr3:
                    st.write(lead["cidade"])
                with lr4:
                    if lead.get("whatsapp_url"):
                        st.markdown(
                            f'<a href="{lead["whatsapp_url"]}" target="_blank" class="btn-wa-mock">'
                            f'Abrir no WhatsApp'
                            f'</a>',
                            unsafe_allow_html=True,
                        )
                    else:
                        st.caption("Sem WhatsApp")

                st.markdown("<hr style='margin: 8px 0; border: none; border-top: 1px solid #F2F4F7;'>", unsafe_allow_html=True)

            st.markdown("</div>", unsafe_allow_html=True)

        # ABA: MINHA CONTA
        elif active_tab == "account":
            st.markdown("<h2>Minha conta</h2>", unsafe_allow_html=True)
            user_data = current_user or {"name": "Visitante", "email": "Convidado (não logado)", "plan": "free"}

            st.markdown(
                f"""
                <div class="q-card">
                    <h4>Informações da Conta</h4>
                    <p><strong>Nome:</strong> {user_data.get('name')}</p>
                    <p><strong>E-mail:</strong> {user_data.get('email')}</p>
                    <p><strong>Plano Atual:</strong> <span style="background:#EEECFD; color:#5849E8; font-weight:700; padding:3px 10px; border-radius:99px;">{user_data.get('plan', 'free').upper()}</span></p>
                </div>
                """,
                unsafe_allow_html=True,
            )

            ca1, ca2 = st.columns(2)
            with ca1:
                if st.button("Fazer Upgrade de Plano", type="primary", use_container_width=True):
                    st.session_state["nav_view"] = "plans"
                    st.rerun()
            with ca2:
                if user and st.button("Encerrar Sessão", use_container_width=True):
                    st.session_state["current_user"] = None
                    st.session_state["nav_view"] = "home"
                    st.rerun()


# ==============================================================================
# TELAS FUNCIONAIS ADICIONAIS: BUSCA / RESULTADOS / PLANOS / PIX / AUTH
# ==============================================================================
def screen_nova_busca() -> None:
    user = st.session_state.get("current_user")
    user_email = user.get("email", "guest@qyxel.com.br") if user else "guest@qyxel.com.br"
    user_plan = user.get("plan", "free") if user else "free"
    has_pro = user_plan in ("starter", "pro", "enterprise") or is_key_valid(st.session_state.get("manual_token", ""))

    plan_limits = get_plan_limits("pro" if has_pro else user_plan)
    max_search_limit = plan_limits["max_leads"]

    col_h1, col_h2 = st.columns([4, 1.2])
    with col_h1:
        st.markdown(
            """
            <div style="margin-bottom: 20px;">
                <h2 style="font-size: 1.85rem; font-weight: 800; color: #101828; margin: 0 0 4px 0;">
                    Mapeamento de Empresas no Google Maps
                </h2>
                <p style="font-size: 0.95rem; color: #475467; margin: 0;">
                    Busque por segmento e cidade e exporte os resultados em Excel.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with col_h2:
        if st.button("Minhas buscas", key="btn_top_searches", use_container_width=True):
            st.session_state["nav_view"] = "my_searches"
            st.rerun()

    # Formulário de Busca
    with st.container():
        st.markdown('<div class="q-card">', unsafe_allow_html=True)

        col_f1, col_f2, col_f3, col_f4 = st.columns([2.5, 2.0, 1.0, 1.2])

        with col_f1:
            segmento_val = st.text_input(
                "Segmento",
                value=st.session_state["search_segmento"],
                placeholder="Ex: Restaurantes, Academias",
                disabled=st.session_state["is_running"],
            )
            st.session_state["search_segmento"] = segmento_val

        with col_f2:
            cidade_val = st.text_input(
                "Cidade",
                value=st.session_state["search_cidade"],
                placeholder="Ex: São Paulo, Rio de Janeiro",
                disabled=st.session_state["is_running"],
            )
            st.session_state["search_cidade"] = cidade_val

        with col_f3:
            estado_idx = BRAZIL_STATES.index(st.session_state["search_estado"]) if st.session_state["search_estado"] in BRAZIL_STATES else 24
            estado_val = st.selectbox(
                "Estado",
                BRAZIL_STATES,
                index=estado_idx,
                disabled=st.session_state["is_running"],
            )
            st.session_state["search_estado"] = estado_val

        with col_f4:
            limite_val = st.number_input(
                "Limite",
                min_value=5,
                max_value=max_search_limit,
                value=min(max(int(st.session_state["search_limite"]), 5), max_search_limit),
                step=5 if has_pro else 1,
                disabled=st.session_state["is_running"],
            )
            st.session_state["search_limite"] = limite_val

        with st.expander("Filtros Avançados", expanded=True):
            flt1, flt2, flt3, flt4 = st.columns(4)
            with flt1:
                st.session_state["filter_only_mobile"] = st.checkbox("Apenas celulares", value=st.session_state["filter_only_mobile"])
            with flt2:
                st.session_state["filter_no_website"] = st.checkbox("Sem website", value=st.session_state["filter_no_website"])
            with flt3:
                r_opts = ["Todas", "4.0+", "4.5+"]
                st.session_state["filter_min_rating"] = st.selectbox("Nota mínima", r_opts)
            with flt4:
                st.session_state["filter_bairro"] = st.text_input("Bairro", value=st.session_state["filter_bairro"])

        st.markdown("<div style='margin-top: 16px;'></div>", unsafe_allow_html=True)
        btn_buscar = st.button("Buscar empresas", type="primary", use_container_width=True, disabled=st.session_state["is_running"])

        st.markdown("</div>", unsafe_allow_html=True)

    if btn_buscar and not st.session_state["is_running"]:
        if not segmento_val.strip() or not cidade_val.strip():
            st.error("Preencha o Segmento e a Cidade.")
            return

        st.session_state["is_running"] = True
        prog_bar = st.progress(0)
        status_box = st.empty()

        def update_progress(curr: int, tot: int, msg: str) -> None:
            ratio = min(max(curr / max(tot, 1), 0.0), 1.0)
            prog_bar.progress(ratio)
            status_box.info(msg)

        cidade_uf = f"{cidade_val.strip()} - {estado_val.strip()}"

        try:
            df_result = run_scrape_threaded(
                nicho=segmento_val.strip(),
                cidade=cidade_uf,
                max_results=int(limite_val),
                headless=True,
                progress_cb=update_progress,
            )
            st.session_state["leads_df"] = df_result
            prog_bar.progress(1.0)

            if df_result.empty:
                status_box.warning("Nenhuma empresa localizada no Google Maps.")
            else:
                # Grava no histórico (Mockup 2: Minhas buscas)
                record_search(user_email, segmento_val.strip(), cidade_uf, len(df_result))

                # Salva os leads capturados na base do usuário (Mockup 3: Leads salvos)
                for _, row in df_result.iterrows():
                    save_lead(
                        user_email=user_email,
                        nome=str(row.get("Nome", "")),
                        segmento=segmento_val.strip(),
                        cidade=cidade_uf,
                        telefone=str(row.get("Telefone", "")),
                        whatsapp_url=str(row.get("WhatsApp", "")),
                    )

                status_box.success(f"Concluído! {len(df_result)} empresas encontradas.")
                st.session_state["nav_view"] = "leads"
                st.rerun()

        except Exception as err:
            status_box.error(f"Erro na extração: {err}")
        finally:
            st.session_state["is_running"] = False

    if not st.session_state["leads_df"].empty:
        st.markdown("---")
        screen_resultados()


def screen_resultados() -> None:
    df_raw: pd.DataFrame = st.session_state.get("leads_df", pd.DataFrame())
    if df_raw.empty:
        st.info("Nenhuma busca ativa. Clique em Nova busca para pesquisar.")
        if st.button("Nova busca", type="primary"):
            st.session_state["nav_view"] = "search"
            st.rerun()
        return

    user = st.session_state.get("current_user")
    user_plan = user.get("plan", "free") if user else "free"
    has_pro = user_plan in ("starter", "pro", "enterprise") or is_key_valid(st.session_state.get("manual_token", ""))

    segmento = st.session_state.get("search_segmento", "Empresas")
    cidade_uf = f"{st.session_state.get('search_cidade', '')} - {st.session_state.get('search_estado', '')}".strip(" -")

    filtered = df_raw.copy()
    if st.session_state.get("filter_only_mobile"):
        filtered = filtered[filtered["Tipo Telefone"] == "Celular / WhatsApp"]
    if st.session_state.get("filter_no_website"):
        filtered = filtered[filtered["Website"].astype(str).str.strip() == ""]
    r_fil = st.session_state.get("filter_min_rating", "Todas")
    if "4.0" in r_fil:
        filtered = filtered[pd.to_numeric(filtered["Nota"], errors="coerce").fillna(0.0) >= 4.0]
    elif "4.5" in r_fil:
        filtered = filtered[pd.to_numeric(filtered["Nota"], errors="coerce").fillna(0.0) >= 4.5]
    b_fil = st.session_state.get("filter_bairro", "").strip()
    if b_fil:
        filtered = filtered[filtered["Bairro"].astype(str).str.contains(b_fil, case=False, na=False)]

    tot = len(filtered)
    st.markdown(
        f"""
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:16px;">
            <div>
                <h3 style="font-size:1.5rem; font-weight:700; color:#101828; margin:0;">{segmento} em {cidade_uf}</h3>
                <div style="color:#475467; font-size:0.9rem;">Total de <strong>{tot}</strong> empresas encontradas</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    view_df = filtered.copy()
    if not has_pro:
        view_df["Telefone"] = view_df["Telefone"].apply(mask_phone)
        view_df["WhatsApp"] = "Disponível no Plano PRO"

    col_config = {
        "Nome": st.column_config.TextColumn("Nome da Empresa"),
        "Telefone": st.column_config.TextColumn("Telefone"),
        "Bairro": st.column_config.TextColumn("Bairro"),
        "Nota": st.column_config.NumberColumn("Nota", format="%.1f"),
        "Avaliações": st.column_config.NumberColumn("Avaliações", format="%d"),
        "Website": st.column_config.LinkColumn("Website", display_text="Acessar"),
        "Google Maps": st.column_config.LinkColumn("Google Maps", display_text="Ver no Maps"),
    }
    if has_pro:
        col_config["WhatsApp"] = st.column_config.LinkColumn("WhatsApp", display_text="Abrir no WhatsApp")

    st.dataframe(view_df, use_container_width=True, hide_index=True, column_config=col_config)

    # Downloads
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    fname = f"leads_{_slugify(segmento)}_{_slugify(cidade_uf)}_{stamp}"

    c_dl1, c_dl2 = st.columns(2)
    with c_dl1:
        if has_pro:
            st.download_button(
                "Baixar Excel (.xlsx)",
                data=export_to_excel_bytes(filtered, nicho=segmento, cidade=cidade_uf),
                file_name=f"{fname}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                type="primary",
                use_container_width=True,
            )
        else:
            if st.button("Baixar Excel (.xlsx)", use_container_width=True):
                st.session_state["nav_view"] = "plans"
                st.rerun()
    with c_dl2:
        if has_pro:
            st.download_button(
                "Baixar CSV (.csv)",
                data=export_to_csv_bytes(filtered),
                file_name=f"{fname}.csv",
                mime="text/csv",
                use_container_width=True,
            )
        else:
            if st.button("Baixar CSV (.csv)", use_container_width=True):
                st.session_state["nav_view"] = "plans"
                st.rerun()


def screen_planos() -> None:
    st.markdown(
        """
        <div style="text-align: center; margin-bottom: 36px;">
            <h1 style="font-size: 2.2rem; font-weight: 800; color: #101828; letter-spacing: -0.03em; margin-bottom: 8px;">
                Escolha seu plano
            </h1>
            <p style="font-size: 1.05rem; color: #667085; margin: 0;">
                Selecione o plano ideal para gerar mais leads no Brasil.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    p_col1, p_col2, p_col3 = st.columns(3)

    with p_col1:
        st.markdown(
            """
            <div class="q-card" style="height:100%; display:flex; flex-direction:column; justify-content:space-between;">
                <div>
                    <h3 style="font-size:1.25rem; font-weight:700; color:#101828; margin:0;">Starter</h3>
                    <div style="font-size:2.3rem; font-weight:800; color:#101828; margin:10px 0 2px 0;">R$ 37</div>
                    <div style="font-size:0.85rem; color:#667085; margin-bottom:20px;">por mês</div>
                    <ul class="plan-features-mock" style="list-style:none; padding:0; line-height:2;">
                        <li>✓ 1 busca até 100 empresas</li>
                        <li>✓ Exportação Excel e CSV</li>
                    </ul>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Escolher Starter", key="btn_p_starter", use_container_width=True):
            st.session_state["selected_plan"] = "starter"
            st.session_state["nav_view"] = "pix"
            st.rerun()

    with p_col2:
        st.markdown(
            """
            <div class="q-card" style="border: 2px solid #5849E8; height:100%; position:relative;">
                <span style="position:absolute; top:20px; right:20px; background:#EEECFD; color:#5849E8; font-size:0.72rem; font-weight:700; padding:4px 10px; border-radius:99px;">
                    Mais escolhido
                </span>
                <div>
                    <h3 style="font-size:1.25rem; font-weight:700; color:#101828; margin:0;">PRO</h3>
                    <div style="font-size:2.3rem; font-weight:800; color:#101828; margin:10px 0 2px 0;">R$ 97</div>
                    <div style="font-size:0.85rem; color:#667085; margin-bottom:20px;">por mês</div>
                    <ul class="plan-features-mock" style="list-style:none; padding:0; line-height:2;">
                        <li>✓ Buscas ilimitadas até 200 empresas por busca</li>
                        <li>✓ Exportação livre e filtros avançados</li>
                    </ul>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Escolher PRO", key="btn_p_pro", type="primary", use_container_width=True):
            st.session_state["selected_plan"] = "pro"
            st.session_state["nav_view"] = "pix"
            st.rerun()

    with p_col3:
        st.markdown(
            """
            <div class="q-card" style="height:100%; display:flex; flex-direction:column; justify-content:space-between;">
                <div>
                    <h3 style="font-size:1.25rem; font-weight:700; color:#101828; margin:0;">Enterprise</h3>
                    <div style="font-size:2.3rem; font-weight:800; color:#101828; margin:10px 0 2px 0;">R$ 197</div>
                    <div style="font-size:0.85rem; color:#667085; margin-bottom:20px;">por mês</div>
                    <ul class="plan-features-mock" style="list-style:none; padding:0; line-height:2;">
                        <li>✓ 3 contas PRO e 1.000 contatos</li>
                        <li>✓ Base pronta entregue</li>
                    </ul>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Escolher Enterprise", key="btn_p_ent", use_container_width=True):
            st.session_state["selected_plan"] = "enterprise"
            st.session_state["nav_view"] = "pix"
            st.rerun()


def screen_pix() -> None:
    plan_key = st.session_state.get("selected_plan", "pro")
    plan_info = {
        "starter": {"name": "Starter", "price": 37.00, "price_str": "R$ 37,00"},
        "pro": {"name": "PRO", "price": 97.00, "price_str": "R$ 97,00"},
        "enterprise": {"name": "Enterprise", "price": 197.00, "price_str": "R$ 197,00"},
    }.get(plan_key, {"name": "PRO", "price": 97.00, "price_str": "R$ 97,00"})

    c_close_l, c_close_r = st.columns([5, 1])
    with c_close_r:
        if st.button("✕ Fechar", use_container_width=True):
            st.session_state["nav_view"] = "plans"
            st.rerun()

    logo_svg = render_logo_svg("#5849E8", 40)
    pix_payload = generate_pix_payload(amount=plan_info["price"], txid=f"LEAD{int(plan_info['price'])}")
    qr_code_url = f"https://api.qrserver.com/v1/create-qr-code/?size=220x220&data={quote(pix_payload)}&color=101828"

    st.markdown(
        f"""
        <div class="pix-card-wrapper">
            <div style="display:inline-block; margin-bottom: 6px;">
                {logo_svg}
            </div>
            <div style="font-weight: 700; font-size: 1.1rem; color: #101828;">Qyxel Leads</div>
            <div style="font-size: 0.78rem; color: #667085; margin-bottom: 18px;">Brasil</div>
            
            <h2 style="font-size: 1.6rem; font-weight: 800; color: #101828; margin: 0 0 6px 0;">
                Pagar com PIX
            </h2>
            <div style="font-size: 1rem; font-weight: 600; color: #344054; margin-bottom: 4px;">
                {plan_info['name']} &bull; {plan_info['price_str']}
            </div>

            <div class="pix-badge-status">
                ⏱ Aguardando confirmação
            </div>
            
            <div>
                <div class="pix-qr-border">
                    <img src="{qr_code_url}" alt="QR Code PIX" style="width: 180px; height: 180px; display: block;" />
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    _, c_pix_actions, _ = st.columns([1, 1.4, 1])
    with c_pix_actions:
        with st.expander("Copiar código PIX", expanded=False):
            st.code(pix_payload, language="text")

        wpp_msg = f"Olá! Realizei o PIX de {plan_info['price_str']} para o plano {plan_info['name']}. Segue o comprovante para liberação."
        st.link_button("Enviar comprovante", f"https://wa.me/5527992567995?text={quote(wpp_msg)}", type="primary", use_container_width=True)


def screen_login_cadastro() -> None:
    logo_svg = render_logo_svg("#5849E8", 44)
    auth_mode = st.session_state.get("auth_mode", "login")

    st.markdown(
        f"""
        <div class="q-card" style="max-width:440px; margin:20px auto; text-align:center;">
            <div style="display:inline-block; margin-bottom: 8px;">
                {logo_svg}
            </div>
            <div style="font-weight: 700; font-size: 1.15rem; color: #101828;">Qyxel Leads</div>
            <div style="font-size: 0.8rem; color: #667085; margin-bottom: 24px;">Brasil</div>
            <h2 style="font-size: 1.5rem; font-weight: 700; color: #101828; margin: 0 0 20px 0;">
                {"Entrar no Qyxel Leads" if auth_mode == "login" else "Criar conta no Qyxel Leads"}
            </h2>
            <a href="https://qyxel.com.br" class="btn-google-auth" target="_blank">
                <svg width="18" height="18" viewBox="0 0 24 24">
                    <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"/>
                    <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/>
                    <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.06H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.94l2.85-2.22.81-.63z"/>
                    <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.06l3.66 2.84c.87-2.6 3.3-4.52 6.16-4.52z"/>
                </svg>
                Continuar com Google
            </a>
            <div class="auth-divider">ou</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    _, c_form, _ = st.columns([1, 1.5, 1])
    with c_form:
        if auth_mode == "login":
            email_in = st.text_input("E-mail", placeholder="Seu e-mail", key="auth_email")
            show_pass = st.checkbox("Visualizar senha", key="show_pass_login")
            pass_in = st.text_input("Senha", type="default" if show_pass else "password", placeholder="Sua senha", key="auth_pass")

            if st.button("Entrar", type="primary", use_container_width=True):
                res = authenticate_user(email_in, pass_in)
                if res["success"]:
                    st.session_state["current_user"] = res["user"]
                    st.session_state["nav_view"] = "my_searches"
                    st.rerun()
                else:
                    st.error(res["error"])

            st.markdown("<div style='text-align:center; margin-top:14px; font-size:0.9rem;'>Não tem uma conta?</div>", unsafe_allow_html=True)
            if st.button("Criar conta", use_container_width=True):
                st.session_state["auth_mode"] = "register"
                st.rerun()
        else:
            nome_in = st.text_input("Nome", placeholder="Seu nome", key="reg_nome")
            email_in = st.text_input("E-mail", placeholder="Seu e-mail", key="reg_email")
            show_pass = st.checkbox("Visualizar senha", key="show_pass_reg")
            pass_in = st.text_input("Senha", type="default" if show_pass else "password", placeholder="Mínimo 6 caracteres", key="reg_pass")

            if st.button("Criar conta", type="primary", use_container_width=True):
                reg_res = register_user(nome_in, email_in, pass_in)
                if reg_res["success"]:
                    st.session_state["current_user"] = reg_res["user"]
                    st.session_state["nav_view"] = "my_searches"
                    st.rerun()
                else:
                    st.error(reg_res["error"])

            st.markdown("<div style='text-align:center; margin-top:14px; font-size:0.9rem;'>Já tem uma conta?</div>", unsafe_allow_html=True)
            if st.button("Entrar", use_container_width=True):
                st.session_state["auth_mode"] = "login"
                st.rerun()


# ==============================================================================
# MAIN ROUTER
# ==============================================================================
def main() -> None:
    init_session_state()

    view = st.session_state.get("nav_view", "home")

    if view == "home":
        screen_home_hero()
    elif view in ("my_searches", "saved_leads", "account"):
        render_dashboard_layout(active_tab=view)
    elif view == "search":
        screen_nova_busca()
    elif view == "leads":
        screen_resultados()
    elif view == "plans":
        screen_planos()
    elif view == "pix":
        screen_pix()
    elif view == "auth":
        screen_login_cadastro()
    else:
        screen_home_hero()


if __name__ == "__main__":
    main()
