# Verde verificado: semáforo por valor — 2026-12-01 (Hito 1)

## Qué cambia

Hasta ahora, verde quería decir «el modelo dio una cita que existe y el bloque pasó el
semáforo estricto». Ahora quiere decir **«un programa comprobó este valor contra el PDF»**.
La unidad de decisión es el **valor** de cada campo, no el bloque. No hay segundo modelo: todo
es determinista.

Código: `motor/src/motor/verde_verificado.py` (regla), `motor/src/motor/eval_valor.py`
(evaluación), cambios en `extractor.py` (prompt y lectura), `corrida.py` (columnas) y `cli.py`
(comandos `verde-valor` y `evaluar-valor`).

## 1. Cita por valor (prompt nuevo)

El modelo devuelve cada campo como un objeto con su propia evidencia:

```json
"campos": {"<clave>": {"valor": "si", "unidad": null,
                        "cita": "texto literal corto", "pagina": 12, "no_regulado": false}}
```

- `si`: la frase que nombra el elemento.
- Número: la frase que contiene el número tal como está escrito.
- `no`: el encabezado del artículo que regula el elemento. Si el acuerdo no regula el tema,
  `cita: null` y `no_regulado: true`.
- `otra` / `otros` / `cuál`: la frase que nombra el elemento adicional.

La cita del bloque se mantiene, porque es la que verifica la presencia y dispara el reintento.
Las citas de los valores no disparan reintentos, así que no cuestan llamadas extra.

**Compatibilidad.** `RespuestaModelo` acepta tres formatos: el viejo (`"campos": {"k": "si"}`),
el intermedio (`citas` sueltas) y el nuevo. Un valor sin cita propia toma prestada la del
bloque (`fuente_cita = bloque`). El prompt viejo se conserva como `SISTEMA_BLOQUE`, así que
`armar_mensajes(..., sistema_txt=SISTEMA_BLOQUE)` rearma los mensajes de las corridas viejas.
La prueba de huellas de los mensajes sigue protegiendo el contenido de cada bloque.

**Columnas nuevas del CSV de extracción:** `no_regulado`, `cita_valor`, `pagina_valor`,
`fuente_cita`, `pagina_valor_encontrada`, `semaforo_valor`, `motivo_valor`, `resumen_bloque`.
Las columnas `semaforo`, `semaforo_base` y `motivo_semaforo` del bloque siguen igual para poder
comparar.

## 2. Regla por valor

Un valor es **verde** solo si pasa todas las comprobaciones que le tocan. Si falla una, es
**amarillo** y en `motivo_valor` quedan todos los motivos, separados por `;`. Un bloque que el
modelo no encontró es **sin extracción** en todos sus valores.

| Paso | Aplica a | Comprobación | Motivo si falla |
|---|---|---|---|
| a | todos | La cita aparece literal en el folio anotado (`verificar_cita` con estado `pasa`) y no está repartida entre dos folios. | `sin_cita`, `cita_no_verificada:<estado>`, `cita_entre_folios` |
| b | todos | El artículo de la cita no es de otro tributo (`tributo_ajeno`, igual que `otro_tributo`) **y** el encabezado que decide (título del artículo, capítulo, título o línea en mayúsculas) **nombra el ICA**. | `otro_tributo:<t>`, `ica_no_nombrado`, `sin_ubicacion` |
| c | números | El número, llevado a por mil según la unidad que lo sigue (0,7 % = 7, R10), aparece en la cita. No cuentan los extremos de rango («del 2 al 8 por mil»), los números de referencias normativas o códigos («artículo 8», «Acuerdo 020», «CIIU») ni las fechas. En Tarifas, la cita además nombra la sección: su categoría (industrial, comercial, financiera, servicios) o una palabra distintiva de su nombre. «Industria y comercio» no cuenta. Un número vacío, 0 o `no_aplica` no se comprueba. | `numero_no_en_cita`, `seccion_no_en_cita`, `numero_sin_valor` |
| d | `si` | El concepto del campo aparece en la cita o en el artículo citado, y no solo en frases negadas («no son sujetos pasivos…», «salvo…», R11). La negación no se mira en Actividades No Sujetas, porque ahí la negación es el tema. | `sin_soporte`, `si_negado` |
| e | `no` | El concepto **no aparece en ningún artículo del ICA de todo el documento** (R02). Si aparece, el valor es amarillo: posible `si` omitido. | `concepto_en_documento:<folio>` |
| — | genéricos y texto libre | Verde solo con una cita **propia** del valor, verificada (a) y del ICA (b). Un `no` genérico nunca es verde, porque «no hay ningún elemento adicional» no se puede comprobar con palabras clave. | `generico_sin_cita_propia`, `generico_no` |
| — | presencia | `si`: concepto del bloque en la cita o en el artículo (`CONCEPTOS_PRESENCIA`). `no` con el bloque encontrado: amarillo. | `presencia_no` |

**Resumen del bloque** (`resumen_bloque`): `todo_verde` si todos sus valores son verdes,
`parcial` si alguno no lo es, y `sin_extraccion` si el modelo no encontró el bloque.

### Conceptos

