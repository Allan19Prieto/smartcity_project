"""Módulo de Visión General y Estado del Ecosistema SmartCity."""

import time

import streamlit as st
import streamlit.components.v1 as components
from services.db_service import (get_cluster_status, get_storage_volume_summary, get_spatial_locations,
                                 get_catalog_kpis, nivel_enunciado)
from services.filtros import kpis_filtrados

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
    st.caption("Origen de datos: `PostgreSQL 15 (tabla ubicaciones)` — Haz clic o pasa el cursor sobre cada zona para ver su distrito y cantidad de sensores.")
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
        map_style="open-street-map",
        height=440,
    )
    fig_map.update_layout(margin={"r": 0, "t": 0, "l": 0, "b": 0})
    st.plotly_chart(fig_map, use_container_width=True)


def _numero(valor, formato="{:,.0f}", sufijo=""):
    return "N/D" if valor is None else formato.format(valor) + sufijo


def _kpis_periodo(filtros):
    """KPI que responden a los filtros de la barra lateral (fecha, zona y tipo de sensor)."""
    st.subheader("Indicadores del Período Seleccionado")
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

    st.markdown("**IoT** · origen: PostgreSQL")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Sensores", f"{k['sensores']:,}", f"{k['activos']:,} activos · {k['inactivos']:,} inactivos", delta_color="off",
              help="Sensores de las zonas y tipos elegidos (no depende de las fechas).")
    c2.metric("Lecturas recibidas", f"{k['lecturas']:,}", f"{k['mediciones']:,} mediciones", delta_color="off")
    c3.metric("Lecturas por día", _numero(k["lecturas_por_dia"]),
              f"{_numero(k['lecturas_por_hora'])} por hora" if k["lecturas_por_hora"] else None, delta_color="off",
              help="Promedio entre la primera y la última lectura del período.")
    c4.metric("Lecturas por segundo", _numero(k["lecturas_por_segundo"], "{:,.3f}"), delta_color="off")

    st.markdown("**Movilidad y estacionamientos** · origen: PostgreSQL")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Vehículos detectados", _numero(k["vehiculos"]), delta_color="off")
    c2.metric("Velocidad promedio", _numero(k["velocidad"], "{:,.1f}", " km/h"), delta_color="off")
    c3.metric("Congestión alta", _numero(k["congestion_alta_pct"], "{:,.1f}", " %"), "de las lecturas de tráfico", delta_color="off")
    c4.metric("Ocupación de estacionamientos", _numero(k["ocupacion_pct"], "{:,.1f}", " %"), "plazas ocupadas / capacidad", delta_color="off")

    st.markdown("**Eventos** · origen: MongoDB")
    c1, c2, _, _ = st.columns(4)
    c1.metric("Alertas generadas", _numero(k["alertas"]), delta_color="off")
    c2.metric("Incidentes registrados", _numero(k["incidentes"]), delta_color="off",
              help="Los incidentes no guardan el tipo de sensor: solo se filtran por fecha y zona.")


def render(filtros=None):
    st.title("Panel Centralizado de Monitoreo Urbano")
    st.markdown(
        """
        Plataforma unificada para la observación y análisis de la infraestructura urbana de SmartCity Analytics.
        El sistema consolida los cuatro motores principales de la arquitectura: **PostgreSQL** para catálogos
        estructurados en 3NF, **MongoDB** para telemetría IoT semiestructurada, **Hadoop HDFS** como Data Lake distribuido
        y **Apache Spark** para el procesamiento analítico masivo en memoria.
        """
    )
    
    st.divider()

    # 1. ESTADO DE LOS SERVICIOS DEL CLÚSTER
    st.subheader("Estado de Conectividad de los Motores de Datos")
    cluster_status = get_cluster_status(force_refresh=st.button("Actualizar Diagnóstico de Conexión"))

    cols = st.columns(4)
    for col, (engine, data) in zip(cols, cluster_status.items()):
        with col:
            status_indicator = "ACTIVO" if data["online"] else "CONTINGENCIA LOCAL"
            st.metric(
                label=f"{engine}",
                value=status_indicator,
                help=data["detail"]
            )
            st.caption(f"**Función:** {data['role']}")
            st.caption(f"_{data['detail']}_")

    st.divider()

    # 2. INDICADORES DEL PERÍODO (responden a los filtros)
    _kpis_periodo(filtros)

    st.divider()

    # 3. ESTADO GLOBAL DEL SISTEMA (no depende de los filtros)
    st.subheader("Estado Global del Sistema y Volumen de Datos")
    st.caption("Estos indicadores describen todo el sistema y **no cambian con los filtros**.")
    df_vol, mayor_copia_mb = get_storage_volume_summary()
    df_geo, geo_live = get_spatial_locations()
    kpis = get_catalog_kpis()

    # Resultado de Spark: viene de los Parquet de data_lake/, con su fecha de generación.
    from pathlib import Path
    q1_file = Path(__file__).resolve().parents[2] / "data_lake" / "analitica_spark" / "q1_ocupacion_zona.parquet"
    ocu_media_kpi, ocu_fecha = None, None
    if q1_file.exists():
        try:
            import pandas as pd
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
            "copia más grande entre PostgreSQL y MongoDB (HDFS guarda las exportaciones de ambos). 1 MB = 1.000.000 bytes. Referencia del enunciado (pág. 7): Mínimo 100 MB (Aceptable) · "
            "Recomendado 500 MB–1 GB (Bueno) · Avanzado 1–5 GB (Excelente) · Muy Avanzado > 5 GB (Sobresaliente)."
        )

    st.divider()

    # 2.5 MAPA ESPACIAL DE GEOLOCALIZACIÓN
    st.subheader("Mapa Espacial de Zonas Monitoreadas (Gran Área Metropolitana)")
    if filtros and filtros["zonas"] and not df_geo.empty:
        df_geo = df_geo[df_geo["id_ubicacion"].isin(filtros["zonas"])]
    if df_geo.empty:
        st.info("Sin zonas con coordenadas para mostrar (PostgreSQL no responde, o las zonas elegidas no tienen coordenadas).")
    else:
        _mapa(df_geo)

    st.divider()


    # 3. DIAGRAMA ARQUITECTÓNICO DEL PIPELINE DE DATOS EN MERMAID
    st.subheader("Topología Arquitectónica del Pipeline (Extremo a Extremo)")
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
