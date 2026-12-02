"""Filtros globales del dashboard (fecha, zona y tipo de sensor) y KPI calculados con ellos.

Los filtros se muestran en la barra lateral y aplican a los indicadores y al mapa de
la Visión General. Las fechas se interpretan en la hora local de la ciudad.
"""

from datetime import date, datetime, time as dtime, timedelta
from typing import Optional
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

from config import MONGO_DB, MONGO_URI, TZ_CIUDAD
from services.db_service import execute_postgres_query

TZ = ZoneInfo(TZ_CIUDAD)


def _etiqueta_zona(zona: str, ciudad: str) -> str:
    if zona == ciudad:  # Estadísticas anuales de trafico.csv: una zona por ciudad.
        return zona
    if ciudad.startswith("Ubicación no informada"):
        return f"{zona} (parking.csv)"
    return f"{zona} ({ciudad})"


@st.cache_data(ttl=300, show_spinner=False)
def opciones_filtros() -> Optional[dict]:
    """Rango de fechas con datos, zonas con sensores y tipos de sensor. None si PostgreSQL no responde."""
    rango, ok, _ = execute_postgres_query("SELECT min(fecha_medicion) AS ini, max(fecha_medicion) AS fin FROM lecturas_limpias;")
    if not ok:
        return None
    zonas, _, _ = execute_postgres_query("""
        SELECT u.id_ubicacion, u.nombre_zona, c.nombre AS ciudad
        FROM ubicaciones u
        JOIN ciudades c ON c.id_ciudad = u.id_ciudad
        WHERE EXISTS (SELECT 1 FROM sensores s WHERE s.id_ubicacion = u.id_ubicacion)
        ORDER BY c.id_ciudad, u.id_ubicacion;
    """)
    tipos, _, _ = execute_postgres_query("SELECT id_tipo_sensor, nombre_tipo FROM tipos_sensor ORDER BY id_tipo_sensor;")
    ini, fin = rango.iloc[0]["ini"], rango.iloc[0]["fin"]
    hoy = datetime.now(TZ).date()
    return {
        "fecha_min": pd.Timestamp(ini).tz_convert(TZ).date() if pd.notna(ini) else hoy,
        "fecha_max": pd.Timestamp(fin).tz_convert(TZ).date() if pd.notna(fin) else hoy,
        "zonas": {int(r.id_ubicacion): _etiqueta_zona(r.nombre_zona, r.ciudad) for r in zonas.itertuples()},
        "tipos": {int(r.id_tipo_sensor): r.nombre_tipo for r in tipos.itertuples()},
    }


def barra_filtros() -> Optional[dict]:
    """Dibuja los filtros en la barra lateral y devuelve la selección."""
    opciones = opciones_filtros()
    st.subheader("Filtros")
    if opciones is None:
        st.caption("Sin conexión a PostgreSQL: filtros no disponibles.")
        return None

    # Por defecto, los últimos 30 días con datos: el panel carga rápido y las tasas reflejan
    # la operación reciente. Todo el período (desde 2015 por los CSV) tarda varios segundos.
    inicio_defecto = max(opciones["fecha_min"], opciones["fecha_max"] - timedelta(days=29))
    rango = st.date_input(
        "Rango de fechas (hora local):",
        value=(inicio_defecto, opciones["fecha_max"]),
        min_value=opciones["fecha_min"], max_value=opciones["fecha_max"],
        key="filtro_fechas",
    )
    # Mientras se elige el rango, el control devuelve una sola fecha.
    if isinstance(rango, (tuple, list)):
        ini, fin = (rango[0], rango[-1]) if rango else (opciones["fecha_min"], opciones["fecha_max"])
    else:
        ini = fin = rango

    zonas = st.multiselect("Zonas:", options=list(opciones["zonas"]), format_func=opciones["zonas"].get,
                           placeholder="Todas las zonas", key="filtro_zonas")
    tipos = st.multiselect("Tipo de sensor:", options=list(opciones["tipos"]), format_func=opciones["tipos"].get,
                           placeholder="Todos los tipos", key="filtro_tipos")
    st.caption("Aplican a todo el panel principal. Por defecto se muestran los últimos 30 días con datos.")
    return {"ini": ini, "fin": fin, "zonas": tuple(sorted(zonas)), "tipos": tuple(sorted(tipos)),
            "etiquetas_zonas": [opciones["zonas"][z] for z in zonas],
            "etiquetas_tipos": [opciones["tipos"][t] for t in tipos]}


