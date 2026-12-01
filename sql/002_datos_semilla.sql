-- SmartCity Analytics: población inicial (datos semilla / datos maestros).
-- Ejecutar después de 001_schema.sql. También: python poblacion_inicial.py
--
-- Este script SOLO inserta datos maestros: lo que debe existir antes de usar el
-- sistema. NO inserta datos transaccionales (lecturas_limpias, mediciones_limpias,
-- lecturas_parking, lecturas_trafico): esos se generan con el sistema en uso.
--
-- Es idempotente: DO NOTHING evita duplicados y no sobrescribe cambios posteriores.

BEGIN;

-- 1. Clasificación de sensores
INSERT INTO categorias_sensor (id_categoria, nombre_categoria) VALUES
    (1, 'Movilidad'),
    (2, 'Ambiente')
ON CONFLICT (id_categoria) DO NOTHING;

INSERT INTO tipos_sensor (id_tipo_sensor, nombre_tipo, id_categoria) VALUES
    (1, 'Estacionamiento', 1),
    (2, 'Tráfico', 1),
    (3, 'Ambiental', 2)
ON CONFLICT (id_tipo_sensor) DO NOTHING;

-- 2. Variables y cuáles puede medir cada tipo de sensor
INSERT INTO variables_medicion
    (id_variable, codigo_variable, nombre, definicion, unidad, criterio_agregacion) VALUES
    (1, 'capacidad', 'Capacidad', 'Capacidad total', 'plazas', 'max'),
    (2, 'ocupacion', 'Ocupación', 'Plazas ocupadas', 'plazas', 'avg'),
    (3, 'velocidad_media', 'Velocidad media', 'Velocidad del flujo', 'km/h', 'avg'),
    (4, 'vehiculos', 'Vehículos', 'Vehículos detectados', 'vehículos', 'sum'),
    (5, 'temperatura', 'Temperatura', 'Temperatura ambiental', 'C', 'avg')
ON CONFLICT (id_variable) DO NOTHING;

INSERT INTO tipos_sensor_variables (id_tipo_sensor, id_variable) VALUES
    (1, 1), (1, 2),   -- Estacionamiento: capacidad, ocupación
    (2, 3), (2, 4),   -- Tráfico: velocidad media, vehículos
    (3, 5)            -- Ambiental: temperatura
ON CONFLICT (id_tipo_sensor, id_variable) DO NOTHING;

INSERT INTO niveles_congestion (id_nivel, codigo, nombre, orden) VALUES
    (1, 'baja', 'Baja', 1),
    (2, 'media', 'Media', 2),
    (3, 'alta', 'Alta', 3)
ON CONFLICT (id_nivel) DO NOTHING;

-- 3. Ciudad y sus 20 zonas
INSERT INTO ciudades (id_ciudad, nombre, pais, zona_horaria) VALUES
    (1, 'SmartCity', 'Costa Rica', 'America/Costa_Rica')
ON CONFLICT (id_ciudad) DO NOTHING;

INSERT INTO ubicaciones
    (id_ubicacion, id_ciudad, codigo_zona, nombre_zona, distrito, latitud, longitud)
SELECT i, 1,
       'Z' || lpad(i::text, 2, '0'),
       'Zona ' || lpad(i::text, 2, '0'),
       'Distrito ' || ((i - 1) / 5 + 1),
       9.93 + i / 1000.0,
       -84.08 - i / 1000.0
FROM generate_series(1, 20) AS i
ON CONFLICT (id_ubicacion) DO NOTHING;

-- 4. Organismos y usuarios
INSERT INTO organismos_responsables (id_organismo, nombre, responsable)
SELECT i, 'Organismo ' || i, NULL
FROM generate_series(1, 5) AS i
ON CONFLICT (id_organismo) DO NOTHING;

INSERT INTO usuarios_sistema (id_usuario, nombre, correo) VALUES
    (1, 'Administrador del Sistema', 'admin@smartcity.cr'),
    (2, 'Analista de Movilidad', 'movilidad@smartcity.cr'),
    (3, 'Operador de Monitoreo', 'monitoreo@smartcity.cr'),
    (4, 'Gestor Ambiental', 'ambiente@smartcity.cr'),
    (5, 'Auditor Municipal', 'auditoria@smartcity.cr')
