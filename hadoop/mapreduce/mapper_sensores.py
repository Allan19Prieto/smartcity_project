#!/usr/bin/env python3
"""Mapper de Hadoop Streaming para conteo y agregación histórica por sensor, variable y zona.

Lee líneas CSV de `lecturas_historicas.csv` desde stdin y emite pares clave\tvalor:
  - sensor:<codigo_sensor>        -> 1
  - zona_periodo:<zona>|<YYYY-MM> -> 1
  - var:<codigo_variable>         -> <valor>,1
"""

import csv
import sys


def main() -> None:
    reader = csv.reader(sys.stdin)
    for row in reader:
        if not row or row[0] == "id_lectura" or len(row) < 12:
            continue
        codigo_sensor = row[2].strip()
        nombre_zona = row[5].strip()
        fecha_medicion = row[6].strip()
        codigo_variable = row[9].strip()
        valor_str = row[10].strip()

        periodo = fecha_medicion[:7] if len(fecha_medicion) >= 7 else "desconocido"

        if codigo_sensor:
            print(f"sensor:{codigo_sensor}\t1")
        if nombre_zona:
            print(f"zona_periodo:{nombre_zona}|{periodo}\t1")
        if codigo_variable:
            try:
                val = float(valor_str)
                print(f"var:{codigo_variable}\t{val},1")
            except ValueError:
                continue


if __name__ == "__main__":
    main()