def _limites(ini: date, fin: date):
    """Del primer instante de `ini` al último de `fin`, en hora local."""
    return datetime.combine(ini, dtime.min, TZ), datetime.combine(fin + timedelta(days=1), dtime.min, TZ)


@st.cache_data(ttl=120, show_spinner="Calculando indicadores...")
def kpis_filtrados(ini: date, fin: date, zonas: tuple, tipos: tuple) -> Optional[dict]:
    """KPI del período y las zonas/tipos elegidos. Tupla vacía = sin filtro. None si PostgreSQL no responde."""
    desde, hasta = _limites(ini, fin)
    p = {"desde": desde, "hasta": hasta, "zonas": list(zonas), "tipos": list(tipos),
         "todas_zonas": not zonas, "todos_tipos": not tipos}
    filtro_sensor = """(%(todas_zonas)s OR s.id_ubicacion = ANY(%(zonas)s))
                   AND (%(todos_tipos)s OR s.id_tipo_sensor = ANY(%(tipos)s))"""
    filtro_lectura = f"""l.fecha_medicion >= %(desde)s AND l.fecha_medicion < %(hasta)s AND {filtro_sensor}"""

    sensores, ok, _ = execute_postgres_query(f"""
        SELECT COUNT(*) AS total,
               COUNT(*) FILTER (WHERE estado_administrativo = 'activo') AS activos,
               COUNT(*) FILTER (WHERE estado_administrativo = 'inactivo') AS inactivos
        FROM sensores s WHERE {filtro_sensor};
    """, p)
    if not ok:
        return None
    lecturas, _, _ = execute_postgres_query(f"""
        SELECT COUNT(*) AS lecturas, MIN(l.fecha_medicion) AS primera, MAX(l.fecha_medicion) AS ultima
        FROM lecturas_limpias l JOIN sensores s ON s.id_sensor = l.id_sensor
        WHERE {filtro_lectura};
    """, p)
    variables, _, _ = execute_postgres_query(f"""
        SELECT v.codigo_variable, COUNT(*) AS n, SUM(m.valor) AS suma, AVG(m.valor) AS promedio
        FROM mediciones_limpias m
        JOIN lecturas_limpias l ON l.id_lectura = m.id_lectura
        JOIN sensores s ON s.id_sensor = l.id_sensor
        JOIN variables_medicion v ON v.id_variable = m.id_variable
        WHERE {filtro_lectura}
        GROUP BY v.codigo_variable;
    """, p)
    congestion, _, _ = execute_postgres_query(f"""
        SELECT COUNT(*) AS lecturas_trafico, COUNT(*) FILTER (WHERE nc.codigo = 'alta') AS alta
        FROM lecturas_trafico lt
        JOIN lecturas_limpias l ON l.id_lectura = lt.id_lectura
        JOIN sensores s ON s.id_sensor = l.id_sensor
        JOIN niveles_congestion nc ON nc.id_nivel = lt.id_nivel
        WHERE {filtro_lectura};
    """, p)

    por_var = variables.set_index("codigo_variable") if not variables.empty else pd.DataFrame()

    def valor(codigo, columna):
        if codigo in por_var.index and pd.notna(por_var.loc[codigo, columna]):
            return float(por_var.loc[codigo, columna])
        return None

    fila = lecturas.iloc[0]
    n_lecturas = int(fila["lecturas"])
    # Las tasas usan el tramo del período que tiene datos, para no diluirlas con días vacíos.
    segundos = None
    if n_lecturas and pd.notna(fila["primera"]):
        segundos = max((pd.Timestamp(fila["ultima"]) - pd.Timestamp(fila["primera"])).total_seconds(), 60.0)
    capacidad, ocupacion = valor("capacidad", "suma"), valor("ocupacion", "suma")
    trafico = congestion.iloc[0] if not congestion.empty else None

    mongo = _conteos_mongo(desde, hasta, zonas, tipos)
    s = sensores.iloc[0]
    return {
        "sensores": int(s["total"]), "activos": int(s["activos"]), "inactivos": int(s["inactivos"]),
        "lecturas": n_lecturas,
        "mediciones": int(por_var["n"].sum()) if not por_var.empty else 0,
        "lecturas_por_dia": n_lecturas / (segundos / 86400) if segundos else None,
        "lecturas_por_hora": n_lecturas / (segundos / 3600) if segundos else None,
        "lecturas_por_segundo": n_lecturas / segundos if segundos else None,
        "vehiculos": valor("vehiculos", "suma"),
        "velocidad": valor("velocidad_media", "promedio"),
        "congestion_alta_pct": (100 * trafico["alta"] / trafico["lecturas_trafico"])
                               if trafico is not None and trafico["lecturas_trafico"] else None,
        "ocupacion_pct": 100 * ocupacion / capacidad if capacidad and ocupacion is not None else None,
        **mongo,
    }


