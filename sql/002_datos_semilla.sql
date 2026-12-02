-- SmartCity Analytics: población inicial (datos semilla / datos maestros).
-- Ejecutar después de 001_schema.sql. También: python poblacion_inicial.py
--
-- Este script SOLO inserta datos maestros: lo que debe existir antes de usar el
-- sistema. NO inserta datos transaccionales (lecturas_limpias, mediciones_limpias,
-- lecturas_parking, lecturas_trafico): esos se generan con el sistema en uso.
--
-- Es idempotente: se puede repetir sin duplicar. Las claves y estados usan DO NOTHING
-- (no sobrescriben cambios posteriores). Zonas, organismos, estacionamientos y rutas usan
-- DO UPDATE en sus nombres y coordenadas: repetir el script restaura esos valores.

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
VALUES
    (1,  1, 'Z01', 'San José Centro',            'San José',    9.933300, -84.079000),
    (2,  1, 'Z02', 'San Pedro (Montes de Oca)',  'San José',    9.936200, -84.051200),
    (3,  1, 'Z03', 'Rohrmoser / Pavas',          'San José',    9.928400, -84.104500),
    (4,  1, 'Z04', 'Barrio Escalante',           'San José',    9.941500, -84.063800),
    (5,  1, 'Z05', 'Zapote / Curridabat',        'San José',    9.918900, -84.035400),
    (6,  1, 'Z06', 'Escazú',                     'Oeste GAM',   9.939000, -84.142000),
    (7,  1, 'Z07', 'Tibás',                      'Norte GAM',   9.956000, -84.116000),
    (8,  1, 'Z08', 'Moravia',                    'Norte GAM',   9.961500, -84.078500),
    (9,  1, 'Z09', 'Guadalupe (Goicoechea)',     'Este GAM',    9.948200, -84.022100),
    (10, 1, 'Z10', 'Desamparados',               'Sur GAM',     9.904500, -84.067200),
    (11, 1, 'Z11', 'Heredia Centro',             'Heredia',     9.998500, -84.116700),
    (12, 1, 'Z12', 'Belén',                      'Heredia',     9.981000, -84.155000),
    (13, 1, 'Z13', 'Alajuela Centro',            'Alajuela',   10.016200, -84.211600),
    (14, 1, 'Z14', 'San Rafael de Alajuela',     'Alajuela',    9.969000, -84.198000),
    (15, 1, 'Z15', 'Santa Ana',                  'Oeste GAM',   9.932500, -84.184000),
    (16, 1, 'Z16', 'Cartago Centro',             'Cartago',     9.864400, -83.919400),
    (17, 1, 'Z17', 'Tres Ríos (La Unión)',       'Cartago',     9.908500, -83.987500),
    (18, 1, 'Z18', 'Aserrí',                     'Sur GAM',     9.882000, -84.041000),
    (19, 1, 'Z19', 'Alajuelita',                 'Sur GAM',     9.914000, -84.132000),
    (20, 1, 'Z20', 'Santo Domingo de Heredia',   'Heredia',     9.972000, -84.046000)
ON CONFLICT (id_ubicacion) DO UPDATE SET
    nombre_zona = EXCLUDED.nombre_zona,
    distrito = EXCLUDED.distrito,
    latitud = EXCLUDED.latitud,
    longitud = EXCLUDED.longitud;

-- 4. Organismos y usuarios
INSERT INTO organismos_responsables (id_organismo, nombre, responsable) VALUES
    (1, 'MOPT - Ingeniería de Tránsito',          'Dirección General de Tránsito'),
    (2, 'COSEVI - Seguridad Vial',                'Departamento de Monitoreo Vial'),
    (3, 'Municipalidad de San José',              'Gestión Urbana y Parqueos'),
    (4, 'MINAE - Dirección de Gestión Ambiental', 'Red de Monitoreo Atmosférico'),
    (5, 'ARESEP / Movilidad Metropolitana',       'Supervisión de Rutas y Transporte')
