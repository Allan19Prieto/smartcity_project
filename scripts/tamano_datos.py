"""Medidor de tamaño y volumen de datos en PostgreSQL, MongoDB, Hadoop HDFS y disco local.

Permite verificar fácilmente los requisitos de tamaño de dataset de la especificación:
  - Mínimo: 100 MB (Aceptable)
  - Recomendado: 500 MB - 1 GB (Bueno)
  - Avanzado: 1 GB - 5 GB (Excelente)
  - Muy Avanzado: > 5 GB (Sobresaliente)

Uso:
    python scripts/tamano_datos.py
"""

import os
from pathlib import Path

import psycopg2
import requests
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[1]
HDFS_URL = os.getenv("HDFS_URL", "http://namenode:9870/webhdfs/v1").rstrip("/")


def clasificar_nivel(total_mb: float) -> str:
    if total_mb >= 5 * 1024:
        return "Muy Avanzado (> 5 GB) - Sobresaliente"
    if total_mb >= 1024:
        return "Avanzado (1 - 5 GB) - Excelente"
    if total_mb >= 500:
        return "Recomendado (500 MB - 1 GB) - Bueno"
    if total_mb >= 100:
        return "Mínimo (100 MB+) - Aceptable"
    return "Por debajo del mínimo (< 100 MB)"


def medir_postgres() -> dict:
    try:
        conn = psycopg2.connect(
            host=os.getenv("PGHOST", "postgres"),
            port=int(os.getenv("PGPORT", "5432")),
            dbname=os.getenv("PGDATABASE", "smartcity_db"),
            user=os.getenv("PGUSER", "admin"),
            password=os.getenv("PGPASSWORD", "password123"),
            connect_timeout=3,
        )
        with conn.cursor() as cur:
            cur.execute("SELECT pg_database_size(current_database());")
            bytes_db = cur.fetchone()[0] or 0
            cur.execute("SELECT COUNT(*) FROM lecturas_limpias;")
            lecturas = cur.fetchone()[0] or 0
            cur.execute("SELECT COUNT(*) FROM mediciones_limpias;")
            mediciones = cur.fetchone()[0] or 0
        conn.close()
        return {
            "motor": "PostgreSQL",
            "estado": "ONLINE",
            "bytes": bytes_db,
            "registros": lecturas + mediciones,
            "detalle": f"{lecturas:,} lecturas | {mediciones:,} mediciones",
        }
    except Exception as exc:
        return {"motor": "PostgreSQL", "estado": f"OFFLINE ({exc.__class__.__name__})", "bytes": 0, "registros": 0, "detalle": "-"}


def medir_mongodb() -> dict:
    try:
        uri = os.getenv("MONGODB_URI", "mongodb://admin:password123@mongodb:27017/?authSource=admin")
        client = MongoClient(uri, serverSelectionTimeoutMS=2000)
        db = client[os.getenv("MONGO_DATABASE", "smartcity_db")]
        stats = db.command("dbStats")
        total_bytes = int(stats.get("dataSize", 0)) + int(stats.get("indexSize", 0))
        docs = sum(db[c].estimated_document_count() for c in ("lecturas", "eventos", "alertas", "incidentes") if c in db.list_collection_names())
        client.close()
        return {
            "motor": "MongoDB",
            "estado": "ONLINE",
            "bytes": total_bytes,
            "registros": docs,
            "detalle": f"data={stats.get('dataSize', 0)/(1024**2):.1f} MB, idx={stats.get('indexSize', 0)/(1024**2):.1f} MB",
        }
    except Exception as exc:
        return {"motor": "MongoDB", "estado": f"OFFLINE ({exc.__class__.__name__})", "bytes": 0, "registros": 0, "detalle": "-"}


def medir_hdfs() -> dict:
    try:
        r = requests.get(f"{HDFS_URL}/historico_smartcity?op=GETCONTENTSUMMARY", timeout=3)
        if r.status_code == 200:
            summary = r.json().get("ContentSummary", {})
            length = int(summary.get("length", 0))
            files = int(summary.get("fileCount", 0))
            return {
                "motor": "Hadoop HDFS",
                "estado": "ONLINE",
                "bytes": length,
                "registros": files,
                "detalle": f"{files} archivos en /historico_smartcity (spaceConsumed={summary.get('spaceConsumed', 0)/(1024**2):.1f} MB)",
            }
        return {"motor": "Hadoop HDFS", "estado": f"HTTP {r.status_code}", "bytes": 0, "registros": 0, "detalle": "-"}
    except Exception as exc:
        return {"motor": "Hadoop HDFS", "estado": f"OFFLINE ({exc.__class__.__name__})", "bytes": 0, "registros": 0, "detalle": "-"}


def medir_disco_local() -> dict:
    total_bytes = 0
    total_files = 0
    for folder in (ROOT / "dataset", ROOT / "data_lake"):
        if folder.exists():
            for p in folder.rglob("*"):
                if p.is_file():
                    total_bytes += p.stat().st_size
                    total_files += 1
    return {
        "motor": "Local (dataset + data_lake)",
        "estado": "DISPONIBLE",
        "bytes": total_bytes,
        "registros": total_files,
        "detalle": f"{total_files} archivos locales",
    }


def obtener_resumen() -> list[dict]:
    return [medir_postgres(), medir_mongodb(), medir_hdfs(), medir_disco_local()]


def main() -> int:
    filas = obtener_resumen()
    total_bytes = sum(f["bytes"] for f in filas)
    total_mb = total_bytes / (1024 ** 2)
    total_gb = total_bytes / (1024 ** 3)

    print("=" * 88)
    print("SMARTCITY ANALYTICS - REPORTE DE TAMANO Y VOLUMEN DE DATOS")
    print("=" * 88)
    print(f"{'Motor / Origen':<28} {'Estado':<18} {'MB':>10} {'GB':>10}  {'Detalle'}")
    print("-" * 88)
    for f in filas:
        mb = f["bytes"] / (1024 ** 2)
        gb = f["bytes"] / (1024 ** 3)
        print(f"{f['motor']:<28} {f['estado']:<18} {mb:>10.2f} {gb:>10.4f}  {f['detalle']}")
    print("-" * 88)
    print(f"{'TOTAL COMBINADO':<28} {'':<18} {total_mb:>10.2f} {total_gb:>10.4f}")
    print(f"Nivel según rúbrica (pág. 7): {clasificar_nivel(total_mb)}")
    print("=" * 88)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
