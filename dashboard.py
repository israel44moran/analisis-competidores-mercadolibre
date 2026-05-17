"""
Análisis de competidores · Mercado Libre
Dashboard de precios scrapeados con Playwright.
Ejecutar: streamlit run dashboard.py
"""

import os
import sqlite3
from datetime import datetime

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# ============================================================
# CONFIGURACIÓN
# ============================================================
st.set_page_config(
    page_title="Análisis de competidores · Mercado Libre",
    layout="wide",
    initial_sidebar_state="expanded",
)

RUTA_DB = os.path.join(os.path.dirname(__file__), "mercadolibre.db")

# ============================================================
# TOKENS DE DISEÑO
# ============================================================
INK         = "#0E1218"
SURFACE     = "#171C24"
SURFACE_2   = "#1F2530"
BORDER      = "#2A3140"
RULE        = "#3A4258"
CREAM       = "#F2EDE3"
COOL        = "#9AA3B5"
MUTED       = "#5A6478"

AMBER       = "#D4A574"
AMBER_HI    = "#E8C9A0"
AMBER_DIM   = "#8B6E47"
AMBER_FILL  = "rgba(212, 165, 116, 0.10)"

POSITIVE    = "#9CB58A"
NEGATIVE    = "#C28B7A"

CHART_PALETTE = [
    "#D4A574", "#9AA3B5", "#E8C9A0", "#7088A8",
    "#A88555", "#B0A084", "#5A7088", "#F2EDE3",
]

MESES_ES = {
    "01": "ENE", "02": "FEB", "03": "MAR", "04": "ABR", "05": "MAY", "06": "JUN",
    "07": "JUL", "08": "AGO", "09": "SEP", "10": "OCT", "11": "NOV", "12": "DIC",
}


# ============================================================
# CARGA
# ============================================================
@st.cache_data(show_spinner="Cargando snapshots...")
def cargar_snapshots(ruta: str) -> pd.DataFrame:
    con = sqlite3.connect(ruta)
    snaps = pd.read_sql("SELECT * FROM snapshots ORDER BY id", con)
    con.close()
    snaps["fecha_hora"] = pd.to_datetime(snaps["fecha_hora"])
    return snaps


@st.cache_data(show_spinner="Cargando observaciones...")
def cargar_observaciones(ruta: str, snapshot_id: int) -> pd.DataFrame:
    con = sqlite3.connect(ruta)
    df = pd.read_sql(
        """
        SELECT o.*, p.titulo
        FROM observaciones o
        JOIN productos p ON p.ml_id = o.ml_id
        WHERE o.snapshot_id = ?
        ORDER BY o.precio
        """, con, params=(snapshot_id,),
    )
    con.close()
    return df


@st.cache_data(show_spinner=False)
def cargar_serie_precios(ruta: str, query: str) -> pd.DataFrame:
    con = sqlite3.connect(ruta)
    df = pd.read_sql(
        """
        SELECT s.fecha_hora, s.id AS snapshot_id,
               o.ml_id, o.precio, p.titulo
        FROM snapshots s
        JOIN observaciones o ON o.snapshot_id = s.id
        JOIN productos p ON p.ml_id = o.ml_id
        WHERE s.query = ?
        ORDER BY s.fecha_hora
        """, con, params=(query,),
    )
    con.close()
    df["fecha_hora"] = pd.to_datetime(df["fecha_hora"])
    return df


