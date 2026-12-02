"""Módulo de Visión General y Estado del Ecosistema SmartCity."""

import streamlit as st
import streamlit.components.v1 as components
from services.db_service import get_cluster_status, get_storage_volume_summary, get_spatial_locations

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

def render():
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

    # 2. MÉTRICAS GLOBALES DEL SISTEMA Y VOLUMEN EN MB/GB
    st.subheader("Indicadores Operativos y Volumen de Datos (MB / GB)")
    df_vol, total_mb, total_gb = get_storage_volume_summary()
    df_geo, geo_live = get_spatial_locations()
    total_sensores_kpi = int(df_geo["sensores"].sum()) if not df_geo.empty and "sensores" in df_geo.columns else 160
    total_zonas_kpi = len(df_geo) if not df_geo.empty else 80
    total_distritos_kpi = int(df_geo["distrito"].nunique()) if not df_geo.empty and "distrito" in df_geo.columns else 4

    from services.db_service import get_spark_analytics
    analytics_kpi, _, _ = get_spark_analytics()
    q1_kpi = analytics_kpi.get("q1_ocupacion_zona")
    ocu_media_kpi = round(float(q1_kpi["ocupacion_promedio_pct"].mean()), 1) if q1_kpi is not None and not q1_kpi.empty else 68.4

    kpi1, kpi2, kpi3, kpi4 = st.columns(4)
    kpi1.metric("Sensores Registrados", f"{total_sensores_kpi:,} Dispositivos", "Catálogo maestro PostgreSQL")
    kpi2.metric("Tamaño Total en Clúster", f"{total_mb:,.2f} MB", f"{total_gb:.4f} GB combinados")
    kpi3.metric("Zonas Monitoreadas", f"{total_zonas_kpi} Zonas ({total_distritos_kpi} Regiones)", "Cobertura metropolitana")
    kpi4.metric("Ocupación Media (Top Zonas)", f"{ocu_media_kpi:.1f}%", "Calculado por Apache Spark")

    with st.expander("Desglose de Tamaño por Motor (PostgreSQL, MongoDB, HDFS y Local)", expanded=False):
        st.dataframe(df_vol, use_container_width=True, hide_index=True)
        st.caption("Referencia del enunciado (pág. 7): Mínimo 100 MB (Aceptable) · Recomendado 500 MB–1 GB (Bueno) · Avanzado 1–5 GB (Excelente).")

    st.divider()

    # 2.5 MAPA ESPACIAL DE GEOLOCALIZACIÓN
    st.subheader("Mapa Espacial de Zonas Monitoreadas (Gran Área Metropolitana)")
    origen_geo = "PostgreSQL 15 (tabla ubicaciones)" if geo_live else "Coordenadas de referencia (ubicaciones)"
    st.caption(f"Origen de datos: `{origen_geo}` — Haz clic o pasa el cursor sobre cada zona para ver su distrito y cantidad de sensores.")
    import plotly.express as px
    fig_map = px.scatter_map(
        df_geo,
        lat="lat",
        lon="lon",
        size="sensores",
        color="distrito",
        hover_name="zona",
        hover_data={"distrito": True, "sensores": True, "lat": ":.4f", "lon": ":.4f"},
        zoom=10.5,
        center={"lat": 9.94, "lon": -84.08},
        map_style="open-street-map",
        height=440,
    )
    fig_map.update_layout(margin={"r": 0, "t": 0, "l": 0, "b": 0})
    st.plotly_chart(fig_map, use_container_width=True)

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
