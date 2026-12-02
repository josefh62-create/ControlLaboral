# E3a — Conversión de relojes a un solo Genérico (varios archivos a la vez)

## Objetivo
Seleccionar a la vez los reportes de todos los relojes de una empresa (Excel `.xlsx`/`.xls` y CSV mezclados) y generar **un solo archivo Genérico**, ordenado por `No.` y `Date/Time`. Caso BATAB: PLANTA, CEDIS PATIO y CEDIS OFICINA.

## Problema y por qué
La nómina se revisa en un solo paso, pero hoy cada archivo se convierte por separado y salen 3 archivos. V1 abre uno a la vez y no lee CSV.

## Decisiones del propietario (02/12/2026)
- D1: el número de empleado no se repite entre los relojes de una misma empresa.
- D2: orden del Genérico: `No.`, luego `Date/Time`.
- D3: una checada única en una fecha es una **checada omitida** (corrección del emparejamiento: E1-T9).
- D4: una fecha sin checadas **puede ser el descanso**; la conversión no genera filas ni la clasifica (HO05, E4).
- D5: las checadas en descanso o festivo **se consideran tiempo extra**, como **categoría aparte** «extra por descanso/festivo trabajado»: todo el tiempo confirmado, sin consumir el tope del art. 66 ni compensar faltantes (arts. 73 y 75; resuelta el 02/12/2026, por validar con el asesor laboral; sustituye «no asumir extras automáticamente» del plan cap. 8 y P29). Se implementa en E1-T10. La conversión las conserva siempre.

## Formatos verificados (estructura, sin datos personales)
1. **Ver Fichaje de Asistencia** (PLANTA, xlsx): título fila 1, encabezados fila 2 (`ID de Persona`, `Nombre de la Persona`, `Fecha de Fichaje`, `Registro de Asistencia`, `Verificar tipo`, `Zona horaria`, `Fuente`); una fila por checada en orden descendente; ID texto con ceros a la izquierda; fecha **MM/DD/AAAA** en texto; hora `HH:MM:SS`.
2. **Informe de tarjetas horarias** (PATIO, hoja `Employee Timecard`, xlsx y xls): bloques `Período de pago` (D = `AAAA-MM-DD-AAAA-MM-DD`), `Empleado` (D = `NOMBRE\n(10)`), encabezados, días (A día, B `AAAA-MM-DD`, C ENTRADA, D SALIDA, G Nota), `Horas totales`. Fila de continuación sin día ni fecha = misma fecha anterior.
3. **Informe de tarjetas horarias** (OFICINA, CSV UTF-8): mismo esquema; fecha `AAAAMMDD`, `NOMBRE (1)`, horas `HH:MM`; anchos de fila irregulares. Al reguardarlo en Excel, la fecha llega como entero y la hora como `time`, con `Período` en mojibake.
4. **Canónico/Genérico**: `Department`, `Name`, `No.`, `Date/Time` (+ `Location ID`).

La columna ENTRADA no es confiable (hay checadas únicas de 16:52 como ENTRADA): el sentido no se exporta. La semana se lee del contenido, no del nombre del archivo.

## Alcance
- `Servicios/Relojes/`: lector de celdas (xlsx/xls/csv), registro `formatos/` (un módulo por formato con `reconoce()` y `convertir()`), consolidación y exportación.
- Pantalla (trío `frm_/vista_/controlador_` + modelo si aplica) para elegir varios archivos.
- Salida xlsx: las 5 columnas de V1 + `Reloj` y `Archivo origen` al final, hoja única.
- Fuera de alcance: BD, lotes, hash, deduplicación (E3); NGTeco tabular de V1 (sin muestra: se rechaza con mensaje); escribir en V1.

## Reglas
- Nada se descarta en silencio: cada fila con datos se convierte o se rechaza con archivo, fila y motivo.
- Exactamente un formato → convierte; ninguno → rechazo; dos o más → se detiene y el usuario elige.
- Bloquean la generación (con mensaje): archivo no reconocido o ilegible, mismo archivo repetido (por contenido), periodos distintos entre archivos, mismo `No.` con dos nombres distintos, dos archivos con el mismo reloj, filas rechazadas sin que el usuario las acepte.
- El reloj se propone por el nombre del archivo (OFICINA, PATIO; si no, PLANTA) y el usuario lo confirma.
- Los originales nunca se modifican; no se sobrescribe un archivo existente sin confirmación y nunca uno de los originales.
- Pruebas solo con datos sintéticos; los archivos reales no entran al repositorio.