ON CONFLICT (id_organismo) DO UPDATE SET
    nombre = EXCLUDED.nombre,
    responsable = EXCLUDED.responsable;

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
INSERT INTO estacionamientos (id_estacionamiento, id_fuente, id_ubicacion, codigo_origen, nombre) VALUES
    (1,  1, 1,  'P001', 'Parqueo Central Mercado'),
    (2,  1, 2,  'P002', 'Parqueo Plaza del Sol / UCR'),
    (3,  1, 3,  'P003', 'Parqueo Plaza Mayor Rohrmoser'),
    (4,  1, 4,  'P004', 'Estacionamiento Barrio Escalante'),
    (5,  1, 5,  'P005', 'Parqueo Multiplaza Curridabat'),
    (6,  1, 6,  'P006', 'Estacionamiento Multiplaza Escazú'),
    (7,  1, 7,  'P007', 'Parqueo Municipal Tibás'),
    (8,  1, 8,  'P008', 'Parqueo Plaza Lincoln Moravia'),
    (9,  1, 9,  'P009', 'Parqueo Centro Guadalupe'),
    (10, 1, 10, 'P010', 'Parqueo Multicentro Desamparados'),
    (11, 1, 11, 'P011', 'Parqueo Paseo de las Flores'),
    (12, 1, 12, 'P012', 'Parqueo Zona Franca Belén'),
    (13, 1, 13, 'P013', 'Parqueo City Mall Alajuela'),
    (14, 1, 14, 'P014', 'Parqueo Parque Viva San Rafael'),
    (15, 1, 15, 'P015', 'Parqueo Terrazas Lindora'),
    (16, 1, 16, 'P016', 'Parqueo Paseo Metrópoli Cartago'),
    (17, 1, 17, 'P017', 'Parqueo Terramall Tres Ríos'),
    (18, 1, 18, 'P018', 'Parqueo Centro Aserrí'),
    (19, 1, 19, 'P019', 'Parqueo Plaza Alajuelita'),
    (20, 1, 20, 'P020', 'Parqueo Santo Domingo Centro')
ON CONFLICT (id_estacionamiento) DO UPDATE SET nombre = EXCLUDED.nombre;

INSERT INTO rutas (id_ruta, id_fuente, id_ciudad, codigo_origen, nombre) VALUES
    (1,  1, 1, 'R001', 'Avenida Segunda'),
    (2,  1, 1, 'R002', 'Paseo Colón'),
    (3,  1, 1, 'R003', 'Autopista General Cañas (Ruta 1)'),
    (4,  1, 1, 'R004', 'Circunvalación (Ruta 39)'),
    (5,  1, 1, 'R005', 'Autopista Florencio del Castillo (Ruta 2)'),
    (6,  1, 1, 'R006', 'Ruta 27 (Próspero Fernández)'),
    (7,  1, 1, 'R007', 'Ruta 32 (Braulio Carrillo)'),
    (8,  1, 1, 'R008', 'Radial Tibás - Santo Domingo'),
    (9,  1, 1, 'R009', 'Calle Blancos - Guadalupe'),
    (10, 1, 1, 'R010', 'Radial Desamparados'),
    (11, 1, 1, 'R011', 'Radial Heredia - La Valencia'),
    (12, 1, 1, 'R012', 'Radial Belén - Lindora'),
    (13, 1, 1, 'R013', 'Radial Alajuela - Aeropuerto'),
    (14, 1, 1, 'R014', 'Ruta 147 (Santa Ana - Belén)'),
    (15, 1, 1, 'R015', 'Bulevar Rohrmoser'),
    (16, 1, 1, 'R016', 'Avenida Central Cartago'),
    (17, 1, 1, 'R017', 'Carretera Vieja a Tres Ríos'),
    (18, 1, 1, 'R018', 'Ruta 209 (Aserrí - Desamparados)'),
    (19, 1, 1, 'R019', 'Radial Alajuelita - Hatillo'),
    (20, 1, 1, 'R020', 'Ruta 5 (Moravia - Heredia)')
ON CONFLICT (id_ruta) DO UPDATE SET nombre = EXCLUDED.nombre;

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
