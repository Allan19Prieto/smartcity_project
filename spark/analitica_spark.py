"""Analítica distribuida con Apache Spark (DataFrames, Spark SQL y Window Functions).

Calcula los 10 análisis obligatorios del Sprint 2 a partir de los datos en HDFS
(`/historico_smartcity/depurado/` y `/historico_smartcity/crudo/`), guarda los
resultados en `/historico_smartcity/analitica/` (HDFS) y exporta los 10 archivos
Apache Parquet a `data_lake/analitica_spark/` para el dashboard en Streamlit.

Al final mide la MISMA agregación en Spark y en PostgreSQL (conteo y promedio por zona
y variable), 3 veces cada una, y guarda la mediana en data_lake/benchmark_resultados.json.
Cada ejecución se agrega a data_lake/benchmark_historial.jsonl: al correr el pipeline con
distintos volúmenes, el dashboard arma la curva de escalamiento con mediciones reales.
"""

import json
import os
import statistics
import time
from pathlib import Path

from pyspark.sql import SparkSession, Window
from pyspark.sql import functions as F

ROOT = Path(__file__).resolve().parents[1]
HDFS_NN = os.getenv("HDFS_NAMENODE", "hdfs://namenode:9000")
SPARK_MASTER = os.getenv("SPARK_MASTER", "local[*]")
OUT_LOCAL = ROOT / "data_lake" / "analitica_spark"
REPETICIONES = 3
AGREGACION = "Conteo y promedio de mediciones por zona y variable (GROUP BY zona, variable)"


def mediana_ms(tarea, repeticiones: int = REPETICIONES) -> float:
    """Ejecuta la tarea varias veces y devuelve la mediana en milisegundos."""
    tiempos = []
    for _ in range(repeticiones):
        t0 = time.perf_counter()
        tarea()
        tiempos.append((time.perf_counter() - t0) * 1000)
    return round(statistics.median(tiempos), 2)


def crear_spark_session() -> SparkSession:
    try:
        return (
            SparkSession.builder
            .appName("SmartCity_Analitica_10")
            .master(SPARK_MASTER)
            .config("spark.sql.parquet.compression.codec", "snappy")
            .config("spark.sql.shuffle.partitions", "8")
            .getOrCreate()
        )
    except Exception:
        return (
            SparkSession.builder
            .appName("SmartCity_Analitica_10")
            .master("local[*]")
            .config("spark.sql.parquet.compression.codec", "snappy")
            .config("spark.sql.shuffle.partitions", "8")
            .getOrCreate()
        )


def guardar_resultado(df_spark, nombre: str) -> int:
    hdfs_out = f"{HDFS_NN}/historico_smartcity/analitica/{nombre}"
    df_spark.write.mode("overwrite").parquet(hdfs_out)
    OUT_LOCAL.mkdir(parents=True, exist_ok=True)
    pdf = df_spark.toPandas()
    pdf.to_parquet(OUT_LOCAL / f"{nombre}.parquet", engine="pyarrow", index=False)
    print(f"  -> {nombre}.parquet: {len(pdf)} filas guardadas (HDFS + local)", flush=True)
    return len(pdf)


