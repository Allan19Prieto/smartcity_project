"""Paso 1. Población inicial: crea el esquema e inserta SOLO los datos semilla (maestros).

No genera lecturas, mediciones, eventos, alertas ni incidentes.
Los datos están en sql/002_datos_semilla.sql. Se puede repetir sin duplicar.
"""
import argparse
from pathlib import Path

from conexion import COLECCIONES, ejecutar_script, exigir_colecciones, sesion

SQL = Path(__file__).resolve().parent / 'sql'
MAESTRAS = ['categorias_sensor', 'tipos_sensor', 'variables_medicion', 'tipos_sensor_variables',
            'niveles_congestion', 'ciudades', 'ubicaciones', 'organismos_responsables',
            'usuarios_sistema', 'fuentes_datos', 'estacionamientos', 'rutas', 'sensores']
TRANSACCIONALES = ['lecturas_limpias', 'mediciones_limpias', 'lecturas_parking', 'lecturas_trafico']


def poblar(pg):
    # Cada archivo contiene su propio BEGIN/COMMIT.
    for name in ('001_schema.sql', '002_datos_semilla.sql'):
        with pg.cursor() as cur:
            cur.execute((SQL / name).read_text(encoding='utf-8'))
        pg.commit()


def mostrar_conteos(pg, db):
    with pg:
        with pg.cursor() as cur:
            for title, tables in (('Datos maestros', MAESTRAS), ('Datos transaccionales (este script no los modifica)', TRANSACCIONALES)):
                print(f'\n{title} en PostgreSQL:')
                for table in tables:
                    cur.execute(f'SELECT count(*) FROM {table}')
                    print(f'  {table:<26}{cur.fetchone()[0]:>12,}')
    print('\nColecciones de MongoDB (este script no las modifica):')
    for name in sorted(COLECCIONES):
        print(f'  {name:<26}{db[name].count_documents({}):>12,}')


def main():
    with sesion() as (pg, db):
        print('Creando esquema e insertando datos semilla...', flush=True)
        poblar(pg)
        exigir_colecciones(db)
        mostrar_conteos(pg, db)
        print('\nLISTO: población inicial terminada.', flush=True)


if __name__ == '__main__':
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    raise SystemExit(ejecutar_script(main))