- **Presencia (`si`), estricta.** Se usan los conceptos de `semaforo_estricto.CONCEPTOS`, que
  quedan congelados. Por encima va `CONCEPTOS_VERDE`, que es más estricto para los campos
  donde el concepto viejo aceptaba algo vecino. Ejemplos:
  - `industriales` exige «industriales» o «sede fabril». «Industrial» suelto también es la
    CIIU, y «industria y comercio» es el nombre del impuesto.
  - `nacion$` exige la palabra exacta, porque «nacional» no cuenta.
  - `ley_1819_de_2016` exige «1819» (R03).
  - `margen_bruto…` exige «mayorista» o «minorista».
  - `fiducias` ya no acepta «patrimonios autónomos».

  Una raíz que termina en `$` exige la palabra exacta. «Industria y comercio» se colapsa a
  `ica` antes de buscar, en todos los textos.
- **Ausencia (`no`), amplia.** Es la unión del concepto estricto, el del semáforo estricto y
  los sinónimos de `CONCEPTOS_AUSENCIA`: «temporal», «natural», «salud», «28», «1333», etc.
  Las raíces solo tienen que caer a 20 palabras o menos unas de otras, contra 8 en la búsqueda
  de presencia. La búsqueda no perdona negaciones. Si se duda, el concepto «aparece» y el
  valor queda amarillo.

### Riesgos de la regla e (`no`) y falsos positivos conocidos

Un falso verde en un `no` exige que se cumplan dos cosas a la vez: el acuerdo regula el
elemento y el concepto no se encuentra en ningún artículo que el programa atribuye al ICA. Eso
pasa en tres casos:

1. **Sinónimo no previsto.** El acuerdo nombra el elemento con palabras que no están en
   ninguna alternativa. La mitigación es la búsqueda amplia y los sinónimos de ausencia. El
   riesgo residual está en los campos con conceptos armados desde el nombre o con pocas formas.
2. **Artículo del ICA mal atribuido a otro tributo.** El concepto aparece, pero en una línea
   que `_tributos_por_linea` asigna a otro tributo, por ejemplo un capítulo de avisos y
   tableros dentro del ICA o un encabezado mal leído. La decisión es la misma de
   `tributo_ajeno`, que en ajuste se mostró sólida. Lo que no se sabe atribuir cuenta como
   ICA, lo que es conservador.
3. **Texto ausente del PDF.** El artículo está escaneado sin OCR o la tabla es una imagen.
   Entonces la búsqueda no lo ve y el `no` sale verde. El problema es del corpus, no de la
   regla: hay que marcar los documentos con folios sin texto (pendiente, ver «Lo que falta»).

Falsos amarillos (cobertura perdida, no error): el concepto aparece en un artículo del ICA que
no regula el elemento. Por ejemplo, «personas naturales» en el artículo de declaración o
«consorcios» en la retención (R07). En ajuste son 488 de los 542 `no` que la regla e manda a
amarillo. Los otros 54 eran errores reales: `si` omitidos.

En ajuste, **ningún `no` verde está errado (155/155)**.

## 3. Línea de base en ajuste (extracciones viejas, una cita por bloque)

Se recalculó el semáforo por valor sobre `datos/extraccion/extracciones_ajuste_completa.csv`,
que solo tiene el grupo `ajuste`. Cada valor tomó prestada la cita de su bloque. Se compara
contra el oro corregido (overlay `motor/catalogo/oro_correcciones.csv`), con las mismas
referencias y exclusiones que `motor evaluar`. **El grupo `prueba` no se miró.**

```
uv run motor verde-valor        # escribe datos/extraccion/valores_ajuste_completa.csv
uv run motor evaluar-valor      # imprime la tabla y escribe verdes_errados_ajuste_completa.csv
```

| Hoja | Precisión verde | Precisión amarillo | Sin extracción | Cobertura verde |
|---|---|---|---|---|
| **Total** | **99,0 % (1060/1071)** | 78,1 % (858/1099) | 0,0 % (0/9) | **49,2 %** (1071/2179) |
| Actividades No Sujetas | 99,7 % (285/286) | 88,2 % (75/85) | 0,0 % (0/4) | 76,3 % (286/375) |
| Elementos del tributo | 98,7 % (734/744) | 84,8 % (627/739) | 0,0 % (0/5) | 50,0 % (744/1488) |
| Tarifas | 100,0 % (41/41) | 56,7 % (156/275) | — | 13,0 % (41/316) |

Comparación con los semáforos por bloque, en el mismo grupo, con el mismo oro y por valor:

| Semáforo | Precisión verde | Errores en verde | Cobertura verde |
|---|---|---|---|
| Base por bloque | 91,3 % | 166 | 87,7 % |
| Estricto por bloque (vigente) | 92,5 % | 131 | 80,0 % |
| **Por valor (este)** | **99,0 %** | **11** | **49,2 %** |

Verdes por clase de valor: `si` 877/888, `no` 155/155 y números 28/28.

La cobertura baja porque, con una sola cita por bloque, muchos valores no se pueden comprobar
sin una cita propia. Motivos de amarillo, con la proporción de valores correctos entre ellos:

| Motivo | Valores | Correctos |
|---|---|---|
| `concepto_en_documento` (`no` con el concepto en el ICA) | 542 | 488 |
| `numero_no_en_cita` (la cita del bloque no trae la tarifa) | 192 | 145 |
| `generico_sin_cita_propia` | 157 | 125 |
| `generico_no` | 116 | 99 |
| `sin_valor` | 75 | 4 |
| `sin_soporte` | 71 | 55 |
| `otro_tributo` | 41 | 24 |
| `ica_no_nombrado` | 28 | 21 |
| `seccion_no_en_cita` | 10 | 7 |
| otros (`cita_*`, `sin_ubicacion`, `presencia_no`, `no_aplica`) | 11 | 7 |

