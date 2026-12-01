# Hadoop HDFS y MapReduce — SmartCity Analytics

Este directorio contiene la implementación de almacenamiento distribuido en **Hadoop HDFS** y procesamiento batch con **Hadoop Streaming (MapReduce)** para las etapas 3 y 4 del Sprint 2.

## 1. Estructura de almacenamiento en HDFS

- `/historico_smartcity/crudo/`: Datos históricos inmutables (`parking.csv`, `trafico.csv`, `lecturas_historicas.csv`, `eventos_historicos.jsonl`).
- `/historico_smartcity/depurado/`: Salida columnar en **Apache Parquet** generada por el pipeline de limpieza de Spark.
- `/historico_smartcity/analitica/`: Resultados agregados en Parquet listos para consulta y visualización.

## 2. Ingesta histórica hacia HDFS

Desde el contenedor `app` (Dev Container):

```bash
python hadoop/exportar_e_ingestar_hdfs.py
```

Esto crea los directorios en HDFS vía WebHDFS (`http://namenode:9870`), sube los datasets originales de `dataset/` y exporta las lecturas históricas de PostgreSQL y eventos de MongoDB.

## 3. Operaciones obligatorias en HDFS (`hdfs dfs`)

Desde PowerShell en la raíz del proyecto:

```powershell
docker compose cp hadoop/operaciones_hdfs.sh namenode:/tmp/operaciones_hdfs.sh
docker compose exec namenode bash /tmp/operaciones_hdfs.sh
```

Ejecuta `hdfs dfs -mkdir`, `-put`, `-ls`, `-cat`, `-get`, `-rm` y revisa bloques/replicación con `hdfs fsck`.

## 4. Procesamiento MapReduce (Hadoop Streaming)

Para ejecutar el conteo histórico por sensor, promedios por variable y actividad por zona/período sobre HDFS:

```powershell
docker compose cp hadoop/mapreduce namenode:/tmp/mapreduce
docker compose exec namenode bash -c "hdfs dfs -rm -r -f /historico_smartcity/analitica/mr_sensores && hadoop jar /opt/hadoop-3.2.1/share/hadoop/tools/lib/hadoop-streaming-3.2.1.jar -files /tmp/mapreduce/mapper_sensores.py,/tmp/mapreduce/reducer_sensores.py -mapper 'python3 mapper_sensores.py' -reducer 'python3 reducer_sensores.py' -input /historico_smartcity/crudo/lecturas_historicas.csv -output /historico_smartcity/analitica/mr_sensores"
docker compose exec namenode hdfs dfs -cat /historico_smartcity/analitica/mr_sensores/part-00000 | Select-Object -First 25
```
