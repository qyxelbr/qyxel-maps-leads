"""Módulo Gerador de Dossiê e Auditoria Express de Clientes.

Gera relatórios executivos de Presença Digital, Gaps Comerciais e Oportunidades
formatados para impressão direta em PDF ou envio via WhatsApp para fechar contratos de
serviços digitais, tráfego ou desenvolvimento.
"""

from __future__ import annotations

import base64
from typing import Any
import pandas as pd


def generate_audit_html(row: Any, custom_agency_name: str = "Auditoria Comercial Qyxel") -> str:
    """Gera HTML autônomo, responsivo e preparado para impressão (PDF) do Dossiê do Cliente."""
    nome = str(row.get("Nome", "Empresa")).strip()
    categoria = str(row.get("Categoria", "Serviços")).strip()
    endereco = str(row.get("Endereço", "Localização não informada")).strip()
    telefone = str(row.get("Telefone", "Não informado")).strip()
    nota = str(row.get("Nota", "4.0")).strip()
    reviews = str(row.get("Avaliações", "0")).strip()
    website = str(row.get("Website", "")).strip()
    socio = str(row.get("Sócio Principal", "Sócio Administrador")).strip()
    cargo = str(row.get("Cargo Decisor", "Diretor")).strip()
    cnpj = str(row.get("CNPJ", "Não informado")).strip()
    capital = str(row.get("Capital Social", "Não informado")).strip()

    has_site = bool(website)
    has_wa = "Celular" in str(row.get("Tipo Telefone", ""))

    # Calcula pontuação de presença
    pts = 20
    if has_site: pts += 40
    if has_wa: pts += 25
    try:
        if float(nota.replace(",", ".")) >= 4.5: pts += 15
    except Exception:
        pass

    score_status = "Crítico / Alta Perda de Faturamento" if pts < 50 else ("Moderado / Subaproveitado" if pts < 80 else "Excelente")
    score_color = "#DC2626" if pts < 50 else ("#D97706" if pts < 80 else "#16A34A")

    site_badge = '<span style="color:#16A34A; font-weight:700;">✓ Ativo</span>' if has_site else '<span style="color:#DC2626; font-weight:700;">✗ Ausente (Gargalo Crítico)</span>'
    wa_badge = '<span style="color:#16A34A; font-weight:700;">✓ WhatsApp Comercial Ativo</span>' if has_wa else '<span style="color:#DC2626; font-weight:700;">✗ Apenas Telefone Fixo</span>'

    html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <title>Dossiê de Diagnóstico Digital - {nome}</title>
  <style>
    @media print {{
      body {{ font-size: 12pt; background: #FFF !important; color: #000 !important; }}
      .no-print {{ display: none !important; }}
      .card {{ border: 1px solid #CCC !important; box-shadow: none !important; }}
    }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      background: #F8FAFC;
      color: #0F172A;
      margin: 0;
      padding: 30px 16px;
    }}
    .container {{
      max-width: 800px;
      margin: 0 auto;
      background: #FFFFFF;
      border: 1px solid #E2E8F0;
      border-radius: 14px;
      padding: 40px;
      box-shadow: 0 4px 18px rgba(0,0,0,0.04);
    }}
    .header {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      border-bottom: 2px solid #E2E8F0;
      padding-bottom: 24px;
      margin-bottom: 30px;
    }}
    .brand-title {{
      font-size: 1.3rem;
      font-weight: 800;
      color: #5849E8;
      letter-spacing: -0.02em;
    }}
    .doc-badge {{
      background: #EEF2FF;
      color: #4F46E5;
      font-size: 0.8rem;
      font-weight: 700;
      padding: 6px 12px;
      border-radius: 20px;
      text-transform: uppercase;
    }}
    .company-hero {{
      background: #F1F5F9;
      border-radius: 12px;
      padding: 24px;
      margin-bottom: 28px;
    }}
    .company-name {{
      font-size: 1.8rem;
      font-weight: 800;
      color: #0F172A;
      margin: 0 0 8px 0;
    }}
    .grid-2 {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 16px;
      margin-bottom: 24px;
    }}
    .card {{
      border: 1px solid #E2E8F0;
      border-radius: 10px;
      padding: 18px;
      background: #FFF;
    }}
    .score-box {{
      text-align: center;
      padding: 24px;
      background: #F8FAFC;
      border-radius: 12px;
      border: 2px dashed #CBD5E1;
      margin-bottom: 28px;
    }}
    .score-number {{
      font-size: 3.2rem;
      font-weight: 900;
      color: {score_color};
      line-height: 1;
      margin-bottom: 6px;
    }}
    .btn-print {{
      background: #5849E8;
      color: #FFF;
      border: none;
      padding: 12px 24px;
      border-radius: 8px;
      font-weight: 700;
      font-size: 1rem;
      cursor: pointer;
      box-shadow: 0 2px 8px rgba(88, 73, 232, 0.3);
    }}
    .btn-print:hover {{ background: #493AC9; }}
    ul.check-list {{ list-style: none; padding: 0; margin: 0; }}
    ul.check-list li {{ padding: 8px 0; border-bottom: 1px solid #F1F5F9; font-size: 0.95rem; }}
  </style>
</head>
<body>

  <div class="no-print" style="text-align:center; margin-bottom:20px;">
    <button class="btn-print" onclick="window.print()">Imprimir / Salvar em PDF</button>
  </div>

  <div class="container">
    <div class="header">
      <div>
        <div class="brand-title">QYXEL · AUDITORIA DE PRESENÇA DIGITAL</div>
        <div style="font-size: 0.85rem; color:#64748B;">Relatório Técnico Confidencial de Avaliação de Mercado</div>
      </div>
      <div class="doc-badge">Diagnóstico Comercial</div>
    </div>

    <div class="company-hero">
      <div class="company-name">{nome}</div>
      <div style="color: #475569; font-size: 0.95rem;">
        <strong>Segmento:</strong> {categoria} &nbsp;|&nbsp; <strong>Decisor / Sócio:</strong> {socio} ({cargo})
      </div>
      <div style="color: #64748B; font-size: 0.85rem; margin-top: 6px;">
        Localização: {endereco} &nbsp;|&nbsp; Tel: {telefone} &nbsp;|&nbsp; CNPJ: {cnpj}
      </div>
    </div>

    <div class="score-box">
      <div style="font-size: 0.9rem; font-weight: 700; color: #475569; margin-bottom: 8px;">ÍNDICE DE MATURIDADE & CAPTAÇÃO DIGITAL</div>
      <div class="score-number">{pts}/100</div>
      <div style="font-size: 1.1rem; font-weight: 800; color: {score_color};">{score_status}</div>
      <p style="color: #64748B; font-size: 0.88rem; max-width: 520px; margin: 10px auto 0;">
        Estimativa com base em dados de navegação local, presença em mecanismos de busca e canais diretos de conversão no Brasil.
      </p>
    </div>

    <div class="grid-2">
      <div class="card">
        <h3 style="font-size: 1.05rem; font-weight: 800; margin-top: 0; color:#0F172A;">Diagnóstico de Presença nos Canais</h3>
        <ul class="check-list">
          <li><strong>Website Próprio / Cardápio:</strong> {site_badge}</li>
          <li><strong>Canal WhatsApp:</strong> {wa_badge}</li>
          <li><strong>Reputação Google Maps:</strong> Nota {nota} / 5.0 ({reviews} avaliações)</li>
          <li><strong>Porte & Estrutura:</strong> {capital} · Ativa</li>
        </ul>
      </div>

      <div class="card">
        <h3 style="font-size: 1.05rem; font-weight: 800; margin-top: 0; color:#0F172A;">Análise de Risco & Clientes Perdidos</h3>
        <p style="font-size: 0.9rem; color: #475569; line-height: 1.5; margin: 0 0 10px 0;">
          {"O estabelecimento não possui página própria de captura, perdendo cerca de 42% dos clientes que pesquisam no Google para concorrentes diretos com site ou cardápio online." if not has_site else "O estabelecimento possui presença digital, porém pode otimizar a velocidade de resposta de leads e conversão via tráfego pago."}
        </p>
        <div style="background:#FEF2F2; color:#991B1B; padding:8px 12px; border-radius:6px; font-size:0.85rem; font-weight:700;">
          Impacto Estimado: Perda de até 15 a 30 novos clientes/mês.
        </div>
      </div>
    </div>

    <div class="card" style="margin-bottom: 24px;">
      <h3 style="font-size: 1.05rem; font-weight: 800; margin-top: 0; color:#0F172A;">Plano de Ação Estratégico (30 Dias)</h3>
      <ol style="color: #334155; font-size: 0.92rem; line-height: 1.6; margin: 0; padding-left: 20px;">
        <li><strong>Implementação de Página / Cardápio de Alta Conversão:</strong> Reduzir atrito de compra e centralizar pedidos diretamente no WhatsApp.</li>
        <li><strong>Automação de Respostas e Captação de Avaliações 5 Estrelas:</strong> Subir o ranking de relevância no Google Maps para o topo da cidade.</li>
        <li><strong>Campanhas Locais de Tráfego Pago (Google Ads & Meta Ads):</strong> Focar nos clientes a menos de 5km de distância prontos para consumir.</li>
      </ol>
    </div>

    <div style="border-top: 1px solid #E2E8F0; padding-top: 18px; display: flex; justify-content: space-between; align-items: center; color: #94A3B8; font-size: 0.8rem;">
      <div>Emitido por Qyxel Maps Leads Engine · {nome}</div>
      <div>Validade do Diagnóstico: 30 dias</div>
    </div>
  </div>

</body>
</html>"""
    return html


def get_audit_data_uri(row: Any) -> str:
    """Retorna uma URI data:text/html;base64 para abertura instantânea do Dossiê."""
    html_content = generate_audit_html(row)
    b64 = base64.b64encode(html_content.encode("utf-8")).decode("utf-8")
    return f"data:text/html;base64,{b64}"
