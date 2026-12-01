# Semáforo estricto — 2026-11-30

## Problema

Con la regla base, un bloque queda verde si su cita aparece literal en el folio anotado y sus
valores numéricos están en ese folio. No mira los campos Sí/No, porque el modelo devuelve una
sola cita por bloque. Por eso un verde podía llevar un `si` que nada en el texto sostiene, o una
cita sacada del artículo del predial en vez del ICA.

## Regla congelada

Quedó fijada antes de medir el grupo de prueba. Se calibró solo con el grupo de ajuste.

Se aplica a los bloques que ya son verdes con la regla base. No llama al modelo. El bloque baja
a amarillo si se cumple cualquiera de estas condiciones:

1. **`sin_soporte:<campo>`**: un campo Sí/No vale `si` y no tiene soporte.
   - Si el modelo dio una cita propia para el campo y el verificador la encuentra en el
     documento, el campo cuenta como sostenido. El prompt actual no pide citas por campo; la
     regla las aprovecha si algún día llegan.
   - Si no hay cita propia, el concepto del campo tiene que aparecer en la **región de
     evidencia**: el artículo que contiene la cita del bloque (desde su encabezado hasta el
     del artículo siguiente), más el folio citado y el que le sigue.
   - Cada concepto es una lista de alternativas. Cada alternativa es un conjunto de raíces
     que deben aparecer a 8 palabras o menos unas de otras (por ejemplo, «personas naturales»
     sostiene Persona Natural).
   - Hay conceptos escritos a mano para los campos cuyo nombre no basta (causación, período,
     bases especiales, no sujetas). Los demás se arman con el nombre del campo.
   - Los campos genéricos (`otra`, `otros`, `cual`) no se juzgan.
2. **`otro_tributo:<tributo>`**: el artículo citado pertenece a otro tributo.
   - Se busca el encabezado más cercano que nombre **un solo** tributo, en este orden: el
     título del artículo y luego, hacia atrás, capítulos, títulos y líneas sueltas en
     mayúsculas que nombran un tributo (por ejemplo «2. IMPUESTO DE INDUSTRIA Y COMERCIO»).
   - Si ese encabezado nombra el ICA, la cita es del ICA. Si nombra otro tributo, no lo es.
   - Los tributos que se reconocen como otros: predial, estampillas, retención,
     sobretasas, alumbrado, avisos y tableros (solo cuando el encabezado no nombra también el
     ICA), publicidad exterior, delineación, degüello, espectáculos, vehículos, valorización,
     plusvalía, transporte de hidrocarburos, telefonía, rifas, contribuciones y tasas.
   - Un encabezado que enumera varios tributos sin nombrar el ICA («impuestos, tasas,
     sobretasas y estampillas») es general y no decide.
3. **`sin_ubicacion`**: la cita no se pudo ubicar en su folio. Es una salvaguarda; en ajuste
   no ocurrió ninguna vez.

El color de la regla base se conserva en la columna `semaforo_base`, y los motivos van en
`motivo_semaforo`.

## Variantes medidas en ajuste (todas descartadas, salvo la elegida)

Las cifras son la precisión por valor del verde y la cobertura (fracción de los valores
evaluables que quedan en verde), con el oro corregido.

| Variante | Precisión verde | Cobertura valores | Bloques verdes |
|---|---|---|---|
| Regla base | 91,3 % | 87,7 % | 89,2 % |
| Solo otro tributo | 92,0 % | 85,8 % | 87,9 % |
| Solo soporte, región = artículo | 91,8 % | 79,9 % | 82,6 % |
| Solo soporte, región = artículo + folio | 91,7 % | 81,9 % | 84,6 % |
| Ambas, región = artículo | 92,6 % | 78,0 % | 81,5 % |
| **Ambas, región = artículo + folio (elegida)** | **92,5 %** | **80,0 %** | **83,6 %** |
| Ambas, región = folios −1 a +2 | 92,2 % | 82,2 % | 84,4 % |
| Ambas + genéricos sin soporte | 91,3 % | 57,1 % | 72,1 % |

