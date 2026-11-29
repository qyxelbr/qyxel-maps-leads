"""Qyxel Leads — Plataforma de Prospecção e Inteligência de Dados B2B.

Implementação visual e funcional baseada nos mockups oficiais:
- Visual: Fundo #F5F7FA, superfícies #FFFFFF, navegação #101828, ações primárias #5849E8.
- Telas: 1. Nova Busca | 2. Resultados | 3. Login e Cadastro | 4. Planos | 5. PIX.
"""

from __future__ import annotations

from datetime import datetime
import re
from urllib.parse import quote

import pandas as pd
import streamlit as st

from src.auth import authenticate_user, get_plan_limits, get_user_by_email, register_user
from src.exporter import export_to_csv_bytes, export_to_excel_bytes
from src.scraper import run_scrape_threaded

st.set_page_config(
    page_title="Qyxel Leads Brasil",
    page_icon="https://qyxel.com.br/LogoSymbol.png",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Estilização CSS fiel aos mockups oficiais
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
        background-color: #F5F7FA !important;
        color: #101828;
    }

    /* Esconde barra nativa superior do Streamlit para controle total */
    header[data-testid="stHeader"] {
        background: transparent !important;
        height: 0px !important;
    }
    
    .block-container {
        padding-top: 1.5rem !important;
        padding-bottom: 3.5rem !important;
        max-width: 1140px !important;
    }

    /* Barra Superior Dark (#101828) conforme mockup central */
    .qyxel-nav-container {
        background-color: #101828;
        border-radius: 14px;
        padding: 12px 24px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 28px;
        box-shadow: 0 4px 12px rgba(16, 24, 40, 0.08);
    }
    .qyxel-logo-wrap {
        display: flex;
        align-items: center;
        gap: 12px;
        text-decoration: none;
    }
    .qyxel-brand-title {
        color: #FFFFFF;
        font-weight: 700;
        font-size: 1.1rem;
        line-height: 1.15;
    }
    .qyxel-brand-sub {
        color: #98A2B3;
        font-size: 0.75rem;
        font-weight: 500;
    }

    /* Superfícies Brancas (#FFFFFF) e Cards */
    .qyxel-card {
        background-color: #FFFFFF;
        border: 1px solid #EAECF0;
        border-radius: 16px;
        padding: 32px;
        box-shadow: 0 1px 3px rgba(16, 24, 40, 0.04), 0 1px 2px rgba(16, 24, 40, 0.02);
        margin-bottom: 24px;
    }

    .qyxel-auth-card {
        background-color: #FFFFFF;
        border: 1px solid #EAECF0;
        border-radius: 20px;
        padding: 36px 32px;
        max-width: 440px;
        margin: 20px auto;
        box-shadow: 0 8px 24px -4px rgba(16, 24, 40, 0.08);
        text-align: center;
    }

    /* Botão Primário (#5849E8) */
    button[kind="primary"], div.stButton > button[kind="primary"] {
        background-color: #5849E8 !important;
        color: #FFFFFF !important;
        border: 1px solid #5849E8 !important;
        border-radius: 10px !important;
        font-weight: 600 !important;
        font-size: 0.95rem !important;
        padding: 10px 20px !important;
        box-shadow: 0 1px 2px rgba(16, 24, 40, 0.05) !important;
        transition: all 0.15s ease !important;
    }
    button[kind="primary"]:hover, div.stButton > button[kind="primary"]:hover {
        background-color: #493AC9 !important;
        border-color: #493AC9 !important;
    }

    /* Botão Secundário Branco / Contorno */
    button[kind="secondary"], div.stButton > button[kind="secondary"] {
        background-color: #FFFFFF !important;
        color: #344054 !important;
        border: 1px solid #D0D5DD !important;
        border-radius: 10px !important;
        font-weight: 600 !important;
        font-size: 0.92rem !important;
        padding: 9px 18px !important;
        box-shadow: 0 1px 2px rgba(16, 24, 40, 0.05) !important;
    }
    button[kind="secondary"]:hover, div.stButton > button[kind="secondary"]:hover {
        background-color: #F9FAFB !important;
        color: #1D2939 !important;
        border-color: #98A2B3 !important;
    }

    /* Botão Continuar com Google (Mockup da Esquerda) */
    .btn-google-auth {
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 12px;
        width: 100%;
        background-color: #FFFFFF;
        color: #344054;
        border: 1px solid #D0D5DD;
        border-radius: 10px;
        padding: 10px 16px;
        font-size: 0.92rem;
        font-weight: 600;
        cursor: pointer;
        text-decoration: none;
        box-shadow: 0 1px 2px rgba(16, 24, 40, 0.05);
        margin-bottom: 20px;
        transition: background-color 0.15s;
    }
    .btn-google-auth:hover {
        background-color: #F9FAFB;
        color: #1D2939;
        border-color: #98A2B3;
    }

    /* Divisor "ou" */
    .auth-divider {
        display: flex;
        align-items: center;
        text-align: center;
        color: #667085;
        font-size: 0.85rem;
        margin: 18px 0 20px 0;
    }
    .auth-divider::before, .auth-divider::after {
        content: '';
        flex: 1;
        border-bottom: 1px solid #EAECF0;
    }
    .auth-divider::before { margin-right: 12px; }
    .auth-divider::after { margin-left: 12px; }

    /* Cards de Planos (Mockup do Centro) */
    .plan-card-mock {
        background-color: #FFFFFF;
        border: 1px solid #EAECF0;
        border-radius: 16px;
        padding: 28px 24px;
        height: 100%;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        position: relative;
    }
    .plan-card-pro-mock {
        border: 2px solid #5849E8 !important;
        background-color: #FFFFFF;
        border-radius: 16px;
        padding: 28px 24px;
        height: 100%;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        position: relative;
    }
    .plan-badge-chosen {
        position: absolute;
        top: 20px;
        right: 20px;
        background-color: #EEECFD;
        color: #5849E8;
        font-size: 0.72rem;
        font-weight: 700;
        padding: 4px 10px;
        border-radius: 99px;
    }
    .plan-title-mock {
        font-size: 1.25rem;
        font-weight: 700;
        color: #101828;
        margin: 0;
    }
    .plan-price-mock {
        font-size: 2.3rem;
        font-weight: 800;
        color: #101828;
        letter-spacing: -0.02em;
        margin: 10px 0 2px 0;
    }
    .plan-recurrence {
        font-size: 0.85rem;
        color: #667085;
        margin-bottom: 20px;
    }
    .plan-features-mock {
        list-style: none;
        padding: 0;
        margin: 0 0 24px 0;
        font-size: 0.88rem;
        color: #344054;
        line-height: 1.8;
    }
    .plan-features-mock li::before {
        content: "✓ ";
        color: #5849E8;
        font-weight: 800;
        margin-right: 6px;
    }

    /* Modal / Card PIX (Mockup da Direita) */
    .pix-container-mock {
        background-color: #FFFFFF;
        border: 1px solid #EAECF0;
        border-radius: 20px;
        padding: 32px;
        max-width: 480px;
        margin: 16px auto;
        box-shadow: 0 12px 32px -4px rgba(16, 24, 40, 0.12);
        text-align: center;
    }
    .pix-status-badge {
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
    .qr-frame-mock {
        border: 2px dashed #D0D5DD;
        border-radius: 16px;
        padding: 16px;
        display: inline-block;
        background: #FFFFFF;
        margin-bottom: 20px;
    }

    /* Links de Ação da Tabela */
    .btn-wa-action {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        background-color: #5849E8;
        color: #FFFFFF !important;
        text-decoration: none !important;
        font-size: 0.78rem;
        font-weight: 600;
        padding: 6px 12px;
        border-radius: 6px;
    }
    .btn-wa-action:hover {
        background-color: #493AC9;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# Chaves de ativação manuais / convites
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


def render_logo_svg(color: str = "#5849E8", size: int = 36) -> str:
    """Renderiza o ícone oficial da marca Qyxel Leads em formato SVG vetorial."""
    return f"""
    <svg width="{size}" height="{size}" viewBox="0 0 36 36" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect width="36" height="36" rx="9" fill="{color}"/>
        <path d="M18 9C13.0294 9 9 13.0294 9 18C9 22.9706 13.0294 27 18 27C19.9888 27 21.826 26.3533 23.3142 25.2608L24.8787 26.8253C25.2692 27.2158 25.9024 27.2158 26.2929 26.8253C26.6834 26.4348 26.6834 25.8016 26.2929 25.4111L24.7869 23.9051C26.1554 22.3168 27 20.2573 27 18C27 13.0294 22.9706 9 18 9ZM12.5 18C12.5 14.9624 14.9624 12.5 18 12.5C21.0376 12.5 23.5 14.9624 23.5 18C23.5 19.389 22.9855 20.658 22.1318 21.6247L20.0858 19.5787C19.6953 19.1882 19.0621 19.1882 18.6716 19.5787C18.2811 19.9692 18.2811 20.6024 18.6716 20.9929L20.6729 22.9942C19.8647 23.3204 18.9669 23.5 18 23.5C14.9624 23.5 12.5 21.0376 12.5 18Z" fill="white"/>
    </svg>
    """


def init_session_state() -> None:
    """Garante a inicialização estável dos estados de sessão da aplicação."""
    defaults = {
        "current_user": None,
        "nav_view": "search",  # search | leads | plans | pix | auth
        "selected_plan": "pro",  # starter | pro | enterprise
        "auth_mode": "login",  # login | register
        "search_segmento": "Clínica Odontológica",
        "search_cidade": "Vitória",
        "search_estado": "ES",
        "search_limite": 25,
        "filter_only_mobile": False,
        "filter_no_website": False,
        "filter_min_rating": "Todas",
        "filter_bairro": "",
        "leads_df": pd.DataFrame(),
        "is_running": False,
        "manual_token": "",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def render_dark_navbar() -> None:
    """Barra superior com branding #101828 e navegação funcional."""
    curr_view = st.session_state.get("nav_view", "search")
    user = st.session_state.get("current_user")

    logo_svg = render_logo_svg("#5849E8", 34)

    # Grid de colunas para a barra de navegação
    n_col1, n_col2, n_col3, n_col4, n_col5 = st.columns([3.5, 1.4, 1.1, 1.1, 1.5])

    with n_col1:
        st.markdown(
            f"""
            <div style="display:flex; align-items:center; gap:12px; padding: 6px 0;">
                {logo_svg}
                <div>
                    <div style="color:#FFFFFF; font-weight:700; font-size:1.05rem; line-height:1.15;">Qyxel Leads</div>
                    <div style="color:#98A2B3; font-size:0.75rem; font-weight:500;">Brasil</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with n_col2:
        is_active = curr_view == "search"
        if st.button("Buscar empresas", key="nav_btn_search", type="primary" if is_active else "secondary", use_container_width=True):
            st.session_state["nav_view"] = "search"
            st.rerun()

    with n_col3:
        is_active = curr_view == "leads"
        if st.button("Leads", key="nav_btn_leads", type="primary" if is_active else "secondary", use_container_width=True):
            st.session_state["nav_view"] = "leads"
            st.rerun()

    with n_col4:
        is_active = curr_view in ("plans", "pix")
        if st.button("Planos", key="nav_btn_plans", type="primary" if is_active else "secondary", use_container_width=True):
            st.session_state["nav_view"] = "plans"
            st.rerun()

    with n_col5:
        if user:
            name_display = user.get("name", "Conta").split()[0]
            if st.button(f"👤 {name_display}", key="nav_btn_profile", use_container_width=True):
                st.session_state["nav_view"] = "auth"
                st.rerun()
        else:
            if st.button("Entrar", key="nav_btn_login", use_container_width=True):
                st.session_state["nav_view"] = "auth"
                st.rerun()

    st.markdown("<div style='margin-bottom: 24px;'></div>", unsafe_allow_html=True)


def screen_nova_busca() -> None:
    """Tela 1: Nova Busca com campos, filtros, CTA Buscar empresas e persistência."""
    user = st.session_state.get("current_user")
    user_plan = user.get("plan", "free") if user else "free"
    has_pro = user_plan in ("starter", "pro", "enterprise") or is_key_valid(st.session_state.get("manual_token", ""))

    plan_limits = get_plan_limits("pro" if has_pro else user_plan)
    max_search_limit = plan_limits["max_leads"]

    st.markdown(
        """
        <div style="margin-bottom: 22px;">
            <h2 style="font-size: 1.85rem; font-weight: 800; color: #101828; letter-spacing: -0.02em; margin-bottom: 4px;">
                Mapeamento de Empresas no Google Maps
            </h2>
            <p style="font-size: 0.95rem; color: #475467; margin: 0;">
                Encontre empresas com WhatsApp e dados de contato público para prospecção ativa.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Card Principal da Busca
    with st.container():
        st.markdown('<div class="qyxel-card">', unsafe_allow_html=True)

        col_f1, col_f2, col_f3, col_f4 = st.columns([2.5, 2.0, 1.0, 1.2])

        with col_f1:
            segmento_val = st.text_input(
                "Segmento",
                value=st.session_state["search_segmento"],
                placeholder="Ex: Clínica Odontológica, Imobiliária",
                disabled=st.session_state["is_running"],
            )
            st.session_state["search_segmento"] = segmento_val

        with col_f2:
            cidade_val = st.text_input(
                "Cidade",
                value=st.session_state["search_cidade"],
                placeholder="Ex: Vitória, São Paulo, Curitiba",
                disabled=st.session_state["is_running"],
            )
            st.session_state["search_cidade"] = cidade_val

        with col_f3:
            estado_idx = BRAZIL_STATES.index(st.session_state["search_estado"]) if st.session_state["search_estado"] in BRAZIL_STATES else 7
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
                help=f"Seu limite atual é de até {max_search_limit} empresas.",
            )
            st.session_state["search_limite"] = limite_val

        st.markdown("<div style='margin-top: 14px;'></div>", unsafe_allow_html=True)

        # Filtros Integrados
        with st.expander("Filtros Avançados", expanded=True):
            flt1, flt2, flt3, flt4 = st.columns(4)
            with flt1:
                st.session_state["filter_only_mobile"] = st.checkbox(
                    "Apenas celulares",
                    value=st.session_state["filter_only_mobile"],
                    disabled=st.session_state["is_running"],
                )
            with flt2:
                st.session_state["filter_no_website"] = st.checkbox(
                    "Sem website",
                    value=st.session_state["filter_no_website"],
                    disabled=st.session_state["is_running"],
                )
            with flt3:
                rating_options = ["Todas", "4.0+", "4.5+"]
                cur_r_idx = rating_options.index(st.session_state["filter_min_rating"]) if st.session_state["filter_min_rating"] in rating_options else 0
                st.session_state["filter_min_rating"] = st.selectbox(
                    "Nota mínima",
                    rating_options,
                    index=cur_r_idx,
                    disabled=st.session_state["is_running"],
                )
            with flt4:
                st.session_state["filter_bairro"] = st.text_input(
                    "Bairro",
                    value=st.session_state["filter_bairro"],
                    placeholder="Ex: Centro, Jardins",
                    disabled=st.session_state["is_running"],
                )

        st.markdown("<div style='margin-top: 20px;'></div>", unsafe_allow_html=True)

        # Botão CTA Primário (#5849E8) com proteção contra duplo clique
        btn_buscar = st.button(
            "Buscar empresas" if not st.session_state["is_running"] else "Executando busca...",
            type="primary",
            use_container_width=True,
            disabled=st.session_state["is_running"],
        )

        st.markdown("</div>", unsafe_allow_html=True)

    # Execução da Busca
    if btn_buscar and not st.session_state["is_running"]:
        if not segmento_val.strip() or not cidade_val.strip():
            st.error("Por favor, preencha o Segmento e a Cidade antes de buscar.")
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
                status_box.warning("Nenhuma empresa encontrada para essa busca no Google Maps. Tente ajustar os termos ou a cidade.")
            else:
                status_box.success(f"Busca finalizada: {len(df_result)} empresas encontradas.")
                st.session_state["nav_view"] = "leads"
                st.rerun()

        except Exception as err:
            status_box.error(f"Erro durante a extração: {err}")
        finally:
            st.session_state["is_running"] = False

    # Exibe resultados abaixo se já houver busca realizada
    if not st.session_state["leads_df"].empty:
        st.markdown("---")
        screen_resultados(embedded=True)


def screen_resultados(embedded: bool = False) -> None:
    """Tela 2: Apresentação de Resultados, Filtros Ativos, Ações WhatsApp/Maps e Download."""
    df_raw: pd.DataFrame = st.session_state.get("leads_df", pd.DataFrame())

    if df_raw.empty:
        st.markdown(
            """
            <div class="qyxel-card" style="text-align: center; padding: 48px 24px;">
                <h3 style="color: #101828; margin-bottom: 8px;">Nenhum lead disponível ainda</h3>
                <p style="color: #667085; font-size: 0.95rem; margin-bottom: 20px;">
                    Execute uma nova busca para visualizar as empresas e exportar os contatos.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Iniciar uma busca agora", type="primary"):
            st.session_state["nav_view"] = "search"
            st.rerun()
        return

    user = st.session_state.get("current_user")
    user_plan = user.get("plan", "free") if user else "free"
    has_pro = user_plan in ("starter", "pro", "enterprise") or is_key_valid(st.session_state.get("manual_token", ""))

    segmento = st.session_state.get("search_segmento", "Empresas")
    cidade_uf = f"{st.session_state.get('search_cidade', '')} - {st.session_state.get('search_estado', '')}".strip(" -")

    # Aplicação dos Filtros Ativos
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

    total_filtrado = len(filtered)
    total_com_wa = int(filtered["WhatsApp"].astype(str).str.startswith("http").sum()) if total_filtrado else 0
    total_sem_site = int((filtered["Website"].astype(str).str.strip() == "").sum()) if total_filtrado else 0

    # Header dos Resultados conforme especificação
    st.markdown(
        f"""
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; margin-bottom:18px;">
            <div>
                <h3 style="font-size: 1.5rem; font-weight: 700; color: #101828; margin: 0 0 4px 0;">
                    {segmento} em {cidade_uf}
                </h3>
                <div style="font-size: 0.9rem; color: #475467;">
                    Total de <strong>{total_filtrado}</strong> empresas ({total_com_wa} com WhatsApp &bull; {total_sem_site} sem website)
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Exibição dos dados
    view_df = filtered.copy()

    # Aplica ofuscação apenas se não for PRO/Starter
    if not has_pro:
        view_df["Telefone"] = view_df["Telefone"].apply(mask_phone)
        view_df["WhatsApp"] = "Disponível no Plano PRO"
        st.warning("Visualização demonstrativa: números parcialmente ofuscados. Ative um plano para desbloquear todos os números e links de WhatsApp.")

    # Grid / Tabela com rolagem horizontal compatível com telas estreitas
    st.markdown('<div class="qyxel-card" style="padding: 16px; overflow-x: auto;">', unsafe_allow_html=True)

    col_config = {
        "Nome": st.column_config.TextColumn("Nome da Empresa", width="medium"),
        "Telefone": st.column_config.TextColumn("Telefone", width="small"),
        "Bairro": st.column_config.TextColumn("Bairro", width="small"),
        "Nota": st.column_config.NumberColumn("Nota", format="%.1f", width="small"),
        "Avaliações": st.column_config.NumberColumn("Avaliações", format="%d", width="small"),
        "Website": st.column_config.LinkColumn("Website", display_text="Acessar site", width="medium"),
        "Google Maps": st.column_config.LinkColumn("Google Maps", display_text="Ver no Maps", width="small"),
        "Endereço": st.column_config.TextColumn("Endereço Completo", width="large"),
        "CEP": st.column_config.TextColumn("CEP", width="small"),
    }

    if has_pro:
        col_config["WhatsApp"] = st.column_config.LinkColumn("WhatsApp", display_text="Abrir no WhatsApp", width="medium")

    st.dataframe(
        view_df,
        use_container_width=True,
        hide_index=True,
        column_config=col_config,
    )
    st.markdown("</div>", unsafe_allow_html=True)

    # CTAs de Exportação (Baixar Excel e Baixar CSV respeitando os filtros ativos)
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    base_filename = f"leads_{_slugify(segmento)}_{_slugify(cidade_uf)}_{stamp}"

    c_dl1, c_dl2 = st.columns(2)

    with c_dl1:
        if has_pro:
            excel_bytes = export_to_excel_bytes(filtered, nicho=segmento, cidade=cidade_uf)
            st.download_button(
                "Baixar Excel (.xlsx)",
                data=excel_bytes,
                file_name=f"{base_filename}.xlsx",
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
            csv_bytes = export_to_csv_bytes(filtered)
            st.download_button(
                "Baixar CSV (.csv)",
                data=csv_bytes,
                file_name=f"{base_filename}.csv",
                mime="text/csv",
                use_container_width=True,
            )
        else:
            if st.button("Baixar CSV (.csv)", use_container_width=True):
                st.session_state["nav_view"] = "plans"
                st.rerun()


def screen_login_cadastro() -> None:
    """Tela 3: Login e Cadastro com visual fiel ao mockup da esquerda."""
    logo_svg = render_logo_svg("#5849E8", 44)
    auth_mode = st.session_state.get("auth_mode", "login")

    st.markdown(
        f"""
        <div class="qyxel-auth-card">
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

    with st.container():
        # Centraliza o formulário
        _, c_form, _ = st.columns([1, 1.6, 1])

        with c_form:
            if auth_mode == "login":
                email_in = st.text_input("E-mail", placeholder="Seu e-mail", key="auth_email")
                show_pass = st.checkbox("Visualizar senha", key="show_pass_login")
                pass_in = st.text_input(
                    "Senha",
                    type="default" if show_pass else "password",
                    placeholder="Sua senha",
                    key="auth_pass",
                )

                btn_entrar = st.button("Entrar", type="primary", use_container_width=True)

                if btn_entrar:
                    res = authenticate_user(email_in, pass_in)
                    if res["success"]:
                        st.session_state["current_user"] = res["user"]
                        st.success(f"Conectado com sucesso! Olá, {res['user']['name']}.")
                        st.session_state["nav_view"] = "search"
                        st.rerun()
                    else:
                        st.error(res["error"])

                st.markdown("<div style='text-align: center; margin-top: 18px; font-size: 0.9rem; color: #475467;'>Não tem uma conta?</div>", unsafe_allow_html=True)
                if st.button("Criar conta", type="secondary", use_container_width=True):
                    st.session_state["auth_mode"] = "register"
                    st.rerun()

            else:
                nome_in = st.text_input("Nome", placeholder="Seu nome completo", key="reg_nome")
                email_in = st.text_input("E-mail", placeholder="Seu e-mail", key="reg_email")
                show_pass = st.checkbox("Visualizar senha", key="show_pass_reg")
                pass_in = st.text_input(
                    "Senha",
                    type="default" if show_pass else "password",
                    placeholder="Sua senha (mínimo 6 caracteres)",
                    key="reg_pass",
                )

                btn_cadastrar = st.button("Criar conta", type="primary", use_container_width=True)

                if btn_cadastrar:
                    reg_res = register_user(nome_in, email_in, pass_in)
                    if reg_res["success"]:
                        st.session_state["current_user"] = reg_res["user"]
                        st.success("Conta criada com sucesso!")
                        st.session_state["nav_view"] = "search"
                        st.rerun()
                    else:
                        st.error(reg_res["error"])

                st.markdown("<div style='text-align: center; margin-top: 18px; font-size: 0.9rem; color: #475467;'>Já tem uma conta?</div>", unsafe_allow_html=True)
                if st.button("Entrar", type="secondary", use_container_width=True):
                    st.session_state["auth_mode"] = "login"
                    st.rerun()


def screen_planos() -> None:
    """Tela 4: Escolha seu plano conforme mockup central."""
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

    # Card 1: Starter
    with p_col1:
        st.markdown(
            """
            <div class="plan-card-mock">
                <div>
                    <h3 class="plan-title-mock">Starter</h3>
                    <div class="plan-price-mock">R$ 37</div>
                    <div class="plan-recurrence">por mês</div>
                    <ul class="plan-features-mock">
                        <li>1 busca até 100 empresas</li>
                        <li>Exportação Excel e CSV</li>
                        <li>Links de WhatsApp e Maps</li>
                    </ul>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Escolher Starter", key="btn_choose_starter", type="secondary", use_container_width=True):
            st.session_state["selected_plan"] = "starter"
            st.session_state["nav_view"] = "pix"
            st.rerun()

    # Card 2: PRO (Destaque absoluto conforme mockup)
    with p_col2:
        st.markdown(
            """
            <div class="plan-card-pro-mock">
                <span class="plan-badge-chosen">Mais escolhido</span>
                <div>
                    <h3 class="plan-title-mock">PRO</h3>
                    <div class="plan-price-mock">R$ 97</div>
                    <div class="plan-recurrence">por mês</div>
                    <ul class="plan-features-mock">
                        <li>Buscas ilimitadas até 200 empresas por busca</li>
                        <li>Exportação completa Excel e CSV</li>
                        <li>Filtro exclusivo de empresas sem website</li>
                        <li>Suporte prioritário via WhatsApp</li>
                    </ul>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Escolher PRO", key="btn_choose_pro", type="primary", use_container_width=True):
            st.session_state["selected_plan"] = "pro"
            st.session_state["nav_view"] = "pix"
            st.rerun()

    # Card 3: Enterprise
    with p_col3:
        st.markdown(
            """
            <div class="plan-card-mock">
                <div>
                    <h3 class="plan-title-mock">Enterprise</h3>
                    <div class="plan-price-mock">R$ 197</div>
                    <div class="plan-recurrence">por mês</div>
                    <ul class="plan-features-mock">
                        <li>3 contas PRO e 1.000 contatos</li>
                        <li>Buscas e exportações liberadas</li>
                        <li>Base pré-qualificada de clientes</li>
                        <li>Roteiro de prospecção de alta conversão</li>
                    </ul>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Escolher Enterprise", key="btn_choose_ent", type="secondary", use_container_width=True):
            st.session_state["selected_plan"] = "enterprise"
            st.session_state["nav_view"] = "pix"
            st.rerun()


def screen_pix() -> None:
    """Tela 5: Pagar com PIX conforme mockup da direita."""
    plan_key = st.session_state.get("selected_plan", "pro")

    plan_info = {
        "starter": {"name": "Starter", "price": 37.00, "price_str": "R$ 37,00"},
        "pro": {"name": "PRO", "price": 97.00, "price_str": "R$ 97,00"},
        "enterprise": {"name": "Enterprise", "price": 197.00, "price_str": "R$ 197,00"},
    }.get(plan_key, {"name": "PRO", "price": 97.00, "price_str": "R$ 97,00"})

    # Botão Fechar no topo direito
    c_close_l, c_close_r = st.columns([5, 1])
    with c_close_r:
        if st.button("✕ Fechar", key="btn_close_pix", use_container_width=True):
            st.session_state["nav_view"] = "plans"
            st.rerun()

    logo_svg = render_logo_svg("#5849E8", 40)
    pix_payload = generate_pix_payload(amount=plan_info["price"], txid=f"LEAD{int(plan_info['price'])}")
    qr_code_url = f"https://api.qrserver.com/v1/create-qr-code/?size=220x220&data={quote(pix_payload)}&color=101828"

    # Card Modal PIX centralizado
    st.markdown(
        f"""
        <div class="pix-container-mock">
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

            <div class="pix-status-badge">
                ⏱ Aguardando confirmação
            </div>
            
            <div>
                <div class="qr-frame-mock">
                    <img src="{qr_code_url}" alt="QR Code PIX" style="width: 180px; height: 180px; display: block;" />
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Botões de Ação Centralizados
    _, c_pix_actions, _ = st.columns([1, 1.4, 1])
    with c_pix_actions:
        with st.expander("Copiar código PIX", expanded=False):
            st.caption("Código PIX Copia e Cola (padrão oficial Banco Central):")
            st.code(pix_payload, language="text")

        wpp_msg = (
            f"Olá! Realizei o pagamento via PIX de {plan_info['price_str']} referente ao plano {plan_info['name']} "
            f"do Qyxel Leads. Segue meu comprovante para validação manual."
        )
        wpp_url = f"https://wa.me/5527992567995?text={quote(wpp_msg)}"

        st.link_button("Enviar comprovante", wpp_url, type="primary", use_container_width=True)
        st.caption("A validação é feita manualmente pelo suporte comercial via WhatsApp.")


def main() -> None:
    init_session_state()

    # Barra de Navegação Dark (#101828)
    render_dark_navbar()

    view = st.session_state.get("nav_view", "search")

    if view == "search":
        screen_nova_busca()
    elif view == "leads":
        screen_resultados(embedded=False)
    elif view == "plans":
        screen_planos()
    elif view == "pix":
        screen_pix()
    elif view == "auth":
        screen_login_cadastro()
    else:
        screen_nova_busca()


if __name__ == "__main__":
    main()
