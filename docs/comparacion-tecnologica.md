# Comparación Tecnológica Crítica — SmartCity Analytics
**CE-3191 / CE-3101: Bases de Datos** | Escuela de Ingeniería en Computadores | TEC

---

## 1. Introducción y Justificación Arquitectónica

El proyecto SmartCity Analytics demuestra de forma práctica que **no existe un único motor óptimo para todos los requerimientos urbanos**. Cada tecnología de la arquitectura resuelve una necesidad específica según la estructura, volumen y patrón de consulta de los datos:

1. **PostgreSQL 15 (Relacional / 3FN):** Datos maestros, catálogos autoritativos, integridad referencial estricta y consultas analíticas relacionales con CTEs, Vistas y Window Functions.
2. **MongoDB 6.0 (Documental NoSQL):** Telemetría IoT semiestructurada (`mediciones[]` polimórficas), eventos, alertas e incidentes urbanos con alta velocidad de escritura y agregaciones en pipeline.
3. **Apache Hadoop HDFS + MapReduce (Almacenamiento Distribuido):** Repositorio histórico inmutable (`/historico_smartcity/crudo/`), tolerancia a fallos por replicación en bloques (3x) y conteos batch distribuidos.
4. **Apache Spark 3.5 (Procesamiento Distribuido en Memoria):** ETL masivo (`crudo` → `depurado` en Parquet Snappy), cruces multi-fuente y cálculo de los 10 análisis urbanos sobre **> 1.3 millones de registros**.

---

## 2. Matriz de Comparación Tecnológica (4 Tecnologías)

| Criterio | PostgreSQL 15 (Relacional) | MongoDB 6.0 (Documental) | Hadoop HDFS (Distribuido) | Apache Spark 3.5 (Proc. Distribuido) |
| :--- | :--- | :--- | :--- | :--- |
| **Datos estructurados** | **Excelente** (3FN, tipos estrictos, `CHECK`) | Bueno (validación con `$jsonSchema`) | Bueno (CSV/Parquet columnar) | **Excelente** (DataFrames tipados / Spark SQL) |
| **Datos semiestructurados** | Limitado (JSONB auxiliar) | **Excelente** (BSON nativo, arrays embebidos) | **Excelente** (JSONL crudo sin esquema previo) | **Excelente** (inferencia de esquema + `explode()`) |
| **Relaciones complejas** | **Excelente** (`FOREIGN KEY`, `JOIN` optimizados) | Limitado (`$lookup` costoso; se desnormaliza) | No es su propósito principal | **Excelente** (`join()` distribuido en memoria) |
| **Grandes volúmenes** | Bueno/Limitado en un solo nodo | **Excelente** (Sharding horizontal) | **Excelente** (bloques distribuidos + replicación) | **Excelente** (particiones Parquet en RAM) |
| **Consultas SQL** | **Sí** (ANSI SQL, CTEs, Vistas, PL/pgSQL) | No tradicionalmente (MQL / Aggregation Framework) | No directamente (requiere MapReduce o Hive) | **Sí** (Spark SQL nativo + Window Functions) |
| **Procesamiento distribuido** | Limitado (mono-nodo por defecto) | Escalable horizontalmente | **Sí** (MapReduce sobre bloques locales) | **Sí** (DAG en memoria sobre ejecutores) |
| **Analítica** | **Excelente** en volúmenes medios (<100k–500k) | Buena (Aggregation Pipeline) | Básica / infraestructura de almacenamiento | **Excelente** (OLAP masivo, correlaciones, MLlib) |
| **Integridad relacional** | **Excelente** (ACID total + FKs) | No relacional (referencias lógicas) | No es su objetivo | No es su objetivo principal |

---

## 3. Mediciones Reales en el Clúster (Volumen y Rendimiento)

Ejecutado mediante `python ejecutar_todo.py` y medido con `python scripts/tamano_datos.py`:

* **PostgreSQL:** `585,801` lecturas limpias y `1,172,344` mediciones (**418.93 MB**).
* **MongoDB:** `585,801` lecturas + `5,500` eventos + `5,500` alertas + `550` incidentes (**514.04 MB** con índices).
* **Hadoop HDFS:** `47` archivos distribuidos en `/historico_smartcity/` (**260.33 MB** lógicos). La replicación configurada es 3x, pero con un solo datanode cada bloque tiene una sola copia física.
* **Nivel según la rúbrica:** se toma la **copia más grande** (MongoDB, 514.04 MB con índices). No se suman los motores: PostgreSQL, MongoDB y HDFS guardan copias de las mismas lecturas, y sumarlos contaría los mismos datos varias veces. Para el valor actualizado, ejecutar `python scripts/tamano_datos.py`.
* **Procesamiento Spark (`spark/analitica_spark.py`):** los **10 análisis obligatorios** se completaron en **~32.8 segundos** (`local[*]`). Esa medición contaba cada medición dos veces (la capa depurada unía PostgreSQL y MongoDB sin quitar duplicados; ya corregido). La comparación con PostgreSQL usa ahora la **misma agregación** en ambos motores: ver `data_lake/benchmark_resultados.json` y la pestaña de rendimiento del dashboard tras volver a ejecutar el pipeline.

---

## 4. Conclusión

La arquitectura demuestra que **cada motor cumple un papel irreemplazable**:
1. **PostgreSQL** garantiza la integridad de los catálogos maestros y las consultas transaccionales/relacionales.
2. **MongoDB** absorbe la telemetría IoT heterogénea y eventos/alertas con esquema flexible.
3. **Hadoop HDFS** resguarda el histórico masivo con replicación y tolerancia a fallos.
4. **Apache Spark** unifica y procesa los millones de registros en memoria sobre Parquet para alimentar el dashboard estratégico.