Por qué se eligió artículo + folio:

- Logra casi la misma precisión que limitar la región al artículo, con 2 puntos más de
  cobertura.
- Es lo que pide la tarea: concepto en la cita o en el folio citado.
- Juzgar los genéricos no mejora la precisión y tira la cobertura.

Un detalle de calibración: la primera versión con conceptos armados solo a partir del nombre
del campo bajaba el 37 % de los verdes. Casi todos esos `si` eran correctos, pero los nombres
largos del catálogo (por ejemplo «Producción primaria agrícola, ganadera y avícola…») no
aparecen tal cual en los acuerdos. Por eso se escribieron conceptos a mano para esos campos.

## Resultado

Las métricas se calculan con el oro corregido (overlay `motor/catalogo/oro_correcciones.csv`):

- **Precisión verde / amarillo**: aciertos por valor dentro de cada color.
- **Verdes todo correctos**: bloques verdes con todos sus valores evaluables correctos.
- **Cobertura de valores**: valores evaluables que quedan en verde.
- **Bloques verdes**: verdes sobre los bloques encontrados (verde + amarillo).

| Grupo | Semáforo | Precisión verde | Precisión amarillo | Verdes todo correctos | Cobertura valores | Bloques verdes |
|---|---|---|---|---|---|---|
| ajuste | antes | 91,3 % (1745/1911) | 66,8 % (173/259) | 68,1 % (154/226) | 87,7 % (1911/2179) | 89,2 % (348/390) |
| ajuste | después | 92,5 % (1612/1743) | 71,7 % (306/427) | 70,8 % (153/216) | 80,0 % (1743/2179) | 83,6 % (326/390) |
| prueba | antes | 93,6 % (5647/6031) | 80,1 % (674/841) | 73,9 % (556/752) | 86,5 % (6031/6972) | 87,8 % (1162/1323) |
| prueba | después | 93,7 % (5072/5413) | 85,6 % (1249/1459) | 75,3 % (522/693) | 77,6 % (5413/6972) | 80,5 % (1065/1323) |

### Lectura

| Grupo | Precisión verde | Cobertura valores | Valores que salen del verde | Errados entre ellos |
|---|---|---|---|---|
| ajuste | +1,2 pp | −7,7 pp | 168 | 35 (21 %) |
| prueba | +0,1 pp | −8,9 pp | 618 | 43 (7 %) |

- **En prueba, la ganancia de precisión no se sostiene.** Prueba se midió una sola vez, con
  la regla ya congelada. Los valores que salen del verde fallan un 7 %, casi lo mismo que el
  verde de base (6,4 %). Eso indica que la regla aparta sobre todo bloques buenos. En ajuste
  apartaba un 21 % de errados. La diferencia muestra que los conceptos escritos a mano quedaron
  ajustados a los casos de ajuste.
- **Lo que sí mejora en los dos grupos:**
  - los verdes todo correctos suben (68,1 → 70,8 % en ajuste; 73,9 → 75,3 % en prueba);
  - el amarillo queda más limpio (66,8 → 71,7 % y 80,1 → 85,6 %).
- **Otro tributo es la parte que más rinde por bloque bajado.** En ajuste sumó +0,7 pp por
  −1,9 pp de cobertura y atrapó los dos sujetos pasivos sacados del predial. En prueba bajó
  39 bloques; no se revisaron uno por uno.
- **Recomendación:** el verde gana poco y la cobertura cae casi 9 puntos, así que no vale
  dejar el soporte por concepto como regla dura de color. Las opciones son:
  - dejar `otro_tributo` como regla dura y usar `sin_soporte` solo como marca de revisión
    (la columna `motivo_semaforo` ya la trae);
  - o pedir citas por campo en el prompt (la regla ya las acepta). Eso exige una corrida
    nueva con saldo.

  Esta decisión no se tomó aquí: cambiarla después de ver prueba sería calibrar con prueba.
