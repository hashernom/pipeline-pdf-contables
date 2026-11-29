# Validación manual de Tarifas contra el PDF (grupo de ajuste)

Fecha: 29 nov 2026. Estrategia `completa`, grupo `ajuste`. No se llamó a DeepSeek ni se tocó código de producción.

## Qué se quería saber

El acierto de la hoja Tarifas contra la matriz es bajo (46,8 % en `prueba`, 34 % en `ajuste`). La hipótesis del handoff es que el set de oro, con veredicto `confiable`, garantiza que la cita existe pero no que los valores estén bien copiados, y que en varios documentos la matriz repite un mismo valor en todas las secciones. Este informe mira el PDF para decidir, campo por campo, quién tiene la razón.

## Método

- **Regla dura:** solo documentos del grupo `ajuste` (`datos/extraccion/particion.csv`). No se abrió ningún documento de `prueba`.
- **Universo:** filas de Tarifas de `extracciones_ajuste_completa.csv` con referencia `confiable` en el set de oro. El criterio de acuerdo es el de `motor/src/motor/evaluacion.py` (`_igual`, `valor_canonico`; el `0` de la matriz no cuenta). Son 14 documentos de `ajuste` con referencia de Tarifas.
- **Documentos elegidos (5):** de los que tienen más desacuerdos, de cinco municipios distintos y de cuatro formas de tabla distintas.

| Doc | Municipio | Página de la tabla | Forma de la tabla | Campos comparables | Aciertos del motor |
|---|---|---|---|---|---|
| `35a80f80` | El Peñón (Santander) | 72 | Tabla CIIU por clase, una sola columna de tarifa | 39 | 4 |
| `1a1fc7ef` | Gámbita (Santander) | 13 | Lista por sector y actividad, en texto corrido | 39 | 1 |
| `601a752c` | Galán (Santander) | 77 | Tabla CIIU con encabezados por sección | 39 | 1 |
| `8c0e4220` | Chinavita (Boyacá) | 21 | Una tarifa por categoría: industrial, comercial, servicios, financiera | 25 | 9 |
| `fbef12d6` | Sucre (Santander) | 54 | Cuatro tablas por sector (industrial, comercial, servicios, financiera) | 37 | 19 |

- **Cómo se decidió:** se renderizó a PNG (110 dpi) la página citada y la siguiente, y se leyeron a la vista las páginas clave (72 de El Peñón; 13 y 14 de Gámbita; 77 y 101 de Galán; 21 de Chinavita; 54, 55, 71 y 74 de Sucre). Para comparar sección por sección sobre decenas de páginas se usó además la capa de texto del PDF con un analizador propio que agrupa las tarifas por sección CIIU (mínimo y máximo por sección); sus resultados se contrastaron contra las imágenes en las páginas clave. Lo que no se pudo decidir se marcó **ambiguo**.
- **Cobertura de desacuerdos:** se revisaron todos los desacuerdos de cuatro documentos (El Peñón 35, Galán 38, Chinavita 16, Sucre 18) y una muestra de 12 de los 38 de Gámbita, cuyo patrón es uniforme (la matriz repite 4,5 en todo). En total, 119 de 145 desacuerdos.
- **Veredictos:** *motor correcto*, *matriz correcta*, *ambos incorrectos*, *ambiguo*.

## Resumen por documento

| Doc | Desacuerdos totales | Revisados | Motor correcto | Matriz correcta | Ambos incorrectos | Ambiguo |
|---|---|---|---|---|---|---|
| `35a80f80` El Peñón | 35 | 35 | 35 | 0 | 0 | 0 |
| `1a1fc7ef` Gámbita | 38 | 12 (muestra) | 5 | 0 | 6 | 1 |
| `601a752c` Galán | 38 | 38 | 38 | 0 | 0 | 0 |
| `8c0e4220` Chinavita | 16 | 16 | 0 | 16 | 0 | 0 |
| `fbef12d6` Sucre | 18 | 18 | 13 | 1 | 1 | 3 |
| **Total** | **145** | **119** | **91 (76,5 %)** | **17 (14,3 %)** | **7 (5,9 %)** | **4 (3,4 %)** |

## Causas de error

