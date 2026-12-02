"""Panel principal: toda la información en una sola pantalla.

Estado de los motores, KPI, los cuatro gráficos obligatorios, mapa y tabla de detalle
responden a los filtros de la barra lateral (salvo el resultado de Spark, que se calcula
en lote). La arquitectura se muestra en la sección de consultas por tecnología.
"""

import time
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
import streamlit.components.v1 as components
from services.db_service import (get_cluster_status, get_storage_volume_summary, get_spatial_locations,
                                 get_catalog_kpis, nivel_enunciado)
from services.tema import encabezado, grupo_kpi, tarjeta_motor
from services.filtros import (VARIABLES_GRAFICO, comparativa_zonas, kpis_filtrados, lecturas_por_tipo,
                              serie_temporal, tabla_detalle)

DATA_LAKE = Path(__file__).resolve().parents[2] / "data_lake"

def render_mermaid(diagram_code: str, height: int = 560):
    """Renderiza diagramas de arquitectura en Mermaid con soporte de subgrafos y tema profesional."""
    html_code = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <script type="module">
            import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.esm.min.mjs';
            mermaid.initialize({{
                startOnLoad: true,
                theme: 'dark',
                securityLevel: 'loose',
                themeVariables: {{
                    darkMode: true,
                    background: 'transparent',
                    primaryColor: '#1e293b',
                    primaryTextColor: '#f8fafc',
                    primaryBorderColor: '#38bdf8',
                    lineColor: '#64748b',
                    secondaryColor: '#0f172a',
                    tertiaryColor: '#1e293b',
                    fontFamily: 'Inter, system-ui, -apple-system, sans-serif',
                    fontSize: '13px'
                }}
            }});
        </script>
        <style>
            body {{
                margin: 0;
                padding: 10px;
                background-color: transparent;
                display: flex;
                justify-content: center;
                align-items: center;
                font-family: Inter, system-ui, -apple-system, sans-serif;
            }}
            .mermaid {{
                width: 100%;
                text-align: center;
            }}
            svg {{
                max-width: 100%;
                height: auto;
            }}
        </style>
    </head>
    <body>
        <pre class="mermaid">
{diagram_code}
        </pre>
    </body>
    </html>
    """
    components.html(html_code, height=height, scrolling=False)

def _mapa(df_geo):
    import plotly.express as px
    st.caption("Origen: **PostgreSQL** (tabla `ubicaciones`). Pasa el cursor sobre cada zona para ver su distrito y sensores.")
    fig_map = px.scatter_map(
        df_geo,
        lat="lat",
        lon="lon",
        size="sensores",
        color="distrito",
        hover_name="zona",
        hover_data={"distrito": True, "sensores": True, "lat": ":.4f", "lon": ":.4f", "id_ubicacion": False},
        zoom=10.5,
        center={"lat": 9.94, "lon": -84.08},
        map_style="carto-positron",
        height=420,
    )
    fig_map.update_layout(margin={"r": 0, "t": 0, "l": 0, "b": 0})
    st.plotly_chart(fig_map, use_container_width=True)


def _numero(valor, formato="{:,.0f}", sufijo=""):
    return "N/D" if valor is None else formato.format(valor) + sufijo


def _kpis_periodo(filtros):
    """KPI que responden a los filtros de la barra lateral (fecha, zona y tipo de sensor)."""
    st.subheader("Indicadores del Período")
    if not filtros:
        st.info("Filtros no disponibles: PostgreSQL no responde.")
        return
    zonas = ", ".join(filtros["etiquetas_zonas"]) or "todas"
    tipos = ", ".join(filtros["etiquetas_tipos"]) or "todos"
    st.caption(f"**Filtros:** {filtros['ini']:%d/%m/%Y} – {filtros['fin']:%d/%m/%Y} (hora local) · "
               f"**Zonas:** {zonas} · **Tipo de sensor:** {tipos}. Se cambian en la barra lateral.")

    k = kpis_filtrados(filtros["ini"], filtros["fin"], filtros["zonas"], filtros["tipos"])
    if k is None:
        st.info("No se pudieron calcular los indicadores: PostgreSQL no responde.")
        return
    if not k["lecturas"]:
        st.warning("No hay lecturas para esta combinación de filtros.")

    grupo_kpi("IoT", "PostgreSQL")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Sensores", f"{k['sensores']:,}", f"{k['activos']:,} activos · {k['inactivos']:,} inactivos", delta_color="off",
              help="Sensores de las zonas y tipos elegidos (no depende de las fechas).")
    c2.metric("Lecturas recibidas", f"{k['lecturas']:,}", f"{k['mediciones']:,} mediciones", delta_color="off")
    c3.metric("Lecturas por día", _numero(k["lecturas_por_dia"]),
              f"{_numero(k['lecturas_por_hora'])} por hora" if k["lecturas_por_hora"] else None, delta_color="off",
              help="Promedio entre la primera y la última lectura del período.")
    c4.metric("Lecturas por segundo", _numero(k["lecturas_por_segundo"], "{:,.3f}"), delta_color="off")

    grupo_kpi("Movilidad y estacionamientos", "PostgreSQL")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Vehículos detectados", _numero(k["vehiculos"]), delta_color="off")
    c2.metric("Velocidad promedio", _numero(k["velocidad"], "{:,.1f}", " km/h"), delta_color="off")
    c3.metric("Congestión alta", _numero(k["congestion_alta_pct"], "{:,.1f}", " %"), "de las lecturas de tráfico", delta_color="off")
    c4.metric("Ocupación de estacionamientos", _numero(k["ocupacion_pct"], "{:,.1f}", " %"), "plazas ocupadas / capacidad", delta_color="off")

    grupo_kpi("Eventos", "MongoDB")
    c1, c2, _, _ = st.columns(4)
    c1.metric("Alertas generadas", _numero(k["alertas"]), delta_color="off")
    c2.metric("Incidentes registrados", _numero(k["incidentes"]), delta_color="off",
              help="Los incidentes no guardan el tipo de sensor: solo se filtran por fecha y zona.")


def _estado_motores():
    titulo, boton = st.columns([3, 1], vertical_alignment="bottom")
    titulo.subheader("Estado de los Motores de Datos")
    cluster_status = get_cluster_status(force_refresh=boton.button("Actualizar diagnóstico", key="actualizar_estado",
                                                                   use_container_width=True))
    for col, (engine, data) in zip(st.columns(4), cluster_status.items()):
        with col:
            tarjeta_motor(engine, data["role"], data["online"], data["detail"])


def _graficos(filtros):
    st.subheader("Gráficos Analíticos")
    if not filtros:
        st.info("Gráficos no disponibles: PostgreSQL no responde.")
        return
    args = (filtros["ini"], filtros["fin"], filtros["zonas"], filtros["tipos"])
    variable = st.radio("Variable de los gráficos 1 y 2:", list(VARIABLES_GRAFICO), format_func=VARIABLES_GRAFICO.get,
                        horizontal=True, key="variable_graficos")
    nombre = VARIABLES_GRAFICO[variable]

    c1, c2 = st.columns(2)
    with c1.container(border=True):
        st.markdown(f"**1. Serie temporal:** promedio diario de {nombre.lower()}")
        st.caption("Origen: **PostgreSQL** · responde a los filtros")
        df = serie_temporal(*args, variable)
        if df.empty:
            st.info("Sin datos para estos filtros.")
        else:
            fig = px.line(df, x="dia", y="promedio", labels={"dia": "Día (hora local)", "promedio": nombre})
            fig.update_layout(height=320, margin={"t": 10, "b": 10, "l": 10, "r": 10})
            st.plotly_chart(fig, use_container_width=True)
    with c2.container(border=True):
        st.markdown(f"**2. Comparativa por zonas:** promedio de {nombre.lower()}")
        st.caption("Origen: **PostgreSQL** · responde a los filtros (20 zonas con más mediciones)")
        df = comparativa_zonas(*args, variable)
        if df.empty:
            st.info("Sin datos para estos filtros.")
        else:
            fig = px.bar(df, x="zona", y="promedio", labels={"zona": "Zona", "promedio": nombre},
                         hover_data={"mediciones": ":,"})
            fig.update_layout(height=320, margin={"t": 10, "b": 10, "l": 10, "r": 10}, xaxis_tickangle=-35)
            st.plotly_chart(fig, use_container_width=True)

    c3, c4 = st.columns(2)
    with c3.container(border=True):
        st.markdown("**3. Distribución proporcional:** lecturas por tipo de sensor")
        st.caption("Origen: **PostgreSQL** · responde a los filtros")
        df = lecturas_por_tipo(*args)
        if df.empty:
            st.info("Sin datos para estos filtros.")
        else:
            fig = px.pie(df, names="tipo", values="lecturas", hole=0.5)
            fig.update_layout(height=320, margin={"t": 10, "b": 10, "l": 10, "r": 10})
            st.plotly_chart(fig, use_container_width=True)
    with c4.container(border=True):
        _grafico_spark()


def _grafico_spark():
    st.markdown("**4. Resultado de Spark:** velocidad y volumen vehicular por hora del día")
    archivo = DATA_LAKE / "analitica_spark" / "q2_congestion_hora.parquet"
    if not archivo.exists():
        st.caption("Origen: **Apache Spark**")
        st.info("Sin resultados de Spark. Ejecuta `python spark/analitica_spark.py`.")
        return
    generado = time.strftime("%Y-%m-%d %H:%M", time.localtime(archivo.stat().st_mtime))
    st.caption(f"Origen: **Apache Spark** (Parquet generado el {generado}) · calculado en lote: **no responde a los filtros**")
    df = pd.read_parquet(archivo).sort_values("hora")
    fig = px.bar(df, x="hora", y="volumen_vehicular", labels={"hora": "Hora local", "volumen_vehicular": "Vehículos promedio"})
    fig.add_scatter(x=df["hora"], y=df["velocidad_kmh"], name="Velocidad (km/h)", yaxis="y2", mode="lines+markers")
    fig.update_layout(height=320, margin={"t": 10, "b": 10, "l": 10, "r": 10}, showlegend=False,
                      yaxis2={"overlaying": "y", "side": "right", "title": "Velocidad (km/h)"})
    st.plotly_chart(fig, use_container_width=True)


def _mapa_y_tabla(filtros):
    col_mapa, col_tabla = st.columns([5, 6])
    with col_mapa.container(border=True):
        st.subheader("Mapa de Zonas")
        df_geo, _ = get_spatial_locations()
        if filtros and filtros["zonas"] and not df_geo.empty:
            df_geo = df_geo[df_geo["id_ubicacion"].isin(filtros["zonas"])]
        if df_geo.empty:
            st.info("Sin zonas con coordenadas para mostrar (PostgreSQL no responde, o las zonas elegidas no tienen coordenadas).")
        else:
            _mapa(df_geo)
    with col_tabla.container(border=True):
        st.subheader("Detalle de Lecturas")
        if not filtros:
            st.info("Tabla no disponible: PostgreSQL no responde.")
            return
        df = tabla_detalle(filtros["ini"], filtros["fin"], filtros["zonas"], filtros["tipos"])
        st.caption("Origen: **PostgreSQL** · últimas 1.000 lecturas con los filtros. Usa la lupa de la tabla para buscar.")
        if df.empty:
            st.info("Sin lecturas para estos filtros.")
        else:
            st.dataframe(df, use_container_width=True, hide_index=True, height=420)


def _estado_global():
    st.subheader("Volumen y Estado Global del Sistema")
    st.caption("Describen todo el sistema y **no cambian con los filtros**.")
    df_vol, mayor_copia_mb = get_storage_volume_summary()
    kpis = get_catalog_kpis()

    q1_file = DATA_LAKE / "analitica_spark" / "q1_ocupacion_zona.parquet"
    ocu_media_kpi, ocu_fecha = None, None
    if q1_file.exists():
        try:
            q1_kpi = pd.read_parquet(q1_file)
            if not q1_kpi.empty:
                ocu_media_kpi = float(q1_kpi["ocupacion_promedio_pct"].mean())
                ocu_fecha = time.strftime("%Y-%m-%d %H:%M", time.localtime(q1_file.stat().st_mtime))
        except Exception:
            pass

    kpi1, kpi2, kpi3, kpi4 = st.columns(4)
    if kpis:
        kpi1.metric("Sensores Registrados (total)", f"{kpis['sensores']:,}", f"{kpis['activos']:,} activos (PostgreSQL)", delta_color="off")
        kpi3.metric("Zonas Monitoreadas", f"{kpis['zonas']:,}", f"{kpis['distritos']} distritos (PostgreSQL)", delta_color="off")
    else:
        kpi1.metric("Sensores Registrados (total)", "N/D", "PostgreSQL sin conexión", delta_color="off")
        kpi3.metric("Zonas Monitoreadas", "N/D", "PostgreSQL sin conexión", delta_color="off")
    kpi2.metric("Volumen de Datos", f"{mayor_copia_mb:,.0f} MB" if mayor_copia_mb else "N/D",
                nivel_enunciado(mayor_copia_mb) if mayor_copia_mb else "Sin conexión", delta_color="off",
                help="Tamaño de la copia más grande de los datos (ver desglose). No se suman los motores porque guardan las mismas lecturas.")
    if ocu_media_kpi is not None:
        kpi4.metric("Ocupación Media (Top 10 Zonas)", f"{ocu_media_kpi:.1f}%", f"Spark, generado {ocu_fecha}", delta_color="off")
    else:
        kpi4.metric("Ocupación Media (Top 10 Zonas)", "N/D", "Sin resultados de Spark", delta_color="off")

    with st.expander("Desglose de Tamaño por Motor (PostgreSQL, MongoDB, HDFS y Local)", expanded=False):
        st.dataframe(df_vol, use_container_width=True, hide_index=True)
        st.caption(
            "Cada motor guarda una copia de las mismas lecturas, por eso **no se suman**: el volumen del proyecto es el de la "
            "copia más grande entre PostgreSQL y MongoDB (HDFS guarda las exportaciones de ambos). 1 MB = 1.000.000 bytes. "
            "Referencia del enunciado (pág. 7): Mínimo 100 MB (Aceptable) · Recomendado 500 MB–1 GB (Bueno) · "
            "Avanzado 1–5 GB (Excelente) · Muy Avanzado > 5 GB (Sobresaliente)."
        )


def render(filtros=None):
    encabezado(
        "Panel Centralizado de Monitoreo Urbano",
        "SmartCity Analytics · Los filtros de la barra lateral aplican a todo el panel.",
        ("PostgreSQL · catálogos 3FN", "MongoDB · telemetría IoT", "Hadoop HDFS · Data Lake", "Apache Spark · procesamiento masivo"),
    )
    _estado_motores()
    st.divider()
    _kpis_periodo(filtros)
    st.divider()
    _graficos(filtros)
    st.divider()
    _mapa_y_tabla(filtros)
    st.divider()
    _estado_global()


def render_arquitectura():
    st.header("Arquitectura del Pipeline (Extremo a Extremo)")
    st.markdown(
        """
        Diagrama de flujo multicapa que ilustra la ingesta desde fuentes heterogéneas, la persistencia transaccional y documental,
        el ciclo de vida en el Data Lake Hadoop HDFS con Apache Spark, y la entrega final en la interfaz analítica:
        """
    )
    mermaid_pipeline = """
