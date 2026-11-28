"""Playwright-based Google Maps scraper for Qyxel Maps Leads."""

from __future__ import annotations

import logging
import random
import threading
import time
from typing import Any, Callable
from urllib.parse import quote_plus

import pandas as pd
from playwright.sync_api import Page, TimeoutError as PlaywrightTimeoutError, sync_playwright

from src.utils import normalize_phone_br, parse_brazilian_address, parse_rating_reviews

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[int, int, str], None]


class GoogleMapsScraper:
    """Extracts public business leads from Google Maps using headless Chromium."""

    def __init__(self, headless: bool = True, slow_mo: int = 0) -> None:
        self.headless = headless
        self.slow_mo = slow_mo

    def _dismiss_consent(self, page: Page) -> None:
        """Dismiss Google consent banner if present."""
        consent_selectors = [
            'button:has-text("Aceitar tudo")',
            'button:has-text("Accept all")',
            'form[action*="consent"] button',
        ]
        for sel in consent_selectors:
            try:
                btn = page.locator(sel).first
                if btn.is_visible(timeout=1500):
                    btn.click()
                    page.wait_for_timeout(1000)
                    return
            except Exception:
                continue

    def _collect_place_urls(
        self,
        page: Page,
        max_results: int,
        progress_cb: ProgressCallback | None = None,
        stop_event: threading.Event | None = None,
    ) -> list[str]:
        """Scroll the Google Maps results feed to collect unique place URLs."""
        feed = page.locator('div[role="feed"]').first
        try:
            feed.wait_for(state="visible", timeout=15000)
        except PlaywrightTimeoutError:
            # Sometimes a single result opens directly without a feed
            if "/maps/place/" in page.url:
                return [page.url]
            return []

        urls: list[str] = []
        seen: set[str] = set()
        stagnant_rounds = 0

        while len(urls) < max_results and stagnant_rounds < 6:
            if stop_event and stop_event.is_set():
                break

            links = page.locator('div[role="feed"] a[href*="/maps/place/"]')
            count = links.count()
            prev_len = len(urls)

            for i in range(count):
                if len(urls) >= max_results:
                    break
                try:
                    href = links.nth(i).get_attribute("href")
                except Exception:
                    continue
                if not href:
                    continue
                base_url = href.split("?")[0]
                if base_url not in seen:
                    seen.add(base_url)
                    urls.append(href)

            if progress_cb:
                progress_cb(
                    min(len(urls), max_results),
                    max_results,
                    f"Mapeando empresas no Google Maps... ({len(urls)}/{max_results} encontradas)",
                )

            if len(urls) >= max_results:
                break

            # Check for end of results marker
            end_marker = page.locator('span.HlvSq, p.fontBodyMedium:has-text("Você chegou ao final")')
            try:
                if end_marker.first.is_visible(timeout=400):
                    break
            except Exception:
                pass

            if len(urls) == prev_len:
                stagnant_rounds += 1
            else:
                stagnant_rounds = 0

            # Scroll the feed container
            try:
                feed.evaluate("el => el.scrollBy(0, el.scrollHeight)")
            except Exception:
                page.mouse.wheel(0, 2500)

            page.wait_for_timeout(random.randint(900, 1400))

        return urls[:max_results]

    def _extract_place_details(self, page: Page, url: str) -> dict[str, Any] | None:
        """Navigate to a place URL and extract structured business fields."""
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=20000)
            page.locator("h1.DUwDvf").first.wait_for(state="visible", timeout=10000)
        except Exception as exc:
            logger.debug("Skipping place %s due to load error: %s", url, exc)
            return None

        # Small pause for secondary details (phone, website, reviews) to hydrate
        page.wait_for_timeout(random.randint(450, 800))

        name = self._safe_text(page, "h1.DUwDvf")
        if not name:
            return None

        category = self._safe_text(page, "button.DkEaL")

        # Rating and reviews
        rating_text = self._safe_text(page, 'div.F7nice span[aria-hidden="true"]')
        reviews_text = ""
        try:
            rev_el = page.locator('div.F7nice span[aria-label*="avalia"], div.F7nice span[aria-label*="review"]').first
            if rev_el.count() > 0:
                reviews_text = rev_el.get_attribute("aria-label") or rev_el.inner_text()
        except Exception:
            pass
        if not reviews_text:
            reviews_text = self._safe_text(page, 'div.F7nice span:nth-child(2)')

        rating, reviews = parse_rating_reviews(rating_text, reviews_text)

        # Address
        raw_address = self._safe_text(page, 'button[data-item-id="address"] div.Io6YTe')
        if not raw_address:
            try:
                addr_btn = page.locator('button[data-item-id="address"]').first
                if addr_btn.count() > 0:
                    aria = addr_btn.get_attribute("aria-label") or ""
                    raw_address = aria.replace("Endereço:", "").replace("Address:", "").strip()
            except Exception:
                pass
        addr_info = parse_brazilian_address(raw_address)

        # Phone
        raw_phone = self._safe_text(page, 'button[data-item-id^="phone:tel:"] div.Io6YTe')
        if not raw_phone:
            try:
                phone_btn = page.locator('button[data-item-id^="phone:tel:"]').first
                if phone_btn.count() > 0:
                    aria = phone_btn.get_attribute("aria-label") or ""
                    raw_phone = aria.replace("Telefone:", "").replace("Phone:", "").strip()
            except Exception:
                pass
        phone_info = normalize_phone_br(raw_phone)

        # Website
        website = ""
        try:
            site_el = page.locator('a[data-item-id="authority"]').first
            if site_el.count() > 0:
                website = (site_el.get_attribute("href") or "").strip()
        except Exception:
            pass

        tipo_tel = ""
        if phone_info["formatted"]:
            tipo_tel = "Celular / WhatsApp" if phone_info["is_mobile"] else "Fixo / Comercial"

        return {
            "Nome": name,
            "Categoria": category,
            "Telefone": phone_info["formatted"],
            "WhatsApp": phone_info["whatsapp_url"],
            "Tipo Telefone": tipo_tel,
            "Nota": rating,
            "Avaliações": reviews,
            "Endereço": addr_info["endereco_completo"],
            "Bairro": addr_info["bairro"],
            "CEP": addr_info["cep"],
            "Website": website,
            "Google Maps": url,
        }

    @staticmethod
    def _safe_text(page: Page, selector: str) -> str:
        try:
            loc = page.locator(selector).first
            if loc.count() > 0:
                return loc.inner_text(timeout=1500).strip()
        except Exception:
            pass
        return ""

    def scrape(
        self,
        nicho: str,
        cidade: str,
        max_results: int = 30,
        progress_cb: ProgressCallback | None = None,
        stop_event: threading.Event | None = None,
    ) -> pd.DataFrame:
        """Run the full Google Maps extraction for a niche and city."""
        query = f"{nicho.strip()} em {cidade.strip()}"
        search_url = f"https://www.google.com/maps/search/{quote_plus(query)}?hl=pt-BR"

        results: list[dict[str, Any]] = []
        seen_keys: set[tuple[str, str]] = set()

        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(
                    headless=self.headless,
                    slow_mo=self.slow_mo,
                    args=[
                        "--disable-blink-features=AutomationControlled",
                        "--no-sandbox",
                        "--disable-dev-shm-usage",
                    ],
                )
            except Exception as launch_err:
                if "Executable doesn't exist" in str(launch_err) or "playwright install" in str(launch_err):
                    import subprocess
                    logger.info("Chromium não encontrado. Baixando dependências automaticamente...")
                    subprocess.run(["playwright", "install", "chromium"], check=True)
                    browser = p.chromium.launch(
                        headless=self.headless,
                        slow_mo=self.slow_mo,
                        args=[
                            "--disable-blink-features=AutomationControlled",
                            "--no-sandbox",
                            "--disable-dev-shm-usage",
                        ],
                    )
                else:
                    raise launch_err
            context = browser.new_context(
                locale="pt-BR",
                viewport={"width": 1366, "height": 900},
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/130.0.0.0 Safari/537.36"
                ),
            )
            page = context.new_page()

            try:
                if progress_cb:
                    progress_cb(0, max_results, f"Abrindo Google Maps para: {query}...")

                page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
                self._dismiss_consent(page)

                place_urls = self._collect_place_urls(
                    page,
                    max_results=max_results,
                    progress_cb=progress_cb,
                    stop_event=stop_event,
                )

                total = len(place_urls)
                if total == 0:
                    if progress_cb:
                        progress_cb(0, 1, "Nenhuma empresa encontrada para essa busca.")
                    return pd.DataFrame()

                for idx, url in enumerate(place_urls, start=1):
                    if stop_event and stop_event.is_set():
                        break

                    if progress_cb:
                        progress_cb(idx, total, f"Extraindo dados ({idx}/{total})...")

                    item = self._extract_place_details(page, url)
                    if not item:
                        continue

                    dedup_key = (item["Nome"].lower(), item["Endereço"].lower())
                    if dedup_key not in seen_keys:
                        seen_keys.add(dedup_key)
                        results.append(item)

                    time.sleep(random.uniform(0.15, 0.35))
            finally:
                context.close()
                browser.close()

        return pd.DataFrame(results)


def run_scrape_threaded(
    nicho: str,
    cidade: str,
    max_results: int = 30,
    headless: bool = True,
    progress_cb: ProgressCallback | None = None,
    stop_event: threading.Event | None = None,
) -> pd.DataFrame:
    """Execute scraping in a dedicated thread to avoid asyncio loop conflicts on Windows/Streamlit."""
    output: dict[str, Any] = {"df": pd.DataFrame(), "error": None}

    def _worker() -> None:
        try:
            scraper = GoogleMapsScraper(headless=headless)
            output["df"] = scraper.scrape(
                nicho=nicho,
                cidade=cidade,
                max_results=max_results,
                progress_cb=progress_cb,
                stop_event=stop_event,
            )
        except Exception as exc:
            output["error"] = exc

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    t.join()

    if output["error"] is not None:
        raise output["error"]

    return output["df"]