Los números y los genéricos son los que más debería recuperar el prompt nuevo. Con citas
propias, la tarifa y el elemento adicional vienen en su propia frase.

### Calibración (solo ajuste)

| Paso | Precisión verde | Verdes errados | Cobertura |
|---|---|---|---|
| Regla inicial (conceptos del semáforo estricto, número en la cita) | 98,2 % | 20 | 52,4 % |
| + conceptos estrictos, «industria y comercio» colapsado, número sin rangos, referencias ni fechas, sección en tarifas | 98,8 % | 13 | 50,0 % |
| + b exige que el encabezado nombre el ICA (**elegida**) | **99,0 %** | **11** | **49,2 %** |

Cada endurecimiento salió de un verde errado concreto:

- `industriales` sostenido por «industria y comercio» y por la CIIU;
- `gas propano` sostenido por «combustibles»;
- `transporte terrestre` sostenido por «transporte de gas»;
- tarifas tomadas de la horquilla «del 2 al 8 por mil» o de la fila de otra sección;
- sujetos pasivos citados de un artículo general de todos los tributos.

### Verdes errados (para adjudicar)

`datos/extraccion/verdes_errados_ajuste_completa.csv` trae la cita completa. La columna
«Revisión ciega» es la decisión que ya tiene el ítem en `motor/catalogo/oro_revision_ajuste.csv`.

| Doc | Bloque / campo | Valor | Oro | Folio | Revisión ciega | Lectura preliminar |
|---|---|---|---|---|---|---|
| 0daa9849 | base_gravable_especial / distribución ingresos transporte terrestre | si | no | 30 | sin cambio | El artículo de bases especiales menciona «transporte terrestre automotor». Hay que ver si fija la distribución entre empresa y propietario. |
| 0daa9849 | causación del ingreso / facción del año | si | no | 34 | duda | «Se causará desde la iniciación de su actividad»: R04 diría `si`. El revisor no ubicó el artículo de causación. |
| 14d1d1a3 | hecho_generador / realización indirecta | si | no | 42 | sin cambio | «Que se desarrollen directa o indirectamente». |
| 35a80f80 | no sujetas / propiedad horizontal | si | no | 65 | corregido a `no` (R02) | La región del art. 91 incluye un texto sobre propiedades horizontales. Probable fin de artículo no detectado: la región se pasa al artículo siguiente. |
| 5609a015 | causación SPD / energía de empresas no generadoras | si | no | 26 | duda | El numeral 3 trae «compraventa de energía… por empresas no generadoras». El revisor anotó una errata. |
| 8744b2c5 | hecho_generador / con establecimiento | si | no | 14 | sin cambio | Artículo de **hecho imponible**: «en forma permanente u ocasional… con establecimientos de comercio o sin ellos». Es el caso R06. |
| 8744b2c5 | hecho_generador / de forma ocasional | si | no | 14 | sin cambio | Ídem. |
| 8744b2c5 | hecho_generador / de forma permanente | si | no | 14 | sin cambio | Ídem. |
| 8744b2c5 | hecho_generador / sin establecimiento | si | no | 14 | sin cambio | Ídem. |
| f96c9071 | base_gravable_especial / cooperativas de trabajo asociado | si | no | 27 | sin cambio | «Distribución de los ingresos en las cooperativas de trabajo asociado» en el artículo de bases especiales. |
| f96c9071 | base_gravable_especial / industriales | si | no | 27 | sin cambio | «Actividades industriales siendo el municipio… la sede» en el mismo artículo. |

Los 11 son `si` que el oro deja en `no`. En 9 de ellos el concepto **está** en el artículo
citado. La diferencia con el oro es de criterio: R04, R06, R07 o que el artículo regule ese
elemento y no uno vecino. Ninguna búsqueda de palabras clave distingue eso. El caso 35a80f80
sí es un defecto de la región (fin de artículo). Hay que adjudicarlos uno por uno. Si el oro
se mantiene, son el límite de la regla d con citas de bloque. Con el prompt nuevo, la cita
propia del `si` reduce la región al texto que el modelo señala, pero el concepto del artículo
sigue pudiendo sostenerlo (paso d: «en la cita o en el artículo citado»).

## Lo que falta para la corrida real con el prompt nuevo

1. **Correr la extracción del grupo de ajuste** con el prompt de cita por valor. El prompt de
   sistema cambió, así que ninguna respuesta guardada en la caché local sirve: se paga todo.
   - Llamadas: unas **520** (510 bloques = 30 documentos × 17 bloques, más ~2 % de
     reintentos, como en la corrida anterior).
   - Costo: la corrida anterior costó 2,66 USD (4,75 M tokens de entrada, 64,8 M de caché y
     0,27 M de salida). Con citas por valor, la salida se estima en unas 3 veces
     (~0,8 M tokens). El estimado es **~3,2–3,6 USD**, por debajo del tope de 10 USD.
     `motor extraer` muestra el estimado antes de confirmar, con `SALIDA_ESTIMADA_TOKENS`
     subido a 3000.
   - `max_tokens` sube a 12 000 (`MAX_TOKENS_EXTRACCION`), porque el bloque de Tarifas, con 38
     campos y sus citas, no cabe en 4000. La documentación de DeepSeek (context7,
     `api-docs_deepseek`) admite hasta 384K.

   Comandos, desde `motor/`:

   ```
   uv run motor extraer --grupo ajuste --estrategia completa
   uv run motor verde-valor --grupo ajuste
   uv run motor evaluar-valor --grupo ajuste
   ```

   `extraer` ya escribe `semaforo_valor` en el CSV. `verde-valor` lo recalcula de forma
   idempotente y respeta `fuente_cita = propia`.
