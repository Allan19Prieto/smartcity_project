@echo off
rem Menu del Sprint 1: abrir con doble clic. Requiere Docker Desktop encendido.
rem Los textos no llevan tildes para que se vean bien en cualquier consola.
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul <nul
title SmartCity - Sprint 1
cd /d "%~dp0.."
rem Comparar con !variable! evita errores si se escriben comillas u otros simbolos.
setlocal EnableDelayedExpansion
set "vacias=0"

:menu
echo.
echo ==============================================================
echo   SMARTCITY - SPRINT 1
echo ==============================================================
echo   1. EJECUTAR TODO EN ORDEN (pasos 2, 4 y 6; CSV opcional)
echo.
echo   2. Poblacion inicial: SOLO datos semilla
echo   3. Datos sinteticos: prueba rapida (5000 lecturas)
echo   4. Datos sinteticos: volumen completo (700 MB, unos 20 min)
echo   5. Importar los CSV (opcional)
echo   6. Consultas y verificacion de conteos
echo   7. Pruebas unitarias
echo.
echo   8. VACIAR las bases para empezar de cero (BORRA LOS DATOS)
echo   0. Salir
echo ==============================================================
set "opcion="
set /p "opcion=Elige una opcion y presiona Enter: "
rem Evita un bucle infinito si la consola deja de recibir respuestas.
if defined opcion (set "vacias=0") else (set /a vacias+=1 >nul)
if %vacias% geq 5 exit /b 1
if "!opcion!"=="1" goto todo
if "!opcion!"=="2" goto op_semilla
if "!opcion!"=="3" goto op_rapida
if "!opcion!"=="4" goto op_completa
if "!opcion!"=="5" goto op_csv
if "!opcion!"=="6" goto op_verificar
if "!opcion!"=="7" goto op_pruebas
if "!opcion!"=="8" goto op_vaciar
if "!opcion!"=="0" exit /b 0
echo Opcion no valida.
goto menu

:todo
echo.
echo Este proceso NO borra datos. Para que la semilla muestre 0 lecturas,
echo las bases deben estar vacias (opcion 8).
set "csv="
set /p "csv=Importar tambien los CSV? Escribe S para incluirlos, o Enter para omitirlos: "
call :preparar || goto fallo
call :semilla || goto fallo
echo.
echo Revisa los conteos de arriba antes de generar los datos sinteticos.
pause
call :sinteticos || goto fallo
if /i "!csv!"=="S" (
    call :csv || goto fallo
)
call :verificar || goto fallo
goto listo

:op_semilla
call :preparar || goto fallo
call :semilla || goto fallo
goto listo

:op_rapida
call :preparar || goto fallo
call :sinteticos --cantidad 5000 || goto fallo
echo.
echo Si ya habia mas de 5000 lecturas, se conservan.
echo La opcion 6 indicara que falta volumen si solo existe esta prueba rapida.
goto listo

:op_completa
call :preparar || goto fallo
call :sinteticos || goto fallo
goto listo

:op_csv
call :preparar || goto fallo
call :csv || goto fallo
goto listo

:op_verificar
call :preparar || goto fallo
call :verificar || goto fallo
goto listo

:op_pruebas
call :preparar || goto fallo
echo.
echo [PRUEBAS UNITARIAS]
call :python -m unittest discover -s tests || goto fallo
goto listo

:op_vaciar
echo.
echo ATENCION: se borraran TODOS los datos de PostgreSQL y MongoDB.
echo Esto no se puede deshacer. Los servidores guardados en pgAdmin se conservan.
set "confirmar="
set /p "confirmar=Escribe BORRAR para continuar: "
if not "!confirmar!"=="BORRAR" (
    echo Cancelado. No se borro nada.
    goto menu
)
call :revisar_docker || goto fallo
docker compose rm -s -f -v postgres mongodb <nul || goto fallo
call :preparar || goto fallo
echo.
echo Bases vacias. El siguiente paso es la opcion 1 o la 2.
goto listo

:listo
echo.
echo [OK] Terminado sin errores.
pause
goto menu

:fallo
echo.
echo [ERROR] El proceso se detuvo. Revisa el mensaje de arriba.
pause
goto menu

rem ---------------- Pasos reutilizables ----------------

:revisar_docker
docker info >nul 2>&1 <nul
if errorlevel 1 (
    echo.
    echo Docker no responde. Abre Docker Desktop, espera a que inicie y vuelve a intentar.
    exit /b 1
)
exit /b 0

:preparar
call :revisar_docker || exit /b 1
echo.
echo [PREPARACION] Iniciando contenedores y revisando dependencias...
docker compose up -d postgres mongodb app pgadmin mongo-express <nul || exit /b 1
docker compose exec -T app pip install -q --disable-pip-version-check --root-user-action=ignore -r requirements-carga.txt <nul || exit /b 1
exit /b 0

:semilla
echo.
echo [POBLACION INICIAL] Solo datos semilla
call :python poblacion_inicial.py
exit /b %errorlevel%

:sinteticos
echo.
echo [DATOS SINTETICOS] No cierres esta ventana mientras se generan.
call :python carga_sintetica.py %*
exit /b %errorlevel%

:csv
echo.
echo [IMPORTACION DE CSV]
call :python carga_csv.py
exit /b %errorlevel%

:verificar
echo.
echo [CONSULTAS Y VERIFICACION]
call :python sprint1.py
exit /b %errorlevel%

:python
docker compose exec -T -e PYTHONUNBUFFERED=1 app python %* <nul
exit /b %errorlevel%
