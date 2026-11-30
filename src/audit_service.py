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


def generate_audit_pdf_bytes(row: Any) -> bytes:
    """Gera um arquivo PDF binário profissional de auditoria do cliente."""
    from io import BytesIO
    from reportlab.lib.pagesizes import letter
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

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

    pts = 20
    if has_site: pts += 40
    if has_wa: pts += 25
    try:
        if float(nota.replace(",", ".")) >= 4.5: pts += 15
    except Exception:
        pass

    score_status = "Crítico / Alta Perda de Faturamento" if pts < 50 else ("Moderado / Subaproveitado" if pts < 80 else "Excelente Presença")
    score_hex = "#DC2626" if pts < 50 else ("#D97706" if pts < 80 else "#16A34A")

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle('TitleStyle', parent=styles['Heading1'], fontSize=15, leading=19, textColor=colors.HexColor('#5849E8'), spaceAfter=2)
    sub_style = ParagraphStyle('SubStyle', parent=styles['Normal'], fontSize=8.5, leading=12, textColor=colors.HexColor('#64748B'), spaceAfter=10)
    h2_style = ParagraphStyle('H2Style', parent=styles['Heading2'], fontSize=10.5, leading=14, textColor=colors.HexColor('#0F172A'), spaceBefore=8, spaceAfter=4)
    body_style = ParagraphStyle('BodyStyle', parent=styles['Normal'], fontSize=8.5, leading=12, textColor=colors.HexColor('#334155'))
    score_num_style = ParagraphStyle('ScoreNum', parent=styles['Normal'], fontSize=28, leading=32, fontName='Helvetica-Bold', textColor=colors.HexColor(score_hex), alignment=1)
    score_lbl_style = ParagraphStyle('ScoreLbl', parent=styles['Normal'], fontSize=10, leading=14, fontName='Helvetica-Bold', textColor=colors.HexColor(score_hex), alignment=1)

    story = []
    story.append(Paragraph("QYXEL · AUDITORIA DE PRESENÇA DIGITAL & DIAGNÓSTICO", title_style))
    story.append(Paragraph("Relatório Técnico Confidencial de Qualificação de Lead e Inteligência Comercial", sub_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#E2E8F0"), spaceAfter=10))

    site_str = website if website else "Sem website cadastrado"
    data_empresa = [
        [Paragraph(f"<b>Empresa:</b> {nome}", body_style), Paragraph(f"<b>Segmento:</b> {categoria}", body_style)],
        [Paragraph(f"<b>Sócio Decisor:</b> {socio} ({cargo})", body_style), Paragraph(f"<b>CNPJ:</b> {cnpj}", body_style)],
        [Paragraph(f"<b>Telefone / WhatsApp:</b> {telefone}", body_style), Paragraph(f"<b>Capital Social:</b> {capital}", body_style)],
        [Paragraph(f"<b>Localização:</b> {endereco}", body_style), Paragraph(f"<b>Website:</b> {site_str}", body_style)],
    ]
    t_cad = Table(data_empresa, colWidths=[270, 270])
    t_cad.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#F8FAFC')),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#CBD5E1')),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor('#E2E8F0')),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
    ]))
    story.append(t_cad)
    story.append(Spacer(1, 10))

    score_data = [
        [Paragraph("ÍNDICE DE MATURIDADE & CAPTAÇÃO DIGITAL", ParagraphStyle('ScoreH', parent=styles['Normal'], fontSize=8.5, leading=11, fontName='Helvetica-Bold', textColor=colors.HexColor('#475569'), alignment=1))],
        [Paragraph(f"{pts}/100", score_num_style)],
        [Paragraph(score_status, score_lbl_style)],
        [Paragraph("Estimativa baseada em dados de navegação local, presença no Google Maps e canais diretos de conversão.", ParagraphStyle('ScoreSub', parent=styles['Normal'], fontSize=7.5, leading=10, textColor=colors.HexColor('#64748B'), alignment=1))],
    ]
    t_score = Table(score_data, colWidths=[540])
    t_score.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#F1F5F9')),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#CBD5E1')),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
    ]))
    story.append(t_score)
    story.append(Spacer(1, 10))

    site_status = "Ativo" if has_site else "Ausente (Gargalo Crítico)"
    wa_status = "WhatsApp Comercial Verificado" if has_wa else "Apenas Telefone Fixo"
    risco_texto = "O estabelecimento não possui página própria de captura, perdendo cerca de 42% dos clientes que buscam no Google para concorrentes diretos com site ou cardápio online." if not has_site else "O estabelecimento possui presença digital, porém pode otimizar a velocidade de resposta de leads e conversão via tráfego pago."

    diag_data = [
        [
            Paragraph("<b>Raio-X de Presença nos Canais</b>", h2_style),
            Paragraph("<b>Análise de Risco & Clientes Perdidos</b>", h2_style),
        ],
        [
            Paragraph(f"• <b>Website:</b> {site_status}<br/>• <b>Canal WhatsApp:</b> {wa_status}<br/>• <b>Google Maps:</b> Nota {nota} / 5.0 ({reviews} avaliações)<br/>• <b>Estrutura:</b> {capital} · Situação Ativa", body_style),
            Paragraph(f"{risco_texto}<br/><br/><b>Impacto Estimado:</b> Perda de até 15 a 30 novos clientes por mês.", body_style),
        ]
    ]
    t_diag = Table(diag_data, colWidths=[270, 270])
    t_diag.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#FFFFFF')),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#E2E8F0')),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor('#E2E8F0')),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
    ]))
    story.append(t_diag)
    story.append(Spacer(1, 10))

    story.append(Paragraph("<b>Plano de Ação Recomendado (30 Dias para Fechamento de Vendas)</b>", h2_style))
    plan_data = [
        [Paragraph("1. <b>Página de Alta Conversão / Cardápio Online:</b> Eliminar atrito de compra e centralizar pedidos diretamente no WhatsApp da empresa.", body_style)],
        [Paragraph("2. <b>Automação de Respostas e Avaliações 5 Estrelas:</b> Elevar a relevância no Google Maps para o topo da região nas buscas orgânicas.", body_style)],
        [Paragraph("3. <b>Campanhas de Tráfego Pago Hiperlocal (Google Ads & Meta Ads):</b> Atrair clientes qualificados no raio de até 5km prontos para comprar.", body_style)],
    ]
    t_plan = Table(plan_data, colWidths=[540])
    t_plan.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#F8FAFC')),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#E2E8F0')),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor('#F1F5F9')),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
    ]))
    story.append(t_plan)
    story.append(Spacer(1, 14))

    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#E2E8F0"), spaceAfter=6))
    footer_text = f"Emitido por Qyxel Maps Leads Engine · Documento Confidencial · {nome} · Validade do Diagnóstico: 30 dias"
    story.append(Paragraph(footer_text, ParagraphStyle('Foot', parent=styles['Normal'], fontSize=7.5, leading=10, textColor=colors.HexColor('#94A3B8'))))

    doc.build(story)
    return buffer.getvalue()
