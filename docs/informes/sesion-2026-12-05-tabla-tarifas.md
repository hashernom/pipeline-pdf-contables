# Informe de la sesión del 2026-12-05: tabla de tarifas verificada, de la v3 a la v6

Fecha: 2026-12-05, PC Kubuntu. Hito 3, camino B (tabla de tarifas verificada fila por fila).
Vigente al cerrar: **`tabla-tarifas-v6`** (commit c955958; docs 92339b9). El detalle técnico
de cada ronda está en `docs/informes/tabla-tarifas.md`. Este informe resume la sesión entera, las
cifras acumuladas, lo que se aprendió y lo que queda.

## 1. Resumen

En esta sesión la tabla de tarifas pasó por seis versiones nuevas (v3, v3.1, v4, v5, v5.1 y v6).
Cada una atacó un motivo de amarillo concreto, se diseñó con `nuevos` y `ajuste`, se congeló con
commit y tag, y se midió en `nuevos2` con dos revisores ciegos. **Ninguna medición encontró un
error en verde**: en total se revisaron 255 filas nuevas en `nuevos2` y 178 de control, y todas
salieron correctas.

| Grupo | Verdes v2 (inicio) | Verdes v6 (cierre) | % v2 → % v6 |
|---|---|---|---|
| `ajuste` | 3.887 de 5.004 | 4.193 de 5.001 | 77,7 % → **83,8 %** |
| `nuevos` | 4.120 de 7.433 | 5.118 de 7.273 | 55,4 % → **70,4 %** |
| `nuevos2` | 2.128 de 3.842 | 2.403 de 3.826 | 55,4 % → **62,8 %** |

`nuevos2` es la cifra limpia (ningún diseño se hizo mirándolo). En las tres el número de filas
cambia un poco: la v5 recupera filas con código de 5 cifras y la v5.1 quita membretes y pies de
página que se leían como filas.

Al cerrar, `uv run pytest -m "not datos"` da **600 passed**. Remoto al día.

## 2. Las rondas, una por una

| Versión | Qué arregla | Medición en `nuevos2` | Control (`nuevos`+`ajuste`) | Tag |
|---|---|---|---|---|
| v3 / v3.1 | Columna de agrupación repetida («105», «201») que el lector tomaba por la de códigos; se quita de la actividad, con la palabra de tipo («Comercial 201») | 31/31 (Wilson ≥ 89,0 %) | 50/50 (≥ 92,9 %) | `tabla-tarifas-v3`, `tabla-tarifas-v3.1` |
| v4 | Orden en el texto plano: números que no son tarifa (título «División 06.», «X 1.000», comienzo del código siguiente) y tarifas repetidas iguales | 84/84 (≥ 95,6 %) | 47/47 (≥ 92,4 %), 1 adjudicada | `tabla-tarifas-v4` |
| v5 | Códigos de 5 cifras («18201») en la columna de códigos de la tabla verificada | 82/82 (≥ 95,5 %), 1 adjudicada | 45/45 (≥ 92,1 %) | `tabla-tarifas-v5` |
| v5.1 | Limpieza: membretes y pies de página sin código ya no salen como filas (no cambia el verde) | 39 filas quitadas, revisadas una por una: todas pies | — | `tabla-tarifas-v5.1` |
| v6 | Membrete o pie pegado a la actividad: se quita o se corta; la fila rescatada que puede quedar incompleta es amarilla (`fila_actividad_incompleta`) | 27/27 (≥ 87,5 %), con la actividad completa comprobada palabra por palabra | 36/36 (≥ 90,4 %) | `tabla-tarifas-v6` |

Adjudicaciones (desacuerdo entre revisores, decidido con la imagen del folio; en las dos el
programa tenía razón): v4, Miraflores 5519 folio 39 (`adjudicacion_tabla_orden_ctl.csv`); v5,
Cajamarca 51391 folio 19 (`adjudicacion_tabla_cinco_n2.csv`).

**Cobertura por versión (filas verdes):**

| Grupo | v2 | v3.1 | v4 | v5 | v5.1 | v6 |
|---|---|---|---|---|---|---|
| `ajuste` | 3.887 | 3.896 | 4.102 | 4.173 | 4.173 | **4.193** |
| `nuevos` | 4.120 | 4.629 | 4.933 | 5.069 | 5.069 | **5.118** |
| `nuevos2` | 2.128 | 2.135 | 2.219 | 2.376 | 2.376 | **2.403** |

Ninguna ronda hizo que una fila verde dejara de serlo por error. Las pocas que pasaron a amarillo
fueron en la dirección segura: v3 (4 de Marsella, por código repetido con otra tarifa) y v5
(Guatapé 4741, porque el lector le sumó el número de página; Casabianca 1741, orden distinto).

## 3. Detalle de la v5.1 y la v6 (las de la segunda mitad de la sesión)

### v5.1: membretes y pies que se leían como filas

