# 🏙️ SmartCity Analytics - Entorno y Arquitectura de Datos
**CE-3191: Bases de Datos** | Escuela de Ingeniería en Computadores | TEC

---

## 📋 Contenido
1. [Descripción de la Arquitectura](#1-descripción-de-la-arquitectura)
2. [Requisitos del Sistema](#2-requisitos-del-sistema)
3. [¿Por qué este entorno? (¿Por qué no instalar todo directo en Windows?)](#3-por-qué-este-entorno-por-qué-no-instalar-todo-directo-en-windows)
4. [Guía de Instalación Paso a Paso (Windows 11)](#4-guía-de-instalación-paso-a-paso-windows-11)
5. [Matriz de Accesos, URLs y Credenciales](#5-matriz-de-accesos-urls-y-credenciales)
6. [Flujo de Trabajo Diario con Dev Containers](#6-flujo-de-trabajo-diario-con-dev-containers)
7. [Validación con la Mini Demo (demos/mini_demo.py)](#7-validación-con-la-mini-demo-minidemopy)
8. [Problemas Comunes y Soluciones](#8-problemas-comunes-y-soluciones)

---

## 1. Descripción de la Arquitectura

El objetivo del proyecto es simular el ecosistema de datos de una Ciudad Inteligente. Cada una de las 4 tecnologías se eligió para resolver un problema específico del flujo de datos:

* **PostgreSQL (Datos estructurados):** Guarda los datos maestros con integridad referencial (tablas de catálogo de sensores, zonas, distritos y entidades responsables).
* **MongoDB (Datos semiestructurados):** Recibe los eventos y telemetría de sensores IoT en formato JSON (mediciones dinámicas de contaminantes como PM2.5, CO₂, flujo vehicular y alertas).
* **Apache Hadoop HDFS (Almacenamiento distribuido):** Repositorio para guardar históricos masivos y reportes consolidados en archivos planos (CSV/Parquet), asegurando tolerancia a fallos mediante replicación en bloques.
* **Apache Spark (Procesamiento distribuido en memoria):** Realiza el cruce de datos (JOIN entre los datos de Postgres y Mongo), filtrados, promedios por zona y detección de anomalías.
* **Interfaces Gráficas y Streamlit:** Herramientas web para administrar los datos (pgAdmin, Mongo Express) y el dashboard final para presentar los indicadores requeridos.

---

## 2. Requisitos del Sistema

* **Sistema Operativo:** Windows 11 (Home, Pro o Enterprise) con soporte de virtualización habilitado.
* **Procesador:** CPU x86_64 con virtualización por hardware (VT-x o AMD-V).
* **Memoria RAM:** Mínimo 8 GB (16 GB recomendado para correr el clúster con soltura).
* **Almacenamiento:** Mínimo 15-20 GB libres (para imágenes de Docker y volúmenes de datos).

---

## 3. ¿Por qué este entorno? (¿Por qué no instalar todo directo en Windows?)

Antes de ponerse a instalar WSL y Docker, la pregunta obligatoria es: **¿por qué no simplemente descargar los instaladores normales de Postgres, Mongo, Hadoop y Spark en Windows y ahorrarse todo esto?**

La respuesta corta es que hacerlo directo en Windows es una pésima idea para este tipo de proyecto:

1. **Hadoop y Spark en Windows son un dolor de cabeza:** No existen como programas nativos para Windows. Para correr Hadoop en Windows hay que buscar parches de terceros (`winutils.exe`), configurar variables de entorno a mano (`HADOOP_HOME`, `JAVA_HOME`), y lidiar con errores constantes de permisos de carpetas estilo Linux.
2. **Conflictos con versiones de Java:** Spark y Hadoop son muy quisquillosos con la versión de Java (normalmente piden Java 8, 11 o 17). Si ya tienes otra versión de Java instalada en tu máquina para otros cursos o IDEs, te va a desconfigurar el entorno.
3. **Consumo de memoria en segundo plano:** Si instalas PostgreSQL y MongoDB con el instalador de Windows, te van a dejar servicios corriendo en segundo plano que gastan RAM todo el día, incluso cuando no estés tocando este proyecto. Con Docker, todo el clúster se enciende cuando vas a trabajar y se apaga por completo cuando terminas.
4. **Evitar el clásico "en mi compu sí compila":** Si cada uno del grupo instala las cosas por su cuenta en Windows, uno va a tener problemas de versiones, otro de puertos y otro de librerías. Con **Docker + Dev Containers**, todos usamos exactamente la misma versión de Linux, Python, Java y bases de datos con un solo clic.

---

## 4. Guía de Instalación Paso a Paso (Windows 11)

### Paso 1: Habilitar Virtualización y WSL 2
1. Abrir **PowerShell como Administrador** y correr:
   ```powershell
   wsl --install
   ```
2. Reiniciar la computadora cuando lo pida.
3. Al encender, Ubuntu se abrirá solo y te pedirá definir un usuario y contraseña para Linux (guárdalos bien).
4. *Si sale error de virtualización deshabilitada:*
   - Reiniciar la compu y entrar a la BIOS/UEFI (usualmente tecla F2, Supr o F10).
   - En procesadores Intel: habilitar **Intel Virtualization Technology (VT-x)**.
   - En procesadores AMD: habilitar **SVM Mode**.
   - En PowerShell (Administrador), activar las funciones de Windows:
     ```powershell
     dism.exe /online /enable-feature /featurename:VirtualMachinePlatform /all /norestart
     ```
   - Reiniciar de nuevo.

### Paso 2: Instalar y configurar Docker Desktop
1. Descargar e instalar [Docker Desktop](https://www.docker.com/products/docker-desktop/).
2. Asegurarse de que durante la instalación esté marcada la casilla **Use WSL 2 instead of Hyper-V**.
3. Abrir Docker Desktop, entrar a la configuración (**Settings ⚙️**) y verificar:
   - En **General:** que esté activo *Use the WSL 2 based engine*.
   - En **Resources > WSL Integration:** que esté activo el switch principal y la casilla de **Ubuntu**.
   - Darle a *Apply & restart*.
4. Para que Windows reconozca el comando `docker` en cualquier terminal, abrir PowerShell (Administrador) y correr:
   ```powershell
   [Environment]::SetEnvironmentVariable("Path", $env:Path + ";C:\Program Files\Docker\Docker\resources\bin", [EnvironmentVariableTarget]::Machine)
   ```

### Paso 3: Extensiones de VS Code
1. Tener instalado [Visual Studio Code](https://code.visualstudio.com/).
2. En la pestaña de extensiones, instalar **Dev Containers** (de Microsoft).

---

## 5. Matriz de Accesos, URLs y Credenciales

Una vez que Docker está corriendo, todos los paneles están accesibles desde el navegador de Windows:

| Servicio | URL Local | Usuario | Contraseña | Notas de Uso |
| :--- | :--- | :--- | :--- | :--- |
| **🍃 Mongo Express** | [http://localhost:8081](http://localhost:8081) | `admin` | `pass` | Panel visual para explorar colecciones y documentos JSON. |
| **🐘 pgAdmin 4** | [http://localhost:5050](http://localhost:5050) | `admin@smartcity.com` | `password123` | Administrador visual de PostgreSQL. Ver registro abajo. |
| **🐘 Hadoop NameNode** | [http://localhost:9870](http://localhost:9870) | *No requiere* | *No requiere* | Explorador HDFS en *Utilities > Browse the file system*. |
| **⚡ Spark Master UI** | [http://localhost:8080](http://localhost:8080) | *No requiere* | *No requiere* | Monitoreo de memoria, workers y jobs de Spark. |
| **📊 Streamlit Dashboard**| [http://localhost:8501](http://localhost:8501) | *No requiere* | *No requiere* | Dashboard interactivo al correr la aplicación web. |

### Cómo vincular pgAdmin con PostgreSQL (solo se hace una vez):
1. Entrar a [http://localhost:5050](http://localhost:5050) e iniciar sesión con las credenciales de la tabla.
2. En el menú izquierdo, dar clic derecho en **Servers** > **Register** > **Server...**
3. En la pestaña **General**, poner de nombre: `SmartCity`
4. En la pestaña **Connection**, llenar exactamente estos datos:
   * **Host name/address:** `postgres` *(usar la palabra `postgres`, no localhost)*
   * **Port:** `5432`
   * **Maintenance database:** `smartcity_db`
   * **Username:** `admin`
   * **Password:** `password123`
5. Clic en **Save**. Ahora las tablas se pueden explorar en `Databases > smartcity_db > Schemas > public > Tables`.

---

## 6. Flujo de Trabajo Diario con Dev Containers

No hay que instalar Python, Java ni librerías en Windows. El contenedor ya tiene todo preconfigurado:

1. Abrir **Docker Desktop**.
2. Abrir la carpeta del proyecto en **VS Code**.
3. Presionar **`F1`** y seleccionar:  
   👉 **`Dev Containers: Reopen in Container`**
4. VS Code cargará el contenedor. La terminal que se abre dentro ya tiene Python, PySpark, Java 17, `pandas` y las conexiones listas para empezar a programar.

---

## 7. Validación con la Mini Demo (`demos/mini_demo.py`)

Para probar que las 4 tecnologías se comunican bien entre sí, el script de prueba está en la carpeta demos: `demos/mini_demo.py`.

### Ejecución
En la terminal de VS Code (dentro del contenedor):
```bash
python demos/mini_demo.py
```

### ¿Qué hace la prueba?
1. **PostgreSQL:** Crea la tabla de catálogo de sensores y guarda zonas de prueba.
2. **MongoDB:** Inserta un lote de telemetría IoT en JSON con mediciones de contaminantes (`pm25`, `co2`) y alertas.
3. **Apache Spark:** Lee ambas fuentes en memoria, hace un **INNER JOIN** entre el catálogo y la telemetría, y calcula los promedios de contaminación por zona.
4. **Hadoop HDFS:** Spark guarda la tabla resultante como un archivo CSV particionado directamente en HDFS bajo:  
   `hdfs://namenode:9000/historico_smartcity/resumen_contaminacion`

### Verificación del resultado en Hadoop
* **En el navegador:** Entrar a [http://localhost:9870/explorer.html#/historico_smartcity/resumen_contaminacion](http://localhost:9870/explorer.html#/historico_smartcity/resumen_contaminacion) para ver el archivo `part-00000-...csv`.
* **En la terminal:**
  ```bash
  curl -L -s "http://namenode:9870/webhdfs/v1/historico_smartcity/resumen_contaminacion/part-00000*.csv?op=OPEN"
  ```

---

### Sprint 1: PostgreSQL y MongoDB

La población inicial y la generación de datos son pasos separados.

**Opción rápida (Windows):** con Docker Desktop encendido, abrir con doble clic `scripts/ejecutar_sprint1.bat`. El menú permite ejecutar todo en orden o cada paso por separado, sin escribir los comandos. La opción 8 borra los datos de PostgreSQL y MongoDB para empezar de cero, y pide escribir `BORRAR` para confirmar.

**Opción manual:** ejecutar en este orden desde una terminal del Dev Container:

| Paso | Comando | Qué hace |
| :--- | :--- | :--- |
| 1 | `python poblacion_inicial.py` | Crea el esquema e inserta **solo los datos semilla (maestros)**: categorías, tipos de sensor, variables, zonas, sensores, etc. No genera lecturas ni mediciones. |
| 2 | `python carga_sintetica.py` | Simula el sistema en uso: lee los datos semilla y genera lecturas, mediciones, eventos, alertas e incidentes. |
| 3 | `python carga_csv.py` | Opcional: importa los históricos de `dataset/` y registra sus propias fuentes, zonas y sensores. |
| 4 | `python sprint1.py` | Ejecuta las consultas y compara los conteos. **No carga datos.** |

* Los datos semilla están en `sql/002_datos_semilla.sql`. También se puede ejecutar desde pgAdmin, después de `sql/001_schema.sql`.
* La cantidad predeterminada del paso 2 genera unos **700 MB de documentos en MongoDB**, sin comprimir ni contar índices. Para una prueba rápida: `python carga_sintetica.py --cantidad 5000`.
* `--cantidad` es el total deseado, no un incremento. Los pasos se pueden repetir sin duplicar datos. Usar una cantidad menor no borra las lecturas existentes.
* Si se agregan o cambian sensores que participan en la simulación, el generador puede detenerse para no dejar datos distintos en PostgreSQL y MongoDB. En ese caso, los datos se deben generar en bases vacías.

### Sprint 2: Data Lake (HDFS), Apache Spark y Panel Centralizado (Streamlit)

Para ejecutar **todo el flujo desde cero con un solo comando** (esquema + datos semilla + CSVs + carga sintética + ingesta a HDFS + ETL Spark + 10 análisis Spark + reporte de tamaño en MB/GB):
```bash
python ejecutar_todo.py
```

Si deseas correr los pasos de Big Data por separado (después del Sprint 1):
```bash
# 1. Subir datos históricos (PostgreSQL, MongoDB y CSVs) a HDFS
python hadoop/exportar_e_ingestar_hdfs.py

# 2. Limpieza distribuida en Spark -> Parquet en HDFS (/historico_smartcity/depurado/)
python spark/etl_depurado.py

# 3. 10 análisis Spark + Parquet + Benchmark real
python spark/analitica_spark.py

# 4. Ver tamaño total de datos en MB / GB por motor
python scripts/tamano_datos.py
```

Para iniciar la interfaz centralizada de monitoreo urbano desde PowerShell en la raíz del proyecto:
```powershell
docker compose exec app streamlit run dashboard/app.py --server.address=0.0.0.0 --server.port=8501
```
Acceso desde el navegador web:  
👉 **[http://localhost:8501](http://localhost:8501)** *(Spark Worker UI disponible también en [http://localhost:8082](http://localhost:8082))*

La plataforma unifica de manera interactiva:
* **PostgreSQL:** Catálogos normalizados bajo 3NF (zonas reales de Costa Rica e instituciones como MOPT, COSEVI, MINAE) y consultas SQL avanzadas (CTEs, Window Functions, dos vistas y procedimientos).
* **MongoDB:** Visualización de telemetría IoT semiestructurada, registro de alertas y sandbox interactivo CRUD (`insertOne`, `find`/`findOne`, `updateOne`, `deleteOne`).
* **Apache Spark:** Presentación analítica de los diez indicadores urbanos obligatorios con linaje técnico demostrable (`[SPARK LINEAGE]`) a partir de archivos Apache Parquet reales (`data_lake/analitica_spark/`), más benchmark medido contra PostgreSQL.
* **Hadoop HDFS:** Explorador recursivo del Data Lake distribuido (`/historico_smartcity/crudo/`, `/depurado/`, `/analitica/`), scripts `hdfs dfs` y job MapReduce en `hadoop/mapreduce/`.


## 8. Problemas Comunes y Soluciones

### 1. `bash: docker: command not found` en la terminal de VS Code
* **Por qué pasa:** Estás corriendo comandos dentro del Dev Container. Los contenedores no tienen acceso al Docker de tu sistema.
* **Solución:** Si necesitas reconstruir el contenedor, presiona `F1` y dale a **`Dev Containers: Rebuild Container`**. Si necesitas correr comandos de Docker en consola, hazlo desde una terminal de PowerShell normal en Windows.

### 2. Error al intentar descargar archivos en la web de Hadoop (`DNS_PROBE_FINISHED_NXDOMAIN`)
* **Por qué pasa:** Cuando das clic en "Download" en la interfaz de Hadoop (`localhost:9870`), el NameNode redirige al navegador al DataNode usando su ID interno de contenedor (tipo `50f04cc86ee6:9864`). Como tu Windows no conoce ese nombre interno de Docker, el navegador da error de DNS.
* **Solución:** El archivo sí está bien guardado. Para leer los datos se hace por medio de Spark, con el comando `curl` indicado arriba, o con la opción *"Head the file"* de la web de Hadoop.

### 3. Mongo Express pide usuario y contraseña
* **Por qué pasa:** Viene con autenticación básica activa por defecto.
* **Solución:** Poner usuario **`admin`** y contraseña **`pass`** *(no poner password123 ahí)*.

### 4. Error de Java al correr PySpark (`JAVA_HOME is not set` o `Java gateway exited`)
* **Por qué pasa:** PySpark ocupa Java para levantar el motor de procesamiento en memoria.
* **Solución:** La configuración de `.devcontainer/devcontainer.json` ya instala Java 17 automáticamente. Si por alguna razón te sale este error, presiona `F1` y dale a **`Dev Containers: Rebuild Container`** para refrescar el entorno.

### 5. pgAdmin no conecta a la base de datos
* **Por qué pasa:** En el campo *Host name/address* se puso `localhost` en lugar de `postgres`.
* **Solución:** Poner siempre **`postgres`**. Como pgAdmin corre dentro de Docker, `postgres` es el nombre con el que se encuentran dentro de la red del clúster.

## Consultas directas y evidencias del Sprint 1

### PostgreSQL en pgAdmin
1. Abre `http://localhost:5050` y conecta al servidor `SmartCity`.
2. Selecciona `smartcity_db` y abre **Tools > Query Tool**.
3. Abre `sql/consultas.sql`, selecciona una consulta y presiona **F5**.
4. Captura la consulta y el panel **Data Output** con el resultado.

### MongoDB (Consola Interactiva mongosh y Mongo Express)

#### 1. Consola interactiva nativa (mongosh)
Para entrar a la terminal de comandos interactiva de MongoDB y ejecutar consultas directamente (equivalente a `psql` en Postgres):
```powershell
docker exec -it smartcity-sprint1-mongodb-1 mongosh -u admin -p password123 --authenticationDatabase admin smartcity_db
```
*(Aparecerá el prompt `smartcity_db>`. Desde ahí puedes escribir consultas directamente, por ejemplo: `db.eventos.find({ severidad: "critico" }).limit(3)` o `db.lecturas.find({ id_sensor: 1 }).limit(3)`. Para salir escribe `exit`).*

#### 2. Ejecutar todas las consultas obligatorias del Sprint 1 en bloque
Para correr el script con las 10 consultas del Aggregation Framework y pruebas de CRUD e imprimir todos los resultados formateados en consola:
```powershell
docker exec -it smartcity-sprint1-mongodb-1 mongosh -u admin -p password123 --authenticationDatabase admin smartcity_db --file /scripts/consultas.js
```

#### 3. Interfaz gráfica web (Mongo Express)
- Entrar a [http://localhost:8081](http://localhost:8081) (Usuario: `admin` / Contraseña: `pass`).
- Clic en `smartcity_db`.
- Para buscar visualmente en cualquier colección (`lecturas`, `eventos`, `alertas`, `incidentes`, `crud_demo`):
  1. Clic en el botón **`View`** de la colección.
  2. Clic en la pestaña **`Advanced`**.
  3. En el cajón **`Query`** se escribe el filtro JSON (ej: `{ "id_sensor": 1 }` o `{ "severidad": "critico" }`).
  4. Clic en **`Find`**.

#### 4. Equivalencias rápidas SQL ⇄ MongoDB
| Operación SQL | Equivalente en MongoDB |
| :--- | :--- |
| `SELECT * FROM lecturas` | `db.lecturas.find()` |
| `WHERE id_sensor = 1` | `db.lecturas.find({ id_sensor: 1 })` |
| `ORDER BY fecha_medicion DESC` | `.sort({ fecha_medicion: -1 })` |
| `LIMIT 5` | `.limit(5)` |
| `SELECT COUNT(*) FROM alertas` | `db.alertas.countDocuments()` |
| `GROUP BY zona, AVG(valor)` | `db.lecturas.aggregate([{ $unwind: "$mediciones" }, { $group: { _id: "$contexto.id_ubicacion", prom: { $avg: "$mediciones.valor" } } }])` |
| `INSERT INTO ...` | `db.coleccion.insertOne({ ... })` |
| `UPDATE ... SET ...` | `db.coleccion.updateOne({ filtro }, { $set: { campo: nuevo_valor } })` |
| `DELETE FROM ... WHERE ...` | `db.coleccion.deleteOne({ filtro })` |
