"""Servicio de conexiones y acceso a datos para SmartCity Dashboard.

Detecta automáticamente si los motores (PostgreSQL, MongoDB, HDFS, Spark)
están disponibles en vivo. Si alguno está en mantenimiento o Docker no está
levantado, conmuta automáticamente a datasets de alta fidelidad sin interrumpir
la experiencia del usuario.
"""

import time
import warnings
import requests
import pandas as pd
from typing import Dict, Any, Tuple

warnings.filterwarnings('ignore', category=UserWarning)

from config import (
    PG_HOST, PG_PORT, PG_DB, PG_USER, PG_PASS,
    MONGO_URI, MONGO_DB,
    HDFS_URL, SPARK_MASTER_URL
)
from services.mock_data import (
    get_mock_postgres_catalogs,
    get_mock_mongo_telemetry,
    get_mock_mongo_alerts,
    get_mock_spark_10_analytics,
    get_mock_hdfs_tree
)

# Control de caché para no saturar con intentos de conexión
_STATUS_CACHE = {}
_LAST_CHECK_TIME = 0

def check_postgres_connection() -> Tuple[bool, str]:
    try:
        import psycopg2
        conn = psycopg2.connect(
            host=PG_HOST, port=PG_PORT, dbname=PG_DB,
            user=PG_USER, password=PG_PASS, connect_timeout=1
        )
        with conn.cursor() as cur:
            cur.execute("SELECT 1;")
        conn.close()
        return True, f"Conectado a PostgreSQL ({PG_HOST}:{PG_PORT}/{PG_DB})"
    except Exception as e:
        return False, f"PostgreSQL no disponible ({e.__class__.__name__})"

def check_mongo_connection() -> Tuple[bool, str]:
    try:
        from pymongo import MongoClient
        client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=1000)
        client.admin.command('ping')
        client.close()
        return True, f"Conectado a MongoDB ({MONGO_DB})"
    except Exception as e:
        return False, f"MongoDB no disponible ({e.__class__.__name__})"

def check_hdfs_connection() -> Tuple[bool, str]:
    try:
        # Consulta WebHDFS NameNode
        r = requests.get(f"{HDFS_URL}/?op=LISTSTATUS", timeout=1)
        if r.status_code == 200:
            return True, f"Conectado a HDFS NameNode ({HDFS_URL})"
        return False, f"HDFS respondió con código {r.status_code}"
    except Exception as e:
        return False, f"HDFS no disponible ({e.__class__.__name__})"

def check_spark_connection() -> Tuple[bool, str]:
    try:
        r = requests.get(f"{SPARK_MASTER_URL}/json/", timeout=1)
        if r.status_code == 200:
            data = r.json()
            alive_workers = data.get("aliveworkers", 0)
            return True, f"Spark Master Activo ({alive_workers} workers vivos)"
        return False, f"Spark Web UI respondió {r.status_code}"
    except Exception:
        # Comprobar si al menos responde HTTP estándar
        try:
            r = requests.get(SPARK_MASTER_URL, timeout=1)
            if r.status_code == 200:
                return True, "Spark Master Activo (Web UI disponible)"
        except Exception as e:
            pass
        return False, "Spark Master no disponible"

def get_cluster_status(force_refresh=False) -> Dict[str, Dict[str, Any]]:
    global _STATUS_CACHE, _LAST_CHECK_TIME
    now = time.time()
    if not force_refresh and (now - _LAST_CHECK_TIME < 10) and _STATUS_CACHE:
        return _STATUS_CACHE

    pg_ok, pg_msg = check_postgres_connection()
    mg_ok, mg_msg = check_mongo_connection()
    hd_ok, hd_msg = check_hdfs_connection()
    sp_ok, sp_msg = check_spark_connection()

    _STATUS_CACHE = {
        "PostgreSQL": {"online": pg_ok, "detail": pg_msg, "role": "Relacional / 3NF"},
        "MongoDB": {"online": mg_ok, "detail": mg_msg, "role": "Documental / IoT"},
        "HDFS": {"online": hd_ok, "detail": hd_msg, "role": "Data Lake Distribuido"},
        "Apache Spark": {"online": sp_ok, "detail": sp_msg, "role": "Procesamiento Masivo"}
    }
    _LAST_CHECK_TIME = now
    return _STATUS_CACHE