| # | Causa | Quién falla | Campos | Ejemplo concreto |
|---|---|---|---|---|
| 1 | La matriz repite un valor plano en todas las secciones y no corresponde a la tabla | Matriz | 72 | `35a80f80`, p. 72, `industrias_manufactureras_minimo`: matriz 8, motor 5, PDF 5 (columna "Tarifa X Mil", clases 1011 a 1089 con 5 y 7). En `601a752c` (Galán) la matriz trae 8 en todos los campos y la tabla de las pp. 77 a 104 va de 0 a 10, con 5 como valor dominante. |
| 2 | La matriz colapsa un rango a un solo valor o toma el de una fila cuando el acuerdo trae tarifas variadas por actividad | Matriz | 13 | `fbef12d6`, pp. 54 a 62, `industrias_manufactureras_maximo`: matriz 4,5, motor 7, PDF de 3,5 a 7. También comercio (matriz 7 y 7, PDF de 4 a 10). |
| 3 | El acuerdo da una sola tarifa por categoría (industrial, comercial, servicios, financiera) y el motor deja vacía la sección que no se nombra | Motor | 16 | `8c0e4220`, p. 21, art. 59, `actividades_artisticas_de_entretenimiento_y_recreacion_maximo`: matriz 5, motor vacío, PDF "De Servicios: 5 X 1000". Las cuatro categorías valen 5, así que el valor de cada sección queda determinado. |
| 4 | El acuerdo no tiene tarifa para la sección (agricultura, minas) y la matriz pone un valor | Matriz | 6 | `35a80f80`, `agricultura_ganaderia_caza_silvicultura_y_pesca_maximo`: matriz 8, motor vacío; la tabla de la p. 72 empieza en la clase 1011 y en la p. 65 la producción primaria agrícola es no sujeta. En Gámbita, agricultura y minas tampoco tienen tarifa (matriz 4,5). |
| 5 | Tarifas por lista de actividades en texto corrido (sin tabla CIIU): el motor omite la sección y la matriz trae un valor que no está en el PDF | Ambos | 6 (de la muestra de 12) | `1a1fc7ef`, p. 17, `educacion_maximo`: matriz 4,5, motor vacío, PDF 10 ("Servicios de educación privada, formal y no formal, el diez por mil"). Igual en salud (8), construcción (10), alojamiento (10), comercio (10) e inmobiliarias (10). |
| 6 | El motor lee mal una fila en una tabla larga | Motor | 2 | `fbef12d6`, p. 74, `actividades_profesionales_cientificas_y_tecnicas_minimo`: matriz 5, motor 7, PDF 5 (7210 y 7220). Y `transporte_y_almacenamiento_maximo`: matriz 7,5, motor 9, PDF 10 (5310 y 5320, p. 71). |
| 7 | Ambiguo: el catálogo no dice a qué tabla pertenece la sección, o el acuerdo declara un rango distinto de sus ítems | Indecidible | 4 | `fbef12d6`, `actividades_financieras_y_de_seguros_maximo`: matriz 10, motor 5. Hay una tabla "Actividades financieras" con 5 (pp. 78 a 80) y la tabla de servicios lista códigos 66xx con 10 (p. 73). `1a1fc7ef`, `industrias_manufactureras_minimo`: motor 2 (el encabezado dice "entre el dos y el siete"); los ítems llegan a 3 como mínimo (2.11, velas y parafinas). |

Notas:

- Las causas 1, 2, 4, 5 y 7 son defectos o límites de la **referencia**; las 3 y 6, del **motor**. La causa 5 es compartida.
- La causa 3 es de interpretación: el valor de la matriz es correcto y el motor es conservador. Se corrige con una instrucción de propagar la tarifa de categoría a las secciones.
- La causa 6 es la única que sería un problema de lectura de tabla, y aparece en 2 de 119 campos.
- Conteo de causas: 72 + 13 + 16 + 6 + 6 + 2 + 4 = 119.

## Acuerdos verificados

Se revisaron 16 campos en que el motor y la matriz coinciden, repartidos en los cinco documentos (incluida `presencia_ausencia`). En los 16 el valor coincide con el PDF. Ejemplos: Sucre, salud 6 y 6 (sección Q con 6,0 en todas las filas); Sucre, construcción 10 y 10; Chinavita, financiera, comercio, industrias y otras 5 y 5 (art. 59); El Peñón, agua 8 y 8 y comercio máximo 8 (coinciden con la tabla, aunque la matriz tiene el 8 plano). En el resto de los 34 aciertos de los cinco documentos no se comprobó cada campo, pero los comprobados no mostraron coincidencias falsas.