flowchart LR
    subgraph S1 ["1. Fuentes Primarias"]
        F1["CSV Birmingham Parking"]
        F2["CSV Trafico Vehicular"]
        F3["Telemetria IoT Sintetica"]
    end

    subgraph S2 ["2. Ingesta y Limpieza"]
        ETL["Normalizacion UTC y 3NF<br/>Validacion de Integridad"]
    end

    subgraph S3 ["3. Persistencia Base (Sprint 1)"]
        PG[("PostgreSQL 15<br/>17 Tablas en 3NF")]
        MG[("MongoDB 6.0<br/>Coleccion IoT BSON")]
    end

    subgraph S4 ["4. Data Lake y Spark (Sprint 2)"]
        HDFS[("Hadoop HDFS<br/>/crudo y /depurado")]
        SPARK{{"Apache Spark 3.5.1<br/>10 Analisis Masivos"}}
        PARQUET[("Datasets Parquet<br/>Snappy Columnar")]
        HDFS --> SPARK
        SPARK --> PARQUET
    end

    subgraph S5 ["5. Publicacion"]
        DASH["Dashboard Streamlit<br/>Trazabilidad y Benchmark"]
    end

    F1 --> ETL
    F2 --> ETL
    F3 --> ETL
    ETL --> PG
    ETL --> MG
    ETL --> HDFS
    PG --> DASH
    MG --> DASH
    PARQUET --> DASH

    style S1 fill:#0f172a,stroke:#38bdf8,stroke-width:2px,color:#fff
    style S2 fill:#0f172a,stroke:#4ade80,stroke-width:2px,color:#fff
    style S3 fill:#0f172a,stroke:#a78bfa,stroke-width:2px,color:#fff
    style S4 fill:#0f172a,stroke:#fb923c,stroke-width:2px,color:#fff
    style S5 fill:#0f172a,stroke:#f472b6,stroke-width:2px,color:#fff

    style F1 fill:#1e293b,stroke:#38bdf8,color:#fff
    style F2 fill:#1e293b,stroke:#38bdf8,color:#fff
    style F3 fill:#1e293b,stroke:#38bdf8,color:#fff
    style ETL fill:#1e293b,stroke:#4ade80,color:#fff
    style PG fill:#1e293b,stroke:#a78bfa,color:#fff
    style MG fill:#1e293b,stroke:#a78bfa,color:#fff
    style HDFS fill:#1e293b,stroke:#fb923c,color:#fff
    style SPARK fill:#1e293b,stroke:#fb923c,color:#fff
    style PARQUET fill:#1e293b,stroke:#fb923c,color:#fff
    style DASH fill:#1e293b,stroke:#f472b6,color:#fff
"""
    render_mermaid(mermaid_pipeline, height=480)
