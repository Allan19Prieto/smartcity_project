# Fuentes y datos

## Fuentes integradas en el proyecto

| Fuente | Dataset | Uso | Estado actual |
| :--- | :--- | :--- | :--- |
| [IoTDataset / Kaggle (Birmingham Parking)](https://iotdataset.com/topic/smart-city) | `dataset/parking.csv` | Ocupación y capacidad de estacionamientos | **Integrado** mediante `carga_csv.py` (35,501 registros válidos + 385 anomalías conservadas en `raw`). |
| [Kaggle (Multi-City Traffic)](https://www.kaggle.com/datasets/) | `dataset/trafico.csv` | Aforo vehicular, velocidad media, AQI y accidentes | **Integrado** mediante `carga_csv.py` (300 registros multi-ciudad). |
| Generador Sintético SmartCity (`carga_sintetica.py`) | Telemetría IoT con perfiles por zona/hora | Escalamiento masivo en PostgreSQL, MongoDB, HDFS y Spark | **Integrado** (550,000+ lecturas, 1.17M+ mediciones, 5,500 eventos/alertas). |
| [CityPulse](http://iot.ee.surrey.ac.uk:8080/datasets.html) / [ISONE Energy](https://www.kaggle.com/datasets/datasetengineer/isone-smart-city-energy-dataset) | Variables ambientales y energía | Referencia de ampliación futura | No cargados; variables ambientales cubiertas en el catálogo `variables_medicion`. |

## Contrato común implementado

Todos los flujos (`carga_csv.py`, `carga_sintetica.py`, `hadoop/exportar_e_ingestar_hdfs.py` y `spark/etl_depurado.py`) respetan el contrato unificado entre motores:

- Identificador estable de sensor (`id_sensor` / `codigo_sensor`) y clave de origen (`id_fuente`, `clave_origen`).
- Zonas geográficas de la Gran Área Metropolitana de Costa Rica (`ubicaciones`) con latitud/longitud reales.
- Fechas normalizadas en UTC (`fecha_medicion` y `fecha_recepcion`).
- Variables y unidades canónicas (`capacidad`, `ocupacion`, `velocidad_media`, `vehiculos`, `temperatura`, `aqi`).
- Trazabilidad cruzada mediante `lecturas_limpias.id_documento_mongo` y exportación hacia `/historico_smartcity/crudo/` en HDFS.
