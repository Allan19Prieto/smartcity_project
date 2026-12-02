"""Tema visual del panel: paleta, estilos de tarjetas y plantilla de Plotly.

Todo el estilo vive aquí para que los módulos solo dibujen contenido.
"""

import html

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

# Paleta institucional: azul marino como base, acentos sobrios y un color por tecnología.
AZUL = "#0B3C5D"
AZUL_MEDIO = "#1D6A96"
TURQUESA = "#159A8C"
AMBAR = "#E0A21B"
CORAL = "#D9534F"
GRIS_TEXTO = "#5B6B7C"

COLORES_GRAFICOS = ["#1D6A96", "#159A8C", "#E0A21B", "#D9534F", "#6C5B9E", "#5FA8D3", "#8C9BAB", "#2E8B57"]

COLOR_TECNOLOGIA = {
    "PostgreSQL": "#336791",
    "MongoDB": "#13AA52",
    "Hadoop HDFS": "#E0A21B",
    "HDFS": "#E0A21B",
    "Apache Spark": "#E25A1C",
}

_CSS = f"""
<style>
    /* Contenedor principal */
    [data-testid="stMainBlockContainer"] {{
        padding-top: 1.2rem;
        padding-bottom: 2.5rem;
        max-width: 1500px;
    }}

    /* Encabezado tipo banner */
    .sc-hero {{
        background: linear-gradient(120deg, {AZUL} 0%, {AZUL_MEDIO} 60%, {TURQUESA} 100%);
        color: #FFFFFF;
        border-radius: 14px;
        padding: 1.4rem 1.8rem;
        margin-bottom: 1.2rem;
        box-shadow: 0 6px 18px rgba(11, 60, 93, 0.18);
    }}
    .sc-hero h1 {{
        color: #FFFFFF;
        font-size: 1.85rem;
        font-weight: 700;
        margin: 0 0 0.35rem 0;
        padding: 0;
    }}
    .sc-hero p {{
        color: rgba(255, 255, 255, 0.88);
        margin: 0;
        font-size: 0.95rem;
    }}
    .sc-hero .sc-chip {{
        display: inline-block;
        background: rgba(255, 255, 255, 0.16);
        border: 1px solid rgba(255, 255, 255, 0.28);
        border-radius: 999px;
        padding: 2px 11px;
        margin: 0.7rem 6px 0 0;
        font-size: 0.78rem;
        font-weight: 600;
    }}

    /* Títulos de sección con barra de acento */
    [data-testid="stMainBlockContainer"] h2,
    [data-testid="stMainBlockContainer"] h3 {{
        color: {AZUL};
        font-weight: 700;
    }}
    [data-testid="stMainBlockContainer"] h3 {{
        border-left: 4px solid {TURQUESA};
        padding-left: 0.6rem;
        margin-top: 0.4rem;
    }}

    /* Tarjetas de KPI */
    [data-testid="stMetric"] {{
        background: #FFFFFF;
        border: 1px solid #E3E8EF;
        border-top: 3px solid {AZUL_MEDIO};
        border-radius: 12px;
        padding: 0.85rem 1rem 0.7rem 1rem;
        box-shadow: 0 2px 8px rgba(15, 42, 74, 0.06);
        height: 100%;
        transition: box-shadow 0.15s ease, transform 0.15s ease;
    }}
    [data-testid="stMetric"]:hover {{
        box-shadow: 0 6px 16px rgba(15, 42, 74, 0.12);
        transform: translateY(-1px);
    }}
    [data-testid="stMetricLabel"] p {{
        color: {GRIS_TEXTO};
        font-size: 0.8rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.03em;
    }}
    [data-testid="stMetricValue"] {{
        color: {AZUL};
        font-weight: 700;
    }}
    [data-testid="stMetricDelta"] {{
        color: {GRIS_TEXTO} !important;
    }}
    [data-testid="stMetricDelta"] svg {{
        display: none;
    }}

    /* Grupo de KPI (IoT, movilidad, eventos) */
    .sc-grupo {{
        display: flex;
        align-items: center;
        gap: 0.5rem;
        margin: 0.9rem 0 0.4rem 0;
        font-weight: 700;
        color: {AZUL};
        font-size: 0.95rem;
    }}
    .sc-grupo .sc-origen {{
        font-weight: 600;
        font-size: 0.72rem;
        color: #FFFFFF;
        border-radius: 999px;
        padding: 2px 9px;
    }}

    /* Tarjetas de estado de los motores */
    .sc-motor {{
        background: #FFFFFF;
        border: 1px solid #E3E8EF;
        border-radius: 12px;
        padding: 0.8rem 1rem;
        box-shadow: 0 2px 8px rgba(15, 42, 74, 0.06);
        border-left: 5px solid var(--sc-color);
        min-height: 92px;
    }}
    .sc-motor .sc-nombre {{
        font-weight: 700;
        color: {AZUL};
        font-size: 1rem;
    }}
    .sc-motor .sc-rol {{
        color: {GRIS_TEXTO};
        font-size: 0.8rem;
        margin-top: 0.15rem;
    }}
    .sc-estado {{
        display: inline-flex;
        align-items: center;
        gap: 6px;
        margin-top: 0.45rem;
        font-size: 0.75rem;
        font-weight: 700;
        border-radius: 999px;
        padding: 2px 10px;
    }}
    .sc-estado::before {{
        content: "";
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: currentColor;
    }}
    .sc-on {{ background: #E6F6EF; color: #137A4B; }}
    .sc-off {{ background: #FDECEC; color: #B3261E; }}

    /* Contenedores con borde como tarjetas */
    [data-testid="stVerticalBlockBorderWrapper"] {{
        background: #FFFFFF;
        border-radius: 12px !important;
        border-color: #E3E8EF !important;
        box-shadow: 0 2px 8px rgba(15, 42, 74, 0.05);
    }}

    /* Selectores (st.radio horizontal) como pastillas */
    [data-testid="stRadioGroup"] {{
        gap: 0.4rem;
        flex-wrap: wrap;
    }}
    [data-testid="stRadioOption"] {{
        background: #FFFFFF;
        border: 1px solid #D5DDE7;
        border-radius: 999px;
        padding: 0.3rem 0.95rem;
        margin: 0;
        cursor: pointer;
        transition: all 0.15s ease;
    }}
    [data-testid="stRadioOption"]:hover {{
        border-color: {AZUL_MEDIO};
    }}
    [data-testid="stRadioOption"][data-selected="true"] {{
        background: {AZUL};
        border-color: {AZUL};
    }}
    [data-testid="stRadioOption"][data-selected="true"] p {{
        color: #FFFFFF;
        font-weight: 600;
    }}
    [data-testid="stRadioOption"] > div > div:first-child:not([data-testid]) {{
        display: none;
    }}

    /* Barra lateral */
    [data-testid="stSidebar"] {{
        background: #F3F6FA;
        border-right: 1px solid #E3E8EF;
    }}
    [data-testid="stSidebar"] h1 {{
        color: {AZUL};
        font-size: 1.45rem;
    }}

    /* Insignias de tecnologías */
    .tech-badge {{
        display: inline-block;
        padding: 4px 10px;
        font-size: 0.8rem;
        font-weight: 600;
        border-radius: 6px;
        margin: 0 5px 6px 0;
    }}
    .badge-pg {{ background-color: #E6EEF5; color: #336791; }}
    .badge-mg {{ background-color: #E6F6EC; color: #0E7A3B; }}
    .badge-sp {{ background-color: #FDEEE6; color: #C2470F; }}
    .badge-hd {{ background-color: #FDF5E2; color: #9A6B00; }}

    /* Separadores más suaves */
    hr {{
        margin: 1.4rem 0 !important;
        border-color: #E3E8EF !important;
    }}
</style>
"""