def _conteos_mongo(desde, hasta, zonas: tuple, tipos: tuple) -> dict:
    """Alertas e incidentes con los mismos filtros. None si MongoDB no responde."""
    try:
        from pymongo import MongoClient
        client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=1500)
        db = client[MONGO_DB]
        filtro_alertas = {"fecha_emision": {"$gte": desde, "$lt": hasta}}
        filtro_incidentes = {"fecha_inicio": {"$gte": desde, "$lt": hasta}}
        if zonas:
            filtro_alertas["contexto.id_ubicacion"] = {"$in": list(zonas)}
            filtro_incidentes["contexto.id_ubicacion"] = {"$in": list(zonas)}
        if tipos:
            filtro_alertas["contexto.id_tipo_sensor"] = {"$in": list(tipos)}
        resultado = {
            "alertas": db.alertas.count_documents(filtro_alertas),
            # Los incidentes no guardan el tipo de sensor: solo se filtran por fecha y zona.
            "incidentes": db.incidentes.count_documents(filtro_incidentes),
        }
        client.close()
        return resultado
    except Exception:
        return {"alertas": None, "incidentes": None}


# ---------------------------------------------------------------------------
# Datos de los gráficos y la tabla del panel principal (mismos filtros que los KPI)
# ---------------------------------------------------------------------------

VARIABLES_GRAFICO = {
    "velocidad_media": "Velocidad media (km/h)",
    "vehiculos": "Vehículos detectados",
    "ocupacion": "Ocupación (plazas)",
}


def _parametros(ini: date, fin: date, zonas: tuple, tipos: tuple) -> dict:
    desde, hasta = _limites(ini, fin)
    return {"desde": desde, "hasta": hasta, "zonas": list(zonas), "tipos": list(tipos),
            "todas_zonas": not zonas, "todos_tipos": not tipos, "tz": TZ_CIUDAD}


_FILTRO = """l.fecha_medicion >= %(desde)s AND l.fecha_medicion < %(hasta)s
             AND (%(todas_zonas)s OR s.id_ubicacion = ANY(%(zonas)s))
             AND (%(todos_tipos)s OR s.id_tipo_sensor = ANY(%(tipos)s))"""


