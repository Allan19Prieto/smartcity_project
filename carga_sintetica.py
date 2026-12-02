"""Paso 2. Simula el sistema en uso: genera datos transaccionales a partir de los datos semilla.

Lee de PostgreSQL los datos maestros y genera lecturas y mediciones en ambas bases,
más eventos, alertas e incidentes en MongoDB. No crea ni modifica datos maestros.
Requiere haber ejecutado antes: python poblacion_inicial.py
"""

import argparse
import os
import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from bson.decimal128 import Decimal128
from bson.int64 import Int64
from psycopg2.extras import execute_values
from pymongo import ReplaceOne

from conexion import (ejecutar_script, exigir_colecciones, exigir_semilla, mostrar_volumen,
                      sesion, sincronizar_lecturas)

START = datetime(2025, 1, 1, tzinfo=timezone.utc)
BATCH_SIZE = 5000
# Calibrado para unos 700 MB de documentos en MongoDB (sin comprimir ni contar índices).
CANTIDAD_PREDETERMINADA = 895000
FUENTE = ("Generador SmartCity del curso", "1.0")
# Variables que necesita cada clase de lectura; el tipo de sensor debe permitirlas.
VARIABLES_POR_CLASE = {
    "parking": ("capacidad", "ocupacion"),
    "trafico": ("velocidad_media", "vehiculos"),
}


def say(message: str) -> None:
    print(f"\n{message}", flush=True)


@dataclass(frozen=True)
class Sensor:
    id: int
    clase: str
    contexto: dict  # Identificadores de los datos maestros relacionados.


@dataclass(frozen=True)
class Catalogo:
    fuente: int
    variables: dict  # codigo -> (id_variable, unidad)
    niveles: dict  # codigo -> id_nivel
    sensores: list
    # id_ciudad -> zona horaria. Los perfiles por hora usan la hora local de la ciudad.
    zonas_horarias: dict = field(default_factory=dict)


def leer_catalogo(conn) -> Catalogo:
    """Lee los datos semilla. Se omiten los sensores lógicos creados al importar los CSV."""
    with conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id_fuente FROM fuentes_datos WHERE nombre=%s AND version=%s", FUENTE)
            row = cur.fetchone()
            if row is None:
                raise RuntimeError("Falta la fuente sintética. Ejecuta primero: python poblacion_inicial.py")
            source = row[0]
            cur.execute("SELECT codigo_variable,id_variable,unidad FROM variables_medicion")
            variables = {code: (vid, unit) for code, vid, unit in cur.fetchall()}
            cur.execute("SELECT codigo,id_nivel FROM niveles_congestion")
            levels = dict(cur.fetchall())
            cur.execute("SELECT id_ubicacion,min(id_estacionamiento) FROM estacionamientos "
                        "WHERE id_fuente=%s GROUP BY id_ubicacion", (source,))
            parkings = dict(cur.fetchall())
            cur.execute("SELECT id_ciudad,array_agg(id_ruta ORDER BY id_ruta) FROM rutas "
                        "WHERE id_fuente=%s GROUP BY id_ciudad", (source,))
            routes = dict(cur.fetchall())
            cur.execute("SELECT id_ciudad,zona_horaria FROM ciudades WHERE zona_horaria IS NOT NULL")
            time_zones = {city: ZoneInfo(name) for city, name in cur.fetchall()}
            cur.execute("""
                SELECT s.id_sensor, s.id_ubicacion, u.id_ciudad, s.id_tipo_sensor,
                       t.id_categoria, s.id_organismo, array_agg(v.codigo_variable)
                FROM sensores s
                JOIN ubicaciones u USING (id_ubicacion)
                JOIN tipos_sensor t USING (id_tipo_sensor)
                JOIN tipos_sensor_variables tv USING (id_tipo_sensor)
                JOIN variables_medicion v USING (id_variable)
                WHERE s.naturaleza_sensor = 'fisico'
                GROUP BY s.id_sensor, u.id_ciudad, t.id_categoria
                ORDER BY s.id_sensor
            """)
            rows = cur.fetchall()

    sensors = []
    for sensor_id, location, city, sensor_type, category, organization, allowed in rows:
        kind = next((name for name, codes in VARIABLES_POR_CLASE.items() if set(codes) <= set(allowed)), None)
        context = {"id_ubicacion": location, "id_ciudad": city,
                   "id_tipo_sensor": sensor_type, "id_categoria": category}
        if organization is not None:
            context["id_organismo"] = organization
        if kind == "parking" and location in parkings:
            context["id_estacionamiento"] = parkings[location]
        elif kind == "trafico" and city in routes:
            context["id_ruta"] = routes[city][(sensor_id - 1) % len(routes[city])]
        else:
            # Sin regla de simulación (por ejemplo, ambiental) o sin infraestructura asociada.
            continue
        sensors.append(Sensor(sensor_id, kind, context))
    if not sensors:
        raise RuntimeError("No hay sensores para simular. Ejecuta primero: python poblacion_inicial.py")
    return Catalogo(source, variables, levels, sensors, time_zones)


