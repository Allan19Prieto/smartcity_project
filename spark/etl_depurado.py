"""Pipeline ETL distribuido en Apache Spark: Capa Cruda (HDFS) -> Capa Depurada (Parquet).

Lee los archivos crudos en HDFS (`/historico_smartcity/crudo/`), valida y limpia
anomalías (valores nulos, negativos o calidades inválidas), normaliza fechas UTC
y escribe la capa depurada en formato Apache Parquet (`/historico_smartcity/depurado/`).

PostgreSQL y MongoDB guardan las mismas lecturas. Ambas exportaciones se unen y se
eliminan los duplicados con el identificador común (id_documento_mongo = _id), para
que cada medición se cuente una sola vez. La columna `hora` es la hora local de la ciudad.
"""

import os
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import DoubleType

ROOT = Path(__file__).resolve().parents[1]
HDFS_NN = os.getenv("HDFS_NAMENODE", "hdfs://namenode:9000")
SPARK_MASTER = os.getenv("SPARK_MASTER", "local[*]")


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
        for col_name in ("id_documento_mongo", "zona_horaria"):
            if col_name not in df_pg.columns:  # Exportaciones hechas con la versión anterior.
                df_pg = df_pg.withColumn(col_name, F.lit(None).cast("string"))
        df_pg_clean = (
            df_pg
            .withColumn("valor", F.col("valor").cast(DoubleType()))
            .withColumn("fecha_ts", F.to_timestamp("fecha_medicion"))
            .withColumn("fecha_local", F.from_utc_timestamp("fecha_ts", F.coalesce(F.col("zona_horaria"), F.lit("UTC"))))
            .filter(
                F.col("id_sensor").isNotNull()
                & F.col("fecha_ts").isNotNull()
                & F.col("valor").isNotNull()
                & (F.col("valor") >= 0)
                & F.col("calidad").isin("valida", "parcial")
            )
            .select(
                F.coalesce(F.col("id_documento_mongo").cast("string"), F.col("id_lectura").cast("string")).alias("id_lectura"),
                F.col("id_sensor").cast("long").alias("id_sensor"),
                F.col("codigo_sensor").cast("string").alias("codigo_sensor"),
                F.col("tipo_sensor").cast("string").alias("tipo_sensor"),
                F.col("id_ubicacion").cast("long").alias("id_ubicacion"),
                F.col("nombre_zona").cast("string").alias("nombre_zona"),
                F.col("fecha_ts").alias("fecha_medicion"),
                F.hour("fecha_local").alias("hora"),
                F.month("fecha_local").alias("mes"),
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
        # Enriquecer nombres reales de zona desde PostgreSQL si está disponible
        zonas_map = {}
        tz_map = {}
        try:
            import psycopg2
            conn_pg = psycopg2.connect(
                host=os.getenv("PGHOST", "postgres"),
                port=int(os.getenv("PGPORT", "5432")),
                dbname=os.getenv("PGDATABASE", "smartcity_db"),
                user=os.getenv("PGUSER", "admin"),
                password=os.getenv("PGPASSWORD", "password123"),
                connect_timeout=3,
            )
            with conn_pg.cursor() as cur:
                cur.execute("SELECT id_ubicacion, nombre_zona FROM ubicaciones;")
                zonas_map = {int(r[0]): str(r[1]) for r in cur.fetchall()}
                cur.execute("SELECT id_ciudad, zona_horaria FROM ciudades WHERE zona_horaria IS NOT NULL;")
                tz_map = {int(r[0]): str(r[1]) for r in cur.fetchall()}
            conn_pg.close()
        except Exception:
            pass

        if zonas_map:
            map_expr = F.create_map([item for k, v in zonas_map.items() for item in (F.lit(k), F.lit(v))])
            zona_col = F.coalesce(
                map_expr[F.col("contexto.id_ubicacion").cast("int")],
                F.concat(F.lit("Zona "), F.lpad(F.col("contexto.id_ubicacion").cast("string"), 2, "0")),
            )
        else:
            zona_col = F.concat(F.lit("Zona "), F.lpad(F.col("contexto.id_ubicacion").cast("string"), 2, "0"))

        if tz_map:
            tz_expr = F.create_map([item for k, v in tz_map.items() for item in (F.lit(k), F.lit(v))])
            tz_col = F.coalesce(tz_expr[F.col("contexto.id_ciudad").cast("int")], F.lit("UTC"))
        else:
            tz_col = F.lit("UTC")

        df_mg_clean = (
            df_mg
            .withColumn("med", F.explode("mediciones"))
            .withColumn("valor_num", F.col("med.valor").cast(DoubleType()))
            .withColumn("fecha_ts", F.to_timestamp("fecha_medicion"))
            .withColumn("fecha_local", F.from_utc_timestamp("fecha_ts", tz_col))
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
                zona_col.alias("nombre_zona"),
                F.col("fecha_ts").alias("fecha_medicion"),
                F.hour("fecha_local").alias("hora"),
                F.month("fecha_local").alias("mes"),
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
    total_con_duplicados = df_unificado.count()

    # Una medición = una lectura + una variable. Las dos copias tienen los mismos valores.
    df_unificado = df_unificado.dropDuplicates(["id_lectura", "codigo_variable"])
    total_registros = df_unificado.count()
    print(f"Duplicados entre PostgreSQL y MongoDB eliminados: {total_con_duplicados - total_registros:,}.", flush=True)
    print(f"Total unificado en capa depurada: {total_registros:,} mediciones únicas.", flush=True)

    df_unificado.write.mode("overwrite").parquet(salida_hdfs)
    print(f"Capa depurada escrita en HDFS: {salida_hdfs}", flush=True)

    spark.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
