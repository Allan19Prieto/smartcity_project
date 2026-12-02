"""Módulo de Evaluación de Rendimiento y Comparativa Tecnológica (Etapa 8).

Todo número de tiempo que se muestra aquí sale de una medición real:
data_lake/benchmark_resultados.json y data_lake/benchmark_historial.jsonl, que
genera spark/analitica_spark.py. Si no hay mediciones, se indica cómo obtenerlas.
"""

import json
import time
from pathlib import Path
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from services.db_service import execute_postgres_query

DATA_LAKE = Path(__file__).resolve().parents[2] / "data_lake"
SIN_DATOS = "Aún no hay mediciones. Ejecuta `python spark/analitica_spark.py` (o `python ejecutar_todo.py`)."


def _leer_benchmark():
    try:
        return json.loads((DATA_LAKE / "benchmark_resultados.json").read_text(encoding="utf-8"))
    except Exception:
        return None


def _leer_historial() -> pd.DataFrame:
    """Una fila por ejecución que midió la misma agregación en ambos motores."""
    filas = []
    try:
        for linea in (DATA_LAKE / "benchmark_historial.jsonl").read_text(encoding="utf-8").splitlines():
            if linea.strip():
                filas.append(json.loads(linea))
    except Exception:
        pass
    df = pd.DataFrame(filas)
    columnas = ["spark_agregacion_ms", "pg_tiempo_agregacion_ms", "spark_registros_procesados", "pg_registros_medidos"]
    if df.empty or not set(columnas).issubset(df.columns):
        return pd.DataFrame()
    return df.dropna(subset=columnas)


