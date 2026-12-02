"""Módulo de Exploración y Linaje en Hadoop HDFS (Data Lake Distribuido)."""

import streamlit as st
from services.db_service import get_hdfs_files, check_hdfs_connection, get_storage_volume_summary, get_hdfs_replication

def render():
    st.header("Data Lake Distribuido (Hadoop HDFS)")
    st.markdown(
        """
        **Hadoop Distributed File System (HDFS)** constituye el repositorio distribuido 
        diseñado para la persistencia del histórico en crudo y la conservación de los conjuntos 
        de datos depurados resultantes de los pipelines de Apache Spark.
        """
    )

    df_hdfs, is_live = get_hdfs_files()

    if is_live:
        st.success("Conexión activa: Servicio WebHDFS operativo (NameNode en puerto 9870).")
    else:
        st.info("Modo de contingencia: Estructura del Data Lake en modo de referencia.")

    tab1, tab2 = st.tabs(["Estructura de Directorios HDFS", "Linaje y Trazabilidad de Datos"])

    with tab1:
        st.subheader("Directorio `/historico_smartcity/`")
        
        capa = st.selectbox("Filtrar por Capa de Persistencia:", ["Todas las Capas", "Capa Cruda (/crudo/)", "Capa Depurada Parquet (/depurado/)", "Capa Analítica (/analitica/)"])

        filtered_df = df_hdfs.copy()
        if "Cruda" in capa:
            filtered_df = filtered_df[filtered_df["path"].str.contains("/crudo/")]
        elif "Depurada" in capa:
            filtered_df = filtered_df[filtered_df["path"].str.contains("/depurado/")]
        elif "Analítica" in capa:
            filtered_df = filtered_df[filtered_df["path"].str.contains("/analitica/")]

        st.dataframe(filtered_df, use_container_width=True, hide_index=True)

        st.markdown("#### Parámetros de Operación del Clúster")
        df_vol, _ = get_storage_volume_summary()
        hdfs_row = df_vol[df_vol["Motor"] == "Hadoop HDFS"]
        hdfs_mb = float(hdfs_row.iloc[0]["MB"]) if not hdfs_row.empty else 0.0
        hdfs_det = str(hdfs_row.iloc[0]["Detalle"]) if not hdfs_row.empty else "Data Lake HDFS"
        c1, c2, c3 = st.columns(3)
        datanodes = get_hdfs_replication() if is_live else None
        configurada = int(df_hdfs["replication"].max()) if is_live and not df_hdfs.empty else None
        if datanodes is not None and configurada:
            reales = min(configurada, datanodes)
            c1.metric("Copias reales por bloque", f"{reales}x",
                      f"Configurada {configurada}x · {datanodes} datanode(s) activo(s)", delta_color="off",
                      help="HDFS no puede guardar más copias que datanodes. Con un solo datanode no hay tolerancia a la caída de un nodo.")
        else:
            c1.metric("Copias reales por bloque", "N/D", "HDFS sin conexión", delta_color="off")
        c2.metric("Formato de Almacenamiento", "Apache Parquet", "Compresión columnar Snappy")
        c3.metric("Volumen Real en HDFS", f"{hdfs_mb:,.2f} MB", hdfs_det)

    with tab2:
        st.subheader("Ciclo de Vida y Trazabilidad del Dato")
        st.markdown(
            """
            El ciclo de procesamiento del Data Lake se estructura en las siguientes fases formales:
            
            1. **Preservación Inmutable (Capa Cruda):** Los archivos CSV de sensores de estacionamiento (Birmingham) y tráfico multi-ciudad se ingieren en `/historico_smartcity/crudo/` sin modificaciones para garantizar la reproducibilidad y auditoría histórica.
            2. **Limpieza Distribuida (Spark):** Trabajos en Apache Spark leen la capa cruda, descartan registros que incumplan restricciones de integridad (ej. valores de ocupación que superen la capacidad nominal) y corrigen inconsistencias de formato temporal.
            3. **Persistencia Columnar (Capa Depurada):** Se generan particiones en formato Apache Parquet bajo `/historico_smartcity/depurado/part-*.parquet`, optimizadas para operaciones de escaneo y agregación.
            4. **Agregación Analítica:** Los resultados consolidados se persisten en `/historico_smartcity/analitica/` y son consumidos por esta interfaz centralizada.
            """
        )

        st.code("""# Comandos de auditoría para el NameNode de HDFS
docker exec -it smartcity-sprint1-namenode-1 hdfs dfs -ls /historico_smartcity/
docker exec -it smartcity-sprint1-namenode-1 hdfs dfs -df -h""", language="bash")