def sensor_de(i: int, catalog: Catalogo) -> Sensor:
    """Las lecturas rotan entre los sensores, en orden de ID."""
    return catalog.sensores[i % len(catalog.sensores)]


def contexto_bson(context: dict) -> dict:
    return {key: Int64(value) for key, value in context.items()}


def reading_rows(i: int, rng: random.Random, catalog: Catalogo):
    sensor = sensor_de(i, catalog)
    context = dict(sensor.contexto)
    dt = START + timedelta(minutes=i)
    # Las fechas se guardan en UTC; las horas pico se definen en hora local (UTC-6 en Costa Rica).
    hour = dt.astimezone(catalog.zonas_horarias.get(context["id_ciudad"], timezone.utc)).hour
    zone_group = context["id_ubicacion"] % 5
    is_parking = sensor.clase == "parking"
    if is_parking:
        capacity = 100 + context["id_ubicacion"] * 5
        # Cada centésima fila genera una ocupación alta para respaldar los eventos.
        if i % 100 == 0:
            occupancy = capacity
        else:
            # Perfiles diferenciados por zona y horario para reflejar demanda real
            if zone_group in (1, 2):      # Zonas céntricas / financieras (alta demanda)
                base_min, base_max = (0.72, 0.96) if 7 <= hour <= 19 else (0.35, 0.62)
            elif zone_group == 3:         # Zonas comerciales intermedias
                base_min, base_max = (0.50, 0.78) if 8 <= hour <= 20 else (0.20, 0.45)
            else:                         # Zonas periféricas / industriales (baja demanda)
                base_min, base_max = (0.18, 0.46) if 7 <= hour <= 18 else (0.05, 0.25)
            low = max(0, int(capacity * base_min))
            high = min(capacity, max(low, int(capacity * base_max)))
            occupancy = rng.randint(low, high)
        values = {"capacidad": capacity, "ocupacion": occupancy}
        raw = {"Capacity": capacity, "Occupancy": occupancy}
        child = (i, context["id_estacionamiento"])
    else:
        # Perfiles realistas por hora pico y sector vial
        is_peak = hour in (7, 8, 9, 17, 18, 19)
        is_night = hour in (0, 1, 2, 3, 4, 5)
        zone_traffic_factor = {1: 1.65, 2: 1.40, 3: 1.05, 4: 0.75, 0: 0.55}[zone_group]

        if i % 100 == 0:
            speed = 10
            vehicles = int(120 * zone_traffic_factor)
        elif is_peak:
            speed = rng.randint(12, 34) if zone_group in (1, 2) else rng.randint(25, 52)
            vehicles = int(rng.randint(75, 130) * zone_traffic_factor)
        elif is_night:
            speed = rng.randint(58, 98)
            vehicles = max(3, int(rng.randint(5, 28) * zone_traffic_factor))
        else:
            speed = rng.randint(32, 72) if zone_group in (1, 2) else rng.randint(45, 85)
            vehicles = int(rng.randint(30, 80) * zone_traffic_factor)

        context["id_nivel"] = catalog.niveles["alta" if speed < 25 else ("media" if speed < 55 else "baja")]
        values = {"velocidad_media": speed, "vehiculos": vehicles}
        raw = {"Average_Speed_kmh": speed, "Vehicle_Count": vehicles}
        child = (i, context["id_ruta"], context["id_nivel"])
    measurements = [
        {"id_variable": Int64(catalog.variables[code][0]), "codigo": code,
         "valor": Decimal128(str(value)), "unidad": catalog.variables[code][1]}
        for code, value in values.items()
    ]
    sql_measurements = [(catalog.variables[code][0], value) for code, value in values.items()]
    doc_id = f"lec:{catalog.fuente}:fila{i:07}"
    key = f"generado:fila{i:07}"
    received = dt + timedelta(seconds=10)
    doc = {
        "_id": doc_id, "schema_version": 1, "id_fuente": Int64(catalog.fuente),
        "clave_origen": key, "naturaleza": "sintetica", "procedencia": "simulado",
        "id_sensor": Int64(sensor.id), "tipo": sensor.clase, "fecha_medicion": dt,
        "fecha_recepcion": received, "contexto": contexto_bson(context),
        "mediciones": measurements, "calidad": "valida", "raw": raw,
        "trazabilidad": {"archivo": "generador_sprint1", "fila": Int64(i), "version_ingesta": "1.0"},
    }
    sql_reading = (sensor.id, catalog.fuente, key, doc_id, dt, received, "valida", sensor.clase, 60)
    return doc, sql_reading, sql_measurements, child, is_parking