## Cifras corregidas sobre la muestra

Base: 153 campos comparables en los cinco documentos (se excluyen los 26 desacuerdos de Gámbita no revisados). Se asume que los aciertos no comprobados son reales.

| Medida | Valor |
|---|---|
| Acierto del motor contra la matriz (tal como se mide hoy) | 34 de 153 (22,2 %) |
| Acierto del motor contra el PDF, con ambiguos como fallo | 125 de 153 (81,7 %) |
| Acierto del motor contra el PDF, sin los 4 ambiguos | 125 de 149 (83,9 %) |
| Acierto de la matriz contra el PDF, con ambiguos como fallo | 51 de 153 (33,3 %) |

Del desacuerdo revisado (119): la matriz está equivocada, sola o junto con el motor, en 98 casos (82,4 %); el motor, solo o junto con la matriz, en 24 (20,2 %); 4 son ambiguos. La suma pasa de 100 % porque los 7 casos "ambos incorrectos" cuentan en las dos.

## Límites de la validación

- **Sesgo de selección:** los documentos se eligieron por el mayor número de desacuerdos. Tres de los cinco tienen una matriz con valor plano, lo que sobreestima la fracción de error de la matriz en todo el grupo. Documentos con menos desacuerdos (por ejemplo `f96c9071`, 24 de 29 aciertos) no se revisaron.
- **Cinco documentos, cuatro de Santander.** Los patrones de tabla cubren los casos comunes, pero no la variedad total del corpus.
- **Lectura asistida por texto:** los mínimos y máximos por sección salen de la capa de texto del PDF. Se contrastaron contra imágenes en las páginas clave, pero no se miró cada página de cada tabla. Los casos en que dos tablas del mismo acuerdo asignan la misma sección a valores distintos se marcaron ambiguos. Algunos veredictos de Sucre (agua, mínimo; educación, máximo) se apoyan solo en la capa de texto.
- En Gámbita, 26 desacuerdos no se revisaron campo por campo; se presume el mismo patrón de la muestra (4,5 en toda la matriz).

## Conclusión

1. **El bajo acierto de Tarifas es, en su mayor parte, culpa de la referencia.** En la muestra, el motor tiene razón en 91 de 119 desacuerdos (76,5 %) y la matriz solo en 17 (14,3 %). Tres de los cinco documentos tienen una matriz con valor plano (8, 8 y 4,5) que no aparece en las tablas.
2. **Acierto "corregido" del motor en la muestra: entre 82 % y 84 % contra el PDF**, frente al 22 % que mide hoy. No es una estimación para todo el grupo por el sesgo de selección, pero indica que el motor lee bien las tablas.
3. **El problema real del motor no es leer la tabla.** Solo 2 de 119 campos son lecturas equivocadas de una fila. La mayor fuente de error del motor es dejar vacío cuando el acuerdo da una tarifa por categoría (16 campos, todos en Chinavita) o cuando da la tarifa por actividad en texto corrido (6 campos en Gámbita).

### Recomendación

1. **Corregir la referencia de Tarifas, o dejar de medir con ella.** Marcar como `revisar` (fuera del acierto) las referencias de Tarifas con valor idéntico en todas las secciones de un documento, o con mínimo igual a máximo en todas. Con esa regla salen de la métrica `35a80f80`, `601a752c` y `1a1fc7ef`; el resto se podría revalidar a mano en un lote pequeño.
2. **Excluir de la métrica los campos ambiguos** (una sección que depende de qué tabla del acuerdo se lea, y rangos declarados distintos de sus ítems), con el criterio de cada caso documentado en el informe de evaluación.
3. **Mejora de bajo costo en el prompt de Tarifas:** si el acuerdo fija una sola tarifa por categoría, asignarla a todas las secciones de esa categoría, y dejar vacío solo cuando el acuerdo no tenga tarifa para la sección. Atiende 16 de los 24 errores del motor de esta muestra (67 %).
4. **No dar prioridad al experimento con PyMuPDF4LLM.** La estructura de tabla no es el cuello de botella: el motor lee bien las tablas CIIU de El Peñón, Galán y Sucre y los fallos de lectura son 2 de 119. Solo valdría la pena si, tras corregir la referencia, quedan errores de lectura en tablas largas en `prueba`.