- **Qué pasaba:** «Página 18 de 57» salía como fila «Página de 57» con tarifa 18; «FECHA: ABRIL
  28» como «ABRIL» con 28; el número de página suelto como fila vacía con su número de tarifa.
- **Qué no se quitó, a propósito:** hay filas sin código que sí traen información: segundas tablas
  sin códigos (Jericó, Taraira, La Victoria), títulos de grupo con tarifa (Mutatá: «Pesca 105 7»),
  celdas sueltas de tarifa. Se quedan amarillas.
- **Regla:** una fila sin código sale si todas sus palabras y números están en una línea del borde
  de la página (diez primeras o diez últimas) repetida en tres páginas o más con alguna palabra
  que no es de unidades; o si es solo un número igual al folio y tres páginas seguidas traen el
  folio en el borde.
- **Trampa encontrada:** con «cualquier numeración en tres páginas seguidas», tarifas que suben de
  página en página (4, 5, 6 en Santa Bárbara; 8, 9, 10 en Mutatá) parecían números de página. Por
  eso solo vale la numeración igual al folio.
- **Quitadas:** 3 en `ajuste`, 160 en `nuevos`, 39 en `nuevos2`; filas con código y verde idénticos.

### v6: membrete o pie pegado a la actividad

- **Qué pasaba:** a la última fila de la página el lector le pega el pie («Fabricación de
  motocicletas. Calle 10 No. 9-51 Telefax…») y a la primera el membrete («MUNICIPIO DE SUCRE
  CONCEJO MUNICIPAL…»). Esas palabras no están en el tramo del texto plano y la fila quedaba en
  `fila_actividad_distinta` con actividad y tarifa bien.
- **Regla:**
  - línea de membrete o pie: en el borde de la página, repetida en tres páginas o más **y** en al
    menos un tercio de las páginas del documento, con alguna palabra que no es de unidades, o una
    sola palabra que es dirección web o correo;
  - las líneas enteras de membrete al comienzo de la actividad se quitan; al final, la actividad
    se corta donde empieza una línea de pie (entera, o sus tres primeras palabras si la actividad
    se acaba antes), y se quitan rayas de relleno y el número de página colgando;
  - **protección:** la fila que el corte rescata (sin él no estaba respaldada) queda
    `fila_actividad_incompleta` si termina en «de», «y», «no», coma o paréntesis abierto, o si la
    página siguiente trae, antes de su primer código, texto en minúsculas que puede ser su
    continuación. Las filas que ya estaban respaldadas no pasan por esta protección.
- **Trampas encontradas en el diseño** (todas resueltas antes de congelar):
  - en un acuerdo largo (Medellín, 142 folios) la tabla del CIIU se repite y sus líneas aparecen
    en tres páginas: sin el «tercio de las páginas», se cortaban actividades reales («Otras
    actividades complementarias al transporte» → «Otras»);
  - una palabra larga suelta («industriales») se tomaba por dirección web: ahora tiene que tener
    forma de web o correo;
  - el membrete va a veces al **comienzo** de la actividad: cortar desde ahí dejaba la fila vacía
    (Sucre, Cisneros, Fusagasugá);
  - la fila a la que se le pega el pie es justo la última de la hoja y puede seguir en la otra
    (Marsella: «… bolsos de mano y artículos»): de ahí la protección;
  - la primera versión de la protección también ponía amarillas 18 filas que ya eran verdes y
    estaban bien: por eso solo se aplica a las filas rescatadas.
- **Medición más exigente:** la comparación automática de `medir` acepta que el revisor copie solo
  el comienzo de la actividad, así que no vería una actividad cortada. En esta ronda se pidió a los
  revisores la actividad completa, aunque siga en el folio siguiente, y se comparó palabra por
  palabra (script en el apéndice B del handoff `2026-12-05-tabla-tarifas-v6.md`). Resultado: en el control ninguna diferencia; en
  `nuevos2` una de forma (Cajamarca 399, falta «NCP»).

## 4. Dónde queda el amarillo (v6)

