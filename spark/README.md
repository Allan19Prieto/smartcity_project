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

Por defecto los scripts usan `local[*]`: Spark corre dentro del contenedor `app` y **no usa** el `spark-worker`. Para usar el clúster, definir la variable `SPARK_MASTER=spark://spark-master:7077` al ejecutarlos (no verificado en este entorno). El modo usado queda registrado en `data_lake/benchmark_resultados.json`.

`spark/etl_depurado.py` une las exportaciones de PostgreSQL y MongoDB y elimina los duplicados por `id_documento_mongo`, porque ambas contienen las mismas lecturas. La columna `hora` es la hora local de la ciudad.
