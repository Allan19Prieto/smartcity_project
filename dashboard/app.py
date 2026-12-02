"""SmartCity Analytics - Interfaz Centralizada (Sprint 2).

Sistema de visualización y monitoreo urbano que unifica:
- PostgreSQL (Catálogos relacionales en Tercera Forma Normal)
- MongoDB (Telemetría IoT semiestructurada y eventos)
- Apache Spark (Procesamiento analítico distribuido)
- Hadoop HDFS (Data Lake distribuido y linaje de datos)
"""

import sys
from pathlib import Path

# Inclusión del directorio del dashboard en el path de módulos
dashboard_dir = Path(__file__).resolve().parent
if str(dashboard_dir) not in sys.path:
    sys.path.insert(0, str(dashboard_dir))

import streamlit as st

# Configuración inicial de la página
st.set_page_config(
    page_title="SmartCity Analytics | Panel Centralizado",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Tema visual: tarjetas, paleta y plantilla de gráficos
from services.tema import aplicar_tema

aplicar_tema()

# Importar submódulos del sistema
from modules import overview, postgres_module, mongo_module, spark_module, hdfs_module, benchmark_module
from services.filtros import barra_filtros

# Cada opción se dibuja solo cuando se elige: así un cambio de filtro no ejecuta las cinco secciones.
TECNOLOGIAS = {
    "PostgreSQL": postgres_module.render,
    "MongoDB": mongo_module.render,
    "Hadoop HDFS": hdfs_module.render,
    "Apache Spark": spark_module.render,
    "Rendimiento": benchmark_module.render,
    "Arquitectura": overview.render_arquitectura,
    "Ficha técnica": None,
}


def ficha_tecnica():
    st.header("Ficha Técnica de la Entrega (Sprint 2)")
    st.markdown(
        """
        ### Proyecto: SmartCity Analytics
        * **Institución:** Instituto Tecnológico de Costa Rica (TEC)
        * **Escuela:** Escuela de Ingeniería en Computadores
        * **Curso:** CE-3101 Bases de Datos — II Semestre 2026
        * **Equipo de Trabajo (RIC):**
          * Rodrigo Arce Bastos (2024115582)
          * Dylan Elizondo Picado (2023086320)
          * Allan Rubén Prieto Badilla (2021032988)
        * **Profesor:** Marco Rivera Meneses

        ---

        ### Justificación Técnica de la Etapa 7 (*Publicación e Interfaz*):
        > *"Guardar resultados y conectarlos al panel. Consultas por tecnología y gráfico con procedencia Spark demostrable."*

        La presente interfaz centralizada satisface dicho criterio a través de los siguientes componentes:
        1. **Panel único:** estado de los motores, indicadores, gráficos, mapa y tabla de detalle en una sola pantalla, con filtros globales de fecha, zona y tipo de sensor.
        2. **Consultas por tecnología:** se elige PostgreSQL, MongoDB, Hadoop HDFS o Apache Spark y se ejecutan sus consultas.
        3. **Trazabilidad y Linaje:** cada gráfico indica la tecnología de la que provienen sus datos.
        4. **Comprobación de Operaciones CRUD:** verificación de operaciones documentales en MongoDB (`insertOne`, `find`, `updateOne`, `deleteOne`).
        5. **Tolerancia a Desconexión:** si un motor no responde, el panel lo indica en lugar de fallar.
        """
    )


def main():
    with st.sidebar:
        st.title("SmartCity Analytics")
        st.caption("CE-3101 Bases de Datos | II Semestre 2026")
        st.markdown("**Equipo RIC** (Arce, Elizondo, Prieto)")
        st.divider()
        # Filtros globales del panel.
        filtros = barra_filtros()

        st.divider()
        st.caption("Tecnologías Integradas:")
        st.markdown(
            """
            <span class="tech-badge badge-pg">PostgreSQL 15</span>
            <span class="tech-badge badge-mg">MongoDB 6.0</span>
            <br/><br/>
            <span class="tech-badge badge-sp">Apache Spark 3.5</span>
            <span class="tech-badge badge-hd">Hadoop HDFS 3.2</span>
            """,
            unsafe_allow_html=True
        )

    # 1. Panel principal: todo en una sola pantalla.
    overview.render(filtros)

    # 2. Consultas obligatorias de cada tecnología, en la misma página.
    st.divider()
    st.header("Consultas por Tecnología")
    st.caption("Elige una tecnología para ejecutar sus consultas obligatorias. Estas secciones tienen sus propios controles.")
    eleccion = st.radio("Tecnología:", list(TECNOLOGIAS), horizontal=True, key="tecnologia",
                        label_visibility="collapsed")
    with st.container(border=True):
        (TECNOLOGIAS[eleccion] or ficha_tecnica)()


if __name__ == "__main__":
    main()
