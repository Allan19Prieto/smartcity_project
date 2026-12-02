# Sprint 2: Data Lake Distribuido, Apache Spark y Panel Centralizado

**Instituto Tecnológico de Costa Rica**  
**Escuela de Ingeniería en Computadores**  
**Curso:** CE-3101 Bases de Datos — II Semestre 2026  
**Equipo de Trabajo (RIC):**  
- Rodrigo Arce Bastos (2024115582)  
- Dylan Elizondo Picado (2023086320)  
- Allan Rubén Prieto Badilla (2021032988)  
**Profesor:** Marco Rivera Meneses  

---

## 1. Alcance General del Sprint 2

El segundo sprint del proyecto escala la infraestructura desarrollada en el Sprint 1 (PostgreSQL relacional y MongoDB documental) hacia una arquitectura orientada al procesamiento masivo de datos mediante tecnologías de Big Data:
* **Hadoop HDFS (Data Lake Distribuido):** Preservación del histórico crudo inmutable y almacenamiento de particiones procesadas en formato Apache Parquet.
* **Apache Spark (Procesamiento en Memoria):** Motor de cálculo distribuido para transformaciones, agregaciones y cálculo de los diez análisis urbanos obligatorios.
* **Hadoop Hive / MapReduce:** Ejecución de consultas analíticas sobre el repositorio histórico en HDFS.
* **Interfaz Centralizada (Streamlit):** Panel unificado de control y monitoreo correspondiente a la **Etapa 7** de la planificación.

---

## 2. Cronograma de Etapas del Sprint 2

| Etapa | Descripción Técnica | Criterio de Finalización | Estado |
| :--- | :--- | :--- | :---: |
| **1. Auditoría del Sprint 1** | Corrección de consulta 7 (`LEFT JOIN`), segunda vista compleja (`vw_resumen_operativo_zonas`) y separación de población inicial. | Correcciones aplicadas en `sql/001_schema.sql`, `sql/consultas.sql` y `poblacion_inicial.py`. | **Completado** |
| **2. Contrato de Datos** | Definición de identificadores, formatos temporales UTC, unidades de medición, nombres reales de Costa Rica y deduplicación. | Correspondencia semántica entre PostgreSQL, MongoDB, HDFS y Spark. | **Completado** |
| **3. Histórico en HDFS** | Exportación masiva de PostgreSQL, MongoDB (`lecturas`, `eventos`, `incidentes`) y CSVs hacia `/historico_smartcity/crudo/`. | Archivos verificables por WebHDFS y CLI (`hadoop/exportar_e_ingestar_hdfs.py`, `operaciones_hdfs.sh`). | **Completado** |
| **4. Procesamiento Hadoop** | Implementación de trabajo MapReduce (Hadoop Streaming en Python) sobre HDFS. | Conteo histórico por sensor, promedios por variable y actividad por zona/período (`hadoop/mapreduce/`). | **Completado** |
| **5. Pipeline de Spark** | Ingesta distribuida (`spark/etl_depurado.py`), limpieza y generación de particiones Parquet sobre **1,300,742 registros**. | Datasets depurados reproducibles en `/historico_smartcity/depurado/`. | **Completado** |
| **6. Analítica Urbana** | Implementación de los diez análisis obligatorios con Spark SQL, DataFrames y Window Functions (`spark/analitica_spark.py`). | 10 archivos `.parquet` reales en HDFS y `data_lake/analitica_spark/`. | **Completado** |
| **7. Publicación e Interfaz** | Panel centralizado en Streamlit con mapa espacial de la GAM, medidor de tamaño MB/GB, CRUD Mongo y benchmark real. | **Consultas por tecnología, mapa y gráficos con procedencia Spark demostrable.** | **Completado** |
| **8. Cierre de Entrega** | Medición real de tiempos PostgreSQL vs. Spark (`benchmark_resultados.json`), medidor de volumen por motor (sin sumar copias de las mismas lecturas) y documentación final. | Repositorio completo, script maestro `ejecutar_todo.py` e informe actualizado. | **Completado** |

---

## 3. Especificación Técnica de la Etapa 7: Interfaz Centralizada

La interfaz gráfica desarrollada en Python (Streamlit) e integrada en el directorio [`dashboard/`](../dashboard) resuelve de manera exhaustiva el criterio de la Etapa 7:

### A. Segmentación Tecnológica
1. **Módulo PostgreSQL:** Exploración de catálogos en 3NF (100 sensores, 20 rutas, 20 estacionamientos) y ejecución en vivo de las tres preguntas de negocio relacionales (aforo por zona, horas pico de congestión y rutas críticas).
2. **Módulo MongoDB:** Visualización de telemetría IoT semiestructurada con arrays anidados, registro de alertas operativas clasificadas por severidad y sandbox interactivo de operaciones CRUD (`insertOne`, `find`, `updateOne`, `deleteOne`).
3. **Módulo Apache Spark:** Visualización interactiva de los diez análisis obligatorios con gráficos dinámicos de Plotly y código PySpark demostrable.
4. **Módulo Hadoop HDFS:** Árbol de navegación del Data Lake distribuido por capas de persistencia (`/crudo/`, `/depurado/`, `/analitica/`) y documentación del linaje del dato.

### B. Los Diez Análisis Analíticos de Apache Spark
1. **Ocupación Promedio de Parqueos por Zona Urbana:** Agregación porcentual sobre plazas ocupadas versus capacidad nominal.
2. **Horas Pico y Evolución de Congestión:** Curva horaria (0 a 23h) de aforo vehicular e impacto inverso en la velocidad media.
3. **Ranking de Rutas Viales de Mayor Aforo:** Arterias críticas clasificadas por volumen de tránsito diario y severidad de saturación.
4. **Detección de Eventos Críticos y Anomalías:** Frecuencia relativa de sobreocupación (>95%), colapso de velocidad (<10 km/h) y picos de AQI.
5. **Correlación Velocidad vs Calidad del Aire (AQI):** Relación empírica entre tráfico detenido y aumento de contaminantes atmosféricos.
6. **Composición del Parque Vehicular:** Distribución porcentual entre transporte comercial de carga y vehículos particulares.
7. **Tasa de Siniestralidad Vial por Cuadrante:** Mapeo geográfico de incidentes para asignación de recursos municipales.
8. **Auditoría de Capacidad vs Pico de Ocupación:** Validación de cumplimiento de restricciones físicas en la red de parqueos.
9. **Evolución Estacional de Emisiones de CO2:** Estimación de la huella de carbono anual por congestión.
10. **Disponibilidad Inmediata de Espacios:** Cálculo de probabilidad de aparcamiento libre por sector urbano.

### C. Linaje de Datos y Admisión de Archivos Parquet
Para comprobar la integración técnica sin requerir la ejecución completa del pipeline en cada arranque, la interfaz cuenta con detección automática de archivos binarios Apache Parquet depositados en:
```text
data_lake/analitica_spark/
├── q1_ocupacion_zona.parquet
├── q2_congestion_hora.parquet
├── ...
└── q10_plazas_libres.parquet
```
Cada gráfico despliega el sello formal `[SPARK LINEAGE]`, garantizando al evaluador la trazabilidad de procedencia del cálculo distribuido.

---

## 4. Instrucciones de Ejecución

Para iniciar la interfaz desde el contenedor de aplicación:
```bash
docker compose exec app streamlit run dashboard/app.py --server.address=0.0.0.0 --server.port=8501
```
Acceso en navegador: `http://localhost:8501`.
