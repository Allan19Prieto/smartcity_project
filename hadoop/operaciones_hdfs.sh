#!/usr/bin/env bash
# Demostración de operaciones obligatorias sobre HDFS y ejecución de MapReduce.
# Ejecutar dentro del contenedor namenode (o copiando los scripts al contenedor).

set -euo pipefail

echo "=== 1. Crear estructura de directorios en HDFS (hdfs dfs -mkdir) ==="
hdfs dfs -mkdir -p /historico_smartcity/crudo
hdfs dfs -mkdir -p /historico_smartcity/depurado
hdfs dfs -mkdir -p /historico_smartcity/analitica
hdfs dfs -mkdir -p /historico_smartcity/tmp_demo

echo "=== 2. Subir archivo de prueba a HDFS (hdfs dfs -put) ==="
echo "sensor_id,zona,valor" > /tmp/prueba_hdfs.csv
echo "S-0001,Zona 01,42.5" >> /tmp/prueba_hdfs.csv
hdfs dfs -put -f /tmp/prueba_hdfs.csv /historico_smartcity/tmp_demo/prueba_hdfs.csv

echo "=== 3. Listar archivos en HDFS (hdfs dfs -ls) ==="
hdfs dfs -ls -h /historico_smartcity/
hdfs dfs -ls -h /historico_smartcity/crudo/

echo "=== 4. Leer contenido desde HDFS (hdfs dfs -cat) ==="
hdfs dfs -cat /historico_smartcity/tmp_demo/prueba_hdfs.csv

echo "=== 5. Descargar archivo desde HDFS al sistema local (hdfs dfs -get) ==="
hdfs dfs -get -f /historico_smartcity/tmp_demo/prueba_hdfs.csv /tmp/prueba_descargada.csv
ls -lh /tmp/prueba_descargada.csv

echo "=== 6. Eliminar archivo temporal en HDFS (hdfs dfs -rm) ==="
hdfs dfs -rm -f /historico_smartcity/tmp_demo/prueba_hdfs.csv
hdfs dfs -rmdir /historico_smartcity/tmp_demo || true

echo "=== 7. Verificar estado de bloques y replicación (hdfs fsck) ==="
hdfs fsck /historico_smartcity/crudo -files -blocks -locations | head -n 40
