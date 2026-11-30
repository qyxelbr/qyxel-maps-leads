"""Excel (.xlsx) and CSV exporters for Qyxel Maps Leads."""

from __future__ import annotations

from datetime import datetime
from io import BytesIO
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


EXPORT_COLUMNS = [
    "Nome",
    "Categoria",
    "Telefone",
    "WhatsApp",
    "Tipo Telefone",
    "Sócio Principal",
    "Cargo Decisor",
    "CNPJ",
    "Capital Social",
    "Termômetro",
    "Nota",
    "Avaliações",
    "Diagnóstico Comercial",
    "Endereço",
    "Bairro",
    "CEP",
    "Website",
    "Google Maps",
]


def prepare_export_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Ensure all expected columns exist and are ordered consistently."""
    if df.empty:
        return pd.DataFrame(columns=EXPORT_COLUMNS)

    out = df.copy()
    for col in EXPORT_COLUMNS:
        if col not in out.columns:
            out[col] = ""
    return out[EXPORT_COLUMNS]


def export_to_csv_bytes(df: pd.DataFrame) -> bytes:
    """Export leads DataFrame to UTF-8 with BOM CSV bytes (Excel-friendly)."""
    clean_df = prepare_export_dataframe(df)
    return clean_df.to_csv(index=False, sep=";", encoding="utf-8-sig").encode("utf-8-sig")


def export_to_excel_bytes(
    df: pd.DataFrame,
    nicho: str = "",
    cidade: str = "",
) -> bytes:
    """Generate a formatted Excel (.xlsx) workbook in memory and return its bytes."""
    clean_df = prepare_export_dataframe(df)

    wb = Workbook()
    ws = wb.active
    ws.title = "Leads"

    # Brand palette
    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    link_font = Font(name="Calibri", size=10, color="0563C1", underline="single")
    wa_font = Font(name="Calibri", size=10, bold=True, color="15803D", underline="single")
    body_font = Font(name="Calibri", size=10, color="1E293B")

    # Write header
    ws.append(EXPORT_COLUMNS)
    ws.row_dimensions[1].height = 26
    for col_idx in range(1, len(EXPORT_COLUMNS) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    url_columns = {"WhatsApp", "Website", "Google Maps"}

    # Write rows
    for row_idx, row in enumerate(clean_df.itertuples(index=False), start=2):
        ws.append(list(row))
        ws.row_dimensions[row_idx].height = 20
        is_even = row_idx % 2 == 0

        for col_idx, col_name in enumerate(EXPORT_COLUMNS, start=1):
            cell = ws.cell(row=row_idx, column=col_idx)
            cell.font = body_font
            cell.alignment = Alignment(vertical="center")
            if is_even:
                cell.fill = zebra_fill

            val = cell.value
            if col_name in url_columns and isinstance(val, str) and val.startswith("http"):
                cell.hyperlink = val
                if col_name == "WhatsApp":
                    cell.value = "Abrir WhatsApp"
                    cell.font = wa_font
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                elif col_name == "Google Maps":
                    cell.value = "Ver no Maps"
                    cell.font = link_font
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                else:
                    cell.font = link_font
            elif col_name == "Nota" and val not in ("", None):
                try:
                    cell.value = float(val)
                    cell.number_format = "0.0"
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                except (TypeError, ValueError):
                    pass
            elif col_name == "Avaliações" and val not in ("", None):
                try:
                    cell.value = int(val)
                    cell.number_format = "#,##0"
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                except (TypeError, ValueError):
                    pass

    # Freeze top row and enable auto-filter
    ws.freeze_panes = "A2"
    if len(clean_df) > 0:
        last_col = get_column_letter(len(EXPORT_COLUMNS))
        ws.auto_filter.ref = f"A1:{last_col}{len(clean_df) + 1}"

    # Auto-fit column widths with sensible caps
    min_widths = {
        "Nome": 28,
        "Categoria": 22,
        "Telefone": 18,
        "WhatsApp": 16,
        "Tipo Telefone": 15,
        "Nota": 8,
        "Avaliações": 12,
        "Endereço": 38,
        "Bairro": 20,
        "CEP": 13,
        "Website": 28,
        "Google Maps": 15,
    }
    for col_idx, col_name in enumerate(EXPORT_COLUMNS, start=1):
        col_letter = get_column_letter(col_idx)
        max_len = max(
            [len(col_name)]
            + [len(str(ws.cell(row=r, column=col_idx).value or "")) for r in range(2, len(clean_df) + 2)]
        )
        width = max(min_widths.get(col_name, 14), min(max_len + 4, 52))
        ws.column_dimensions[col_letter].width = width

    # Summary sheet ("Resumo")
    ws_summary = wb.create_sheet(title="Resumo")
    total_leads = len(clean_df)
    with_phone = int((clean_df["Telefone"].astype(str).str.strip() != "").sum()) if total_leads else 0
    with_wa = int((clean_df["WhatsApp"].astype(str).str.startswith("http")).sum()) if total_leads else 0
    with_site = int((clean_df["Website"].astype(str).str.strip() != "").sum()) if total_leads else 0
    ratings = pd.to_numeric(clean_df["Nota"], errors="coerce").dropna() if total_leads else pd.Series([], dtype=float)
    avg_rating = round(float(ratings.mean()), 2) if not ratings.empty else 0.0

    summary_rows = [
        ("Qyxel Maps Leads - Relatório de Extração", ""),
        ("Nicho Pesquisado", nicho or "Não informado"),
        ("Cidade / Região", cidade or "Não informado"),
        ("Data da Extração", datetime.now().strftime("%d/%m/%Y %H:%M")),
        ("Total de Empresas", total_leads),
        ("Com Telefone", with_phone),
        ("Com Link WhatsApp", with_wa),
        ("Com Website", with_site),
        ("Sem Website (Oportunidade)", total_leads - with_site),
        ("Nota Média", avg_rating),
    ]
    for r_idx, (label, val) in enumerate(summary_rows, start=1):
        c1 = ws_summary.cell(row=r_idx, column=1, value=label)
        c2 = ws_summary.cell(row=r_idx, column=2, value=val)
        if r_idx == 1:
            c1.font = Font(name="Calibri", size=13, bold=True, color="0F172A")
        else:
            c1.font = Font(name="Calibri", size=11, bold=True, color="334155")
            c2.font = Font(name="Calibri", size=11, color="0F172A")

    ws_summary.column_dimensions["A"].width = 30
    ws_summary.column_dimensions["B"].width = 28

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def save_excel(df: pd.DataFrame, path: str | Path, nicho: str = "", cidade: str = "") -> Path:
    """Save formatted Excel file to disk."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(export_to_excel_bytes(df, nicho=nicho, cidade=cidade))
    return out_path
