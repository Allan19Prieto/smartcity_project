"""Exporta datos históricos desde PostgreSQL, MongoDB y CSVs locales hacia Hadoop HDFS vía WebHDFS.

Uso:
    python hadoop/exportar_e_ingestar_hdfs.py [--limite-pg 100000] [--limite-mongo 50000]
"""

import argparse
import csv
import io
import json
import os
from pathlib import Path

import psycopg2
import requests
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[1]
WEBHDFS_URL = os.getenv("HDFS_URL", "http://namenode:9870/webhdfs/v1").rstrip("/")
HDFS_BASE = "/historico_smartcity/crudo"


def webhdfs_mkdirs(hdfs_path: str) -> None:
    url = f"{WEBHDFS_URL}{hdfs_path}?op=MKDIRS&permission=755"
    resp = requests.put(url, timeout=15)
    resp.raise_for_status()


def webhdfs_put_bytes(hdfs_path: str, data: bytes) -> None:
    init_url = f"{WEBHDFS_URL}{hdfs_path}?op=CREATE&overwrite=true&noredirect=true"
    init_resp = requests.put(init_url, timeout=15)
    init_resp.raise_for_status()
    upload_url = init_resp.json()["Location"]
    put_resp = requests.put(upload_url, data=data, headers={"Content-Type": "application/octet-stream"}, timeout=120)
    put_resp.raise_for_status()


def webhdfs_list(hdfs_path: str) -> list:
    url = f"{WEBHDFS_URL}{hdfs_path}?op=LISTSTATUS"
    resp = requests.get(url, timeout=15)
    resp.raise_for_status()
    return resp.json().get("FileStatuses", {}).get("FileStatus", [])


def exportar_postgres_a_csv(limite: int) -> bytes:
    conn = psycopg2.connect(
        host=os.getenv("PGHOST", "postgres"),
        port=int(os.getenv("PGPORT", "5432")),
        dbname=os.getenv("PGDATABASE", "smartcity_db"),
        user=os.getenv("PGUSER", "admin"),
        password=os.getenv("PGPASSWORD", "password123"),
        connect_timeout=10,
    )
    sql = """
        SELECT
            l.id_lectura,
            s.id_sensor,
            s.codigo_sensor,
            t.nombre_tipo AS tipo_sensor,
            u.id_ubicacion,
            u.nombre_zona,
            l.fecha_medicion,
            l.clase_lectura,
            l.calidad,
            v.codigo_variable,
            m.valor,
            v.unidad,
            l.id_documento_mongo,
            c.zona_horaria
        FROM lecturas_limpias l
        JOIN sensores s ON s.id_sensor = l.id_sensor
        JOIN tipos_sensor t ON t.id_tipo_sensor = s.id_tipo_sensor
        JOIN ubicaciones u ON u.id_ubicacion = s.id_ubicacion
        JOIN ciudades c ON c.id_ciudad = u.id_ciudad
        JOIN mediciones_limpias m ON m.id_lectura = l.id_lectura
        JOIN variables_medicion v ON v.id_variable = m.id_variable
        ORDER BY l.id_lectura
        LIMIT %s
    """
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "id_lectura", "id_sensor", "codigo_sensor", "tipo_sensor",
        "id_ubicacion", "nombre_zona", "fecha_medicion", "clase_lectura",
        "calidad", "codigo_variable", "valor", "unidad",
        # Columnas al final: el mapper de MapReduce lee las primeras 12 por posición.
        "id_documento_mongo", "zona_horaria"
    ])
    try:
        with conn.cursor(name="export_hdfs_cursor") as cur:
            cur.itersize = 10000
            cur.execute(sql, (limite,))
            for row in cur:
                writer.writerow(row)
    finally:
        conn.close()
    return buf.getvalue().encode("utf-8")