ON CONFLICT (id_usuario) DO NOTHING;

-- 5. Fuente a la que se asocian las lecturas simuladas
INSERT INTO fuentes_datos
    (id_fuente, nombre, version, url_origen, licencia, naturaleza_datos) VALUES
    (1, 'Generador SmartCity del curso', '1.0', NULL, 'Datos sintéticos del proyecto', 'sintetica')
ON CONFLICT (id_fuente) DO NOTHING;

-- 6. Infraestructura: estacionamientos (uno por zona), rutas y sensores
INSERT INTO estacionamientos (id_estacionamiento, id_fuente, id_ubicacion, codigo_origen, nombre)
SELECT i, 1, i, 'P' || lpad(i::text, 3, '0'), 'Estacionamiento ' || i
FROM generate_series(1, 20) AS i
ON CONFLICT (id_estacionamiento) DO NOTHING;

INSERT INTO rutas (id_ruta, id_fuente, id_ciudad, codigo_origen, nombre)
SELECT i, 1, 1, 'R' || lpad(i::text, 3, '0'), 'Ruta ' || i
FROM generate_series(1, 20) AS i
ON CONFLICT (id_ruta) DO NOTHING;

-- 100 sensores: 1-30 estacionamiento, 31-90 tráfico, 91-100 ambientales.
-- Se reparten entre las 20 zonas y los 5 organismos.
INSERT INTO sensores
    (id_sensor, codigo_sensor, nombre, id_tipo_sensor, id_ubicacion, id_organismo,
     fecha_instalacion, estado_administrativo, naturaleza_sensor)
SELECT i,
       'S-' || lpad(i::text, 4, '0'),
       'Sensor ' || lpad(i::text, 4, '0'),
       CASE WHEN i <= 30 THEN 1 WHEN i <= 90 THEN 2 ELSE 3 END,
       (i - 1) % 20 + 1,
       (i - 1) % 5 + 1,
       make_date(2020 + i % 6, 1 + i % 12, 1),
       CASE WHEN i % 9 = 0 THEN 'inactivo' ELSE 'activo' END,
       'fisico'
FROM generate_series(1, 100) AS i
ON CONFLICT (id_sensor) DO NOTHING;

-- 7. Los ID anteriores son explícitos: adelantar las secuencias para que los
--    próximos registros creados por la aplicación no choquen con ellos.
SELECT setval(pg_get_serial_sequence('categorias_sensor', 'id_categoria'), (SELECT max(id_categoria) FROM categorias_sensor));
SELECT setval(pg_get_serial_sequence('tipos_sensor', 'id_tipo_sensor'), (SELECT max(id_tipo_sensor) FROM tipos_sensor));
SELECT setval(pg_get_serial_sequence('variables_medicion', 'id_variable'), (SELECT max(id_variable) FROM variables_medicion));
SELECT setval(pg_get_serial_sequence('niveles_congestion', 'id_nivel'), (SELECT max(id_nivel) FROM niveles_congestion));
SELECT setval(pg_get_serial_sequence('ciudades', 'id_ciudad'), (SELECT max(id_ciudad) FROM ciudades));
SELECT setval(pg_get_serial_sequence('ubicaciones', 'id_ubicacion'), (SELECT max(id_ubicacion) FROM ubicaciones));
SELECT setval(pg_get_serial_sequence('organismos_responsables', 'id_organismo'), (SELECT max(id_organismo) FROM organismos_responsables));
SELECT setval(pg_get_serial_sequence('usuarios_sistema', 'id_usuario'), (SELECT max(id_usuario) FROM usuarios_sistema));
SELECT setval(pg_get_serial_sequence('fuentes_datos', 'id_fuente'), (SELECT max(id_fuente) FROM fuentes_datos));
SELECT setval(pg_get_serial_sequence('estacionamientos', 'id_estacionamiento'), (SELECT max(id_estacionamiento) FROM estacionamientos));
SELECT setval(pg_get_serial_sequence('rutas', 'id_ruta'), (SELECT max(id_ruta) FROM rutas));
SELECT setval(pg_get_serial_sequence('sensores', 'id_sensor'), (SELECT max(id_sensor) FROM sensores));

COMMIT;
