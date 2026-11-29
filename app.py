"""Qyxel LeadEngine B2B — Plataforma Profissional de Inteligência e Prospecção."""

from __future__ import annotations

from datetime import datetime
import re
from urllib.parse import quote

import pandas as pd
import streamlit as st

from src.auth import authenticate_user, register_user, upgrade_user_plan
from src.exporter import export_to_csv_bytes, export_to_excel_bytes
from src.scraper import run_scrape_threaded

st.set_page_config(
    page_title="Qyxel LeadEngine B2B — Inteligência Comercial",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Design System Corporativo e Limpo (Zero Emojis de IA)
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Plus Jakarta Sans', -apple-system, sans-serif;
    }
    
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 3rem;
        max-width: 1280px;
    }
    
    /* Top Header */
    .saas-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 14px 0 20px 0;
        border-bottom: 1px solid #E2E8F0;
        margin-bottom: 24px;
    }
    .brand-wrap {
        display: flex;
        align-items: center;
        gap: 10px;
    }
    .brand-logo-text {
        font-size: 1.35rem;
        font-weight: 800;
        color: #0F172A;
        letter-spacing: -0.02em;
    }
    .brand-tag {
        font-size: 0.7rem;
        font-weight: 700;
        background: #0F172A;
        color: #FFFFFF;
        padding: 2px 8px;
        border-radius: 4px;
        letter-spacing: 0.05em;
    }
    
    /* Google Sign In Button */
    .btn-google {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        gap: 12px;
        width: 100%;
        background-color: #FFFFFF;
        color: #1F2937;
        border: 1px solid #D1D5DB;
        border-radius: 8px;
        padding: 10px 16px;
        font-size: 0.92rem;
        font-weight: 600;
        cursor: pointer;
        text-decoration: none;
        transition: background-color 0.15s, border-color 0.15s;
        box-shadow: 0 1px 2px rgba(0, 0, 0, 0.05);
    }
    .btn-google:hover {
        background-color: #F9FAFB;
        border-color: #9CA3AF;
        color: #111827;
    }
    .google-icon {
        width: 18px;
        height: 18px;
    }
    
    /* Badges */
    .badge-status {
        display: inline-block;
        padding: 4px 10px;
        border-radius: 99px;
        font-size: 0.75rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }
    .badge-pro { background: #DCFCE7; color: #166534; border: 1px solid #86EFAC; }
    .badge-demo { background: #FEF3C7; color: #92400E; border: 1px solid #FCD34D; }

    /* Metric Cards */
    div[data-testid="stMetric"] {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
        padding: 14px 18px;
        box-shadow: 0 1px 3px rgba(0,0,0,0.02);
    }
    
    /* Plan Box */
    .plan-box {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 14px;
        padding: 24px;
        height: 100%;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
    }
    .plan-box-highlight {
        border: 2px solid #2563EB;
        background: linear-gradient(180deg, rgba(37, 99, 235, 0.02) 0%, #FFFFFF 100%);
    }
    .plan-tag {
        font-size: 0.72rem;
        font-weight: 700;
        padding: 3px 8px;
        border-radius: 4px;
        display: inline-block;
        margin-bottom: 10px;
    }
    .plan-price-val {
        font-size: 1.9rem;
        font-weight: 800;
        color: #0F172A;
        margin: 8px 0 14px 0;
    }
    .plan-list {
        list-style: none;
        padding: 0;
        margin: 0 0 20px 0;
        font-size: 0.85rem;
        color: #475569;
        line-height: 1.9;
    }
    .plan-list li::before {
        content: "• ";
        color: #2563EB;
        font-weight: 800;
        margin-right: 4px;
    }
    
    /* Footer */
    .saas-footer {
        border-top: 1px solid #E2E8F0;
        padding: 28px 0 16px 0;
        margin-top: 48px;
        color: #64748B;
        font-size: 0.82rem;
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 16px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

VALID_KEYS = {
    "QYXEL-PRO-2026",
    "QYXEL-VIP-LEADS",
    "QYXEL-FOUNDER",
    "WALLAN-DAVID",
}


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


def main() -> None:
    # Gerenciamento de Sessão de Usuário
    if "current_user" not in st.session_state:
        st.session_state["current_user"] = None
    if "leads_df" not in st.session_state:
        st.session_state["leads_df"] = pd.DataFrame()
    if "last_nicho" not in st.session_state:
        st.session_state["last_nicho"] = ""
    if "last_cidade" not in st.session_state:
        st.session_state["last_cidade"] = ""

    current_user = st.session_state["current_user"]

    # Header de Navegação
    h_col1, h_col2 = st.columns([2, 1])
    with h_col1:
        st.markdown(
            """
            <div class="brand-wrap">
                <span class="brand-logo-text">Qyxel LeadEngine</span>
                <span class="brand-tag">B2B DATA</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with h_col2:
        if current_user:
            u_name = current_user.get("name", "Usuário")
            u_plan = current_user.get("plan", "free").upper()
            st.markdown(
                f"<div style='text-align: right; font-size: 0.85rem; color: #475569;'>"
                f"Conectado como <strong>{u_name}</strong> • <span style='color: #2563EB; font-weight:700;'>{u_plan}</span>"
                f"</div>",
                unsafe_allow_html=True,
            )
            if st.button("Encerrar Sessão", key="btn_logout", use_container_width=False):
                st.session_state["current_user"] = None
                st.rerun()
        else:
            st.markdown(
                "<div style='text-align: right; font-size: 0.82rem; color: #64748B; padding-top: 6px;'>"
                "Sessão Convidado (Modo Demonstração)"
                "</div>",
                unsafe_allow_html=True,
            )

    # Painel de Autenticação (Login com Google / E-mail)
    if not current_user:
        with st.expander("Identificação do Usuário: Login com Google ou Criar Conta", expanded=False):
            tab_login, tab_register = st.tabs(["Entrar na Conta", "Criar Nova Conta"])

            with tab_login:
                st.markdown(
                    """
                    <div style="margin-bottom: 16px;">
                        <a href="https://qyxel.com.br" class="btn-google" target="_blank">
                            <svg class="google-icon" viewBox="0 0 24 24">
                                <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"/>
                                <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/>
                                <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.06H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.94l2.85-2.22.81-.63z"/>
                                <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.06l3.66 2.84c.87-2.6 3.3-4.52 6.16-4.52z"/>
                            </svg>
                            Continuar com Google
                        </a>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                st.caption("Ou acesse com seu endereço de e-mail e senha:")
                l_email = st.text_input("Endereço de E-mail", key="login_email", placeholder="seuemail@empresa.com.br")
                l_pass = st.text_input("Senha", type="password", key="login_pass", placeholder="Sua senha de acesso")

                if st.button("Acessar Plataforma", type="primary", use_container_width=True):
                    res = authenticate_user(l_email, l_pass)
                    if res["success"]:
                        st.session_state["current_user"] = res["user"]
                        st.success(f"Bem-vindo de volta, {res['user']['name']}!")
                        st.rerun()
                    else:
                        st.error(res["error"])

            with tab_register:
                st.caption("Crie sua conta para salvar suas buscas e ativar seu plano PRO:")
                r_name = st.text_input("Nome Completo ou Razão Social", key="reg_name", placeholder="Wallan David")
                r_email = st.text_input("Endereço de E-mail", key="reg_email", placeholder="contato@qyxel.com.br")
                r_pass = st.text_input("Definir Senha", type="password", key="reg_pass", placeholder="Mínimo 6 caracteres")

                if st.button("Cadastrar e Iniciar", use_container_width=True):
                    reg_res = register_user(r_name, r_email, r_pass)
                    if reg_res["success"]:
                        st.session_state["current_user"] = reg_res["user"]
                        st.success("Conta criada com sucesso! Sessão iniciada.")
                        st.rerun()
                    else:
                        st.error(reg_res["error"])

    # Verificação de Licença PRO
    user_plan = current_user.get("plan", "free") if current_user else "free"
    has_pro = user_plan in ["pro", "enterprise"]

    # Barra de Licença Alternativa por Token
    with st.expander("Possui uma Chave de Acesso PRO? Ative aqui", expanded=False):
        c_tok1, c_tok2 = st.columns([3, 1])
        with c_tok1:
            token_input = st.text_input("Chave de Licença (Token)", placeholder="Ex: QYXEL-PRO-2026", label_visibility="collapsed")
        with c_tok2:
            if is_key_valid(token_input):
                has_pro = True
                st.success("Chave PRO Validada")
            elif token_input:
                st.error("Chave inválida")

    # Área de Busca de Empresas (Interface Limpa)
    st.markdown("### Busca e Extração de Contatos Comerciais")
    st.caption("Mapeamento automatizado de empresas públicas no Google Maps em território nacional.")

    f_col1, f_col2, f_col3 = st.columns([2.5, 2.5, 1.2])
    with f_col1:
        nicho = st.text_input("Segmento / Atividade Comercial", value="Clínica Odontológica", placeholder="Ex: Imobiliária, Restaurante, Advocacia")
    with f_col2:
        cidade = st.text_input("Cidade e Estado", value="Vitória - ES", placeholder="Ex: São Paulo - SP, Curitiba - PR, Rio de Janeiro - RJ")
    with f_col3:
        max_allowed = 200 if has_pro else 10
        max_results = st.number_input("Qtd. Máxima", min_value=5, max_value=max_allowed, value=min(25, max_allowed) if has_pro else 10, step=5 if has_pro else 1)

    st.markdown(
        "<span style='font-size: 0.8rem; color: #64748B;'>Filtros frequentes:</span> "
        "<span style='font-size: 0.8rem; background: #F1F5F9; padding: 2px 8px; border-radius: 4px; margin-right: 6px;'>Clínicas Médicas</span>"
        "<span style='font-size: 0.8rem; background: #F1F5F9; padding: 2px 8px; border-radius: 4px; margin-right: 6px;'>Imobiliárias</span>"
        "<span style='font-size: 0.8rem; background: #F1F5F9; padding: 2px 8px; border-radius: 4px; margin-right: 6px;'>Restaurantes & Bares</span>"
        "<span style='font-size: 0.8rem; background: #F1F5F9; padding: 2px 8px; border-radius: 4px;'>Oficinas Mecânicas</span>",
        unsafe_allow_html=True,
    )

    st.markdown("<div style='margin-top: 14px;'></div>", unsafe_allow_html=True)
    btn_search = st.button("Executar Busca no Google Maps", type="primary", use_container_width=True)

    # Execução do Scraper
    if btn_search:
        if not nicho.strip() or not cidade.strip():
            st.error("Preencha obrigatoriamente o Segmento e a Cidade antes de iniciar.")
        else:
            prog_bar = st.progress(0)
            status_box = st.empty()

            def update_progress(curr: int, tot: int, msg: str) -> None:
                ratio = min(max(curr / max(tot, 1), 0.0), 1.0)
                prog_bar.progress(ratio)
                status_box.info(msg)

            try:
                df_res = run_scrape_threaded(
                    nicho=nicho,
                    cidade=cidade,
                    max_results=int(max_results),
                    headless=True,
                    progress_cb=update_progress,
                )
                st.session_state["leads_df"] = df_res
                st.session_state["last_nicho"] = nicho.strip()
                st.session_state["last_cidade"] = cidade.strip()
                prog_bar.progress(1.0)

                if df_res.empty:
                    status_box.warning("Nenhuma empresa localizada com os termos pesquisados.")
                else:
                    status_box.success(f"Extração concluída: {len(df_res)} empresas capturadas.")
            except Exception as err:
                status_box.error(f"Erro na execução da busca: {err}")

    # Resultados
    df_current: pd.DataFrame = st.session_state["leads_df"]

    if not df_current.empty:
        st.markdown("---")
        st.subheader("Registros Coletados")

        # Filtros de Dados
        f1, f2, f3, f4 = st.columns(4)
        with f1:
            filter_wa = st.checkbox("Apenas Celular / WhatsApp", value=False)
        with f2:
            filter_no_site = st.checkbox("Apenas sem Website", value=False)
        with f3:
            filter_min_rating = st.selectbox("Avaliação Mínima", ["Todas", "4.0 ou superior", "4.5 ou superior"])
        with f4:
            filter_bairro = st.text_input("Filtrar Bairro", placeholder="Ex: Centro, Praia")

        filtered = df_current.copy()
        if filter_wa:
            filtered = filtered[filtered["Tipo Telefone"] == "Celular / WhatsApp"]
        if filter_no_site:
            filtered = filtered[filtered["Website"].astype(str).str.strip() == ""]
        if "4.0" in filter_min_rating:
            filtered = filtered[pd.to_numeric(filtered["Nota"], errors="coerce").fillna(0.0) >= 4.0]
        elif "4.5" in filter_min_rating:
            filtered = filtered[pd.to_numeric(filtered["Nota"], errors="coerce").fillna(0.0) >= 4.5]
        if filter_bairro.strip():
            filtered = filtered[filtered["Bairro"].astype(str).str.contains(filter_bairro.strip(), case=False, na=False)]

        tot = len(filtered)
        wa_total = int(filtered["WhatsApp"].astype(str).str.startswith("http").sum()) if tot else 0
        no_site = int((filtered["Website"].astype(str).str.strip() == "").sum()) if tot else 0

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total Filtrado", tot)
        m2.metric("Com WhatsApp", wa_total)
        m3.metric("Sem Website", no_site)
        m4.metric("Contatos Úteis", f"{(wa_total/tot*100):.0f}%" if tot else "0%")

        view_df = filtered.copy()
        if not has_pro:
            view_df["Telefone"] = view_df["Telefone"].apply(mask_phone)
            view_df["WhatsApp"] = "Disponível no Plano PRO"
            st.warning("Modo Demonstração: telefones parcialmente ofuscados. Ative o plano PRO para visualizar os números completos e exportar a planilha.")

        col_cfg = {
            "Website": st.column_config.LinkColumn("Website"),
            "Google Maps": st.column_config.LinkColumn("Google Maps", display_text="Ver Perfil"),
            "Nota": st.column_config.NumberColumn("Nota", format="%.1f"),
            "Avaliações": st.column_config.NumberColumn("Avaliações", format="%d"),
        }
        if has_pro:
            col_cfg["WhatsApp"] = st.column_config.LinkColumn("WhatsApp", display_text="Abrir Conversa")

        st.dataframe(view_df, use_container_width=True, hide_index=True, column_config=col_cfg)

        saved_n = st.session_state["last_nicho"] or nicho
        saved_c = st.session_state["last_cidade"] or cidade
        stamp = datetime.now().strftime("%Y%m%d_%H%M")
        fname = f"leads_{_slugify(saved_n)}_{_slugify(saved_c)}_{stamp}"

        if has_pro:
            c_exp1, c_exp2 = st.columns(2)
            with c_exp1:
                xls_data = export_to_excel_bytes(filtered, nicho=saved_n, cidade=saved_c)
                st.download_button(
                    "Baixar Planilha Excel Completa (.xlsx)",
                    data=xls_data,
                    file_name=f"{fname}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    type="primary",
                    use_container_width=True,
                )
            with c_exp2:
                csv_data = export_to_csv_bytes(filtered)
                st.download_button(
                    "Baixar Arquivo CSV (.csv)",
                    data=csv_data,
                    file_name=f"{fname}.csv",
                    mime="text/csv",
                    use_container_width=True,
                )

    # Seção de Planos e Checkout
    st.markdown("---")
    st.subheader("Planos de Assinatura & Licenciamento")
    st.caption("Acesso profissional e contínuo para equipes de vendas e prospecção.")

    tab_plans, tab_checkout = st.tabs(["Comparativo de Planos", "Faturamento via PIX"])

    with tab_plans:
        p1, p2, p3 = st.columns(3)
        with p1:
            st.markdown(
                """
                <div class="plan-box">
                    <span class="plan-tag" style="background:#F1F5F9; color:#475569;">AVULSO</span>
                    <h3 style="margin:0;">Starter</h3>
                    <div class="plan-price-val">R$ 37 <span style="font-size:0.85rem; font-weight:400; color:#64748B;">/busca</span></div>
                    <ul class="plan-list">
                        <li>1 Pesquisa com até 100 empresas</li>
                        <li>Exportação Excel (.xlsx) com links</li>
                        <li>Telefones e WhatsApp completos</li>
                        <li>Segmentação por cidade e categoria</li>
                    </ul>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with p2:
            st.markdown(
                """
                <div class="plan-box plan-box-highlight">
                    <span class="plan-tag" style="background:#DBEAFE; color:#1D4ED8;">MAIS ESCOLHIDO</span>
                    <h3 style="margin:0;">PRO Ilimitado</h3>
                    <div class="plan-price-val">R$ 97 <span style="font-size:0.85rem; font-weight:400; color:#64748B;">/vitalício</span></div>
                    <ul class="plan-list">
                        <li>Buscas ilimitadas em todo o Brasil</li>
                        <li>Até 200 empresas por pesquisa</li>
                        <li>Chave pessoal de acesso liberada</li>
                        <li>Exportação ilimitada Excel e CSV</li>
                        <li>Filtro exclusivo de empresas sem site</li>
                        <li>Suporte prioritário de atendimento</li>
                    </ul>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with p3:
            st.markdown(
                """
                <div class="plan-box">
                    <span class="plan-tag" style="background:#F1F5F9; color:#475569;">EQUIPES</span>
                    <h3 style="margin:0;">Enterprise</h3>
                    <div class="plan-price-val">R$ 197 <span style="font-size:0.85rem; font-weight:400; color:#64748B;">/único</span></div>
                    <ul class="plan-list">
                        <li>Todas as funcionalidades do Plano PRO</li>
                        <li>3 Contas individuais para equipe</li>
                        <li>Entrega pronta de 1.000 contatos validados</li>
                        <li>Treinamento comercial para prospecção</li>
                    </ul>
                </div>
                """,
                unsafe_allow_html=True,
            )

    with tab_checkout:
        st.markdown("#### Faturamento Qyxel Soluções Digitais")
        st.caption("Gere o código de pagamento oficial do Banco Central com ativação imediata.")

        sel_plan = st.radio(
            "Selecione o plano desejado:",
            ["Licença PRO Ilimitada (R$ 97,00) — Recomendado", "Plano Starter (R$ 37,00)", "Plano Enterprise (R$ 197,00)"],
            horizontal=True,
        )

        plan_val = 97.00
        plan_code = "PRO97"
        plan_desc = "Licença PRO Ilimitada"

        if "37" in sel_plan:
            plan_val = 37.00
            plan_code = "START37"
            plan_desc = "Plano Starter"
        elif "197" in sel_plan:
            plan_val = 197.00
            plan_code = "ENT197"
            plan_desc = "Plano Enterprise"

        pix_code = generate_pix_payload(amount=plan_val, txid=plan_code)
        qr_src = f"https://api.qrserver.com/v1/create-qr-code/?size=220x220&data={quote(pix_code)}&color=0f172a"

        ck1, ck2 = st.columns([1, 2])
        with ck1:
            st.image(qr_src, caption="Escaneie no aplicativo do seu banco", width=200)
        with ck2:
            st.markdown(f"**Beneficiário:** Wallan David Peixoto (Qyxel Soluções Digitais)")
            st.markdown(f"**CNPJ Titular:** `39.903.641/0001-91`")
            st.markdown(f"**Valor:** **R$ {plan_val:.2f}**")

            st.markdown("**Código Pix Copia e Cola:**")
            st.code(pix_code, language="text")

            wpp_msg = f"Ola! Realizei o PIX de R$ {plan_val:.2f} para o {plan_desc} do Qyxel LeadEngine. Segue o comprovante para ativacao da minha conta."
            wpp_url = f"https://wa.me/5527992567995?text={quote(wpp_msg)}"
            st.link_button("Enviar Comprovante (WhatsApp Comercial)", wpp_url, type="primary", use_container_width=True)

    # Rodapé
    st.markdown(
        """
        <div class="saas-footer">
            <div>
                © 2026 Qyxel Group • Todos os direitos reservados. CNPJ: 39.903.641/0001-91.<br>
                Plataforma em conformidade com as diretrizes de dados comerciais públicos da LGPD.
            </div>
            <div>
                <a href="https://wa.me/5527992567995" style="color: #2563EB; text-decoration: none; font-weight: 600;">Atendimento Comercial & Suporte</a>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
