"""Scraper de Mercado Libre México con Playwright.

Captura todos los listings de una búsqueda y guarda un *snapshot* en SQLite.
Cada ejecución agrega un snapshot nuevo; varios snapshots permiten construir
series de tiempo de precios y disparar alertas de cambio.

Uso:
    python scraper.py                       # búsqueda por defecto: "iphone 15"
    python scraper.py "playstation 5"       # otra búsqueda
    python scraper.py "iphone 15" --paginas 3

Salida: mercadolibre.db en este directorio.
"""
from __future__ import annotations

import argparse
import random
import re
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import quote_plus

from playwright.sync_api import sync_playwright

RUTA_DB = Path(__file__).parent / "mercadolibre.db"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

STEALTH_JS = """
Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
Object.defineProperty(navigator, 'languages', {get: () => ['es-MX', 'es', 'en']});
Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
window.chrome = { runtime: {} };
"""

RE_PRECIO = re.compile(r"[\d.,]+")
RE_MLM = re.compile(r"/(MLM-?\d+)")


# ============================================================
# ESQUEMA
# ============================================================
def crear_esquema(con: sqlite3.Connection) -> None:
    cur = con.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS snapshots (
            id           INTEGER PRIMARY KEY,
            fecha_hora   TEXT NOT NULL,
            query        TEXT NOT NULL,
            n_productos  INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS productos (
            ml_id        TEXT PRIMARY KEY,
            titulo       TEXT NOT NULL,
            primera_vez  TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS observaciones (
            id              INTEGER PRIMARY KEY,
            snapshot_id     INTEGER NOT NULL REFERENCES snapshots(id),
            ml_id           TEXT    NOT NULL REFERENCES productos(ml_id),
            precio          REAL    NOT NULL,
            precio_anterior REAL,
            vendedor        TEXT,
            rating          REAL,
            envio_gratis    INTEGER,
            posicion        INTEGER,
            url             TEXT,
            UNIQUE(snapshot_id, ml_id)
        );

        CREATE INDEX IF NOT EXISTS ix_obs_snap ON observaciones(snapshot_id);
        CREATE INDEX IF NOT EXISTS ix_obs_ml   ON observaciones(ml_id);
        """
    )
    con.commit()


# ============================================================
# EXTRACCIÓN
# ============================================================
def parse_precio(texto: str | None) -> float | None:
    if not texto:
        return None
    m = RE_PRECIO.search(texto.replace(" ", ""))
    if not m:
        return None
    valor = m.group(0).replace(",", "")
    try:
        return float(valor)
    except ValueError:
        return None


def extraer_ml_id(href: str) -> str | None:
    if not href:
        return None
    m = RE_MLM.search(href)
    if m:
        return m.group(1).replace("-", "")
    # fallback: hash del slug
    return None


def extraer_card(card) -> dict | None:
    """Lee los campos relevantes de una .poly-card."""
    title_el = card.query_selector(".poly-component__title")
    if not title_el:
        return None
    titulo = (title_el.inner_text() or "").strip()
    url = title_el.get_attribute("href") or ""
    ml_id = extraer_ml_id(url)
    if not titulo or not ml_id:
        return None

    precio_actual_el = card.query_selector(
        ".poly-price__current .andes-money-amount__fraction"
    )
    precio_anterior_el = card.query_selector(
        ".andes-money-amount--previous .andes-money-amount__fraction"
    )
    seller_el = card.query_selector(".poly-component__seller")
    rating_el = card.query_selector(".poly-component__review-compacted .poly-phrase-label")
    envio_el = card.query_selector(".poly-component__shipping-v2 .poly-phrase-pill")

    precio = parse_precio(precio_actual_el.inner_text() if precio_actual_el else None)
    if precio is None:
        return None

    precio_anterior = parse_precio(
        precio_anterior_el.inner_text() if precio_anterior_el else None
    )

    vendedor = None
    if seller_el:
        vendedor = (seller_el.inner_text() or "").strip()
        # limpiar "Por " al principio, posibles íconos
        vendedor = re.sub(r"^Por\s+", "", vendedor, flags=re.I).strip() or None

    rating = None
    if rating_el:
        try:
            rating = float((rating_el.inner_text() or "").strip())
        except ValueError:
            rating = None

    envio_gratis = 0
    if envio_el:
        txt = (envio_el.inner_text() or "").lower()
        envio_gratis = int("gratis" in txt)

    # Limpiar URL: quitar query params
    url_limpia = url.split("#")[0].split("?")[0]

    return {
        "ml_id": ml_id,
        "titulo": titulo,
        "precio": precio,
        "precio_anterior": precio_anterior,
        "vendedor": vendedor,
        "rating": rating,
        "envio_gratis": envio_gratis,
        "url": url_limpia,
    }


# ============================================================
# NAVEGACIÓN
# ============================================================
def url_busqueda(query: str, desde: int = 1) -> str:
    slug = query.strip().lower().replace(" ", "-")
    if desde > 1:
        return f"https://listado.mercadolibre.com.mx/{slug}_Desde_{desde}_NoIndex_True"
    return f"https://listado.mercadolibre.com.mx/{quote_plus(slug)}"


def scrapear(query: str, paginas: int = 2) -> list[dict]:
    productos = []
    posicion = 0

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled"],
        )
        ctx = browser.new_context(
            locale="es-MX",
            user_agent=USER_AGENT,
            viewport={"width": 1366, "height": 900},
        )
        ctx.add_init_script(STEALTH_JS)
        page = ctx.new_page()

        desde = 1
        for n in range(paginas):
            url = url_busqueda(query, desde=desde)
            print(f"  [{n+1}/{paginas}] {url}")
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=45000)
                page.wait_for_selector(".poly-card", timeout=25000)
            except Exception as e:
                print(f"    timeout/captcha: {e}")
                break

            # Scroll para hidratar lazy-loaded cards
            for _ in range(4):
                page.mouse.wheel(0, 1200)
                time.sleep(0.4)

            cards = page.query_selector_all(".poly-card")
            antes = len(productos)
            for c in cards:
                d = extraer_card(c)
                if d is None:
                    continue
                posicion += 1
                d["posicion"] = posicion
                productos.append(d)
            print(f"    {len(productos) - antes} productos en esta página")

            desde += len(cards)
            time.sleep(random.uniform(2.5, 4.5))

        browser.close()

    # Deduplicar por ml_id (ML repite a veces el mismo producto)
    vistos = {}
    for p in productos:
        if p["ml_id"] not in vistos:
            vistos[p["ml_id"]] = p
    return list(vistos.values())


# ============================================================
# PERSISTENCIA
# ============================================================
def guardar_snapshot(productos: list[dict], query: str, ruta: Path) -> int:
    con = sqlite3.connect(ruta)
    crear_esquema(con)
    cur = con.cursor()

    ahora = datetime.now().isoformat(timespec="seconds")
    cur.execute(
        "INSERT INTO snapshots (fecha_hora, query, n_productos) VALUES (?, ?, ?)",
        (ahora, query, len(productos)),
    )
    snap_id = cur.lastrowid

    for p in productos:
        cur.execute(
            """
            INSERT OR IGNORE INTO productos (ml_id, titulo, primera_vez)
            VALUES (?, ?, ?)
            """,
            (p["ml_id"], p["titulo"], ahora),
        )
        cur.execute(
            """
            INSERT OR REPLACE INTO observaciones
                (snapshot_id, ml_id, precio, precio_anterior,
                 vendedor, rating, envio_gratis, posicion, url)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                snap_id, p["ml_id"], p["precio"], p["precio_anterior"],
                p["vendedor"], p["rating"], p["envio_gratis"],
                p["posicion"], p["url"],
            ),
        )

    con.commit()
    con.close()
    return snap_id


# ============================================================
# MAIN
# ============================================================
def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("query", nargs="?", default="iphone 15",
                        help="Texto de búsqueda en Mercado Libre")
    parser.add_argument("--paginas", type=int, default=3,
                        help="Páginas a recorrer (cada página tiene ~50 productos)")
    args = parser.parse_args()

    print(f"Buscando: '{args.query}'  ·  {args.paginas} páginas")
    inicio = time.time()
    productos = scrapear(args.query, paginas=args.paginas)
    print()
    if not productos:
        print("Sin resultados. Reintenta en unos minutos o reduce paginas.")
        return

    snap_id = guardar_snapshot(productos, args.query, RUTA_DB)
    seg = time.time() - inicio
    precios = [p["precio"] for p in productos]
    print(f"Snapshot #{snap_id} guardado en {RUTA_DB.name}")
    print(f"  productos  : {len(productos)}")
    print(f"  precio min : ${min(precios):>10,.0f}")
    print(f"  precio max : ${max(precios):>10,.0f}")
    print(f"  precio med : ${sum(precios)/len(precios):>10,.0f}")
    print(f"  tiempo     : {seg:.1f}s")


if __name__ == "__main__":
    main()