# ============================================================
# ESTILOS
# ============================================================
st.markdown(f"""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght,SOFT@9..144,300..700,0..100&family=DM+Sans:wght@400;500;600&family=JetBrains+Mono:wght@400;500;600&display=swap');

    html, body, [class*="css"], .stApp {{
        font-family: 'DM Sans', sans-serif;
        background-color: {INK}; color: {CREAM};
    }}
    #MainMenu, footer {{visibility: hidden;}}
    .block-container {{ padding-top: 2.5rem; padding-bottom: 3rem; max-width: 1340px; }}

    [data-testid="stSidebar"] > div:first-child {{
        background-color: {SURFACE}; padding-top: 2rem;
    }}
    [data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3,
    [data-testid="stSidebar"] p, [data-testid="stSidebar"] span, [data-testid="stSidebar"] div {{ color: {CREAM}; }}
    [data-testid="stSidebar"] label {{
        font-family: 'DM Sans', sans-serif !important; font-size: 0.7rem !important;
        font-weight: 600 !important; text-transform: uppercase !important;
        letter-spacing: 1.2px !important; color: {MUTED} !important;
    }}

    .masthead {{ border-bottom: 1px solid {BORDER}; padding-bottom: 1.5rem; }}
    .masthead-id {{
        font-family: 'JetBrains Mono', monospace; font-size: 0.7rem; color: {AMBER};
        letter-spacing: 2.5px; text-transform: uppercase; margin: 0;
    }}
    .masthead-title {{
        font-family: 'Fraunces', serif; font-weight: 400; font-size: 2.6rem;
        letter-spacing: -1.5px; color: {CREAM}; margin: 0.3rem 0 0 0; line-height: 1;
    }}
    .masthead-deck {{
        font-family: 'DM Sans', sans-serif; font-style: italic; font-size: 0.95rem;
        color: {COOL}; margin: 0.6rem 0 0 0;
    }}

    .meta-bar {{
        display: flex; gap: 3rem;
        font-family: 'JetBrains Mono', monospace; font-size: 0.72rem; color: {MUTED};
        text-transform: uppercase; letter-spacing: 1.5px;
        padding: 1rem 0; border-bottom: 1px solid {BORDER}; margin: 0 0 2rem 0;
    }}
    .meta-bar strong {{ color: {CREAM}; font-weight: 500; }}

    .kpi-grid {{
        display: grid; grid-template-columns: repeat(5, 1fr); gap: 0;
        border-top: 1px solid {BORDER}; border-bottom: 1px solid {BORDER};
        margin: 0 0 2rem 0;
    }}
    .kpi-cell {{ padding: 1.75rem 1.25rem 1.75rem 0; border-right: 1px solid {BORDER}; }}
    .kpi-cell:first-child {{ padding-left: 0; }}
    .kpi-cell:last-child {{ border-right: none; padding-right: 0; }}
    .kpi-cell-padded {{ padding-left: 1.25rem; }}
    .kpi-label {{
        font-family: 'DM Sans'; font-size: 0.6rem; font-weight: 600; text-transform: uppercase;
        letter-spacing: 2px; color: {MUTED}; margin: 0 0 0.75rem 0;
    }}
    .kpi-number {{
        font-family: 'Fraunces', serif; font-weight: 400; font-size: 2rem; line-height: 1;
        letter-spacing: -1.2px; color: {CREAM}; margin: 0; font-feature-settings: 'tnum';
    }}
    .kpi-number.pos {{ color: {POSITIVE}; }}
    .kpi-number.neg {{ color: {NEGATIVE}; }}
    .kpi-unit {{
        font-family: 'JetBrains Mono'; font-size: 0.65rem; color: {MUTED};
        text-transform: uppercase; letter-spacing: 1.5px;
        margin: 0.75rem 0 0 0; display: flex; align-items: center; gap: 6px;
    }}
    .kpi-tick {{ display: inline-block; width: 8px; height: 1px; background: {AMBER}; }}

    .section-block {{ margin: 3rem 0 1.5rem 0; padding-top: 2rem; border-top: 1px solid {BORDER}; }}
    .section-meta {{ display: flex; align-items: baseline; gap: 1rem; margin-bottom: 0.5rem; }}
    .section-id {{
        font-family: 'JetBrains Mono'; font-size: 0.65rem; color: {AMBER};
        letter-spacing: 1.5px; text-transform: uppercase;
    }}
    .section-divider {{ flex: 1; height: 1px; background: {BORDER}; }}
    .section-headline {{
        font-family: 'Fraunces', serif; font-weight: 500; font-size: 1.75rem;
        line-height: 1.1; letter-spacing: -0.5px; color: {CREAM}; margin: 0.5rem 0 0 0;
    }}
    .section-deck {{ font-family: 'DM Sans'; font-size: 0.85rem; color: {COOL}; margin: 0.5rem 0 0 0; }}

    .subhead {{
        font-family: 'DM Sans'; font-size: 0.65rem; font-weight: 600; text-transform: uppercase;
        letter-spacing: 2px; color: {AMBER}; margin: 0.5rem 0 0.5rem 0;
    }}
    .subhead.muted {{ color: {MUTED}; }}

    .alert-row {{
        display: flex; justify-content: space-between; align-items: center;
        padding: 0.85rem 1rem; border: 1px solid {BORDER}; border-radius: 4px;
        margin-bottom: 0.5rem; background: {SURFACE};
    }}
    .alert-row.down {{ border-left: 3px solid {POSITIVE}; }}
    .alert-row.up {{ border-left: 3px solid {NEGATIVE}; }}
    .alert-title {{
        font-family: 'DM Sans'; font-size: 0.85rem; color: {CREAM};
        flex: 1; padding-right: 1rem;
        overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
    }}
    .alert-prices {{
        font-family: 'JetBrains Mono'; font-size: 0.85rem;
        color: {COOL}; white-space: nowrap;
    }}
    .alert-delta {{ font-weight: 600; margin-left: 0.75rem; }}
    .alert-delta.down {{ color: {POSITIVE}; }}
    .alert-delta.up {{ color: {NEGATIVE}; }}

    .empty-state {{
        text-align: center; padding: 3rem 2rem; border: 1px dashed {BORDER};
        border-radius: 6px; margin: 1rem 0;
    }}

    .colophon {{
        margin-top: 4rem; padding-top: 1.5rem; border-top: 2px solid {RULE};
        display: flex; justify-content: space-between;
        font-family: 'JetBrains Mono'; font-size: 0.7rem; color: {MUTED};
        text-transform: uppercase; letter-spacing: 1.5px;
    }}

    .stDateInput input, .stSelectbox > div > div, .stMultiSelect > div > div {{
        background-color: {INK} !important; border: 1px solid {BORDER} !important;
        border-radius: 4px !important; color: {CREAM} !important;
        font-family: 'JetBrains Mono' !important;
    }}
    span[data-baseweb="tag"] {{
        background-color: {AMBER_DIM} !important; color: {CREAM} !important; border-radius: 2px !important;
    }}
    .streamlit-expanderHeader {{
        background-color: transparent !important; border: 1px solid {BORDER} !important;
        border-radius: 4px !important; font-family: 'DM Sans' !important;
        font-size: 0.75rem !important; text-transform: uppercase !important;
        letter-spacing: 1.5px !important; color: {CREAM} !important;
    }}
</style>
""", unsafe_allow_html=True)