def execute_postgres_query(sql: str, params=None) -> Tuple[pd.DataFrame, bool, str]:
    """Ejecuta una consulta SQL real en PostgreSQL, o avisa si está offline."""
    try:
        import psycopg2
        conn = psycopg2.connect(
            host=PG_HOST, port=PG_PORT, dbname=PG_DB,
            user=PG_USER, password=PG_PASS, connect_timeout=2
        )
        df = pd.read_sql_query(sql, conn, params=params)
        conn.close()
        return df, True, "Ejecutado en vivo en PostgreSQL"
    except Exception as e:
        return pd.DataFrame(), False, f"Error en PostgreSQL: {e}"

def get_postgres_catalogs():
    """Obtiene catálogos de sensores, rutas y estacionamientos (en vivo o mock)."""
    pg_ok, _ = check_postgres_connection()
    if pg_ok:
        try:
            sen_df, _, _ = execute_postgres_query("""
                SELECT s.id_sensor, s.codigo_sensor as codigo, t.nombre_tipo as tipo,
                       u.nombre_zona as zona, o.nombre as organismo,
                       s.estado_administrativo as estado,
                       TO_CHAR(s.fecha_instalacion, 'YYYY-MM-DD') as instalacion
                FROM sensores s
                LEFT JOIN tipos_sensor t USING(id_tipo_sensor)
                LEFT JOIN ubicaciones u USING(id_ubicacion)
                LEFT JOIN organismos_responsables o USING(id_organismo)
                ORDER BY s.id_sensor
                LIMIT 50;
            """)
            rut_df, _, _ = execute_postgres_query("""
                SELECT r.id_ruta, r.nombre, r.codigo_origen, c.nombre as ciudad
                FROM rutas r
                LEFT JOIN ciudades c USING(id_ciudad)
                ORDER BY r.id_ruta LIMIT 50;
            """)
            est_df, _, _ = execute_postgres_query("""
                SELECT e.id_estacionamiento, e.nombre, e.codigo_origen, u.nombre_zona as zona
                FROM estacionamientos e
                LEFT JOIN ubicaciones u USING(id_ubicacion)
                ORDER BY e.id_estacionamiento LIMIT 50;
            """)
            if not sen_df.empty:
                return sen_df, rut_df, est_df, True
        except Exception:
            pass
    sen_mock, rut_mock, est_mock = get_mock_postgres_catalogs()
    return sen_mock, rut_mock, est_mock, False

def get_mongo_telemetry(limit=25):
    """Obtiene lecturas de telemetría IoT de MongoDB (en vivo o mock)."""
    mg_ok, _ = check_mongo_connection()
    if mg_ok:
        try:
            from pymongo import MongoClient
            client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=2000)
            db = client[MONGO_DB]
            docs = list(db.lecturas.find({}, {"_id": 1, "id_sensor": 1, "tipo": 1, "fecha_medicion": 1, "contexto": 1, "mediciones": 1, "calidad": 1}).sort("fecha_medicion", -1).limit(limit))
            client.close()
            if docs:
                for d in docs:
                    d["_id"] = str(d.get("_id", ""))
                    if "fecha_medicion" in d:
                        d["fecha_medicion"] = str(d["fecha_medicion"])
                return pd.DataFrame(docs), True
        except Exception:
            pass
    return get_mock_mongo_telemetry(limit), False

def get_mongo_alerts(limit=10):
    """Obtiene alertas o eventos de MongoDB."""
    mg_ok, _ = check_mongo_connection()
    if mg_ok:
        try:
            from pymongo import MongoClient
            client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=2000)
            db = client[MONGO_DB]
            alerts = list(db.alertas.find({}).sort("_id", -1).limit(limit))
            client.close()
            if alerts:
                flat_alerts = []
                for a in alerts:
                    flat_alerts.append({
                        "id_alerta": str(a.get("_id", "")),
                        "nivel": a.get("nivel", "CRITICO"),
                        "tipo": a.get("tipo", "Alerta Urbana"),
                        "zona": a.get("contexto", {}).get("nombre_zona", "Zona Desconocida"),
                        "sensor": f"SEN-{a.get('id_sensor', 'N/A')}",
                        "detalle": a.get("mensaje", "Condición anómala detectada"),
                        "fecha": str(a.get("fecha_alerta", "2026-11-18"))
                    })
                return pd.DataFrame(flat_alerts), True
        except Exception:
            pass
    return get_mock_mongo_alerts(), False

