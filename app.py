"""Qyxel LeadHunter B2B — Plataforma de Prospecção e Inteligência de Dados."""

from __future__ import annotations

from datetime import datetime
import re
from urllib.parse import quote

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
    .pix-checkout-box {
        background: #F8FAFC;
        border: 1px solid #CBD5E1;
        border-radius: 12px;
        padding: 24px;
        margin-top: 24px;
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
    """Calcula o checksum CRC16-CCITT exigido pelo padrão Pix do Banco Central."""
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
    key: str,
    name: str,
    city: str,
    amount: float,
    txid: str = "QYXEL",
) -> str:
    """Gera a string oficial do Pix Copia e Cola (padrão EMV BR Code)."""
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


def render_pix_box(plan_name: str, amount: float, txid: str = "LEADS") -> None:
    """Renderiza o QR Code scaneável e o campo PIX Copia e Cola com botão de envio no WhatsApp."""
    pix_string = generate_pix_payload(
        key="39903641000191",
        name="WALLAN DAVID PEIXOTO",
        city="VILA VELHA",
        amount=amount,
        txid=txid,
    )
    qr_url = f"https://api.qrserver.com/v1/create-qr-code/?size=250x250&data={quote(pix_string)}&color=0f172a"

    st.markdown(
        f"""
        <div style="background: #F1F5F9; border: 1px solid #CBD5E1; border-radius: 12px; padding: 20px; margin-top: 15px;">
            <h4 style="margin: 0 0 10px 0; color: #0F172A;">Pagamento via PIX — {plan_name}</h4>
            <p style="font-size: 0.9rem; color: #475569; margin-bottom: 15px;">
                Abra o app do seu banco, selecione <strong>PIX</strong> e escaneie o QR Code ou utilize o código <strong>Copia e Cola</strong> abaixo.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    q1, q2 = st.columns([1, 2])
    with q1:
        st.image(qr_url, caption="Aponte a câmera do seu banco", width=220)
    with q2:
        st.markdown(f"**Beneficiário:** Wallan David Peixoto (Qyxel Group)")
        st.markdown(f"**Chave CNPJ:** `39.903.641/0001-91`")
        st.markdown(f"**Valor:** **R$ {amount:.2f}**")

        st.markdown("**Código PIX Copia e Cola:**")
        st.code(pix_string, language="text")

        msg_wpp = f"Ola! Acabei de fazer o PIX de R$ {amount:.2f} para o {plan_name}. Segue meu comprovante para liberar a chave."
        link_wpp = f"https://wa.me/5527992567995?text={quote(msg_wpp)}"
        st.link_button("Já paguei, enviar comprovante no WhatsApp 📲", link_wpp, type="primary", use_container_width=True)


def main() -> None:
    c_head1, c_head2 = st.columns([3, 1])
    with c_head1:
        st.title("Qyxel LeadHunter B2B")
        st.caption(
            "Mecanismo avançado de prospecção e extração de contatos comerciais no Google Maps. "
            "Geração automatizada de planilhas higienizadas com link direto para WhatsApp."
        )

    if "leads_df" not in st.session_state:
        st.session_state["leads_df"] = pd.DataFrame()
    if "last_nicho" not in st.session_state:
        st.session_state["last_nicho"] = ""
    if "last_cidade" not in st.session_state:
        st.session_state["last_cidade"] = ""

    # Barra Lateral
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

    # Se ainda não houver busca, exibe os Planos de Assinatura + QR Code Checkout
    if df.empty:
        st.info("Defina os parâmetros na barra lateral e clique em **Executar Extração**.")

        st.markdown("---")
        st.subheader("Planos de Licenciamento & Acesso")
        st.caption("Adquira sua chave de acesso com ativação imediata via PIX.")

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

        # Checkout PIX Interativo com QR Code
        st.markdown("<br>", unsafe_allow_html=True)
        st.subheader("💳 Pagamento Instantâneo via QR Code PIX")
        selected_plan = st.radio(
            "Selecione o plano desejado para gerar o QR Code:",
            ["Licença PRO Ilimitada (R$ 97,00) — Recomendado", "Pacote Starter (R$ 37,00)", "Pacote Enterprise (R$ 197,00)"],
            horizontal=True,
        )

        if "97" in selected_plan:
            render_pix_box("Licença PRO Ilimitada", 97.00, txid="PRO97")
        elif "37" in selected_plan:
            render_pix_box("Pacote Starter", 37.00, txid="START37")
        else:
            render_pix_box("Pacote Enterprise", 197.00, txid="ENT197")

        return

    # Visualização de Resultados
    st.subheader("Registros Coletados")

    display_df = df.copy()

    if not has_pro:
        display_df["Telefone"] = display_df["Telefone"].apply(mask_phone)
        display_df["WhatsApp"] = "Disponível na Licença PRO"
        st.warning(
            "🔒 **Modo Demonstração:** Os números completos e links diretos de WhatsApp são liberados exclusivamente na **Licença PRO**. "
            "Gere o QR Code PIX abaixo para desbloquear imediatamente."
        )

    total_count = len(display_df)
    ratings = pd.to_numeric(display_df["Nota"], errors="coerce").dropna() if total_count else pd.Series([], dtype=float)
    avg_rating = f"{ratings.mean():.1f}" if not ratings.empty else "—"

    k1, k2, k3 = st.columns(3)
    k1.metric("Total de Empresas", total_count)
    k2.metric("Com Telefone Identificado", int((display_df["Telefone"].astype(str).str.strip() != "").sum()))
    k3.metric("Avaliação Média no Google", avg_rating)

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
        with st.expander("Gerar QR Code PIX para desbloquear agora (R$ 37 ou R$ 97)", expanded=True):
            render_pix_box("Desbloqueio de Planilha", 37.00, txid="LEAD37")


if __name__ == "__main__":
    main()