# ============================================================
# HELPERS
# ============================================================
def apply_chart_style(fig, height=380):
    fig.update_layout(
        plot_bgcolor='rgba(0,0,0,0)', paper_bgcolor='rgba(0,0,0,0)',
        font=dict(family="DM Sans", color=CREAM, size=12),
        height=height, margin=dict(l=10, r=10, t=20, b=10),
        xaxis=dict(gridcolor=BORDER, zerolinecolor=BORDER,
                   tickfont=dict(color=COOL, size=10, family="JetBrains Mono"),
                   linecolor=BORDER, showgrid=False),
        yaxis=dict(gridcolor=BORDER, zerolinecolor=BORDER,
                   tickfont=dict(color=COOL, size=10, family="JetBrains Mono"),
                   linecolor=BORDER, showgrid=True, gridwidth=1),
        legend=dict(font=dict(color=CREAM, size=11), bgcolor='rgba(0,0,0,0)'),
        hoverlabel=dict(bgcolor=SURFACE_2, bordercolor=BORDER,
                        font=dict(color=CREAM, family="JetBrains Mono", size=11)),
    )
    return fig


def section_header(section_id, title, subtitle):
    st.markdown(f"""
    <div class="section-block">
        <div class="section-meta">
            <span class="section-id">— {section_id}</span>
            <div class="section-divider"></div>
        </div>
        <p class="section-headline">{title}</p>
        <p class="section-deck">{subtitle}</p>
    </div>
    """, unsafe_allow_html=True)