def _plantilla_plotly():
    plantilla = go.layout.Template(pio.templates["plotly_white"])
    plantilla.layout.colorway = COLORES_GRAFICOS
    plantilla.layout.font = {"family": "Inter, 'Segoe UI', sans-serif", "color": "#2B3A4A", "size": 12}
    plantilla.layout.paper_bgcolor = "rgba(0,0,0,0)"
    plantilla.layout.plot_bgcolor = "rgba(0,0,0,0)"
    plantilla.layout.xaxis.gridcolor = "#EEF2F6"
    plantilla.layout.yaxis.gridcolor = "#EEF2F6"
    plantilla.layout.hoverlabel = {"bgcolor": "#FFFFFF", "bordercolor": "#D5DDE7", "font": {"color": "#2B3A4A"}}
    plantilla.layout.legend = {"orientation": "h", "y": -0.2}
    pio.templates["smartcity"] = plantilla
    pio.templates.default = "smartcity"


def aplicar_tema():
    """Inyecta los estilos y deja la plantilla de Plotly como predeterminada."""
    st.markdown(_CSS, unsafe_allow_html=True)
    _plantilla_plotly()


def encabezado(titulo, subtitulo, chips=()):
    chips_html = "".join(f'<span class="sc-chip">{html.escape(c)}</span>' for c in chips)
    st.markdown(
        f'<div class="sc-hero"><h1>{html.escape(titulo)}</h1><p>{html.escape(subtitulo)}</p>{chips_html}</div>',
        unsafe_allow_html=True,
    )


def grupo_kpi(nombre, origen):
    color = COLOR_TECNOLOGIA.get(origen, AZUL_MEDIO)
    st.markdown(
        f'<div class="sc-grupo">{html.escape(nombre)}'
        f'<span class="sc-origen" style="background:{color}">{html.escape(origen)}</span></div>',
        unsafe_allow_html=True,
    )


def tarjeta_motor(nombre, rol, activo, detalle=""):
    color = COLOR_TECNOLOGIA.get(nombre, AZUL_MEDIO)
    estado = '<span class="sc-estado sc-on">ACTIVO</span>' if activo else '<span class="sc-estado sc-off">SIN CONEXIÓN</span>'
    st.markdown(
        f'<div class="sc-motor" style="--sc-color:{color}" title="{html.escape(str(detalle))}">'
        f'<div class="sc-nombre">{html.escape(nombre)}</div><div class="sc-rol">{html.escape(str(rol))}</div>{estado}</div>',
        unsafe_allow_html=True,
    )
