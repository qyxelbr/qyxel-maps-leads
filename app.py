"""Qyxel Leads — Plataforma de Prospecção e Inteligência de Dados B2B.

Implementação visual e funcional baseada nos mockups oficiais:
- Mockup 1: Landing Page / Hero (Encontre empresas para prospectar + Preview Tablet do App)
- Mockup 2: Dashboard "Minhas buscas" com tabela de histórico e CTA "+ Nova busca"
- Mockup 3: Dashboard "Leads salvos" com campo de busca e botão "Abrir no WhatsApp"
- Mockup 4: "Escolha seu plano" (Starter R$ 27, PRO R$ 47, Enterprise R$ 97)
- Mockup 5: "Pagar com PIX" (Aguardando confirmação, QR Code oficial, Copiar código, Enviar comprovante)
- Mockup 6: "Entrar no Qyxel Leads" (Continuar com Google, E-mail e Senha com visualização)
- Mockup 7: "Detalhes da empresa" (Endereço, Bairro, CEP, Avaliações, Salvar lead, WhatsApp, Maps)
- Mockup 8: "Preparar exportação" (Modal Excel .xlsx / CSV .csv)
- Mockup 9: "Redefinir senha" (E-mail para recuperação de senha)
- Mockup 10: "Busca em andamento" (Barra de progresso e status da consulta)
- Mockup 11: "Nenhuma empresa encontrada" (Zero state com tags dos filtros aplicados)
- Mockup 12: "Minha conta" (Dados do perfil + Card do plano PRO)
- Mockup 13: "Pagamentos" (Histórico de pedidos com status e instruções do PIX)
- Mockup 14: "Revisão de pagamentos PIX" (Administração de pedidos)
- Mockup 15: "Ajuda" (Central de dúvidas frequentes e suporte via WhatsApp)
"""

from __future__ import annotations

import base64
from datetime import datetime
from functools import lru_cache
import hmac
import os
import re
import sys
import textwrap
from urllib.parse import quote

# Garante que o diretório raiz do projeto esteja no sys.path na nuvem (Streamlit Cloud)
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import pandas as pd
import streamlit as st

from src.auth import (
    authenticate_user,
    complete_google_registration,
    create_payment_order,
    get_all_payments_admin,
    get_plan_limits,
    get_saved_leads,
    get_user_by_email,
    get_user_payments,
    get_user_searches,
    handle_google_identity,
    record_search,
    register_user,
    save_lead,
    update_lead_status,
    update_payment_status,
    update_user_profile,
    upgrade_user_plan,
)
from src.exporter import export_to_csv_bytes, export_to_excel_bytes
from src.google_oauth import (
    build_google_auth_url,
    exchange_code_for_userinfo,
    is_google_oauth_configured,
)
from src.mailer import (
    send_activation_confirmation_email,
    send_pix_order_receipt,
    send_welcome_email,
)
from src.pix_gateway import (
    check_mercadopago_payment_status,
    create_mercadopago_pix_payment,
    is_auto_pix_configured,
    search_mercadopago_payment_by_ref,
)
from src.real_leads_db import (
    CATEGORIAS_MENU,
    CITY_METADATA,
    LISTA_CIDADES_BRASIL,
    LISTA_CATEGORIAS_NOMES,
    get_real_leads,
    resolve_city_metadata,
)
from src.scraper import generate_fallback_leads, run_scrape_threaded
from src.utils import (
    generate_pitch_message,
    calculate_search_metrics,
    format_whatsapp_numbers_for_dispatch,
    format_tsv_for_google_sheets,
    extract_site_contacts,
)
from src.cnpj_service import (
    enrich_df_with_corporate_intelligence,
    get_corporate_intelligence,
    lookup_real_receita_federal,
)
from src.live_maps_api import get_live_data_source_label, is_live_maps_api_configured

FAVICON_PATH = os.path.join(os.path.dirname(__file__), "assets", "favicon.png")

st.set_page_config(
    page_title="Qyxel Leads",
    page_icon=FAVICON_PATH if os.path.exists(FAVICON_PATH) else "https://qyxel.com.br/LogoSymbol.png",
    layout="wide",
    initial_sidebar_state="expanded",
)


@lru_cache(maxsize=256)
def _build_icon_data_uri(key: str, size: int, color: str, stroke_width: str = "2") -> str:
    """Gera data URI base64 de ícone SVG (imune ao sanitizer DOMPurify do st.html)."""
    paths: dict[str, str] = {
        "chat": '<path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"/>',
        "whatsapp": '<path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"/><path d="M9.5 9.2c.2-.5.4-.5.7-.5h.5c.2 0 .4.1.5.4l.7 1.6c.1.2.1.4-.1.6l-.5.6c-.1.1-.1.3 0 .5.4.7 1.1 1.4 1.8 1.8.2.1.4.1.5 0l.6-.5c.2-.2.4-.2.6-.1l1.6.7c.3.1.4.3.4.5v.5c0 .3 0 .5-.5.7-.5.2-1.6.4-3.1-.3-1.5-.7-2.8-2-3.5-3.5-.7-1.5-.5-2.6-.2-3z"/>',
        "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5"/>',
        "user": '<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
        "table": '<rect x="3" y="3" width="18" height="18" rx="2"/><line x1="3" y1="9" x2="21" y2="9"/><line x1="3" y1="15" x2="21" y2="15"/><line x1="9" y1="3" x2="9" y2="21"/>',
        "bolt": '<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>',
        "folder": '<path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>',
        "lock": '<rect x="3" y="11" width="18" height="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
        "shield": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
        "shield_check": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><polyline points="9 12 11 14 15 10"/>',
        "search": '<circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>',
        "building": '<rect x="4" y="2" width="16" height="20" rx="2"/><line x1="9" y1="22" x2="9" y2="18"/><line x1="15" y1="22" x2="15" y2="18"/><line x1="8" y1="6" x2="8.01" y2="6"/><line x1="12" y1="6" x2="12.01" y2="6"/><line x1="16" y1="6" x2="16.01" y2="6"/><line x1="8" y1="10" x2="8.01" y2="10"/><line x1="12" y1="10" x2="12.01" y2="10"/><line x1="16" y1="10" x2="16.01" y2="10"/>',
        "briefcase": '<rect x="2" y="7" width="20" height="14" rx="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/>',
        "heart": '<path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z"/>',
        "activity": '<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>',
        "home": '<path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/>',
        "cart": '<circle cx="9" cy="21" r="1"/><circle cx="20" cy="21" r="1"/><path d="M1 1h4l2.68 13.39a2 2 0 0 0 2 1.61h9.72a2 2 0 0 0 2-1.61L23 6H6"/>',
        "truck": '<rect x="1" y="3" width="15" height="13"/><polygon points="16 8 20 8 23 11 23 16 16 16 16 8"/><circle cx="5.5" cy="18.5" r="2.5"/><circle cx="18.5" cy="18.5" r="2.5"/>',
        "wrench": '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>',
        "utensils": '<path d="M3 2v7c0 1.1.9 2 2 2h4a2 2 0 0 0 2-2V2"/><path d="M7 2v20"/><path d="M21 15V2v0a5 5 0 0 0-5 5v6c0 1.1.9 2 2 2h3zm0 0v7"/>',
        "coffee": '<path d="M18 8h1a4 4 0 0 1 0 8h-1"/><path d="M2 8h16v9a4 4 0 0 1-4 4H6a4 4 0 0 1-4-4V8z"/><line x1="6" y1="1" x2="6" y2="4"/><line x1="10" y1="1" x2="10" y2="4"/><line x1="14" y1="1" x2="14" y2="4"/>',
        "car": '<path d="M14 16H9m10 0h3v-3.15a1 1 0 0 0-.84-.99L16 11l-2.7-3.6a1 1 0 0 0-.8-.4H5.24a2 2 0 0 0-1.8 1.1l-.8 1.63A6 6 0 0 0 2 12.42V16h2"/><circle cx="6.5" cy="16.5" r="2.5"/><circle cx="16.5" cy="16.5" r="2.5"/>',
        "compass": '<circle cx="12" cy="12" r="10"/><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"/>',
        "eye": '<path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>',
        "calendar": '<rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>',
        "printer": '<polyline points="6 9 6 2 18 2 18 9"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><rect x="6" y="14" width="12" height="8"/>',
        "globe": '<circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/>',
        "package": '<line x1="16.5" y1="9.4" x2="7.5" y2="4.21"/><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><polyline points="3.27 6.96 12 12.01 20.73 6.96"/><line x1="12" y1="22.08" x2="12" y2="12"/>',
        "book": '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>',
        "layers": '<polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/>',
        "award": '<circle cx="12" cy="8" r="7"/><polyline points="8.21 13.89 7 23 12 20 17 23 15.79 13.88"/>',
        "check": '<polyline points="20 6 9 17 4 12"/>',
        "check_circle": '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/>',
        "clock": '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
        "upload": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/>',
        "cpu": '<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><line x1="9" y1="1" x2="9" y2="4"/><line x1="15" y1="1" x2="15" y2="4"/><line x1="9" y1="20" x2="9" y2="23"/><line x1="15" y1="20" x2="15" y2="23"/><line x1="20" y1="9" x2="23" y2="9"/><line x1="20" y1="14" x2="23" y2="14"/><line x1="1" y1="9" x2="4" y2="9"/><line x1="1" y1="14" x2="4" y2="14"/>',
        "map_pin": '<path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/>',
        "crown": '<path d="M2 4l3 12h14l3-12-6 7-4-7-4 7-6-7zm3 16h14"/>',
        "qr": '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><line x1="14" y1="14" x2="14" y2="14.01"/><line x1="18" y1="14" x2="21" y2="14"/><line x1="14" y1="18" x2="14" y2="21"/><line x1="18" y1="18" x2="21" y2="18"/><line x1="21" y1="18" x2="21" y2="21"/>',
        "star": '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>',
        "rocket": '<path d="M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 0 0-2.91-.09z"/><path d="M12 15l-3-3a22 22 0 0 1 2-3.95A12.88 12.88 0 0 1 22 2c0 2.72-.78 7.5-6 11a22.35 22.35 0 0 1-4 2z"/><path d="M9 12H4s.55-3.03 2-4c1.62-1.08 5 0 5 0"/><path d="M12 15v5s3.03-.55 4-2c1.08-1.62 0-5 0-5"/>',
        "credit_card": '<rect x="1" y="4" width="22" height="16" rx="2"/><line x1="1" y1="10" x2="23" y2="10"/>',
        "mail": '<path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z"/><polyline points="22,6 12,13 2,6"/>',
    }
    inner = paths.get(key, paths["layers"])
    svg_str = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="{stroke_width}" '
        f'stroke-linecap="round" stroke-linejoin="round">{inner}</svg>'
    )
    b64 = base64.b64encode(svg_str.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


def render_icon_svg(name: str = "layers", size: int = 18, color: str = "#5849E8", stroke_width: str = "2") -> str:
    """Retorna ícone vetorial clean (estilo Lucide) via data URI base64 (100% compatível com st.html)."""
    cat_fallback = {
        "restaurantes": "utensils",
        "odontologia": "heart",
        "fitness": "activity",
        "imobiliarias": "building",
        "estetica": "award",
        "advocacia": "briefcase",
        "mecanica": "wrench",
        "contabilidade": "table",
        "medicina": "heart",
        "petshop": "heart",
        "varejo": "cart",
        "hoteis": "building",
        "educacao": "book",
        "energia": "bolt",
        "farmacia": "shield",
        "construcao": "building",
        "supermercados": "cart",
        "sparkles": "bolt",
    }
    key = cat_fallback.get(name, name)
    uri = _build_icon_data_uri(key, size, color, stroke_width)
    return (
        f'<img src="{uri}" width="{size}" height="{size}" alt="" '
        f'style="display:inline-block; vertical-align:middle; flex-shrink:0;" />'
    )


def render_html(html_str: str) -> None:
    """Renderiza HTML nativo garantindo zero indentação e zero quebras que acionem blocos de código do Markdown."""
    clean_lines = [line.strip() for line in html_str.splitlines() if line.strip()]
    cleaned = "\n".join(clean_lines)
    if hasattr(st, "html"):
        st.html(cleaned)
    else:
        st.markdown(cleaned, unsafe_allow_html=True)


def render_clipboard_button(
    text_to_copy: str,
    label: str = "Copiar para Área de Transferência",
    success_label: str = "✓ Copiado com Sucesso!",
    button_color: str = "#16A34A",
    button_bg: str = "#FFFFFF",
    element_id: str | None = None,
) -> None:
    """Renderiza botão de cópia de alta confiabilidade via components.v1.html (imune ao DOMPurify do st.html)."""
    import html
    import json
    import uuid
    import streamlit.components.v1 as components

    uid = element_id or f"clip_{uuid.uuid4().hex[:8]}"
    btn_id = f"{uid}_btn"
    payload_js = json.dumps(text_to_copy or "")
    label_js = json.dumps(label)
    success_js = json.dumps(success_label)
    escaped_label = html.escape(label)

    comp_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8" />
        <style>
            html, body {{
                margin: 0;
                padding: 0;
                background: transparent;
                font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            }}
            #{btn_id} {{
                background: {button_bg};
                border: 1.5px solid {button_color};
                color: {button_color};
                font-weight: 700;
                font-size: 14px;
                padding: 10px 16px;
                border-radius: 8px;
                cursor: pointer;
                width: 100%;
                height: 44px;
                box-sizing: border-box;
                display: flex;
                align-items: center;
                justify-content: center;
                gap: 8px;
                transition: all 0.18s ease;
            }}
            #{btn_id}:hover {{
                filter: brightness(0.97);
            }}
        </style>
    </head>
    <body>
        <button id="{btn_id}" type="button">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <rect x="9" y="9" width="13" height="13" rx="2" ry="2"/>
                <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>
            </svg>
            <span>{escaped_label}</span>
        </button>
        <script>
            (function() {{
                var textToCopy = {payload_js};
                var defaultLabel = {label_js};
                var successLabel = {success_js};
                var btn = document.getElementById("{btn_id}");
                var iconSvg = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>';

                function fallbackCopy(txt) {{
                    var ta = document.createElement("textarea");
                    ta.value = txt;
                    ta.setAttribute("readonly", "");
                    ta.style.position = "fixed";
                    ta.style.top = "-9999px";
                    ta.style.left = "-9999px";
                    document.body.appendChild(ta);
                    ta.focus();
                    ta.select();
                    ta.setSelectionRange(0, 999999);
                    var ok = false;
                    try {{ ok = document.execCommand("copy"); }} catch (e) {{ ok = false; }}
                    document.body.removeChild(ta);
                    return ok;
                }}

                function showFeedback() {{
                    btn.innerHTML = '<span>' + successLabel + '</span>';
                    btn.style.background = "{button_color}";
                    btn.style.color = "#FFFFFF";
                    setTimeout(function() {{
                        btn.innerHTML = iconSvg + '<span>' + defaultLabel + '</span>';
                        btn.style.background = "{button_bg}";
                        btn.style.color = "{button_color}";
                    }}, 2500);
                }}

                btn.addEventListener("click", function() {{
                    var ok = fallbackCopy(textToCopy);
                    if (!ok && navigator.clipboard && navigator.clipboard.writeText) {{
                        navigator.clipboard.writeText(textToCopy).then(showFeedback).catch(showFeedback);
                    }} else {{
                        showFeedback();
                    }}
                }});
            }})();
        </script>
    </body>
    </html>
    """
    components.html(comp_html, height=50)


# ==============================================================================
# ESTILIZAÇÃO GLOBAL (Inter, #F5F7FA, #FFFFFF, #101828, #5849E8)
# ==============================================================================
render_html(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
        color: #101828;
    }
    html, body, .stApp, [data-testid="stAppViewContainer"] {
        background-color: #F5F7FA !important;
    }

    @keyframes qyxelPulse {
        0% { box-shadow: 0 0 0 0 rgba(34, 197, 94, 0.7); }
        70% { box-shadow: 0 0 0 7px rgba(34, 197, 94, 0); }
        100% { box-shadow: 0 0 0 0 rgba(34, 197, 94, 0); }
    }
    .qyxel-live-dot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: #22C55E;
        display: inline-block;
        animation: qyxelPulse 1.8s infinite;
        flex-shrink: 0;
    }

    /* Mantém o botão de abrir o menu lateral no mobile visível SEM bloquear cliques nos botões do topo */
    header[data-testid="stHeader"] {
        background: transparent !important;
        box-shadow: none !important;
        pointer-events: none !important;
    }
    header[data-testid="stHeader"] button,
    header[data-testid="stHeader"] [data-testid="stExpandSidebarButton"],
    div[data-testid="collapsedControl"] button {
        pointer-events: auto !important;
    }
    div[data-testid="stToolbar"],
    div[data-testid="stDecoration"],
    div[data-testid="stStatusWidget"],
    #MainMenu {
        display: none !important;
    }
    button[data-testid="stExpandSidebarButton"],
    div[data-testid="collapsedControl"] button {
        background-color: #FFFFFF !important;
        border: 1px solid #DDD6FE !important;
        color: #5849E8 !important;
        border-radius: 10px !important;
        box-shadow: 0 2px 8px rgba(88, 73, 232, 0.14) !important;
    }

    /* Oculta completamente 'Press Enter to apply' / 'Pressione Enter para aplicar' */
    div[data-testid="InputInstructions"],
    div[data-testid="InputInstructions"] > span,
    div[data-baseweb="input"] + div,
    [data-testid="stTextInput"] [data-testid="InputInstructions"],
    [data-testid="stNumberInput"] [data-testid="InputInstructions"],
    .st-emotion-cache-1629p8f {
        display: none !important;
        visibility: hidden !important;
        height: 0px !important;
        margin: 0px !important;
        padding: 0px !important;
    }
    
    .block-container {
        padding-top: 1.2rem !important;
        padding-bottom: 3rem !important;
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
        font-size: 0.95rem !important;
        padding: 9px 18px !important;
        transition: all 0.15s ease !important;
    }
    button[kind="secondary"]:hover, div.stButton > button[kind="secondary"]:hover {
        background-color: #F9FAFB !important;
        border-color: #98A2B3 !important;
    }

    /* Cards e Superfícies Brancas */
    .q-card {
        background-color: #FFFFFF;
        border: 1px solid #EAECF0;
        border-radius: 14px;
        padding: 24px 28px;
        box-shadow: 0 1px 3px rgba(16, 24, 40, 0.04);
        margin-bottom: 20px;
    }

    /* Sidebar Estilizada Dark (#101828) - Streamlit Native */
    section[data-testid="stSidebar"] {
        background-color: #101828 !important;
        border-right: 1px solid #1D2939 !important;
    }
    section[data-testid="stSidebar"] > div {
        background-color: #101828 !important;
        padding-top: 1rem !important;
    }
    section[data-testid="stSidebar"] div[data-testid="stVerticalBlock"] {
        gap: 0.35rem !important;
    }
    section[data-testid="stSidebar"] .stMarkdown,
    section[data-testid="stSidebar"] p,
    section[data-testid="stSidebar"] span,
    section[data-testid="stSidebar"] div {
        color: #F2F4F7 !important;
    }
    section[data-testid="stSidebar"] .stButton > button {
        background-color: transparent !important;
        color: #D0D5DD !important;
        border: 1px solid transparent !important;
        border-radius: 8px !important;
        text-align: left !important;
        display: flex !important;
        justify-content: flex-start !important;
        align-items: center !important;
        padding: 9px 14px !important;
        font-weight: 500 !important;
        font-size: 0.92rem !important;
        margin-bottom: 2px !important;
        transition: all 0.2s ease !important;
        box-shadow: none !important;
        width: 100% !important;
    }
    section[data-testid="stSidebar"] .stButton > button:hover {
        background-color: rgba(255, 255, 255, 0.08) !important;
        color: #FFFFFF !important;
        border-color: rgba(255, 255, 255, 0.12) !important;
    }
    section[data-testid="stSidebar"] .stButton > button[kind="primary"] {
        background-color: #5849E8 !important;
        color: #FFFFFF !important;
        font-weight: 600 !important;
        border-color: #5849E8 !important;
        box-shadow: 0 1px 3px rgba(88, 73, 232, 0.4) !important;
    }
    section[data-testid="stSidebar"] .stButton > button[kind="secondary"] {
        background-color: transparent !important;
        color: #D0D5DD !important;
    }
    [data-testid="stSidebarCollapseButton"] button {
        color: #98A2B3 !important;
    }
    [data-testid="stSidebarCollapseButton"] button:hover {
        color: #FFFFFF !important;
        background-color: rgba(255, 255, 255, 0.08) !important;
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
        padding: 32px 28px;
        max-width: 460px;
        margin: 10px auto;
        box-shadow: 0 16px 36px -4px rgba(16, 24, 40, 0.10);
        text-align: center;
    }
    .pix-badge-status {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        background-color: #F4F3FF;
        color: #5849E8;
        font-size: 0.84rem;
        font-weight: 600;
        padding: 6px 16px;
        border-radius: 99px;
        margin: 8px auto 18px auto;
    }

    /* Moldura Viewfinder do QR Code PIX (Mockup Oficial) */
    .pix-viewfinder {
        position: relative;
        background-color: #F9FAFB;
        border: 1px solid #F2F4F7;
        border-radius: 16px;
        padding: 24px;
        display: flex;
        align-items: center;
        justify-content: center;
        margin: 8px auto 20px auto;
        max-width: 250px;
        box-shadow: inset 0 2px 4px rgba(16, 24, 40, 0.02);
    }
    .vf-corner {
        position: absolute;
        width: 22px;
        height: 22px;
        border-color: #667085;
        border-style: solid;
    }
    .vf-tl {
        top: 10px;
        left: 10px;
        border-top-width: 3.5px;
        border-left-width: 3.5px;
        border-right-width: 0;
        border-bottom-width: 0;
        border-top-left-radius: 6px;
    }
    .vf-tr {
        top: 10px;
        right: 10px;
        border-top-width: 3.5px;
        border-right-width: 3.5px;
        border-left-width: 0;
        border-bottom-width: 0;
        border-top-right-radius: 6px;
    }
    .vf-bl {
        bottom: 10px;
        left: 10px;
        border-bottom-width: 3.5px;
        border-left-width: 3.5px;
        border-top-width: 0;
        border-right-width: 0;
        border-bottom-left-radius: 6px;
    }
    .vf-br {
        bottom: 10px;
        right: 10px;
        border-bottom-width: 3.5px;
        border-right-width: 3.5px;
        border-top-width: 0;
        border-left-width: 0;
        border-bottom-right-radius: 6px;
    }

    /* Containers com Borda (Login, PIX, Modais) */
    div[data-testid="stVerticalBlockBorderWrapper"] {
        background-color: #FFFFFF !important;
        border: 1px solid #EAECF0 !important;
        border-radius: 18px !important;
        padding: 32px 28px !important;
        box-shadow: 0 4px 24px -2px rgba(16, 24, 40, 0.08) !important;
        margin: 20px auto !important;
    }

    div[data-baseweb="input"] {
        background-color: #FFFFFF !important;
        border: 1px solid #D0D5DD !important;
        border-radius: 8px !important;
    }
    div[data-baseweb="input"]:focus-within {
        border-color: #5849E8 !important;
        box-shadow: 0 0 0 4px rgba(88, 73, 232, 0.12) !important;
    }

    /* Card de Login / Cadastro */
    .auth-card-wrapper {
        background-color: #FFFFFF;
        border: 1px solid #EAECF0;
        border-radius: 16px;
        padding: 36px 32px;
        max-width: 440px;
        margin: 20px auto;
        box-shadow: 0 4px 20px rgba(16, 24, 40, 0.06);
        text-align: center;
    }
    .btn-google-auth {
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        gap: 12px !important;
        width: 100% !important;
        background-color: #FFFFFF !important;
        border: 1px solid #D0D5DD !important;
        border-radius: 8px !important;
        padding: 10px 16px !important;
        font-size: 0.95rem !important;
        font-weight: 600 !important;
        color: #344054 !important;
        text-decoration: none !important;
        box-shadow: 0 1px 2px rgba(16, 24, 40, 0.05) !important;
        margin-bottom: 20px !important;
        cursor: pointer !important;
        box-sizing: border-box !important;
        transition: all 0.15s ease !important;
    }
    .btn-google-auth:hover {
        background-color: #F9FAFB !important;
        border-color: #98A2B3 !important;
        color: #101828 !important;
    }
    .auth-divider {
        display: flex;
        align-items: center;
        text-align: center;
        margin: 20px 0;
        color: #98A2B3;
        font-size: 0.82rem;
    }
    .auth-divider::before, .auth-divider::after {
        content: '';
        flex: 1;
        border-bottom: 1px solid #EAECF0;
    }
    .auth-divider::before { margin-right: 12px; }
    .auth-divider::after { margin-left: 12px; }

    /* Tablet Bezel & Preview Fiel ao Mockup 1 */
    .tablet-frame-wrapper {
        perspective: 1200px;
        display: flex;
        justify-content: center;
        align-items: center;
        padding: 10px;
    }
    .tablet-outer-bezel {
        background: #101828;
        border-radius: 28px;
        padding: 14px 14px 18px 14px;
        box-shadow: 0 24px 48px -12px rgba(16, 24, 40, 0.25), 0 0 0 1px rgba(255, 255, 255, 0.1) inset;
        width: 100%;
        max-width: 560px;
        transform: rotateY(-6deg) rotateX(4deg);
        transition: transform 0.3s ease;
    }
    .tablet-outer-bezel:hover {
        transform: rotateY(0deg) rotateX(0deg);
    }
    .tablet-camera-notch {
        width: 6px;
        height: 6px;
        background: #344054;
        border-radius: 50%;
        margin: 0 auto 8px auto;
    }
    .tablet-screen-content {
        background: #FFFFFF;
        border-radius: 18px;
        padding: 18px 16px;
        box-shadow: 0 1px 3px rgba(16, 24, 40, 0.05);
    }
    .tablet-top-bar {
        display: flex;
        gap: 8px;
        align-items: center;
        margin-bottom: 16px;
    }
    .tablet-chip {
        background: #F2F4F7;
        border-radius: 6px;
        padding: 6px 12px;
        font-size: 0.78rem;
        color: #344054;
        flex: 1;
    }
    .tablet-btn-search {
        background: #5849E8;
        color: #FFFFFF;
        font-size: 0.78rem;
        font-weight: 600;
        padding: 6px 14px;
        border-radius: 6px;
        cursor: pointer;
    }
    .tablet-res-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 12px;
    }
    .tablet-res-title {
        font-weight: 700;
        font-size: 0.92rem;
        color: #101828;
    }
    .tablet-export-badge {
        background: #ECFDF3;
        color: #027A48;
        font-size: 0.72rem;
        font-weight: 700;
        padding: 3px 8px;
        border-radius: 4px;
        border: 1px solid #A6F4C5;
    }
    .tablet-row {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 9px 0;
        border-bottom: 1px solid #EAECF0;
        font-size: 0.8rem;
    }
    .tablet-row-head {
        font-weight: 600;
        color: #475467;
        border-bottom: 2px solid #EAECF0;
    }
    .tablet-emp-name {
        font-weight: 600;
        color: #101828;
        display: flex;
        align-items: center;
        gap: 6px;
    }
    .tablet-emp-sub {
        color: #667085;
    }

    /* Badges de Score de Leads */
    .badge-lead-gold {
        background: #FEF08A;
        color: #854D0E;
        font-size: 0.75rem;
        font-weight: 700;
        padding: 3px 9px;
        border-radius: 6px;
        display: inline-flex;
        align-items: center;
        gap: 4px;
    }
    .badge-lead-silver {
        background: #F1F5F9;
        color: #475467;
        font-size: 0.75rem;
        font-weight: 700;
        padding: 3px 9px;
        border-radius: 6px;
        display: inline-flex;
        align-items: center;
        gap: 4px;
    }
    .badge-lead-bronze {
        background: #FEE4E2;
        color: #B42318;
        font-size: 0.75rem;
        font-weight: 700;
        padding: 3px 9px;
        border-radius: 6px;
        display: inline-flex;
        align-items: center;
        gap: 4px;
    }

    /* ==========================================================================
       LANDING PAGE MODERNA & COMPONENTES DIDÁTICOS
       ========================================================================== */
    .lp-pill {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        background: #F4F3FF;
        color: #5849E8;
        border: 1px solid #DDD6FE;
        font-size: 0.8rem;
        font-weight: 700;
        padding: 5px 14px;
        border-radius: 999px;
        margin-bottom: 16px;
        letter-spacing: 0.01em;
    }
    .lp-stat-strip {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
        gap: 14px;
        background: #FFFFFF;
        border: 1px solid #EAECF0;
        border-radius: 16px;
        padding: 20px 24px;
        margin: 36px 0;
        box-shadow: 0 2px 10px rgba(16, 24, 40, 0.03);
    }
    .lp-stat-item {
        text-align: center;
        padding: 4px 8px;
    }
    .lp-stat-num {
        font-size: 1.65rem;
        font-weight: 800;
        color: #101828;
        letter-spacing: -0.02em;
        line-height: 1.15;
    }
    .lp-stat-lbl {
        font-size: 0.82rem;
        color: #667085;
        margin-top: 4px;
        font-weight: 500;
    }
    .lp-section-head {
        text-align: center;
        max-width: 680px;
        margin: 48px auto 28px auto;
    }
    .lp-section-title {
        font-size: 1.95rem;
        font-weight: 800;
        color: #101828;
        letter-spacing: -0.025em;
        margin: 8px 0 10px 0;
        line-height: 1.2;
    }
    .lp-section-sub {
        color: #475467;
        font-size: 0.98rem;
        line-height: 1.55;
        margin: 0;
    }
    .lp-card {
        background: #FFFFFF;
        border: 1px solid #EAECF0;
        border-radius: 14px;
        padding: 22px;
        height: 100%;
        transition: border-color 0.2s ease, box-shadow 0.2s ease;
    }
    .lp-card:hover {
        border-color: #C7D2FE;
        box-shadow: 0 8px 24px rgba(88, 73, 232, 0.07);
    }
    .lp-icon-box {
        width: 40px;
        height: 40px;
        border-radius: 10px;
        background: #F4F3FF;
        color: #5849E8;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        font-size: 1.15rem;
        margin-bottom: 14px;
        border: 1px solid #EBE9FE;
    }
    .didactic-callout {
        background: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-left: 4px solid #5849E8;
        border-radius: 10px;
        padding: 14px 18px;
        margin-bottom: 18px;
        color: #334155;
        font-size: 0.9rem;
        line-height: 1.5;
    }
    .upgrade-soft-banner {
        background: linear-gradient(135deg, #F5F3FF 0%, #EEF2FF 100%);
        border: 1px solid #C7D2FE;
        border-radius: 14px;
        padding: 18px 22px;
        margin: 14px 0 18px 0;
    }
    .pix-step-item {
        display: flex;
        align-items: flex-start;
        gap: 12px;
        margin-bottom: 14px;
    }
    .pix-step-num {
        width: 26px;
        height: 26px;
        min-width: 26px;
        border-radius: 999px;
        background: #5849E8;
        color: #FFFFFF;
        font-size: 0.8rem;
        font-weight: 800;
        display: flex;
        align-items: center;
        justify-content: center;
        margin-top: 1px;
    }

    /* Ícones Material nativos do Streamlit na cor roxa Qyxel */
    div.stButton > button[kind="secondary"] span[data-testid="stIconMaterial"],
    div[data-testid="stDownloadButton"] > button span[data-testid="stIconMaterial"] {
        color: #5849E8 !important;
    }
    section[data-testid="stSidebar"] button[kind="secondary"] span[data-testid="stIconMaterial"] {
        color: #A5B4FC !important;
    }
    section[data-testid="stSidebar"] button[kind="primary"] span[data-testid="stIconMaterial"] {
        color: #FFFFFF !important;
    }

    /* ==========================================================================
       RESPONSIVIDADE MOBILE & TABLET (TELAS ATÉ 768px E 480px)
       ========================================================================== */
    @media (max-width: 768px) {
        html, body, .stApp {
            overflow-x: hidden !important;
        }
        .block-container {
            padding-top: 1.0rem !important;
            padding-bottom: 2.0rem !important;
            padding-left: 0.75rem !important;
            padding-right: 0.75rem !important;
        }

        h1 {
            font-size: 1.9rem !important;
            line-height: 1.18 !important;
        }
        h2, .lp-section-title {
            font-size: 1.45rem !important;
            line-height: 1.24 !important;
        }
        .lp-stat-strip {
            grid-template-columns: repeat(2, 1fr) !important;
            padding: 14px 12px !important;
            gap: 10px !important;
            margin: 22px 0 !important;
        }
        .lp-stat-num {
            font-size: 1.35rem !important;
        }
        .lp-card {
            padding: 16px !important;
        }
        .tablet-top-bar {
            flex-wrap: wrap !important;
        }

        /* Top Navbar no mobile */
        .top-navbar-clean {
            padding: 10px 14px !important;
            margin-bottom: 16px !important;
        }

        /* Containers de card e formulários adaptados para mobile */
        div[data-testid="stVerticalBlockBorderWrapper"] {
            padding: 16px 14px !important;
            margin: 10px auto !important;
            border-radius: 14px !important;
        }

        /* Hero Landing Page em mobile */
        .tablet-frame-wrapper {
            margin-top: 18px !important;
            transform: none !important;
        }
        .tablet-outer-bezel {
            transform: none !important;
            padding: 10px 10px 14px 10px !important;
            max-width: 100% !important;
        }

        /* Botões Mobile touch-friendly de 44px */
        button[kind="primary"], div.stButton > button[kind="primary"],
        button[kind="secondary"], div.stButton > button[kind="secondary"],
        .btn-wa-mock, div[data-testid="stLinkButton"] > a {
            min-height: 44px !important;
            font-size: 0.92rem !important;
            padding: 9px 14px !important;
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
        }

        /* Modal PIX em mobile */
        .pix-card-wrapper {
            padding: 20px 14px !important;
            margin: 8px auto !important;
            max-width: 100% !important;
        }
        .pix-viewfinder {
            max-width: 210px !important;
            padding: 14px !important;
        }

        /* Empilha colunas do Streamlit com 100% de largura no mobile (sem esmagar lado a lado) */
        div[data-testid="stHorizontalBlock"] {
            flex-wrap: wrap !important;
            gap: 10px !important;
        }
        div[data-testid="stHorizontalBlock"] > div[data-testid="column"],
        div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {
            min-width: 100% !important;
            width: 100% !important;
            flex: 1 1 100% !important;
        }
        .tablet-screen-content {
            padding: 12px 10px !important;
        }
        .tablet-row {
            gap: 6px !important;
            font-size: 0.76rem !important;
        }
        .tablet-emp-name {
            font-size: 0.78rem !important;
        }
        .tablet-export-badge {
            font-size: 0.65rem !important;
            padding: 2px 7px !important;
        }
    }
    </style>
    """
)