2. **Adjudicar los verdes errados** de la corrida nueva antes de mirar `prueba`. Si aparece un
   error que se pueda atrapar sin perder la regla, se endurece. Si no, se documenta.
3. **Congelar y medir `prueba` una sola vez**, con `--grupo prueba`, recién después del paso 2.
4. **Pendientes conocidos:**
   - marcar como no verificables los `no` de documentos con folios escaneados sin texto
     (riesgo 3 de la regla e);
   - corregir el fin de región cuando el artículo siguiente no se detecta (35a80f80);
   - el riesgo de las tarifas: un número presente en la cita y una sección nombrada no
     garantizan que el mínimo o el máximo de la sección sean ese número cuando la cita trae
     varias filas.

No se hizo ninguna llamada a la API en este hito. Todo se probó con transportes falsos, y la
línea de base usa las respuestas ya guardadas en el CSV.

---

## Hito 1b — 2026-12-01: corrida real con cita por valor y endurecimiento a cero errores

Partida: la extracción de ajuste con el prompt de cita por valor (OpenCode Go, 30 documentos)
y el overlay del oro corregido tras la revisión ciega de 150 verdes. Con la regla del Hito 1,
`evaluar-valor` daba un verde de **92,0 % (1144/1243)**: No Sujetas 99,6 %, Elementos 97,7 % y
Tarifas 64,9 %. Había 99 verdes errados, 81 de ellos en Tarifas. Todo se calibró con ajuste:
no se miró `prueba` ni se llamó a la API.

### Cambios (ninguna regla anterior se relajó)

1. **Tarifas sin verde** (`tarifa_sin_recalculo`). El chequeo c dejaba pasar números de
   cláusula («4.5») y valores intermedios que no son ni el mínimo ni el máximo de la sección.
   Hasta que exista el recálculo determinista desde la tabla (Hito 2), ningún valor numérico
   de la hoja Tarifas es verde. El chequeo de sección quedó sin uso y se retiró; el de número
   en la cita sigue para los números de otras hojas (base presunta).
2. **`otra` / `otros` nunca son verdes** (`generico_no_verificable`). De los errores que
   quedaban, 10 eran de este tipo:
   - «en concordancia con el art. 196 del Decreto 1333» (R05);
   - «art. 28 del Estatuto Tributario» (R03);
   - «y demás entidades…» (cláusula abierta, R08);
   - el artículo de causación de servicios públicos citado como «otra» base especial;
   - y casos parecidos.

   Saber si el elemento es concreto y no repite otro campo es un juicio que las palabras
   clave no resuelven. `cuál` (texto libre) solo es verde con una cita propia que contenga
   todas sus palabras.
3. **`si` de campos cuyo criterio pide más que nombrar el concepto**
   (`si_requiere_criterio`, lista `CAMPOS_SI_CON_CRITERIO`). Cada campo de la lista salió de
   un error de ajuste:

   | Campo | Por qué el concepto no basta |
   |---|---|
   | `industriales` | «Base gravable de las actividades industriales» puede ser la regla general, no una base especial (3 errores). |
   | `impuesto_al_consumo` | Una mención del impuesto al consumo no es la regla para sus distribuidores. |
   | `energia_electrica_de_empresas_no_generadoras` | El criterio exige destinatarios que **no** sean usuarios finales; la cita decía «sean usuarios finales». |
   | `condiciones_de_periodicidad_si_son_mas_de_un_periodo` | La fracción de año no es un período compuesto de varios. |
   | `faccion_del_ano_inicio_fin` | R04: caso dudoso, con un `si` del modelo citado fuera del artículo de causación. |
   | `ips_y_eps_por_los_ingresos_del_pos` | «No forman parte de la base gravable» no es «no sujetos». |

4. **Sinónimos de ausencia (regla e).** Hay pruebas nuevas para los dos casos de la muestra:
   «explotación de canteras y minas» en un numeral de no sujetas y «a partir del primer
   ingreso gravable». Los dos ya los encuentra la búsqueda amplia y los manda a amarillo. En
   ajuste, ningún `no` verde quedó errado.

**Variante descartada:** exigir que el título del artículo citado nombre el elemento del
bloque (R01, «en el artículo que regula ese elemento»). En ajuste no atrapó ningún error y
mandaba a amarillo 100 valores correctos. Se midió y se retiró.

### Resultado en ajuste (cita por valor, oro corregido)

| Hoja | Precisión verde | Precisión amarillo | Cobertura verde |
|---|---|---|---|
| **Total** | **100,0 % (931/931)** | 76,6 % (1038/1355) | **40,6 %** (931/2295) |
| Actividades No Sujetas | 100,0 % (256/256) | 94,8 % (110/116) | 68,1 % (256/376) |
| Elementos del tributo | 100,0 % (661/661) | 88,6 % (729/823) | 44,4 % (661/1489) |
| Tarifas | 100,0 % (14/14, solo presencia) | 47,8 % (199/416) | 3,3 % (14/430) |

**Verdes errados que quedan: ninguno.** Un 100 % medido en el mismo grupo con que se calibró
no garantiza el 100 % en `prueba`: cada regla nueva salió de un error de ajuste.

### Qué frena la cobertura y qué falta

Valores evaluables en amarillo cuyo único motivo es una regla, con los que estaban correctos
entre ellos:

| Motivo único | Valores | Correctos |
|---|---|---|
| `tarifa_sin_recalculo` | 280 | 161 |
| `concepto_en_documento` | 259 | 235 |
| `generico_no_verificable` | 124 | 107 |
| `cita_no_verificada` | 119 | 116 |
| `si_requiere_criterio` | 48 | 40 |
| `sin_soporte` | 41 | 39 |

- **Citas propias demasiado cortas.** De las filas con cita no verificada, 611 son
  `no_verificable`: la cita del valor (por ejemplo «personas naturales») tiene menos de
  `MIN_CHARS_CITA`. Hay dos salidas sin relajar la verificación: pedir en el prompt una
  frase completa de al menos 40 caracteres, o verificar la cita corta como subcadena literal
  dentro del artículo de la cita del bloque, que ya está verificada. Las dos se pueden medir
  en ajuste sin llamadas, salvo la del prompt.
- **Hito 2:** recálculo determinista del mínimo y el máximo de cada sección desde la tabla.
  Es lo único que puede devolver tarifas al verde.
- `concepto_en_documento` es el precio de la regla e. Bajarlo exige distinguir el artículo que
  regula el elemento de los que solo lo nombran (R07), y eso hoy no se puede hacer sin
  errores.

---

## Hito 1c — 2026-12-01: más cobertura sin perder el 100 %

Toda la calibración se hizo con ajuste. No se miró `prueba` ni se llamó a la API.

### 1. Cita propia corta, verificada contra un ancla

Antes, una cita propia de menos de `MIN_CHARS_CITA` (30) caracteres, como «personas
naturales», quedaba como `no_verificable`: eran 611 filas. Ahora se acepta si aparece
**literal**, con palabras completas y sobre el texto normalizado, en uno de dos lugares:

1. dentro del artículo de la cita del bloque, cuando esa cita está verificada (estado `pasa`,
   sin repartirse entre folios); o
2. **una sola vez** en el folio anotado del valor. Si aparece dos veces, la cita es ambigua y
   el valor queda amarillo.

Después se aplica el paso b (el artículo nombra el ICA y no es de otro tributo) sobre el
artículo donde cayó la cita, y luego el resto de la regla.

**Umbral contra coincidencias por azar:** la cita corta necesita al menos **2 palabras con
contenido**, es decir, no artículos ni preposiciones y de 3 letras o más, y al menos **12
caracteres** normalizados. Así, «los consorcios» o «los demás» quedan amarillos con
`cita_corta_insuficiente`. Si la cita no aparece literal en ningún lado, el motivo es
`cita_corta_no_encontrada`.

### 2. Búsqueda del `no` (`concepto_en_documento`): se deja como está

Se midieron dos filtros en ajuste. Ninguno aplica en Actividades No Sujetas, porque ahí la
negación es el tema.

| Variante | Verde | Cobertura | Efecto |
|---|---|---|---|
| Sin filtros (**elegida**) | 100 % (1038/1038) | 45,2 % | — |
| No contar apariciones negadas | 100 % (1040/1040) | 45,3 % | +2 valores |
| No contar apariciones en artículos de exclusión (título con no sujetas, exclusiones, prohibiciones o exenciones) | — | — | sin medir: la expresión regular tenía un error (corregido el 2026-12-02) y el filtro nunca se aplicó |
| Las dos | 100 % (1040/1040) | 45,3 % | +2 valores (solo actuó la negación) |

Ganar 2 valores no justifica abrir una vía para que pase un `si` omitido: un artículo puede
negar una forma y afirmar otra. Los filtros quedan en el código, apagados
(`NEGACION_EN_AUSENCIA` y `EXCLUSION_EN_AUSENCIA`). De los 537 amarillos con
`concepto_en_documento`, 488 son correctos. Casi todos son conceptos que aparecen en
artículos del ICA que no regulan el elemento, como la declaración o la retención (R07).
Distinguirlos no se puede hacer sin riesgo con palabras clave.

### Cobertura verde en ajuste, antes y después

El verde se mantiene en 100 % en todas las hojas.

| Hoja | Antes (Hito 1b) | Después (Hito 1c) |
|---|---|---|
| **Total** | 40,6 % (931/2295) | **45,2 % (1038/2295)** |
| Actividades No Sujetas | 68,1 % (256/376) | **74,5 % (280/376)** |
| Elementos del tributo | 44,4 % (661/1489) | **50,0 % (744/1489)** |
| Tarifas | 3,3 % (14/430) | 3,3 % (14/430) |

El amarillo acierta el 74,6 % (931/1248). Verdes errados: **ninguno**.

---

## Regla congelada para prueba

Es la regla vigente en `motor/src/motor/verde_verificado.py`, en el commit que agrega esta
sección. Se fijó solo con ajuste. Para medir `prueba` **una sola vez**, sin tocar la regla
después:

```
uv run motor verde-valor --grupo prueba
uv run motor evaluar-valor --grupo prueba
```

El primer comando requiere `datos/extraccion/extracciones_prueba_completa.csv`, extraído con el
prompt de cita por valor.

Un valor es **verde** solo si pasa todo lo que le corresponde. Si no, es **amarillo**, con
todos sus motivos en `motivo_valor`. Si el modelo no encontró el bloque, sus valores son **sin
extracción**.

1. **Cita (a).**
   - Cita de 30 caracteres o más: tiene que aparecer literal en el folio anotado
     (`verificar_cita` con estado `pasa`, sin repartirse entre dos folios).
   - Cita propia más corta: necesita 2 o más palabras con contenido y 12 o más caracteres, y
     tiene que estar literal dentro del artículo de la cita del bloque (verificada) o una sola
     vez en su folio.
   - Una cita prestada del bloque (formato viejo) se verifica como cita del valor.