def get_spark_analytics(simulate_live=False):
    """Retorna los 10 análisis obligatorios calculados con Apache Spark (leídos de Parquet si existen)."""
    from pathlib import Path
    parquet_dir = Path(__file__).resolve().parents[2] / "data_lake" / "analitica_spark"

    analytics = {}
    keys = [
        "q1_ocupacion_zona", "q2_congestion_hora", "q3_rutas_ranking",
        "q4_eventos_criticos", "q5_velocidad_aqi", "q6_vehiculos_tipo",
        "q7_incidentes_zona", "q8_capacidad_max", "q9_tendencia_mensual",
        "q10_plazas_libres"
    ]

    parquets_found = 0
    if parquet_dir.exists():
        for k in keys:
            p_file = parquet_dir / f"{k}.parquet"
            if p_file.exists():
                try:
                    analytics[k] = pd.read_parquet(p_file)
                    parquets_found += 1
                except Exception:
                    pass

    if parquets_found == len(keys):
        return analytics, True, "Archivos binarios Apache Parquet reales leídos desde /data_lake/analitica_spark/"

    mock_analytics = get_mock_spark_10_analytics()
    for k in keys:
        if k not in analytics:
            analytics[k] = mock_analytics[k]

    is_live = (parquets_found > 0)
    msg = f"Se leyeron {parquets_found}/10 archivos Parquet reales desde /data_lake/analitica_spark/" if parquets_found > 0 else "Modo de contingencia"
    return analytics, is_live, msg

def _list_hdfs_recursive(subpath: str, depth: int = 0, max_depth: int = 3) -> list:
    items = []
    if depth > max_depth:
        return items
    r = requests.get(f"{HDFS_URL}{subpath}?op=LISTSTATUS", timeout=2)
    if r.status_code != 200:
        return items
    for f in r.json().get("FileStatuses", {}).get("FileStatus", []):
        full_path = f"{subpath.rstrip('/')}/{f.get('pathSuffix')}"
        if f.get("type") == "DIRECTORY":
            items.extend(_list_hdfs_recursive(full_path, depth + 1, max_depth))
        else:
            size_bytes = int(f.get("length", 0))
            if size_bytes == 0 and f.get("pathSuffix") == "_SUCCESS":
                continue
            items.append({
                "path": full_path,
                "owner": f.get("owner", "hadoop"),
                "size": f"{round(size_bytes / (1024*1024), 2)} MB" if size_bytes >= 10240 else f"{size_bytes} B",
                "replication": f.get("replication", 3),
                "modified": time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(f.get('modificationTime', 0)/1000))
            })
    return items


def get_hdfs_files():
    """Retorna el árbol real de archivos del Data Lake HDFS."""
    hd_ok, _ = check_hdfs_connection()
    if hd_ok:
        try:
            items = _list_hdfs_recursive("/historico_smartcity")
            if items:
                return pd.DataFrame(items), True
        except Exception:
            pass
    return pd.DataFrame(get_mock_hdfs_tree()), False


MB = 1_000_000  # Igual que carga_sintetica.py y scripts/tamano_datos.py: 1 MB = 1.000.000 bytes.