- El techo de la regla es bajo por diseño. De los 166 errores del verde en ajuste, 68 son `no`
  donde el oro dice `si` y 24 son tarifas vacías. La regla solo mira los `si`, así que no
  puede atrapar esos errores.

En ajuste bajaron 22 de los 348 verdes: 5 por `otro_tributo` y 36 motivos `sin_soporte` (un
bloque puede tener varios). Los 5 de otro tributo incluyen los dos casos de sujetos pasivos
citados del artículo del predial (0daa98… y 8e1afa…), que tenían 12 de 20 y 12 de 21 valores
correctos.

## Diagnóstico de Tarifas (sin implementar)

En ajuste, solo 15 bloques de Tarifas tienen oro evaluable: 14 de actividades económicas y 1
de e-commerce. Los demás tienen oro plano o vacío. De esos 15, fallan 9, con 119 valores
errados en total.

El diagnóstico usa un detector. Busca en el folio del oro (±1) una frase como «la siguiente
tarifa:», «son las siguientes:» o «siguiente tabla» y mira si en los ~700 caracteres
siguientes hay menos de 3 marcas de tarifa (números sueltos por línea, «x 1000», «por mil»,
códigos CIIU). Si hay menos de 3, la tabla no llegó al texto extraído.

| Clase | Bloques que fallan | Valores errados | Bloques sin fallo |
|---|---|---|---|
| Frase sin tabla en el texto | **3** (8e1afa, c44858, 3d832c e-commerce) | **60 de 119 (50 %)** | 1 (35a80f, un solo valor) |
| Tabla en el texto, mal leída | 6 | 59 | 5 |

En los 3 bloques sin tabla, la mayoría de los errores son secciones que el modelo dejó vacías
(24, 20 y 7). En esos folios, la tabla es:

- **8e1afa** (p. 8): dibujos vectoriales (333 trazos), sin imagen grande. El texto
  probablemente está como curvas, así que necesita OCR.
- **c44858** (p. 21): tres imágenes. La tabla es una imagen y necesita OCR.
- **3d832c** (p. 17): una imagen que ocupa el 39 % de la página. Necesita OCR.

En los otros 6 bloques, la tabla sí está en el texto, pero:

- las columnas salen desordenadas: una línea por celda, con la tarifa separada de su
  actividad;
- o la tabla usa categorías propias del municipio, que no se mapean a las secciones (R12).

Para esos casos, sirve más una extracción de tablas con coordenadas que el OCR.

### Propuesta

1. **Detectar** los folios con «frase sin tabla» con la heurística de arriba. Es texto puro y
   ya se puede correr sobre el corpus.
2. **OCR solo de esos folios.** Se renderizan a 300 dpi con PyMuPDF (ya es dependencia) y se
   pasan por Tesseract con el modelo `spa`. Tesseract no está instalado, y PyMuPDF lo usa a
   través de `Page.get_textpage_ocr`. Hay que consultar context7 antes de implementarlo. El
   texto OCR se agrega como página alternativa en el contexto del bloque de Tarifas.
3. **Tablas con texto desordenado.** Se puede usar `Page.find_tables()` de PyMuPDF o las
   palabras con coordenadas (`get_text("words")`) para rearmar filas y obtener
   «actividad | tarifa». También hay que verificarlo en context7.

### Costo estimado

- **Cómputo:** Tesseract es local y gratis, a unos 2–5 s por folio. En ajuste serían 3–4
  folios de 30 documentos; en el corpus, del orden de decenas de folios.
- **Modelo:** re-extraer solo los bloques de Tarifas afectados cuesta lo mismo que hoy por
  bloque, porque la caché del documento se reutiliza.
- **Horas dev:**
  - OCR de folios detectados: **6–10 h**. Es riesgo medio: instalar Tesseract, integrarlo y
    medir en ajuste.
  - Rearmado de tablas por coordenadas: **8–12 h**. Es riesgo alto por la variedad de
    formatos.
- **Bloqueo externo:** instalar Tesseract en los equipos y tener saldo de DeepSeek para la
  re-extracción.