def main() -> int:
    t_inicio = time.time()
    spark = crear_spark_session()
    spark.sparkContext.setLogLevel("WARN")

    depurado_path = f"{HDFS_NN}/historico_smartcity/depurado/lecturas_depuradas"
    df = spark.read.parquet(depurado_path).cache()
    total_filas = df.count()
    df.createOrReplaceTempView("lecturas_depuradas")
    print(f"Dataset depurado cargado en memoria Spark: {total_filas:,} registros.", flush=True)

    # Datasets complementarios en crudo HDFS
    df_trafico = (
        spark.read
        .option("header", "true")
        .option("sep", ";")
        .csv(f"{HDFS_NN}/historico_smartcity/crudo/trafico.csv")
    )
    for col_name in ("Percentage_of_Commercial_Vehicles", "Average_Traffic_Speed_kmh", "Population_Million"):
        df_trafico = df_trafico.withColumn(col_name, F.regexp_replace(F.col(col_name), ",", ".").cast("double"))
    for col_name in ("Average_Daily_Traffic_Counts", "Peak_Hourly_Traffic_Volume", "Number_of_Road_Accidents", "Air_Quality_Index"):
        df_trafico = df_trafico.withColumn(col_name, F.col(col_name).cast("double"))

    df_eventos = spark.read.json(f"{HDFS_NN}/historico_smartcity/crudo/eventos_historicos.jsonl")
    df_incidentes = spark.read.json(f"{HDFS_NN}/historico_smartcity/crudo/incidentes_historicos.jsonl")

    # 1. Ocupación promedio de parqueos por zona urbana (Spark SQL + pivote)
    q1 = spark.sql("""
        WITH pivote AS (
            SELECT
                nombre_zona AS zona,
                id_lectura,
                MAX(CASE WHEN codigo_variable = 'ocupacion' THEN valor END) AS ocupacion,
                MAX(CASE WHEN codigo_variable = 'capacidad' THEN valor END) AS capacidad
            FROM lecturas_depuradas
            WHERE clase_lectura = 'parking'
            GROUP BY nombre_zona, id_lectura
        )
        SELECT
            zona,
            ROUND(AVG(CASE WHEN capacidad > 0 THEN (ocupacion / capacidad) * 100 END), 1) AS ocupacion_promedio_pct,
            ROUND(AVG(ocupacion), 0) AS plazas_ocupadas,
            ROUND(AVG(capacidad), 0) AS capacidad_total
        FROM pivote
        WHERE ocupacion IS NOT NULL AND capacidad IS NOT NULL
        GROUP BY zona
        ORDER BY ocupacion_promedio_pct DESC
        LIMIT 10
    """)
    guardar_resultado(q1, "q1_ocupacion_zona")

    # 2. Horas pico y evolución de congestión vehicular (0 a 23h)
    q2 = spark.sql("""
        SELECT
            hora,
            ROUND(AVG(CASE WHEN codigo_variable = 'vehiculos' THEN valor END), 0) AS volumen_vehicular,
            ROUND(AVG(CASE WHEN codigo_variable = 'velocidad_media' THEN valor END), 1) AS velocidad_kmh
        FROM lecturas_depuradas
        WHERE clase_lectura = 'trafico'
        GROUP BY hora
        ORDER BY hora
    """)
    guardar_resultado(q2, "q2_congestion_hora")

    # 3. Ranking de rutas/zonas viales de mayor aforo (Window Function DENSE_RANK)
    w_ruta = Window.orderBy(F.desc("volumen_diario_estimado"))
    q3 = (
        df.filter(F.col("clase_lectura") == "trafico")
        .groupBy(F.col("nombre_zona").alias("ruta"))
        .agg(
            F.round(F.sum(F.when(F.col("codigo_variable") == "vehiculos", F.col("valor")).otherwise(0)), 0).alias("volumen_diario_estimado"),
            F.round(F.avg(F.when(F.col("codigo_variable") == "velocidad_media", F.col("valor"))), 1).alias("velocidad_media"),
        )
        .withColumn(
            "nivel_congestion",
            F.when(F.col("velocidad_media") < 25, "Severo")
            .when(F.col("velocidad_media") < 35, "Alto")
            .when(F.col("velocidad_media") < 45, "Medio-Alto")
            .otherwise("Moderado")
        )
        .withColumn("rank", F.dense_rank().over(w_ruta))
        .filter(F.col("rank") <= 10)
        .drop("rank")
    )
    guardar_resultado(q3, "q3_rutas_ranking")

    # 4. Detección de eventos críticos y anomalías
    total_evt = df_eventos.count() or 1
    q4 = (
        df_eventos.groupBy(F.col("tipo_evento"), F.col("severidad"))
        .agg(F.count("*").alias("ocurrencias"))
        .withColumn("porcentaje_del_total", F.round((F.col("ocurrencias") / F.lit(total_evt)) * 100, 1))
        .orderBy(F.desc("ocurrencias"))
    )
    guardar_resultado(q4, "q4_eventos_criticos")

    # 5. Correlación velocidad media vs calidad del aire (AQI) desde trafico.csv
    q5 = (
        df_trafico.groupBy(F.col("City").alias("ciudad"))
        .agg(
            F.round(F.avg("Average_Traffic_Speed_kmh"), 1).alias("velocidad_media_kmh"),
            F.round(F.avg("Air_Quality_Index"), 0).alias("aqi_promedio"),
            F.round(F.avg("Population_Million"), 2).alias("poblacion_millones"),
        )
        .orderBy(F.desc("aqi_promedio"))
        .limit(12)
    )
    guardar_resultado(q5, "q5_velocidad_aqi")

    # 6. Proporción de flota: vehículos comerciales vs particulares
    q6 = (
        df_trafico.groupBy(F.col("City").alias("ciudad"))
        .agg(F.round(F.avg("Percentage_of_Commercial_Vehicles"), 1).alias("comerciales_pct"))
        .withColumn("particulares_pct", F.round(F.lit(100.0) - F.col("comerciales_pct"), 1))
        .orderBy(F.desc("comerciales_pct"))
        .limit(10)
    )
    guardar_resultado(q6, "q6_vehiculos_tipo")

    # 7. Incidentes viales y criticidad por zona (enriqueciendo nombres de zona desde Spark depurado)
    df_zonas = df.select("id_ubicacion", "nombre_zona").distinct()
    q7 = (
        df_incidentes
        .withColumn("id_ubicacion", F.col("contexto.id_ubicacion").cast("long"))
        .join(df_zonas, on="id_ubicacion", how="left")
        .withColumn("zona", F.coalesce(F.col("nombre_zona"), F.concat(F.lit("Zona "), F.lpad(F.col("id_ubicacion").cast("string"), 2, "0"))))
        .groupBy("zona")
        .agg(F.count("*").alias("accidentes_anuales"))
        .withColumn("tasa_por_km", F.round(F.col("accidentes_anuales") / F.lit(10.0), 1))
        .withColumn(
            "criticidad",
            F.when(F.col("accidentes_anuales") >= 30, "Alta")
            .when(F.col("accidentes_anuales") >= 15, "Media")
            .otherwise("Baja")
        )
        .orderBy(F.desc("accidentes_anuales"))
        .limit(10)
    )
    guardar_resultado(q7, "q7_incidentes_zona")

    # 8. Capacidad de diseño vs ocupación máxima registrada por zona/parqueo
    q8 = spark.sql("""
        SELECT
            nombre_zona AS parqueo,
            ROUND(MAX(CASE WHEN codigo_variable = 'capacidad' THEN valor END), 0) AS capacidad,
            ROUND(MAX(CASE WHEN codigo_variable = 'ocupacion' THEN valor END), 0) AS max_ocupacion_registrada
        FROM lecturas_depuradas
        WHERE clase_lectura = 'parking'
        GROUP BY nombre_zona
        ORDER BY capacidad DESC
        LIMIT 10
    """).withColumn("sobrepasado", F.col("max_ocupacion_registrada") > F.col("capacidad"))
    guardar_resultado(q8, "q8_capacidad_max")

    # 9. Tendencia mensual de congestión y emisiones estimadas
    meses_map = F.create_map([
        F.lit(1), F.lit("Ene"), F.lit(2), F.lit("Feb"), F.lit(3), F.lit("Mar"),
        F.lit(4), F.lit("Abr"), F.lit(5), F.lit("May"), F.lit(6), F.lit("Jun"),
        F.lit(7), F.lit("Jul"), F.lit(8), F.lit("Ago"), F.lit(9), F.lit("Set"),
        F.lit(10), F.lit("Oct"), F.lit(11), F.lit("Nov"), F.lit(12), F.lit("Dic"),
    ])
    q9 = (
        df.filter(F.col("clase_lectura") == "trafico")
        .groupBy("mes")
        .agg(
            F.round(F.avg(F.when(F.col("codigo_variable") == "vehiculos", F.col("valor"))), 1).alias("indice_congestion"),
        )
        .withColumn("emisiones_co2_ton", F.round(F.col("indice_congestion") * F.lit(18.5), 0))
        .withColumn("mes_nombre", meses_map[F.col("mes")])
        .orderBy("mes")
        .select(F.col("mes_nombre").alias("mes"), "indice_congestion", "emisiones_co2_ton")
    )
    guardar_resultado(q9, "q9_tendencia_mensual")

    # 10. Disponibilidad y plazas libres estimadas por cuadrante
    q10 = spark.sql("""
        WITH ult AS (
            SELECT
                nombre_zona AS cuadrante,
                AVG(CASE WHEN codigo_variable = 'capacidad' THEN valor END) AS cap,
                AVG(CASE WHEN codigo_variable = 'ocupacion' THEN valor END) AS ocu
            FROM lecturas_depuradas
            WHERE clase_lectura = 'parking'
            GROUP BY nombre_zona
        )
        SELECT
            cuadrante,
            ROUND(GREATEST(cap - ocu, 0), 0) AS plazas_libres,
            CASE
                WHEN cap > 0 AND ((cap - ocu) / cap) >= 0.7 THEN 'Óptima (90%+)'
                WHEN cap > 0 AND ((cap - ocu) / cap) >= 0.4 THEN 'Alta (70%+)'
                WHEN cap > 0 AND ((cap - ocu) / cap) >= 0.2 THEN 'Media (45%)'
                ELSE 'Muy Baja (<20%)'
            END AS probabilidad_encontrar_parqueo
        FROM ult
        ORDER BY plazas_libres ASC
        LIMIT 10
    """)
    guardar_resultado(q10, "q10_plazas_libres")

    duracion_ms = round((time.time() - t_inicio) * 1000, 2)

    # Misma agregación en ambos motores. Spark relee el Parquet en cada repetición
    # (sin la caché de arriba), así que incluye la lectura desde HDFS.
    def agregacion_spark():
        (spark.read.parquet(depurado_path)
         .groupBy("nombre_zona", "codigo_variable")
         .agg(F.count("*").alias("mediciones"), F.avg("valor").alias("promedio"))
         .collect())

    print(f"Midiendo la misma agregación en Spark y PostgreSQL ({REPETICIONES} repeticiones)...", flush=True)
    spark_agg_ms = mediana_ms(agregacion_spark)

    pg_tiempo_ms = None
    pg_filas = None
    try:
        import psycopg2
        conn_pg = psycopg2.connect(
            host=os.getenv("PGHOST", "postgres"),
            port=int(os.getenv("PGPORT", "5432")),
            dbname=os.getenv("PGDATABASE", "smartcity_db"),
            user=os.getenv("PGUSER", "admin"),
            password=os.getenv("PGPASSWORD", "password123"),
            connect_timeout=5,
        )
        with conn_pg.cursor() as cur:
            def agregacion_postgres():
                cur.execute("""
                    SELECT u.nombre_zona, v.codigo_variable, COUNT(*), AVG(m.valor)
                    FROM mediciones_limpias m
                    JOIN lecturas_limpias l ON l.id_lectura = m.id_lectura
                    JOIN sensores s ON s.id_sensor = l.id_sensor
                    JOIN ubicaciones u ON u.id_ubicacion = s.id_ubicacion
                    JOIN variables_medicion v ON v.id_variable = m.id_variable
                    GROUP BY u.nombre_zona, v.codigo_variable;
                """)
                cur.fetchall()

            pg_tiempo_ms = mediana_ms(agregacion_postgres)
            cur.execute("SELECT COUNT(*) FROM mediciones_limpias;")
            pg_filas = int(cur.fetchone()[0])
        conn_pg.close()
    except Exception as exc:
        print(f"[Aviso] No se pudo medir benchmark en PostgreSQL: {exc}", flush=True)

    resumen_bench = {
        "fecha_ejecucion": time.strftime("%Y-%m-%d %H:%M:%S"),
        "spark_master": spark.sparkContext.master,
        "agregacion": AGREGACION,
        "repeticiones": REPETICIONES,
        "spark_agregacion_ms": spark_agg_ms,
        "spark_registros_procesados": total_filas,
        "pg_tiempo_agregacion_ms": pg_tiempo_ms,
        "pg_registros_medidos": pg_filas,
        # Tiempo de los 10 análisis completos: no es comparable con la agregación de PostgreSQL.
        "spark_tiempo_total_ms": duracion_ms,
    }
    data_lake = ROOT / "data_lake"
    (data_lake / "benchmark_resultados.json").write_text(json.dumps(resumen_bench, indent=2), encoding="utf-8")
    with (data_lake / "benchmark_historial.jsonl").open("a", encoding="utf-8") as historial:
        historial.write(json.dumps(resumen_bench) + "\n")
    print(f"Misma agregación -> Spark: {spark_agg_ms:,.0f} ms ({total_filas:,} mediciones) | "
          f"PostgreSQL: {pg_tiempo_ms if pg_tiempo_ms is not None else 'N/D'} ms ({pg_filas or 0:,} mediciones)", flush=True)
    print(f"Analítica Spark completada en {duracion_ms} ms sobre {total_filas:,} registros.", flush=True)
    spark.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