def load_data(conn, database, reading_count: int = CANTIDAD_PREDETERMINADA) -> None:
    """reading_count es el total deseado, no un incremento: repetirlo no duplica lecturas."""
    catalog = leer_catalogo(conn)
    say(f"Generando {reading_count:,} lecturas sintéticas con {len(catalog.sensores)} sensores de los datos semilla...")
    sincronizar_lecturas(conn)
    rng = random.Random(20261026)
    sql_insert = """
        INSERT INTO lecturas_limpias(id_sensor,id_fuente,clave_origen,id_documento_mongo,fecha_medicion,fecha_recepcion,calidad,clase_lectura,intervalo_segundos)
        VALUES %s ON CONFLICT(id_fuente,clave_origen) DO UPDATE SET clave_origen=EXCLUDED.clave_origen
        RETURNING id_lectura,clave_origen,id_sensor
    """
    # MongoDB reemplaza el documento completo (ReplaceOne). PostgreSQL debe actualizar igual:
    # si el generador cambia sus valores, repetirlo deja ambas bases con los mismos datos.
    sql_measure_insert = ("INSERT INTO mediciones_limpias(id_lectura,id_variable,valor) VALUES %s "
                          "ON CONFLICT(id_lectura,id_variable) DO UPDATE SET valor=EXCLUDED.valor")
    sql_park = ("INSERT INTO lecturas_parking(id_lectura,id_estacionamiento) VALUES %s "
                "ON CONFLICT(id_lectura) DO UPDATE SET id_estacionamiento=EXCLUDED.id_estacionamiento")
    sql_traffic = ("INSERT INTO lecturas_trafico(id_lectura,id_ruta,id_nivel) VALUES %s "
                   "ON CONFLICT(id_lectura) DO UPDATE SET id_ruta=EXCLUDED.id_ruta, id_nivel=EXCLUDED.id_nivel")
    collection = database.lecturas
    for start in range(1, reading_count + 1, BATCH_SIZE):
        end = min(start + BATCH_SIZE, reading_count + 1)
        docs, readings, measurements, parking_rows, traffic_rows = [], [], [], [], []
        for i in range(start, end):
            doc, row, vals, child, is_parking = reading_rows(i, rng, catalog)
            docs.append(doc)
            readings.append(row)
            measurements.extend((i, var_id, value) for var_id, value in vals)
            (parking_rows if is_parking else traffic_rows).append(child)
        with conn:
            with conn.cursor() as cur:
                # PostgreSQL asigna IDs; recuperar también IDs de una ejecución anterior.
                returned = execute_values(cur, sql_insert, readings, page_size=1000, fetch=True)
                ids = {}
                for rid, key, sensor_id in returned:
                    i = int(key.rsplit("fila", 1)[1])
                    # Si cambiaron los sensores, continuar dejaría datos distintos en cada base.
                    if sensor_id != sensor_de(i, catalog).id:
                        raise RuntimeError(
                            "Los sensores cambiaron desde la última generación. Para evitar diferencias "
                            "entre PostgreSQL y MongoDB, genera los datos en bases vacías."
                        )
                    ids[i] = rid
                measurements = [(ids[i], var, value) for i, var, value in measurements]
                parking_rows = [(ids[row[0]], *row[1:]) for row in parking_rows]
                traffic_rows = [(ids[row[0]], *row[1:]) for row in traffic_rows]
                execute_values(cur, sql_measure_insert, measurements, page_size=2000)
                if parking_rows:
                    execute_values(cur, sql_park, parking_rows, page_size=1000)
                if traffic_rows:
                    execute_values(cur, sql_traffic, traffic_rows, page_size=1000)
        operations = [ReplaceOne({"_id": d["_id"]}, d, upsert=True) for d in docs]
        collection.bulk_write(operations, ordered=False)
        if start == 1 or end - 1 == reading_count or ((end - 1) % 50000 == 0):
            print(f"  {end - 1:,}/{reading_count:,} lecturas procesadas.", flush=True)
    # Hay una anomalía forzada cada 100 lecturas: cada una tiene su evento y su alerta.
    create_events_and_alerts(database, reading_count // 100, catalog)
    print("  Datos listos en PostgreSQL y MongoDB.", flush=True)


def create_events_and_alerts(database, count: int, catalog: Catalogo) -> None:
    source = catalog.fuente
    events, alerts, incidents = [], [], []
    for n in range(1, count + 1):
        reading_no = n * 100
        sensor = sensor_de(reading_no, catalog)
        is_parking = sensor.clase == "parking"
        when = START + timedelta(minutes=reading_no)
        event_id = f"evt:{source}:regla:fila{reading_no:07}:v1"
        lectura_id = f"lec:{source}:fila{reading_no:07}"
        context = dict(sensor.contexto)
        if is_parking:
            indicator, value, unit, kind = "tasa_ocupacion", 100.0, "%", "ocupacion_alta"
        else:
            context["id_nivel"] = catalog.niveles["alta"]
            indicator, value, unit, kind = "velocidad_media", 10.0, "km/h", "velocidad_baja"
        context = contexto_bson(context)
        events.append({
            "_id": event_id, "schema_version": 1, "id_fuente": Int64(source), "clave_origen": f"evento:{reading_no}:v1",
            "naturaleza": "sintetica", "procedencia": "derivado", "id_sensor": Int64(sensor.id),
            "id_lectura": lectura_id, "contexto": context, "tipo_evento": kind,
            "fecha_evento": when, "severidad": "critico", "detector": {"codigo": kind, "version": "1"},
            "evidencia": {"indicador": indicator, "valor": Decimal128(str(value)), "unidad": unit},
        })
        alerts.append({
            "_id": f"ale:{source}:{reading_no}:v1", "schema_version": 1, "id_fuente": Int64(source),
            "clave_origen": f"alerta:{reading_no}:v1", "naturaleza": "sintetica", "procedencia": "derivado",
            "id_sensor": Int64(sensor.id), "id_evento": event_id, "contexto": context,
            "fecha_emision": when + timedelta(seconds=1), "severidad": "critico", "estado": "activa",
            "regla": {"codigo": kind, "version": "1", "indicador": indicator, "operador": ">" if is_parking else "<", "umbral": Decimal128("90.0" if is_parking else "25.0"), "unidad": unit},
            "evidencia": {"valor": Decimal128(str(value)), "unidad": unit},
        })
        if n % 10 == 0:
            incidents.append({
                "_id": f"inc:{source}:reporte{n}", "schema_version": 1, "id_fuente": Int64(source),
                "clave_origen": f"reporte:{n}", "naturaleza": "sintetica", "procedencia": "simulado",
                "contexto": {key: context[key] for key in ("id_ubicacion", "id_ciudad")}, "categoria": "revision_sensor",
                "descripcion": "Incidente sintético para demostrar consultas", "fecha_inicio": when,
                "fecha_registro": when + timedelta(minutes=2), "estado": "abierto", "detalle": {"generado": True},
            })
    for collection_name, docs in (("eventos", events), ("alertas", alerts), ("incidentes", incidents)):
        ops = [ReplaceOne({"_id": d["_id"]}, d, upsert=True) for d in docs]
        if ops:
            database[collection_name].bulk_write(ops, ordered=False)


def main(args):
    if args.cantidad < 1:
        raise ValueError("--cantidad debe ser mayor que cero")
    with sesion() as (pg, db):
        exigir_semilla(pg)
        exigir_colecciones(db)
        load_data(pg, db, args.cantidad)
        mostrar_volumen(pg, db)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cantidad", type=int,
                        default=os.getenv("SPRINT1_READING_COUNT", str(CANTIDAD_PREDETERMINADA)),
                        help="Total deseado de lecturas sintéticas (predeterminado: %(default)s)")
    options = parser.parse_args()
    raise SystemExit(ejecutar_script(lambda: main(options)))