2. **ICA (b).** El artículo donde cae la cita no es de otro tributo (`tributo_ajeno`) y el
   encabezado que decide (título del artículo, capítulos, títulos o líneas en mayúsculas)
   nombra el ICA.
3. **Tarifas.** Ningún valor numérico de la hoja Tarifas es verde
   (`tarifa_sin_recalculo`), hasta el Hito 2.
4. **Otros números.** El número aparece en la cita. No cuentan los extremos de un rango, los
   números de referencias normativas o códigos, ni las fechas. Un valor vacío, 0 o
   `no_aplica` es amarillo.
5. **`si`.**
   - Nunca es verde en `CAMPOS_SI_CON_CRITERIO`: `industriales`, `impuesto_al_consumo`,
     `energia_electrica_de_empresas_no_generadoras`,
     `condiciones_de_periodicidad_si_son_mas_de_un_periodo`, `faccion_del_ano_inicio_fin` e
     `ips_y_eps_por_los_ingresos_del_pos`.
   - En los demás campos, el concepto estricto (`CONCEPTOS_VERDE` y, si el campo no está ahí,
     `semaforo_estricto.CONCEPTOS`, con «industria y comercio» colapsado) tiene que aparecer
     en la cita o en el artículo citado, y no solo negado. La negación no se mira en
     Actividades No Sujetas.
6. **`no`.** El concepto amplio (el estricto, el del semáforo estricto y
   `CONCEPTOS_AUSENCIA`, con las raíces a 20 palabras o menos) no aparece en ningún artículo
   atribuido al ICA ni de tributo desconocido, en todo el documento. Las negaciones y los
   artículos de exclusión **sí** cuentan como aparición.
7. **Genéricos.**
   - `otra` y `otros` (Sí/No) nunca son verdes.
   - `cual` y los demás textos libres: solo con una cita propia, verificada, del ICA, que
     contenga todas sus palabras.
8. **Presencia.** `si`: el concepto del bloque (`CONCEPTOS_PRESENCIA`) aparece en la cita o en
   el artículo. `no` con el bloque encontrado: amarillo.

Constantes que forman parte de la regla congelada:

| Constante | Valor |
|---|---|
| `MIN_CHARS_CITA` | 30 |
| `MIN_PALABRAS_CITA_CORTA` | 2 |
| `MIN_CHARS_CITA_CORTA` | 12 |
| `VENTANA_AUSENCIA` | 20 |
| `VENTANA_NEGACION` | 6 |
| ventana de presencia | 8 |
| `EXIGIR_ICA_POSITIVO` | `True` |
| `NEGACION_EN_AUSENCIA` | `False` |
| `EXCLUSION_EN_AUSENCIA` | `False` |

Hay que tener presente que cada regla de los Hitos 1b y 1c salió de errores de ajuste. Un 100
% en ajuste no garantiza un 100 % en prueba: la medición de prueba dirá cuánto de la regla
quedó ajustado al grupo con que se calibró.

---

## Hito 2a — 2026-12-02: correcciones tras la medición de prueba y holdout `nuevos`

Prueba se midió una sola vez con la regla congelada v1 (etiqueta `verde-congelado-v1`). Con el
oro corregido tras la revisión ciega de 158 verdes, el verde acertó el **99,2 % (3333/3360)**
con 48,2 % de cobertura: 6 errores claros y 21 dudas. Desde aquí, **prueba deja de ser una
medición limpia**, porque sus casos se usaron para entender las causas. La medición final es el
holdout `nuevos`, sin oro y con revisión ciega.

### Los «verdes `no` errados» (W049 y W117) no lo eran

En los dos casos el modelo respondió **`si`** con cita propia y el valor salió verde:

- W049: «ya sea que se cumplan en forma permanente u ocasional», f. 65.
- W117: cita en el bloque de bases especiales, f. 54.

El `no` era el valor del oro, y la revisión lo corrigió a `si`. Son verdes `si` correctos, no
verdes `no` errados. El chequeo e tampoco falla en esos documentos: la búsqueda de ausencia
encuentra «permanente» (f. 65) y «cooperativas… de trabajo asociado» (f. 54–55) en artículos
del ICA, así que un `no` habría quedado amarillo.

La clave de la revisión (`revision_verdesp_prueba_clave.csv`) los etiqueta como `acierto`,
probablemente porque la celda de oro estaba fuera del denominador al armarla. Conviene revisar
cómo se arma esa etiqueta. No se encontró una causa general que corregir en la regla. El riesgo
de un `no` verde errado que el oro comparte sigue existiendo, y solo se mide con revisión ciega
contra el PDF: para eso está el holdout.

### Reglas nuevas (generales, sin casos a mano)

1. **El artículo citado es el del elemento (R01)** (`motivo_articulo`, para todo `si` de un
   campo; la presencia no entra).
   - Si `ubicar` no identifica el título del artículo (texto suelto, parágrafo sin su
     artículo), el motivo es `articulo_no_identificado`. Cubre W019 (TIC) y W020 (propiedad
     horizontal).
   - Si el título no nombra el elemento del bloque (`TITULOS_BLOQUE` o, si no está ahí,
     `CONCEPTOS_PRESENCIA`), el motivo es `articulo_de_otro_elemento`. Cubre W023 («otros
     ingresos operacionales»), W132 («base legal») y W028 (art. 28 del ET dentro de un
     artículo de tarifas).
   - **Base gravable especial**: el título del artículo o el encabezado que lo agrupa debe
     decir «especial», porque el criterio pide reglas de base *especial*. Cubre W010 («base
     gravable y cumplimiento de las obligaciones de los patrimonios autónomos»).