## TDD
Activado (propietario, 26/11/2026). Runner: `..\PyPortable314\python.exe -m pytest -q -W error`.

## Tareas
Rutas: todas delegadas (2+ archivos no triviales).
- [x] T1 — Lector de celdas y formatos con detección. Ruta: delegada (escritor único). Commit `8c35d2e`.
- [x] T2 — Consolidación, validaciones y exportación. Ruta: delegada (escritor único). Commit `46c5370`.
- [x] T3 — Pantalla de selección múltiple, claro/oscuro, y registro en la ventana principal. Ruta: delegada (escritor único). Commits `ff0b770` (acentos), `2e489b1` (hoja explícita), `b538453` (pantalla).

## Aceptación
- Con los 3 archivos BATAB (solo lectura, fuera del repo): 957 checadas (723 + 201 + 33), 85 empleados, periodo 18–24/11/2026, orden correcto.
- Sintéticos por formato; ambigüedad, no reconocido y rechazos probados.
- El Genérico lo reconoce V1 (fila 1: B `Name`, C `No.`, D `Date/Time`).

## Entrega
Rama `feat/e3a-conversion-relojes` sobre `feat/e1-composicion`; `stacked-to-main` (ya elegida). Push y PR autorizados por el propietario (02/12/2026): T1 #14 (`feat/e3a-1-formatos`), T2 #15 (`feat/e3a-2-consolidacion`), T3 #16 (`feat/e3a-conversion-relojes`), apilados sobre E1-7 (#13). Pronóstico ~1 100 líneas con pruebas: un PR por tarea. RDD: off.

## Preguntas abiertas
- D5 resuelta.
- D4 del verificador resuelta (propietario, 02/12/2026): en un archivo sin periodo declarado, las checadas del día siguiente al cierre se conservan con la advertencia `DIA_SIGUIENTE`; antes del inicio o más allá del día siguiente sigue bloqueando.

## Progreso
- 02/12/2026: documento creado. Línea base: 1 200 passed, 2 skipped. V1 sin cambios.

- 02/12/2026: T1 y T2 hechas (TDD: RED observado por `ModuleNotFoundError`/`ImportError`, luego GREEN). `Servicios/Relojes/`: `lector.py` (xlsx openpyxl, xls xlrd, csv utf-8-sig→cp1252, tipo por firma del contenido), `formatos/` (`ficha_asistencia`, `tarjetas_horarias`, `canonico`; autodescubiertos), `conversion.py` (detección por hoja; formato/hoja explícitos), `consolidacion.py`, `exportador.py`. Suite: 1 306 passed, 1 skipped. `openpyxl==3.1.5` agregado a `requirements.txt`.
- Verificación con los 5 archivos reales de BATAB (solo lectura, resultados fuera del repo, nada comprometido): `SEM-48.xlsx` + PATIO `47VN.xlsx` + OFICINA `47NV.csv` = 723 + 201 + 33 = **957 checadas**, **85 empleados**, periodo 18–24/11/2026, 0 rechazadas, 0 bloqueos, 0 advertencias; con los originales (PATIO `.xls`, OFICINA `.csv`) las filas son idénticas; originales con hash SHA-256 sin cambio. Exportación a carpeta temporal: 957 filas.
- Decisiones de implementación: fechas de tarjetas solo `AAAAMMDD`/`AAAA-MM-DD` (V1 aceptaba además DD/MM y MM/DD en silencio); texto del canónico `AAAA-MM-DD HH:MM[:SS]` o `DD/MM/AAAA HH:MM[:SS]`; una fila de tarjeta con una hora ilegible se rechaza completa; con varios periodos de pago en un archivo se toma el rango que los une; sin periodo declarado, cada rango derivado debe caber en el más amplio (conservador); sugerencia de reloj por palabra del nombre (OFICINA, PATIO, si no PLANTA; V1 además distingue `CEDIS`, no se adoptó por el brief).
- Brechas abiertas: `.xls` solo probado con libro simulado en las pruebas (sin escritor de `.xls`) y con el original real en la verificación manual; NGTeco tabular sin muestra (se rechaza como no reconocido); períodos de 12 horas con «a. m.» del canónico no se interpretan (se rechazan).