def fmt_fechahora(dt: pd.Timestamp) -> str:
    s = dt.strftime("%d %m %Y · %H:%M").upper()
    p = s.split(" ")
    p[1] = MESES_ES.get(p[1], p[1])
    return " ".join(p)


# ============================================================
# VERIFICACIÓN
# ============================================================
if not os.path.exists(RUTA_DB):
    st.markdown(f"""
    <div style="text-align:center; padding: 4rem 2rem;">
        <p style="font-family:'JetBrains Mono'; font-size:0.7rem; color:{AMBER}; letter-spacing:2px; text-transform:uppercase; margin:0 0 1rem 0;">— BASE DE DATOS NO ENCONTRADA</p>
        <p style="font-family:'Fraunces', serif; font-style:italic; font-size:1.5rem; color:{CREAM}; margin:0 0 1rem 0;">Falta capturar el primer snapshot</p>
        <p style="font-family:'DM Sans'; color:{COOL}; max-width:520px; margin:0 auto; line-height:1.6;">
            Ejecuta primero <code style="color:{AMBER};">python scraper.py "iphone 15"</code> para capturar precios reales de Mercado Libre.
        </p>
    </div>
    """, unsafe_allow_html=True)
    st.stop()


snaps = cargar_snapshots(RUTA_DB)

if snaps.empty:
    st.markdown(f"""
    <div class="empty-state">
        <p style="color:{COOL};">La base de datos existe pero no hay snapshots. Corre el scraper.</p>
    </div>
    """, unsafe_allow_html=True)
    st.stop()


# ============================================================
# CABECERA
# ============================================================
st.markdown(f"""
<div class="masthead">
    <p class="masthead-id">— Análisis de competidores · Mercado Libre México</p>
    <p class="masthead-title">Inteligencia de precios</p>
    <p class="masthead-deck">Monitoreo de precios scrapeados con Playwright sobre listados reales de Mercado Libre.</p>
</div>
""", unsafe_allow_html=True)


# ============================================================
# PANEL LATERAL
# ============================================================
with st.sidebar:
    st.markdown(f"""
    <div style="padding:0 0 1rem 0; border-bottom:1px solid {BORDER}; margin-bottom:1rem;">
        <p style="font-family:'JetBrains Mono'; font-size:0.65rem; color:{AMBER}; letter-spacing:2px; text-transform:uppercase; margin:0;">— Controles</p>
        <p style="font-family:'Fraunces', serif; font-style:italic; font-size:1.2rem; color:{CREAM}; margin:0.3rem 0 0 0;">Selección</p>
    </div>
    """, unsafe_allow_html=True)

    queries = sorted(snaps["query"].unique())
    query_sel = st.selectbox("Búsqueda", options=queries, index=len(queries) - 1)
    snaps_q = snaps[snaps["query"] == query_sel].sort_values("id")
    opciones_snap = {
        f"#{r.id} · {fmt_fechahora(r.fecha_hora)}": r.id for r in snaps_q.itertuples()
    }
    etiqueta_snap = st.selectbox(
        "Snapshot",
        options=list(opciones_snap.keys()),
        index=len(opciones_snap) - 1,
    )
    snap_id = opciones_snap[etiqueta_snap]

    obs_actual = cargar_observaciones(RUTA_DB, snap_id)

    rango_precio = st.slider(
        "Rango de precio",
        min_value=int(obs_actual["precio"].min()),
        max_value=int(obs_actual["precio"].max()),
        value=(int(obs_actual["precio"].min()), int(obs_actual["precio"].max())),
        step=500,
    )

    solo_envio = st.checkbox("Solo con envío gratis", value=False)
    solo_vendedor = st.checkbox("Solo con vendedor identificado", value=False)


