# Proyecto 8 — Análisis de competidores · Mercado Libre

Herramienta de inteligencia de precios sobre Mercado Libre México. Captura listados reales con **Playwright** (necesario porque ML usa Akamai Bot Manager con challenge SHA-256 desde 2025), guarda snapshots fechados en SQLite y los visualiza con un dashboard de Streamlit que detecta cambios de precio entre capturas.

## Qué resuelve

Cualquier vendedor en línea necesita saber:

- ¿Cuál es el rango y la mediana real de precios para mi producto?
- ¿Quién es mi competidor más activo (cuántos listados publica)?
- ¿A qué precio venden los más baratos?
- ¿Cuánto subió/bajó el mercado esta semana?

Este sistema lo responde sobre datos **scrapeados en vivo** de Mercado Libre.

## Stack

- **Python 3.10+**
- **Playwright** (Chromium headless) — supera el challenge de Akamai/snoopy de ML
- **SQLite** — almacenamiento histórico de snapshots
- **Streamlit + Plotly** — dashboard
- **Pandas** — análisis

## Por qué Playwright y no `requests + BS4`

A mediados de 2025 Mercado Libre desplegó **Akamai Bot Manager**: cualquier petición HTTP "pelona" recibe un HTML de 7 KB con un challenge JavaScript (proof-of-work SHA-256 + cookie `_bmc`). Los listados solo aparecen tras resolverlo. La API pública `api.mercadolibre.com/sites/MLM/search` también responde 403 sin OAuth.

Playwright lanza un Chromium real que pasa el challenge automáticamente. Es el método estándar de la industria para sitios con anti-bot moderno.

## Cómo correrlo

```bash
pip install -r requirements.txt
python -m playwright install chromium    # ~150 MB, solo la primera vez
python scraper.py "iphone 15"            # captura un snapshot
streamlit run dashboard.py
```

Para construir series de tiempo y alertas, ejecuta el scraper varias veces (cada hora, cada día — como prefieras):

```bash
python scraper.py "iphone 15" --paginas 3
# ...esperar unas horas...
python scraper.py "iphone 15" --paginas 3
```

## Estructura

```
.
├── scraper.py          # Playwright → captura un snapshot
├── dashboard.py        # Streamlit → visualización
├── mercadolibre.db     # SQLite generada por scraper.py
├── requirements.txt
└── README.md
```

### Esquema de la base

**`snapshots`** — cada ejecución del scraper crea un registro
- `id`, `fecha_hora`, `query`, `n_productos`

**`productos`** — catálogo único de productos vistos
- `ml_id` (PK), `titulo`, `primera_vez`

**`observaciones`** — N observaciones por producto (una por snapshot)
- `snapshot_id`, `ml_id`, `precio`, `precio_anterior`, `vendedor`, `rating`, `envio_gratis`, `posicion`, `url`

Este diseño permite consultar la **serie de tiempo de precio de cualquier producto** mediante un JOIN entre `observaciones` y `snapshots`.

## Vistas del dashboard

1. **Indicadores clave** — listados, precio mínimo/mediana/máximo, número de vendedores compitiendo
2. **Distribución** — histograma de precios con línea de mediana
3. **Top 10 más baratos** — ofertas ordenadas con vendedor identificado
4. **Top vendedores** — quién publica más listados y a qué precio promedio
5. **Tendencia histórica** — solo si hay ≥2 snapshots: evolución de min/mediana/máx
6. **Alertas de cambio** — productos con bajadas y subidas de precio entre snapshots, plus contadores de nuevos listados y salidos
7. **Tabla completa** — todos los productos con link directo a Mercado Libre y exportación CSV

## Notas técnicas

- **Stealth aplicado**: se ocultan los flags `navigator.webdriver`, se simulan plugins y locale para evitar detección heurística.
- **Throttling**: 2.5-4.5 s de pausa aleatoria entre páginas para reducir activación del bot manager.
- **Deduplicación**: ML repite a veces el mismo producto en categorías distintas; el scraper agrupa por `ml_id`.
- **El ml_id se extrae del URL** (`MLM\d+`), que es estable; el título cambia con el tiempo.
- Los selectores actuales (`.poly-card`, `.poly-component__title`, `.andes-money-amount__fraction`) corresponden al rediseño "Polaris" de ML vigente desde 2024. Si ML cambia el frontend, ajustar `scraper.py` → `extraer_card`.

## Aviso legal

Mercado Libre permite la consulta pública de sus listados. Este proyecto es de uso académico para portafolio personal. Para uso comercial intensivo, registra una app en [developers.mercadolibre.com](https://developers.mercadolibre.com) y usa la API oficial con OAuth.