@st.cache_data(ttl=120, show_spinner=False)
def serie_temporal(ini: date, fin: date, zonas: tuple, tipos: tuple, variable: str) -> pd.DataFrame:
    """Promedio diario (hora local) de una variable."""
    p = {**_parametros(ini, fin, zonas, tipos), "variable": variable}
    df, _, _ = execute_postgres_query(f"""
        SELECT (l.fecha_medicion AT TIME ZONE %(tz)s)::date AS dia,
               AVG(m.valor)::float AS promedio, COUNT(*) AS mediciones
        FROM mediciones_limpias m
        JOIN lecturas_limpias l ON l.id_lectura = m.id_lectura
        JOIN sensores s ON s.id_sensor = l.id_sensor
        JOIN variables_medicion v ON v.id_variable = m.id_variable
        WHERE v.codigo_variable = %(variable)s AND {_FILTRO}
        GROUP BY 1 ORDER BY 1;
    """, p)
    return df


@st.cache_data(ttl=120, show_spinner=False)
def comparativa_zonas(ini: date, fin: date, zonas: tuple, tipos: tuple, variable: str) -> pd.DataFrame:
    """Promedio de una variable por zona (las 20 con más mediciones)."""
    p = {**_parametros(ini, fin, zonas, tipos), "variable": variable}
    df, _, _ = execute_postgres_query(f"""
        SELECT u.nombre_zona AS zona, AVG(m.valor)::float AS promedio, COUNT(*) AS mediciones
        FROM mediciones_limpias m
        JOIN lecturas_limpias l ON l.id_lectura = m.id_lectura
        JOIN sensores s ON s.id_sensor = l.id_sensor
        JOIN ubicaciones u ON u.id_ubicacion = s.id_ubicacion
        JOIN variables_medicion v ON v.id_variable = m.id_variable
        WHERE v.codigo_variable = %(variable)s AND {_FILTRO}
        GROUP BY u.nombre_zona
        ORDER BY mediciones DESC
        LIMIT 20;
    """, p)
    return df.sort_values("promedio", ascending=False) if not df.empty else df


@st.cache_data(ttl=120, show_spinner=False)
def lecturas_por_tipo(ini: date, fin: date, zonas: tuple, tipos: tuple) -> pd.DataFrame:
    """Lecturas por tipo de sensor."""
    df, _, _ = execute_postgres_query(f"""
        SELECT t.nombre_tipo AS tipo, COUNT(*) AS lecturas
        FROM lecturas_limpias l
        JOIN sensores s ON s.id_sensor = l.id_sensor
        JOIN tipos_sensor t ON t.id_tipo_sensor = s.id_tipo_sensor
        WHERE {_FILTRO}
        GROUP BY t.nombre_tipo ORDER BY lecturas DESC;
    """, _parametros(ini, fin, zonas, tipos))
    return df


@st.cache_data(ttl=120, show_spinner=False)
def tabla_detalle(ini: date, fin: date, zonas: tuple, tipos: tuple, limite: int = 1000) -> pd.DataFrame:
    """Últimas lecturas con sus mediciones (para explorar con búsqueda)."""
    p = {**_parametros(ini, fin, zonas, tipos), "limite": limite}
    df, _, _ = execute_postgres_query(f"""
        SELECT to_char(l.fecha_medicion AT TIME ZONE %(tz)s, 'YYYY-MM-DD HH24:MI') AS fecha_local,
               s.codigo_sensor AS sensor, t.nombre_tipo AS tipo, u.nombre_zona AS zona,
               f.nombre AS fuente, l.calidad,
               (SELECT string_agg(v.codigo_variable || ' = ' || trim(to_char(m.valor, 'FM999999990.##')), ' · '
                                  ORDER BY v.codigo_variable)
                FROM mediciones_limpias m JOIN variables_medicion v ON v.id_variable = m.id_variable
                WHERE m.id_lectura = l.id_lectura) AS mediciones
        FROM lecturas_limpias l
        JOIN sensores s ON s.id_sensor = l.id_sensor
        JOIN tipos_sensor t ON t.id_tipo_sensor = s.id_tipo_sensor
        JOIN ubicaciones u ON u.id_ubicacion = s.id_ubicacion
        JOIN fuentes_datos f ON f.id_fuente = l.id_fuente
        WHERE {_FILTRO}
        ORDER BY l.fecha_medicion DESC
        LIMIT %(limite)s;
    """, p)
    return df
