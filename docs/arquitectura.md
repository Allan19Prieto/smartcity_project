# Arquitectura del proyecto SmartCity Analytics

## Flujo integral (Sprint 1 + Sprint 2)

El sistema implementa una arquitectura de persistencia políglota y procesamiento distribuido ejecutada íntegramente sobre Docker Compose (`ejecutar_todo.py`):

```mermaid
flowchart LR
    F["CSVs reales + Generador Sintético"] --> PG[("PostgreSQL 15<br/>17 Tablas 3FN + Vistas")]
    F --> MG[("MongoDB 6.0<br/>lecturas, eventos, alertas, incidentes")]
    PG --> HDFS[("Hadoop HDFS<br/>/historico_smartcity/crudo/")]
    MG --> HDFS
    F --> HDFS
    HDFS --> MR["Hadoop MapReduce<br/>(Streaming Python)"]
    HDFS --> SP_ETL["Apache Spark ETL<br/>(/depurado/ Parquet)"]
    SP_ETL --> SP_ANA["Spark SQL / DataFrames<br/>10 Análisis + Benchmark"]
    SP_ANA --> DL[("data_lake/analitica_spark/<br/>*.parquet")]
    PG --> DASH["Dashboard Streamlit<br/>(Mapa, KPIs, CRUD, Benchmark)"]
    MG --> DASH
    HDFS --> DASH
    DL --> DASH
```

## Rol de cada tecnología

1. **PostgreSQL 15:** Catálogos autoritativos en 3FN (sensores, ubicaciones de la GAM de Costa Rica, organismos, rutas, estacionamientos, usuarios) y lecturas limpias estructuradas.
2. **MongoDB 6.0:** Ingesta de documentos BSON semiestructurados con arrays embebidos (`mediciones[]`), eventos, alertas e incidentes validados con `$jsonSchema`.
3. **Hadoop HDFS + MapReduce:** Data Lake distribuido con factor de replicación 3x (`/crudo/`, `/depurado/`, `/analitica/`) y procesamiento batch mediante Hadoop Streaming (`hadoop/mapreduce/`).
4. **Apache Spark 3.5:** Motor de limpieza (`spark/etl_depurado.py`) y analítica masiva (`spark/analitica_spark.py`) con Spark SQL, DataFrames y Window Functions sobre **1,300,742 registros** unificados.
5. **Streamlit (`dashboard/`):** Panel centralizado con estado de los 4 motores, medidor de tamaño en MB/GB, mapa espacial de Costa Rica, consultas en vivo y benchmark real.