# ============================================================
# FILTROS
# ============================================================
df = obs_actual[
    (obs_actual["precio"] >= rango_precio[0])
    & (obs_actual["precio"] <= rango_precio[1])
].copy()
if solo_envio:
    df = df[df["envio_gratis"] == 1]
if solo_vendedor:
    df = df[df["vendedor"].notna()]


# ============================================================
# META
# ============================================================
snap_info = snaps_q[snaps_q["id"] == snap_id].iloc[0]
prev_snaps = snaps_q[snaps_q["id"] < snap_id]
snap_anterior = int(prev_snaps["id"].max()) if not prev_snaps.empty else None

st.markdown(f"""
<div class="meta-bar">
    <div>SNAPSHOT &nbsp;·&nbsp; <strong>#{snap_id}</strong></div>
    <div>CAPTURADO &nbsp;·&nbsp; <strong>{fmt_fechahora(snap_info["fecha_hora"])}</strong></div>
    <div>BÚSQUEDA &nbsp;·&nbsp; <strong>"{query_sel}"</strong></div>
    <div>FUENTE &nbsp;·&nbsp; <strong>mercadolibre.com.mx</strong></div>
</div>
""", unsafe_allow_html=True)


# ============================================================
# KPIs
# ============================================================
n = len(df)
p_min = df["precio"].min() if n else 0
p_max = df["precio"].max() if n else 0
p_avg = df["precio"].mean() if n else 0
p_med = df["precio"].median() if n else 0
n_vendedores = df["vendedor"].nunique()

st.markdown(f"""
<div class="kpi-grid">
    <div class="kpi-cell">
        <p class="kpi-label">Listados</p>
        <p class="kpi-number">{n}</p>
        <p class="kpi-unit"><span class="kpi-tick"></span> Productos únicos</p>
    </div>
    <div class="kpi-cell kpi-cell-padded">
        <p class="kpi-label">Precio más bajo</p>
        <p class="kpi-number pos">${p_min:,.0f}</p>
        <p class="kpi-unit"><span class="kpi-tick"></span> Mejor oferta</p>
    </div>
    <div class="kpi-cell kpi-cell-padded">
        <p class="kpi-label">Mediana</p>
        <p class="kpi-number">${p_med:,.0f}</p>
        <p class="kpi-unit"><span class="kpi-tick"></span> Precio típico</p>
    </div>
    <div class="kpi-cell kpi-cell-padded">
        <p class="kpi-label">Precio más alto</p>
        <p class="kpi-number neg">${p_max:,.0f}</p>
        <p class="kpi-unit"><span class="kpi-tick"></span> Premium</p>
    </div>
    <div class="kpi-cell kpi-cell-padded">
        <p class="kpi-label">Vendedores</p>
        <p class="kpi-number">{n_vendedores}</p>
        <p class="kpi-unit"><span class="kpi-tick"></span> Compitiendo</p>
    </div>
</div>
""", unsafe_allow_html=True)

if df.empty:
    st.markdown(f"""
    <div class="empty-state">
        <p style="color:{COOL};">Sin productos en este rango.</p>
    </div>
    """, unsafe_allow_html=True)
    st.stop()


# ============================================================
# 01 — DISTRIBUCIÓN DE PRECIOS
# ============================================================
section_header(
    "GRÁFICA 01 / DISTRIBUCIÓN",
    "Distribución de precios",
    "Cómo se dispersan los precios de los listados actuales.",
)

fig = go.Figure()
fig.add_trace(go.Histogram(
    x=df["precio"], nbinsx=20,
    marker=dict(color=AMBER, line=dict(color=INK, width=1)),
    hovertemplate="$%{x:,.0f}<br>%{y} productos<extra></extra>",
))
fig.add_vline(x=p_med, line=dict(color=CREAM, dash="dash", width=1),
              annotation_text=f"Mediana ${p_med:,.0f}",
              annotation_position="top",
              annotation_font_color=CREAM,
              annotation_font_size=11)