2. **Artículos de exenciones** (`articulo_de_exenciones`). Una no sujeta citada de un artículo
   cuyo título es de exenciones (exención, exento, exoneración) y no de no sujeción no es
   verde. Cubre W005 (exportaciones) y las dudas W080 y W149.
3. **Remisión genérica** (`remision_generica`), según la decisión de la revisión. En el bloque
   de no sujetas, ningún campo (ni `si` ni `no`) es verde si el artículo citado remite a la ley
   en vez de enumerar. Se considera que remite cuando nombra la Ley 14 de 1983 (art. 39), el
   Decreto 1333 de 1986 o su art. 259, **y** además se cumple una de estas dos condiciones:
   - usa una fórmula de remisión («las determinadas / establecidas / señaladas… por el
     artículo…»);
   - enumera menos de 3 conceptos de los campos del bloque.

   Cubre las 15 dudas de Turmequé y Villa de Leyva.
4. **Conceptos.**
   - `asociaciones_profesionales_sin_lucro` y `asociaciones_gremiales_sin_lucro` exigen
     «lucro» junto al concepto (W053, W119).
   - La intermediación de agencias de publicidad y corredores ya no acepta «intermediación»
     sola: exige los intermediarios que nombra el campo (W152).

Ningún umbral se ajustó con métricas de prueba.

### Resultado

| Grupo | Verde | Cobertura v1 | Cobertura v2 |
|---|---|---|---|
| ajuste (calibración) | **100 % (884/884)** | 45,2 % | 38,5 % |
| — No Sujetas | 100 % (246/246) | 74,5 % | 65,4 % |
| — Elementos | 100 % (624/624) | 50,0 % | 41,9 % |
| — Tarifas | 100 % (14/14) | 3,3 % | 3,3 % |
| prueba (solo informativo, ya no es limpio) | 100 % (2739/2739) | 48,2 % | 39,3 % |
| — No Sujetas | 100 % (578/578) | — | 47,6 % |
| — Elementos | 100 % (2129/2129) | — | 42,3 % |
| — Tarifas | 100 % (32/32) | — | 4,4 % |

En ajuste, las reglas nuevas mandan a amarillo `articulo_de_otro_elemento` (112 valores, 110
correctos), `remision_generica` (54 valores, todos correctos) y `articulo_no_identificado` (18
valores, todos correctos).

### Holdout `nuevos` (medición final)

**Selección.** La hace `muestras.seleccionar_nuevos` y queda fija en
`datos/extraccion/nuevos.csv` desde la primera vez.

1. Candidatos: acuerdos del corpus que no están en el set de oro ni en la partición. Se
   excluyen los decretos, los documentos sin texto digital y los que tienen páginas
   corruptas.
2. Por municipio (DANE) se toma el **vigente**: el más reciente y, a igual año, el que no es
   una modificación.
3. Van primero los municipios que no están en el set de oro, para no repetir versiones de un
   acuerdo ya visto.
4. El orden es al azar, con la semilla `config.SEMILLA`.
5. Se toman los primeros **40** cuyo texto nombra «industria y comercio» al menos 3 veces.

**Comandos** (desde `motor/`, sin oro):

```
uv run motor extraer --grupo nuevos --estrategia completa          # llamadas a la API
uv run motor verde-valor --grupo nuevos
uv run motor revision-verdes-armar --grupo nuevos --n 150           # lista ciega y clave aparte
uv run python scripts/revisar_item.py N001 --grupo nuevos           # contexto para el revisor
uv run motor revision-verdes-medir --grupo nuevos                   # precisión, Wilson, regla de 3
```

**Revisión ciega.**

- La lista, en `motor/catalogo/revision_nuevos_verdes.csv`, trae documento, campo, tipo,
  valores permitidos y criterio. **No trae el valor del modelo, su cita ni su folio.**
- El revisor llena `valor_correcto` y `decision` (`valor`, o `duda` si el caso es dudoso).
  Puede agregar `pagina`, `evidencia` y `revisor_nota`.
- La clave, con el valor del modelo y su cita, queda en
  `datos/extraccion/revision_nuevos_verdes_clave.csv`.

**Medición** (`revision-verdes-medir`). Entrega:

- la precisión del verde sobre los ítems decididos;
- el intervalo de Wilson al 95 %;
- la regla de 3: con 0 errores en n ítems, la precisión es al menos 1 − 3/n con 95 % de
  confianza (con 150 ítems, al menos 98 %);
- la cifra pesimista, que cuenta las dudas como errores;
- la lista de errores con su cita.

El comando también acepta otros CSV de decisiones con las columnas `item_id`,
`valor_correcto` y `decision`.

---

## Regla congelada v2

Es la regla de `motor/src/motor/verde_verificado.py` en el commit que agrega esta sección. Se
aplica sin cambios al holdout `nuevos`. Parte de la regla congelada para prueba (v1) y le suma
lo marcado como nuevo:

1. **Paso a**, sin cambios: la cita aparece literal en su folio. Una cita propia corta (2 o más
   palabras con contenido y 12 o más caracteres) vale si aparece literal dentro del artículo
   de la cita del bloque, o una sola vez en su folio.