| Motivo | `ajuste` | `nuevos` | `nuevos2` | Qué es, según lo visto |
|---|---|---|---|---|
| `fila_sin_unidad` | 11 | **1.429** | **902** | La tabla no dice la unidad en ningún lado (La Ceja, Abejorral, Jesús María, Tibacuy…). Suponer «por mil» es decisión tributaria: para un experto |
| `fila_codigo_repetido` | 73 | 58 | **129** | El mismo código con tarifas distintas en el documento. Docs: El Roble 40, Sucre 28 (`ajuste`); Marsella 25, Miraflores 13, Sutatausa 12 (`nuevos`); Cajamarca 36, Bolívar 36, Guateque 25, Socorro 16 (`nuevos2`). No se ha estudiado |
| `fila_actividad_distinta` | **162** | 21 | 75 | Lo que dejó la v6: tablas con la actividad **antes** del código (Santa Bárbara 83, Tausa 15: en el texto plano la descripción queda del otro lado del código), número de grupo en medio de la actividad (El Peñón: «… y 102 tubérculos»), membrete «Hoja 32 – 213» al comienzo (Cucunubá). En `nuevos2`: Socorro, Galán, Jericó, Panqueba |
| `fila_sin_codigo` | 94 | 148 | 77 | Títulos de grupo, segundas tablas sin códigos, celdas sueltas. No pueden ser verdes; se quedan para que el estudiante las vea |
| `fila_varias_tarifas` | 102 | 128 | 55 | Varias tarifas en la fila (columnas por tamaño o régimen). Docs: Cisneros 61, Santa Bárbara 37; Silvania 22, Guatapé 19, Apía 17; Capitanejo 20, Casabianca 15 |
| `fila_orden_distinto` | 82 | 117 | 82 | Tarifas distintas en el tramo del texto plano: filas que el lector no arma (Páez 1083), parágrafos con números después de la última fila |
| `fila_sin_tarifa` | 130 | 77 | 11 | Fila sin número de tarifa |
| `fila_no_aplica` | 56 | 108 | — | «N/A»: convención sin experto, amarilla |
| `fila_tarifa_cero` | 40 | 31 | 57 | Tarifa 0: convención sin experto, amarilla |
| `fila_actividad_incompleta` | 35 | 33 | 13 | Nuevo en la v6: rescatadas del pie que podrían seguir en otra hoja |
| `fila_sin_actividad` | 19 | 5 | 22 | Sin texto de actividad |
| `fila_unidad_no_por_mil` | 4 | — | — | Unidad «por mes/día» |

## 5. Detalles de forma en filas verdes (no son errores de tarifa ni de actividad)

Los revisores dieron estas filas por correctas, pero el estudiante vería ruido:

- **Sigla «NCP» al final se pierde:** `sin_titulo_final` quita palabras en MAYÚSCULAS al final como
  si fueran el título de la sección siguiente («Otras actividades industriales NCP» → «… industriales»,
  Cajamarca 399).
- **Código de grupo dentro de la actividad:** «… otros productos 205 alimenticios …» (Panqueba,
  el 205 de la columna vecina a la altura de la línea); «101-02 Fabricación …» y «107-01 …» con
  guion (San Antonio, Cajamarca, Casabianca); «107 productos de caucho» (San Rafael).
- **Sucre 4111** quedó mejor en la v6 (sin el «411» que dejaba el membrete).

## 6. Lo que se aprendió (sirve para las rondas que vengan)

- **Un número suelto al borde de la página no es prueba de numeración:** las tarifas suben de
  página en página y la imitan.
- **«Se repite en varias páginas» no basta para decir «es pie»** en acuerdos largos: la tabla del
  CIIU se copia en varias partes. Usar proporción de páginas.
- **La última fila de la hoja es la de mayor riesgo**: puede seguir en la otra. Cualquier regla que
  la rescate necesita una protección de continuación.
- **La comparación de `medir` es tolerante con la actividad** (primera palabra y la mitad de las
  palabras). Cuando la regla toca el texto de la actividad, pedir a los revisores la actividad
  completa y comparar palabra por palabra.
- **Comparar contra la versión anterior completa** (todas las filas, no solo las verdes) antes de
  medir: así se vieron las filas vacías y las verdes perdidas en el diseño de la v6.
- **Una protección nueva no debe tocar lo que ya estaba medido**: se aplica solo a lo que la regla
  nueva rescata.

## 7. Archivos de la sesión

- Código: `motor/src/motor/tabla_tarifas.py` (`pie_de_pagina`, `lineas_de_pie`, `quitar_pie`,
  `cortar_pie`, `incompleta`, `sigue_en_la_pagina_siguiente`, `_numeros_tarifa`; cambios en
  `comprobar` y `tabla_verificada`), `motor/src/motor/tarifas_ciiu.py` (`leer_filas(...,
  cinco_cifras=False)`, columna de agrupación).
- Pruebas: `motor/tests/test_tabla_tarifas.py`, `motor/tests/test_tarifas_ciiu.py`.
- Revisiones (en git, `motor/catalogo/`): `revision_tabla_{agrupacion,orden,cinco,pie}_{n2,ctl}.csv`
  y sus `decisiones_tabla_*`, más `adjudicacion_tabla_orden_ctl.csv` y
  `adjudicacion_tabla_cinco_n2.csv`.
- Datos (fuera de git, `datos/extraccion/`): `tabla_tarifas_{ajuste,nuevos,nuevos2}.csv` (v6) y
  respaldos `_v1`, `_v2`, `_v31`, `_v4`, `_v5`, `_v51`; claves `revision_tabla_*_clave.csv` (los
  revisores no deben verlas).
- Informe técnico: `docs/informes/tabla-tarifas.md` (rondas 1 a 6, límites y pendientes).
- `prueba` no se tocó.