fig = apply_chart_style(fig, height=320)
fig.update_layout(bargap=0.05, yaxis_title=None,
                  xaxis=dict(tickformat=",", title=None))
st.plotly_chart(fig, use_container_width=True)


# ============================================================
# 02 — TOP 10 MÁS BARATOS + TOP VENDEDORES
# ============================================================
section_header(
    "GRÁFICA 02 / OFERTAS Y COMPETENCIA",
    "Mejores precios y vendedores más activos",
    "Los diez productos más baratos del periodo y los vendedores con más listados publicados.",
)

col_a, col_b = st.columns([3, 2], gap="large")

with col_a:
    st.markdown('<p class="subhead">— TOP 10 MÁS BARATOS</p>', unsafe_allow_html=True)
    top_b = df.nsmallest(10, "precio").sort_values("precio", ascending=True)
    etiquetas = [t[:55] + ("…" if len(t) > 55 else "") for t in top_b["titulo"]]

    fig2 = go.Figure()
    fig2.add_trace(go.Bar(
        y=etiquetas[::-1], x=top_b["precio"][::-1],
        orientation="h",
        marker=dict(color=AMBER, line=dict(width=0)),
        text=[f"${p:,.0f}" for p in top_b["precio"][::-1]],
        textposition="outside",
        textfont=dict(color=CREAM, size=10, family="JetBrains Mono"),
        hovertemplate="<b>%{y}</b><br>$%{x:,.0f}<br>%{customdata}<extra></extra>",
        customdata=[(v or "Sin vendedor") for v in top_b["vendedor"][::-1]],
    ))
    fig2 = apply_chart_style(fig2, height=440)
    fig2.update_layout(
        yaxis=dict(showgrid=False, tickfont=dict(color=CREAM, size=10, family="DM Sans")),
        xaxis=dict(showgrid=True, gridcolor=BORDER),
        margin=dict(l=10, r=80, t=20, b=10),
    )
    st.plotly_chart(fig2, use_container_width=True)

with col_b:
    st.markdown('<p class="subhead muted">— TOP VENDEDORES</p>', unsafe_allow_html=True)
    by_seller = (
        df[df["vendedor"].notna()]
        .groupby("vendedor")
        .agg(listados=("ml_id", "count"), precio_avg=("precio", "mean"))
        .reset_index()
        .sort_values("listados", ascending=False)
        .head(10)
    )
    if by_seller.empty:
        st.markdown(f'<p style="color:{COOL}; padding:1rem;">Sin vendedores identificados en este filtro.</p>', unsafe_allow_html=True)
    else:
        fig3 = go.Figure()
        fig3.add_trace(go.Bar(
            y=by_seller["vendedor"][::-1], x=by_seller["listados"][::-1],
            orientation="h",
            marker=dict(color=AMBER_DIM, line=dict(width=0)),
            text=by_seller["listados"][::-1],
            textposition="outside",
            textfont=dict(color=CREAM, size=11, family="JetBrains Mono"),
            hovertemplate="<b>%{y}</b><br>%{x} listados<br>Precio prom $%{customdata:,.0f}<extra></extra>",
            customdata=by_seller["precio_avg"][::-1],
        ))
        fig3 = apply_chart_style(fig3, height=440)
        fig3.update_layout(
            yaxis=dict(showgrid=False, tickfont=dict(color=CREAM, size=11, family="DM Sans")),
            xaxis=dict(showgrid=True, gridcolor=BORDER),
            margin=dict(l=10, r=40, t=20, b=10),
        )
        st.plotly_chart(fig3, use_container_width=True)


