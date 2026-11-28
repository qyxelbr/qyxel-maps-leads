"""Qyxel Maps Leads (LeadHunter B2B) - Streamlit Web Application."""

from __future__ import annotations

from datetime import datetime
import re

import pandas as pd
import streamlit as st

from src.exporter import export_to_csv_bytes, export_to_excel_bytes
from src.scraper import run_scrape_threaded

st.set_page_config(
    page_title="Qyxel Maps Leads | LeadHunter B2B",
    page_icon="🚀",
    layout="wide",
)

# Subtle styling for KPI cards and header
st.markdown(
    """
    <style>
    .block-container { padding-top: 1.8rem; padding-bottom: 2rem; }
    div[data-testid="stMetric"] {
        background-color: rgba(15, 23, 42, 0.04);
        border: 1px solid rgba(148, 163, 184, 0.25);
        border-radius: 10px;
        padding: 12px 16px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def _slugify(text: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", text.strip().lower())
    return cleaned.strip("_") or "leads"


def main() -> None:
    st.title("🚀 Qyxel Maps Leads (LeadHunter B2B)")
    st.caption(
        "Extraia leads B2B públicos do Google Maps com WhatsApp 1-clique, endereço, CEP, "
        "nota e exportação pronta para Excel (.xlsx) e CSV — sem custo de API."
    )

    if "leads_df" not in st.session_state:
        st.session_state["leads_df"] = pd.DataFrame()
    if "last_nicho" not in st.session_state:
        st.session_state["last_nicho"] = ""
    if "last_cidade" not in st.session_state:
        st.session_state["last_cidade"] = ""

    with st.sidebar:
        st.header("🎯 Configuração da Busca")
        nicho = st.text_input(
            "Nicho / Segmento",
            value="Clínica Odontológica",
            placeholder="Ex: Imobiliária, Academia, Oficina Mecânica",
        )
        cidade = st.text_input(
            "Cidade / Região",
            value="Curitiba - PR",
            placeholder="Ex: São Paulo - SP, Campinas",
        )
        max_results = st.slider(
            "Quantidade máxima de empresas",
            min_value=5,
            max_value=200,
            value=25,
            step=5,
        )
        headless = st.checkbox("Modo invisível (Headless)", value=True)
        start_btn = st.button("🚀 Iniciar Extração", type="primary", use_container_width=True)

        st.divider()
        st.markdown("**Dica de Monetização:**")
        st.info(
            "Use os filtros pós-coleta para separar empresas **sem website** "
            "ou **mal avaliadas** e oferecer serviços com alta taxa de conversão."
        )

    if start_btn:
        if not nicho.strip() or not cidade.strip():
            st.error("Preencha o **Nicho** e a **Cidade** antes de iniciar a extração.")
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
                    headless=headless,
                    progress_cb=on_progress,
                )
                st.session_state["leads_df"] = df_extracted
                st.session_state["last_nicho"] = nicho.strip()
                st.session_state["last_cidade"] = cidade.strip()
                progress_bar.progress(1.0)
                if df_extracted.empty:
                    status_text.warning("Nenhuma empresa encontrada para essa busca.")
                else:
                    status_text.success(
                        f"Extração concluída! **{len(df_extracted)}** empresas coletadas."
                    )
            except Exception as exc:
                status_text.error(f"Erro durante a extração: {exc}")

    df: pd.DataFrame = st.session_state["leads_df"]
    if df.empty:
        st.info(
            "Configure o **Nicho** e a **Cidade** na barra lateral e clique em "
            "**🚀 Iniciar Extração** para gerar sua planilha de leads."
        )
        return

    # Post-extraction filters
    st.subheader("🔎 Filtros Inteligentes")
    f1, f2, f3, f4, f5 = st.columns([1.2, 1.2, 1.2, 1.2, 1.2])
    with f1:
        only_phone = st.checkbox("Apenas com Telefone", value=False)
    with f2:
        only_mobile = st.checkbox("Apenas Celular / WhatsApp", value=False)
    with f3:
        only_no_site = st.checkbox("Apenas SEM Website", value=False)
    with f4:
        min_rating = st.slider("Nota mínima", 0.0, 5.0, 0.0, 0.5)
    with f5:
        min_reviews = st.number_input("Mín. avaliações", min_value=0, value=0, step=5)

    filtered = df.copy()
    if only_phone:
        filtered = filtered[filtered["Telefone"].astype(str).str.strip() != ""]
    if only_mobile:
        filtered = filtered[filtered["Tipo Telefone"] == "Celular / WhatsApp"]
    if only_no_site:
        filtered = filtered[filtered["Website"].astype(str).str.strip() == ""]
    if min_rating > 0:
        filtered = filtered[pd.to_numeric(filtered["Nota"], errors="coerce").fillna(0.0) >= min_rating]
    if min_reviews > 0:
        filtered = filtered[pd.to_numeric(filtered["Avaliações"], errors="coerce").fillna(0) >= min_reviews]

    # KPI metrics
    total_count = len(filtered)
    wa_count = int(filtered["WhatsApp"].astype(str).str.startswith("http").sum()) if total_count else 0
    no_site_count = int((filtered["Website"].astype(str).str.strip() == "").sum()) if total_count else 0
    ratings = pd.to_numeric(filtered["Nota"], errors="coerce").dropna() if total_count else pd.Series([], dtype=float)
    avg_rating = f"{ratings.mean():.1f}" if not ratings.empty else "—"

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Empresas Filtradas", total_count)
    k2.metric("Com Link WhatsApp", wa_count)
    k3.metric("Sem Website (Oportunidade)", no_site_count)
    k4.metric("Nota Média", avg_rating)

    # Interactive table
    st.subheader("📋 Leads Extraídos")
    st.dataframe(
        filtered,
        use_container_width=True,
        hide_index=True,
        column_config={
            "WhatsApp": st.column_config.LinkColumn("WhatsApp", display_text="Abrir WhatsApp"),
            "Website": st.column_config.LinkColumn("Website"),
            "Google Maps": st.column_config.LinkColumn("Google Maps", display_text="Ver no Maps"),
            "Nota": st.column_config.NumberColumn("Nota", format="%.1f"),
            "Avaliações": st.column_config.NumberColumn("Avaliações", format="%d"),
        },
    )

    # Export buttons
    saved_nicho = st.session_state["last_nicho"] or nicho
    saved_cidade = st.session_state["last_cidade"] or cidade
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    base_name = f"leads_{_slugify(saved_nicho)}_{_slugify(saved_cidade)}_{stamp}"

    st.subheader("📥 Exportar Planilha")
    d1, d2, d3 = st.columns(3)
    with d1:
        excel_bytes = export_to_excel_bytes(filtered, nicho=saved_nicho, cidade=saved_cidade)
        st.download_button(
            label="📊 Baixar Excel Completo (.xlsx)",
            data=excel_bytes,
            file_name=f"{base_name}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
            type="primary",
        )
    with d2:
        csv_bytes = export_to_csv_bytes(filtered)
        st.download_button(
            label="📄 Baixar CSV (.csv)",
            data=csv_bytes,
            file_name=f"{base_name}.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with d3:
        sample_df = filtered.head(10)
        sample_bytes = export_to_excel_bytes(sample_df, nicho=saved_nicho, cidade=saved_cidade)
        st.download_button(
            label="🎁 Baixar Amostra (10 leads .xlsx)",
            data=sample_bytes,
            file_name=f"amostra_{base_name}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )

    # Sales pitch helper
    with st.expander("💬 Script de Vendas para WhatsApp / Direct (Copiar e Colar)"):
        pitch = (
            f"Fala [Nome], tudo bem?\n"
            f"Notei que você atua forte no mercado de {saved_nicho} aqui na região. "
            f"Eu desenvolvi uma ferramenta de inteligência de dados que acabou de mapear "
            f"{wa_count} empresas com WhatsApp ativo e contato direto em {saved_cidade}.\n"
            f"Estou disponibilizando essa base filtrada hoje por apenas R$ 47 no Pix para quem quer "
            f"fechar novos clientes essa semana. Te envio a planilha de teste agora para você conferir?"
        )
        st.code(pitch, language="text")


if __name__ == "__main__":
    main()