def render():
    st.header("Evaluación de Rendimiento: PostgreSQL vs Apache Spark")
    st.markdown(
        """
        Comparación **medida** entre el motor relacional indexado (**PostgreSQL 15**) y el motor de
        cómputo en memoria (**Apache Spark 3.5**). Ambos ejecutan la **misma agregación**:
        conteo y promedio de mediciones por zona y variable.
        """
    )
    st.divider()

    bench = _leer_benchmark()
    comparable = bool(bench) and bench.get("spark_agregacion_ms") is not None

    # 1. TARJETAS: solo valores medidos
    c1, c2, c3, c4 = st.columns(4)
    if comparable:
        pg_ms = bench.get("pg_tiempo_agregacion_ms")
        c1.metric("PostgreSQL (misma agregación)", f"{pg_ms:,.0f} ms" if pg_ms is not None else "N/D",
                  f"{bench.get('pg_registros_medidos') or 0:,} mediciones", delta_color="off")
        c2.metric("Spark (misma agregación)", f"{bench['spark_agregacion_ms']:,.0f} ms",
                  f"{bench.get('spark_registros_procesados') or 0:,} mediciones", delta_color="off")
        if pg_ms:
            ratio = bench["spark_agregacion_ms"] / pg_ms
            ganador = "PostgreSQL" if ratio > 1 else "Spark"
            c3.metric("Más rápido en esta medición", ganador,
                      f"{max(ratio, 1 / ratio):.1f}x de diferencia", delta_color="off")
        else:
            c3.metric("Más rápido en esta medición", "N/D")
    elif bench:
        c1.metric("Tiempo de los 10 análisis Spark", f"{bench.get('spark_tiempo_total_ms', 0):,.0f} ms", delta_color="off")
        c2.metric("Agregación en PostgreSQL", f"{bench.get('pg_tiempo_agregacion_ms') or 0:,.0f} ms", delta_color="off")
        c3.metric("Comparación", "No equivalente", "Repite la medición", delta_color="off")
    else:
        c1.metric("PostgreSQL (misma agregación)", "N/D")
        c2.metric("Spark (misma agregación)", "N/D")
        c3.metric("Más rápido en esta medición", "N/D")
    c4.metric("Modo de ejecución de Spark", bench.get("spark_master", "N/D") if bench else "N/D",
              f"Medido el {bench['fecha_ejecucion']}" if bench and bench.get("fecha_ejecucion") else None,
              delta_color="off")

    if not bench:
        st.info(SIN_DATOS)
    elif not comparable:
        st.warning(
            "Esta medición se hizo con una versión anterior del script: compara los **10 análisis** de Spark "
            "con **una sola agregación** de PostgreSQL, así que no son comparables. "
            "Ejecuta de nuevo `python spark/analitica_spark.py`."
        )

    with st.expander("Metodología de la medición", expanded=False):
        st.markdown(
            f"""
            1. **Qué se mide:** la misma agregación en ambos motores (`GROUP BY` zona y variable con `COUNT` y `AVG`).
               Cada una se ejecuta {bench.get("repeticiones", 3) if bench else 3} veces y se reporta la **mediana**.
            2. **PostgreSQL:** consulta con `JOIN` de 5 tablas sobre `mediciones_limpias`.
            3. **Spark:** lee el Parquet depurado desde HDFS (`/historico_smartcity/depurado/`) en cada repetición.
            4. **Cantidad de datos:** cada motor indica cuántas mediciones procesó. Spark trabaja con lo que se exportó
               a HDFS, que puede ser una parte de lo que hay en PostgreSQL (límites de `hadoop/exportar_e_ingestar_hdfs.py`).
            5. **Cómo interpretarlo:** con estos volúmenes y una sola máquina, el costo fijo de Spark (planificación y JVM)
               pesa más que el trabajo. La ventaja de Spark aparece con volúmenes que no caben en un solo servidor y con
               varios nodos; para comprobarlo hay que medir, no suponerlo.
            6. **Origen:** `data_lake/benchmark_resultados.json` (última medición) y `data_lake/benchmark_historial.jsonl`
               (todas las ejecuciones), generados por `spark/analitica_spark.py`.
            """
        )

    st.divider()

    tab1, tab2, tab3 = st.tabs([
        "Mediciones y Escalamiento",
        "Análisis Multicriterio (Radar Tecnológico)",
        "Demostración de Prueba en Caliente"
    ])

    with tab1:
        st.subheader("Tiempo de respuesta medido según volumen de datos")
        historial = _leer_historial()
        if historial.empty:
            st.info(SIN_DATOS)
        else:
            if len(historial) < 2:
                st.caption(
                    "Hay una sola medición. Para ver la curva de escalamiento, ejecuta el pipeline con distintos "
                    "volúmenes, por ejemplo `python ejecutar_todo.py --cantidad 100000` y luego con 895000."
                )
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=historial["pg_registros_medidos"], y=historial["pg_tiempo_agregacion_ms"],
                mode="lines+markers", name="PostgreSQL 15", line=dict(color="#1565C0", width=3)
            ))
            fig.add_trace(go.Scatter(
                x=historial["spark_registros_procesados"], y=historial["spark_agregacion_ms"],
                mode="lines+markers", name=f"Apache Spark 3.5 ({historial['spark_master'].iloc[-1]})",
                line=dict(color="#D84315", width=3, dash="dash")
            ))
            fig.update_layout(
                title="Misma agregación: tiempo (mediana, ms) vs mediciones procesadas",
                xaxis=dict(title="Mediciones procesadas por cada motor"),
                yaxis=dict(title="Tiempo de ejecución (ms)"),
                legend=dict(x=0.02, y=0.98)
            )
            st.plotly_chart(fig, use_container_width=True)
            st.caption("Origen: `data_lake/benchmark_historial.jsonl` — una fila por ejecución de `spark/analitica_spark.py`.")
            st.dataframe(
                historial[["fecha_ejecucion", "pg_registros_medidos", "pg_tiempo_agregacion_ms",
                           "spark_registros_procesados", "spark_agregacion_ms", "spark_master"]],
                use_container_width=True, hide_index=True
            )

    with tab2:
        st.subheader("Evaluación Multicriterio de Capacidades Arquitectónicas")
        st.caption("Valoración **cualitativa del equipo** (escala 1 a 10) a partir de las características de cada motor. No es una medición.")

        categories = ['Consultas OLTP / Puntuales', 'Analítica Masiva (OLAP)', 'Garantía ACID Estricta', 'Escalabilidad Horizontal', 'Tolerancia a Desconexión', 'Flexibilidad de Esquema']

        fig_radar = go.Figure()

        fig_radar.add_trace(go.Scatterpolar(
            r=[9.8, 5.2, 9.9, 4.5, 7.0, 4.0],
            theta=categories,
            fill='toself',
            name='PostgreSQL 15',
            line_color='#1565C0'
        ))
        fig_radar.add_trace(go.Scatterpolar(
            r=[3.5, 9.8, 4.0, 9.6, 9.0, 8.5],
            theta=categories,
            fill='toself',
            name='Apache Spark 3.5',
            line_color='#D84315'
        ))

        fig_radar.update_layout(
            polar=dict(radialaxis=dict(visible=True, range=[0, 10])),
            showlegend=True,
            title="Radar Comparativo de Capacidades (valoración del equipo, escala 1 a 10)"
        )
        st.plotly_chart(fig_radar, use_container_width=True)
        st.markdown(
            """
            **Justificación de cada eje del Análisis Multicriterio:**
            * **Consultas OLTP / Puntuales (PostgreSQL 9.8 vs Spark 3.5):** PostgreSQL responde en milisegundos gracias a índices B-Tree (`ix_lecturas_sensor_fecha`); Spark tiene sobrecosto de planificación distribuida.
            * **Analítica Masiva OLAP (Spark 9.8 vs PostgreSQL 5.2):** Spark puede repartir `GROUP BY`, `JOIN` y *Window Functions* entre varios nodos sobre archivos columnares Parquet; con un solo nodo y estos volúmenes, la medición de la pestaña anterior muestra que PostgreSQL sigue siendo más rápido.
            * **Garantía ACID Estricta (PostgreSQL 9.9 vs Spark 4.0):** PostgreSQL aplica llaves foráneas, `CHECK` constraints y transacciones atómicas en 3FN; Spark procesa DataFrames inmutables en lote.
            * **Escalabilidad Horizontal (Spark 9.6 vs PostgreSQL 4.5):** Spark añade nodos `spark-worker` leyendo de HDFS; PostgreSQL escala principalmente verticalmente.
            * **Flexibilidad de Esquema (Spark 8.5 vs PostgreSQL 4.0):** Spark ingiere JSONL semiestructurado de MongoDB y CSVs heterogéneos sin rigidez previa de DDL.
            """
        )

    with tab3:
        st.subheader("Ejecución Interactiva de Prueba de Latencia en Vivo")
        st.markdown("Ejecuta en vivo la agregación en PostgreSQL y consulta los resultados que dejó Spark:")

        col_bench1, col_bench2 = st.columns(2)
        with col_bench1:
            if st.button("Ejecutar Agregación Real en PostgreSQL"):
                t0 = time.time()
                df_q, pg_ok, _ = execute_postgres_query("""
                    SELECT u.nombre_zona, COUNT(*) AS mediciones, ROUND(AVG(m.valor)::numeric, 2) AS promedio
                    FROM mediciones_limpias m
                    JOIN lecturas_limpias l ON l.id_lectura = m.id_lectura
                    JOIN sensores s ON s.id_sensor = l.id_sensor
                    JOIN ubicaciones u ON u.id_ubicacion = s.id_ubicacion
                    GROUP BY u.nombre_zona
                    ORDER BY mediciones DESC;
                """)
                elapsed = round((time.time() - t0) * 1000, 2)
                if pg_ok and not df_q.empty:
                    total_med = int(df_q["mediciones"].sum())
                    st.success(f"PostgreSQL ejecutó JOIN de 4 tablas y agrupó {total_med:,} mediciones en {elapsed} ms ({len(df_q)} zonas).")
                    st.dataframe(df_q.head(5), use_container_width=True, hide_index=True)
                else:
                    st.info(f"PostgreSQL no disponible (latencia medida: {elapsed} ms).")

        with col_bench2:
            if st.button("Consultar Resultados de Spark (Parquet)"):
                parquet_dir = DATA_LAKE / "analitica_spark"
                parquets = sorted(parquet_dir.glob("*.parquet")) if parquet_dir.exists() else []
                if not parquets:
                    st.info("No hay resultados de Spark. Ejecuta `python spark/analitica_spark.py`.")
                else:
                    filas = sum(len(pd.read_parquet(pf)) for pf in parquets)
                    generado = time.strftime("%Y-%m-%d %H:%M", time.localtime(max(pf.stat().st_mtime for pf in parquets)))
                    st.success(f"{len(parquets)} archivos Parquet con {filas:,} filas de resultados, generados por Spark el {generado}.")
                    st.caption("Este botón lee archivos ya calculados (con pandas); no ejecuta Spark. "
                               "El tiempo de Spark está en la pestaña de mediciones.")