# ============================================================
# 03 — TENDENCIA HISTÓRICA (si hay ≥2 snapshots)
# ============================================================
if len(snaps_q) >= 2:
    section_header(
        "GRÁFICA 03 / TENDENCIA",
        "Evolución del precio en el tiempo",
        f"Comportamiento de los snapshots capturados para \"{query_sel}\".",
    )

    serie = cargar_serie_precios(RUTA_DB, query_sel)
    agg = serie.groupby("fecha_hora").agg(
        min=("precio", "min"),
        max=("precio", "max"),
        avg=("precio", "mean"),
        med=("precio", "median"),
    ).reset_index()

    fig4 = go.Figure()
    fig4.add_trace(go.Scatter(
        x=agg["fecha_hora"], y=agg["max"], name="Máximo",
        mode="lines", line=dict(color=NEGATIVE, width=1, dash="dot"),
        hovertemplate="<b>%{x|%d %b %H:%M}</b><br>Máx $%{y:,.0f}<extra></extra>",
    ))
    fig4.add_trace(go.Scatter(
        x=agg["fecha_hora"], y=agg["min"], name="Mínimo",
        mode="lines", line=dict(color=POSITIVE, width=1, dash="dot"),
        fill="tonexty", fillcolor=AMBER_FILL,
        hovertemplate="<b>%{x|%d %b %H:%M}</b><br>Mín $%{y:,.0f}<extra></extra>",
    ))
    fig4.add_trace(go.Scatter(
        x=agg["fecha_hora"], y=agg["med"], name="Mediana",
        mode="lines+markers", line=dict(color=AMBER, width=2),
        marker=dict(size=8, color=AMBER),
        hovertemplate="<b>%{x|%d %b %H:%M}</b><br>Mediana $%{y:,.0f}<extra></extra>",
    ))
    fig4 = apply_chart_style(fig4, height=340)
    fig4.update_layout(legend=dict(orientation="h", y=1.1, x=0))
    st.plotly_chart(fig4, use_container_width=True)


# ============================================================
# 04 — ALERTAS DE CAMBIO DE PRECIO
# ============================================================
if snap_anterior is not None:
    section_header(
        "GRÁFICA 04 / ALERTAS",
        "Cambios desde el snapshot anterior",
        f"Diferencias contra el snapshot #{snap_anterior}. Productos con bajadas y subidas relevantes.",
    )

    obs_prev = cargar_observaciones(RUTA_DB, snap_anterior)[["ml_id", "precio"]]
    obs_prev = obs_prev.rename(columns={"precio": "precio_prev"})
    cmp = df.merge(obs_prev, on="ml_id", how="inner")
    cmp["delta"] = cmp["precio"] - cmp["precio_prev"]
    cmp["delta_pct"] = (cmp["delta"] / cmp["precio_prev"] * 100)
    cmp = cmp[cmp["delta"].abs() >= 1]

    col_x, col_y = st.columns(2, gap="large")

    with col_x:
        st.markdown('<p class="subhead">— BAJADAS DE PRECIO</p>', unsafe_allow_html=True)
        bajadas = cmp[cmp["delta"] < 0].sort_values("delta").head(8)
        if bajadas.empty:
            st.markdown(f'<p style="color:{COOL};">Sin bajadas detectadas.</p>', unsafe_allow_html=True)
        else:
            for _, row in bajadas.iterrows():
                titulo = row["titulo"][:62] + ("…" if len(row["titulo"]) > 62 else "")
                st.markdown(f"""
                <div class="alert-row down">
                    <div class="alert-title">{titulo}</div>
                    <div class="alert-prices">
                        ${row['precio_prev']:,.0f} → ${row['precio']:,.0f}
                        <span class="alert-delta down">{row['delta_pct']:+.1f}%</span>
                    </div>
                </div>
                """, unsafe_allow_html=True)

    with col_y:
        st.markdown('<p class="subhead muted">— SUBIDAS DE PRECIO</p>', unsafe_allow_html=True)
        subidas = cmp[cmp["delta"] > 0].sort_values("delta", ascending=False).head(8)
        if subidas.empty:
            st.markdown(f'<p style="color:{COOL};">Sin subidas detectadas.</p>', unsafe_allow_html=True)
        else:
            for _, row in subidas.iterrows():
                titulo = row["titulo"][:62] + ("…" if len(row["titulo"]) > 62 else "")
                st.markdown(f"""
                <div class="alert-row up">
                    <div class="alert-title">{titulo}</div>
                    <div class="alert-prices">
                        ${row['precio_prev']:,.0f} → ${row['precio']:,.0f}
                        <span class="alert-delta up">{row['delta_pct']:+.1f}%</span>
                    </div>
                </div>
                """, unsafe_allow_html=True)

    # Sumario
    nuevos = len(df[~df["ml_id"].isin(obs_prev["ml_id"])])
    salidos = len(obs_prev[~obs_prev["ml_id"].isin(df["ml_id"])])
    st.markdown(f"""
    <div style="display:flex; gap:2rem; margin-top:1rem; font-family:'JetBrains Mono'; font-size:0.75rem; color:{MUTED}; text-transform:uppercase; letter-spacing:1.5px;">
        <div>NUEVOS LISTADOS &nbsp;·&nbsp; <strong style="color:{POSITIVE};">{nuevos}</strong></div>
        <div>YA NO APARECEN &nbsp;·&nbsp; <strong style="color:{NEGATIVE};">{salidos}</strong></div>
    </div>
    """, unsafe_allow_html=True)
