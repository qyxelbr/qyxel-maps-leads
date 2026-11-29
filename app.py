"""Qyxel Leads — Inteligência de Mercado e Prospecção B2B."""

from __future__ import annotations

from datetime import datetime
import re
from urllib.parse import quote

import pandas as pd
import streamlit as st

from src.auth import authenticate_user, register_user
from src.exporter import export_to_csv_bytes, export_to_excel_bytes
from src.scraper import run_scrape_threaded

st.set_page_config(
    page_title="Qyxel Leads — Inteligência Comercial",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Design System Minimalista, Clean e Sofisticado (Linear / Stripe style)
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
    
    /* Reset & Base Typography */
    html, body, [class*="css"] {
        font-family: 'Plus Jakarta Sans', -apple-system, sans-serif;
        color: #0F172A;
    }
    
    /* Remove default Streamlit top clutter */
    header[data-testid="stHeader"] {
        background: transparent;
    }
    .block-container {
        padding-top: 3.5rem !important;
        padding-bottom: 4rem;
        max-width: 1080px;
    }
    
    /* Top Bar */
    .brand-bar {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding-bottom: 24px;
        margin-bottom: 32px;
        border-bottom: 1px solid #F1F5F9;
    }
    .brand-title {
        font-size: 1.25rem;
        font-weight: 800;
        color: #0F172A;
        letter-spacing: -0.03em;
        display: flex;
        align-items: center;
        gap: 8px;
    }
    .brand-pill {
        font-size: 0.7rem;
        font-weight: 700;
        background: #F1F5F9;
        color: #475569;
        padding: 3px 8px;
        border-radius: 6px;
        border: 1px solid #E2E8F0;
    }
    
    /* Search Box Container */
    .search-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 14px;
        padding: 24px 28px;
        box-shadow: 0 4px 20px -2px rgba(15, 23, 42, 0.04);
        margin-bottom: 36px;
    }
    
    /* Buttons */
    button[kind="primary"] {
        background-color: #0F172A !important;
        color: #FFFFFF !important;
        border: none !important;
        border-radius: 8px !important;
        font-weight: 600 !important;
        padding: 10px 24px !important;
        transition: all 0.15s ease !important;
    }
    button[kind="primary"]:hover {
        background-color: #1E293B !important;
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.15) !important;
    }
    button[kind="secondary"] {
        border-radius: 8px !important;
        border: 1px solid #E2E8F0 !important;
        background: #FFFFFF !important;
        color: #334155 !important;
        font-weight: 600 !important;
    }
    
    /* Pricing Cards */
    .card-plan {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 24px;
        height: 100%;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        transition: border-color 0.15s, box-shadow 0.15s;
    }
    .card-plan:hover {
        border-color: #CBD5E1;
        box-shadow: 0 6px 18px rgba(0, 0, 0, 0.04);
    }
    .card-plan-featured {
        border: 1.5px solid #0F172A;
    }
    .plan-tag-clean {
        font-size: 0.68rem;
        font-weight: 700;
        letter-spacing: 0.05em;
        text-transform: uppercase;
        color: #64748B;
        margin-bottom: 6px;
    }
    .plan-val-num {
        font-size: 2rem;
        font-weight: 800;
        color: #0F172A;
        letter-spacing: -0.02em;
        margin: 6px 0 16px 0;
    }
    .plan-list-clean {
        list-style: none;
        padding: 0;
        margin: 0 0 20px 0;
        font-size: 0.85rem;
        color: #475569;
        line-height: 2;
    }
    .plan-list-clean li::before {
        content: "✓ ";
        color: #0F172A;
        font-weight: 700;
        margin-right: 6px;
    }
    
    /* Google Button Clean */
    .google-btn-clean {
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 10px;
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        color: #334155;
        font-size: 0.88rem;
        font-weight: 600;
        padding: 9px 16px;
        border-radius: 8px;
        text-decoration: none;
        box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);
        transition: border-color 0.15s, background 0.15s;
    }
    .google-btn-clean:hover {
        background: #F8FAFC;
        border-color: #CBD5E1;
        color: #0F172A;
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
    # Sessão
    if "current_user" not in st.session_state:
        st.session_state["current_user"] = None
    if "leads_df" not in st.session_state:
        st.session_state["leads_df"] = pd.DataFrame()
    if "last_nicho" not in st.session_state:
        st.session_state["last_nicho"] = ""
    if "last_cidade" not in st.session_state:
        st.session_state["last_cidade"] = ""

    current_user = st.session_state["current_user"]

    # Top Brand Bar
    c_brand, c_acc = st.columns([2, 1])
    with c_brand:
        st.markdown(
            """
            <div class="brand-bar" style="margin-bottom: 0; padding-bottom: 12px; border: none;">
                <div class="brand-title">
                    Qyxel Leads <span class="brand-pill">B2B ENGINE</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c_acc:
        if current_user:
            u_name = current_user.get("name", "Usuário")
            st.markdown(
                f"<div style='text-align: right; padding-top: 6px; font-size: 0.85rem; color: #475569;'>"
                f"{u_name} &bull; <strong style='color:#0F172A;'>PRO</strong>"
                f"</div>",
                unsafe_allow_html=True,
            )
            if st.button("Sair", key="btn_exit", use_container_width=False):
                st.session_state["current_user"] = None
                st.rerun()
        else:
            show_auth = st.checkbox("Entrar / Criar Conta", value=False)

    # Painel de Login Discreto (Só abre se clicar)
    if not current_user and "show_auth" in locals() and show_auth:
        st.markdown(
            """
            <div style="background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 12px; padding: 20px; margin-bottom: 24px;">
            """,
            unsafe_allow_html=True,
        )
        t1, t2 = st.tabs(["Entrar", "Criar Conta"])
        with t1:
            st.markdown(
                """
                <a href="https://qyxel.com.br" class="google-btn-clean" target="_blank" style="margin-bottom: 14px;">
                    <svg width="18" height="18" viewBox="0 0 24 24">
                        <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"/>
                        <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/>
                        <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.06H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.94l2.85-2.22.81-.63z"/>
                        <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.06l3.66 2.84c.87-2.6 3.3-4.52 6.16-4.52z"/>
                    </svg>
                    Continuar com Google
                </a>
                """,
                unsafe_allow_html=True,
            )
            l_mail = st.text_input("E-mail", key="l_mail", placeholder="seu@email.com")
            l_pass = st.text_input("Senha", type="password", key="l_pass")
            if st.button("Acessar", type="primary", use_container_width=True):
                auth_res = authenticate_user(l_mail, l_pass)
                if auth_res["success"]:
                    st.session_state["current_user"] = auth_res["user"]
                    st.rerun()
                else:
                    st.error(auth_res["error"])
        with t2:
            r_nome = st.text_input("Seu Nome", key="r_nome")
            r_mail = st.text_input("Seu E-mail", key="r_mail")
            r_pass = st.text_input("Crie uma Senha", type="password", key="r_pass")
            if st.button("Concluir Cadastro", use_container_width=True):
                reg_res = register_user(r_nome, r_mail, r_pass)
                if reg_res["success"]:
                    st.session_state["current_user"] = reg_res["user"]
                    st.rerun()
                else:
                    st.error(reg_res["error"])
        st.markdown("</div>", unsafe_allow_html=True)

    # Identificação de Status PRO
    user_plan = current_user.get("plan", "free") if current_user else "free"
    has_pro = user_plan in ["pro", "enterprise"]

    # Hero / Search Container (Limpo e Direto)
    st.markdown(
        """
        <div style="margin-bottom: 20px;">
            <h2 style="font-size: 1.7rem; font-weight: 800; color: #0F172A; letter-spacing: -0.02em; margin-bottom: 6px;">
                Mapeamento de Empresas no Google Maps
            </h2>
            <p style="font-size: 0.95rem; color: #64748B; margin: 0;">
                Encontre empresas com WhatsApp e dados de contato público para prospecção ativa.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Inputs de Busca em Card Integrado
    with st.container():
        st.markdown('<div class="search-card">', unsafe_allow_html=True)
        col_s1, col_s2, col_s3 = st.columns([2.5, 2.5, 1.2])
        with col_s1:
            nicho = st.text_input(
                "Segmento",
                value="Clínica Odontológica",
                placeholder="Ex: Imobiliária, Restaurante",
            )
        with col_s2:
            cidade = st.text_input(
                "Cidade e Estado",
                value="Vitória - ES",
                placeholder="Ex: São Paulo - SP, Curitiba - PR",
            )
        with col_s3:
            max_limit = 200 if has_pro else 10
            max_results = st.number_input(
                "Limite",
                min_value=5,
                max_value=max_limit,
                value=min(25, max_limit) if has_pro else 10,
                step=5 if has_pro else 1,
            )

        btn_run = st.button("Buscar Empresas", type="primary", use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    # Execução do Scraper
    if btn_run:
        if not nicho.strip() or not cidade.strip():
            st.error("Informe o Segmento e a Cidade.")
        else:
            prog_bar = st.progress(0)
            status_box = st.empty()

            def update_progress(curr: int, tot: int, msg: str) -> None:
                ratio = min(max(curr / max(tot, 1), 0.0), 1.0)
                prog_bar.progress(ratio)
                status_box.caption(msg)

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
                    status_box.warning("Nenhum resultado localizado.")
                else:
                    status_box.success(f"{len(df_res)} empresas encontradas.")
            except Exception as err:
                status_box.error(f"Erro: {err}")

    # Resultados e Tabela
    df_current: pd.DataFrame = st.session_state["leads_df"]

    if not df_current.empty:
        st.markdown("---")

        # Filtros Rápidos (Minimalistas)
        fc1, fc2, fc3 = st.columns(3)
        with fc1:
            filter_wa = st.checkbox("Apenas Celular / WhatsApp", value=False)
        with fc2:
            filter_no_site = st.checkbox("Apenas sem Website", value=False)
        with fc3:
            filter_rating = st.selectbox("Avaliação", ["Todas", "4.0 ou superior", "4.5 ou superior"])

        filtered = df_current.copy()
        if filter_wa:
            filtered = filtered[filtered["Tipo Telefone"] == "Celular / WhatsApp"]
        if filter_no_site:
            filtered = filtered[filtered["Website"].astype(str).str.strip() == ""]
        if "4.0" in filter_rating:
            filtered = filtered[pd.to_numeric(filtered["Nota"], errors="coerce").fillna(0.0) >= 4.0]
        elif "4.5" in filter_rating:
            filtered = filtered[pd.to_numeric(filtered["Nota"], errors="coerce").fillna(0.0) >= 4.5]

        # Métricas em Linha
        tot = len(filtered)
        wa_total = int(filtered["WhatsApp"].astype(str).str.startswith("http").sum()) if tot else 0
        no_site = int((filtered["Website"].astype(str).str.strip() == "").sum()) if tot else 0

        m1, m2, m3 = st.columns(3)
        m1.metric("Empresas", tot)
        m2.metric("Com WhatsApp", wa_total)
        m3.metric("Sem Website", no_site)

        view_df = filtered.copy()
        if not has_pro:
            view_df["Telefone"] = view_df["Telefone"].apply(mask_phone)
            view_df["WhatsApp"] = "Plano PRO"

        col_cfg = {
            "Website": st.column_config.LinkColumn("Website"),
            "Google Maps": st.column_config.LinkColumn("Google Maps", display_text="Ver no Maps"),
            "Nota": st.column_config.NumberColumn("Nota", format="%.1f"),
            "Avaliações": st.column_config.NumberColumn("Avaliações", format="%d"),
        }
        if has_pro:
            col_cfg["WhatsApp"] = st.column_config.LinkColumn("WhatsApp", display_text="Abrir Conversa")

        st.dataframe(view_df, use_container_width=True, hide_index=True, column_config=col_cfg)

        # Exportação
        saved_n = st.session_state["last_nicho"] or nicho
        saved_c = st.session_state["last_cidade"] or cidade
        stamp = datetime.now().strftime("%Y%m%d_%H%M")
        fname = f"leads_{_slugify(saved_n)}_{_slugify(saved_c)}_{stamp}"

        if has_pro:
            c_exp1, c_exp2 = st.columns(2)
            with c_exp1:
                xls_data = export_to_excel_bytes(filtered, nicho=saved_n, cidade=saved_c)
                st.download_button(
                    "Baixar Planilha Excel (.xlsx)",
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
        else:
            st.info("No modo demonstrativo os números são parcialmente ofuscados. Para exportar todos os contatos com WhatsApp, ative uma licença abaixo.")

    # Seção de Planos (Sóbria e Profissional)
    st.markdown("---")
    st.markdown(
        """
        <div style="margin-bottom: 20px;">
            <h3 style="font-size: 1.3rem; font-weight: 800; color: #0F172A; letter-spacing: -0.02em; margin-bottom: 4px;">
                Planos de Acesso
            </h3>
            <p style="font-size: 0.88rem; color: #64748B; margin: 0;">
                Escolha a modalidade de acesso que melhor atende sua operação de vendas.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    t_cards, t_pix = st.tabs(["Opções de Licença", "Pagamento via PIX"])

    with t_cards:
        p1, p2, p3 = st.columns(3)
        with p1:
            st.markdown(
                """
                <div class="card-plan">
                    <div>
                        <div class="plan-tag-clean">AVULSO</div>
                        <h4 style="margin: 0; font-size: 1.1rem;">Starter</h4>
                        <div class="plan-val-num">R$ 37 <span style="font-size:0.8rem; font-weight:400; color:#64748B;">/extração</span></div>
                        <ul class="plan-list-clean">
                            <li>1 busca com até 100 empresas</li>
                            <li>Planilha Excel com links diretos</li>
                            <li>Telefones completos liberados</li>
                        </ul>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with p2:
            st.markdown(
                """
                <div class="card-plan card-plan-featured">
                    <div>
                        <div class="plan-tag-clean" style="color: #0F172A;">RECOMENDADO</div>
                        <h4 style="margin: 0; font-size: 1.1rem;">PRO Ilimitado</h4>
                        <div class="plan-val-num">R$ 97 <span style="font-size:0.8rem; font-weight:400; color:#64748B;">/vitalício</span></div>
                        <ul class="plan-list-clean">
                            <li>Buscas ilimitadas em todo o país</li>
                            <li>Até 200 empresas por pesquisa</li>
                            <li>Exportações ilimitadas Excel/CSV</li>
                            <li>Filtro de empresas sem website</li>
                        </ul>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with p3:
            st.markdown(
                """
                <div class="card-plan">
                    <div>
                        <div class="plan-tag-clean">EQUIPES</div>
                        <h4 style="margin: 0; font-size: 1.1rem;">Enterprise</h4>
                        <div class="plan-val-num">R$ 197 <span style="font-size:0.8rem; font-weight:400; color:#64748B;">/único</span></div>
                        <ul class="plan-list-clean">
                            <li>Acesso PRO para até 3 usuários</li>
                            <li>Base pronta de 1.000 contatos</li>
                            <li>Suporte comercial prioritário</li>
                        </ul>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    with t_pix:
        sel_plan = st.radio(
            "Plano desejado:",
            ["PRO Ilimitado (R$ 97,00)", "Starter (R$ 37,00)", "Enterprise (R$ 197,00)"],
            horizontal=True,
        )

        p_val = 97.00
        p_tag = "PRO97"
        if "37" in sel_plan:
            p_val = 37.00
            p_tag = "START37"
        elif "197" in sel_plan:
            p_val = 197.00
            p_tag = "ENT197"

        code_pix = generate_pix_payload(amount=p_val, txid=p_tag)
        qr_url = f"https://api.qrserver.com/v1/create-qr-code/?size=180x180&data={quote(code_pix)}&color=0f172a"

        px1, px2 = st.columns([1, 2.5])
        with px1:
            st.image(qr_url, caption="Escaneie no app do banco", width=170)
        with px2:
            st.markdown(f"**Beneficiário:** Wallan David Peixoto (Qyxel Soluções Digitais)")
            st.markdown(f"**Chave CNPJ:** `39.903.641/0001-91` &bull; **Valor:** R$ {p_val:.2f}")
            st.code(code_pix, language="text")

            wpp_m = f"Ola! Fiz o PIX de R$ {p_val:.2f} para o plano {sel_plan}. Segue o comprovante para ativacao."
            st.link_button("Confirmar no WhatsApp", f"https://wa.me/5527992567995?text={quote(wpp_m)}", type="primary")

    # Rodapé Discreto
    st.markdown(
        """
        <div style="border-top: 1px solid #F1F5F9; padding-top: 24px; margin-top: 48px; font-size: 0.8rem; color: #94A3B8; display: flex; justify-content: space-between; flex-wrap: wrap; gap: 12px;">
            <div>&copy; 2026 Qyxel Group &bull; CNPJ: 39.903.641/0001-91 &bull; Dados públicos LGPD.</div>
            <div><a href="https://wa.me/5527992567995" style="color: #64748B; text-decoration: none;">Suporte Comercial</a></div>
        </div>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
