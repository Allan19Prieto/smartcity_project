"""Script maestro de ejecución integral (End-to-End) para SmartCity Analytics.

Ejecuta desde cero todo el flujo del proyecto en orden:
  1. poblacion_inicial.py              -> Esquema PostgreSQL (3FN), datos semilla y setup MongoDB
  2. carga_csv.py                      -> Carga de datasets reales (parking.csv y trafico.csv)
  3. carga_sintetica.py                -> Generación masiva sincronizada (PostgreSQL + MongoDB)
  4. hadoop/exportar_e_ingestar_hdfs.py -> Ingesta histórica hacia HDFS (/historico_smartcity/crudo)
  5. spark/etl_depurado.py             -> Limpieza distribuida en Spark -> HDFS (/depurado)
  6. spark/analitica_spark.py          -> 10 análisis Spark + Parquet + Benchmark real
  7. scripts/tamano_datos.py           -> Reporte de volumen en MB y GB por motor

Uso (dentro del contenedor app):
    python ejecutar_todo.py [--cantidad N] [--omitir-csv]

Sin --cantidad se usa la cantidad predeterminada de carga_sintetica.py (unos 700 MB en MongoDB).
"""

import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def correr_paso(titulo: str, cmd: list[str]) -> None:
    print("\n" + "=" * 76, flush=True)
    print(f"▶ {titulo}", flush=True)
    print(f"  Comando: {' '.join(cmd)}", flush=True)
    print("=" * 76, flush=True)
    t0 = time.time()
    res = subprocess.run(cmd, cwd=str(ROOT))
    if res.returncode != 0:
        raise RuntimeError(f"Falló el paso '{titulo}' (código de salida {res.returncode}).")
    print(f"✔ Completado en {time.time() - t0:.1f} s.", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Ejecución integral de SmartCity Analytics (Sprint 1 + Sprint 2)")
    parser.add_argument("--cantidad", type=int, default=None,
                        help="Total de lecturas sintéticas (predeterminado: el de carga_sintetica.py)")
    parser.add_argument("--omitir-csv", action="store_true", help="Omite carga_csv.py si ya se cargaron los CSV")
    args = parser.parse_args()

    py = sys.executable
    pasos = [
        ("1/7 Creación de esquema y población inicial (PostgreSQL + MongoDB)", [py, "poblacion_inicial.py"]),
    ]
    if not args.omitir_csv:
        pasos.append(("2/7 Carga de datasets reales (parking.csv y trafico.csv)", [py, "carga_csv.py"]))
    pasos.extend([
        ("3/7 Generación sintética sincronizada",
         [py, "carga_sintetica.py"] + (["--cantidad", str(args.cantidad)] if args.cantidad else [])),
        ("4/7 Exportación e ingesta histórica a Hadoop HDFS", [py, "hadoop/exportar_e_ingestar_hdfs.py"]),
        ("5/7 Pipeline PySpark ETL (HDFS crudo -> depurado Parquet)", [py, "spark/etl_depurado.py"]),
        ("6/7 Analítica PySpark (10 consultas + Parquet + Benchmark)", [py, "spark/analitica_spark.py"]),
        ("7/7 Medición de tamaño y volumen de datos (MB / GB)", [py, "scripts/tamano_datos.py"]),
    ])

    t_global = time.time()
    for titulo, cmd in pasos:
        correr_paso(titulo, cmd)

    print("\n" + "=" * 76, flush=True)
    print(f"🎉 PIPELINE COMPLETO FINALIZADO EN {time.time() - t_global:.1f} s.", flush=True)
    print("   Abre el dashboard en: http://localhost:8501", flush=True)
    print("=" * 76, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
