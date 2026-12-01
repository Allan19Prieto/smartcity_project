"""Verificación del Sprint 1: ejecuta las consultas y compara los conteos. No carga datos.

Orden de uso:
  1. python poblacion_inicial.py   datos semilla (maestros)
  2. python carga_sintetica.py     datos transaccionales simulados
  3. python carga_csv.py           opcional: históricos de los CSV
  4. python sprint1.py             consultas y verificación
"""
import argparse
import sys

from conexion import ejecutar_script, exigir_colecciones, exigir_semilla, mostrar_volumen, sesion
from consultas import ejecutar

MIN_POSTGRES = 100000
MIN_MONGO = 500000


def main():
    with sesion() as (pg, db):
        exigir_semilla(pg)
        exigir_colecciones(db)
        ejecutar(pg, db)
        print('\nConteos de lecturas por fuente:', flush=True)
        with pg.cursor() as cur:
            cur.execute('''SELECT f.id_fuente,f.nombre,f.naturaleza_datos,count(l.id_lectura)
                FROM fuentes_datos f LEFT JOIN lecturas_limpias l USING(id_fuente)
                GROUP BY f.id_fuente,f.nombre,f.naturaleza_datos ORDER BY f.id_fuente''')
            counts = cur.fetchall()
        consistent = True
        for fid, name, nature, count in counts:
            mc = db.lecturas.count_documents({'id_fuente': fid})
            consistent &= count == mc
            print(f'  {name} [{nature}]: PostgreSQL={count:,}; MongoDB={mc:,}', flush=True)
        with pg.cursor() as cur:
            cur.execute('SELECT count(*) FROM lecturas_limpias')
            pc = cur.fetchone()[0]
        pg.commit()
        mc = db.lecturas.count_documents({})
        mostrar_volumen(pg, db)
        if not consistent or pc != mc:
            print('FALTA: los conteos difieren. Repite la carga para reparar una interrupción.', file=sys.stderr)
            return 1
        if pc < MIN_POSTGRES or mc < MIN_MONGO:
            print(f'FALTA: conteos bajo el mínimo del proyecto. PostgreSQL={pc:,}, MongoDB={mc:,}. '
                  'Ejecuta: python carga_sintetica.py', flush=True)
            return 1
        print(f'LISTO: PostgreSQL={pc:,}; MongoDB={mc:,}.', flush=True)
        return 0


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    # Se acepta por compatibilidad: ahora este script nunca carga datos.
    parser.add_argument('--skip-load', action='store_true', help=argparse.SUPPRESS)
    parser.parse_args()
    raise SystemExit(ejecutar_script(main))