else:
    section_header(
        "GRÁFICA 04 / ALERTAS",
        "Cambios desde el snapshot anterior",
        "Las alertas requieren al menos dos capturas para comparar.",
    )
    st.markdown(f"""
    <div class="empty-state">
        <p style="color:{COOL}; font-family:'DM Sans';">
            Este es el primer snapshot para <strong>"{query_sel}"</strong>.<br>
            Ejecuta <code style="color:{AMBER};">python scraper.py "{query_sel}"</code> de nuevo en unos minutos para ver alertas.
        </p>
    </div>
    """, unsafe_allow_html=True)


# ============================================================
# 05 — TABLA COMPLETA
# ============================================================
st.markdown(f"""
<div class="section-block">
    <div class="section-meta">
        <span class="section-id">— ANEXO / LISTADO COMPLETO</span>
        <div class="section-divider"></div>
    </div>
    <p class="section-headline">Tabla detallada</p>
    <p class="section-deck">Todos los productos del snapshot con enlaces a Mercado Libre.</p>
</div>
""", unsafe_allow_html=True)

tabla = df[["titulo", "precio", "precio_anterior", "vendedor",
            "rating", "envio_gratis", "url"]].copy()
tabla.columns = ["Producto", "Precio", "Precio anterior", "Vendedor",
                 "Rating", "Envío gratis", "URL"]
tabla["Envío gratis"] = tabla["Envío gratis"].map({1: "sí", 0: "no"})

st.dataframe(
    tabla,
    use_container_width=True, height=480,
    column_config={
        "URL": st.column_config.LinkColumn("Ver en ML", display_text="ver →"),
        "Precio": st.column_config.NumberColumn("Precio", format="$%d"),
        "Precio anterior": st.column_config.NumberColumn("Precio anterior", format="$%d"),
        "Rating": st.column_config.NumberColumn("Rating", format="%.1f"),
    },
)
csv = tabla.to_csv(index=False).encode("utf-8")
st.download_button("DESCARGAR CSV", csv, f"ml_{query_sel.replace(' ','_')}_snap{snap_id}.csv", "text/csv")


# ============================================================
# PIE
# ============================================================
st.markdown(f"""
<div class="colophon">
    <div>ANÁLISIS DE COMPETIDORES · MERCADO LIBRE</div>
    <div>FUENTE · LISTADO.MERCADOLIBRE.COM.MX</div>
    <div>PYTHON · PLAYWRIGHT · SQLITE · STREAMLIT</div>
</div>
""", unsafe_allow_html=True)