2. **Paso b**, sin cambios: el artículo no es de otro tributo y su encabezado nombra el ICA.
3. **Tarifas**: nunca son verdes (`tarifa_sin_recalculo`).
4. **Otros números**: el número aparece en la cita. No cuentan los rangos, las referencias
   normativas ni las fechas.
5. **`si`**:
   - nunca es verde en `CAMPOS_SI_CON_CRITERIO`;
   - **nuevo:** el artículo citado tiene un título identificado que nombra el elemento del
     bloque (`TITULOS_BLOQUE` o `CONCEPTOS_PRESENCIA`). En base gravable especial, el título
     o su encabezado dicen «especial». En no sujetas, un artículo de exenciones no sirve;
   - el concepto estricto aparece en la cita o en el artículo citado, y no solo negado
     (`CONCEPTOS_VERDE`, que ahora exige «lucro» en las asociaciones y ya no acepta
     «intermediación» sola).
6. **`no`**: el concepto amplio no aparece en ningún artículo del ICA del documento. Las
   negaciones y las exclusiones cuentan como aparición.
7. **Nuevo, no sujetas**: si el artículo citado remite a la Ley 14 o al Decreto 1333 sin
   enumerar, ningún campo del bloque es verde (`remision_generica`).
8. **Genéricos**: `otra` y `otros` nunca son verdes. `cual` solo es verde con una cita propia
   verificada que contenga todas sus palabras.
9. **Presencia**: `si` es verde con el concepto del bloque en la cita o en el artículo. `no` es
   amarillo.

| Constante | Valor |
|---|---|
| `MIN_CHARS_CITA` | 30 |
| `MIN_PALABRAS_CITA_CORTA` | 2 |
| `MIN_CHARS_CITA_CORTA` | 12 |
| `VENTANA_AUSENCIA` | 20 |
| `VENTANA_NEGACION` | 6 |
| ventana de presencia | 8 |
| `MIN_CONCEPTOS_ENUMERACION` | 3 |
| `EXIGIR_ICA_POSITIVO` | `True` |
| `NEGACION_EN_AUSENCIA` | `False` |
| `EXCLUSION_EN_AUSENCIA` | `False` |
| `N_NUEVOS` | 40 |
| `SEMILLA` (selección) | 20261126 |
| `SEMILLA_VERDES` (muestra para la revisión) | 20261202 |

## Medición final: holdout `nuevos` (2026-12-02)

Regla congelada v2 (etiqueta `verde-congelado-v2`), sin cambios después de congelar. 40 acuerdos
vigentes del ICA que no están en el set de oro, extraídos con OpenCode Go (DeepSeek V4.1 Flash).
1.514 valores verdes; muestra al azar de 150 (semilla fija) revisada a ciegas contra el PDF por
tres revisores que no vieron el valor del modelo ni su cita
(`motor/catalogo/decisiones_nuevos_{1,2,3}.csv`).

| Tipo de campo | Decididos | Correctos | Dudas (el modelo coincide con la mejor lectura) |
|---|---|---|---|
| Sí/No y numéricos | 131 | **131 (100 %)** | 5 (5) |
| Texto libre (`cuales`, `cual`, `sobre_que_base`) | 11 | 3 | 3 |

- **Sí/No y números: 0 errores en 131.** Wilson 95 %: precisión ≥ 97,1 %; regla de 3: error < 2,3 %.
  Las 5 dudas también coinciden con la mejor lectura del revisor.
- **Texto libre: no es comparable como valor.** De los 8 "errores", 5 son paráfrasis equivalentes
  del mismo artículo (N007, N011, N047, N071, N085) y 3 son campos `cual` de no sujetas donde el
  modelo nombró una actividad válida y el revisor transcribió la lista entera (N051, N060, N113).
  Ninguno es una afirmación falsa, pero un texto libre no se puede verificar como valor.
- **Decisión:** los campos de texto libre dejan de contar como verdes; quedan como "cita verificada"
  (amarillo con motivo `texto_libre`). Es un endurecimiento sobre una clase que la regla no puede
  verificar, no un ajuste de umbral.

Veredicto del Hito 1: **aprobado para campos Sí/No y numéricos** (verde 100 % en 131 valores de
documentos nunca vistos). Cobertura verde en `nuevos`: 22,5 % de todos los valores; subirla es el
Hito 2.

## Regla congelada v3 (2026-12-02): números fuera del verde

Decisión del usuario, después de una revisión escéptica del plan del Hito 2. En la medición final
del holdout `nuevos` hubo **un solo número** (fuera de tarifas) entre los 131 verdes decididos:
el 100 % demostrado vale para los sí/no, no para los números. Mientras los números no tengan una
medición propia, **ningún número es verde**:

- Motivo nuevo: `numero_sin_medir`, en todos los campos `numero` fuera de la hoja Tarifas (las
  tarifas ya eran amarillas por `tarifa_sin_recalculo`).
- La comprobación (c) se sigue haciendo: un número que no está en la cita lleva además
  `numero_no_en_cita`. Así el diagnóstico muestra cuántos números *pasarían* la regla
  (motivo único `numero_sin_medir`): esa es la población que habrá que medir.
- Vuelven a verde con `NUMEROS_VERDES = True` en `verde_verificado.py`, solo después de medirlos
  en un holdout nuevo con dos revisores, como cualquier cambio del Hito 2.

Es un endurecimiento: solo puede bajar la cobertura, nunca agregar un error en verde. Etiqueta
`verde-congelado-v3`. Desde aquí, la base para medir cada cambio del Hito 2 es la v3.
