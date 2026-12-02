# Apache Spark — Pipeline ETL y Analítica Distribuida

Este directorio contiene los jobs de **Apache Spark (PySpark 3.5)** que procesan los datos históricos almacenados en **Hadoop HDFS** y generan los archivos **Apache Parquet** consumidos por el dashboard de Streamlit.

## Ejecución del pipeline completo (Sprint 2)

Desde el contenedor `app` (Dev Container):

```bash
# 1. Subir datos crudos de PostgreSQL, MongoDB y CSVs a HDFS
python hadoop/exportar_e_ingestar_hdfs.py

# 2. ETL distribuido: HDFS /crudo/ -> limpieza -> HDFS /depurado/ (Parquet)
python spark/etl_depurado.py

# 3. Analítica Spark: 10 consultas obligatorias -> HDFS /analitica/ y data_lake/analitica_spark/
python spark/analitica_spark.py
```

Los scripts intentan conectarse automáticamente al clúster `spark://spark-master:7077` (con `spark-worker` activo en `docker-compose.yml`) y utilizan `local[*]` como respaldo si el clúster maestro no estuviera levantado.
