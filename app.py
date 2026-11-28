"""Qyxel LeadEngine B2B — Plataforma Profissional de Inteligência e Prospecção."""

from __future__ import annotations

from datetime import datetime
import re
from urllib.parse import quote

import pandas as pd
import streamlit as st

from src.exporter import export_to_csv_bytes, export_to_excel_bytes
from src.scraper import run_scrape_threaded

st.set_page_config(
    page_title="Qyxel LeadEngine B2B — Inteligência Comercial",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Design System Premium (Modern Enterprise SaaS)
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Plus Jakarta Sans', -apple-system, sans-serif;
    }
    
    .block-container {
        padding-top: 2rem;
        padding-bottom: 3rem;
        max-width: 1280px;
    }
    
    /* Navbar Custom */
    .saas-nav {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 12px 0 24px 0;
        border-bottom: 1px solid #E2E8F0;
        margin-bottom: 28px;
    }
    .brand-title {
        font-size: 1.25rem;
        font-weight: 800;
        letter-spacing: -0.02em;
        color: #0F172A;
        display: flex;
        align-items: center;
        gap: 8px;
    }
    .brand-badge {
        font-size: 0.7rem;
        font-weight: 700;
        background: #0F172A;
        color: #FFFFFF;
        padding: 2px 8px;
        border-radius: 6px;
        letter-spacing: 0.05em;
    }
    
    /* Hero Search Container */
    .hero-search-box {
        background: #FFFFFF;
        border: 1px solid #CBD5E1;
        border-radius: 16px;
        padding: 28px;
        box-shadow: 0 10px 25px -5px rgba(15, 23, 42, 0.04), 0 8px 10px -6px rgba(15, 23, 42, 0.04);
        margin-bottom: 32px;
    }
    
    /* Metric Cards */
    div[data-testid="stMetric"] {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 16px 20px;
        box-shadow: 0 1px 3px rgba(0,0,0,0.02);
    }
    
    /* Lead Badges */
    .badge-wa {
        background: #DCFCE7;
        color: #15803D;
        font-weight: 600;
        font-size: 0.75rem;
        padding: 3px 8px;
        border-radius: 6px;
    }
    .badge-nosite {
        background: #FEF3C7;
        color: #B45309;
        font-weight: 600;
        font-size: 0.75rem;
        padding: 3px 8px;
        border-radius: 6px;
    }
    
    /* Pricing Container */
    .pricing-wrap {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
        gap: 24px;
        margin: 28px 0;
    }
    .plan-box {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 16px;
        padding: 28px;
        position: relative;
        transition: transform 0.2s, box-shadow 0.2s;
    }
    .plan-box:hover {
        transform: translateY(-2px);
        box-shadow: 0 12px 24px -4px rgba(15, 23, 42, 0.08);
    }
    .plan-pro {
        border: 2px solid #2563EB;
        background: linear-gradient(180deg, rgba(37, 99, 235, 0.02) 0%, #FFFFFF 100%);
    }
    .plan-badge {
        font-size: 0.72rem;
        font-weight: 700;
        padding: 4px 10px;
        border-radius: 99px;
        text-transform: uppercase;
        display: inline-block;
        margin-bottom: 12px;
    }
    .plan-price {
        font-size: 2.1rem;
        font-weight: 800;
        color: #0F172A;
        margin: 12px 0 18px 0;
    }
    .plan-features {
        list-style: none;
        padding: 0;
        margin: 0 0 24px 0;
        font-size: 0.88rem;
        color: #475569;
        line-height: 2;
    }
    .plan-features li::before {
        content: "✓ ";
        color: #2563EB;
        font-weight: 800;
    }
    
    /* Security Guarantee Footer */
    .security-footer {
        border-top: 1px solid #E2E8F0;
        padding: 32px 0 20px 0;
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
    # Top Navigation Bar
    st.markdown(
        """
        <div class="saas-nav">
            <div class="brand-title">
                ⚡ Qyxel LeadEngine <span class="brand-badge">B2B DATA</span>
            </div>
            <div style="font-size: 0.88rem; color: #64748B;">
                Base Nacional Google Maps • Inteligência de Prospecção Ativa
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Estado
    if "leads_df" not in st.session_state:
        st.session_state["leads_df"] = pd.DataFrame()
    if "last_nicho" not in st.session_state:
        st.session_state["last_nicho"] = ""
    if "last_cidade" not in st.session_state:
        st.session_state["last_cidade"] = ""

    # Chave de Licença (Clean Accordion)
    with st.expander("🔑 Ativação de Licença PRO / Token Corporativo", expanded=False):
        c_k1, c_k2 = st.columns([3, 1])
        with c_k1:
            license_input = st.text_input(
                "Chave de Acesso PRO",
                value="",
                type="password",
                placeholder="Insira sua chave (ex: QYXEL-PRO-2026)",
                label_visibility="collapsed",
            )
        with c_k2:
            has_pro = is_key_valid(license_input)
            if has_pro:
                st.success("Licença PRO Verificada")
            else:
                st.info("Modo Demonstração Ativo")

    has_pro = is_key_valid(license_input if "license_input" in locals() else "")

    # Interface de Busca Principal (Hero Section)
    st.markdown("### Mecanismo de Busca & Extração")
    st.caption("Pesquise por qualquer nicho comercial e cidade para mapear empresas ativas com WhatsApp.")

    # Form de Busca
    with st.container():
        c1, c2, c3 = st.columns([2.5, 2.5, 1.2])
        with c1:
            nicho = st.text_input(
                "Nicho / Atividade Comercial",
                value="Clínica Odontológica",
                placeholder="Ex: Imobiliária, Estética, Escritório de Advocacia",
            )
        with c2:
            cidade = st.text_input(
                "Cidade e Estado",
                value="Vitória - ES",
                placeholder="Ex: São Paulo - SP, Curitiba - PR, Rio de Janeiro - RJ",
            )
        with c3:
            max_limit = 200 if has_pro else 10
            max_results = st.number_input(
                "Qtd. Empresas",
                min_value=5,
                max_value=max_limit,
                value=min(25, max_limit) if has_pro else 10,
                step=5 if has_pro else 1,
                help="No plano Pro você extrai até 200 empresas por pesquisa.",
            )

        # Tags de busca rápida (UX moderna)
        st.markdown(
            "<span style='font-size: 0.8rem; color: #64748B;'>Buscas sugeridas:</span> "
            "<span style='font-size: 0.8rem; background: #F1F5F9; padding: 2px 8px; border-radius: 4px; margin-right: 6px;'>Clínicas Médicas</span>"
            "<span style='font-size: 0.8rem; background: #F1F5F9; padding: 2px 8px; border-radius: 4px; margin-right: 6px;'>Imobiliárias</span>"
            "<span style='font-size: 0.8rem; background: #F1F5F9; padding: 2px 8px; border-radius: 4px; margin-right: 6px;'>Restaurantes & Bares</span>"
            "<span style='font-size: 0.8rem; background: #F1F5F9; padding: 2px 8px; border-radius: 4px;'>Oficinas & Autopeças</span>",
            unsafe_allow_html=True,
        )

        st.markdown("<div style='margin-top: 14px;'></div>", unsafe_allow_html=True)
        btn_search = st.button("🚀 Buscar Empresas no Google Maps", type="primary", use_container_width=True)

    # Execução do Scraper
    if btn_search:
        if not nicho.strip() or not cidade.strip():
            st.error("Por favor, preencha o Nicho e a Cidade antes de executar.")
        else:
            prog_bar = st.progress(0)
            status_box = st.empty()

            def update_progress(curr: int, tot: int, msg: str) -> None:
                ratio = min(max(curr / max(tot, 1), 0.0), 1.0)
                prog_bar.progress(ratio)
                status_box.info(f"⚡ {msg}")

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
                    status_box.warning("Nenhum resultado retornado para os critérios digitados.")
                else:
                    status_box.success(f"Concluído! {len(df_res)} registros comerciais processados.")
            except Exception as err:
                status_box.error(f"Erro na extração: {err}")

    # Aba de Resultados ou Demonstração
    df_current: pd.DataFrame = st.session_state["leads_df"]

    if not df_current.empty:
        st.markdown("---")
        st.subheader("Resultados da Prospecção")

        # Filtros Rápidos Avançados (B2B Power Tools)
        f1, f2, f3, f4 = st.columns(4)
        with f1:
            filter_wa = st.checkbox("Apenas Celular / WhatsApp", value=False)
        with f2:
            filter_no_site = st.checkbox("🎯 Sem Website (Oportunidade)", value=False)
        with f3:
            filter_min_rating = st.selectbox("Avaliação Mínima", ["Todas", "★ 4.0+", "★ 4.5+"])
        with f4:
            filter_bairro = st.text_input("Filtrar por Bairro", placeholder="Ex: Centro, Jardins")

        filtered = df_current.copy()
        if filter_wa:
            filtered = filtered[filtered["Tipo Telefone"] == "Celular / WhatsApp"]
        if filter_no_site:
            filtered = filtered[filtered["Website"].astype(str).str.strip() == ""]
        if filter_min_rating == "★ 4.0+":
            filtered = filtered[pd.to_numeric(filtered["Nota"], errors="coerce").fillna(0.0) >= 4.0]
        elif filter_min_rating == "★ 4.5+":
            filtered = filtered[pd.to_numeric(filtered["Nota"], errors="coerce").fillna(0.0) >= 4.5]
        if filter_bairro.strip():
            filtered = filtered[filtered["Bairro"].astype(str).str.contains(filter_bairro.strip(), case=False, na=False)]

        # Métricas do Dashboard
        tot = len(filtered)
        wa_total = int(filtered["WhatsApp"].astype(str).str.startswith("http").sum()) if tot else 0
        no_site = int((filtered["Website"].astype(str).str.strip() == "").sum()) if tot else 0

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Empresas Mapeadas", tot)
        m2.metric("Com WhatsApp Direto", wa_total)
        m3.metric("Sem Website (Clientes em Potencial)", no_site)
        m4.metric("Taxa de Contato Válido", f"{(wa_total/tot*100):.0f}%" if tot else "0%")

        # Exibição dos Dados
        view_df = filtered.copy()
        if not has_pro:
            view_df["Telefone"] = view_df["Telefone"].apply(mask_phone)
            view_df["WhatsApp"] = "🔒 Exclusivo Licença PRO"
            st.warning(
                "🔒 **Modo Demonstração:** Os números completos e links de WhatsApp estão ofuscados. "
                "Para desbloquear a lista completa e exportar para Excel, ative sua licença abaixo."
            )

        col_cfg = {
            "Website": st.column_config.LinkColumn("Website"),
            "Google Maps": st.column_config.LinkColumn("Google Maps", display_text="Ver no Maps"),
            "Nota": st.column_config.NumberColumn("Nota", format="%.1f"),
            "Avaliações": st.column_config.NumberColumn("Avaliações", format="%d"),
        }
        if has_pro:
            col_cfg["WhatsApp"] = st.column_config.LinkColumn("WhatsApp", display_text="Abrir Conversa")

        st.dataframe(view_df, use_container_width=True, hide_index=True, column_config=col_cfg)

        # Botões de Exportação
        saved_n = st.session_state["last_nicho"] or nicho
        saved_c = st.session_state["last_cidade"] or cidade
        stamp = datetime.now().strftime("%Y%m%d_%H%M")
        fname = f"leads_{_slugify(saved_n)}_{_slugify(saved_c)}_{stamp}"

        if has_pro:
            c_exp1, c_exp2 = st.columns(2)
            with c_exp1:
                xls_data = export_to_excel_bytes(filtered, nicho=saved_n, cidade=saved_c)
                st.download_button(
                    "📥 Baixar Planilha Excel Completa (.xlsx)",
                    data=xls_data,
                    file_name=f"{fname}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    type="primary",
                    use_container_width=True,
                )
            with c_exp2:
                csv_data = export_to_csv_bytes(filtered)
                st.download_button(
                    "📄 Baixar Arquivo CSV (.csv)",
                    data=csv_data,
                    file_name=f"{fname}.csv",
                    mime="text/csv",
                    use_container_width=True,
                )
        else:
            st.info("💡 **Deseja baixar essa planilha completa agora?** Ative a sua Licença PRO com liberação imediata via PIX.")

    # Seção de Planos e Checkout Oficial
    st.markdown("---")
    st.subheader("Planos de Acesso & Licenciamento")
    st.caption("Escolha o plano ideal para a sua operação comercial. Liberação de chave imediata.")

    tab_plans, tab_checkout = st.tabs(["📋 Comparativo de Planos", "⚡ Checkout PIX com Chave Imediata"])

    with tab_plans:
        p1, p2, p3 = st.columns(3)
        with p1:
            st.markdown(
                """
                <div class="plan-box">
                    <span class="plan-badge" style="background:#F1F5F9; color:#475569;">AVULSO</span>
                    <h3 style="margin:0;">Starter</h3>
                    <div class="plan-price">R$ 37 <span style="font-size:0.85rem; font-weight:400; color:#64748B;">/extração</span></div>
                    <ul class="plan-features">
                        <li>1 Pesquisa de até 100 empresas</li>
                        <li>Exportação Excel (.xlsx) com links</li>
                        <li>Todos os números e WhatsApp abertos</li>
                        <li>Filtros básicos por cidade e categoria</li>
                    </ul>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with p2:
            st.markdown(
                """
                <div class="plan-box plan-pro">
                    <span class="plan-badge" style="background:#DBEAFE; color:#1D4ED8;">MAIS ESCOLHIDO</span>
                    <h3 style="margin:0;">PRO Ilimitado</h3>
                    <div class="plan-price">R$ 97 <span style="font-size:0.85rem; font-weight:400; color:#64748B;">/vitalício</span></div>
                    <ul class="plan-features">
                        <li><strong>Buscas 100% ilimitadas</strong></li>
                        <li>Até 200 empresas por pesquisa</li>
                        <li>Chave de acesso individual ativa</li>
                        <li>Exportação ilimitada Excel e CSV</li>
                        <li>Filtro exclusivo de empresas sem website</li>
                        <li>Atualizações contínuas de algoritmo</li>
                    </ul>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with p3:
            st.markdown(
                """
                <div class="plan-box">
                    <span class="plan-badge" style="background:#F1F5F9; color:#475569;">AGÊNCIAS</span>
                    <h3 style="margin:0;">Enterprise</h3>
                    <div class="plan-price">R$ 197 <span style="font-size:0.85rem; font-weight:400; color:#64748B;">/único</span></div>
                    <ul class="plan-features">
                        <li>Todas as vantagens do Plano PRO</li>
                        <li>3 Chaves individuais de acesso</li>
                        <li>Entrega pronta de 1.000 contatos qualificados</li>
                        <li>Roteiro comercial de alta conversão</li>
                    </ul>
                </div>
                """,
                unsafe_allow_html=True,
            )

    with tab_checkout:
        st.markdown("#### Faturamento Oficial Qyxel Soluções Digitais")
        st.caption("Selecione o plano para gerar o código de pagamento oficial do Banco Central.")

        sel_plan = st.radio(
            "Selecione o plano:",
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
            st.image(qr_src, caption="Escaneie pelo aplicativo do seu banco", width=200)
        with ck2:
            st.markdown(f"**Beneficiário:** Wallan David Peixoto (Qyxel Soluções Digitais)")
            st.markdown(f"**CNPJ Titular:** `39.903.641/0001-91`")
            st.markdown(f"**Valor:** **R$ {plan_val:.2f}**")

            st.markdown("**Código Pix Copia e Cola:**")
            st.code(pix_code, language="text")

            wpp_msg = f"Ola! Realizei o PIX de R$ {plan_val:.2f} para o {plan_desc} do Qyxel LeadEngine. Segue o comprovante para ativacao da minha chave."
            wpp_url = f"https://wa.me/5527992567995?text={quote(wpp_msg)}"
            st.link_button("Enviar Comprovante no WhatsApp Comercial 📲", wpp_url, type="primary", use_container_width=True)

    # Rodapé Corporativo
    st.markdown(
        """
        <div class="security-footer">
            <div>
                © 2026 Qyxel Group • Todos os direitos reservados. CNPJ: 39.903.641/0001-91.<br>
                Plataforma em conformidade com as diretrizes de dados comerciais públicos da LGPD.
            </div>
            <div>
                <a href="https://wa.me/5527992567995" style="color: #2563EB; text-decoration: none; font-weight: 600;">Suporte Comercial & Atendimento</a>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