def exportar_mongo_coleccion_jsonl(coleccion: str, proyeccion: dict, limite: int) -> bytes:
    uri = os.getenv("MONGODB_URI", "mongodb://admin:password123@mongodb:27017/?authSource=admin")
    client = MongoClient(uri, serverSelectionTimeoutMS=5000)
    db = client[os.getenv("MONGO_DATABASE", "smartcity_db")]
    lines = []
    try:
        cursor = db[coleccion].find({}, proyeccion).limit(limite)
        for doc in cursor:
            doc["_id"] = str(doc["_id"])
            for k, v in list(doc.items()):
                if hasattr(v, "isoformat"):
                    doc[k] = v.isoformat()
            lines.append(json.dumps(doc, default=str, ensure_ascii=False))
    finally:
        client.close()
    return ("\n".join(lines) + ("\n" if lines else "")).encode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingesta histórica de SmartCity hacia Hadoop HDFS")
    parser.add_argument("--limite-pg", type=int, default=300000, help="Máximo de mediciones a exportar de PostgreSQL")
    parser.add_argument("--limite-mongo", type=int, default=50000, help="Máximo de eventos/incidentes a exportar de MongoDB")
    parser.add_argument("--limite-lecturas-mongo", type=int, default=500000, help="Máximo de lecturas IoT a exportar de MongoDB")
    args = parser.parse_args()

    print(f"Creando estructura en HDFS ({HDFS_BASE})...", flush=True)
    for subdir in ("/historico_smartcity", "/historico_smartcity/crudo",
                   "/historico_smartcity/depurado", "/historico_smartcity/analitica"):
        webhdfs_mkdirs(subdir)

    for fname in ("parking.csv", "trafico.csv"):
        fpath = ROOT / "dataset" / fname
        if fpath.exists():
            print(f"Subiendo dataset/{fname} -> {HDFS_BASE}/{fname}...", flush=True)
            webhdfs_put_bytes(f"{HDFS_BASE}/{fname}", fpath.read_bytes())

    try:
        print(f"Exportando hasta {args.limite_pg} mediciones desde PostgreSQL...", flush=True)
        pg_bytes = exportar_postgres_a_csv(args.limite_pg)
        webhdfs_put_bytes(f"{HDFS_BASE}/lecturas_historicas.csv", pg_bytes)
        print(f"  -> Subido lecturas_historicas.csv ({len(pg_bytes):,} bytes)", flush=True)
    except Exception as exc:
        print(f"  [Aviso] No se pudo exportar desde PostgreSQL: {exc}", flush=True)

    mongo_exports = [
        ("lecturas", {"_id": 1, "id_sensor": 1, "tipo": 1, "fecha_medicion": 1, "calidad": 1, "contexto": 1, "mediciones": 1}, args.limite_lecturas_mongo, "lecturas_mongo.jsonl"),
        ("eventos", {"_id": 1, "id_sensor": 1, "tipo_evento": 1, "severidad": 1, "fecha_evento": 1, "contexto.id_ubicacion": 1}, args.limite_mongo, "eventos_historicos.jsonl"),
        ("incidentes", {"_id": 1, "categoria": 1, "estado": 1, "fecha_inicio": 1, "contexto.id_ubicacion": 1}, args.limite_mongo, "incidentes_historicos.jsonl"),
    ]
    for col_name, proj, lim, out_name in mongo_exports:
        try:
            print(f"Exportando hasta {lim} docs de MongoDB.{col_name}...", flush=True)
            mg_bytes = exportar_mongo_coleccion_jsonl(col_name, proj, lim)
            if mg_bytes:
                webhdfs_put_bytes(f"{HDFS_BASE}/{out_name}", mg_bytes)
                print(f"  -> Subido {out_name} ({len(mg_bytes):,} bytes)", flush=True)
        except Exception as exc:
            print(f"  [Aviso] No se pudo exportar MongoDB.{col_name}: {exc}", flush=True)

    print("\nContenido actual en HDFS /historico_smartcity/crudo:", flush=True)
    for item in webhdfs_list(HDFS_BASE):
        print(f"  - {item['pathSuffix']} ({item['length']:,} bytes, rep={item['replication']})", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