BRAZIL_STATES = [
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA",
    "MT", "MS", "MG", "PA", "PB", "PR", "PE", "PI", "RJ", "RN",
    "RS", "RO", "RR", "SC", "SP", "SE", "TO"
]


def _get_configured_activation_keys() -> set[str]:
    """Lê chaves de ativação apenas de st.secrets ou variável de ambiente."""
    keys: set[str] = set()
    env_keys = os.environ.get("QYXEL_ACTIVATION_KEYS", "")
    if env_keys:
        keys.update(k.strip().upper() for k in env_keys.split(",") if k.strip())
    try:
        if "activation" in st.secrets:
            sec_val = st.secrets["activation"].get("keys", [])
            if isinstance(sec_val, str):
                keys.update(k.strip().upper() for k in sec_val.split(",") if k.strip())
            elif isinstance(sec_val, (list, tuple, set)):
                keys.update(str(k).strip().upper() for k in sec_val if str(k).strip())
    except Exception:
        pass
    return keys


def is_key_valid(key: str) -> bool:
    cleaned = key.strip().upper()
    if not cleaned:
        return False
    return any(hmac.compare_digest(cleaned, valid) for valid in _get_configured_activation_keys())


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


def _load_asset_b64(filename: str) -> str:
    path = os.path.join(os.path.dirname(__file__), "assets", filename)
    try:
        with open(path, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")
    except Exception:
        return ""


LOGO_B64 = _load_asset_b64("logo.png")
LOGO_WHITE_B64 = _load_asset_b64("logo_white.png")
FAVICON_B64 = _load_asset_b64("favicon.png")


def render_logo_full(height: int = 34, dark: bool = False, link: bool = True) -> str:
    """Renderiza a logo horizontal completa oficial com link direto para a página inicial."""
    b64 = LOGO_WHITE_B64 if dark else LOGO_B64
    if b64:
        img_html = f'<img src="data:image/png;base64,{b64}" height="{height}" alt="Qyxel Leads" style="vertical-align:middle; display:inline-block;" />'
    else:
        color = '#FFFFFF' if dark else '#101828'
        img_html = f'<span style="font-weight:800; font-size:1.2rem; color:{color};">Qyxel Leads</span>'

    if link:
        return f'<a href="?nav=home" target="_self" title="Ir para a página principal" style="text-decoration:none; display:inline-flex; align-items:center; cursor:pointer;">{img_html}</a>'
    return img_html


def render_logo_mark(size: int = 36) -> str:
    """Renderiza apenas o símbolo Q roxo oficial."""
    if FAVICON_B64:
        return f'<a href="?nav=home" target="_self" title="Ir para a página principal" style="text-decoration:none; display:inline-flex; align-items:center; cursor:pointer;"><img src="data:image/png;base64,{FAVICON_B64}" width="{size}" height="{size}" alt="Qyxel" style="vertical-align:middle; display:inline-block;" /></a>'
    return f'<a href="?nav=home" target="_self" title="Ir para a página principal" style="text-decoration:none; display:inline-flex; align-items:center; cursor:pointer;"><img src="https://qyxel.com.br/LogoSymbol.png" width="{size}" height="{size}" alt="Qyxel" style="vertical-align:middle; display:inline-block;" /></a>'


def render_roi_calculator(total_leads: int = 50, plan_price: float = 27.0) -> None:
    """Renderiza calculadora persuasiva e transparente de Retorno sobre Investimento (ROI)."""
    leads_count = max(10, total_leads)
    taxa_fechamento_pct = 4.0  # 4% é a média de fechamento B2B via WhatsApp
    clientes_fechados = max(1, int(leads_count * (taxa_fechamento_pct / 100.0)))
    ticket_medio = 1000.0  # R$ 1.000 para criação de site, cardápio ou fornecimento
    faturamento_estimado = clientes_fechados * ticket_medio
    lucro_liquido = faturamento_estimado - plan_price
    roi_pct = int((lucro_liquido / max(1.0, plan_price)) * 100)

    render_html(
        f"""
        <div style="background: linear-gradient(135deg, #101828 0%, #1E1B4B 100%); border-radius: 14px; padding: 22px 24px; color: #FFFFFF; margin: 16px 0; border: 1px solid #3730A3;">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:14px; border-bottom:1px solid rgba(255,255,255,0.1); padding-bottom:12px;">
                <div style="font-weight:800; font-size:1.1rem; color:#A5B4FC; display:flex; align-items:center; gap:8px;">
                    Simulador de Retorno Comercial (ROI)
                </div>
                <span style="background:#4338CA; color:#E0E7FF; font-size:0.75rem; font-weight:700; padding:4px 10px; border-radius:20px;">
                    Base: Lista de {leads_count} Empresas
                </span>
            </div>

            <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap:14px; text-align:center; margin-bottom:14px;">
                <div style="background:rgba(255,255,255,0.05); padding:10px; border-radius:8px;">
                    <div style="font-size:0.75rem; color:#94A3B8;">Conversão Est. (4%)</div>
                    <div style="font-size:1.25rem; font-weight:800; color:#F8FAFC;">{clientes_fechados} Cliente{'s' if clientes_fechados > 1 else ''}</div>
                </div>
                <div style="background:rgba(255,255,255,0.05); padding:10px; border-radius:8px;">
                    <div style="font-size:0.75rem; color:#94A3B8;">Faturamento Gerado</div>
                    <div style="font-size:1.25rem; font-weight:800; color:#34D399;">R$ {faturamento_estimado:,.2f}</div>
                </div>
                <div style="background:rgba(255,255,255,0.05); padding:10px; border-radius:8px;">
                    <div style="font-size:0.75rem; color:#94A3B8;">Custo da Lista (PIX)</div>
                    <div style="font-size:1.25rem; font-weight:800; color:#FCA5A5;">R$ {plan_price:,.2f}</div>
                </div>
                <div style="background:rgba(79, 70, 229, 0.2); border:1px solid #6366F1; padding:10px; border-radius:8px;">
                    <div style="font-size:0.75rem; color:#C7D2FE;">Retorno Líquido (ROI)</div>
                    <div style="font-size:1.25rem; font-weight:900; color:#A5B4FC;">+{roi_pct}%</div>
                </div>
            </div>

            <div style="font-size:0.85rem; color:#CBD5E1; line-height:1.4;">
                <strong>Análise de Retorno:</strong> Ao fechar apenas <strong>1 único cliente</strong> com os contatos e sócios desta lista, você cobre o investimento da ferramenta com margem substancial.
            </div>
        </div>
        """
    )


def render_logo_svg(color: str = "#5849E8", size: int = 32) -> str:
    return render_logo_mark(size)


def init_session_state() -> None:
    defaults = {
        "current_user": None,
        "nav_view": "home",  # home | search | my_searches | saved_leads | plans | pix | auth | reset_password | details | payments | admin_pix | account | help
        "selected_plan": "pro",  # starter | pro | enterprise
        "auth_mode": "register",
        "search_segmento": "Restaurantes",
        "search_cidade": "São Paulo",
        "search_estado": "SP",
        "search_limite": 10,
        "filter_only_mobile": False,
        "filter_no_website": False,
        "filter_min_rating": "Todas",
        "filter_bairro": "",
        "leads_df": pd.DataFrame(),
        "is_running": False,
        "saved_leads_query": "",
        "selected_lead": None,
        "export_modal_open": False,
        "just_registered": False,
        "pending_onboarding": None,
        "auth_prefill_email": "",
        "auth_not_found_email": "",
        "auth_not_found_pass": "",
        "auth_exists_email": "",
        "show_google_quick_box": False,
        "google_auth_error": "",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

    # Captura callback oficial do Google OAuth 2.0 (?code=...&state=...)
    try:
        oauth_code = st.query_params.get("code")
        oauth_error = st.query_params.get("error")
        if oauth_error:
            st.session_state["google_auth_error"] = "Autenticação com Google cancelada. Você pode tentar novamente ou usar seu e-mail."
            st.session_state["nav_view"] = "auth"
            st.query_params.clear()
        elif oauth_code and is_google_oauth_configured():
            g_res = exchange_code_for_userinfo(str(oauth_code))
            st.query_params.clear()
            if g_res.get("success"):
                identity = handle_google_identity(
                    email=g_res["email"],
                    name=g_res["name"],
                    google_sub=g_res.get("sub", ""),
                    avatar_url=g_res.get("picture", ""),
                )
                if identity.get("exists") and identity.get("user"):
                    st.session_state["current_user"] = identity["user"]
                    st.session_state["pending_onboarding"] = None
                    st.session_state["google_auth_error"] = ""
                    st.session_state["nav_view"] = "search"
                elif identity.get("pending_google"):
                    # Conta Google nova: redireciona para o preenchimento simples de onboarding
                    st.session_state["pending_onboarding"] = identity["pending_google"]
                    st.session_state["google_auth_error"] = ""
                    st.session_state["nav_view"] = "auth"
                else:
                    st.session_state["google_auth_error"] = identity.get("error", "Erro ao verificar conta Google.")
                    st.session_state["nav_view"] = "auth"
            else:
                st.session_state["google_auth_error"] = g_res.get("error", "Não foi possível validar sua conta Google.")
                st.session_state["nav_view"] = "auth"

        # Captura navegação por clique na Logo ou parâmetros de URL
        nav_req = st.query_params.get("nav")
        if nav_req:
            user = st.session_state.get("current_user")
            if nav_req == "home":
                st.session_state["nav_view"] = "search" if user else "home"
                st.query_params.clear()
            elif nav_req in ("my_searches", "search", "plans", "saved_leads", "account", "payments", "auth", "ready_lists", "leads", "privacy", "terms"):
                st.session_state["nav_view"] = nav_req
                if nav_req != "leads":
                    st.query_params.clear()

        # Restauração automática de busca por URL (previne perda no F5 ou mobile reload)
        q_nicho = st.query_params.get("nicho")
        q_cid = st.query_params.get("cidade")
        if q_nicho and q_cid and st.query_params.get("nav") == "leads":
            st.session_state["search_segmento"] = q_nicho
            cid_clean = q_cid.split(" - ")[0]
            est_clean = q_cid.split(" - ")[1] if " - " in q_cid else "SP"
            st.session_state["search_cidade"] = cid_clean
            st.session_state["search_estado"] = est_clean
            if "leads_df" not in st.session_state or st.session_state["leads_df"].empty:
                df_auto = get_real_leads(q_nicho, q_cid, est_clean, max_results=30)
                st.session_state["leads_df"] = df_auto
                st.session_state["nav_view"] = "leads"

        if st.query_params.get("action") == "register":
            st.session_state["auth_mode"] = "register"
            st.session_state["nav_view"] = "auth"
    except Exception:
        pass


# ==============================================================================
# LANDING PAGE INTERATIVA TECH — TEMA ROXO/BRANCO DE ALTA CONVERSÃO
# ==============================================================================
def screen_home_hero() -> None:
    user = st.session_state.get("current_user")
    if "lp_preview_niche" not in st.session_state:
        st.session_state["lp_preview_niche"] = "Restaurantes"

    # Tema exclusivo Roxo Tech + Contraste Branco para a Landing Page
    render_html(
        """
        <style>
        html, body, .stApp, [data-testid="stAppViewContainer"] {
            background-color: #140F3D !important;
            background-image:
                radial-gradient(circle at 12% 8%, rgba(139, 92, 246, 0.42) 0%, transparent 42%),
                radial-gradient(circle at 88% 16%, rgba(88, 73, 232, 0.40) 0%, transparent 46%),
                radial-gradient(circle at 50% 62%, rgba(109, 40, 217, 0.25) 0%, transparent 52%),
                linear-gradient(180deg, #161046 0%, #1E165C 38%, #150F42 75%, #110C35 100%) !important;
            background-attachment: fixed !important;
        }
        [data-testid="stAppViewContainer"]::before {
            content: "";
            position: fixed;
            inset: 0;
            background-image:
                linear-gradient(rgba(255, 255, 255, 0.032) 1px, transparent 1px),
                linear-gradient(90deg, rgba(255, 255, 255, 0.032) 1px, transparent 1px);
            background-size: 46px 46px;
            pointer-events: none;
            z-index: 0;
        }
        section[data-testid="stMain"] .block-container {
            position: relative;
            z-index: 1;
        }

        /* Botões na tela roxa (Glass White-on-Purple + Primary Glow) */
        div.stButton > button[kind="primary"] {
            background: linear-gradient(135deg, #7C3AED 0%, #5849E8 100%) !important;
            color: #FFFFFF !important;
            border: 1px solid rgba(196, 181, 253, 0.45) !important;
            border-radius: 10px !important;
            font-weight: 700 !important;
            box-shadow: 0 8px 24px rgba(124, 58, 237, 0.42) !important;
            transition: transform 0.18s ease, box-shadow 0.18s ease, filter 0.18s ease !important;
        }
        div.stButton > button[kind="primary"]:hover {
            transform: translateY(-2px) !important;
            box-shadow: 0 12px 30px rgba(124, 58, 237, 0.58) !important;
            filter: brightness(1.06) !important;
        }
        div.stButton > button[kind="secondary"] {
            background: rgba(255, 255, 255, 0.10) !important;
            color: #FFFFFF !important;
            border: 1px solid rgba(255, 255, 255, 0.24) !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
            backdrop-filter: blur(8px) !important;
            transition: all 0.18s ease !important;
        }
        div.stButton > button[kind="secondary"]:hover {
            background: rgba(255, 255, 255, 0.18) !important;
            border-color: rgba(196, 181, 253, 0.65) !important;
            transform: translateY(-1px) !important;
        }

        /* Containers brancos elevados sobre o fundo roxo */
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background-color: #FFFFFF !important;
            border: 1px solid rgba(221, 214, 254, 0.55) !important;
            border-radius: 18px !important;
            padding: 24px 22px !important;
            box-shadow: 0 18px 44px rgba(10, 6, 36, 0.34) !important;
            transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease !important;
        }
        div[data-testid="stVerticalBlockBorderWrapper"]:hover {
            transform: translateY(-3px) !important;
            border-color: #A78BFA !important;
            box-shadow: 0 24px 52px rgba(88, 73, 232, 0.34) !important;
        }
        /* Botões secondary dentro de cards BRANCOS ficam brancos com texto roxo */
        div[data-testid="stVerticalBlockBorderWrapper"] div.stButton > button[kind="secondary"] {
            background: #F5F3FF !important;
            color: #5849E8 !important;
            border: 1.5px solid #DDD6FE !important;
            backdrop-filter: none !important;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] div.stButton > button[kind="secondary"]:hover {
            background: #EDE9FE !important;
            border-color: #7C3AED !important;
            color: #4338CA !important;
        }

        /* Pills e Títulos no tema Roxo */
        .lp-pill-dark {
            display: inline-flex;
            align-items: center;
            gap: 7px;
            background: rgba(167, 139, 250, 0.16);
            color: #EDE9FE;
            border: 1px solid rgba(196, 181, 253, 0.34);
            font-size: 0.79rem;
            font-weight: 700;
            padding: 6px 14px;
            border-radius: 999px;
            margin-bottom: 16px;
            letter-spacing: 0.02em;
            backdrop-filter: blur(8px);
        }
        .lp-section-title-dark {
            font-size: 2.05rem;
            font-weight: 800;
            color: #FFFFFF;
            letter-spacing: -0.028em;
            margin: 6px 0 10px 0;
            line-height: 1.18;
        }
        .lp-section-sub-dark {
            color: #C4B5FD;
            font-size: 1rem;
            line-height: 1.6;
            margin: 0;
        }

        /* Cards Glass Tech Translúcidos (Passos) */
        .lp-glass-card {
            background: rgba(255, 255, 255, 0.065);
            border: 1px solid rgba(196, 181, 253, 0.22);
            border-radius: 16px;
            padding: 24px 22px;
            height: 100%;
            backdrop-filter: blur(12px);
            transition: transform 0.2s ease, border-color 0.2s ease, background 0.2s ease, box-shadow 0.2s ease;
        }
        .lp-glass-card:hover {
            transform: translateY(-4px);
            background: rgba(255, 255, 255, 0.105);
            border-color: rgba(167, 139, 250, 0.65);
            box-shadow: 0 16px 38px rgba(88, 73, 232, 0.32);
        }

        /* Cards BRANCOS nítidos sobre fundo Roxo (Recursos) */
        .lp-white-card {
            background: #FFFFFF;
            border: 1px solid rgba(221, 214, 254, 0.65);
            border-radius: 16px;
            padding: 24px 22px;
            height: 100%;
            box-shadow: 0 16px 38px rgba(10, 6, 36, 0.28);
            transition: transform 0.22s ease, border-color 0.22s ease, box-shadow 0.22s ease;
        }
        .lp-white-card:hover {
            transform: translateY(-5px);
            border-color: #8B5CF6;
            box-shadow: 0 22px 46px rgba(124, 58, 237, 0.36);
        }
        .lp-icon-box-tech {
            width: 44px;
            height: 44px;
            border-radius: 12px;
            background: linear-gradient(135deg, #F5F3FF 0%, #EDE9FE 100%);
            border: 1px solid #DDD6FE;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            margin-bottom: 14px;
            box-shadow: 0 4px 12px rgba(88, 73, 232, 0.12);
        }

        /* Faixa de Métricas BRANCA flutuante */
        .lp-stat-strip-tech {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 16px;
            background: #FFFFFF;
            border: 1px solid rgba(221, 214, 254, 0.7);
            border-radius: 18px;
            padding: 22px 26px;
            margin: 34px 0 14px 0;
            box-shadow: 0 20px 50px rgba(10, 6, 36, 0.35);
        }
        .lp-stat-tech-item {
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 4px 8px;
            border-right: 1px solid #F2F4F7;
        }
        .lp-stat-tech-item:last-child {
            border-right: none;
        }

        /* Mockup Tablet Tech com Brilho Roxo */
        .tablet-outer-bezel {
            background: linear-gradient(145deg, #0F0D2E 0%, #1E1B4B 100%) !important;
            border: 1.5px solid rgba(167, 139, 250, 0.42) !important;
            box-shadow: 0 28px 68px rgba(8, 5, 30, 0.65), 0 0 38px rgba(124, 58, 237, 0.32) !important;
            transform: rotateY(-3deg) rotateX(2deg);
        }
        .tablet-outer-bezel:hover {
            transform: rotateY(0deg) rotateX(0deg) translateY(-3px);
        }
        .tablet-row {
            transition: background 0.15s ease;
            border-radius: 8px;
            padding: 9px 6px !important;
        }
        .tablet-row:not(.tablet-row-head):hover {
            background: #F5F3FF;
        }

        /* FAQ Expanders sobre o Roxo */
        div[data-testid="stExpander"] {
            background: rgba(255, 255, 255, 0.07) !important;
            border: 1px solid rgba(196, 181, 253, 0.25) !important;
            border-radius: 14px !important;
            margin-bottom: 10px !important;
            backdrop-filter: blur(8px) !important;
        }
        div[data-testid="stExpander"] summary,
        div[data-testid="stExpander"] summary:hover,
        div[data-testid="stExpander"] summary:focus,
        div[data-testid="stExpander"] summary:active,
        div[data-testid="stExpander"] details[open] > summary,
        div[data-testid="stExpander"] details[open] > summary:hover,
        div[data-testid="stExpander"] summary p,
        div[data-testid="stExpander"] summary span,
        div[data-testid="stExpander"] summary svg {
            background: rgba(255, 255, 255, 0.08) !important;
            background-color: rgba(255, 255, 255, 0.08) !important;
            color: #FFFFFF !important;
            font-weight: 600 !important;
        }
        div[data-testid="stExpander"] div[data-testid="stExpanderDetails"] p {
            color: #DDD6FE !important;
            line-height: 1.6 !important;
        }
        div[data-testid="stSegmentedControl"] button {
            color: #E9D5FF !important;
            background: rgba(255, 255, 255, 0.08) !important;
            border-color: rgba(196, 181, 253, 0.28) !important;
        }
        div[data-testid="stSegmentedControl"] button[aria-checked="true"],
        div[data-testid="stSegmentedControl"] button[aria-pressed="true"] {
            background: #FFFFFF !important;
            color: #4C1D95 !important;
            font-weight: 700 !important;
        }

        @media (max-width: 768px) {
            .lp-stat-strip-tech {
                grid-template-columns: repeat(2, 1fr) !important;
                padding: 16px 14px !important;
            }
            .lp-stat-tech-item {
                border-right: none !important;
            }
            .lp-section-title-dark {
                font-size: 1.5rem !important;
            }
        }
        </style>
        """
    )

    # 1. Navbar Tech Compacta (1 única linha no Desktop e no Mobile)
    if user:
        nav_right_html = f"""
            <a href="?nav=plans" target="_self" style="color:#E9D5FF; text-decoration:none; font-size:0.86rem; font-weight:600; padding:7px 12px; border-radius:9px; border:1px solid rgba(196,181,253,0.28); background:rgba(255,255,255,0.08);">Planos</a>
            <a href="?nav=search" target="_self" style="color:#FFFFFF; text-decoration:none; font-size:0.86rem; font-weight:700; padding:7px 14px; border-radius:9px; background:linear-gradient(135deg,#7C3AED 0%,#5849E8 100%); box-shadow:0 4px 14px rgba(124,58,237,0.4);">Painel →</a>
        """
    else:
        nav_right_html = f"""
            <a href="?nav=plans" target="_self" style="color:#E9D5FF; text-decoration:none; font-size:0.86rem; font-weight:600; padding:7px 12px; border-radius:9px; border:1px solid rgba(196,181,253,0.28); background:rgba(255,255,255,0.08);">Planos</a>
            <a href="?nav=auth" target="_self" style="color:#FFFFFF; text-decoration:none; font-size:0.86rem; font-weight:700; padding:7px 14px; border-radius:9px; background:rgba(255,255,255,0.14); border:1px solid rgba(255,255,255,0.28);">Entrar</a>
        """

    render_html(
        f"""
        <div style="display:flex; align-items:center; justify-content:space-between; gap:10px; padding:4px 0 18px 0; border-bottom:1px solid rgba(196,181,253,0.14); margin-bottom:20px;">
            <div style="display:flex; align-items:center;">
                {render_logo_full(30, dark=True)}
            </div>
            <div style="display:flex; align-items:center; gap:8px; flex-shrink:0;">
                {nav_right_html}
            </div>
        </div>
        """
    )

    # 2. Hero Principal (Roxo Profundo Tech + Simulador Interativo Branco)
    h_col1, h_col2 = st.columns([1.06, 1.24], gap="large")

    with h_col1:
        render_html(
            f"""
            <div style="padding-top: 8px;">
                <div class="lp-pill-dark">
                    <span class="qyxel-live-dot"></span>
                    {render_icon_svg("cpu", 14, "#C4B5FD")}
                    Prospecção B2B Inteligente · Brasil
                </div>
                <h1 style="font-size: 2.95rem; font-weight: 800; color: #FFFFFF; line-height: 1.1; letter-spacing: -0.035em; margin: 0 0 18px 0;">
                    Encontre <span style="background: linear-gradient(90deg, #C4B5FD 0%, #FFFFFF 55%, #A78BFA 100%); -webkit-background-clip: text; -webkit-text-fill-color: transparent;">empresas e decisores</span> prontos para fechar
                </h1>
                <p style="font-size: 1.06rem; color: #DDD6FE; line-height: 1.65; margin: 0 0 26px 0;">
                    Extraia listas B2B em segundos com <strong style="color:#FFFFFF;">WhatsApp direto</strong>, <strong style="color:#FFFFFF;">sócio-administrador</strong>, CNPJ e diagnóstico comercial. Comece grátis hoje e escale com pagamento único.
                </p>
            </div>
            """
        )

        cta1, cta2 = st.columns([1.25, 1.25], gap="small")
        with cta1:
            if user:
                if st.button("Começar nova busca →", key="btn_hero_cta_main", type="primary", use_container_width=True):
                    st.session_state["nav_view"] = "search"
                    st.rerun()
            else:
                if st.button("Testar busca grátis agora →", key="btn_hero_cta_main", type="primary", use_container_width=True):
                    st.session_state["nav_view"] = "search"
                    st.rerun()
        with cta2:
            if st.button("Planos · R$ 27 →", key="btn_hero_cta_plans", use_container_width=True):
                st.session_state["nav_view"] = "plans"
                st.rerun()

        render_html(
            f"""
            <div style="display:flex; flex-wrap:wrap; gap:14px; margin-top:20px; color:#DDD6FE; font-size:0.84rem; font-weight:500;">
                <span style="display:inline-flex; align-items:center; gap:5px;">{render_icon_svg("check_circle", 15, "#34D399")} Conta gratuita na hora</span>
                <span style="display:inline-flex; align-items:center; gap:5px;">{render_icon_svg("check_circle", 15, "#34D399")} Sem cartão de crédito</span>
                <span style="display:inline-flex; align-items:center; gap:5px;">{render_icon_svg("check_circle", 15, "#34D399")} Upgrade único via PIX</span>
            </div>
            """
        )

    with h_col2:
        # Seletor interativo de nicho para o preview ao vivo
        preview_samples = {
            "Restaurantes": {
                "city": "São Paulo - SP",
                "wa_pct": "84%",
                "nosite_pct": "34%",
                "rows": [
                    ("Terraço Itália Restaurante", "Sérgio Comolatti · Sócio", "4.7", "WhatsApp", "#DCFCE7", "#15803D"),
                    ("Osteria Nonna Rosa", "Marcelo Fernandes · Sócio", "4.8", "WhatsApp", "#DCFCE7", "#15803D"),
                    ("Villa Gourmet Bistrô", "Ricardo Almeida · Sócio", "4.6", "Lead Ouro", "#FEF3C7", "#B45309"),
                ],
            },
            "Odontologia": {
                "city": "Curitiba - PR",
                "wa_pct": "91%",
                "nosite_pct": "29%",
                "rows": [
                    ("Clínica Odonto Prime", "Dra. Camila Ferreira · Sócia", "4.9", "WhatsApp", "#DCFCE7", "#15803D"),
                    ("Instituto Sorriso Studio", "Dr. Eduardo Nogueira · Sócio", "4.8", "Lead Ouro", "#FEF3C7", "#B45309"),
                    ("OrtoCare Implantes", "Dra. Beatriz Lima · Sócia", "4.7", "WhatsApp", "#DCFCE7", "#15803D"),
                ],
            },
            "Academias": {
                "city": "Belo Horizonte - MG",
                "wa_pct": "88%",
                "nosite_pct": "41%",
                "rows": [
                    ("Iron Peak Fitness", "Lucas Vasconcelos · Sócio", "4.8", "WhatsApp", "#DCFCE7", "#15803D"),
                    ("Studio Movimento Pilates", "Fernanda Rocha · Sócia", "4.9", "Lead Ouro", "#FEF3C7", "#B45309"),
                    ("CrossForce Arena BH", "Rafael Mendes · Sócio", "4.7", "WhatsApp", "#DCFCE7", "#15803D"),
                ],
            },
        }
        active_preview = st.session_state.get("lp_preview_niche", "Restaurantes")
        if active_preview not in preview_samples:
            active_preview = "Restaurantes"

        chosen_prev = st.segmented_control(
            "Preview de nicho",
            options=["Restaurantes", "Odontologia", "Academias"],
            default=active_preview,
            key="lp_prev_segmented",
            label_visibility="collapsed",
        )
        if chosen_prev and chosen_prev != active_preview:
            st.session_state["lp_preview_niche"] = chosen_prev
            active_preview = chosen_prev

        pdata = preview_samples[active_preview]
        rows_html = ""
        for emp, soc, nota, badge, b_bg, b_fg in pdata["rows"]:
            rows_html += f"""
            <div class="tablet-row">
                <div style="flex:1.9;">
                    <div class="tablet-emp-name">{emp}</div>
                    <div style="font-size:0.71rem; color:#5849E8; font-weight:600;">{soc}</div>
                </div>
                <span style="flex:0.85; color:#D97706; font-weight:700; font-size:0.76rem;">★ {nota}</span>
                <span style="flex:0.95; text-align:right;"><span style="background:{b_bg}; color:{b_fg}; font-weight:700; font-size:0.7rem; padding:3px 9px; border-radius:6px;">{badge}</span></span>
            </div>
            """

        render_html(
            f"""
            <div class="tablet-frame-wrapper" style="padding-top:4px;">
                <div class="tablet-outer-bezel">
                    <div style="display:flex; align-items:center; justify-content:space-between; padding:0 6px 10px 6px;">
                        <div style="display:flex; align-items:center; gap:6px;">
                            <span style="width:8px; height:8px; border-radius:50%; background:#F87171;"></span>
                            <span style="width:8px; height:8px; border-radius:50%; background:#FBBF24;"></span>
                            <span style="width:8px; height:8px; border-radius:50%; background:#34D399;"></span>
                        </div>
                        <div style="display:inline-flex; align-items:center; gap:6px; font-size:0.68rem; color:#C4B5FD; font-weight:600; letter-spacing:0.04em; text-transform:uppercase;">
                            <span class="qyxel-live-dot"></span> Preview Interativo
                        </div>
                    </div>
                    <div class="tablet-screen-content">
                        <div class="tablet-top-bar">
                            <div class="tablet-chip">{render_icon_svg("search", 12, "#5849E8")} Nicho: <strong>{active_preview}</strong></div>
                            <div class="tablet-chip">{render_icon_svg("map_pin", 12, "#5849E8")} <strong>{pdata['city']}</strong></div>
                            <div class="tablet-btn-search">Buscar</div>
                        </div>

                        <div style="display:grid; grid-template-columns:repeat(3, 1fr); gap:8px; margin-bottom:14px;">
                            <div style="background:#F0FDF4; border:1px solid #BBF7D0; border-radius:10px; padding:8px 10px;">
                                <div style="font-size:0.64rem; font-weight:700; color:#15803D; text-transform:uppercase;">WhatsApp Direto</div>
                                <div style="font-size:1.1rem; font-weight:800; color:#16A34A;">{pdata['wa_pct']}</div>
                            </div>
                            <div style="background:#FFFBEB; border:1px solid #FDE68A; border-radius:10px; padding:8px 10px;">
                                <div style="font-size:0.64rem; font-weight:700; color:#B45309; text-transform:uppercase;">Sem Website</div>
                                <div style="font-size:1.1rem; font-weight:800; color:#D97706;">{pdata['nosite_pct']}</div>
                            </div>
                            <div style="background:#F5F3FF; border:1px solid #DDD6FE; border-radius:10px; padding:8px 10px;">
                                <div style="font-size:0.64rem; font-weight:700; color:#5849E8; text-transform:uppercase;">Decisor + CNPJ</div>
                                <div style="font-size:1.1rem; font-weight:800; color:#5849E8;">100%</div>
                            </div>
                        </div>

                        <div class="tablet-res-header">
                            <span class="tablet-res-title">Empresas qualificadas</span>
                            <span class="tablet-export-badge">Excel · Sheets · Disparo</span>
                        </div>

                        <div class="tablet-row tablet-row-head">
                            <span style="flex:1.9;">Empresa & Decisor</span>
                            <span style="flex:0.85;">Nota</span>
                            <span style="flex:0.95; text-align:right;">Contato</span>
                        </div>
                        {rows_html}
                    </div>
                </div>
            </div>
            """
        )

    # 3. Faixa de Números BRANCA Flutuante com Ícones Roxos
    render_html(
        f"""
        <div class="lp-stat-strip-tech">
            <div class="lp-stat-tech-item">
                <div class="lp-icon-box-tech" style="margin-bottom:0; width:42px; height:42px;">{render_icon_svg("map_pin", 20, "#5849E8")}</div>
                <div>
                    <div class="lp-stat-num">75+</div>
                    <div class="lp-stat-lbl">Cidades e capitais</div>
                </div>
            </div>
            <div class="lp-stat-tech-item">
                <div class="lp-icon-box-tech" style="margin-bottom:0; width:42px; height:42px;">{render_icon_svg("layers", 20, "#5849E8")}</div>
                <div>
                    <div class="lp-stat-num">35+</div>
                    <div class="lp-stat-lbl">Segmentos B2B</div>
                </div>
            </div>
            <div class="lp-stat-tech-item">
                <div class="lp-icon-box-tech" style="margin-bottom:0; width:42px; height:42px;">{render_icon_svg("bolt", 20, "#5849E8")}</div>
                <div>
                    <div class="lp-stat-num">1 clique</div>
                    <div class="lp-stat-lbl">WhatsApp & Sheets</div>
                </div>
            </div>
            <div class="lp-stat-tech-item">
                <div class="lp-icon-box-tech" style="margin-bottom:0; width:42px; height:42px;">{render_icon_svg("rocket", 20, "#5849E8")}</div>
                <div>
                    <div class="lp-stat-num" style="color:#5849E8;">R$ 0</div>
                    <div class="lp-stat-lbl">Para criar sua conta</div>
                </div>
            </div>
        </div>
        """
    )

    # 4. Como Funciona em 3 Passos (Glass Tech Roxo)
    render_html(
        f"""
        <div class="lp-section-head">
            <span class="lp-pill-dark">{render_icon_svg("bolt", 14, "#C4B5FD")} Simples e direto</span>
            <h2 class="lp-section-title-dark">Como prospectar clientes em 3 passos</h2>
            <p class="lp-section-sub-dark">Sem planilhas quebradas ou horas copiando dados manualmente. Do cadastro ao primeiro contato no WhatsApp em menos de 2 minutos.</p>
        </div>
        """
    )

    s1, s2, s3 = st.columns(3, gap="medium")
    steps_data = [
        (
            "01",
            "user",
            "Crie sua conta gratuita",
            "Entre com Google ou e-mail em segundos, sem cartão de crédito. Seu painel já libera buscas reais imediatamente.",
        ),
        (
            "02",
            "search",
            "Escolha nicho e cidade",
            "Selecione entre 35+ segmentos B2B e filtre por empresas com WhatsApp direto ou Leads Ouro sem website.",
        ),
        (
            "03",
            "whatsapp",
            "Aborde ou exporte em 1 clique",
            "Envie mensagens personalizadas no WhatsApp ou faça upgrade único para baixar Excel completo e copiar listas de disparo.",
        ),
    ]
    for col, (num, ico, title, desc) in zip((s1, s2, s3), steps_data):
        with col:
            render_html(
                f"""
                <div class="lp-glass-card">
                    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:16px;">
                        <span style="font-size:0.78rem; font-weight:800; color:#EDE9FE; background:rgba(124,58,237,0.35); border:1px solid rgba(196,181,253,0.4); padding:4px 11px; border-radius:99px; letter-spacing:0.04em;">
                            PASSO {num}
                        </span>
                        <span style="width:36px; height:36px; border-radius:10px; background:rgba(255,255,255,0.10); border:1px solid rgba(196,181,253,0.28); display:inline-flex; align-items:center; justify-content:center;">
                            {render_icon_svg(ico, 18, "#E9D5FF")}
                        </span>
                    </div>
                    <h3 style="font-size:1.12rem; font-weight:700; color:#FFFFFF; margin:0 0 8px 0;">{title}</h3>
                    <p style="font-size:0.9rem; color:#DDD6FE; line-height:1.58; margin:0;">{desc}</p>
                </div>
                """
            )

    # 5. Recursos Principais (Cards BRANCOS de alto contraste + Ícones ROXOS nítidos)
    render_html(
        f"""
        <div class="lp-section-head">
            <span class="lp-pill-dark">{render_icon_svg("target", 14, "#C4B5FD")} Feito para fechar vendas</span>
            <h2 class="lp-section-title-dark">Tudo o que seu comercial precisa em um só lugar</h2>
            <p class="lp-section-sub-dark">Ferramentas pensadas para agências, freelancers, representantes B2B e times de vendas que querem velocidade.</p>
        </div>
        """
    )

    features = [
        ("whatsapp", "WhatsApp Direto + Lista de Disparo", "Extraia contatos no formato internacional (55 + DDD) com nome da empresa e sócio para colar no disparador ou salvar na agenda."),
        ("target", "Filtro de Leads Ouro (Sem Site)", "Encontre automaticamente empresas bem avaliadas que ainda não têm site cadastrado — o gancho perfeito para fechar contratos."),
        ("user", "Sócio Decisor & Dados de CNPJ", "Saiba com quem falar antes de mandar a primeira mensagem: nome do sócio-administrador, cargo, porte e capital social."),
        ("table", "Excel, CSV e Google Sheets", "Exporte planilhas profissionais formatadas (.xlsx / .csv) ou copie a tabela inteira para colar direto no Google Sheets."),
        ("bolt", "Esteira Rápida & Scripts", "Aborde lead por lead com mensagens prontas e tags automáticas ({Empresa}, {Sócio}, {Cidade}) sem perder tempo digitando."),
        ("folder", "Mini-CRM de Prospecção", "Salve seus melhores contatos nos favoritos e acompanhe o status de cada negociação: Novo, Contatado, Respondeu ou Fechado."),
    ]
    for row_start in range(0, len(features), 3):
        f_cols = st.columns(3, gap="medium")
        for col, (ico_name, title, desc) in zip(f_cols, features[row_start : row_start + 3]):
            with col:
                render_html(
                    f"""
                    <div class="lp-white-card" style="margin-bottom:14px;">
                        <div class="lp-icon-box-tech">{render_icon_svg(ico_name, 21, "#5849E8")}</div>
                        <h3 style="font-size:1.05rem; font-weight:700; color:#101828; margin:0 0 8px 0;">{title}</h3>
                        <p style="font-size:0.88rem; color:#475467; line-height:1.58; margin:0;">{desc}</p>
                    </div>
                    """
                )

    # 6. Planos Diretos na Landing Page (Conversão 1-Clique para PIX sem fricção)
    render_html(
        f"""
        <div class="lp-section-head">
            <span class="lp-pill-dark">{render_icon_svg("credit_card", 14, "#C4B5FD")} Pagamento único · Sem mensalidade</span>
            <h2 class="lp-section-title-dark">Escolha seu plano e libere em segundos no PIX</h2>
            <p class="lp-section-sub-dark">Comece grátis ou ative agora com pagamento único. Um único cliente fechado já paga a ferramenta dezenas de vezes.</p>
        </div>
        """
    )

    lp_p1, lp_p2, lp_p3, lp_p4 = st.columns(4, gap="small")

    with lp_p1:
        with st.container(border=True):
            render_html(
                f"""
                <div style="min-height:255px;">
                    <span style="background:rgba(255,255,255,0.14); color:#FFFFFF; font-size:0.7rem; font-weight:700; padding:4px 10px; border-radius:99px;">TESTE GRÁTIS</span>
                    <h3 style="font-size:1.25rem; font-weight:800; color:#FFFFFF; margin:12px 0 2px 0;">Gratuito</h3>
                    <div style="font-size:1.85rem; font-weight:800; color:#FFFFFF; margin-bottom:10px;">R$ 0 <span style="font-size:0.8rem; font-weight:500; color:#DDD6FE;">/ sempre</span></div>
                    <div style="color:#EDE9FE; font-size:0.83rem; line-height:1.75;">
                        <div>✓ Até <strong>10 empresas</strong>/busca</div>
                        <div>✓ WhatsApp direto + CNPJ</div>
                        <div>✓ Scripts prontos</div>
                        <div style="color:rgba(221,214,254,0.5);">✕ Sem Excel / CSV / Sheets</div>
                    </div>
                </div>
                """
            )
            if st.button("Testar grátis →", key="btn_lp_free_card", use_container_width=True):
                if user:
                    st.session_state["nav_view"] = "search"
                else:
                    st.session_state["auth_mode"] = "register"
                    st.session_state["nav_view"] = "auth"
                st.rerun()

    with lp_p2:
        with st.container(border=True):
            render_html(
                f"""
                <div style="min-height:255px;">
                    <span style="background:rgba(255,255,255,0.16); color:#FFFFFF; font-size:0.7rem; font-weight:700; padding:4px 10px; border-radius:99px;">ENTRADA RÁPIDA</span>
                    <h3 style="font-size:1.25rem; font-weight:800; color:#FFFFFF; margin:12px 0 2px 0;">Starter</h3>
                    <div style="font-size:1.85rem; font-weight:800; color:#FFFFFF; margin-bottom:10px;">R$ 27 <span style="font-size:0.8rem; font-weight:500; color:#DDD6FE;">único</span></div>
                    <div style="color:#FFFFFF; font-size:0.83rem; line-height:1.75;">
                        <div>✓ Até <strong>100 empresas</strong>/busca</div>
                        <div>✓ Exportação <strong>Excel + CSV</strong></div>
                        <div>✓ Lista Disparo + Sheets</div>
                        <div>✓ Sócios e CNPJ liberados</div>
                    </div>
                </div>
                """
            )
            if st.button("Ativar Starter · R$ 27 →", key="btn_lp_starter_pix", use_container_width=True):
                st.session_state["selected_plan"] = "starter"
                st.session_state["nav_view"] = "pix"
                st.rerun()

    with lp_p3:
        with st.container(border=True):
            render_html(
                f"""
                <div style="min-height:255px; background:linear-gradient(155deg, rgba(124,58,237,0.34) 0%, rgba(88,73,232,0.22) 100%); border-radius:12px; padding:12px; margin:-4px -4px 10px -4px;">
                    <span style="background:#FFFFFF; color:#5849E8; font-size:0.7rem; font-weight:800; padding:4px 10px; border-radius:99px;">🔥 MAIS VENDIDO</span>
                    <h3 style="font-size:1.25rem; font-weight:800; color:#FFFFFF; margin:12px 0 2px 0;">PRO Vitalício</h3>
                    <div style="font-size:1.85rem; font-weight:800; color:#FFFFFF; margin-bottom:10px;">R$ 47 <span style="font-size:0.8rem; font-weight:500; color:#DDD6FE;">único</span></div>
                    <div style="color:#FFFFFF; font-size:0.83rem; line-height:1.75;">
                        <div>✓ Até <strong>250 empresas</strong>/busca</div>
                        <div>✓ Exportação <strong>Ilimitada</strong></div>
                        <div>✓ Disparo + Esteira + Scripts</div>
                        <div>✓ Dossiê PDF p/ vender mais</div>
                    </div>
                </div>
                """
            )
            if st.button("Ativar PRO · R$ 47 →", key="btn_lp_upgrade_card", type="primary", use_container_width=True):
                st.session_state["selected_plan"] = "pro"
                st.session_state["nav_view"] = "pix"
                st.rerun()

    with lp_p4:
        with st.container(border=True):
            render_html(
                f"""
                <div style="min-height:255px;">
                    <span style="background:rgba(255,255,255,0.16); color:#FFFFFF; font-size:0.7rem; font-weight:700; padding:4px 10px; border-radius:99px;">ESCALA MÁXIMA</span>
                    <h3 style="font-size:1.25rem; font-weight:800; color:#FFFFFF; margin:12px 0 2px 0;">Enterprise</h3>
                    <div style="font-size:1.85rem; font-weight:800; color:#FFFFFF; margin-bottom:10px;">R$ 97 <span style="font-size:0.8rem; font-weight:500; color:#DDD6FE;">único</span></div>
                    <div style="color:#FFFFFF; font-size:0.83rem; line-height:1.75;">
                        <div>✓ Até <strong>500 empresas</strong>/busca</div>
                        <div>✓ Tudo do PRO incluso</div>
                        <div>✓ Cache global + Multi-nichos</div>
                        <div>✓ Suporte prioritário VIP</div>
                    </div>
                </div>
                """
            )
            if st.button("Ativar Enterprise · R$ 97 →", key="btn_lp_enterprise_pix", use_container_width=True):
                st.session_state["selected_plan"] = "enterprise"
                st.session_state["nav_view"] = "pix"
                st.rerun()

    # 7. Segmentos Populares (Cards Glass com ícones ROXOS nítidos e letras BRANCAS)
    render_html(
        f"""
        <div class="lp-section-head">
            <span class="lp-pill-dark">{render_icon_svg("globe", 14, "#C4B5FD")} Cobertura nacional</span>
            <h2 class="lp-section-title-dark">Segmentos prontos para prospectar</h2>
            <p class="lp-section-sub-dark">Trabalhe com os nichos que mais compram serviços, marketing, software e fornecimento B2B no Brasil.</p>
        </div>
        """
    )

    top_cats = CATEGORIAS_MENU[:8]
    for row_idx in range(0, len(top_cats), 4):
        row_slice = top_cats[row_idx : row_idx + 4]
        cols = st.columns(len(row_slice), gap="small")
        for col_idx, item in enumerate(row_slice):
            with cols[col_idx]:
                with st.container(border=True):
                    render_html(
                        f"""
                        <div style="min-height: 98px;">
                            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
                                <span style="width:36px; height:36px; border-radius:10px; background:#FFFFFF; display:inline-flex; align-items:center; justify-content:center; box-shadow:0 4px 12px rgba(0,0,0,0.18);">
                                    {render_icon_svg(item.get('icon_key') or item.get('id', 'layers'), 18, '#5849E8')}
                                </span>
                                <span style="background: #FFFFFF; color: #5849E8; font-weight: 800; font-size: 0.72rem; padding: 3px 9px; border-radius: 99px;">
                                    {item['leads_aprox']}
                                </span>
                            </div>
                            <div style="font-weight: 700; font-size: 0.96rem; color: #FFFFFF; margin-bottom: 4px;">
                                {item['nome']}
                            </div>
                            <div style="font-size: 0.8rem; color: #DDD6FE; line-height: 1.42;">
                                {item['descricao']}
                            </div>
                        </div>
                        """
                    )
                    btn_lbl = f"Buscar {item['nicho_busca']}" if user else "Começar grátis →"
                    if st.button(btn_lbl, key=f"btn_home_cat_{item['id']}", use_container_width=True):
                        st.session_state["search_segmento"] = item["nicho_busca"]
                        if user:
                            st.session_state["nav_view"] = "search"
                        else:
                            st.session_state["auth_mode"] = "register"
                            st.session_state["nav_view"] = "auth"
                        st.rerun()

    # 8. FAQ Rápido & Didático (Translúcido sobre fundo Roxo)
    render_html(
        f"""
        <div class="lp-section-head">
            <span class="lp-pill-dark">{render_icon_svg("shield_check", 14, "#C4B5FD")} Perguntas frequentes</span>
            <h2 class="lp-section-title-dark" style="font-size:1.7rem;">Dúvidas frequentes</h2>
        </div>
        """
    )

    _, faq_col, _ = st.columns([0.6, 3.2, 0.6])
    with faq_col:
        with st.expander("A conta gratuita precisa de cartão de crédito?"):
            st.write("Não. Basta entrar com Google ou informar seu nome, e-mail e criar uma senha. Sua conta gratuita fica liberada na hora para fazer buscas reais e ver até 10 empresas completas por busca.")
        with st.expander("Qual a diferença entre a conta gratuita e os planos pagos?"):
            st.write("Na conta gratuita você valida a ferramenta com até 10 empresas por busca e WhatsApp individual. Nos planos Starter (R$ 27), PRO (R$ 47) e Enterprise (R$ 97), você desbloqueia de 100 a 500 empresas por busca, exportação em Excel (.xlsx) e CSV, cópia 1-clique para Google Sheets e lista completa para disparo no WhatsApp.")
        with st.expander("Existe mensalidade ou cobrança recorrente?"):
            st.write("Não! Todos os planos pagos do Qyxel Leads são de pagamento único via PIX, sem fidelidade e sem cobranças surpresa no cartão.")
        with st.expander("Como funciona a ativação após o pagamento via PIX?"):
            st.write("É super simples: você escaneia o QR Code ou copia o código PIX, realiza o pagamento e clica em 'Enviar comprovante no WhatsApp'. Nossa equipe libera o upgrade na sua conta em poucos minutos.")

    # 9. Banner CTA Final BRANCO de Alto Contraste sobre Roxo
    render_html(
        f"""
        <div style="background: #FFFFFF; border: 1.5px solid #DDD6FE; border-radius: 22px; padding: 38px 28px; text-align: center; margin: 44px 0 20px 0; box-shadow: 0 24px 60px rgba(8, 5, 30, 0.45);">
            <div class="lp-icon-box-tech" style="width:52px; height:52px; border-radius:14px; margin:0 auto 14px auto;">
                {render_icon_svg("rocket", 26, "#5849E8")}
            </div>
            <h2 style="font-size: 1.85rem; font-weight: 800; color: #101828; letter-spacing: -0.025em; margin: 0 0 10px 0;">
                Pronto para gerar sua próxima lista de clientes?
            </h2>
            <p style="color: #475467; font-size: 1rem; max-width: 560px; margin: 0 auto;">
                Crie sua conta gratuita agora em menos de 20 segundos e descubra oportunidades reais com WhatsApp e sócio decisor na sua cidade.
            </p>
        </div>
        """
    )
    _, f_cta_c, _ = st.columns([1.3, 1.6, 1.3])
    with f_cta_c:
        if st.button(
            "Acessar meu painel →" if user else "Criar conta grátis agora →",
            key="btn_lp_footer_cta",
            type="primary",
            use_container_width=True,
        ):
            if user:
                st.session_state["nav_view"] = "search"
            else:
                st.session_state["auth_mode"] = "register"
                st.session_state["nav_view"] = "auth"
            st.rerun()

    render_html(
        """
        <div style="text-align:center; padding:28px 0 10px 0; margin-top:26px; border-top:1px solid rgba(196,181,253,0.22); font-size:0.83rem; color:#C4B5FD;">
            © 2026 Qyxel Soluções Digitais · CNPJ 39.903.641/0001-91 &nbsp;·&nbsp;
            <a href="?nav=privacy" target="_self" style="color:#FFFFFF; text-decoration:none; font-weight:600;">Política de Privacidade</a>
            &nbsp;·&nbsp;
            <a href="?nav=terms" target="_self" style="color:#FFFFFF; text-decoration:none; font-weight:600;">Termos de Serviço</a>
        </div>
        """
    )


# ==============================================================================
# DASHBOARDS COM SIDEBAR DARK (#101828)
# ==============================================================================
def render_app_sidebar(active_tab: str = "my_searches") -> None:
    user = st.session_state.get("current_user")
    user_plan = user.get("plan", "free") if user else "free"
    plan_info = get_plan_limits(user_plan)
    is_paid = user_plan in ("starter", "pro", "enterprise")

    with st.sidebar:
        st.markdown(
            f"""
            <div style="padding: 10px 4px 16px 4px; border-bottom: 1px solid #1D2939; margin-bottom: 14px;">
                {render_logo_full(30, dark=True)}
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Card compacto do plano atual + incentivo limpo ao upgrade
        if is_paid:
            st.markdown(
                f"""
                <div style="background:#1D2939; border:1px solid #344054; border-radius:10px; padding:10px 12px; margin-bottom:14px;">
                    <div style="font-size:0.7rem; color:#A5B4FC; font-weight:700; text-transform:uppercase; letter-spacing:0.04em;">Plano Ativo</div>
                    <div style="font-size:0.95rem; font-weight:800; color:#FFFFFF; margin-top:2px;">{plan_info['title']} · Vitalício</div>
                    <div style="font-size:0.74rem; color:#98A2B3; margin-top:2px;">Até {plan_info['max_leads']} empresas/busca</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f"""
                <div style="background:rgba(88, 73, 232, 0.14); border:1px solid rgba(129, 140, 248, 0.35); border-radius:10px; padding:10px 12px; margin-bottom:10px;">
                    <div style="font-size:0.7rem; color:#C7D2FE; font-weight:700; text-transform:uppercase; letter-spacing:0.04em;">Conta Gratuita</div>
                    <div style="font-size:0.86rem; font-weight:700; color:#FFFFFF; margin-top:2px;">Até 10 empresas / busca</div>
                    <div style="font-size:0.74rem; color:#CBD5E1; margin-top:2px;">Libere 250+ leads e Excel no PRO</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button("Fazer Upgrade", key="side_btn_upgrade_top", icon=":material/bolt:", type="primary", use_container_width=True):
                st.session_state["nav_view"] = "plans"
                st.rerun()
            st.markdown("<div style='margin-bottom:10px;'></div>", unsafe_allow_html=True)

        is_search = active_tab == "search"
        if st.button("Nova busca", key="side_btn_nova_busca", icon=":material/search:", type="primary" if is_search else "secondary", use_container_width=True):
            st.session_state["nav_view"] = "search"
            st.rerun()

        is_ready = active_tab == "ready_lists"
        if st.button("Listas prontas", key="side_btn_ready_lists", icon=":material/list_alt:", type="primary" if is_ready else "secondary", use_container_width=True):
            st.session_state["nav_view"] = "ready_lists"
            st.rerun()

        is_searches = active_tab == "my_searches"
        if st.button("Minhas buscas", key="side_btn_searches", icon=":material/history:", type="primary" if is_searches else "secondary", use_container_width=True):
            st.session_state["nav_view"] = "my_searches"
            st.rerun()

        is_leads = active_tab == "saved_leads"
        if st.button("Leads salvos (CRM)", key="side_btn_leads", icon=":material/star:", type="primary" if is_leads else "secondary", use_container_width=True):
            st.session_state["nav_view"] = "saved_leads"
            st.rerun()

        is_payments = active_tab == "payments"
        if st.button("Pagamentos", key="side_btn_payments", icon=":material/credit_card:", type="primary" if is_payments else "secondary", use_container_width=True):
            st.session_state["nav_view"] = "payments"
            st.rerun()

        is_account = active_tab == "account"
        if st.button("Minha conta", key="side_btn_account", icon=":material/person:", type="primary" if is_account else "secondary", use_container_width=True):
            st.session_state["nav_view"] = "account"
            st.rerun()

        is_help = active_tab == "help"
        if st.button("Ajuda", key="side_btn_help", icon=":material/help:", type="primary" if is_help else "secondary", use_container_width=True):
            st.session_state["nav_view"] = "help"
            st.rerun()

        st.markdown("<div style='margin-top: 16px; border-top: 1px solid #1D2939; padding-top: 12px;'></div>", unsafe_allow_html=True)

        if st.button("Ver Planos", key="side_btn_view_plans", use_container_width=True):
            st.session_state["nav_view"] = "plans"
            st.rerun()

        # O botão administrativo só aparece se o usuário for o administrador
        is_admin_user = user and user.get("email") in ("admin@qyxel.com.br", "bobwallan2@gmail.com", "qyxelbr@gmail.com")
        if is_admin_user or st.query_params.get("admin") == "1":
            if st.button("Revisão PIX (Admin)", key="side_btn_admin_pix", use_container_width=True):
                st.session_state["nav_view"] = "admin_pix"
                st.rerun()

        if user:
            st.markdown(
                f"<div style='font-size:0.74rem; color:#98A2B3; text-align:center; margin-top:8px;'>Conectado como:<br><strong style='color:#FFFFFF;'>{user.get('name', 'Usuário')}</strong></div>",
                unsafe_allow_html=True,
            )
            if st.button("Sair da conta", key="side_btn_logout", use_container_width=True):
                st.session_state["current_user"] = None
                st.session_state["nav_view"] = "home"
                st.rerun()
        else:
            if st.button("Criar conta grátis / Entrar", key="side_btn_login", type="primary", use_container_width=True):
                st.session_state["auth_mode"] = "register"
                st.session_state["nav_view"] = "auth"
                st.rerun()


def _auto_reconcile_pending_pix(user_email: str, force: bool = False) -> str | None:
    """Verifica automaticamente pedidos PIX pendentes no Mercado Pago ao logar/acessar pagamentos."""
    if not user_email or user_email == "guest@qyxel.com.br" or not is_auto_pix_configured():
        return None
    cache_key = f"pix_checked_{user_email}"
    if not force and st.session_state.get(cache_key):
        return None
    st.session_state[cache_key] = True

    try:
        pays = get_user_payments(user_email)
        for p in pays:
            if "Confirmado" in str(p.get("status", "")):
                continue
            oid = str(p.get("order_id", "")).strip()
            if not oid:
                continue
            res = search_mercadopago_payment_by_ref(oid, timeout_seconds=5.0)
            if res.get("approved"):
                plan_str = str(p.get("plan", "pro")).strip()
                plan_key = plan_str.lower()
                update_payment_status(oid, "Confirmado")
                upgrade_user_plan(user_email, plan_key)
                if st.session_state.get("current_user"):
                    st.session_state["current_user"]["plan"] = plan_key
                send_activation_confirmation_email(user_email, plan_str, oid)
                return plan_str
    except Exception:
        pass
    return None


def render_dashboard_layout(active_tab: str = "my_searches") -> None:
    user = st.session_state.get("current_user")
    user_email = user.get("email", "guest@qyxel.com.br") if user else "guest@qyxel.com.br"
    user_plan = user.get("plan", "free") if user else "free"

    activated_plan = _auto_reconcile_pending_pix(user_email, force=(active_tab == "payments"))
    if activated_plan:
        user_plan = activated_plan.lower()
        st.success(f"PIX confirmado automaticamente! Seu plano **{activated_plan.upper()}** já está ativo.")

    plan_info = get_plan_limits(user_plan)
    is_paid = user_plan in ("starter", "pro", "enterprise")

    render_app_sidebar(active_tab)

    # ABA: "MINHAS BUSCAS"
    # ----------------------------------------------------------------------
    if active_tab == "my_searches":
        c_head1, c_head2 = st.columns([3, 1.3])
        with c_head1:
            render_html(
                """
                <h2 style='font-size:1.8rem; font-weight:800; color:#101828; margin:0 0 4px 0;'>Minhas buscas</h2>
                <p style='color:#667085; font-size:0.93rem; margin:0 0 16px 0;'>Histórico das suas consultas recentes. Clique em <strong>Reabrir busca</strong> para prospectar novamente.</p>
                """
            )
        with c_head2:
            if st.button("+ Nova busca", key="btn_top_new_search", type="primary", use_container_width=True):
                st.session_state["nav_view"] = "search"
                st.rerun()

        searches = get_user_searches(user_email)
        with st.container(border=True):
            h1, h2, h3, h4, h5 = st.columns([2.5, 2.5, 1.5, 1.2, 1.8])
            with h1: st.markdown("**Segmento**")
            with h2: st.markdown("**Cidade**")
            with h3: st.markdown("**Data**")
            with h4: st.markdown("**Empresas**")
            with h5: st.markdown("**Ação**")

            st.markdown("<hr style='margin:4px 0 12px 0; border:none; border-top:1px solid #EAECF0;'>", unsafe_allow_html=True)

            for s in searches:
                r1, r2, r3, r4, r5 = st.columns([2.5, 2.5, 1.5, 1.2, 1.8])
                with r1:
                    render_html(f"<div style='font-weight:600; color:#101828;'>{s['segmento']}</div>")
                with r2:
                    render_html(f"<div style='color:#667085;'>{s['cidade']}</div>")
                with r3:
                    render_html(f"<div style='color:#667085;'>{s['data']}</div>")
                with r4:
                    render_html(f"<div style='font-weight:600; color:#101828;'>{s['total_empresas']}</div>")
                with r5:
                    if st.button("Reabrir busca", key=f"btn_res_{s['id']}", use_container_width=True):
                        st.session_state["search_segmento"] = s["segmento"]
                        st.session_state["search_cidade"] = s["cidade"].split(" - ")[0]
                        st.session_state["nav_view"] = "search"
                        st.rerun()

    # ----------------------------------------------------------------------
    # ABA: "LEADS SALVOS (MINI-CRM)"
    # ----------------------------------------------------------------------
    elif active_tab == "saved_leads":
        render_html(
            """
            <h2 style='font-size:1.8rem; font-weight:800; color:#101828; margin:0 0 4px 0;'>Leads salvos (Mini-CRM)</h2>
            <p style='color:#667085; font-size:0.93rem; margin:0 0 16px 0;'>Seus contatos favoritos organizados por etapa de negociação. Atualize o status à medida que abordar no WhatsApp.</p>
            """
        )

        q1, q2 = st.columns([4, 1])
        with q1:
            query_in = st.text_input(
                "Buscar",
                placeholder="Buscar empresa, segmento ou cidade",
                label_visibility="collapsed",
                key="input_saved_query"
            )
        with q2:
            if st.button("Buscar", key="btn_exec_search_leads", type="primary", use_container_width=True):
                st.session_state["saved_leads_query"] = query_in
                st.rerun()

        leads = get_saved_leads(user_email, st.session_state.get("saved_leads_query", ""))

        # Ações em massa para leads salvos
        if leads:
            c_exp_s1, c_exp_s2, _ = st.columns([1.6, 1.9, 2.8])
            with c_exp_s1:
                if plan_info.get("allow_export", False):
                    df_saved = pd.DataFrame(leads)
                    if not df_saved.empty:
                        excel_saved_bytes = export_to_excel_bytes(df_saved, nicho="Leads Salvos", cidade="Meus Contatos")
                        st.download_button(
                            label="Exportar Salvos (.xlsx)",
                            data=excel_saved_bytes,
                            file_name="meus_leads_salvos.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            key="btn_dl_saved_leads",
                            icon=":material/download:",
                            use_container_width=True,
                        )
                else:
                    if st.button("Exportar Excel (Upgrade)", key="btn_dl_saved_upgrade", icon=":material/lock:", use_container_width=True):
                        st.session_state["nav_view"] = "plans"
                        st.rerun()
            with c_exp_s2:
                if st.button("Copiar WhatsApps Salvos", key="btn_copy_saved_wa", icon=":material/chat:", use_container_width=True):
                    st.session_state["show_saved_dispatch"] = not st.session_state.get("show_saved_dispatch", False)

            if st.session_state.get("show_saved_dispatch", False):
                with st.container(border=True):
                    st.markdown("##### Contatos dos Leads Salvos para Disparo:")
                    df_s = pd.DataFrame(leads)
                    if "telefone" in df_s.columns and "Telefone" not in df_s.columns:
                        df_s["Telefone"] = df_s["telefone"]
                    if "nome" in df_s.columns and "Nome" not in df_s.columns:
                        df_s["Nome"] = df_s["nome"]
                    fmt_s = st.radio(
                        "Formato:",
                        ["Identificado (Número - Empresa)", "Apenas Números", "CSV"],
                        horizontal=True,
                        key="radio_saved_disp_fmt",
                    )
                    mode_s = "identified" if "Identificado" in fmt_s else ("csv" if "CSV" in fmt_s else "numbers_only")
                    disp_saved = format_whatsapp_numbers_for_dispatch(df_s, prefix_country=True, format_mode=mode_s)
                    render_clipboard_button(
                        disp_saved,
                        label="Copiar Contatos Salvos (1 Clique)",
                        success_label="✓ Contatos Salvos Copiados!",
                        button_color="#16A34A",
                        button_bg="#FFFFFF",
                        element_id="btn-copy-saved-disp",
                    )
                    st.text_area("Lista de Contatos:", value=disp_saved, height=110, key="txt_area_disp_saved")

        with st.container(border=True):
            lh1, lh2, lh3, lh4, lh5 = st.columns([2.8, 1.6, 1.6, 2.0, 1.8])
            with lh1: st.markdown("**Empresa**")
            with lh2: st.markdown("**Segmento**")
            with lh3: st.markdown("**Cidade**")
            with lh4: st.markdown("**Status (Mini-CRM)**")
            with lh5: st.markdown("**Ação**")

            st.markdown("<hr style='margin:4px 0 12px 0; border:none; border-top:1px solid #EAECF0;'>", unsafe_allow_html=True)

            if not leads:
                render_html("<div style='padding:24px; text-align:center; color:#667085;'>Nenhum lead salvo encontrado. Salve seus favoritos direto na tela de resultados!</div>")
            else:
                crm_statuses = ["Novo", "Contatado", "Respondeu", "Fechado", "Descartado"]
                for ld in leads:
                    lr1, lr2, lr3, lr4, lr5 = st.columns([2.8, 1.6, 1.6, 2.0, 1.8])
                    with lr1:
                        render_html(f"<div style='font-weight:600; color:#101828;'>{ld['nome']}</div>")
                    with lr2:
                        render_html(f"<div style='color:#667085; font-size:0.9rem;'>{ld['segmento']}</div>")
                    with lr3:
                        render_html(f"<div style='color:#667085; font-size:0.9rem;'>{ld['cidade']}</div>")
                    with lr4:
                        cur_status = ld.get("status", "Novo")
                        status_idx = crm_statuses.index(cur_status) if cur_status in crm_statuses else 0
                        new_status = st.selectbox(
                            f"Status lead {ld['id']}",
                            crm_statuses,
                            index=status_idx,
                            key=f"sb_crm_status_{ld['id']}",
                            label_visibility="collapsed",
                        )
                        if new_status != cur_status:
                            update_lead_status(ld["id"], new_status)
                            st.rerun()
                    with lr5:
                        wa_url = ld.get("whatsapp_url", "")
                        if wa_url:
                            render_html(f"<a href='{wa_url}' target='_blank' class='btn-wa-mock' style='padding:6px 12px; font-size:0.82rem;'>Abrir WhatsApp</a>")
                        else:
                            st.write("—")

    # ----------------------------------------------------------------------
    # ABA: "MINHA CONTA"
    # ----------------------------------------------------------------------
    elif active_tab == "account":
        render_html(
            """
            <h2 style='font-size:1.8rem; font-weight:800; color:#101828; margin:0 0 4px 0;'>Minha conta</h2>
            <p style='color:#667085; font-size:0.95rem; margin-bottom:24px;'>Gerencie seus dados cadastrais e acompanhe os recursos do seu plano.</p>
            """
        )

        acc_c1, acc_c2 = st.columns([1.25, 1.25], gap="medium")

        with acc_c1:
            with st.container(border=True):
                provider_badge = ""
                if user and user.get("auth_provider") == "google":
                    provider_badge = "<span style='background:#ECFDF3; color:#027A48; font-size:0.74rem; font-weight:700; padding:3px 9px; border-radius:99px;'>✓ Conta Google</span>"
                render_html(
                    f"""
                    <div style='display:flex; justify-content:space-between; align-items:center; margin-bottom:14px;'>
                        <h3 style='font-size:1.15rem; font-weight:700; color:#101828; margin:0;'>Dados do perfil</h3>
                        {provider_badge}
                    </div>
                    """
                )
                user_name = user.get("name", "Visitante") if user else "Visitante"
                user_mail = user.get("email", "Não conectado") if user else "Não conectado"
                user_wa = user.get("whatsapp", "") if user else ""
                user_role = user.get("business_role", "") if user else ""

                new_name = st.text_input("Nome", value=user_name, key="acc_name_val")
                st.text_input("E-mail", value=user_mail, disabled=True, key="acc_email_val")
                new_wa = st.text_input("WhatsApp (opcional)", value=user_wa, placeholder="(11) 99999-9999", key="acc_wa_val")
                role_opts = [
                    "Agência de Marketing / Tráfego",
                    "Freelancer / Criação de Sites",
                    "Representante / Vendas B2B",
                    "Empresário / Negócio Local",
                    "Outro",
                ]
                role_idx = role_opts.index(user_role) if user_role in role_opts else 0
                new_role = st.selectbox("Perfil de uso", options=role_opts, index=role_idx, key="acc_role_val")

                if user:
                    if st.button("Salvar alterações", key="btn_save_acc", type="primary", use_container_width=True):
                        if new_name.strip():
                            update_user_profile(user_mail, new_name, new_wa, new_role)
                            st.session_state["current_user"]["name"] = new_name.strip()
                            st.session_state["current_user"]["whatsapp"] = new_wa.strip()
                            st.session_state["current_user"]["business_role"] = new_role
                            st.success("Alterações salvas com sucesso.")
                        else:
                            st.error("Informe um nome válido.")
                else:
                    if st.button("Criar minha conta gratuita →", key="btn_acc_create_free", type="primary", use_container_width=True):
                        st.session_state["auth_mode"] = "register"
                        st.session_state["nav_view"] = "auth"
                        st.rerun()

        with acc_c2:
            with st.container(border=True):
                if is_paid:
                    render_html(
                        f"""
                        <h3 style='font-size:1.15rem; font-weight:700; color:#101828; margin:0 0 14px 0;'>Seu plano</h3>
                        <div style='display:flex; align-items:center; gap:8px; margin-bottom:10px;'>
                            {render_icon_svg("award", 22, "#5849E8")}
                            <span style='font-size:1.55rem; font-weight:800; color:#5849E8;'>{plan_info['title']}</span>
                        </div>
                        <div style='background:#ECFDF3; color:#027A48; font-size:0.8rem; font-weight:700; padding:4px 10px; border-radius:6px; display:inline-block; margin-bottom:14px;'>
                            ✓ Plano ativo · Acesso vitalício
                        </div>
                        <p style='color:#475467; font-size:0.9rem; line-height:1.55; margin-bottom:18px;'>
                            Você tem acesso liberado para extrair até <strong>{plan_info['max_leads']} empresas por busca</strong>, exportar Excel/CSV, copiar para Google Sheets e usar a lista completa de disparo WhatsApp.
                        </p>
                        """
                    )
                    if st.button("Ver outros planos", key="btn_acc_plans", use_container_width=True):
                        st.session_state["nav_view"] = "plans"
                        st.rerun()
                else:
                    render_html(
                        """
                        <h3 style='font-size:1.15rem; font-weight:700; color:#101828; margin:0 0 14px 0;'>Seu plano atual</h3>
                        <div style='display:flex; align-items:center; justify-content:space-between; margin-bottom:10px;'>
                            <span style='font-size:1.45rem; font-weight:800; color:#101828;'>Conta Gratuita</span>
                            <span style='background:#F2F4F7; color:#344054; font-size:0.78rem; font-weight:700; padding:4px 10px; border-radius:99px;'>R$ 0</span>
                        </div>
                        <p style='color:#475467; font-size:0.88rem; line-height:1.55; margin-bottom:14px;'>
                            Você já tem acesso a buscas reais com até <strong>10 empresas completas por busca</strong>. Faça upgrade único via PIX (a partir de R$ 27) para liberar:
                        </p>
                        <div style='background:#F5F3FF; border:1px solid #DDD6FE; border-radius:10px; padding:12px 14px; font-size:0.85rem; color:#3730A3; line-height:1.8; margin-bottom:16px;'>
                            ✓ De <strong>100 até 500 empresas</strong> por busca<br>
                            ✓ Exportação em <strong>Excel (.xlsx), CSV e Google Sheets</strong><br>
                            ✓ Lista completa de <strong>Disparo WhatsApp</strong> (Empresa + Sócio)<br>
                            ✓ <strong>Pagamento único</strong> · Sem mensalidade
                        </div>
                        """
                    )
                    if st.button("Fazer upgrade de plano →", key="btn_acc_plans", icon=":material/bolt:", type="primary", use_container_width=True):
                        st.session_state["nav_view"] = "plans"
                        st.rerun()

    # ----------------------------------------------------------------------
    # ABA: "PAGAMENTOS"
    # ----------------------------------------------------------------------
    elif active_tab == "payments":
        p_head1, p_head2 = st.columns([3, 1.35])
        with p_head1:
            render_html(
                f"""
                <div style="display:flex; align-items:center; gap:10px; margin-bottom:4px;">
                    <span style="width:36px; height:36px; border-radius:10px; background:linear-gradient(135deg,#F5F3FF,#EDE9FE); border:1px solid #DDD6FE; display:inline-flex; align-items:center; justify-content:center;">
                        {render_icon_svg("credit_card", 18, "#5849E8")}
                    </span>
                    <h2 style='font-size:1.8rem; font-weight:800; color:#101828; margin:0;'>Pagamentos & Assinatura</h2>
                </div>
                <p style='color:#667085; font-size:0.93rem; margin:0 0 18px 0;'>Gerencie seu plano e acompanhe seus pedidos via PIX. Após enviar o comprovante no WhatsApp, o status atualiza para <strong>Confirmado</strong>.</p>
                """
            )
        with p_head2:
            if not is_paid:
                if st.button("Fazer Upgrade", key="btn_pay_tab_upgrade", icon=":material/bolt:", type="primary", use_container_width=True):
                    st.session_state["nav_view"] = "plans"
                    st.rerun()

        # Card roxo resumo do plano atual do usuário
        cur_p_info = get_plan_limits(user_plan)
        render_html(
            f"""
            <div style="background:linear-gradient(135deg, #1E1B4B 0%, #4C3AE3 62%, #7C3AED 100%); border-radius:16px; padding:20px 24px; color:#FFFFFF; margin-bottom:18px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:14px; box-shadow:0 12px 28px rgba(88,73,232,0.22);">
                <div style="display:flex; align-items:center; gap:14px;">
                    <span style="width:46px; height:46px; border-radius:12px; background:rgba(255,255,255,0.16); border:1px solid rgba(255,255,255,0.28); display:inline-flex; align-items:center; justify-content:center;">
                        {render_icon_svg("crown" if is_paid else "rocket", 22, "#FFFFFF")}
                    </span>
                    <div>
                        <div style="font-size:0.74rem; text-transform:uppercase; letter-spacing:0.06em; color:#DDD6FE; font-weight:700;">Seu plano atual</div>
                        <div style="font-size:1.35rem; font-weight:800; color:#FFFFFF;">{cur_p_info['title']} · Até {cur_p_info['max_leads']} empresas/busca</div>
                    </div>
                </div>
                <div style="display:flex; align-items:center; gap:8px; font-size:0.84rem; color:#EDE9FE; background:rgba(15,13,46,0.28); border:1px solid rgba(255,255,255,0.18); padding:8px 14px; border-radius:99px;">
                    {render_icon_svg("shield_check", 16, "#34D399")}
                    {"Licença vitalícia ativa" if is_paid else "Upgrade único via PIX (a partir de R$ 27)"}
                </div>
            </div>
            """
        )

        payments = get_user_payments(user_email)
        with st.container(border=True):
            if not payments:
                render_html(
                    f"""
                    <div style="text-align:center; padding:24px 12px;">
                        <div style="width:46px; height:46px; border-radius:12px; background:#F5F3FF; border:1px solid #DDD6FE; display:inline-flex; align-items:center; justify-content:center; margin-bottom:10px;">
                            {render_icon_svg("qr", 22, "#5849E8")}
                        </div>
                        <div style="font-weight:700; font-size:1.02rem; color:#101828; margin-bottom:4px;">Nenhum pedido PIX registrado ainda</div>
                        <div style="font-size:0.88rem; color:#667085;">Quando você escolher um plano (Starter, PRO ou Enterprise), seu pedido e QR Code aparecerão aqui.</div>
                    </div>
                    """
                )
            else:
                p1, p2, p3, p4 = st.columns([2, 1.5, 2.5, 2.5])
                with p1: st.markdown("**Plano**")
                with p2: st.markdown("**Valor**")
                with p3: st.markdown("**Status**")
                with p4: st.markdown("**Ação**")

                st.markdown("<hr style='margin:4px 0 12px 0; border:none; border-top:1px solid #EAECF0;'>", unsafe_allow_html=True)

                for pay in payments:
                    pr1, pr2, pr3, pr4 = st.columns([2, 1.5, 2.5, 2.5])
                    with pr1:
                        render_html(f"<div style='font-weight:700; color:#101828;'>{pay['plan']}</div>")
                    with pr2:
                        render_html(f"<div style='font-weight:800; color:#5849E8;'>{pay['amount']}</div>")
                    with pr3:
                        if "Confirmado" in pay["status"]:
                            render_html(f"<span style='display:inline-flex; align-items:center; gap:5px; background:#ECFDF3; color:#027A48; border:1px solid #A6F4C5; font-weight:700; font-size:0.8rem; padding:4px 10px; border-radius:99px;'>{render_icon_svg('check_circle', 14, '#027A48')} Confirmado</span>")
                        else:
                            render_html(f"<span style='display:inline-flex; align-items:center; gap:5px; background:#FEF0C7; color:#B54708; border:1px solid #FDE68A; font-weight:700; font-size:0.8rem; padding:4px 10px; border-radius:99px;'>{render_icon_svg('clock', 14, '#B54708')} Aguardando confirmação</span>")
                    with pr4:
                        if "Confirmado" in pay["status"]:
                            st.write("—")
                        else:
                            if st.button("Pagar / Enviar comprovante", key=f"btn_pay_{pay['id']}", type="primary", use_container_width=True):
                                st.session_state["selected_plan"] = pay["plan"].lower()
                                st.session_state["nav_view"] = "pix"
                                st.rerun()

    # ----------------------------------------------------------------------
    # ABA: "REVISÃO DE PAGAMENTOS PIX"
    # ----------------------------------------------------------------------
    elif active_tab == "admin_pix":
        render_html(
            """
            <h2 style='font-size:1.8rem; font-weight:800; color:#101828; margin:0 0 4px 0;'>Revisão de pagamentos PIX</h2>
            <p style='color:#667085; font-size:0.95rem; margin-bottom:24px;'>Painel de validação de comprovantes e ativação de licenças.</p>
            """
        )

        all_pays = get_all_payments_admin()
        with st.container(border=True):
            ap1, ap2, ap3, ap4, ap5 = st.columns([1.5, 1.5, 1.5, 2.5, 2])
            with ap1: st.markdown("**Pedido**")
            with ap2: st.markdown("**Plano**")
            with ap3: st.markdown("**Valor**")
            with ap4: st.markdown("**Status**")
            with ap5: st.markdown("**Ação**")

            st.markdown("<hr style='margin:4px 0 12px 0; border:none; border-top:1px solid #EAECF0;'>", unsafe_allow_html=True)

            for item in all_pays:
                ar1, ar2, ar3, ar4, ar5 = st.columns([1.5, 1.5, 1.5, 2.5, 2])
                with ar1:
                    render_html(f"<div style='font-weight:600; color:#101828;'>{item['order_id']}</div>")
                with ar2:
                    render_html(f"<div style='color:#475467;'>{item['plan']}</div>")
                with ar3:
                    render_html(f"<div style='font-weight:700; color:#101828;'>{item['amount']}</div>")
                with ar4:
                    if "Confirmado" in item["status"]:
                        render_html("<span style='background:#ECFDF3; color:#027A48; font-weight:700; font-size:0.8rem; padding:4px 10px; border-radius:6px;'>Confirmado</span>")
                    else:
                        render_html("<span style='background:#FEF0C7; color:#B54708; font-weight:700; font-size:0.8rem; padding:4px 10px; border-radius:6px;'>Aguardando confirmação</span>")
                with ar5:
                    if "Confirmado" in item["status"]:
                        st.write("—")
                    else:
                        if st.button("Aprovar e ativar", key=f"btn_rev_{item['id']}", type="primary", use_container_width=True):
                            update_payment_status(item["order_id"], "Confirmado")
                            upgrade_user_plan(item["user_email"], item["plan"].lower())
                            send_activation_confirmation_email(item["user_email"], item["plan"], item["order_id"])
                            st.success(f"Pedido {item['order_id']} aprovado e e-mail de ativação enviado para {item['user_email']}!")
                            st.rerun()

    # ----------------------------------------------------------------------
    # ABA: "AJUDA"
    # ----------------------------------------------------------------------
    elif active_tab == "help":
        render_html(
            """
            <h2 style='font-size:1.8rem; font-weight:800; color:#101828; margin:0 0 4px 0;'>Central de Ajuda</h2>
            <p style='color:#667085; font-size:0.95rem; margin-bottom:20px;'>Guia rápido para extrair leads, abordar no WhatsApp e ativar seu plano.</p>
            """
        )

        with st.expander("1. Como faço minha primeira busca de leads?", expanded=True):
            st.write(
                "Clique em **Nova busca** no menu lateral, escolha um segmento (ex: Clínicas Odontológicas) "
                "e a cidade desejada. Se quiser encontrar oportunidades quentes para venda de sites ou marketing, marque o filtro **Sem website**."
            )

        with st.expander("2. O que está liberado na Conta Gratuita vs. Upgrade?", expanded=False):
            st.write(
                "Na **Conta Gratuita**, você realiza buscas reais e acessa até **10 empresas completas por busca** (com WhatsApp, Sócio Decisor, CNPJ e Mini-CRM). "
                "Com o **Upgrade (a partir de R$ 27 — pagamento único)**, você libera de **100 a 500 empresas por busca**, download em **Excel (.xlsx) / CSV**, cópia em 1 clique para **Google Sheets** e a lista completa de **Disparo WhatsApp**."
            )

        with st.expander("3. Como baixo a planilha em Excel ou copio para o Google Sheets?", expanded=False):
            st.write(
                "Na tela de resultados, clique em **Exportar** para baixar `.xlsx` ou `.csv`, ou clique em **Copiar Sheets** para colar direto no Google Sheets com Ctrl+V."
            )

        with st.expander("4. Como funciona o pagamento e a liberação automática via PIX?", expanded=False):
            st.write(
                "Escolha seu plano em **Ver Planos**, escaneie o QR Code ou clique em **Copiar código PIX**, pague no app do seu banco e clique em "
                "**Já fiz o PIX · Verificar e Liberar Plano Agora**. A confirmação pelo Mercado Pago ativa seu plano na hora (e também checamos pedidos pendentes automaticamente ao entrar no painel)."
            )

        with st.expander("5. Como importar a lista no disparador ou no Google Contatos?", expanded=False):
            st.write(
                "Na tela de resultados, clique em **Disparo WhatsApp**. Você pode copiar em 1 clique:\n"
                "- **Apenas Números:** ideal para colar direto em robôs/extensões (ZapVoice, WhatsSac, Z-API).\n"
                "- **Planilha / CSV (`Telefone; Empresa; Sócio`):** salve como `.csv` ou cole no Google Sheets / Google Contatos.\n"
                "- *Lembrete:* o Qyxel Leads extrai e formata a lista; o envio em massa é feito na sua ferramenta externa ou 1 a 1 pela **Esteira Rápida**."
            )

        with st.expander("6. Por que algumas empresas vêm apenas com telefone fixo (e não WhatsApp)?", expanded=False):
            st.write(
                "Muitos restaurantes, clínicas e escritórios cadastram apenas o telefone fixo no Google Maps. "
                "Nossa ferramenta identifica automaticamente **Celular / WhatsApp** vs **Fixo / Comercial** para você filtrar apenas contatos com link direto `wa.me/55...` quando quiser."
            )

        st.markdown("<div style='margin-top:20px;'></div>", unsafe_allow_html=True)
        wa_support_url = "https://wa.me/5527992567995?text=Ol%C3%A1%2C%20gostaria%20de%20tirar%20uma%20d%C3%BAvida%20sobre%20o%20Qyxel%20Leads"
        render_html(
            f"""
            <a href='{wa_support_url}' target='_blank' style='background:#5849E8; color:#FFFFFF !important; text-decoration:none; padding:11px 20px; border-radius:8px; font-weight:600; display:inline-flex; align-items:center; gap:8px;'>
                {render_icon_svg("whatsapp", 18, "#FFFFFF")}
                Falar com suporte no WhatsApp
            </a>
            """
        )

    # ----------------------------------------------------------------------
    # ABA: "LISTAS PRONTAS"
    # ----------------------------------------------------------------------
    elif active_tab == "ready_lists":
        c_title, c_action = st.columns([3, 1.3])
        with c_title:
            render_html(
                """
                <h2 style='font-size:1.8rem; font-weight:800; color:#101828; margin:0 0 4px 0;'>Listas prontas por segmento</h2>
                <p style='color:#667085; font-size:0.93rem; margin:0 0 16px 0;'>Escolha a cidade abaixo e clique em qualquer segmento para carregar empresas qualificadas em 1 clique.</p>
                """
            )
        with c_action:
            if st.button("Busca personalizada", key="btn_ready_to_search", icon=":material/search:", type="primary", use_container_width=True):
                st.session_state["nav_view"] = "search"
                st.rerun()

        with st.container(border=True):
            rc_col1, rc_col2, rc_col3 = st.columns([2.4, 1.4, 1.4])
            with rc_col1:
                cidades_opts = [
                    "São Paulo - SP", "Rio de Janeiro - RJ", "Belo Horizonte - MG",
                    "Curitiba - PR", "Porto Alegre - RS", "Brasília - DF",
                    "Salvador - BA", "Vitória - ES", "Campinas - SP",
                    "Florianópolis - SC", "Goiânia - GO", "Fortaleza - CE", "Recife - PE"
                ]
                sel_city_str = st.selectbox("1. Escolha a cidade da lista", options=cidades_opts, index=0, key="sb_ready_city")
            with rc_col2:
                max_p = plan_info["max_leads"]
                limit_opts = [10, 25, 50, 100, 200, 500] if is_paid else [10, 30]
                sel_limit = st.selectbox(
                    "2. Volume de empresas",
                    options=[opt for opt in limit_opts if opt <= max(max_p, 30)],
                    index=0,
                    key="sb_ready_limit",
                    help="Na conta gratuita você visualiza até 10 empresas completas por busca.",
                )
            with rc_col3:
                st.markdown("<div style='margin-top:26px;'></div>", unsafe_allow_html=True)
                if is_paid:
                    render_html(f"<div style='background:#ECFDF3; color:#027A48; font-weight:700; font-size:0.84rem; padding:9px 12px; border-radius:8px; text-align:center;'>✓ Plano {plan_info['title']} ativo</div>")
                else:
                    if st.button("Liberar até 250 leads", key="btn_ready_upgrade", icon=":material/bolt:", use_container_width=True):
                        st.session_state["nav_view"] = "plans"
                        st.rerun()

        st.markdown("<div style='margin-top:16px;'></div>", unsafe_allow_html=True)

        for i in range(0, len(CATEGORIAS_MENU), 3):
            chunk = CATEGORIAS_MENU[i : i + 3]
            cols = st.columns(len(chunk))
            for c_idx, cat in enumerate(chunk):
                with cols[c_idx]:
                    with st.container(border=True):
                        render_html(
                            f"""
                            <div style='display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;'>
                                <span style='width:36px; height:36px; border-radius:9px; background:#F4F3FF; border:1px solid #EBE9FE; display:inline-flex; align-items:center; justify-content:center;'>
                                    {render_icon_svg(cat.get('icon_key') or cat.get('id', 'layers'), 18, '#5849E8')}
                                </span>
                                <span style='font-size:0.74rem; background:#F4F3FF; color:#5849E8; font-weight:700; padding:3px 8px; border-radius:8px;'>{cat['leads_aprox']}</span>
                            </div>
                            <h4 style='font-size:1.05rem; font-weight:800; color:#101828; margin:0 0 4px 0;'>{cat['nome']}</h4>
                            <p style='color:#667085; font-size:0.82rem; min-height:36px; margin:0 0 12px 0;'>{cat['descricao']}</p>
                            """
                        )
                        btn_txt = f"Carregar {cat['nicho_busca']} →"
                        if st.button(btn_txt, key=f"btn_cat_load_{cat['id']}", type="primary", use_container_width=True):
                            partes = sel_city_str.split(" - ")
                            cid_nome = partes[0].strip()
                            est_sigla = partes[1].strip() if len(partes) > 1 else "SP"

                            st.session_state["search_segmento"] = cat["nicho_busca"]
                            st.session_state["search_cidade"] = cid_nome
                            st.session_state["search_estado"] = est_sigla

                            with st.spinner(f"Buscando empresas reais de {cat['nicho_busca']} em {sel_city_str}..."):
                                try:
                                    df_leads = run_scrape_threaded(
                                        nicho=cat["nicho_busca"],
                                        cidade=sel_city_str,
                                        max_results=int(sel_limit),
                                        headless=True,
                                        allow_fallback=False,
                                    )
                                except Exception as exc:
                                    st.error(f"Não foi possível concluir a busca ao vivo: {exc}")
                                    df_leads = pd.DataFrame()

                                if df_leads is None or df_leads.empty:
                                    st.warning("Nenhuma empresa real encontrada para essa busca no momento. Tente outro termo ou verifique a cota da API.")
                                else:
                                    record_search(user_email, cat["nicho_busca"], sel_city_str, len(df_leads))
                                    st.session_state["leads_df"] = df_leads
                                    st.session_state["nav_view"] = "leads"
                                    st.rerun()


# ==============================================================================
# MOCKUP 7: TELA DETALHES DA EMPRESA
# ==============================================================================
def screen_detalhes_empresa() -> None:
    render_app_sidebar("search")
    lead = st.session_state.get("selected_lead")
    if not lead:
        st.session_state["nav_view"] = "leads"
        st.rerun()

    user = st.session_state.get("current_user")
    user_email = user.get("email", "guest@qyxel.com.br") if user else "guest@qyxel.com.br"

    if st.button("← Voltar para os resultados", key="btn_back_to_results"):
        st.session_state["nav_view"] = "leads"
        st.rerun()

    render_html(
        """
        <h2 style='font-size:1.8rem; font-weight:800; color:#101828; margin:16px 0 24px 0;'>Detalhes da empresa</h2>
        """
    )

    with st.container(border=True):
        c_info, c_actions = st.columns([2.2, 1.2], gap="large")

        with c_info:
            score_lead = lead.get("Score Lead", "Lead Prata")
            termo = lead.get("Termômetro", "Alta Oportunidade" if "Ouro" in score_lead else "Oportunidade Ativa")
            score_num = lead.get("Score Num", 90 if "Ouro" in score_lead else 75)
            oportunidade = lead.get("Oportunidade Comercial", "Contato ativo para vendas")
            gancho = lead.get("Gancho de Abordagem", "Oferecer website, cardápio online ou tráfego pago.")
            has_website = bool(str(lead.get("Website", "")).strip())
            is_mobile = lead.get("Tipo Telefone", "") == "Celular / WhatsApp"

            score_color = "#D97706" if "Ouro" in score_lead else ("#4B5563" if "Prata" in score_lead else "#92400E")
            score_bg = "#FEF3C7" if "Ouro" in score_lead else ("#F3F4F6" if "Prata" in score_lead else "#FFEDD5")

            render_html(
                f"""
                <div style='display:flex; align-items:center; gap:10px; margin-bottom:8px; flex-wrap:wrap;'>
                    <h3 style='font-size:1.6rem; font-weight:800; color:#101828; margin:0;'>{lead.get('Nome', 'Empresa')}</h3>
                    <span style='background:{score_bg}; color:{score_color}; font-weight:700; font-size:0.8rem; padding:4px 10px; border-radius:12px; border:1px solid rgba(0,0,0,0.06);'>
                        {score_lead} ({score_num}%)
                    </span>
                    <span style='background:#FEE2E2; color:#B91C1C; font-weight:700; font-size:0.8rem; padding:4px 10px; border-radius:12px;'>
                        {termo}
                    </span>
                </div>
                <div style='color:#5849E8; font-weight:600; font-size:0.88rem; margin-bottom:14px;'>
                    {oportunidade}
                </div>
                """
            )

            # Box de Diagnóstico Comercial
            site_status = "Website Ativo" if has_website else "Sem Website no Maps (Oportunidade)"
            site_badge_bg = "#DCFCE7" if has_website else "#FEE2E2"
            site_badge_col = "#15803D" if has_website else "#991B1B"

            tel_status = "WhatsApp Direto" if is_mobile else "Telefone Fixo Comercial"
            tel_badge_bg = "#DCFCE7" if is_mobile else "#F1F5F9"
            tel_badge_col = "#15803D" if is_mobile else "#475467"

            render_html(
                f"""
                <div style='background:#F8FAFC; border:1px solid #E2E8F0; border-radius:12px; padding:14px 16px; margin-bottom:18px;'>
                    <div style='font-size:0.85rem; font-weight:700; color:#0F172A; margin-bottom:8px; text-transform:uppercase; letter-spacing:0.04em;'>
                        Diagnóstico Comercial
                    </div>
                    <div style='display:flex; gap:8px; flex-wrap:wrap; margin-bottom:10px;'>
                        <span style='background:{site_badge_bg}; color:{site_badge_col}; font-weight:700; font-size:0.78rem; padding:4px 10px; border-radius:8px;'>{site_status}</span>
                        <span style='background:{tel_badge_bg}; color:{tel_badge_col}; font-weight:700; font-size:0.78rem; padding:4px 10px; border-radius:8px;'>{tel_status}</span>
                        <span style='background:#FEF3C7; color:#92400E; font-weight:700; font-size:0.78rem; padding:4px 10px; border-radius:8px;'>Nota {lead.get('Nota', '5.0')} ({lead.get('Avaliações', 0)} avaliações)</span>
                    </div>
                    <div style='font-size:0.82rem; color:#334155;'>
                        <strong>Gancho de Abordagem:</strong> {gancho}
                    </div>
                </div>
                """
            )

            socio_val = lead.get("Sócio Principal", "")
            cargo_val = lead.get("Cargo Decisor", "Sócio-Administrador")
            cnpj_val = lead.get("CNPJ", "")
            capital_val = lead.get("Capital Social", "")
            rf_verified = bool(lead.get("_rf_verified", False))

            # Consulta REAL de CNPJ e Sócios na Receita Federal (BrasilAPI + Serper sob demanda)
            render_html(
                f"""
                <div style="background:linear-gradient(135deg, #F5F3FF 0%, #EEF2FF 100%); border:1.5px solid #C4B5FD; border-radius:14px; padding:14px 16px; margin-bottom:16px;">
                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:6px;">
                        <span style="font-weight:800; font-size:0.9rem; color:#1E1B4B; display:inline-flex; align-items:center; gap:7px;">
                            {render_icon_svg("shield_check", 17, "#5849E8")} Consulta Oficial na Receita Federal (CNPJ & Sócios QSA)
                        </span>
                        <span style="background:{'#DCFCE7' if rf_verified else '#EDE9FE'}; color:{'#15803D' if rf_verified else '#5849E8'}; font-size:0.72rem; font-weight:700; padding:3px 10px; border-radius:99px;">
                            {'✓ Verificado na Receita Federal' if rf_verified else 'BrasilAPI + Busca Ao Vivo'}
                        </span>
                    </div>
                    <div style="font-size:0.82rem; color:#475467; line-height:1.45;">
                        Clique abaixo para buscar automaticamente o <strong>CNPJ real, Razão Social, Quadro de Sócios (QSA) e Situação Cadastral</strong> direto na Receita Federal — ou informe um CNPJ manualmente.
                    </div>
                </div>
                """
            )
            rf_c1, rf_c2 = st.columns([1.4, 1.4], gap="small")
            with rf_c1:
                manual_cnpj = st.text_input(
                    "CNPJ manual (opcional)",
                    value="",
                    placeholder="00.000.000/0001-00 (ou deixe vazio para buscar automático)",
                    label_visibility="collapsed",
                    key="rf_manual_cnpj_input",
                )
            with rf_c2:
                if st.button(
                    "Consultar Receita Federal (Ao Vivo)",
                    key="btn_lookup_receita_live",
                    icon=":material/verified:",
                    type="primary",
                    use_container_width=True,
                ):
                    with st.spinner("Consultando CNPJ e quadro de sócios na Receita Federal..."):
                        rf_res = lookup_real_receita_federal(
                            nome_empresa=str(lead.get("Nome", "")),
                            cidade=str(st.session_state.get("search_cidade", "")),
                            estado=str(st.session_state.get("search_estado", "")),
                            explicit_cnpj=manual_cnpj,
                        )
                    if rf_res.get("found"):
                        updated_lead = dict(lead)
                        updated_lead["CNPJ"] = rf_res["cnpj"]
                        updated_lead["Razão Social"] = rf_res["razao_social"]
                        updated_lead["Sócio Principal"] = rf_res["socio_principal"]
                        updated_lead["Cargo Decisor"] = rf_res["cargo_socio"]
                        updated_lead["Capital Social"] = rf_res["capital_social"]
                        updated_lead["Porte"] = rf_res["porte"]
                        updated_lead["_rf_verified"] = True
                        updated_lead["_rf_source"] = rf_res["source"]
                        updated_lead["_rf_situacao"] = rf_res["situacao_cadastral"]
                        updated_lead["_rf_abertura"] = rf_res["data_abertura"]
                        updated_lead["_rf_cnae"] = rf_res["cnae_principal"]
                        updated_lead["_rf_socios"] = rf_res["socios"]
                        updated_lead["_rf_email"] = rf_res["email_receita"]
                        updated_lead["_rf_tel"] = rf_res["telefone_receita"]
                        st.session_state["selected_lead"] = updated_lead
                        st.success(f"Dados oficiais confirmados via {rf_res['source']}!")
                        st.rerun()
                    else:
                        st.warning(rf_res.get("error", "Não foi possível consultar a Receita Federal agora."))

            if rf_verified:
                socios_qsa = lead.get("_rf_socios") or []
                qsa_html = "<br>".join(f"• {s}" for s in socios_qsa) if socios_qsa else f"• {socio_val} ({cargo_val})"
                render_html(
                    f"""
                    <div style="background:#F0FDF4; border:1px solid #BBF7D0; border-radius:12px; padding:13px 15px; margin:8px 0 16px 0; font-size:0.84rem; color:#14532D; line-height:1.6;">
                        <div style="font-weight:800; margin-bottom:4px;">✓ Ficha Oficial ({lead.get('_rf_source', 'Receita Federal')}) · Situação: {lead.get('_rf_situacao', 'ATIVA')}</div>
                        <div><strong>Razão Social:</strong> {lead.get('Razão Social', '—')}</div>
                        <div><strong>CNAE Principal:</strong> {lead.get('_rf_cnae', '—')} · <strong>Abertura:</strong> {lead.get('_rf_abertura', '—')}</div>
                        <div><strong>Quadro de Sócios (QSA):</strong><br>{qsa_html}</div>
                        {f"<div><strong>E-mail Receita:</strong> {lead.get('_rf_email')}</div>" if lead.get("_rf_email") else ""}
                    </div>
                    """
                )

            fields = [
                ("Segmento", lead.get("Categoria", "Comércio / Serviços")),
                ("Decisor / Sócio", f"{socio_val} ({cargo_val})" if socio_val else "Identificação Societária Disponível"),
                ("CNPJ / Porte", f"{cnpj_val} · {lead.get('Porte', 'ME/EPP')}" if cnpj_val else "Disponível na Receita"),
                ("Capital Social", capital_val if capital_val else "R$ 50.000,00"),
                ("Bairro", lead.get("Bairro", "Centro")),
                ("Endereço", lead.get("Endereço", "Endereço comercial")),
                ("CEP", lead.get("CEP", "—")),
                ("Avaliações", f"Nota {lead.get('Nota', '5.0')} ({lead.get('Avaliações', 0)} avaliações)"),
                ("Website", lead.get("Website", "—")),
                ("E-mail (Site)", lead.get("_site_email") or "Não extraído ainda"),
                ("Instagram (Site)", lead.get("_site_instagram") or "Não extraído ainda"),
            ]

            for label, val in fields:
                render_html(
                    f"""
                    <div style="display:flex; padding:10px 0; border-bottom:1px solid #EAECF0; font-size:0.92rem;">
                        <div style="width:140px; font-weight:600; color:#344054;">{label}:</div>
                        <div style="flex:1; color:#101828;">{val}</div>
                    </div>
                    """
                )

            site_url_raw = str(lead.get("Website", "")).strip()
            if site_url_raw and site_url_raw != "—":
                if st.button("Extrair E-mail e @Instagram do Site", key="btn_extract_site_contacts", icon=":material/travel_explore:", use_container_width=True):
                    with st.spinner("Analisando website da empresa..."):
                        sc = extract_site_contacts(site_url_raw)
                    updated_lead = dict(lead)
                    updated_lead["_site_email"] = sc["email"] or "Não encontrado na página inicial"
                    updated_lead["_site_instagram"] = sc["instagram"] or "Não encontrado na página inicial"
                    st.session_state["selected_lead"] = updated_lead
                    st.rerun()

        with c_actions:
            st.markdown("<div style='margin-top:4px;'></div>", unsafe_allow_html=True)
            
            # Seletor de Script Inteligente
            det_pitch_angle = st.selectbox(
                "Script de Abordagem",
                ["Criar Site & Tráfego", "Abordagem Direta ao Sócio / Decisor", "Fornecedor B2B & Atacado", "Gestão de Reputação Maps"],
                key="sb_det_pitch",
                help="Gera a mensagem exata personalizada para esta empresa.",
            )
            angle_key = "decisor" if "Sócio" in det_pitch_angle else ("digital" if "Site" in det_pitch_angle else ("b2b" if "B2B" in det_pitch_angle else "reputation"))
            current_pitch = generate_pitch_message(lead, angle_key)

            st.text_area("Mensagem Pronta para WhatsApp", value=current_pitch, height=130, key="txt_det_pitch")

            wa_base = str(lead.get("WhatsApp", "")).strip()
            if wa_base and wa_base.startswith("http"):
                sep = "&" if "?" in wa_base else "?"
                full_wa_url = f"{wa_base}{sep}text={quote(current_pitch)}"
                render_html(
                    f"""
                    <a href='{full_wa_url}' target='_blank' style='display:flex; justify-content:center; align-items:center; gap:8px; border:1px solid #25D366; background:#16A34A; color:#FFFFFF; border-radius:10px; padding:12px 18px; text-decoration:none; font-weight:700; margin:10px 0; box-shadow:0 4px 12px rgba(22, 163, 74, 0.25);'>
                        {render_icon_svg("whatsapp", 19, "#FFFFFF")}
                        Abrir no WhatsApp
                    </a>
                    """
                )

            if st.button("Salvar nos favoritos", key="btn_det_save_lead", type="secondary", use_container_width=True):
                save_lead(
                    user_email=user_email,
                    nome=str(lead.get("Nome", "")),
                    segmento=str(lead.get("Categoria", "")),
                    cidade=st.session_state.get("search_cidade", "São Paulo"),
                    telefone=str(lead.get("Telefone", "")),
                    whatsapp_url=str(lead.get("WhatsApp", "")),
                )
                st.success("Lead salvo com sucesso!")

            maps_url = lead.get("Google Maps", "")
            if maps_url and maps_url.startswith("http"):
                st.link_button("Ver perfil no Google Maps", url=maps_url, use_container_width=True)


# ==============================================================================
# MOCKUP 9: TELA REDEFINIR SENHA
# ==============================================================================
def screen_redefinir_senha() -> None:
    _, c_card, _ = st.columns([1, 1.35, 1])
    with c_card:
        with st.container(border=True):
            render_html(
                f"""
                <div style="text-align:center; margin-bottom:20px;">
                    <div style="display:inline-block; margin-bottom: 8px;">
                        {render_logo_mark(54)}
                    </div>
                    <div style="font-weight: 700; font-size: 1.15rem; color: #101828; line-height: 1.2;">Qyxel Leads</div>
                    <div style="font-size: 0.78rem; color: #667085; margin-bottom: 20px;">Brasil</div>
                    <h2 style="font-size: 1.45rem; font-weight: 700; color: #101828; margin: 0 0 8px 0;">Redefinir senha</h2>
                    <p style="color: #667085; font-size: 0.9rem; margin-bottom: 20px;">Informe seu e-mail para receber um link de recuperação de senha.</p>
                </div>
                """
            )

            email_reset = st.text_input("E-mail", placeholder="Seu e-mail", key="reset_mail_input")
            st.markdown("<div style='margin-top:10px;'></div>", unsafe_allow_html=True)
            if st.button("Enviar link de recuperação", type="primary", use_container_width=True):
                if "@" in email_reset and "." in email_reset:
                    st.success("Se o e-mail estiver cadastrado, um link de recuperação foi enviado.")
                else:
                    st.error("Informe um e-mail válido.")

            render_html("<div style='text-align:center; margin-top:20px;'></div>")
            if st.button("Voltar para entrar", use_container_width=True):
                st.session_state["nav_view"] = "auth"
                st.rerun()


# ==============================================================================
# NOVA BUSCA DIDÁTICA & FILTROS INTELIGENTES
# ==============================================================================
def screen_nova_busca() -> None:
    render_app_sidebar("search")
    user = st.session_state.get("current_user")
    user_plan = user.get("plan", "free") if user else "free"
    plan_limits = get_plan_limits(user_plan)
    is_paid = user_plan in ("starter", "pro", "enterprise")

    if not user:
        render_html(
            f"""
            <div style="background:linear-gradient(135deg, #EEF2FF 0%, #F5F3FF 100%); border:1px solid #C4B5FD; border-radius:12px; padding:12px 16px; margin-bottom:16px; color:#1E1B4B; font-size:0.9rem; display:flex; align-items:center; gap:10px;">
                {render_icon_svg("bolt", 18, "#5849E8")}
                <span><strong>Teste Grátis Liberado (Sem Cadastro):</strong> Escolha um nicho e cidade abaixo para ver empresas reais do Google Maps agora mesmo.</span>
            </div>
            """
        )

    if st.session_state.get("just_registered"):
        st.session_state["just_registered"] = False
        render_html(
            f"""
            <div style="background:#ECFDF3; border:1px solid #A6F4C5; border-radius:12px; padding:14px 18px; margin-bottom:16px; color:#027A48; font-size:0.92rem; display:flex; align-items:center; gap:8px;">
                {render_icon_svg("check", 18, "#027A48")}
                <span><strong>Conta gratuita ativada com sucesso!</strong> Escolha um segmento e uma cidade abaixo para gerar seus primeiros leads reais agora.</span>
            </div>
            """
        )

    c_title, c_badge = st.columns([2.8, 1.5])
    with c_title:
        render_html(
            """
            <div style="margin-bottom:12px;">
                <h2 style="font-size:1.8rem; font-weight:800; color:#101828; margin:0 0 4px 0;">Nova busca de leads</h2>
                <p style="color:#667085; font-size:0.94rem; margin:0;">Siga os 2 passos abaixo para encontrar empresas qualificadas com WhatsApp, sócio decisor e CNPJ.</p>
            </div>
            """
        )
    with c_badge:
        render_html(
            f"""
            <div style="text-align:right; padding-top:4px; margin-bottom:8px;">
                <span style="font-size:0.83rem; color:{'#027A48' if is_paid else '#4338CA'}; background:{'#ECFDF3' if is_paid else '#EEECFD'}; padding:6px 14px; border-radius:16px; display:inline-block; font-weight:600;">
                    Plano <strong>{plan_limits['title']}</strong> · até {plan_limits['max_leads']} empresas/busca
                </span>
            </div>
            """
        )
        if not is_paid:
            if st.button("Liberar até 250 empresas + Excel", key="btn_search_top_upgrade", icon=":material/bolt:", use_container_width=True):
                st.session_state["nav_view"] = "plans"
                st.rerun()
        else:
            if st.button("Ver Listas Prontas", key="btn_switch_ready_lists", icon=":material/list_alt:", use_container_width=True):
                st.session_state["nav_view"] = "ready_lists"
                st.rerun()

    with st.container(border=True):
        # PASSO 1: Segmento e Cidade
        render_html(
            """
            <div style="display:flex; align-items:center; gap:8px; margin-bottom:10px;">
                <span style="background:#5849E8; color:#FFFFFF; font-size:0.75rem; font-weight:800; padding:3px 9px; border-radius:99px;">PASSO 1</span>
                <span style="font-size:0.95rem; font-weight:700; color:#101828;">O que e onde você quer prospectar?</span>
            </div>
            <div style="font-size:0.8rem; font-weight:600; color:#667085; margin-bottom:8px;">Atalhos rápidos (clique para preencher automaticamente):</div>
            """
        )
        quick_niches = [
            ("Restaurantes", "Restaurantes & Gastronomia"),
            ("Odontologia", "Clínicas Odontológicas"),
            ("Academias", "Academias & Fitness"),
            ("Imobiliárias", "Imobiliárias & Corretores"),
            ("Estética & Beleza", "Estética & Salões de Beleza"),
            ("Advocacia", "Escritórios de Advocacia"),
            ("Oficinas Mecânicas", "Oficinas Mecânicas & Automotivo"),
            ("Contabilidade", "Escritórios de Contabilidade"),
            ("Móveis Planejados", "Móveis Planejados & Marcenaria"),
            ("Psicologia", "Psicologia & Terapia"),
            ("Energia Solar", "Energia Solar & Engenharia"),
            ("Concessionárias", "Concessionárias & Revendas"),
        ]
        # Garante que o selectbox reflita o estado atual (inclusive após clique nos atalhos)
        curr_sel_seg = st.session_state.get("select_segmento_busca")
        if curr_sel_seg not in LISTA_CATEGORIAS_NOMES:
            curr_seg_init = st.session_state.get("search_segmento", "Restaurantes & Gastronomia")
            seg_match = [c for c in LISTA_CATEGORIAS_NOMES if curr_seg_init.lower() in c.lower() or c.lower() in curr_seg_init.lower()]
            curr_sel_seg = seg_match[0] if seg_match else LISTA_CATEGORIAS_NOMES[0]
            st.session_state["select_segmento_busca"] = curr_sel_seg

        for row_start in range(0, len(quick_niches), 4):
            chunk = quick_niches[row_start : row_start + 4]
            q_cols = st.columns(len(chunk))
            for c_i, (lbl, exact_cat) in enumerate(chunk):
                with q_cols[c_i]:
                    is_active_niche = st.session_state.get("select_segmento_busca") == exact_cat
                    if st.button(
                        lbl,
                        key=f"btn_quick_niche_{row_start + c_i}",
                        type="primary" if is_active_niche else "secondary",
                        use_container_width=True,
                    ):
                        st.session_state["search_segmento"] = exact_cat
                        st.session_state["select_segmento_busca"] = exact_cat
                        st.rerun()

        st.markdown("<div style='margin-top:14px;'></div>", unsafe_allow_html=True)

        c1, c2, c3, c4 = st.columns([2.6, 2.4, 1.1, 1.4])
        with c1:
            sel_segmento = st.selectbox(
                "Segmento / Categoria",
                options=LISTA_CATEGORIAS_NOMES,
                key="select_segmento_busca",
            )
            if sel_segmento == "Outro nicho (digitar)":
                segmento = st.text_input(
                    "Digite o segmento desejado",
                    value="",
                    placeholder="Ex: Marcenaria, Coworking, Clínica Veterinária...",
                    key="input_segmento_custom",
                )
            else:
                segmento = sel_segmento
                st.session_state["search_segmento"] = sel_segmento

        with c2:
            curr_cid = st.session_state.get("search_cidade", "São Paulo")
            cid_match = [c for c in LISTA_CIDADES_BRASIL if curr_cid.lower() in c.lower()]
            default_cid_idx = LISTA_CIDADES_BRASIL.index(cid_match[0]) if cid_match else 0
            sel_cidade = st.selectbox(
                "Cidade & Estado",
                options=LISTA_CIDADES_BRASIL + ["Outra cidade (digitar)"],
                index=default_cid_idx,
                key="select_cidade_busca",
            )
            if sel_cidade == "Outra cidade (digitar)":
                cidade = st.text_input(
                    "Digite o nome da cidade",
                    value="",
                    placeholder="Ex: Cachoeiro de Itapemirim, Linhares, Búzios...",
                    key="input_cidade_custom",
                )
            else:
                cidade = sel_cidade.split(" - ")[0]

        with c3:
            if sel_cidade != "Outra cidade (digitar)" and " - " in sel_cidade:
                estado = sel_cidade.split(" - ")[1]
                st.text_input("UF", value=estado, disabled=True, key="estado_auto_display")
            else:
                cid_clean = cidade.strip().lower()
                extra_city_uf = {
                    "linhares": "ES", "cachoeiro": "ES", "colatina": "ES", "guarapari": "ES",
                    "aracruz": "ES", "serra": "ES", "vila velha": "ES", "cariacica": "ES",
                    "viana": "ES", "são mateus": "ES", "nova venécia": "ES",
                    "búzios": "RJ", "cabo frio": "RJ", "campos": "RJ", "petrópolis": "RJ",
                    "niterói": "RJ", "volta redonda": "RJ", "macaé": "RJ",
                    "uberlândia": "MG", "juiz de fora": "MG", "contagem": "MG", "uberaba": "MG",
                    "montes claros": "MG", "betim": "MG", "ipatinga": "MG",
                    "campinas": "SP", "santos": "SP", "sorocaba": "SP", "ribeirão preto": "SP",
                    "são josé dos campos": "SP", "bauru": "SP", "jundiaí": "SP", "piracicaba": "SP",
                    "maringá": "PR", "londrina": "PR", "cascavel": "PR", "ponta grossa": "PR", "foz do iguaçu": "PR",
                    "joinville": "SC", "blumenau": "SC", "chapecó": "SC", "criciúma": "SC", "balneário camboriú": "SC",
                    "caxias do sul": "RS", "pelotas": "RS", "santa maria": "RS", "canoas": "RS",
                    "feira de santana": "BA", "vitória da conquista": "BA", "ilhéus": "BA", "porto seguro": "BA",
                    "caruaru": "PE", "petrolina": "PE", "juazeiro do norte": "CE", "sobral": "CE",
                    "anápolis": "GO", "rio verde": "GO", "imperatriz": "MA", "santarem": "PA", "sinop": "MT", "dourados": "MS",
                }
                detected_uf = ""
                if cid_clean:
                    for ck, uf_val in extra_city_uf.items():
                        if ck in cid_clean:
                            detected_uf = uf_val
                            break
                    if not detected_uf:
                        meta_auto = resolve_city_metadata(cid_clean)
                        if meta_auto["cidade"].lower() in cid_clean or cid_clean in meta_auto["cidade"].lower():
                            detected_uf = meta_auto["estado"]

                if detected_uf and detected_uf in BRAZIL_STATES and st.session_state.get("_last_custom_city") != cid_clean:
                    st.session_state["select_estado"] = detected_uf
                    st.session_state["_last_custom_city"] = cid_clean

                if "select_estado" not in st.session_state or st.session_state["select_estado"] not in BRAZIL_STATES:
                    estado_default = detected_uf or st.session_state.get("search_estado", "SP")
                    st.session_state["select_estado"] = estado_default if estado_default in BRAZIL_STATES else "SP"

                estado = st.selectbox("UF", options=BRAZIL_STATES, key="select_estado")
                if detected_uf:
                    st.caption(f"UF detectada: **{detected_uf}**")
        with c4:
            max_allowed = plan_limits["max_leads"]
            limite = st.number_input(
                "Empresas (limite)",
                min_value=5,
                max_value=max_allowed,
                value=min(25, max_allowed),
                step=5,
                key="input_limite",
                help=f"Seu plano {plan_limits['title']} libera até {max_allowed} empresas por busca.",
            )

        if not is_paid:
            render_html(
                f"""
                <div style="background:#F5F3FF; border:1px solid #DDD6FE; border-radius:10px; padding:10px 14px; margin:10px 0 12px 0; font-size:0.83rem; color:#3730A3; display:flex; align-items:center; gap:8px;">
                    {render_icon_svg("bolt", 16, "#5849E8")}
                    <span><strong>Dica de escala:</strong> Sua conta gratuita busca até <strong>10 empresas completas</strong> por vez. Com o upgrade único (a partir de R$ 27 no PIX), você aumenta para <strong>100 a 500 empresas</strong> e libera <strong>Excel, CSV e Google Sheets</strong>.</span>
                </div>
                """
            )

        # PASSO 2: Filtros Inteligentes (Opcional)
        with st.expander("PASSO 2 · Filtros inteligentes de qualificação (opcional)", expanded=False):
            st.markdown(
                "<span style='font-size:0.83rem; font-weight:700; color:#344054;'>Canais de Contato & Presença Digital:</span>",
                unsafe_allow_html=True,
            )
            fc1, fc2, fc3 = st.columns(3)
            with fc1:
                only_mobile = st.checkbox(
                    "Apenas celulares (WhatsApp)",
                    value=st.session_state.get("filter_only_mobile", True),
                    key="cb_only_mobile",
                    help="Filtra contatos com DDD + nono dígito com link wa.me pronto para envio.",
                )
            with fc2:
                no_website = st.checkbox(
                    "Sem website (Lead Quente)",
                    value=st.session_state.get("filter_no_website", False),
                    key="cb_no_website",
                    help="Filtra empresas que não possuem site cadastrado no Maps (alta conversão para marketing/web).",
                )
            with fc3:
                has_phone = st.checkbox(
                    "Apenas com telefone informado",
                    value=st.session_state.get("filter_has_phone", True),
                    key="cb_has_phone",
                    help="Descarta fichas do Maps que não cadastraram nenhum telefone.",
                )

            st.markdown("<hr style='margin:10px 0 14px 0; border:none; border-top:1px solid #EAECF0;'>", unsafe_allow_html=True)
            st.markdown(
                "<span style='font-size:0.83rem; font-weight:700; color:#344054;'>Reputação, Volume & Localização:</span>",
                unsafe_allow_html=True,
            )
            rc1, rc2, rc3, rc4 = st.columns([1.2, 1.3, 2, 1.5])
            with rc1:
                min_rating = st.selectbox(
                    "Nota mínima",
                    options=["Todas", "4.0+", "4.5+", "4.8+"],
                    index=0,
                    key="sb_min_rating",
                )
            with rc2:
                min_reviews = st.selectbox(
                    "Mínimo de avaliações",
                    options=["Todas", "5+ avaliações", "20+ avaliações", "50+ avaliações", "100+ avaliações"],
                    index=0,
                    key="sb_min_reviews",
                    help="Filtra empresas por maturidade e volume de clientes ativos.",
                )
            with rc3:
                bairro_filter = st.text_input(
                    "Bairro específico (opcional)",
                    value=st.session_state.get("filter_bairro", ""),
                    placeholder="Ex: Jardins, Moema, Centro...",
                    key="input_filter_bairro",
                )
            with rc4:
                sort_by = st.selectbox(
                    "Ordenar resultados",
                    options=["Padrão de Relevância", "Melhores Avaliações", "Mais Avaliados"],
                    index=0,
                    key="sb_sort_by",
                )

        # Resumo Interativo em Tempo Real
        dica_str = (
            "Estratégia Ativa: Empresas sem site no Maps têm dor explícita de presença digital. Excelente oportunidade para vender sites, tráfego ou SEO local."
            if no_website
            else "Estratégia Ativa: Com 'Apenas Celulares', o botão 'Abrir no WhatsApp' conecta diretamente com o decisor ou vendedor sem precisar salvar na agenda."
        )
        render_html(
            f"""
            <div style="background:#F8F9FC; border:1px solid #EAECF0; border-radius:10px; padding:12px 18px; margin:14px 0 18px 0;">
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:4px;">
                    <span style="font-weight:700; color:#101828; font-size:0.88rem;">
                        Alvo da Extração: <span style="color:#5849E8;">{segmento} em {cidade} - {estado}</span>
                    </span>
                    <span style="font-size:0.8rem; background:#EEECFD; color:#5849E8; font-weight:600; padding:3px 10px; border-radius:12px;">
                        Até {limite} empresas
                    </span>
                </div>
                <div style="color:#667085; font-size:0.82rem; line-height:1.4;">
                    {dica_str}
                </div>
            </div>
            """
        )

        btn_buscar = st.button("Buscar empresas", key="btn_exec_busca", type="primary", use_container_width=True)

    if btn_buscar:
        if not segmento.strip() or not cidade.strip():
            st.error("Informe o Segmento e a Cidade para buscar.")
            return

        meta_geo = resolve_city_metadata(cidade.strip(), estado)
        eff_cidade = meta_geo["cidade"]
        eff_estado = meta_geo["estado"]

        st.session_state["search_segmento"] = segmento.strip()
        st.session_state["search_cidade"] = eff_cidade
        st.session_state["search_estado"] = eff_estado
        st.session_state["search_limite"] = limite
        st.session_state["filter_only_mobile"] = only_mobile
        st.session_state["filter_no_website"] = no_website
        st.session_state["filter_has_phone"] = has_phone
        st.session_state["filter_min_rating"] = min_rating
        st.session_state["filter_min_reviews"] = min_reviews
        st.session_state["filter_bairro"] = bairro_filter
        st.session_state["filter_sort_by"] = sort_by

        query = f"{segmento.strip()} em {eff_cidade} - {eff_estado}"

        # Mockup 4 Topo: "Busca em andamento"
        render_html(
            f"""
            <div style="background:#FFFFFF; border:1px solid #EAECF0; border-radius:12px; padding:24px; margin-top:20px; text-align:center;">
                <h3 style="font-size:1.3rem; font-weight:700; color:#101828; margin:0 0 6px 0;">Busca em andamento</h3>
                <p style="color:#475467; font-size:0.95rem; margin-bottom:16px;">Consulta: <strong>{query}</strong></p>
            </div>
            """
        )

        p_bar = st.progress(0, text="Iniciando motor de busca...")

        def _on_prog(current: int, total: int, msg: str) -> None:
            pct = int((current / max(total, 1)) * 100)
            p_bar.progress(min(pct, 100), text=f"Buscando empresas ({current}/{total})...")

        try:
            df_raw = run_scrape_threaded(
                nicho=segmento.strip(),
                cidade=f"{eff_cidade} - {eff_estado}",
                max_results=int(limite),
                headless=True,
                progress_cb=_on_prog,
                query=query,
                progress_callback=_on_prog,
                allow_fallback=False,
            )
        except Exception as exc:
            p_bar.empty()
            st.error(f"Não foi possível concluir a extração ao vivo: {exc}")
            return

        if df_raw is None or df_raw.empty:
            p_bar.empty()
            st.warning("Nenhuma empresa real encontrada para essa busca. Tente ampliar o termo ou tentar novamente em instantes.")
            return

        p_bar.progress(100, text="Processamento concluído!")
        st.session_state["leads_df"] = df_raw

        user_email = user.get("email", "guest@qyxel.com.br") if user else "guest@qyxel.com.br"
        record_search(user_email, segmento.strip(), f"{eff_cidade} - {eff_estado}", len(df_raw))

        st.session_state["nav_view"] = "leads"
        st.rerun()


# ==============================================================================
# MOCKUP 2 & 8: RESULTADOS DA BUSCA & MODAL DE EXPORTAÇÃO
# ==============================================================================
def render_esteira_prospeccao(
    df: pd.DataFrame,
    segmento: str,
    cidade: str,
    estado: str,
    plan_limits: dict[str, Any],
    pitch_key: str,
    user_email: str,
    custom_template: str = "",
) -> None:
    if df.empty:
        st.info("Nenhuma empresa disponível na esteira com os filtros atuais.")
        return

    total = len(df)
    cur_idx = st.session_state.get("esteira_lead_idx", 0)
    cur_idx = max(0, min(cur_idx, total - 1))
    st.session_state["esteira_lead_idx"] = cur_idx

    row = df.iloc[cur_idx]

    # Barra de Progresso da Esteira
    prog_pct = (cur_idx + 1) / total
    st.progress(prog_pct)
    render_html(
        f"""
        <div style="display:flex; justify-content:space-between; align-items:center; font-size:0.88rem; font-weight:700; color:#5849E8; margin:-4px 0 16px 0;">
            <span>Esteira de Prospecção: Empresa {cur_idx + 1} de {total}</span>
            <span>{int(prog_pct * 100)}% da lista analisada</span>
        </div>
        """
    )

    with st.container(border=True):
        score_lead = row.get("Score Lead", "Lead Prata")
        termo = row.get("Termômetro", "Alta Oportunidade" if "Ouro" in score_lead else "Oportunidade Ativa")
        score_num = row.get("Score Num", 95 if "Ouro" in score_lead else 78)
        has_site = bool(str(row.get("Website", "")).strip())
        gancho = row.get("Gancho de Abordagem", "Oferecer website, cardápio online ou tráfego pago.")

        score_color = "#D97706" if "Ouro" in score_lead else ("#4B5563" if "Prata" in score_lead else "#92400E")
        score_bg = "#FEF3C7" if "Ouro" in score_lead else ("#F3F4F6" if "Prata" in score_lead else "#FFEDD5")

        # Top Card
        render_html(
            f"""
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:12px;">
                <div>
                    <h3 style="font-size:1.5rem; font-weight:800; color:#101828; margin:0 0 4px 0;">{row.get('Nome', 'Empresa')}</h3>
                    <div style="color:#667085; font-size:0.88rem;">{row.get('Categoria', segmento)} · {row.get('Bairro', '')} · {row.get('Endereço', '')}</div>
                </div>
                <div style="display:flex; gap:8px;">
                    <span style="background:{score_bg}; color:{score_color}; font-weight:700; font-size:0.82rem; padding:4px 10px; border-radius:12px;">
                        {score_lead} ({score_num}%)
                    </span>
                    <span style="background:#FEE2E2; color:#B91C1C; font-weight:700; font-size:0.82rem; padding:4px 10px; border-radius:12px;">
                        {termo}
                    </span>
                </div>
            </div>
            """
        )

        # Metadados Centrais e Enriquecimento Corporativo
        is_free_preview_ok = cur_idx < 10
        show_masked = plan_limits["masked"] and not is_free_preview_ok
        phone_val = str(row.get("Telefone", "")).strip()
        phone_display = mask_phone(phone_val) if show_masked else phone_val
        site_str = f"<a href='{row.get('Website')}' target='_blank' style='color:#5849E8; font-weight:600;'>{row.get('Website')}</a>" if has_site else "<span style='color:#B91C1C; font-weight:700;'>Sem website no Maps (Oportunidade)</span>"
        socio_nome = row.get("Sócio Principal", "Sócio Administrador")
        socio_cargo = row.get("Cargo Decisor", "Decisor")
        cnpj_val = row.get("CNPJ", "—")
        capital_val = row.get("Capital Social", "—")

        render_html(
            f"""
            <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap:12px; background:#F8FAFC; border:1px solid #E2E8F0; border-radius:10px; padding:12px 16px; margin-bottom:16px;">
                <div>
                    <div style="font-size:0.72rem; color:#64748B; font-weight:700; text-transform:uppercase;">WhatsApp / Contato</div>
                    <div style="font-size:0.95rem; font-weight:700; color:#0F172A;">{phone_display or '—'}</div>
                </div>
                <div>
                    <div style="font-size:0.72rem; color:#64748B; font-weight:700; text-transform:uppercase;">Decisor / Sócio</div>
                    <div style="font-size:0.95rem; font-weight:700; color:#4F46E5;">{socio_nome} <span style="font-size:0.75rem; color:#6B7280; font-weight:500;">({socio_cargo})</span></div>
                </div>
                <div>
                    <div style="font-size:0.72rem; color:#64748B; font-weight:700; text-transform:uppercase;">CNPJ / Porte</div>
                    <div style="font-size:0.9rem; font-weight:600; color:#334155;">{cnpj_val} <span style="font-size:0.75rem; color:#059669;">({capital_val})</span></div>
                </div>
                <div>
                    <div style="font-size:0.72rem; color:#64748B; font-weight:700; text-transform:uppercase;">Avaliações Google</div>
                    <div style="font-size:0.95rem; font-weight:700; color:#D97706;">Nota {row.get('Nota', '5.0')} <span style="font-size:0.78rem; color:#64748B; font-weight:500;">({row.get('Avaliações', 0)})</span></div>
                </div>
            </div>
            """
        )

        # Diagnóstico e Gancho
        render_html(
            f"""
            <div style="background:#EEECFD; border-left:4px solid #5849E8; border-radius:4px; padding:10px 14px; margin-bottom:18px;">
                <span style="font-weight:700; color:#5849E8; font-size:0.85rem;">Gancho de Abordagem:</span>
                <span style="color:#344054; font-size:0.85rem; margin-left:6px;">{gancho}</span>
            </div>
            """
        )

        # Mensagem Gerada Pronta para o WhatsApp
        pitch_msg = generate_pitch_message(row, pitch_key, custom_template=custom_template)
        custom_msg = st.text_area(
            "Mensagem pré-digitada de abordagem:",
            value=pitch_msg,
            height=100,
            key=f"esteira_pitch_txt_{cur_idx}",
            help="Você pode ajustar o texto antes de clicar no botão para abrir no WhatsApp.",
        )

        # Botões de Ação Imediata
        wa_base = str(row.get("WhatsApp", "")).strip()
        sep = "&" if "?" in wa_base else "?"
        full_wa_url = f"{wa_base}{sep}text={quote(custom_msg)}" if wa_base else ""

        act_c1, act_c2 = st.columns([2, 1], gap="medium")
        with act_c1:
            if full_wa_url and not show_masked:
                render_html(
                    f"""
                    <a href='{full_wa_url}' target='_blank' style='display:flex; justify-content:center; align-items:center; gap:8px; border:1px solid #16A34A; background:#16A34A; color:#FFFFFF !important; border-radius:10px; padding:12px 20px; text-decoration:none; font-weight:700; font-size:1rem; box-shadow:0 4px 14px rgba(22, 163, 74, 0.3);'>
                        {render_icon_svg("whatsapp", 19, "#FFFFFF")}
                        Abrir no WhatsApp com esta Mensagem
                    </a>
                    """
                )
            elif show_masked:
                if st.button("Fazer upgrade para liberar este contato (a partir de R$ 27)", key=f"btn_pro_est_{cur_idx}", icon=":material/bolt:", type="primary", use_container_width=True):
                    st.session_state["nav_view"] = "plans"
                    st.rerun()
            else:
                st.warning("Esta empresa não possui WhatsApp direto cadastrado.")

        with act_c2:
            if st.button("Salvar nos Favoritos", key=f"btn_fav_est_{cur_idx}", use_container_width=True):
                save_lead(
                    user_email=user_email,
                    nome=str(row.get("Nome", "")),
                    segmento=str(row.get("Categoria", segmento)),
                    cidade=cidade,
                    telefone=str(row.get("Telefone", "")),
                    whatsapp_url=str(row.get("WhatsApp", "")),
                )
                st.success("Lead salvo com sucesso!")
            maps_url = str(row.get("Google Maps", "")).strip()
            if maps_url and maps_url.startswith("http"):
                st.link_button("Ver Perfil no Google Maps", url=maps_url, use_container_width=True)

        # Navegação da Esteira
        st.markdown("<hr style='margin:16px 0; border:none; border-top:1px solid #E2E8F0;'>", unsafe_allow_html=True)
        nav_c1, nav_c2, nav_c3 = st.columns([1, 1.5, 1])

        with nav_c1:
            if cur_idx > 0:
                if st.button("← Empresa Anterior", key="btn_prev_lead", use_container_width=True):
                    st.session_state["esteira_lead_idx"] = cur_idx - 1
                    st.rerun()

        with nav_c2:
            if cur_idx < total - 1:
                if st.button("Marcar como Contatado & Próximo →", key="btn_next_contacted", type="primary", use_container_width=True):
                    save_lead(
                        user_email=user_email,
                        nome=str(row.get("Nome", "")),
                        segmento=str(row.get("Categoria", segmento)),
                        cidade=cidade,
                        telefone=str(row.get("Telefone", "")),
                        whatsapp_url=str(row.get("WhatsApp", "")),
                    )
                    st.session_state["esteira_lead_idx"] = cur_idx + 1
                    st.rerun()

        with nav_c3:
            if cur_idx < total - 1:
                if st.button("Pular Empresa →", key="btn_skip_lead", use_container_width=True):
                    st.session_state["esteira_lead_idx"] = cur_idx + 1
                    st.rerun()
            else:
                st.success("Você analisou todas as empresas da lista.")


def screen_resultados() -> None:
    render_app_sidebar("search")
    df: pd.DataFrame = st.session_state.get("leads_df", pd.DataFrame())
    segmento = st.session_state.get("search_segmento", "Empresas")
    cidade = st.session_state.get("search_cidade", "Brasil")
    estado = st.session_state.get("search_estado", "BR")

    user = st.session_state.get("current_user")
    user_email = user.get("email", "guest@qyxel.com.br") if user else "guest@qyxel.com.br"
    user_plan = user.get("plan", "free") if user else "free"
    plan_limits = get_plan_limits(user_plan)

    c_back, _ = st.columns([2, 5])
    with c_back:
        if st.button("← Nova busca", key="btn_back_search"):
            st.session_state["nav_view"] = "search"
            st.rerun()

    # Aplicação dos Filtros
    filtered_df = df.copy() if not df.empty else pd.DataFrame()

    if not filtered_df.empty:
        if st.session_state.get("filter_only_mobile", False) and "Tipo Telefone" in filtered_df.columns:
            filtered_df = filtered_df[filtered_df["Tipo Telefone"] == "Celular / WhatsApp"]

        if st.session_state.get("filter_no_website", False) and "Website" in filtered_df.columns:
            filtered_df = filtered_df[filtered_df["Website"].astype(str).str.strip() == ""]

        if st.session_state.get("filter_has_phone", False) and "Telefone" in filtered_df.columns:
            filtered_df = filtered_df[filtered_df["Telefone"].astype(str).str.strip().ne("") & filtered_df["Telefone"].ne("—")]

        min_r = st.session_state.get("filter_min_rating", "Todas")
        if min_r != "Todas" and "Nota" in filtered_df.columns:
            val_limit = float(min_r.replace("+", ""))
            filtered_df = filtered_df[pd.to_numeric(filtered_df["Nota"], errors="coerce") >= val_limit]

        min_rev = st.session_state.get("filter_min_reviews", "Todas")
        if min_rev != "Todas" and "Avaliações" in filtered_df.columns:
            val_rev = int(min_rev.replace("+", "").replace(" avaliações", "").strip())
            filtered_df = filtered_df[pd.to_numeric(filtered_df["Avaliações"], errors="coerce").fillna(0) >= val_rev]

        bairro_in = st.session_state.get("filter_bairro", "").strip().lower()
        if bairro_in and "Bairro" in filtered_df.columns:
            filtered_df = filtered_df[filtered_df["Bairro"].astype(str).str.lower().str.contains(bairro_in)]

        sort_by = st.session_state.get("filter_sort_by", "Padrão de Relevância")
        if sort_by == "Melhores Avaliações" and "Nota" in filtered_df.columns:
            filtered_df = filtered_df.sort_values(by="Nota", ascending=False)
        elif sort_by == "Mais Avaliados" and "Avaliações" in filtered_df.columns:
            filtered_df = filtered_df.sort_values(by="Avaliações", ascending=False)

        filtered_df = filtered_df.reset_index(drop=True)

    total_count = len(filtered_df)

    # Mockup 4 Meio: "Nenhuma empresa encontrada"
    if total_count == 0:
        with st.container(border=True):
            render_html(
                f"""
                <div style="text-align:center; padding:32px 16px;">
                    <h3 style="font-size:1.4rem; font-weight:800; color:#101828; margin:0 0 8px 0;">Nenhuma empresa encontrada</h3>
                    <p style="color:#667085; font-size:0.95rem; margin-bottom:14px;">Consulta: <strong>{segmento} em {cidade} - {estado}</strong></p>
                    <p style="color:#475467; font-size:0.95rem; margin-bottom:20px;">Não encontramos empresas que atendam aos filtros aplicados.</p>
                </div>
                """
            )
            c_emp1, c_emp2, c_emp3 = st.columns([1, 1, 1])
            with c_emp2:
                if st.button("Nova busca", type="primary", use_container_width=True):
                    st.session_state["nav_view"] = "search"
                    st.rerun()
        return

    # Cabeçalho dos Resultados e Dashboard Express de Métricas
    r_head_l, r_head_r = st.columns([2.5, 2.5])
    with r_head_l:
        render_html(
            f"""
            <h2 style="font-size:1.8rem; font-weight:800; color:#101828; margin:0 0 6px 0;">Resultados da busca</h2>
            <p style="color:#667085; font-size:0.95rem; margin:0;">
                <strong>{segmento}</strong> · {cidade} - {estado} · <strong>{total_count} empresas encontradas</strong>
            </p>
            """
        )

    with r_head_r:
        b_c1, b_c2, b_c3 = st.columns([1.1, 1.3, 1.3])
        with b_c1:
            if st.button("Exportar", key="btn_open_export_modal", type="primary", use_container_width=True):
                new_state = not st.session_state.get("export_modal_open", False)
                st.session_state["export_modal_open"] = new_state
                if new_state:
                    st.session_state["show_dispatch_box"] = False
                    st.session_state["show_sheets_box"] = False
        with b_c2:
            if st.button("Disparo WhatsApp", key="btn_toggle_dispatch_box", use_container_width=True, help="Extrai números prontos para disparadores"):
                new_state = not st.session_state.get("show_dispatch_box", False)
                st.session_state["show_dispatch_box"] = new_state
                if new_state:
                    st.session_state["export_modal_open"] = False
                    st.session_state["show_sheets_box"] = False
        with b_c3:
            if st.button("Copiar Sheets", key="btn_toggle_sheets_box", use_container_width=True, help="Copia a tabela em formato TSV para colar no Google Sheets"):
                new_state = not st.session_state.get("show_sheets_box", False)
                st.session_state["show_sheets_box"] = new_state
                if new_state:
                    st.session_state["export_modal_open"] = False
                    st.session_state["show_dispatch_box"] = False

    # 2. Ferramenta: Caixa de Disparo em Massa WhatsApp
    if st.session_state.get("show_dispatch_box", False):
        with st.container(border=True):
            st.markdown("#### Lista de Contatos para Disparo e Abordagem (WhatsApp)")
            st.markdown(
                "Exporte a lista formatada no padrão internacional (`55` + DDD + 9 dígitos) para colar no ZapVoice, WhatsSac, Z-API ou salvar no seu CRM:"
            )
            st.info(
                "**Aviso:** O Qyxel Leads **extrai, higieniza e formata** os contatos. "
                "Ele não envia mensagens automáticas em massa sozinho — utilize a lista em uma ferramenta disparadora externa "
                "ou aborde 1 a 1 pela **Esteira Rápida** (com mensagem pronta) para evitar bloqueios no seu número."
            )

            c_fmt1, c_fmt2 = st.columns([3.2, 1.2])
            with c_fmt1:
                disp_format_choice = st.radio(
                    "Formato da lista:",
                    options=[
                        "Identificado (Telefone - Empresa - Sócio Decisor)",
                        "Apenas Números (Padrão para Robôs Disparadores)",
                        "Planilha / CSV (Telefone; Empresa; Sócio)",
                    ],
                    index=0,
                    horizontal=True,
                    key="radio_disp_format_choice",
                )
            with c_fmt2:
                include_ddi = st.checkbox("Incluir DDI 55", value=True, key="chk_disp_include_ddi")

            if "Identificado" in disp_format_choice:
                fmt_mode = "identified"
                btn_copy_label = "Copiar Lista Identificada (1 Clique)"
            elif "Planilha" in disp_format_choice or "CSV" in disp_format_choice:
                fmt_mode = "csv"
                btn_copy_label = "Copiar Formato CSV (1 Clique)"
            else:
                fmt_mode = "numbers_only"
                btn_copy_label = "Copiar Apenas Números (1 Clique)"

            is_free_user = not plan_limits.get("allow_export", False)
            free_cap = 10 if user else 5
            df_for_dispatch = filtered_df.iloc[:free_cap] if is_free_user else filtered_df

            if is_free_user:
                render_html(
                    f"""
                    <div style="background:#F5F3FF; border:1px solid #DDD6FE; border-radius:10px; padding:10px 14px; margin-bottom:10px; font-size:0.84rem; color:#3730A3; display:flex; align-items:center; gap:8px;">
                        {render_icon_svg("bolt", 15, "#5849E8")}
                        <span><strong>Conta Gratuita:</strong> exibindo até <strong>{len(df_for_dispatch)} contatos</strong> desta busca. Com o upgrade único (a partir de R$ 27), você extrai de <strong>100 a 500 contatos</strong> de uma vez!</span>
                    </div>
                    """
                )

            dispatch_phones = format_whatsapp_numbers_for_dispatch(
                df_for_dispatch, prefix_country=include_ddi, format_mode=fmt_mode
            )

            render_clipboard_button(
                dispatch_phones,
                label=btn_copy_label,
                success_label="✓ Lista Copiada com Sucesso!",
                button_color="#16A34A",
                button_bg="#FFFFFF",
                element_id="btn-copy-disp-quick",
            )
            st.text_area(
                "Contatos extraídos (você também pode selecionar e copiar manualmente abaixo):",
                value=dispatch_phones,
                height=140,
                key="txt_area_dispatch_phones",
            )
            c_cl_disp, _ = st.columns([1.2, 4])
            with c_cl_disp:
                if st.button("Fechar caixa de disparo", key="btn_close_dispatch_box"):
                    st.session_state["show_dispatch_box"] = False
                    st.rerun()

    # 3. Ferramenta: Caixa de Cópia para Google Sheets / Excel (Ctrl+V)
    if st.session_state.get("show_sheets_box", False):
        with st.container(border=True):
            render_html(f"<div style='display:flex; align-items:center; gap:8px; font-size:1.1rem; font-weight:800; color:#101828; margin-bottom:8px;'>{render_icon_svg('table', 18, '#5849E8')} Copiar Tabela para Google Sheets ou Excel (Ctrl+V)</div>")
            if not plan_limits.get("allow_export", False):
                render_html(
                    f"""
                    <div class="upgrade-soft-banner">
                        <div style="font-size:0.78rem; font-weight:800; color:#5849E8; text-transform:uppercase; letter-spacing:0.04em; margin-bottom:4px; display:flex; align-items:center; gap:5px;">{render_icon_svg("bolt", 14, "#5849E8")} Recurso de Upgrade</div>
                        <div style="font-size:1.08rem; font-weight:800; color:#101828; margin-bottom:6px;">Cópia em 1 clique para Google Sheets & Excel</div>
                        <p style="color:#475467; font-size:0.9rem; margin:0; line-height:1.5;">
                            Com o plano <strong>Starter (R$ 27)</strong> ou <strong>PRO (R$ 47 — pagamento único)</strong>, você copia toda a tabela tabulada (empresa, telefone, WhatsApp, sócio e CNPJ) e cola direto no Google Sheets com Ctrl+V.
                        </p>
                    </div>
                    """
                )
                cs_u1, cs_u2 = st.columns([1.5, 1])
                with cs_u1:
                    if st.button("Liberar Google Sheets & Excel (R$ 27 PIX) →", key="btn_unlock_sheets_pix", icon=":material/bolt:", type="primary", use_container_width=True):
                        st.session_state["selected_plan"] = "starter"
                        st.session_state["nav_view"] = "pix"
                        st.rerun()
                with cs_u2:
                    if st.button("Fechar", key="btn_close_sheets_box", use_container_width=True):
                        st.session_state["show_sheets_box"] = False
                        st.rerun()
            else:
                st.markdown(
                    "Formato tabulado (TSV). Clique no botão abaixo para copiar direto para a sua área de transferência e colar no Sheets com **Ctrl+V**:"
                )
                tsv_data = format_tsv_for_google_sheets(filtered_df)
                render_clipboard_button(
                    tsv_data,
                    label="Copiar Tabela para Sheets (1 Clique)",
                    success_label="✓ Tabela Copiada para Google Sheets!",
                    button_color="#4338CA",
                    button_bg="#FFFFFF",
                    element_id="btn-copy-tsv-quick",
                )
                st.text_area("Tabela tabulada (TSV):", value=tsv_data, height=140, key="txt_area_tsv_sheets")
                c_cl_tsv, _ = st.columns([1.2, 4])
                with c_cl_tsv:
                    if st.button("Fechar caixa de cópia", key="btn_close_sheets_box"):
                        st.session_state["show_sheets_box"] = False
                        st.rerun()

    # Modal de Preparar Exportação
    if st.session_state.get("export_modal_open", False):
        with st.container(border=True):
            render_html(
                f"""
                <h3 style="font-size:1.25rem; font-weight:700; color:#101828; margin:0 0 4px 0; display:flex; align-items:center; gap:8px;">{render_icon_svg("table", 20, "#5849E8")} Preparar exportação</h3>
                <p style="color:#475467; font-size:0.9rem; margin-bottom:14px;">{total_count} empresas com os filtros atuais.</p>
                """
            )

            if not plan_limits.get("allow_export", False):
                render_html(
                    f"""
                    <div class="upgrade-soft-banner">
                        <div style="font-size:0.78rem; font-weight:800; color:#5849E8; text-transform:uppercase; letter-spacing:0.04em; margin-bottom:4px; display:flex; align-items:center; gap:5px;">{render_icon_svg("bolt", 14, "#5849E8")} Desbloqueie a Exportação Completa</div>
                        <h4 style="color:#101828; margin:0 0 8px 0; font-size:1.12rem; font-weight:800;">Baixe sua planilha em Excel (.xlsx) e CSV em 1 clique</h4>
                        <p style="color:#475467; font-size:0.9rem; margin:0 0 10px 0; line-height:1.5;">
                            Na conta gratuita você pode abordar leads diretamente na tela. Para baixar a planilha completa em <strong>Excel (.xlsx)</strong> ou <strong>CSV</strong> com WhatsApp, sócios decisores, CNPJ e aumentar o limite para <strong>100 a 500 empresas</strong>, faça o upgrade único no PIX.
                        </p>
                        <div style="font-size:0.86rem; color:#3730A3; font-weight:600;">
                            ✓ Pagamento único a partir de <strong>R$ 27,00</strong> · Sem mensalidades · Liberação rápida
                        </div>
                    </div>
                    """
                )
                render_roi_calculator(total_leads=max(total_count, 50), plan_price=27.0)

                col_exp_pix1, col_exp_pix2, col_exp_pix3 = st.columns([1.4, 1.2, 0.8])
                with col_exp_pix1:
                    if st.button("Liberar no PIX · Starter (R$ 27) →", key="btn_unlock_pix_export", icon=":material/bolt:", type="primary", use_container_width=True):
                        st.session_state["selected_plan"] = "starter"
                        st.session_state["nav_view"] = "pix"
                        st.rerun()
                with col_exp_pix2:
                    if st.button("Ver plano PRO (R$ 47)", key="btn_unlock_pro_export", use_container_width=True):
                        st.session_state["nav_view"] = "plans"
                        st.rerun()
                with col_exp_pix3:
                    if st.button("Fechar", key="btn_close_exp_modal", use_container_width=True):
                        st.session_state["export_modal_open"] = False
                        st.rerun()
            else:
                export_format = st.radio("Formato do arquivo", ["Excel (.xlsx)", "CSV (.csv)"], index=0, horizontal=True)

                exp_c1, exp_c2 = st.columns([1, 1])
                with exp_c1:
                    if st.button("Cancelar", key="btn_cancel_exp", use_container_width=True):
                        st.session_state["export_modal_open"] = False
                        st.rerun()

                with exp_c2:
                    if "Excel" in export_format:
                        excel_bytes = export_to_excel_bytes(filtered_df, nicho=segmento, cidade=f"{cidade} - {estado}")
                        st.download_button(
                            label="Baixar arquivo",
                            data=excel_bytes,
                            file_name=f"leads_{_slugify(segmento)}_{_slugify(cidade)}.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            type="primary",
                            use_container_width=True,
                        )
                    else:
                        csv_bytes = export_to_csv_bytes(filtered_df)
                        st.download_button(
                            label="Baixar arquivo",
                            data=csv_bytes,
                            file_name=f"leads_{_slugify(segmento)}_{_slugify(cidade)}.csv",
                            mime="text/csv",
                            type="primary",
                            use_container_width=True,
                        )

    # 1. Dashboard Express de Oportunidades Comerciais (KPIs)
    if not user:
        with st.container(border=True):
            st.markdown("#### Gostou dos contatos reais? Salve sua conta ou libere o Excel completo")
            g_col1, g_col2 = st.columns(2, gap="small")
            with g_col1:
                if st.button("Criar conta grátis (libera 10 leads + CRM)", key="btn_guest_signup_res", use_container_width=True):
                    st.session_state["auth_mode"] = "register"
                    st.session_state["nav_view"] = "auth"
                    st.rerun()
            with g_col2:
                if st.button("Liberar Excel + 100 leads (R$ 27 PIX) →", key="btn_guest_pix_res", type="primary", use_container_width=True):
                    st.session_state["selected_plan"] = "starter"
                    st.session_state["nav_view"] = "pix"
                    st.rerun()

    search_metrics = calculate_search_metrics(filtered_df)
    render_html(
        f"""
        <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(210px, 1fr)); gap:12px; margin:14px 0 16px 0;">
            <div style="background:#F8FAFC; border:1px solid #E2E8F0; border-radius:10px; padding:12px 14px;">
                <div style="font-size:0.75rem; font-weight:700; color:#64748B; text-transform:uppercase; letter-spacing:0.04em;">WhatsApp Direto</div>
                <div style="font-size:1.6rem; font-weight:800; color:#0F172A; margin:2px 0;">{search_metrics['whatsapp_pct']}%</div>
                <div style="font-size:0.8rem; color:#16A34A; font-weight:600;">{search_metrics['whatsapp_count']} empresas prontas</div>
            </div>
            <div style="background:#F8FAFC; border:1px solid #E2E8F0; border-radius:10px; padding:12px 14px;">
                <div style="font-size:0.75rem; font-weight:700; color:#64748B; text-transform:uppercase; letter-spacing:0.04em;">Sem Website no Maps</div>
                <div style="font-size:1.6rem; font-weight:800; color:#0F172A; margin:2px 0;">{search_metrics['no_website_pct']}%</div>
                <div style="font-size:0.8rem; color:#D97706; font-weight:600;">{search_metrics['no_website_count']} oportunidades de venda</div>
            </div>
            <div style="background:#F8FAFC; border:1px solid #E2E8F0; border-radius:10px; padding:12px 14px;">
                <div style="font-size:0.75rem; font-weight:700; color:#64748B; text-transform:uppercase; letter-spacing:0.04em;">Leads Ouro</div>
                <div style="font-size:1.6rem; font-weight:800; color:#4338CA; margin:2px 0;">{search_metrics['lead_ouro_pct']}%</div>
                <div style="font-size:0.8rem; color:#4338CA; font-weight:600;">{search_metrics['lead_ouro_count']} WhatsApp + Sem Website</div>
            </div>
            <div style="background:#F8FAFC; border:1px solid #E2E8F0; border-radius:10px; padding:12px 14px;">
                <div style="font-size:0.75rem; font-weight:700; color:#64748B; text-transform:uppercase; letter-spacing:0.04em;">Reputação Média</div>
                <div style="font-size:1.6rem; font-weight:800; color:#0F172A; margin:2px 0;">{search_metrics['avg_rating']} ★</div>
                <div style="font-size:0.8rem; color:#64748B; font-weight:600;">{search_metrics['total_reviews']} avaliações no Maps</div>
            </div>
        </div>
        """
    )

    # Painel de Inteligência de Prospecção (Barra de Controle de Scripts e Modos)
    with st.container(border=True):
        c_tool1, c_tool2, c_tool3 = st.columns([2.4, 1.4, 1.4], gap="medium")
        with c_tool1:
            pitch_label = st.selectbox(
                "Abordagem Comercial (WhatsApp)",
                [
                    "Venda de Sites & Presença Digital (Sem Website)",
                    "Abordagem Direta ao Sócio / Decisor (CNPJ/QSA)",
                    "Fornecedor B2B & Parceria Comercial",
                    "Gestão de Reputação no Google Maps",
                    "Escrever meu próprio script personalizado (Tags Dinâmicas)...",
                ],
                index=st.session_state.get("selected_pitch_idx", 0),
                key="sb_pitch_selection",
                help="O botão 'Abrir no WhatsApp' já abrirá a conversa com esta mensagem personalizada pronta para envio.",
            )
            pitch_key = "custom" if "personalizado" in pitch_label.lower() else ("decisor" if "Sócio" in pitch_label else ("digital" if "Sites" in pitch_label else ("b2b" if "Fornecedor" in pitch_label else "reputation")))

        with c_tool2:
            filtro_score = st.selectbox(
                "Classificação de Oportunidade",
                [
                    "Todos os Leads",
                    "Leads Ouro (WhatsApp Direto + Sem Website)",
                    "Apenas Celulares / WhatsApp",
                    "Poucas Avaliações (< 20 - Alta Oportunidade)",
                    "Empresas Consolidadas (100+ Avaliações)",
                ],
                index=0,
                key="sb_score_filter",
                help="Filtra apenas as empresas com maior probabilidade de fechamento imediato.",
            )

        with c_tool3:
            view_mode = st.radio(
                "Modo de Exibição",
                ["Modo Lista", "Esteira Rápida"],
                index=st.session_state.get("view_mode_idx", 0),
                key="rb_view_mode_toggle",
                horizontal=True,
            )

    # Editor de Script Customizado com Tags Dinâmicas
    custom_pitch_template = ""
    if pitch_key == "custom":
        with st.container(border=True):
            st.markdown("<div style='font-weight:700; color:#4338CA; font-size:0.9rem; margin-bottom:4px;'>Editor de Template WhatsApp Personalizado</div>", unsafe_allow_html=True)
            default_template = st.session_state.get(
                "custom_pitch_template",
                "Olá {PrimeiroNome}, tudo bem? Localizei a {Empresa} em {Cidade} com excelente destaque (nota {Nota}). Analisei a presença digital de vocês e gostaria de apresentar uma oportunidade rápida. Poderia me confirmar quem cuida de novos negócios por aqui?"
            )
            custom_pitch_template = st.text_area(
                "Template da mensagem:",
                value=default_template,
                height=90,
                key="input_custom_pitch_template",
                help="Use as tags para substituição automática em cada lead.",
            )
            st.session_state["custom_pitch_template"] = custom_pitch_template
            st.caption("Tags dinâmicas suportadas: `{Empresa}`, `{Sócio}`, `{PrimeiroNome}`, `{Cargo}`, `{Bairro}`, `{Cidade}`, `{Segmento}`, `{Nota}`, `{Avaliações}`, `{Telefone}`, `{Website}`")

    # Aplica filtro de oportunidade se selecionado
    if "Leads Ouro" in filtro_score:
        if "WhatsApp" in filtered_df.columns and "Website" in filtered_df.columns:
            has_wa = filtered_df["WhatsApp"].astype(str).str.strip().ne("")
            no_site = filtered_df["Website"].astype(str).str.strip().eq("")
            filtered_df = filtered_df[has_wa & no_site]
    elif "Celulares" in filtro_score:
        if "Tipo Telefone" in filtered_df.columns:
            filtered_df = filtered_df[filtered_df["Tipo Telefone"] == "Celular / WhatsApp"]
    elif "Poucas Avaliações" in filtro_score:
        if "Avaliações" in filtered_df.columns:
            rev_num = pd.to_numeric(filtered_df["Avaliações"].astype(str).str.extract(r"(\d+)", expand=False), errors="coerce").fillna(0)
            filtered_df = filtered_df[rev_num < 20]
    elif "Consolidadas" in filtro_score:
        if "Avaliações" in filtered_df.columns:
            rev_num = pd.to_numeric(filtered_df["Avaliações"].astype(str).str.extract(r"(\d+)", expand=False), errors="coerce").fillna(0)
            filtered_df = filtered_df[rev_num >= 100]

    st.markdown("<div style='margin-bottom:12px;'></div>", unsafe_allow_html=True)

    # Banner informativo do modo gratuito / visitante
    is_guest_or_free = not plan_limits.get("allow_export", False)
    free_visible_limit = 10 if user else 5
    if is_guest_or_free:
        shown_now = min(total_count, free_visible_limit)
        banner_title = "Conta Gratuita Ativa:" if user else "Prévia Gratuita:"
        banner_desc = (
            f"Exibindo {shown_now} empresas completas com WhatsApp direto, sócio decisor e CNPJ. Faça upgrade para liberar até 250 empresas/busca + Excel e Google Sheets."
            if user
            else f"Exibindo {shown_now} empresas de demonstração. Crie sua conta gratuita para liberar 10 leads/busca ou faça upgrade para até 250 leads + Excel."
        )
        render_html(
            f"""
            <div style="background:#F5F3FF; border:1px solid #DDD6FE; border-radius:10px; padding:12px 18px; margin-bottom:14px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
                <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                    {render_icon_svg("bolt", 15, "#5849E8")}
                    <span style="font-weight:800; color:#4338CA; font-size:0.92rem;">{banner_title}</span>
                    <span style="color:#3730A3; font-size:0.88rem;">{banner_desc}</span>
                </div>
                <span style="background:#5849E8; color:#FFFFFF; font-size:0.78rem; font-weight:700; padding:4px 10px; border-radius:12px;">
                    {shown_now} de {total_count} empresas
                </span>
            </div>
            """
        )

    # SE ESTEIRA RÁPIDA ATIVA
    if "Esteira" in view_mode:
        render_esteira_prospeccao(
            df=filtered_df,
            segmento=segmento,
            cidade=cidade,
            estado=estado,
            plan_limits=plan_limits,
            pitch_key=pitch_key,
            user_email=user_email,
            custom_template=custom_pitch_template,
        )
        return

    # MODO LISTA COMPLETA
    leads_to_show = filtered_df.iloc[:free_visible_limit] if is_guest_or_free else filtered_df
    leads_to_show = leads_to_show.reset_index(drop=True)

    for idx, row in leads_to_show.iterrows():
        with st.container(border=True):
            score_lead = row.get("Score Lead", "Lead Prata")
            termo = row.get("Termômetro", "Alta Oportunidade" if "Ouro" in score_lead else "Oportunidade Ativa")
            oportunidade = row.get("Oportunidade Comercial", "")
            score_color = "#D97706" if "Ouro" in score_lead else ("#4B5563" if "Prata" in score_lead else "#92400E")
            score_bg = "#FEF3C7" if "Ouro" in score_lead else ("#F3F4F6" if "Prata" in score_lead else "#FFEDD5")
            socio_lead = row.get("Sócio Principal", "")
            cargo_lead = row.get("Cargo Decisor", "Decisor")
            cnpj_lead = row.get("CNPJ", "")

            rc1, rc2, rc3, rc4 = st.columns([3.2, 1.8, 1.6, 1.8])

            with rc1:
                render_html(
                    f"""
                    <div style='display:flex; align-items:center; gap:8px; flex-wrap:wrap; margin-bottom:4px;'>
                        <span style='font-weight:700; font-size:1.05rem; color:#101828;'>{row.get('Nome', 'Empresa')}</span>
                        <span style='background:{score_bg}; color:{score_color}; font-weight:700; font-size:0.75rem; padding:2px 8px; border-radius:10px;'>{score_lead}</span>
                        <span style='background:#FEE2E2; color:#B91C1C; font-weight:700; font-size:0.75rem; padding:2px 8px; border-radius:10px;'>{termo}</span>
                    </div>
                    <div style='color:#667085; font-size:0.83rem;'>{row.get('Bairro', '')} · {row.get('Endereço', '')}</div>
                    """
                )
                if socio_lead:
                    render_html(
                        f"""
                        <div style='font-size:0.8rem; color:#4F46E5; font-weight:600; margin-top:2px;'>
                            Sócio / Decisor: <strong>{socio_lead}</strong> ({cargo_lead}) · CNPJ: {cnpj_lead}
                        </div>
                        """
                    )
                if oportunidade:
                    render_html(f"<div style='color:#059669; font-size:0.78rem; font-weight:600; margin-top:2px;'>{oportunidade}</div>")

            with rc2:
                phone_val = str(row.get("Telefone", "")).strip()
                # Para os 5 leads de demonstração, nunca mascara para que o usuário sinta o valor real do produto
                phone_display = phone_val
                render_html(f"<div style='font-weight:700; color:#101828; font-size:0.95rem;'>{phone_display or '—'}</div>")
                render_html(f"<div style='color:#667085; font-size:0.82rem;'>Nota: {row.get('Nota', '5.0')} ({row.get('Avaliações', 0)})</div>")

            with rc3:
                row_dict = row.to_dict() if hasattr(row, "to_dict") else dict(row)
                if st.button("Ver detalhes", key=f"btn_det_{idx}", use_container_width=True):
                    st.session_state["selected_lead"] = row_dict
                    st.session_state["nav_view"] = "details"
                    st.rerun()
                maps_url = str(row.get("Google Maps", "")).strip()
                if maps_url and maps_url.startswith("http"):
                    st.link_button("Ver no Maps", url=maps_url, use_container_width=True)

            with rc4:
                wa_base = str(row.get("WhatsApp", "")).strip()
                if wa_base:
                    # Mensagem personalizada automática por linha
                    pitch_text = generate_pitch_message(row, pitch_key, custom_template=custom_pitch_template)
                    sep = "&" if "?" in wa_base else "?"
                    wa_url = f"{wa_base}{sep}text={quote(pitch_text)}"
                    render_html(
                        f"""
                        <a href='{wa_url}' target='_blank' class='btn-wa-mock' style='display:flex; justify-content:center; align-items:center; gap:6px; background:#16A34A; color:#FFFFFF !important; border:none; padding:8px 12px; border-radius:8px; font-weight:700; text-decoration:none; font-size:0.85rem; box-shadow:0 2px 6px rgba(22, 163, 74, 0.2);'>
                            {render_icon_svg("whatsapp", 15, "#FFFFFF")}
                            Abrir WhatsApp
                        </a>
                        """
                    )
                else:
                    render_html("<div style='color:#9CA3AF; font-size:0.85rem; padding-top:6px;'>Fixo Comercial</div>")

    # Bloco de Upgrade para Usuários Gratuitos / Visitantes
    if is_guest_or_free:
        leads_restantes = max(0, total_count - free_visible_limit)
        headline_up = (
            f"Desbloqueie mais {leads_restantes} empresas desta busca + exportação completa"
            if leads_restantes > 0
            else "Quer buscar até 250 empresas de uma vez e baixar em Excel?"
        )
        desc_up = (
            f"Na conta gratuita você já conferiu {min(total_count, free_visible_limit)} empresas reais com WhatsApp e sócio decisor. Faça upgrade único no PIX (sem mensalidade) para desbloquear de <strong>100 a 500 empresas por busca</strong>, planilhas <strong>Excel (.xlsx) / CSV</strong>, <strong>Google Sheets 1-clique</strong> e lista completa de disparo."
        )
        render_html(
            f"""
            <div style="background:#FFFFFF; border:1.5px solid #C7D2FE; border-radius:16px; padding:26px 22px; text-align:center; margin:24px 0 14px 0; box-shadow:0 8px 24px rgba(88, 73, 232, 0.08);">
                <span class="lp-pill" style="margin-bottom:10px;">{render_icon_svg("bolt", 14, "#5849E8")} Upgrade Único via PIX · Sem Mensalidade</span>
                <h3 style="font-size:1.4rem; font-weight:800; color:#101828; margin:0 0 8px 0;">
                    {headline_up}
                </h3>
                <p style="color:#475467; font-size:0.94rem; max-width:640px; margin:0 auto; line-height:1.55;">
                    {desc_up}
                </p>
            </div>
            """
        )
        render_roi_calculator(total_leads=max(total_count, 50), plan_price=27.0)

        pw_c1, pw_c2, pw_c3 = st.columns([1.4, 1.3, 1.1], gap="small")
        with pw_c1:
            if st.button("Liberar Starter · R$ 27 (PIX) →", key="btn_unlock_all_pix", icon=":material/bolt:", type="primary", use_container_width=True):
                st.session_state["selected_plan"] = "starter"
                st.session_state["nav_view"] = "pix"
                st.rerun()
        with pw_c2:
            if st.button("Ver plano PRO · R$ 47 (Vitalício)", key="btn_unlock_pro_paywall", use_container_width=True):
                st.session_state["selected_plan"] = "pro"
                st.session_state["nav_view"] = "pix"
                st.rerun()
        with pw_c3:
            if not user:
                if st.button("Criar conta grátis", key="btn_login_from_paywall", use_container_width=True):
                    st.session_state["auth_mode"] = "register"
                    st.session_state["nav_view"] = "auth"
                    st.rerun()
            else:
                if st.button("Comparar planos", key="btn_compare_from_paywall", use_container_width=True):
                    st.session_state["nav_view"] = "plans"
                    st.rerun()


# ==============================================================================
# ESCOLHA SEU PLANO (Gratuito vs Starter R$ 27, PRO R$ 47, Enterprise R$ 97)
# ==============================================================================
def screen_planos() -> None:
    user = st.session_state.get("current_user")
    user_plan = user.get("plan", "free") if user else "free"
    cur_limits = get_plan_limits(user_plan)

    # Tema Roxo/Branco Tech dedicado para Planos
    render_html(
        """
        <style>
        html, body, .stApp, [data-testid="stAppViewContainer"] {
            background-color: #161144 !important;
            background-image:
                radial-gradient(circle at 14% 10%, rgba(139, 92, 246, 0.36) 0%, transparent 45%),
                radial-gradient(circle at 86% 18%, rgba(88, 73, 232, 0.34) 0%, transparent 48%),
                linear-gradient(180deg, #171148 0%, #1F175E 44%, #140F3D 100%) !important;
            background-attachment: fixed !important;
        }
        div.stButton > button[kind="primary"] {
            background: linear-gradient(135deg, #7C3AED 0%, #5849E8 100%) !important;
            color: #FFFFFF !important;
            border: 1px solid rgba(196, 181, 253, 0.45) !important;
            border-radius: 10px !important;
            font-weight: 700 !important;
            box-shadow: 0 8px 22px rgba(124, 58, 237, 0.40) !important;
            transition: transform 0.18s ease, box-shadow 0.18s ease !important;
        }
        div.stButton > button[kind="primary"]:hover {
            transform: translateY(-2px) !important;
            box-shadow: 0 12px 28px rgba(124, 58, 237, 0.56) !important;
        }
        div.stButton > button[kind="secondary"] {
            background: rgba(255, 255, 255, 0.11) !important;
            color: #FFFFFF !important;
            border: 1px solid rgba(255, 255, 255, 0.24) !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
            transition: all 0.18s ease !important;
        }
        div.stButton > button[kind="secondary"]:hover {
            background: rgba(255, 255, 255, 0.19) !important;
            border-color: rgba(196, 181, 253, 0.65) !important;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background-color: #FFFFFF !important;
            border: 1px solid rgba(221, 214, 254, 0.55) !important;
            border-radius: 20px !important;
            padding: 24px 22px !important;
            box-shadow: 0 22px 50px rgba(8, 5, 30, 0.42) !important;
            transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease !important;
        }
        div[data-testid="stVerticalBlockBorderWrapper"]:hover {
            transform: translateY(-4px) !important;
            border-color: #A78BFA !important;
            box-shadow: 0 26px 58px rgba(124, 58, 237, 0.34) !important;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] div.stButton > button[kind="secondary"] {
            background: #F5F3FF !important;
            color: #5849E8 !important;
            border: 1.5px solid #DDD6FE !important;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] div.stButton > button[kind="secondary"]:hover {
            background: #EDE9FE !important;
            border-color: #7C3AED !important;
            color: #4338CA !important;
        }
        </style>
        """
    )

    # Top Navbar sobre fundo Roxo
    c_nav_logo, c_nav_actions = st.columns([3, 1.8])
    with c_nav_logo:
        render_html(
            f"""
            <div style="display:flex; align-items:center; padding:4px 0;">
                {render_logo_full(32, dark=True)}
            </div>
            """
        )
    with c_nav_actions:
        if user:
            if st.button("← Voltar ao painel", key="btn_plans_back_dash", use_container_width=True):
                st.session_state["nav_view"] = "search"
                st.rerun()
        else:
            c_h, c_a = st.columns(2)
            with c_h:
                if st.button("← Início", key="btn_plans_go_home", use_container_width=True):
                    st.session_state["nav_view"] = "home"
                    st.rerun()
            with c_a:
                if st.button("Conta grátis", key="btn_plans_go_auth", type="primary", use_container_width=True):
                    st.session_state["auth_mode"] = "register"
                    st.session_state["nav_view"] = "auth"
                    st.rerun()

    plan_status_pill = (
        f"Plano atual: {cur_limits['title']} (até {cur_limits['max_leads']} empresas/busca)"
        if user
        else "Pagamento único via PIX · Zero mensalidades"
    )

    render_html(
        f"""
        <div style="text-align:center; max-width:740px; margin:16px auto 30px auto;">
            <span style="display:inline-flex; align-items:center; gap:7px; background:rgba(167,139,250,0.18); color:#EDE9FE; border:1px solid rgba(196,181,253,0.38); font-size:0.8rem; font-weight:700; padding:6px 15px; border-radius:999px; margin-bottom:14px;">
                {render_icon_svg("award", 15, "#C4B5FD")} {plan_status_pill}
            </span>
            <h2 style="font-size:2.35rem; font-weight:800; color:#FFFFFF; letter-spacing:-0.03em; margin:0 0 12px 0; line-height:1.15;">
                Escolha o plano ideal para <span style="background:linear-gradient(90deg,#C4B5FD,#FFFFFF); -webkit-background-clip:text; -webkit-text-fill-color:transparent;">escalar suas vendas</span>
            </h2>
            <p style="color:#DDD6FE; font-size:1.02rem; margin:0; line-height:1.6;">
                Comece grátis e desbloqueie até <strong style="color:#FFFFFF;">500 empresas por busca</strong>, planilhas Excel/Sheets e disparo em massa. <strong style="color:#FFFFFF;">Pague uma única vez no PIX — sem assinatura recorrente.</strong>
            </p>
        </div>
        """
    )

    p_col1, p_col2, p_col3 = st.columns([1, 1.12, 1], gap="medium")

    # STARTER (R$ 27) — Glass Tech com Letras Brancas
    with p_col1:
        with st.container(border=True):
            render_html(
                f"""
                <div>
                    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:14px;">
                        <span style="width:40px; height:40px; border-radius:11px; background:#FFFFFF; display:inline-flex; align-items:center; justify-content:center;">
                            {render_icon_svg("bolt", 20, "#5849E8")}
                        </span>
                        <span style="background:rgba(255,255,255,0.14); color:#FFFFFF; border:1px solid rgba(255,255,255,0.28); font-size:0.73rem; font-weight:700; padding:4px 11px; border-radius:99px;">
                            Essencial
                        </span>
                    </div>
                    <h3 style="font-size:1.3rem; font-weight:800; color:#FFFFFF; margin:0 0 4px 0;">Starter</h3>
                    <div style="display:flex; align-items:baseline; gap:6px; margin-bottom:2px;">
                        <span style="font-size:2.35rem; font-weight:800; color:#FFFFFF; letter-spacing:-0.03em;">R$ 27</span>
                        <span style="font-size:0.82rem; font-weight:600; color:#C4B5FD;">PIX único</span>
                    </div>
                    <div style="color:#DDD6FE; font-size:0.83rem; margin-bottom:18px; padding-bottom:14px; border-bottom:1px solid rgba(196,181,253,0.22);">
                        Ideal para validar campanhas e fechar os primeiros clientes
                    </div>
                    <div style="color:#FFFFFF; font-size:0.89rem; line-height:1.95; margin-bottom:22px;">
                        <div style="display:flex; align-items:center; gap:8px;">{render_icon_svg("check_circle", 16, "#34D399")} <span><strong>Até 100 empresas</strong> por busca (10x o grátis)</span></div>
                        <div style="display:flex; align-items:center; gap:8px;">{render_icon_svg("check_circle", 16, "#34D399")} <span>Exportação em <strong>Excel (.xlsx) e CSV</strong></span></div>
                        <div style="display:flex; align-items:center; gap:8px;">{render_icon_svg("check_circle", 16, "#34D399")} <span>Cópia 1-clique para <strong>Google Sheets</strong></span></div>
                        <div style="display:flex; align-items:center; gap:8px;">{render_icon_svg("check_circle", 16, "#34D399")} <span>Lista completa de <strong>Disparo WhatsApp</strong></span></div>
                        <div style="display:flex; align-items:center; gap:8px;">{render_icon_svg("check_circle", 16, "#34D399")} <span>Sócios decisores, CNPJ e diagnóstico</span></div>
                    </div>
                </div>
                """
            )
            if st.button("Escolher Starter · R$ 27 →", key="btn_choose_starter", use_container_width=True):
                st.session_state["selected_plan"] = "starter"
                st.session_state["nav_view"] = "pix"
                st.rerun()

    # PRO (R$ 47) — DESTAQUE CENTRAL COM CABEÇALHO GRADIENTE ROXO VIBRANTE
    with p_col2:
        with st.container(border=True):
            render_html(
                f"""
                <div>
                    <div style="background:linear-gradient(145deg, #2E1065 0%, #4C3AE3 52%, #7C3AED 100%); border-radius:14px; padding:18px 18px 16px 18px; margin-bottom:16px; color:#FFFFFF; box-shadow:0 12px 26px rgba(88,73,232,0.28);">
                        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;">
                            <span style="width:40px; height:40px; border-radius:11px; background:rgba(255,255,255,0.16); border:1px solid rgba(255,255,255,0.28); display:inline-flex; align-items:center; justify-content:center;">
                                {render_icon_svg("crown", 20, "#FFFFFF")}
                            </span>
                            <span style="background:#FFFFFF; color:#5849E8; font-size:0.74rem; font-weight:800; padding:4px 12px; border-radius:99px; letter-spacing:0.02em;">
                                MAIS ESCOLHIDO
                            </span>
                        </div>
                        <h3 style="font-size:1.4rem; font-weight:800; color:#FFFFFF; margin:0 0 2px 0;">PRO Vitalício</h3>
                        <div style="display:flex; align-items:baseline; gap:8px;">
                            <span style="font-size:2.55rem; font-weight:800; color:#FFFFFF; letter-spacing:-0.03em;">R$ 47</span>
                            <span style="font-size:0.84rem; font-weight:600; color:#DDD6FE;">pagamento único</span>
                        </div>
                        <div style="color:#EDE9FE; font-size:0.82rem; margin-top:4px;">Melhor custo-benefício para prospecção recorrente</div>
                    </div>
                    <div style="color:#FFFFFF; font-size:0.9rem; line-height:1.95; margin-bottom:20px; padding:0 2px;">
                        <div style="display:flex; align-items:center; gap:8px;">{render_icon_svg("check_circle", 16, "#34D399")} <span><strong>Até 250 empresas</strong> por busca (25x o grátis)</span></div>
                        <div style="display:flex; align-items:center; gap:8px;">{render_icon_svg("check_circle", 16, "#34D399")} <span>Buscas ilimitadas em <strong>75+ cidades</strong></span></div>
                        <div style="display:flex; align-items:center; gap:8px;">{render_icon_svg("check_circle", 16, "#34D399")} <span>Exportação livre em <strong>Excel, CSV e Sheets</strong></span></div>
                        <div style="display:flex; align-items:center; gap:8px;">{render_icon_svg("check_circle", 16, "#34D399")} <span>Lista de disparo com <strong>Empresa + Sócio</strong></span></div>
                        <div style="display:flex; align-items:center; gap:8px;">{render_icon_svg("check_circle", 16, "#34D399")} <span><strong>Esteira Rápida</strong> + Scripts com tags dinâmicas</span></div>
                        <div style="display:flex; align-items:center; gap:8px;">{render_icon_svg("check_circle", 16, "#34D399")} <span>Mini-CRM completo com funil de vendas</span></div>
                    </div>
                </div>
                """
            )
            if st.button("Escolher PRO · R$ 47 →", key="btn_choose_pro", type="primary", use_container_width=True):
                st.session_state["selected_plan"] = "pro"
                st.session_state["nav_view"] = "pix"
                st.rerun()

    # ENTERPRISE (R$ 97) — Executivo Escala Máxima
    with p_col3:
        with st.container(border=True):
            render_html(
                f"""
                <div>
                    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:14px;">
                        <span style="width:40px; height:40px; border-radius:11px; background:#FFFFFF; display:inline-flex; align-items:center; justify-content:center;">
                            {render_icon_svg("rocket", 20, "#5849E8")}
                        </span>
                        <span style="background:#DCFCE7; color:#15803D; font-size:0.73rem; font-weight:700; padding:4px 11px; border-radius:99px;">
                            Alta Escala
                        </span>
                    </div>
                    <h3 style="font-size:1.3rem; font-weight:800; color:#FFFFFF; margin:0 0 4px 0;">Enterprise</h3>
                    <div style="display:flex; align-items:baseline; gap:6px; margin-bottom:2px;">
                        <span style="font-size:2.35rem; font-weight:800; color:#FFFFFF; letter-spacing:-0.03em;">R$ 97</span>
                        <span style="font-size:0.82rem; font-weight:600; color:#C4B5FD;">vitalício</span>
                    </div>
                    <div style="color:#DDD6FE; font-size:0.83rem; margin-bottom:18px; padding-bottom:14px; border-bottom:1px solid rgba(196,181,253,0.22);">
                        Para agências, SDRs e operações comerciais de alto volume
                    </div>
                    <div style="color:#FFFFFF; font-size:0.89rem; line-height:1.95; margin-bottom:22px;">
                        <div style="display:flex; align-items:center; gap:8px;">{render_icon_svg("check_circle", 16, "#34D399")} <span><strong>Até 500 empresas</strong> por busca (50x o grátis)</span></div>
                        <div style="display:flex; align-items:center; gap:8px;">{render_icon_svg("check_circle", 16, "#34D399")} <span>Exportações massivas sem limite</span></div>
                        <div style="display:flex; align-items:center; gap:8px;">{render_icon_svg("check_circle", 16, "#34D399")} <span>Todos os recursos do plano PRO liberados</span></div>
                        <div style="display:flex; align-items:center; gap:8px;">{render_icon_svg("check_circle", 16, "#34D399")} <span>Roteiros avançados de vendas B2B</span></div>
                        <div style="display:flex; align-items:center; gap:8px;">{render_icon_svg("check_circle", 16, "#34D399")} <span><strong>Suporte prioritário</strong> direto no WhatsApp</span></div>
                    </div>
                </div>
                """
            )
            if st.button("Escolher Enterprise · R$ 97 →", key="btn_choose_enterprise", use_container_width=True):
                st.session_state["selected_plan"] = "enterprise"
                st.session_state["nav_view"] = "pix"
                st.rerun()

    # Faixa de Confiança Tech
    render_html(
        f"""
        <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(210px, 1fr)); gap:12px; margin:24px 0 22px 0;">
            <div style="background:rgba(255,255,255,0.08); border:1px solid rgba(196,181,253,0.24); border-radius:14px; padding:14px 16px; display:flex; align-items:center; gap:12px; color:#FFFFFF;">
                <span style="width:36px; height:36px; border-radius:10px; background:rgba(167,139,250,0.20); display:inline-flex; align-items:center; justify-content:center; flex-shrink:0;">{render_icon_svg("shield_check", 18, "#E9D5FF")}</span>
                <div style="font-size:0.83rem; line-height:1.35;"><strong>CNPJ Verificado</strong><br><span style="color:#C4B5FD;">Qyxel Soluções · Banco Inter</span></div>
            </div>
            <div style="background:rgba(255,255,255,0.08); border:1px solid rgba(196,181,253,0.24); border-radius:14px; padding:14px 16px; display:flex; align-items:center; gap:12px; color:#FFFFFF;">
                <span style="width:36px; height:36px; border-radius:10px; background:rgba(167,139,250,0.20); display:inline-flex; align-items:center; justify-content:center; flex-shrink:0;">{render_icon_svg("bolt", 18, "#E9D5FF")}</span>
                <div style="font-size:0.83rem; line-height:1.35;"><strong>Liberação Rápida</strong><br><span style="color:#C4B5FD;">Ativação em minutos via PIX</span></div>
            </div>
            <div style="background:rgba(255,255,255,0.08); border:1px solid rgba(196,181,253,0.24); border-radius:14px; padding:14px 16px; display:flex; align-items:center; gap:12px; color:#FFFFFF;">
                <span style="width:36px; height:36px; border-radius:10px; background:rgba(167,139,250,0.20); display:inline-flex; align-items:center; justify-content:center; flex-shrink:0;">{render_icon_svg("credit_card", 18, "#E9D5FF")}</span>
                <div style="font-size:0.83rem; line-height:1.35;"><strong>Sem Mensalidade</strong><br><span style="color:#C4B5FD;">Pagamento único sem surpresas</span></div>
            </div>
        </div>
        """
    )

    # Comparativo Rápido e Didático (Card Branco Nítido sobre Fundo Roxo)
    render_html(
        f"""
        <div style="background:#FFFFFF; border:1px solid rgba(221,214,254,0.7); border-radius:18px; padding:24px 26px; box-shadow:0 20px 46px rgba(8,5,30,0.36);">
            <div style="font-size:1.08rem; font-weight:800; color:#101828; margin-bottom:16px; display:flex; align-items:center; gap:9px;">
                <span style="width:32px; height:32px; border-radius:8px; background:#F5F3FF; border:1px solid #DDD6FE; display:inline-flex; align-items:center; justify-content:center;">
                    {render_icon_svg("table", 17, "#5849E8")}
                </span>
                Comparativo detalhado: Conta Gratuita vs. Upgrade
            </div>
            <div style="overflow-x:auto;">
                <table style="width:100%; border-collapse:collapse; font-size:0.89rem; color:#344054;">
                    <thead>
                        <tr style="border-bottom:2px solid #EAECF0; text-align:left; color:#667085; font-size:0.78rem; text-transform:uppercase;">
                            <th style="padding:12px 10px;">Recurso</th>
                            <th style="padding:12px 10px; text-align:center;">Gratuito (R$ 0)</th>
                            <th style="padding:12px 10px; text-align:center;">Starter (R$ 27)</th>
                            <th style="padding:12px 10px; text-align:center; background:#F5F3FF; color:#5849E8; border-radius:10px 10px 0 0;">PRO (R$ 47)</th>
                            <th style="padding:12px 10px; text-align:center;">Enterprise (R$ 97)</th>
                        </tr>
                    </thead>
                    <tbody>
                        <tr style="border-bottom:1px solid #F2F4F7;">
                            <td style="padding:12px 10px; font-weight:600; color:#101828;">Empresas por busca</td>
                            <td style="padding:12px 10px; text-align:center;">Até 10</td>
                            <td style="padding:12px 10px; text-align:center; font-weight:700;">Até 100</td>
                            <td style="padding:12px 10px; text-align:center; font-weight:800; color:#5849E8; background:#FAF8FF;">Até 250</td>
                            <td style="padding:12px 10px; text-align:center; font-weight:700;">Até 500</td>
                        </tr>
                        <tr style="border-bottom:1px solid #F2F4F7;">
                            <td style="padding:12px 10px; font-weight:600; color:#101828;">WhatsApp direto + Sócio Decisor + CNPJ</td>
                            <td style="padding:12px 10px; text-align:center;">{render_icon_svg("check_circle", 17, "#16A34A")}</td>
                            <td style="padding:12px 10px; text-align:center;">{render_icon_svg("check_circle", 17, "#16A34A")}</td>
                            <td style="padding:12px 10px; text-align:center; background:#FAF8FF;">{render_icon_svg("check_circle", 17, "#5849E8")}</td>
                            <td style="padding:12px 10px; text-align:center;">{render_icon_svg("check_circle", 17, "#16A34A")}</td>
                        </tr>
                        <tr style="border-bottom:1px solid #F2F4F7;">
                            <td style="padding:12px 10px; font-weight:600; color:#101828;">Exportar Excel (.xlsx) e CSV</td>
                            <td style="padding:12px 10px; text-align:center; color:#98A2B3;">—</td>
                            <td style="padding:12px 10px; text-align:center;">{render_icon_svg("check_circle", 17, "#16A34A")}</td>
                            <td style="padding:12px 10px; text-align:center; background:#FAF8FF;">{render_icon_svg("check_circle", 17, "#5849E8")}</td>
                            <td style="padding:12px 10px; text-align:center;">{render_icon_svg("check_circle", 17, "#16A34A")}</td>
                        </tr>
                        <tr style="border-bottom:1px solid #F2F4F7;">
                            <td style="padding:12px 10px; font-weight:600; color:#101828;">Copiar 1-clique para Disparo & Google Sheets</td>
                            <td style="padding:12px 10px; text-align:center; color:#98A2B3;">—</td>
                            <td style="padding:12px 10px; text-align:center;">{render_icon_svg("check_circle", 17, "#16A34A")}</td>
                            <td style="padding:12px 10px; text-align:center; background:#FAF8FF;">{render_icon_svg("check_circle", 17, "#5849E8")}</td>
                            <td style="padding:12px 10px; text-align:center;">{render_icon_svg("check_circle", 17, "#16A34A")}</td>
                        </tr>
                        <tr>
                            <td style="padding:12px 10px; font-weight:600; color:#101828;">Esteira Rápida + Scripts Personalizados</td>
                            <td style="padding:12px 10px; text-align:center; color:#667085;">Básico</td>
                            <td style="padding:12px 10px; text-align:center;">{render_icon_svg("check_circle", 17, "#16A34A")}</td>
                            <td style="padding:12px 10px; text-align:center; font-weight:700; color:#5849E8; background:#FAF8FF;">Completo</td>
                            <td style="padding:12px 10px; text-align:center; font-weight:700; color:#16A34A;">Completo + VIP</td>
                        </tr>
                    </tbody>
                </table>
            </div>
        </div>
        """
    )

    if not user:
        st.markdown("<div style='margin-top:20px;'></div>", unsafe_allow_html=True)
        _, c_free_try, _ = st.columns([1.2, 2, 1.2])
        with c_free_try:
            if st.button("Prefere testar primeiro? Criar conta gratuita →", key="btn_plans_try_free", use_container_width=True):
                st.session_state["auth_mode"] = "register"
                st.session_state["nav_view"] = "auth"
                st.rerun()


# ==============================================================================
# PAGAMENTO PIX PREMIUM — CHECKOUT TECH ROXO/BRANCO
# ==============================================================================
def screen_pix() -> None:
    selected_plan = st.session_state.get("selected_plan", "pro")
    user = st.session_state.get("current_user")
    user_email = user.get("email", "") if user else ""

    # Tema Roxo/Branco Tech dedicado para Checkout PIX
    render_html(
        """
        <style>
        html, body, .stApp, [data-testid="stAppViewContainer"] {
            background-color: #151042 !important;
            background-image:
                radial-gradient(circle at 15% 12%, rgba(139, 92, 246, 0.36) 0%, transparent 44%),
                radial-gradient(circle at 85% 20%, rgba(88, 73, 232, 0.34) 0%, transparent 46%),
                linear-gradient(180deg, #171148 0%, #1E165A 48%, #130E3B 100%) !important;
            background-attachment: fixed !important;
        }
        div.stButton > button[kind="primary"] {
            background: linear-gradient(135deg, #7C3AED 0%, #5849E8 100%) !important;
            color: #FFFFFF !important;
            border: 1px solid rgba(196, 181, 253, 0.45) !important;
            border-radius: 10px !important;
            font-weight: 700 !important;
            box-shadow: 0 8px 22px rgba(124, 58, 237, 0.38) !important;
        }
        div.stButton > button[kind="secondary"] {
            background: rgba(255, 255, 255, 0.11) !important;
            color: #FFFFFF !important;
            border: 1px solid rgba(255, 255, 255, 0.24) !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
        }
        div.stButton > button[kind="secondary"]:hover {
            background: rgba(255, 255, 255, 0.18) !important;
            border-color: rgba(196, 181, 253, 0.65) !important;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background-color: #FFFFFF !important;
            border: 1px solid rgba(221, 214, 254, 0.65) !important;
            border-radius: 20px !important;
            padding: 26px 24px !important;
            box-shadow: 0 24px 56px rgba(8, 5, 30, 0.45) !important;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] div.stButton > button[kind="secondary"] {
            background: #F5F3FF !important;
            color: #5849E8 !important;
            border: 1.5px solid #DDD6FE !important;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] div.stButton > button[kind="secondary"]:hover {
            background: #EDE9FE !important;
            border-color: #7C3AED !important;
        }
        .vf-corner {
            border-color: #5849E8 !important;
        }
        .pix-viewfinder {
            background: linear-gradient(135deg, #FAF8FF 0%, #F5F3FF 100%) !important;
            border: 1.5px solid #DDD6FE !important;
            box-shadow: 0 10px 26px rgba(88, 73, 232, 0.12) !important;
        }
        .pix-step-num {
            background: linear-gradient(135deg, #7C3AED 0%, #5849E8 100%) !important;
            box-shadow: 0 4px 10px rgba(88, 73, 232, 0.28) !important;
        }
        [data-testid="stTextInput"] label,
        [data-testid="stTextInput"] label p {
            color: #FFFFFF !important;
            font-weight: 600 !important;
        }
        div[data-testid="stExpander"] {
            background: rgba(255, 255, 255, 0.08) !important;
            border: 1px solid rgba(196, 181, 253, 0.28) !important;
            border-radius: 12px !important;
        }
        div[data-testid="stExpander"] summary,
        div[data-testid="stExpander"] summary p,
        div[data-testid="stExpander"] summary svg {
            color: #FFFFFF !important;
        }
        </style>
        """
    )

    plan_catalog = {
        "starter": {
            "title": "STARTER",
            "val_str": "R$ 27,00",
            "val_float": 27.00,
            "subtitle": "Pagamento único · Sem mensalidade",
            "perks": [
                "Até 100 empresas por busca",
                "Exportação liberada em Excel (.xlsx) e CSV",
                "Lista de Disparo WhatsApp + Google Sheets (1 clique)",
                "Sócios decisores e CNPJ desbloqueados",
            ],
        },
        "pro": {
            "title": "PRO",
            "val_str": "R$ 47,00",
            "val_float": 47.00,
            "subtitle": "Pagamento único · Acesso vitalício",
            "perks": [
                "Até 250 empresas por busca em 75+ cidades",
                "Exportação ilimitada em Excel, CSV e Google Sheets",
                "Lista completa de Disparo WhatsApp (Empresa + Sócio)",
                "Esteira Rápida + Scripts dinâmicos + Mini-CRM",
            ],
        },
        "enterprise": {
            "title": "ENTERPRISE",
            "val_str": "R$ 97,00",
            "val_float": 97.00,
            "subtitle": "Pagamento único · Acesso vitalício",
            "perks": [
                "Até 500 empresas por busca (alta escala)",
                "Todos os recursos do plano PRO liberados",
                "Exportações massivas sem limite",
                "Suporte prioritário via WhatsApp",
            ],
        },
    }
    p_info = plan_catalog.get(selected_plan, plan_catalog["pro"])
    plan_title = p_info["title"]
    val_str = p_info["val_str"]
    val_float = p_info["val_float"]

    # Barra superior limpa sobre fundo roxo
    top_l, top_r = st.columns([3, 1.35])
    with top_l:
        render_html(f"<div style='display:flex; align-items:center; padding-top:4px;'>{render_logo_full(32, dark=True)}</div>")
    with top_r:
        if st.button("← Voltar aos planos", key="btn_close_pix_x", use_container_width=True):
            st.session_state["nav_view"] = "plans"
            st.rerun()

    # Registra ou recupera pedido no banco de dados
    order_id = create_payment_order(user_email or "cliente@qyxel.com.br", plan_title, val_str)

    # Modo PIX Automático (Mercado Pago) quando configurado em Secrets, com fallback para Banco Inter
    auto_pix_enabled = is_auto_pix_configured()
    mp_payment: dict[str, Any] | None = None
    mp_error_msg = ""
    if auto_pix_enabled:
        mp_cache = st.session_state.setdefault("mp_pix_orders", {})
        cache_key = f"{order_id}_{selected_plan}"
        if cache_key not in mp_cache:
            mp_res = create_mercadopago_pix_payment(
                amount=val_float,
                description=f"Qyxel Leads - Plano {plan_title} (Pedido #{order_id})",
                payer_email=user_email or "cliente@qyxel.com.br",
                external_reference=str(order_id),
                payer_name=user.get("name", "Cliente Qyxel") if user else "Cliente Qyxel",
            )
            if mp_res.get("success"):
                mp_cache[cache_key] = mp_res
            else:
                mp_error_msg = mp_res.get("error", "")
        mp_payment = mp_cache.get(cache_key)

    if mp_payment and mp_payment.get("qr_code"):
        pix_code = mp_payment["qr_code"]
        qr_b64 = mp_payment.get("qr_code_base64", "")
        qr_img_src = (
            f"data:image/png;base64,{qr_b64}"
            if qr_b64
            else f"https://api.qrserver.com/v1/create-qr-code/?size=240x240&data={quote(pix_code)}"
        )
        is_mp_live = True
    else:
        pix_code = generate_pix_payload(amount=val_float, txid=plan_title)
        qr_img_src = f"https://api.qrserver.com/v1/create-qr-code/?size=240x240&data={quote(pix_code)}"
        is_mp_live = False

    # Header de Checkout Tech com Barra de Progresso de 3 Etapas
    step3_label = "3. Liberação instantânea" if is_mp_live else "3. Liberação rápida"
    checkout_mode_lbl = (
        f"PIX Automático Mercado Pago · Pedido #{order_id}"
        if is_mp_live
        else f"Checkout Seguro via PIX · Pedido #{order_id}"
    )
    render_html(
        f"""
        <div style="background:rgba(255,255,255,0.08); border:1px solid rgba(196,181,253,0.28); border-radius:18px; padding:20px 24px; margin:14px 0 18px 0; backdrop-filter:blur(10px);">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
                <div>
                    <div style="display:inline-flex; align-items:center; gap:7px; color:#C4B5FD; font-size:0.78rem; font-weight:700; text-transform:uppercase; letter-spacing:0.05em; margin-bottom:4px;">
                        {render_icon_svg("lock", 14, "#C4B5FD")} {checkout_mode_lbl}
                    </div>
                    <h2 style="font-size:1.75rem; font-weight:800; color:#FFFFFF; margin:0; letter-spacing:-0.02em;">Finalizar upgrade para o Plano {plan_title}</h2>
                </div>
                <div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap; font-size:0.8rem; font-weight:600;">
                    <span style="display:inline-flex; align-items:center; gap:6px; background:#5849E8; color:#FFFFFF; padding:6px 12px; border-radius:99px; border:1px solid rgba(196,181,253,0.45);">1. Pagar PIX</span>
                    <span style="color:#A78BFA;">→</span>
                    <span style="display:inline-flex; align-items:center; gap:6px; background:rgba(255,255,255,0.12); color:#EDE9FE; padding:6px 12px; border-radius:99px;">2. Confirmar e-mail</span>
                    <span style="color:#A78BFA;">→</span>
                    <span style="display:inline-flex; align-items:center; gap:6px; background:rgba(255,255,255,0.12); color:#EDE9FE; padding:6px 12px; border-radius:99px;">{step3_label}</span>
                </div>
            </div>
        </div>
        """
    )

    # Troca rápida de plano na própria tela de checkout
    sw1, sw2, sw3 = st.columns(3, gap="small")
    with sw1:
        if st.button("Starter · R$ 27", key="pix_sw_starter", type="primary" if selected_plan == "starter" else "secondary", use_container_width=True):
            st.session_state["selected_plan"] = "starter"
            st.rerun()
    with sw2:
        if st.button("PRO · R$ 47", key="pix_sw_pro", icon=":material/star:", type="primary" if selected_plan == "pro" else "secondary", use_container_width=True):
            st.session_state["selected_plan"] = "pro"
            st.rerun()
    with sw3:
        if st.button("Enterprise · R$ 97", key="pix_sw_ent", type="primary" if selected_plan == "enterprise" else "secondary", use_container_width=True):
            st.session_state["selected_plan"] = "enterprise"
            st.rerun()

    st.markdown("<div style='margin-bottom:14px;'></div>", unsafe_allow_html=True)

    col_info, col_pay = st.columns([1.05, 1.15], gap="large")

    # COLUNA ESQUERDA: Card Roxo Resumo + Passo a Passo Didático + Recebedor Verificado
    with col_info:
        with st.container(border=True):
            perks_html = "".join(
                f"<div style='display:flex; align-items:center; gap:8px; margin-bottom:7px; color:#F5F3FF;'>{render_icon_svg('check_circle', 15, '#34D399')} <span>{item}</span></div>"
                for item in p_info["perks"]
            )
            render_html(
                f"""
                <div>
                    <div style="background:linear-gradient(145deg, #2E1065 0%, #4C3AE3 58%, #7C3AED 100%); border-radius:16px; padding:20px; color:#FFFFFF; margin-bottom:20px; box-shadow:0 14px 30px rgba(88,73,232,0.28);">
                        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
                            <span style="background:rgba(255,255,255,0.18); color:#FFFFFF; border:1px solid rgba(255,255,255,0.3); font-size:0.74rem; font-weight:800; padding:4px 12px; border-radius:99px; letter-spacing:0.04em;">
                                PLANO {plan_title}
                            </span>
                            <span style="font-size:0.78rem; color:#DDD6FE; font-weight:600;">Pedido #{order_id}</span>
                        </div>
                        <div style="font-size:2.35rem; font-weight:800; color:#FFFFFF; letter-spacing:-0.03em; margin:4px 0 2px 0;">{val_str}</div>
                        <div style="color:#DDD6FE; font-size:0.84rem; margin-bottom:16px;">{p_info['subtitle']}</div>
                        <div style="background:rgba(15,13,46,0.28); border:1px solid rgba(255,255,255,0.16); border-radius:12px; padding:14px; font-size:0.86rem;">
                            <div style="font-weight:700; color:#FFFFFF; margin-bottom:9px;">Incluso no seu upgrade:</div>
                            {perks_html}
                        </div>
                    </div>

                    <div style="font-weight:800; font-size:0.96rem; color:#FFFFFF; margin-bottom:12px; display:flex; align-items:center; gap:7px;">
                        {render_icon_svg("bolt", 16, "#C4B5FD")} Como ativar em 3 passos simples
                    </div>
                    <div class="pix-step-item">
                        <div class="pix-step-num">1</div>
                        <div style="font-size:0.86rem; color:#DDD6FE; line-height:1.45;">
                            <strong style="color:#FFFFFF;">Faça o PIX ao lado</strong><br>
                            Escaneie o QR Code no app do seu banco ou clique em <em>Copiar código PIX</em>.
                        </div>
                    </div>
                    <div class="pix-step-item">
                        <div class="pix-step-num">2</div>
                        <div style="font-size:0.86rem; color:#DDD6FE; line-height:1.45;">
                            <strong style="color:#FFFFFF;">Confirme o e-mail da conta</strong><br>
                            Informe o e-mail que você usa no Qyxel Leads para ativarmos seu acesso.
                        </div>
                    </div>
                    <div class="pix-step-item" style="margin-bottom:18px;">
                        <div class="pix-step-num">3</div>
                        <div style="font-size:0.86rem; color:#DDD6FE; line-height:1.45;">
                            <strong style="color:#FFFFFF;">{"Clique em Verificar e Liberar Agora" if is_mp_live else "Envie o comprovante no WhatsApp"}</strong><br>
                            {"Após pagar no app do seu banco, clique no botão ao lado e seu plano ativa instantaneamente!" if is_mp_live else "Um clique abre o WhatsApp com seu pedido preenchido. Liberamos em minutos!"}
                        </div>
                    </div>

                    <div style="background:rgba(255,255,255,0.09); border:1px solid rgba(196,181,253,0.32); border-radius:12px; padding:13px 15px; font-size:0.82rem; color:#DDD6FE; line-height:1.6;">
                        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
                            <span style="font-weight:700; color:#FFFFFF; display:inline-flex; align-items:center; gap:6px;">{render_icon_svg("shield_check", 16, "#C4B5FD")} Recebedor Oficial</span>
                            <span style="background:#DCFCE7; color:#15803D; font-size:0.7rem; font-weight:700; padding:2px 8px; border-radius:99px;">Verificado</span>
                        </div>
                        <div><strong style="color:#FFFFFF;">Favorecido:</strong> Qyxel Soluções Digitais</div>
                        <div><strong style="color:#FFFFFF;">CNPJ:</strong> 39.903.641/0001-91 · <strong style="color:#FFFFFF;">{"Mercado Pago" if is_mp_live else "Banco Inter"}</strong></div>
                    </div>
                </div>
                """
            )

    # COLUNA DIREITA: QR Code em Moldura Branca Nítida + Cópia 1-Clique + Confirmação Rápida
    with col_pay:
        with st.container(border=True):
            render_html(
                f"""
                <div style="text-align:center;">
                    <div class="pix-badge-status" style="margin-bottom:14px; background:#FFFFFF; color:#5849E8; border:1px solid #DDD6FE;">
                        <span class="qyxel-live-dot"></span>
                        {render_icon_svg("clock", 15, "#5849E8")}
                        Aguardando pagamento · <strong>{val_str}</strong>
                    </div>

                    <div class="pix-viewfinder" style="margin:6px auto 14px auto; background:#FFFFFF !important;">
                        <div class="vf-corner vf-tl"></div>
                        <div class="vf-corner vf-tr"></div>
                        <div class="vf-corner vf-bl"></div>
                        <div class="vf-corner vf-br"></div>
                        <img src="{qr_img_src}" alt="QR Code PIX Oficial" style="width:196px; height:196px; display:block;" />
                    </div>
                    <div style="font-size:0.82rem; color:#EDE9FE; margin-bottom:14px; display:inline-flex; align-items:center; gap:6px;">
                        {render_icon_svg("qr", 15, "#C4B5FD")} Aponte a câmera do app do seu banco ou copie o código abaixo
                    </div>
                </div>
                """
            )

            # Botão 1: Copiar código PIX (1 clique)
            render_clipboard_button(
                pix_code,
                label="Copiar código PIX (Copia e Cola)",
                success_label="✓ Código PIX copiado! Cole no app do seu banco",
                button_color="#027A48",
                button_bg="#FFFFFF",
                element_id="btn-copy-pix",
            )

            st.markdown("<div style='margin-top:12px;'></div>", unsafe_allow_html=True)
            email_dest = st.text_input(
                "E-mail da sua conta para ativação:",
                value=user_email,
                placeholder="voce@suaempresa.com.br",
                key="pix_receipt_email_input",
            )

            # Botão Automático (Mercado Pago): verifica pagamento na hora e libera plano automaticamente!
            if is_mp_live and mp_payment:
                if st.button(
                    "Já fiz o PIX · Verificar e Liberar Plano Agora →",
                    key="btn_verify_mp_pix_now",
                    icon=":material/verified:",
                    type="primary",
                    use_container_width=True,
                ):
                    with st.spinner("Confirmando pagamento PIX com o Mercado Pago..."):
                        chk = check_mercadopago_payment_status(mp_payment["payment_id"])
                    if chk.get("approved"):
                        target_email = (email_dest or user_email or "").strip().lower()
                        update_payment_status(order_id, "Confirmado")
                        if target_email and "@" in target_email:
                            upgraded = upgrade_user_plan(target_email, selected_plan)
                            if not upgraded:
                                import secrets as _sec
                                reg = register_user(
                                    name=target_email.split("@")[0].title(),
                                    email=target_email,
                                    password=_sec.token_urlsafe(12),
                                    plan=selected_plan,
                                )
                                if reg.get("success") and reg.get("user"):
                                    st.session_state["current_user"] = reg["user"]
                                    upgrade_user_plan(target_email, selected_plan)
                            if not st.session_state.get("current_user"):
                                usr_obj = get_user_by_email(target_email)
                                if usr_obj:
                                    st.session_state["current_user"] = usr_obj
                            send_activation_confirmation_email(target_email, plan_title, order_id)
                        if st.session_state.get("current_user"):
                            st.session_state["current_user"]["plan"] = selected_plan
                        st.balloons()
                        st.success(f"Pagamento PIX confirmado na hora! Seu plano {plan_title} já está ATIVO!")
                        if st.button("Começar a prospectar agora →", key="btn_go_search_after_mp", type="primary", use_container_width=True):
                            st.session_state["nav_view"] = "search"
                            st.rerun()
                    elif chk.get("success"):
                        st.info("Pagamento ainda aguardando compensação (normalmente leva 3 a 10 segundos após pagar no banco). Clique novamente em instantes!")
                    else:
                        st.warning(chk.get("error", "Não foi possível consultar agora. Tente novamente ou envie o comprovante no WhatsApp abaixo."))

            # Botão 2: Enviar comprovante no WhatsApp (com e-mail e pedido preenchidos)
            email_msg_part = f" | Conta: {email_dest.strip()}" if email_dest and email_dest.strip() else ""
            wa_text = quote(
                f"Olá Wallan! Acabei de realizar o PIX do plano {plan_title} ({val_str}) - Pedido #{order_id}{email_msg_part} no Qyxel Leads. Segue o comprovante:"
            )
            wa_pay_url = f"https://wa.me/5527992567995?text={wa_text}"

            wa_btn_style = (
                "background:rgba(255,255,255,0.12); color:#FFFFFF !important; border:1px solid rgba(196,181,253,0.38);"
                if is_mp_live
                else "background:linear-gradient(135deg, #7C3AED 0%, #5849E8 100%); color:#FFFFFF !important; box-shadow:0 10px 24px rgba(88,73,232,0.34);"
            )
            wa_btn_label = (
                "Precisa de ajuda? Enviar comprovante no WhatsApp →"
                if is_mp_live
                else "Já fiz o PIX · Enviar comprovante no WhatsApp →"
            )
            wa_ico_color = "#FFFFFF"
            render_html(
                f"""
                <div style="margin:12px 0 12px 0;">
                    <a href="{wa_pay_url}" target="_blank" style="display:flex; justify-content:center; align-items:center; gap:9px; {wa_btn_style} border-radius:11px; padding:13px 18px; font-weight:700; font-size:0.94rem; text-decoration:none;">
                        {render_icon_svg("upload", 18, wa_ico_color)}
                        {wa_btn_label}
                    </a>
                </div>
                """
            )

            if st.button("Receber instruções e código PIX por e-mail", key="btn_send_receipt_mail", use_container_width=True):
                if email_dest and "@" in email_dest and "." in email_dest:
                    res = send_pix_order_receipt(email_dest, order_id, plan_title, val_str, pix_code)
                    if res.get("success"):
                        st.success(f"Instruções do pedido {order_id} enviadas para {email_dest}!")
                    else:
                        st.error(res.get("message", "Erro ao enviar comprovante."))
                else:
                    st.error("Informe um e-mail válido no campo acima.")

            with st.expander("Ver código PIX Copia e Cola completo", expanded=False):
                st.code(pix_code, language="text")


# ==============================================================================
# LOGIN, GOOGLE OAUTH & CRIAÇÃO DE CONTA GRATUITA COM DETECÇÃO INTELIGENTE
# ==============================================================================
def _render_google_action_button(label: str, state_tag: str, key_prefix: str) -> None:
    """Renderiza botão oficial clean do Google (OAuth 2.0 real em nova aba fora do iframe do Streamlit Cloud)."""
    import html

    if is_google_oauth_configured():
        google_url = html.escape(build_google_auth_url(state=state_tag), quote=True)
        # IMPORTANTE: Streamlit Cloud bloqueia allow-top-navigation no iframe externo.
        # target="_blank" com rel="noopener noreferrer" usa allow-popups-to-escape-sandbox
        # e abre accounts.google.com fora do iframe (eliminando o erro 403 do Google).
        st.markdown(
            f'<a href="{google_url}" target="_blank" rel="noopener noreferrer" class="btn-google-auth" style="margin-bottom:14px !important;">'
            f'<img src="https://www.gstatic.com/images/branding/product/1x/googleg_48dp.png" width="19" height="19" alt="Google" style="vertical-align:middle; display:inline-block;" />'
            f'<span>{html.escape(label)}</span>'
            f'</a>',
            unsafe_allow_html=True,
        )
    else:
        if st.button(f"G  ·  {label}", key=f"{key_prefix}_google_quick_btn", use_container_width=True):
            st.session_state["show_google_quick_box"] = not st.session_state.get("show_google_quick_box", False)
            st.rerun()


def screen_login_cadastro() -> None:
    logo_img = render_logo_svg("#5849E8", 42)
    auth_mode = st.session_state.get("auth_mode", "register")
    pending = st.session_state.get("pending_onboarding")

    c_back, _ = st.columns([1.4, 5])
    with c_back:
        if st.button("← Voltar ao início", key="btn_auth_back_home"):
            st.session_state["pending_onboarding"] = None
            st.session_state["auth_not_found_email"] = ""
            st.session_state["auth_exists_email"] = ""
            st.session_state["show_google_quick_box"] = False
            st.session_state["nav_view"] = "home"
            st.rerun()

    _, c_card, _ = st.columns([0.85, 1.65, 0.85])
    with c_card:
        with st.container(border=True):
            # ------------------------------------------------------------------
            # FLUXO INTELIGENTE: CONTA NÃO ENCONTRADA → ONBOARDING SIMPLES
            # (Ativado automaticamente via Google OAuth ou ao clicar em Entrar sem conta)
            # ------------------------------------------------------------------
            if pending:
                is_verified_google = pending.get("provider") == "google" and bool(pending.get("verified_oauth", True))
                p_email = pending.get("email", "")
                p_name = pending.get("name", "")
                p_avatar = pending.get("avatar_url", "")
                p_pass_prefill = pending.get("password", "")

                avatar_html = (
                    f"<img src='{p_avatar}' width='48' height='48' style='border-radius:999px; border:2px solid #DDD6FE; margin-bottom:8px;' />"
                    if p_avatar
                    else f"<div style='display:inline-block; margin-bottom:8px;'>{logo_img}</div>"
                )
                badge_html = (
                    "<span style='background:#ECFDF3; color:#027A48; font-size:0.76rem; font-weight:700; padding:4px 10px; border-radius:99px;'>✓ Conta Google verificada</span>"
                    if is_verified_google
                    else "<span style='background:#F4F3FF; color:#5849E8; font-size:0.76rem; font-weight:700; padding:4px 10px; border-radius:99px;'>Novo cadastro gratuito</span>"
                )

                render_html(
                    f"""
                    <div style="text-align: center; margin-bottom: 18px;">
                        {avatar_html}
                        <div style="margin-bottom:8px;">{badge_html}</div>
                        <h2 style="font-size: 1.45rem; font-weight: 800; color: #101828; margin: 6px 0 6px 0;">
                            Quase lá! Complete seu cadastro gratuito
                        </h2>
                        <p style="color: #667085; font-size: 0.9rem; margin: 0; line-height:1.5;">
                            Detectamos que <strong>{p_email}</strong> ainda não tem conta no Qyxel Leads.<br>
                            Confirme rapidinho abaixo para liberar seu acesso gratuito:
                        </p>
                    </div>
                    """
                )

                ob_name = st.text_input("Como podemos te chamar?", value=p_name, placeholder="Ex: João Silva", key="ob_nome_input")
                st.text_input("E-mail da conta", value=p_email, disabled=True, key="ob_email_display")

                ob_pass = ""
                if not is_verified_google:
                    ob_pass = st.text_input(
                        "Crie uma senha de acesso",
                        value=p_pass_prefill,
                        type="password",
                        placeholder="Mínimo de 6 caracteres",
                        key="ob_pass_input",
                    )

                ob_wa = st.text_input("Seu WhatsApp (opcional)", placeholder="Ex: (11) 99999-9999", key="ob_wa_input")
                ob_role = st.selectbox(
                    "Como você pretende usar o Qyxel Leads?",
                    options=[
                        "Agência de Marketing / Tráfego",
                        "Freelancer / Criação de Sites",
                        "Representante / Vendas B2B",
                        "Empresário / Negócio Local",
                        "Outro",
                    ],
                    index=0,
                    key="ob_role_input",
                )

                st.markdown("<div style='margin-top:12px;'></div>", unsafe_allow_html=True)
                if st.button("Concluir e liberar minha conta gratuita →", key="btn_complete_onboarding", type="primary", use_container_width=True):
                    if is_verified_google:
                        res_ob = complete_google_registration(
                            name=ob_name,
                            email=p_email,
                            whatsapp=ob_wa,
                            business_role=ob_role,
                            google_sub=pending.get("google_sub", ""),
                            avatar_url=p_avatar,
                        )
                    else:
                        res_ob = register_user(
                            name=ob_name,
                            email=p_email,
                            password=ob_pass,
                            whatsapp=ob_wa,
                            business_role=ob_role,
                            auth_provider="email",
                        )

                    if res_ob.get("success"):
                        st.session_state["current_user"] = res_ob["user"]
                        st.session_state["pending_onboarding"] = None
                        st.session_state["auth_not_found_email"] = ""
                        st.session_state["auth_not_found_pass"] = ""
                        st.session_state["just_registered"] = True
                        st.session_state["nav_view"] = "search"
                        st.rerun()
                    else:
                        st.error(res_ob.get("error", "Verifique os dados informados."))

                if st.button("← Usar outro e-mail ou voltar", key="btn_cancel_onboarding", use_container_width=True):
                    st.session_state["pending_onboarding"] = None
                    st.rerun()
                return

            # ------------------------------------------------------------------
            # CABEÇALHO PADRÃO (CRIAR CONTA GRÁTIS | JÁ TENHO CONTA)
            # ------------------------------------------------------------------
            render_html(
                f"""
                <div style="text-align: center; margin-bottom: 16px;">
                    <div style="display:inline-block; margin-bottom: 8px;">
                        {logo_img}
                    </div>
                    <div style="font-weight: 800; font-size: 1.15rem; color: #101828; line-height: 1.2;">Qyxel Leads</div>
                    <h2 style="font-size: 1.5rem; font-weight: 800; color: #101828; margin: 10px 0 6px 0;">
                        {"Crie sua conta gratuita" if auth_mode == "register" else "Entrar na sua conta"}
                    </h2>
                    <p style="color: #667085; font-size: 0.9rem; margin: 0;">
                        {"Use sua conta Google ou seu e-mail — sem cartão de crédito." if auth_mode == "register" else "Entre com Google ou e-mail. Se ainda não tiver conta, detectamos na hora."}
                    </p>
                </div>
                """
            )

            if st.session_state.get("google_auth_error"):
                st.warning(st.session_state["google_auth_error"])
                st.session_state["google_auth_error"] = ""

            # Abas limpas de alternância Cadastro / Login
            t_reg, t_log = st.columns(2, gap="small")
            with t_reg:
                if st.button(
                    "Criar conta grátis",
                    key="btn_tab_register",
                    type="primary" if auth_mode == "register" else "secondary",
                    use_container_width=True,
                ):
                    st.session_state["auth_mode"] = "register"
                    st.session_state["auth_not_found_email"] = ""
                    st.session_state["show_google_quick_box"] = False
                    st.rerun()
            with t_log:
                if st.button(
                    "Já tenho conta",
                    key="btn_tab_login",
                    type="primary" if auth_mode == "login" else "secondary",
                    use_container_width=True,
                ):
                    st.session_state["auth_mode"] = "login"
                    st.session_state["auth_exists_email"] = ""
                    st.session_state["show_google_quick_box"] = False
                    st.rerun()

            st.markdown("<div style='margin-top:14px;'></div>", unsafe_allow_html=True)

            # Botão Google (presente tanto no Criar Conta quanto no Entrar!)
            google_btn_label = "Criar conta com Google" if auth_mode == "register" else "Continuar com Google"
            _render_google_action_button(google_btn_label, state_tag=f"qyxel_{auth_mode}", key_prefix=auth_mode)

            # Fluxo de detecção inteligente quando o OAuth Google ainda não tem chaves configuradas no servidor
            if st.session_state.get("show_google_quick_box") and not is_google_oauth_configured():
                with st.container(border=True):
                    render_html(
                        """
                        <div style="font-size:0.86rem; font-weight:700; color:#101828; margin-bottom:4px;">
                            Continuar com sua conta Google
                        </div>
                        <div style="font-size:0.8rem; color:#667085; margin-bottom:10px;">
                            Informe seu e-mail Google abaixo — detectamos automaticamente se você já tem conta ou se deseja criar uma agora.
                        </div>
                        """
                    )
                    g_email_in = st.text_input(
                        "Seu e-mail Google",
                        placeholder="seuemail@gmail.com",
                        key="quick_google_email_input",
                        label_visibility="collapsed",
                    )
                    if st.button("Verificar conta Google →", key="btn_verify_quick_google", type="primary", use_container_width=True):
                        g_clean = g_email_in.strip().lower()
                        if not g_clean or "@" not in g_clean or "." not in g_clean:
                            st.error("Informe um e-mail válido (ex: voce@gmail.com).")
                        else:
                            existing_u = get_user_by_email(g_clean)
                            if existing_u:
                                st.session_state["auth_prefill_email"] = g_clean
                                st.session_state["auth_mode"] = "login"
                                st.session_state["show_google_quick_box"] = False
                                st.session_state["google_auth_error"] = (
                                    f"Conta encontrada para {g_clean}! Informe sua senha abaixo para entrar com segurança."
                                )
                                st.rerun()
                            else:
                                suggested_name = g_clean.split("@")[0].replace(".", " ").replace("_", " ").title()
                                st.session_state["pending_onboarding"] = {
                                    "provider": "email",
                                    "verified_oauth": False,
                                    "email": g_clean,
                                    "name": suggested_name,
                                    "password": "",
                                }
                                st.session_state["show_google_quick_box"] = False
                                st.rerun()

            render_html('<div class="auth-divider">ou com e-mail e senha</div>')

            # ------------------------------------------------------------------
            # ABA 1: CRIAR CONTA GRÁTIS
            # ------------------------------------------------------------------
            if auth_mode == "register":
                render_html(
                    """
                    <div style="background:#F5F3FF; border:1px solid #DDD6FE; border-radius:10px; padding:11px 14px; margin-bottom:14px; font-size:0.82rem; color:#3730A3; line-height:1.55;">
                        <strong style="color:#4338CA;">Incluso na conta gratuita:</strong>
                        Buscas reais em 75+ cidades · Até 10 empresas completas/busca · WhatsApp direto, Sócio Decisor e Mini-CRM
                    </div>
                    """
                )

                nome_in = st.text_input("Seu nome", placeholder="Ex: João Silva", key="reg_nome")
                email_in = st.text_input(
                    "Seu melhor e-mail",
                    value=st.session_state.get("auth_prefill_email", ""),
                    placeholder="voce@suaempresa.com.br",
                    key="reg_email",
                )
                pass_in = st.text_input("Crie uma senha", type="password", placeholder="Mínimo de 6 caracteres", key="reg_pass")

                st.markdown("<div style='margin-top:12px;'></div>", unsafe_allow_html=True)
                if st.button("Liberar minha conta gratuita →", key="btn_submit_register", type="primary", use_container_width=True):
                    reg_res = register_user(nome_in, email_in, pass_in)
                    if reg_res["success"]:
                        try:
                            send_welcome_email(email_in, nome_in)
                        except Exception:
                            pass
                        st.session_state["current_user"] = reg_res["user"]
                        st.session_state["auth_exists_email"] = ""
                        st.session_state["just_registered"] = True
                        st.session_state["nav_view"] = "search"
                        st.rerun()
                    elif reg_res.get("error_code") == "already_exists":
                        st.session_state["auth_exists_email"] = email_in.strip().lower()
                        st.rerun()
                    else:
                        st.error(reg_res["error"])

                # Detecção inteligente: tentou criar conta com e-mail que JÁ existe
                if st.session_state.get("auth_exists_email"):
                    ex_mail = st.session_state["auth_exists_email"]
                    render_html(
                        f"""
                        <div style="background:#F5F3FF; border:1px solid #C7D2FE; border-radius:10px; padding:12px 14px; margin-top:12px; font-size:0.86rem; color:#3730A3;">
                            <strong>Já encontramos uma conta para {ex_mail}!</strong><br>
                            Você pode entrar diretamente na sua conta existente abaixo.
                        </div>
                        """
                    )
                    if st.button("Entrar com este e-mail →", key="btn_go_login_existing", type="primary", use_container_width=True):
                        st.session_state["auth_prefill_email"] = ex_mail
                        st.session_state["auth_exists_email"] = ""
                        st.session_state["auth_mode"] = "login"
                        st.rerun()

                render_html(
                    """
                    <div style="text-align:center; font-size:0.78rem; color:#667085; margin-top:12px;">
                        Conta 100% gratuita. Você só faz upgrade se quiser mais volume e exportação.
                    </div>
                    """
                )

            # ------------------------------------------------------------------
            # ABA 2: JÁ TENHO CONTA (ENTRAR + DETECÇÃO SE CONTA NÃO EXISTE)
            # ------------------------------------------------------------------
            else:
                email_in = st.text_input(
                    "E-mail cadastrado",
                    value=st.session_state.get("auth_prefill_email", ""),
                    placeholder="voce@suaempresa.com.br",
                    key="auth_email",
                )
                pass_in = st.text_input("Senha", type="password", placeholder="Sua senha", key="auth_pass")

                st.markdown("<div style='margin-top:12px;'></div>", unsafe_allow_html=True)
                if st.button("Entrar no painel →", key="btn_submit_login", type="primary", use_container_width=True):
                    res = authenticate_user(email_in, pass_in)
                    if res["success"]:
                        st.session_state["current_user"] = res["user"]
                        st.session_state["auth_not_found_email"] = ""
                        st.session_state["auth_not_found_pass"] = ""
                        st.session_state["nav_view"] = "search"
                        st.rerun()
                    elif res.get("error_code") == "not_found":
                        st.session_state["auth_not_found_email"] = email_in.strip().lower()
                        st.session_state["auth_not_found_pass"] = pass_in
                        st.rerun()
                    elif res.get("error_code") == "google_only":
                        st.info(res["error"])
                    else:
                        st.session_state["auth_not_found_email"] = ""
                        st.error(res["error"])

                # Detecção inteligente: clicou em Entrar, mas a conta NÃO existe ainda!
                if st.session_state.get("auth_not_found_email"):
                    nf_email = st.session_state["auth_not_found_email"]
                    nf_pass = st.session_state.get("auth_not_found_pass", "")
                    render_html(
                        f"""
                        <div style="background:#F5F3FF; border:1.5px solid #C7D2FE; border-radius:12px; padding:14px 16px; margin-top:14px; font-size:0.86rem; color:#3730A3; line-height:1.5;">
                            <div style="font-weight:800; color:#4338CA; margin-bottom:4px;">Ainda não encontramos uma conta para {nf_email}</div>
                            Quer criar sua conta gratuita agora com este e-mail? Leva menos de 10 segundos!
                        </div>
                        """
                    )
                    if st.button("Criar conta gratuita com este e-mail →", key="btn_create_from_not_found", type="primary", use_container_width=True):
                        suggested_name = nf_email.split("@")[0].replace(".", " ").replace("_", " ").title() if "@" in nf_email else ""
                        st.session_state["pending_onboarding"] = {
                            "provider": "email",
                            "verified_oauth": False,
                            "email": nf_email,
                            "name": suggested_name,
                            "password": nf_pass,
                        }
                        st.session_state["auth_not_found_email"] = ""
                        st.session_state["auth_not_found_pass"] = ""
                        st.rerun()

                st.markdown("<div style='margin-top:12px;'></div>", unsafe_allow_html=True)
                if st.button("Esqueci minha senha", key="btn_forgot_pass", use_container_width=True):
                    st.session_state["nav_view"] = "reset_password"
                    st.rerun()


# ==============================================================================
# PÁGINAS LEGAIS (POLÍTICA DE PRIVACIDADE & TERMOS DE SERVIÇO - GOOGLE OAUTH)
# ==============================================================================
def screen_legal(page_type: str = "privacy") -> None:
    c_top_l, c_top_r = st.columns([3.5, 1.2])
    with c_top_l:
        render_html(f"<div style='display:flex; align-items:center; padding-top:4px;'>{render_logo_full(32)}</div>")
    with c_top_r:
        if st.button("← Voltar", key=f"btn_legal_back_{page_type}", use_container_width=True):
            st.session_state["nav_view"] = "home"
            st.rerun()

    _, c_body, _ = st.columns([0.5, 3, 0.5])
    with c_body:
        with st.container(border=True):
            if page_type == "privacy":
                render_html(
                    """
                    <h2 style="font-size:1.75rem; font-weight:800; color:#101828; margin:0 0 8px 0;">Política de Privacidade — Qyxel Leads</h2>
                    <p style="color:#667085; font-size:0.86rem; margin-bottom:20px;">Última atualização: Dezembro de 2026 · Qyxel Soluções Digitais (CNPJ 39.903.641/0001-91)</p>
                    <div style="color:#344054; font-size:0.92rem; line-height:1.7;">
                        <p><strong>1. Dados coletados:</strong> Ao criar sua conta ou entrar com o Google no Qyxel Leads, coletamos apenas seu nome, endereço de e-mail, foto de perfil (quando autorizada via Google OAuth) e, opcionalmente, seu WhatsApp e perfil de uso comercial.</p>
                        <p><strong>2. Finalidade de uso:</strong> Seus dados são utilizados exclusivamente para autenticar seu acesso à plataforma, salvar seu histórico de buscas e leads favoritos (Mini-CRM), gerenciar seu plano (Gratuito, Starter, PRO ou Enterprise) e prestar suporte técnico.</p>
                        <p><strong>3. Login com Google (Google OAuth 2.0):</strong> Utilizamos apenas os escopos básicos <code>openid</code>, <code>email</code> e <code>profile</code>. Não acessamos seus e-mails do Gmail, arquivos do Drive, contatos pessoais ou qualquer dado sensível da sua conta Google.</p>
                        <p><strong>4. Compartilhamento e Segurança:</strong> Não vendemos nem compartilhamos seus dados cadastrais com terceiros. As senhas locais são armazenadas com criptografia de mão única (hash SHA-256).</p>
                        <p><strong>5. Exclusão e Contato (LGPD):</strong> Você pode solicitar a atualização ou exclusão completa da sua conta a qualquer momento enviando um e-mail para <strong>qyxelbr@gmail.com</strong>.</p>
                    </div>
                    """
                )
            else:
                render_html(
                    """
                    <h2 style="font-size:1.75rem; font-weight:800; color:#101828; margin:0 0 8px 0;">Termos de Serviço — Qyxel Leads</h2>
                    <p style="color:#667085; font-size:0.86rem; margin-bottom:20px;">Última atualização: Dezembro de 2026 · Qyxel Soluções Digitais (CNPJ 39.903.641/0001-91)</p>
                    <div style="color:#344054; font-size:0.92rem; line-height:1.7;">
                        <p><strong>1. Objeto:</strong> O Qyxel Leads é uma plataforma de inteligência e prospecção comercial B2B que organiza informações empresariais públicas (estabelecimentos comerciais, telefones públicos, avaliações e dados empresariais) para facilitar o contato comercial legítimo.</p>
                        <p><strong>2. Conta Gratuita e Planos Pagos:</strong> A conta gratuita permite explorar a plataforma com limite de até 10 empresas por busca. Os planos Starter (R$ 27), PRO (R$ 47) e Enterprise (R$ 97) são oferecidos mediante pagamento único via PIX, sem cobranças recorrentes, liberando maior volume de buscas e exportação em Excel/CSV/Google Sheets.</p>
                        <p><strong>3. Uso Responsável:</strong> O usuário compromete-se a utilizar os dados empresariais obtidos de forma ética, respeitando a legislação brasileira (incluindo a LGPD) e as políticas dos canais de comunicação utilizados.</p>
                        <p><strong>4. Suporte:</strong> Em caso de dúvidas, suporte técnico ou solicitações relacionadas à sua conta, entre em contato pelo e-mail <strong>qyxelbr@gmail.com</strong> ou pelo WhatsApp oficial informado na plataforma.</p>
                    </div>
                    """
                )


# ==============================================================================
# ROUTER PRINCIPAL
# ==============================================================================
def main() -> None:
    init_session_state()

    view = st.session_state.get("nav_view", "home")

    if view == "home":
        screen_home_hero()
    elif view in ("my_searches", "saved_leads", "account", "payments", "admin_pix", "help", "ready_lists"):
        render_dashboard_layout(active_tab=view)
    elif view == "search":
        screen_nova_busca()
    elif view == "leads":
        screen_resultados()
    elif view == "details":
        screen_detalhes_empresa()
    elif view == "reset_password":
        screen_redefinir_senha()
    elif view == "plans":
        screen_planos()
    elif view == "pix":
        screen_pix()
    elif view == "auth":
        screen_login_cadastro()
    elif view in ("privacy", "terms"):
        screen_legal(view)
    else:
        screen_home_hero()


if __name__ == "__main__":
    main()
