# Calibración del recálculo de tarifas CIIU (Hito 2, paso 3)

Fecha: 2026-12-03. Grupo: `ajuste` (30 documentos con extracción de tarifas). Regla: diseño
`docs/superpowers/specs/2026-12-03-tarifas-ciiu-design.md` con su enmienda 1 (bloqueo por sección
acotado). Script: `motor/scripts/calibrar_tarifas.py`.

## Resultado

**Decisión: la regla queda apagada (`TARIFAS_VERDES = False`).** Se acordó con el usuario seguir solo
si pasaba de unas 100 tarifas verdes en `ajuste`; dio 11.

| | Valores |
|---|---|
| Tarifas por sección en `ajuste` | 1.470 |
| Verdes nuevas con la regla | 11 |
| … revisadas a mano contra el PDF, correctas | 5 (`0d6c42df` K 5–10; `14d1d1a3` G 3,5–10 y B mín. 4) |
| … que el oro marca distintas | 6 (todas de `35a80f80`, error del oro, ver abajo) |
| Discrepancias programa–modelo | 1 (`14d1d1a3` B máx.: modelo 4,5, programa 10; por CIIU 0910/0990 son sección B) |

Motivos de amarillo de tarifa con la regla encendida: `tarifa_sin_recalculo` 714 (tabla sin códigos
CIIU, ilegible o en página escaneada), `tarifa_seccion_insegura` 168, `tarifa_seccion_sin_filas` 28.

## Por qué da tan poco

- Solo 13 de 30 documentos tienen tabla con códigos CIIU; los demás usan códigos municipales.
- Casi todas las tablas CIIU traen errores propios del acuerdo: códigos de la CIIU internacional o de
  la CIIU 3 (7110, 8890, 1920, 6514), códigos mal digitados (4329 «Arquitectura», 5330 «Servicio por
  hora»), filas sin tarifa, tarifa 0, tablas repetidas. Cada uno vuelve insegura al menos una sección,
  y los que no tienen sección conocida vuelven inseguras todas las secciones cuyo rango no contiene
  su tarifa.
- Formatos difíciles: celdas altas sin bordes, varias columnas de códigos (división, grupo, clase),
  códigos sin cero inicial, texto de OCR. El lector ya maneja la mayoría, pero cada formato nuevo es
  trabajo y riesgo.

## Hallazgo sobre el oro (pendiente)

En `35a80f80` (El Peñón, Acuerdo 011 de 2021) el oro tiene 8 en las 19 secciones, citando el
art. 107 (actividades informales, tarifas en UVT). La tabla de tarifas es el art. 108 (folio 72) y
en el documento no aparece ninguna tarifa de 8 por mil. Las 38 tarifas del oro de ese documento
deben pasar por revisión ciega antes de corregir el overlay (`oro_correcciones.csv`). No se
corrigieron aquí porque quien calibró ya vio los valores del modelo y del programa.

## Qué queda en el código

- `motor/src/motor/tarifas_ciiu.py`: lector de tablas (celdas con bordes o geometría, columnas de
  código candidatas, N/A, subactividades con letra, códigos sin cero inicial, solo páginas
  digitales) y validación por sección acotada. 54 pruebas.
- `verde_verificado.motivos_tarifa` y el interruptor `TARIFAS_VERDES` (apagado: la salida es
  idéntica byte a byte a la regla v3).
- Para retomarlo: criterios para tarifa 0 y para códigos de la CIIU internacional (sección por
  división), y medir en un holdout con dos revisores.

## Revisión 2026-12-04 (con la regla v6 y el oro corregido)

`calibrar_tarifas.py --grupo ajuste`: 11 tarifas por sección verdes nuevas, 0 errados (7
coinciden con el oro tras corregir El Peñón; 4 sin oro), 1 discrepancia programa–modelo. Igual
que antes: `tarifa_sin_recalculo` 714, `tarifa_seccion_insegura` 168, `tarifa_seccion_sin_filas` 28.

Diagnóstico de la tabla por documento (30 de `ajuste`):

- 10 sin tabla CIIU (`tabla_no_ciiu`), 1 en página escaneada: no hay recálculo posible.
- 13 con códigos de 4 cifras que en su mayoría no son CIIU o no coinciden con la descripción
  oficial (códigos municipales o CIIU 3), filas duplicadas o sin código: inválidas.
- 6 válidas, casi todas con secciones inseguras: El Peñón (una sola fila con descripción
  distinta vuelve inseguras 16 secciones), Galán (40 filas con tarifa 0, convención sin decidir),
  Santa Bárbara (filas partidas sin código ni tarifa), y otras tres con pocas filas dudosas.

Techo realista si se destraban las 6 válidas: del orden de 30 a 60 tarifas verdes en `ajuste`
(0,6–1,2 puntos de cobertura), con trabajo de lector por formato y una convención de tarifa 0
que necesita un experto. Las tablas municipales (la mayoría) no se pueden asignar a secciones sin
juicio (enfoque 2 descartado). El modelo acierta el 57 % de las tarifas comparables (239 de
418), con los errores concentrados en 5 documentos.
