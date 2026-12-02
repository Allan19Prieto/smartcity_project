"""Pipeline ETL distribuido en Apache Spark: Capa Cruda (HDFS) -> Capa Depurada (Parquet).

Lee los archivos crudos en HDFS (`/historico_smartcity/crudo/`), valida y limpia
anomalías (valores nulos, negativos o calidades inválidas), normaliza fechas UTC
y escribe la capa depurada en formato Apache Parquet (`/historico_smartcity/depurado/`).
"""

import os
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import DoubleType

ROOT = Path(__file__).resolve().parents[1]
HDFS_NN = os.getenv("HDFS_NAMENODE", "hdfs://namenode:9000")
SPARK_MASTER = os.getenv("SPARK_MASTER", "spark://spark-master:7077")


def crear_spark_session(app_name: str) -> SparkSession:
    try:
        return (
            SparkSession.builder
            .appName(app_name)
            .master(SPARK_MASTER)
            .config("spark.sql.parquet.compression.codec", "snappy")
            .config("spark.sql.shuffle.partitions", "8")
            .getOrCreate()
        )
    except Exception:
        return (
            SparkSession.builder
            .appName(app_name)
            .master("local[*]")
            .config("spark.sql.parquet.compression.codec", "snappy")
            .config("spark.sql.shuffle.partitions", "8")
            .getOrCreate()
        )


def main() -> int:
    spark = crear_spark_session("SmartCity_ETL_Depurado")
    spark.sparkContext.setLogLevel("WARN")

    crudo_pg = f"{HDFS_NN}/historico_smartcity/crudo/lecturas_historicas.csv"
    crudo_mg = f"{HDFS_NN}/historico_smartcity/crudo/lecturas_mongo.jsonl"
    salida_hdfs = f"{HDFS_NN}/historico_smartcity/depurado/lecturas_depuradas"

    frames = []

    try:
        df_pg = spark.read.option("header", "true").option("inferSchema", "true").csv(crudo_pg)
        df_pg_clean = (
            df_pg
            .withColumn("valor", F.col("valor").cast(DoubleType()))
            .withColumn("fecha_ts", F.to_timestamp("fecha_medicion"))
            .filter(
                F.col("id_sensor").isNotNull()
                & F.col("fecha_ts").isNotNull()
                & F.col("valor").isNotNull()
                & (F.col("valor") >= 0)
                & F.col("calidad").isin("valida", "parcial")
            )
            .select(
                F.col("id_lectura").cast("string").alias("id_lectura"),
                F.col("id_sensor").cast("long").alias("id_sensor"),
                F.col("codigo_sensor").cast("string").alias("codigo_sensor"),
                F.col("tipo_sensor").cast("string").alias("tipo_sensor"),
                F.col("id_ubicacion").cast("long").alias("id_ubicacion"),
                F.col("nombre_zona").cast("string").alias("nombre_zona"),
                F.col("fecha_ts").alias("fecha_medicion"),
                F.hour("fecha_ts").alias("hora"),
                F.month("fecha_ts").alias("mes"),
                F.col("clase_lectura").cast("string").alias("clase_lectura"),
                F.col("codigo_variable").cast("string").alias("codigo_variable"),
                F.col("valor").alias("valor"),
                F.col("unidad").cast("string").alias("unidad"),
                F.lit("postgresql_hdfs").alias("origen"),
            )
        )
        frames.append(df_pg_clean)
        print(f"Lecturas limpias desde CSV/PostgreSQL: {df_pg_clean.count():,}", flush=True)
    except Exception as exc:
        print(f"[Aviso] No se pudo leer {crudo_pg}: {exc}", flush=True)

    try:
        df_mg = spark.read.json(crudo_mg)
        df_mg_clean = (
            df_mg
            .withColumn("med", F.explode("mediciones"))
            .withColumn("valor_num", F.col("med.valor").cast(DoubleType()))
            .withColumn("fecha_ts", F.to_timestamp("fecha_medicion"))
            .filter(
                F.col("id_sensor").isNotNull()
                & F.col("fecha_ts").isNotNull()
                & F.col("valor_num").isNotNull()
                & (F.col("valor_num") >= 0)
                & F.col("calidad").isin("valida", "parcial")
            )
            .select(
                F.col("_id").cast("string").alias("id_lectura"),
                F.col("id_sensor").cast("long").alias("id_sensor"),
                F.concat(F.lit("S-"), F.lpad(F.col("id_sensor").cast("string"), 4, "0")).alias("codigo_sensor"),
                F.col("tipo").cast("string").alias("tipo_sensor"),
                F.col("contexto.id_ubicacion").cast("long").alias("id_ubicacion"),
                F.concat(F.lit("Zona "), F.lpad(F.col("contexto.id_ubicacion").cast("string"), 2, "0")).alias("nombre_zona"),
                F.col("fecha_ts").alias("fecha_medicion"),
                F.hour("fecha_ts").alias("hora"),
                F.month("fecha_ts").alias("mes"),
                F.col("tipo").cast("string").alias("clase_lectura"),
                F.col("med.codigo").cast("string").alias("codigo_variable"),
                F.col("valor_num").alias("valor"),
                F.col("med.unidad").cast("string").alias("unidad"),
                F.lit("mongodb_hdfs").alias("origen"),
            )
        )
        frames.append(df_mg_clean)
        print(f"Mediciones limpias desde MongoDB/HDFS: {df_mg_clean.count():,}", flush=True)
    except Exception as exc:
        print(f"[Aviso] No se pudo leer {crudo_mg}: {exc}", flush=True)

    if not frames:
        raise RuntimeError("No se encontraron fuentes crudas en HDFS. Ejecuta primero: python hadoop/exportar_e_ingestar_hdfs.py")

    df_unificado = frames[0]
    for f in frames[1:]:
        df_unificado = df_unificado.unionByName(f)

    total_registros = df_unificado.count()
    print(f"Total unificado en capa depurada: {total_registros:,} registros.", flush=True)

    df_unificado.write.mode("overwrite").parquet(salida_hdfs)
    print(f"Capa depurada escrita en HDFS: {salida_hdfs}", flush=True)

    spark.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
