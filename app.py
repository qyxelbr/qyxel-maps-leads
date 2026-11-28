"""Qyxel LeadHunter B2B — Plataforma de Prospecção e Inteligência de Dados."""

from __future__ import annotations

from datetime import datetime
import re

import pandas as pd
import streamlit as st

from src.exporter import export_to_csv_bytes, export_to_excel_bytes
from src.scraper import run_scrape_threaded

st.set_page_config(
    page_title="Qyxel LeadHunter B2B — Inteligência de Mercado",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Estilização corporativa limpa (SaaS Dark/Light High-End)
st.markdown(
    """
    <style>
    .block-container { padding-top: 1.5rem; padding-bottom: 2.5rem; }
    .badge-status {
        display: inline-block;
        padding: 4px 10px;
        border-radius: 99px;
        font-size: 0.75rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }
    .badge-active { background: #DCFCE7; color: #166534; border: 1px solid #86EFAC; }
    .badge-demo { background: #FEF3C7; color: #92400E; border: 1px solid #FCD34D; }
    div[data-testid="stMetric"] {
        background-color: rgba(248, 250, 252, 0.8);
        border: 1px solid #E2E8F0;
        border-radius: 10px;
        padding: 14px 18px;
    }
    .pricing-card {
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 24px;
        background: #FFFFFF;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05);
        height: 100%;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
    }
    .pricing-badge {
        background: #0F172A;
        color: #FFFFFF;
        font-size: 0.7rem;
        font-weight: 700;
        padding: 3px 8px;
        border-radius: 4px;
        display: inline-block;
        margin-bottom: 8px;
    }
    .pricing-price {
        font-size: 1.8rem;
        font-weight: 800;
        color: #0F172A;
        margin: 10px 0;
    }
    .pricing-features {
        list-style: none;
        padding: 0;
        margin: 14px 0 20px 0;
        font-size: 0.85rem;
        color: #475569;
        line-height: 1.8;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# Chaves de ativação válidas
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
    # Qualquer chave no formato QYXEL-XXXX onde XXXX são 4 dígitos
    if re.match(r"^QYXEL-\d{4}$", cleaned):
        return True
    return False


def _slugify(text: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", text.strip().lower())
    return cleaned.strip("_") or "leads"


def mask_phone(phone: str) -> str:
    """Ofusca parcialmente o telefone na versão demonstrativa para incentivar o upgrade."""
    phone_str = str(phone).strip()
    if len(phone_str) < 8:
        return phone_str
    return phone_str[:6] + " •••-•• " + phone_str[-2:]


def main() -> None:
    # Cabeçalho profissional corporativo
    c_head1, c_head2 = st.columns([3, 1])
    with c_head1:
        st.title("Qyxel LeadHunter B2B")
        st.caption(
            "Mecanismo avançado de prospecção e extração de contatos comerciais no Google Maps. "
            "Geração automatizada de planilhas higienizadas com link direto para WhatsApp."
        )

    # Estado de sessão
    if "leads_df" not in st.session_state:
        st.session_state["leads_df"] = pd.DataFrame()
    if "last_nicho" not in st.session_state:
        st.session_state["last_nicho"] = ""
    if "last_cidade" not in st.session_state:
        st.session_state["last_cidade"] = ""

    # Barra Lateral: Licenciamento e Configuração
    with st.sidebar:
        st.markdown("### Licenciamento & Acesso")
        license_key = st.text_input(
            "Chave de Acesso (Licença PRO)",
            value="",
            type="password",
            placeholder="Insira sua chave PRO",
            help="Usuários com chave possuem extrações ilimitadas e exportação completa com telefones visíveis.",
        )

        has_pro = is_key_valid(license_key)

        if has_pro:
            st.markdown(
                '<span class="badge-status badge-active">● Licença PRO Ativa</span>',
                unsafe_allow_html=True,
            )
            max_limit_allowed = 200
            default_limit = 50
        else:
            st.markdown(
                '<span class="badge-status badge-demo">● Modo Demonstração (Limitado)</span>',
                unsafe_allow_html=True,
            )
            st.caption("Sem licença: limite de até 10 empresas e telefones parcialmente ocultos.")
            max_limit_allowed = 10
            default_limit = 10

        st.divider()

        st.markdown("### Parâmetros de Busca")
        nicho = st.text_input(
            "Segmento Comercial",
            value="Clínica Odontológica",
            placeholder="Ex: Imobiliária, Escritório de Advocacia",
        )
        cidade = st.text_input(
            "Cidade e Estado",
            value="Vitória - ES",
            placeholder="Ex: São Paulo - SP, Vila Velha - ES",
        )

        max_results = st.slider(
            "Volume máximo de empresas",
            min_value=5,
            max_value=max_limit_allowed,
            value=default_limit,
            step=5 if has_pro else 1,
        )

        start_btn = st.button("Executar Extração", type="primary", use_container_width=True)

        st.divider()
        st.markdown(
            "**Suporte e Licenciamento:**  \n"
            "Qyxel Group Brasil  \n"
            "CNPJ: 39.903.641/0001-91  \n"
            "[Falar no WhatsApp](https://wa.me/5527992567995)"
        )

    # Execução da Extração
    if start_btn:
        if not nicho.strip() or not cidade.strip():
            st.error("Informe obrigatoriamente o Segmento e a Cidade antes de iniciar.")
        else:
            progress_bar = st.progress(0)
            status_text = st.empty()

            def on_progress(current: int, total: int, message: str) -> None:
                ratio = min(max(current / max(total, 1), 0.0), 1.0)
                progress_bar.progress(ratio)
                status_text.info(message)

            try:
                df_extracted = run_scrape_threaded(
                    nicho=nicho,
                    cidade=cidade,
                    max_results=max_results,
                    headless=True,
                    progress_cb=on_progress,
                )
                st.session_state["leads_df"] = df_extracted
                st.session_state["last_nicho"] = nicho.strip()
                st.session_state["last_cidade"] = cidade.strip()
                progress_bar.progress(1.0)

                if df_extracted.empty:
                    status_text.warning("Nenhum registro comercial localizado para os termos informados.")
                else:
                    status_text.success(
                        f"Extração concluída com sucesso. **{len(df_extracted)}** empresas capturadas."
                    )
            except Exception as exc:
                status_text.error(f"Falha na execução: {exc}")

    df: pd.DataFrame = st.session_state["leads_df"]

    # Se ainda não houver busca, exibe os Planos de Assinatura
    if df.empty:
        st.info("Defina os parâmetros na barra lateral e clique em **Executar Extração**.")

        st.markdown("---")
        st.subheader("Planos de Licenciamento & Acesso")
        st.caption("Adquira sua chave de acesso imediata via PIX para liberar extrações completas.")

        p1, p2, p3 = st.columns(3)

        with p1:
            st.markdown(
                """
                <div class="pricing-card">
                    <div>
                        <span class="pricing-badge">BUSCA AVULSA</span>
                        <h4>Pacote Starter</h4>
                        <div class="pricing-price">R$ 37 <span style="font-size: 0.9rem; color: #64748B; font-weight: 400;">/único</span></div>
                        <ul class="pricing-features">
                            <li>✔ 1 Extração de até 100 empresas</li>
                            <li>✔ Planilha Excel formatada (.xlsx)</li>
                            <li>✔ Links diretos para WhatsApp</li>
                            <li>✔ Dados de contato, nota e bairro</li>
                        </ul>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.link_button(
                "Contratar Starter (R$ 37)",
                "https://wa.me/5527992567995?text=Ola!%20Quero%20contratar%20o%20Plano%20Starter%20(R$%2037)%20do%20LeadHunter%20B2B.",
                use_container_width=True,
            )

        with p2:
            st.markdown(
                """
                <div class="pricing-card" style="border-color: #0F172A; border-width: 2px;">
                    <div>
                        <span class="pricing-badge" style="background: #2563EB;">MAIS POPULAR</span>
                        <h4>Licença PRO Ilimitada</h4>
                        <div class="pricing-price">R$ 97 <span style="font-size: 0.9rem; color: #64748B; font-weight: 400;">/vitalício</span></div>
                        <ul class="pricing-features">
                            <li>✔ <strong>Buscas ilimitadas</strong> em qualquer cidade</li>
                            <li>✔ Chave de Acesso PRO pessoal</li>
                            <li>✔ Até 200 contatos por busca</li>
                            <li>✔ Exportação ilimitada Excel e CSV</li>
                            <li>✔ Filtro de empresas sem website</li>
                            <li>✔ Suporte prioritário via WhatsApp</li>
                        </ul>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.link_button(
                "Garantir Licença PRO (R$ 97)",
                "https://wa.me/5527992567995?text=Ola!%20Quero%20adquirir%20minha%20Chave%20PRO%20(R$%2097)%20do%20LeadHunter%20B2B.",
                type="primary",
                use_container_width=True,
            )

        with p3:
            st.markdown(
                """
                <div class="pricing-card">
                    <div>
                        <span class="pricing-badge">AGÊNCIAS & SDR</span>
                        <h4>Pacote Enterprise</h4>
                        <div class="pricing-price">R$ 197 <span style="font-size: 0.9rem; color: #64748B; font-weight: 400;">/único</span></div>
                        <ul class="pricing-features">
                            <li>✔ Todas as funções do Plano PRO</li>
                            <li>✔ 3 Chaves de Acesso para sua equipe</li>
                            <li>✔ Base pronta de 1.000 contatos entregue</li>
                            <li>✔ Roteiro de abordagem comercial validado</li>
                        </ul>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.link_button(
                "Contratar Enterprise (R$ 197)",
                "https://wa.me/5527992567995?text=Ola!%20Quero%20o%20Plano%20Enterprise%20(R$%20197)%20do%20LeadHunter%20B2B.",
                use_container_width=True,
            )

        st.markdown("<br>", unsafe_allow_html=True)
        st.info(
            "💳 **Pagamento Imediato via PIX:** Chave CNPJ: `39.903.641/0001-91` (Qyxel). "
            "Após a transferência, envie o comprovante no WhatsApp (+55 27 99256-7995) para ativação imediata da sua chave."
        )
        return

    # Visualização de Resultados
    st.subheader("Registros Coletados")

    display_df = df.copy()

    # Se for modo demonstração, ofusca parte dos telefones para estimular a conversão
    if not has_pro:
        display_df["Telefone"] = display_df["Telefone"].apply(mask_phone)
        display_df["WhatsApp"] = "Disponível na Licença PRO"
        st.warning(
            "🔒 **Modo Demonstração:** Os números completos e links diretos de WhatsApp são liberados exclusivamente na **Licença PRO**. "
            "Insira sua chave na barra lateral ou adquira abaixo."
        )

    # Indicadores
    total_count = len(display_df)
    ratings = pd.to_numeric(display_df["Nota"], errors="coerce").dropna() if total_count else pd.Series([], dtype=float)
    avg_rating = f"{ratings.mean():.1f}" if not ratings.empty else "—"

    k1, k2, k3 = st.columns(3)
    k1.metric("Total de Empresas", total_count)
    k2.metric("Com Telefone Identificado", int((display_df["Telefone"].astype(str).str.strip() != "").sum()))
    k3.metric("Avaliação Média no Google", avg_rating)

    # Tabela de dados
    column_config = {
        "Website": st.column_config.LinkColumn("Website"),
        "Google Maps": st.column_config.LinkColumn("Google Maps", display_text="Ver Perfil"),
        "Nota": st.column_config.NumberColumn("Nota", format="%.1f"),
        "Avaliações": st.column_config.NumberColumn("Avaliações", format="%d"),
    }
    if has_pro:
        column_config["WhatsApp"] = st.column_config.LinkColumn("WhatsApp", display_text="Chamar no WhatsApp")

    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True,
        column_config=column_config,
    )

    # Seção de Exportação
    saved_nicho = st.session_state["last_nicho"] or nicho
    saved_cidade = st.session_state["last_cidade"] or cidade
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    base_name = f"leads_{_slugify(saved_nicho)}_{_slugify(saved_cidade)}_{stamp}"

    st.subheader("Exportar Dados")

    if has_pro:
        d1, d2 = st.columns(2)
        with d1:
            excel_bytes = export_to_excel_bytes(df, nicho=saved_nicho, cidade=saved_cidade)
            st.download_button(
                label="Baixar Planilha Excel Completa (.xlsx)",
                data=excel_bytes,
                file_name=f"{base_name}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
                type="primary",
            )
        with d2:
            csv_bytes = export_to_csv_bytes(df)
            st.download_button(
                label="Baixar Arquivo CSV (.csv)",
                data=csv_bytes,
                file_name=f"{base_name}.csv",
                mime="text/csv",
                use_container_width=True,
            )
    else:
        st.info("Para exportar a planilha completa em Excel (.xlsx) com todos os números e links de WhatsApp liberados, ative a sua Licença PRO.")
        st.link_button(
            "Desbloquear Planilha Completa via PIX (R$ 37)",
            "https://wa.me/5527992567995?text=Ola!%20Fiz%20a%20busca%20de%20" + saved_nicho + "%20e%20quero%20desbloquear%20a%20planilha%20completa%20por%20R$%2037.",
            type="primary",
            use_container_width=True,
        )


if __name__ == "__main__":
    main()