- 02/12/2026: T3 hecha (TDD: RED por `ModuleNotFoundError` al importar la vista/controlador, luego GREEN). Trío `Vistas/frm_conversion_relojes.ui` (compilado con `compilar_ui.bat`), `vista_conversion_relojes.py` (solo presentación; diálogos `pedir_archivos`/`pedir_destino`/`mostrar_mensaje` reemplazables) y `Controladores/controlador_conversion_relojes.py` (sin Modelo: no persiste nada, dicho en su docstring). Registro: botón `qbtnConversionRelojes` (checkable) en `qfrmModulos`, entrada en `_sidebar_botones` y módulo `conversion_relojes` en `ControladorPrincipal.modulos_disponibles` (se crea al abrirlo por primera vez, su página se agrega al `QStackedWidget`; `refrescar_datos()` al volver). Flujo: varios archivos con carpeta recordada y sin repetir; tabla con reloj editable (sugerido), combo de formato solo en el archivo ambiguo; empresa obligatoria en mayúsculas; problemas en dos listas con prefijo de texto «Bloquea:»/«Aviso:», borde grueso y color (no solo color); detalle de filas rechazadas y casilla «Aceptar filas rechazadas» (solo con rechazos; se reinicia al cambiar la lista); resumen; «Generar Genérico» con explicación de por qué está deshabilitado, diálogo de guardar en la carpeta del primer archivo con `nombre_sugerido`, sobrescritura confirmada por el propio diálogo, errores mostrados sin cerrar la app. Cambio mínimo en el servicio: `EntradaArchivo.hoja` opcional (mismo formato en dos hojas). Acentos corregidos en los mensajes de `Servicios/Relojes` y sus pruebas. Estilos: QGroupBox, QLineEdit, QComboBox, tablas, listas, casillas, barras de desplazamiento y estados en `base/light/dark.qss`. La página va dentro de un `QScrollArea`: con la ventana mínima (960×600) se desplaza en lugar de aplastar los controles.
- Verificación T3: línea base 1 319 passed, 1 skipped; al final `pytest -q -W error`: 1 350 passed, 1 skipped (25 pruebas nuevas en `tests/ui/test_conversion_relojes_ui.py`, incluida la comprobación de que el `.py` generado coincide con el `.ui` y los cambios de tema con la página abierta; `test_arranque` construye la ventana). Capturas `QWidget.grab` sin mostrar la ventana, claro y oscuro, con datos sintéticos (fuera del repo). `git status` de V1 sin cambios.
- Decisiones de T3: prefijo `qled` para el campo de empresa (documento maestro §5.2); la hoja se elige junto con el formato en el combo («formato (hoja 'X')»); en la tabla el período se abrevia («18/11 al 24/11/2026») y el resumen lo muestra completo; sin íconos nuevos (no se copió nada de ControlDeAlmacen).
- Brechas T3: no se probó con los archivos reales de BATAB desde la pantalla (la verificación real fue por servicio, en T2); el diálogo nativo de guardar/abrir y la apariencia en Windows real quedan para la prueba manual del propietario; la casilla marcada se dibuja como punto (sin imagen) por la regla de QSS sin recursos.

- 02/12/2026: corrección acotada tras verificación independiente (TDD: RED observado, luego GREEN; `pytest -q -W error`: 1 357 passed, 1 skipped, antes 1 350). D1: en tarjetas horarias una salida anterior a la entrada se rechaza («posible turno que cruza la medianoche; revise»), igual se conserva; un datetime con fecha distinta a la de la fila se rechaza (hora pura con base 1899-12-30/31 se acepta). D2: filas con checadas tras «Horas totales» y fuera de un bloque se rechazan y cuentan en `filas_leidas` (vacías, encabezados y de periodo se ignoran). D3: si se agrega `.xlsx` y ese archivo existe, `confirmar_sobrescribir` (inyectable, No por defecto) decide; con la ruta `.xlsx` completa vale la confirmación del diálogo. D5: antes de exportar se recalcula el SHA-256 de cada original; si cambió o no se lee, no se exporta, se vuelve a consolidar, se refresca la pantalla y se avisa cuál archivo cambió.
- 02/12/2026: D4 (TDD: RED 1 fallo → GREEN; 5 pruebas nuevas; `pytest -q -W error`: 1 362 passed, 1 skipped). Reales del 18 al 24/11: 957 checadas, sin advertencias.

- 02/12/2026: prueba manual del propietario: informa que, al parecer, funcionó perfectamente, incluso con archivo CSV (sin más detalle de archivos, tema ni cifras).
- 02/12/2026: el propietario informa que V1 reconoció perfectamente el Genérico generado (criterio de aceptación cumplido).

## Siguiente paso
Revisión y fusión de #11 a #16 por el propietario; después E2 (catálogos) o E3 (BD, lotes, deduplicación). Los PR #3 a #10 se fusionaron rama sobre rama y al 02/12/2026 no están en `main`.