def get_storage_volume_summary():
    """Tamaño real de cada motor, por separado.

    PostgreSQL, MongoDB y HDFS guardan copias de las mismas lecturas, así que sumarlos
    contaría los mismos datos varias veces. Devuelve (tabla, MB de la copia más grande).
    """
    from pathlib import Path
    rows = []

    def fila(motor, estado, num_bytes, que_mide, detalle):
        rows.append({"Motor": motor, "Estado": estado, "MB": round(num_bytes / MB, 1),
                     "Qué se mide": que_mide, "Detalle": detalle})

    pg_bytes, pg_detalle, pg_estado = 0, "Sin conexión", "OFFLINE"
    if check_postgres_connection()[0]:
        try:
            import psycopg2
            conn = psycopg2.connect(host=PG_HOST, port=PG_PORT, dbname=PG_DB, user=PG_USER, password=PG_PASS, connect_timeout=2)
            with conn.cursor() as cur:
                cur.execute("SELECT pg_database_size(current_database());")
                pg_bytes = int(cur.fetchone()[0] or 0)
                cur.execute("SELECT COUNT(*) FROM lecturas_limpias;")
                n_lec = cur.fetchone()[0] or 0
            conn.close()
            pg_estado, pg_detalle = "ONLINE", f"{n_lec:,} lecturas limpias"
        except Exception:
            pass
    fila("PostgreSQL 15", pg_estado, pg_bytes, "Base completa en disco (tablas + índices)", pg_detalle)

    mg_bytes, mg_detalle, mg_estado = 0, "Sin conexión", "OFFLINE"
    if check_mongo_connection()[0]:
        try:
            from pymongo import MongoClient
            client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=1500)
            db = client[MONGO_DB]
            stats = db.command("dbStats")
            mg_bytes = int(stats.get("dataSize", 0))
            docs = sum(db[c].estimated_document_count() for c in ("lecturas", "eventos", "alertas", "incidentes") if c in db.list_collection_names())
            client.close()
            mg_estado, mg_detalle = "ONLINE", f"{docs:,} documentos"
        except Exception:
            pass
    fila("MongoDB 6.0", mg_estado, mg_bytes, "Documentos sin comprimir (dataSize, sin índices)", mg_detalle)

    hd_bytes, hd_detalle, hd_estado = 0, "Sin conexión", "OFFLINE"
    if check_hdfs_connection()[0]:
        try:
            r = requests.get(f"{HDFS_URL}/historico_smartcity?op=GETCONTENTSUMMARY", timeout=2)
            if r.status_code == 200:
                cs = r.json().get("ContentSummary", {})
                hd_bytes = int(cs.get("length", 0))
                hd_estado, hd_detalle = "ONLINE", f"{cs.get('fileCount', 0)} archivos en HDFS"
        except Exception:
            pass
    fila("Hadoop HDFS", hd_estado, hd_bytes, "Archivos en /historico_smartcity (sin contar réplicas)", hd_detalle)

    root_dir = Path(__file__).resolve().parents[2]
    local_bytes, local_files = 0, 0
    for sub in ("dataset", "data_lake"):
        p_sub = root_dir / sub
        if p_sub.exists():
            for f in p_sub.rglob("*"):
                if f.is_file():
                    local_bytes += f.stat().st_size
                    local_files += 1
    fila("Disco Local (CSV + Parquet)", "DISPONIBLE", local_bytes, "Archivos de dataset/ y data_lake/", f"{local_files} archivos")

    df = pd.DataFrame(rows)
    # HDFS no cuenta como copia: guarda a la vez las exportaciones de PostgreSQL y de MongoDB.
    mayor_copia_mb = max(pg_bytes, mg_bytes) / MB
    return df, mayor_copia_mb


def nivel_enunciado(mb: float) -> str:
    """Nivel de la tabla de tamaño del enunciado (pág. 7)."""
    if mb > 5000:
        return "Muy Avanzado (> 5 GB)"
    if mb >= 1000:
        return "Avanzado (1–5 GB)"
    if mb >= 500:
        return "Recomendado (500 MB–1 GB)"
    if mb >= 100:
        return "Mínimo (100 MB)"
    return "Bajo el mínimo (< 100 MB)"


def get_catalog_kpis():
    """Conteos reales del catálogo. Devuelve None si PostgreSQL no responde."""
    df, ok, _ = execute_postgres_query("""
        SELECT (SELECT COUNT(*) FROM sensores) AS sensores,
               (SELECT COUNT(*) FROM sensores WHERE estado_administrativo = 'activo') AS activos,
               (SELECT COUNT(*) FROM ubicaciones) AS zonas,
               (SELECT COUNT(DISTINCT distrito) FROM ubicaciones WHERE distrito IS NOT NULL) AS distritos;
    """)
    if not ok or df.empty:
        return None
    return {k: int(v) for k, v in df.iloc[0].items()}


def get_spatial_locations():
    """Zonas con coordenadas desde PostgreSQL. Sin conexión devuelve una tabla vacía (no inventa coordenadas)."""
    if check_postgres_connection()[0]:
        df, ok, _ = execute_postgres_query("""
            SELECT u.id_ubicacion, u.nombre_zona AS zona, u.distrito,
                   u.latitud::float AS lat, u.longitud::float AS lon,
                   COUNT(DISTINCT s.id_sensor) AS sensores
            FROM ubicaciones u
            LEFT JOIN sensores s ON s.id_ubicacion = u.id_ubicacion
            WHERE u.latitud IS NOT NULL AND u.longitud IS NOT NULL
            GROUP BY u.id_ubicacion, u.nombre_zona, u.distrito, u.latitud, u.longitud
            ORDER BY u.id_ubicacion;
        """)
        if ok:
            return df, True
    return pd.DataFrame(), False


def get_hdfs_replication():
    """Réplicas reales en HDFS: las configuradas por archivo y los datanodes vivos."""
    datanodes = None
    try:
        base = HDFS_URL.split("/webhdfs")[0]
        r = requests.get(f"{base}/jmx?qry=Hadoop:service=NameNode,name=FSNamesystemState", timeout=2)
        if r.status_code == 200:
            beans = r.json().get("beans", [])
            if beans:
                datanodes = int(beans[0].get("NumLiveDataNodes", 0))
    except Exception:
        pass
    return datanodes
