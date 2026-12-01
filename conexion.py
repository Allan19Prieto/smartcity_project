"""Conexión a PostgreSQL y MongoDB compartida por los scripts de datos."""
import os
import sys
import time
from contextlib import contextmanager

import psycopg2
from pymongo import MongoClient

COLECCIONES = {'lecturas', 'eventos', 'alertas', 'incidentes'}


def wait_for_databases():
    last = None
    for _ in range(60):
        pg = mongo = None
        try:
            pg = psycopg2.connect(host=os.getenv('PGHOST', 'postgres'), port=int(os.getenv('PGPORT', '5432')),
                dbname=os.getenv('PGDATABASE', 'smartcity_db'), user=os.getenv('PGUSER', 'admin'),
                password=os.getenv('PGPASSWORD', 'password123'), connect_timeout=3)
            mongo = MongoClient(os.getenv('MONGODB_URI', 'mongodb://admin:password123@mongodb:27017/?authSource=admin'), serverSelectionTimeoutMS=3000)
            mongo.admin.command('ping')
            return pg, mongo
        except Exception as exc:
            last = exc
            if pg is not None:
                pg.close()
            if mongo is not None:
                mongo.close()
            time.sleep(2)
    raise RuntimeError(f'No pude conectar después de 60 intentos: {last}')


@contextmanager
def sesion():
    """Entrega (pg, db), impide dos cargas simultáneas y cierra las conexiones."""
    pg, mongo = wait_for_databases()
    try:
        with pg.cursor() as cur:
            cur.execute('SELECT pg_try_advisory_lock(20261028, 1)')
            if not cur.fetchone()[0]:
                raise RuntimeError('Ya hay otro script de datos ejecutándose en esta base')
        pg.commit()
        yield pg, mongo[os.getenv('MONGO_DATABASE', 'smartcity_db')]
    finally:
        pg.close()
        mongo.close()


def exigir_colecciones(db):
    """Sin 001_setup.js, MongoDB crearía colecciones sin validadores ni índices."""
    for _ in range(60):
        if COLECCIONES.issubset(db.list_collection_names()):
            return
        time.sleep(2)
    raise RuntimeError('Faltan colecciones. Ejecuta mongo/001_setup.js en la base indicada por MONGO_DATABASE.')


def exigir_semilla(pg):
    """Las cargas dependen de los datos maestros; no los crean por su cuenta."""
    with pg:
        with pg.cursor() as cur:
            cur.execute("SELECT to_regclass('public.sensores') IS NOT NULL")
            ready = cur.fetchone()[0]
            if ready:
                cur.execute("SELECT EXISTS (SELECT 1 FROM sensores WHERE naturaleza_sensor='fisico')")
                ready = cur.fetchone()[0]
    if not ready:
        raise RuntimeError('Faltan los datos semilla. Ejecuta primero: python poblacion_inicial.py')


def sincronizar_lecturas(pg):
    """Evita choques de ID en bases cargadas con versiones anteriores del generador."""
    with pg:
        with pg.cursor() as cur:
            cur.execute("""SELECT setval(pg_get_serial_sequence('lecturas_limpias','id_lectura'),
                (SELECT COALESCE(max(id_lectura),0)+1 FROM lecturas_limpias), false)""")


def mostrar_volumen(pg, db):
    """Muestra el tamaño de cada base por separado; 1 MB = 1.000.000 bytes."""
    with pg:
        with pg.cursor() as cur:
            cur.execute('SELECT pg_database_size(current_database())')
            pg_size = cur.fetchone()[0]
    stats = db.command('dbStats')
    print('\nVolumen:')
    print(f"  MongoDB, documentos sin comprimir:        {stats['dataSize'] / 1e6:8,.1f} MB")
    print(f"  MongoDB, en disco (comprimido + índices): {(stats['storageSize'] + stats['indexSize']) / 1e6:8,.1f} MB")
    print(f'  PostgreSQL, tablas e índices:             {pg_size / 1e6:8,.1f} MB', flush=True)


def ejecutar_script(tarea):
    """Convierte cualquier error en un mensaje corto y un código de salida."""
    try:
        return tarea() or 0
    except Exception as exc:
        print(f'ERROR: {type(exc).__name__}: {exc}', file=sys.stderr, flush=True)
        return 1
