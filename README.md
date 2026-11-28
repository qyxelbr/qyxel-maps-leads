# 🚀 Qyxel Maps Leads (LeadHunter B2B)

Ferramenta automatizada em Python + Playwright + Streamlit para buscar qualquer nicho e cidade no Google Maps e exportar leads B2B higienizados para **Excel (.xlsx)** e **CSV (.csv)** com link direto de WhatsApp (`https://wa.me/55...`) — **custo zero de API**.

## Funcionalidades

- Extração direta da interface pública do Google Maps via Chromium headless (Playwright).
- Normalização automática de telefones brasileiros e geração de link 1-clique para WhatsApp (`https://wa.me/55...`).
- Extração de Categoria, Endereço Completo, Bairro, CEP, Nota, Quantidade de Avaliações, Website e Link do Google Maps.
- Filtros pós-coleta na interface web (com telefone, apenas celular/WhatsApp, sem website, nota mínima, mínimo de avaliações).
- Exportação para Excel (`.xlsx`) formatado com links clicáveis e aba `Resumo`, CSV (`.csv` UTF-8 BOM) e Planilha de Amostra (10 leads).

## Como Executar

1. Ative o ambiente virtual (ou execute direto pelo launcher):
   ```powershell
   .\run.bat
   ```
   Ou via terminal:
   ```powershell
   .\.venv\Scripts\streamlit.exe run app.py
   ```

2. O navegador abrirá automaticamente em `http://localhost:8501`.

## Testes

```powershell
.\.venv\Scripts\pytest.exe
```
