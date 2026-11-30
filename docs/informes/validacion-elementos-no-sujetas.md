# Validación manual de Elementos del tributo y Actividades No Sujetas contra el PDF

Fecha: 29 nov 2026. Estrategia `completa`. No se llamó a DeepSeek ni se tocó código de producción.

## Qué se quería saber

El acierto del motor contra la matriz es 85,3 % en Elementos del tributo y 85,2 % en Actividades No Sujetas (`prueba`/`completa`; en `ajuste`: 83,2 % y 85,1 %). Este informe mira el PDF para decidir si ese 85 % es un piso o un techo: cuánto del desacuerdo es error de la matriz y cuánto del motor. También revisa los rojos y amarillos del grupo `todos` en esas dos hojas.

## Método

- **Regla dura:** solo documentos del grupo `ajuste` (`datos/extraccion/particion.csv`) en las partes A y B, y solo documentos que no están en `particion.csv` en la parte C. No se abrió ningún documento de `prueba`.
- **Universo de A y B:** pares (documento, campo) de `extracciones_ajuste_completa.csv` con referencia `confiable` en el set de oro, tal como los cuenta `motor/src/motor/evaluacion.py` (`_igual`; el `0` numérico de la matriz no cuenta; un bloque de presencia no encontrado vale `no`). Se reprodujo la cuenta: Elementos 1.248 de 1.500 (252 desacuerdos) y Actividades No Sujetas 321 de 377 (56 desacuerdos), sin texto libre, que la evaluación mide aparte (33 pares en Elementos y 6 en No Sujetas).
- **Muestra A:** `random.Random(20261129)` sobre los desacuerdos ordenados por (sha256, campo), máximo 3 por documento y, para variar los bloques, máximo 3 por bloque en Elementos y 9 en No Sujetas. 15 por hoja.
- **Complemento de A (4 casos, Elementos):** el tope por bloque dejó sin muestra los bloques de causación del ingreso (23 desacuerdos), período gravable (6), base presunta mínima (3), actividades ocasionales (2) y sujeto activo (1). Se tomaron 4 casos más de ese conjunto con la misma semilla (máximo 1 por documento y 2 por bloque).
- **Texto libre (9 casos):** 5 de Elementos y 4 de No Sujetas (solo hay 4 fallos en No Sujetas), con la misma semilla. No entran al 85 %; sirven para juzgar el umbral de 90.
- **Muestra B:** 10 acuerdos por hoja, misma semilla, después de A (máximo 3 por documento y 3 por bloque en Elementos, 5 en No Sujetas).
- **Muestra C:** semilla nueva `Random(20261129)` sobre los bloques de Elementos y No Sujetas de `extracciones_todos_completa.csv` cuyo documento no está en `particion.csv` (grupo `corpus`: 95 documentos, 1.425 bloques; 512 rojos y 42 amarillos). 15 rojos (`NO_ENCONTRADO`) y 10 amarillos, máximo 2 por documento y 3 por bloque.
- **Cómo se decidió:** se renderizó a PNG (110 dpi) la página citada por el motor y por la matriz, con vecinas cuando hizo falta. Se leyeron a la vista 10 páginas clave. En el resto el veredicto se apoya en la capa de texto del PDF (PyMuPDF), buscando el texto completo del artículo y de las páginas contiguas. Cada fila lo indica: **[I]** imagen, **[T]** solo texto. Para los rojos se buscó con expresiones regulares en la capa de texto del documento entero y se confirmó con imagen donde la había.
- **Veredictos:** *motor correcto*, *matriz correcta*, *ambos incorrectos*, *ambiguo*. Se marcó ambiguo cuando la respuesta depende de cómo se lea el criterio de `motor/catalogo/variables.yaml` y el texto admite las dos lecturas.

### Sesgo del muestreo (importante)

Los topes por bloque sobrerrepresentan los bloques pequeños. En No Sujetas, el bloque `contribuyentes_..._obligados_a` tiene 8 de los 56 desacuerdos y quedó con 6 de los 15 casos. Por eso las cifras de abajo se dan sin ponderar y ponderadas por bloque (peso = desacuerdos del bloque / casos revisados del bloque). Con 15 a 19 casos por hoja, los porcentajes tienen un margen amplio (ver intervalos).

## Parte A: desacuerdos

### A1. Elementos del tributo (15 casos más 4 del complemento)

| # | Documento | Campo | Matriz | Motor | Veredicto | Evidencia |
|---|---|---|---|---|---|---|
| E1 | `0daa9849` Purísima de la Concepción | sujeto_pasivos.empresas_unipersonales | sí | no | Motor correcto | El estatuto no define sujetos pasivos del ICA en un artículo propio (art. 76, p. 32, solo habla de sujeción económica). La lista de sujetos de la p. 17 (art. 44) es del predial, y la cita de la matriz (p. 161) es de la contribución de contratos. Las "empresas unipersonales" de la p. 13 son agentes de retención. [I p. 32, T] |
| E2 | `d1767e41` Tibasosa | causacion_servicios_publicos.otros | no | sí | Ambiguo | Art. 47 (p. 28): trae la regla general (se causa donde se presta el servicio al usuario final) más las 4 reglas que ya tienen campo propio. El motor toma la regla general como "otra". El criterio ("distinta de las enumeradas en los demás campos") admite las dos lecturas. [T] |
| E3 | `f96c9071` El Roble | hecho_generador.de_forma_ocasional | no | sí | Motor correcto | La cita de la matriz, que es la misma del motor, dice "ya sea que se cumplan de forma permanente u ocasional" (p. 22). El valor `no` contradice la cita. [T] |
| E4 | `1a1fc7ef` Gámbita | base_gravable_especial.otra | no | sí | Ambiguo | Art. 38 (p. 11): combustibles, intermediación, IPS/ARP/ARS y servicios públicos domiciliarios (valor promedio mensual facturado). Este último no tiene campo propio en el bloque, pero sí un bloque de causación aparte. [T] |
| E5 | `c44858ab` Barranquilla | base_gravable_especial.distribuido_de_gas_propano | no | sí | Ambiguo | Art. 55 (pp. 19 y 20) fija margen bruto para "derivados del petróleo y demás combustibles". El criterio dice "gas propano (derivados del petróleo y demás combustibles)" y hay campos aparte para mayorista y minorista. La cita del motor (p. 20) es de otro párrafo (aseo y vigilancia). [I p. 20] |
| E6 | `3d832cb2` Medellín | sujeto_pasivos.sociedad_de_hecho | no | sí | Motor correcto | Art. 39 (p. 14): "las personas naturales, jurídicas, sociedades de hecho y aquellas en quienes se realice el hecho gravado". La cita de la matriz es la misma. [T] |
| E7 | `0daa9849` Purísima de la Concepción | sujeto_pasivos.nacion | no | sí | Matriz correcta | El motor cita la lista de sujetos del predial (p. 17, "empresas industriales y comerciales del orden municipal, departamento, Nación"). El ICA no la tiene. [I p. 32, T] |
| E8 | `81926aaa` Buenavista | hecho_generador.sin_establecimiento | sí | no | Ambiguo | La cita de ambos es el art. 80 (hecho gravado), que no menciona el establecimiento. El art. 81, de materia imponible (p. 19), dice "con establecimiento de comercio o sin ellos". [T] |
| E9 | `601a752c` Galán | causacion_servicios_publicos.otros | no | sí | Motor correcto | Art. 61 (pp. 69 y 70): la regla 1 (distribución de energía a usuario final, valor promedio mensual facturado) no tiene campo propio, y el parágrafo 2 trae una regla de promedio anual. [T] |
| E10 | `9e8088f4` Falan | base_gravable.otros | no | sí | Matriz correcta | El criterio pide una norma distinta de la Ley 14 y la Ley 1819. El art. 68 (p. 21) no cita ninguna norma. El motor marca `sí` sin sustento. [T] |
| E11 | `8744b2c5` San Antonio | evidencia_disminucion.presencia | sí | no (rojo) | Matriz correcta | El art. 45 (p. 19) fija los requisitos para excluir ingresos de la base y exige documentos (formulario de exportación, certificados, soportes contables). El motor no encontró el bloque. [T] |
| E12 | `d1767e41` Tibasosa | anticipo.cual | "30 y 40 %" | sí | Ambiguo (artefacto) | El catálogo tipa `cual` como `si_no`, pero la matriz guarda texto. Art. 32 (p. 23): anticipo de 15, 30 y 40 %. Ninguno de los dos "falla" en el contenido. [T] |
| E13 | `5609a015` Tenza | base_gravable_especial.intermediacion | no | sí | Motor correcto | Art. 53 (p. 22), numeral 1: agencias de publicidad, administradores y corredores de inmuebles y de seguros; la cita de la matriz lo trae. [T] |
| E14 | `44fa7fc9` Capitanejo | anticipo.otra | no | vacío (rojo) | Ambiguo (artefacto) | Hay un "cobro anticipado" de 3 x 1000 en el pago a contratistas (p. 21), que se parece más a una retención que a un anticipo descontable. El motor no encontró el bloque y el valor vacío cuenta como fallo frente a `no`. [T] |
| E15 | `8e1afa06` Zipacón | hecho_generador.de_forma_ocasional | no | sí | Ambiguo | El art. 31, "hecho imponible", dice "forma permanente u ocasional"; el art. 32, "hecho generado", que cita la matriz, no. El catálogo tiene bloques separados de hecho imponible y de hecho generador. [I p. 5] |
| K1 | `a3708b05` Rioblanco | causacion_ingreso.fecha_de_generacion | no | sí | Motor correcto | Numeral 5 (p. 42): "se causa a partir de la fecha de generación del primer ingreso gravable". La matriz cita la p. 40 ("desde la iniciación de las actividades") y, aun así, el criterio dice `sí` para el inicio de actividades. [T] |
| K2 | `5cad2285` Vetas | base_presunta_minima.equivalente_en_pesos | 141195 | vacío | Motor correcto | Art. 42 (p. 32): tres UVT; el valor en pesos no está en el PDF (141.195 es 3 UVT a un valor de UVT posterior al acuerdo). La matriz trae un dato derivado. [T] |
| K3 | `aa956d44` Manaure | periodo_gravable.semestral | sí | no | Motor correcto | Art. 57 (p. 17): "el periodo gravable es anual", con fracción de año; no aparece "semestral" en el documento. [T] |
| K4 | `8744b2c5` San Antonio | periodo_gravable.anual | sí | no | Ambiguo | Art. 41 (p. 17): "Período gravable. Es el número de meses del año en los cuales se desarrolla la actividad", con "año base". No dice anual. [I p. 17] |

Resumen Elementos (19 casos):

| Medida | Motor correcto | Matriz correcta | Ambos incorrectos | Ambiguo |
|---|---|---|---|---|
| Sin ponderar | 8 (42 %) | 3 (16 %) | 0 | 8 (42 %) |
| Ponderado por bloque | 47 % | 20 % | 0 | 33 % |

### A2. Actividades No Sujetas (15 casos)

| # | Documento | Campo | Matriz | Motor | Veredicto | Evidencia |
|---|---|---|---|---|---|---|
| N1 | `44fa7fc9` Capitanejo | exportaciones | sí | no | Motor correcto | Art. 41 (p. 16): tres numerales (producción primaria, entidades sin ánimo de lucro, primera etapa). La palabra "exportación" no aparece en el documento. [T] |
| N2 | `1a1fc7ef` Gámbita | juegos_de_suerte_y_azar | sí | no | Ambiguo | Art. 34 (p. 10) no los lista. El criterio dice `sí` cuando están sujetos y `no` cuando se excluyen, que es el reverso de los demás campos del bloque. [T] |
| N3 | `a3708b05` Rioblanco | exportaciones | no | sí | Motor correcto | Art. 48: el numeral 2, "producción nacional de artículos destinados a la exportación", está al inicio de la p. 43; el artículo empieza en la p. 42. [I p. 43] |
| N4 | `f9b56568` Tausa | ips_y_eps_pos | sí | no | Matriz correcta | El art. 50 (p. 38) no lo trae, pero el art. 67 (p. 47) excluye de la base los recursos de la seguridad social y deja gravados solo los que exceden el POS. El motor solo leyó el art. 50. [I p. 47] |
| N5 | `1a1fc7ef` Gámbita | obligados.declarar_ica | sí | vacío (rojo) | Ambiguo | La cita de la matriz es el literal E (artesanales). El art. 34 solo dice que las entidades del literal D "serán sujetos en relación con esas actividades". No hay una regla expresa de declarar. [T] |
| N6 | `c44858ab` Barranquilla | hospitales_vinculados | sí | no | Ambiguo | Art. 61 (p. 23) numeral 3: "instituciones prestadoras de salud en lo pertinente a los planes obligatorios de salud". No dice "hospitales adscritos o vinculados al Sistema Nacional de Salud". [T] |
| N7 | `5cad2285` Vetas | produccion_primaria | sí | no | Motor correcto | Art. 37 (p. 28): numeral 3, "primera etapa de transformación en predios rurales". No hay "producción primaria agrícola, ganadera y avícola", y el catálogo tiene un campo aparte para la primera etapa. [T] |
| N8 | `3d832cb2` Medellín | canteras_y_minas | no | sí | Motor correcto | Art. 51 (p. 19), numeral 5. La cita de la matriz es la misma. [T] |
| N9 | `a3708b05` Rioblanco | produccion_primaria | no | sí | Motor correcto | Art. 48 (p. 42), numeral 1. [T] |
| N10 | `601a752c` Galán | obligados.declarar_ica | sí | vacío (rojo) | Ambiguo | Mismo caso que N5: parágrafo 1 (p. 69), "serán sujetos en lo relativo a tales actividades". [T] |
| N11 | `14d1d1a3` Colosó | otra | no | sí | Motor correcto | Art. 1116 (p. 52): el numeral 1 (obligaciones por tratados internacionales) no tiene campo propio. [T] |
| N12 | `601a752c` Galán | obligados.registrarse_ica | sí | vacío (rojo) | Ambiguo | Igual que N10. [T] |
| N13 | `f18ae980` Aquitania | obligados.declarar_ica | sí | no | Motor correcto | p. 25: "Quienes realicen actividades no sujetas, no están obligadas a registrarse, ni a presentar declaración". [I p. 25] |
| N14 | `1a1fc7ef` Gámbita | obligados.registrarse_ica | sí | vacío (rojo) | Ambiguo | Igual que N5. [T] |
| N15 | `f18ae980` Aquitania | obligados.registrarse_ica | sí | no | Motor correcto | Igual que N13. [I p. 25] |

Resumen No Sujetas (15 casos):

| Medida | Motor correcto | Matriz correcta | Ambos incorrectos | Ambiguo |
|---|---|---|---|---|
| Sin ponderar | 8 (53 %) | 1 (7 %) | 0 | 6 (40 %) |
| Ponderado por bloque | 62 % | 10 % | 0 | 29 % |

### A3. Texto libre (9 casos, fuera del 85 %)

| Documento | Campo | Matriz | Motor | Puntaje | Lectura |
|---|---|---|---|---|---|
| `de0e5336` Segovia | hecho_generador.cuales | "No aplique" | `no_aplica` | 87,5 | Equivalentes; no pasa el umbral de 90 [T] |
| `5cad2285` Vetas | base_presunta_minima.cual | "1UVT" | texto con "tres (3,0) UVT... una (1) UVT" | 75 | La matriz tiene solo el sector rural; el motor completo. Equivalente a grandes rasgos [T] |
| `c44858ab` Barranquilla | actividades_no_sujetas.cual | proyectos energéticos y artesanales | numerales 7, 9 y 10 | 75 | El motor trae esos dos y otro más. Superconjunto [T] |
| `8c0e4220` Chinavita | actividades_no_sujetas.cual | exoneración a bomberos (literal h) | artesanos y fondos de empleados (literal g) | 50 | Los dos literales existen (p. 18). Ambiguo [T] |
| `a3708b05` Rioblanco | actividades_no_sujetas.cual | proyectos energéticos y artesanales | profesiones liberales y artesanales | 47 | Cada uno cita un ítem distinto. Ambiguo |
| `0daa9849` Purísima | hecho_generador.cuales | "Presupuesto" | `no_aplica` | 20 | No se pudo decidir. Ambiguo |
| `44fa7fc9` Capitanejo | anticipo.tarifa_porcentual | 3 | vacío | sin valor | Motor omite (3 x 1000, p. 21) |
| `3d832cb2` Medellín | actividades_no_sujetas.cual | tratados internacionales | vacío | sin valor | Motor omite (art. 51, numeral 1) |
| `f18ae980` Aquitania | anticipo.tarifa_porcentual | "sí" | 30 | 0 | La matriz tiene `sí` en un campo de cifra |

De los 39 pares de texto libre en `ajuste`, 15 pasan con umbral 90, 17 con 85, 18 con 80 y 21 con 75. No se verificó cuántos de los que entrarían al bajar el umbral son equivalentes de verdad (solo se vieron los tres de arriba).

## Parte B: acuerdos de control

20 acuerdos al azar (10 por hoja). **Los 20 coinciden con el PDF.** Se verificó cada uno con la capa de texto del artículo citado.

| Hoja | Documento | Campo | Valor | Evidencia |
|---|---|---|---|---|
| Elementos | `d1767e41` Tibasosa | base_gravable.presencia | sí | Art. 38 (p. 25) |
| Elementos | `de0e5336` Segovia | sujeto_pasivos.empresas_industriales_y_comerciales | no | Art. 31 (p. 18) no las lista |
| Elementos | `0daa9849` Purísima | hecho_generador.a_traves_de_uso_de_las_tic | no | No hay mención en todo el PDF |
| Elementos | `8e1afa06` Zipacón | sujeto_pasivos.presencia | sí | Art. 34 (p. 5) [I] |
| Elementos | `aa956d44` Manaure | base_gravable_especial.intermediacion | sí | Art. 61 (p. 19) |
| Elementos | `5cad2285` Vetas | sujeto_activo.presencia | sí | Art. 24 |
| Elementos | `8c0e4220` Chinavita | sujeto_activo.presencia | sí | Art. 43 (p. 15) |
| Elementos | `44fa7fc9` Capitanejo | hecho_generador.realizacion_indirecta | sí | p. 11, "directa o indirecta" |
| Elementos | `35a80f80` El Peñón | base_presunta_minima.cuantas_uvt | 2 | p. 86, "2.0 UVT" |
| Elementos | `91ca7c86` Firavitoba | sujeto_pasivos.empresas_unipersonales | no | No hay mención en el PDF |
| No Sujetas | `3d832cb2` Medellín | entidades_deportivas | sí | Art. 51 (p. 19), numeral 7 |
| No Sujetas | `5cad2285` Vetas | asociaciones_profesionales | sí | Art. 37 (p. 28), numeral 6 |
| No Sujetas | `1a1fc7ef` Gámbita | canteras_y_minas | sí | Art. 34 (p. 10), literal C |
| No Sujetas | `fbef12d6` Sucre | presencia | sí | Art. 91 (p. 52) |
| No Sujetas | `9e8088f4` Falan | sindicatos | sí | p. 31 |
| No Sujetas | `81926aaa` Buenavista | obligados.registrarse y declarar (2 campos) | sí | Parágrafo 3: las actividades no gravadas "no eximen de la responsabilidad de declarar" (p. 23) |
| No Sujetas | `f96c9071` El Roble | obligados.declarar | no | Parágrafo 1 (p. 24): "registrarse... más no a presentar declaración" |
| No Sujetas | `f96c9071` El Roble | obligados.registrarse | sí | Igual |
| No Sujetas | `5cad2285` Vetas | obligados.declarar | sí | Parágrafo 3 (p. 28) |

Ninguno de los 20 controles resultó falso. Con 20 casos solo se puede decir que la tasa de acuerdos falsos no es alta; no se descarta un porcentaje de un dígito.

## Parte C: rojos y amarillos del grupo `todos` (fuera del set de oro)

### C1. Quince rojos

| # | Documento | Bloque | Veredicto | Evidencia |
|---|---|---|---|---|
| R1 | `00753865` Nemocón (182 pp.) | causación de servicios públicos | Indecidible | Documento escaneado, sin capa de texto (888 caracteres en total). El motor no tuvo qué leer. [I pp. 2 y 4, solo carátula] |
| R2 | `1da22b00` Briceño Parte 4 | actividades no sujetas | Correcto (por archivo) | Parte 4 de 4 del Acuerdo 011 de 2019 (74 pp.): procedimiento y sanciones. Sin "no sujetas" ni "no se gravan". [T]; imagen de la p. 1 vista |
| R3 | `0b918692` Cucunubá | anticipo | Correcto | Solo menciones de anticipo del régimen SIMPLE, de la contribución de licencias y de sanciones. [T] |
| R4 | `5d86b8af` Briceño Parte 3 | hecho generador | Correcto (por archivo) | Los hechos generadores de la parte 3 son de vehículos, clubes, degüello, trámites. [T] |
| R5 | `3f064a7d` Socorro | anticipo | Correcto | El único anticipo es del impuesto de delineación urbana (art. 112, p. 82). [T] |
| R6 | `a317fb08` Remedios (modificación, 5 pp.) | base presunta mínima | Correcto | Acuerdo 008 de 2020 que solo adopta el régimen SIMPLE; art. 2: "se mantendrá la base gravable". [I p. 2] |
| R7 | `ce21e92c` El Espino | evidencia de la disminución | Correcto | El ICA (pp. 9 a 13) no tiene requisitos de soporte para exclusiones. Capa OCR con errores, veredicto apoyado solo en texto. [T] |
| R8 | `2537f263` Almeida | base presunta mínima | **Fallo del motor** | p. 18, parágrafo 2: "no podrá haber liquidación y pago del impuesto inferior a un 10 % de un salario mensual mínimo". Es un impuesto mínimo. [I p. 18] |
| R9 | `6220d493` Sucre (Córdoba) | base presunta mínima | Correcto | La única base presuntiva es la del predial (p. 12); el ICA no tiene impuesto mínimo. [T] |
| R10 | `e96f03d6` Canalete | evidencia de la disminución | Ambiguo | Solo exige "registros y soportes contables" para las devoluciones (p. 17). El criterio pide soporte para toda detracción. [T] |
| R11 | `1a80daf3` Santa Sofía (modificación) | actividades ocasionales | Correcto | Acuerdo 021 de 2020, "Tributación Simple": tabla de actividades y porcentajes (p. 4). Pp. 1 a 10 escaneadas, no todas vistas. [I p. 4] |
| R12 | `85a95a59` Cajamarca | causación del ingreso | **Fallo del motor** | Art. 44 (p. 33): "En todo caso el Impuesto se causará desde el inicio de sus actividades". Es una modificación que restablece artículos. [T] |
| R13 | `ed43cad7` Briceño Parte 2 | causación de servicios públicos | Correcto (por archivo) | Sin "domiciliarios" en la parte 2. [T] |
| R14 | `380295fb` Páez | período gravable | Ambiguo | No hay artículo del período del ICA; solo menciones sueltas ("declaración provisional por el período de año", "bimestralmente"). [T] |
| R15 | `8f671dd8` Sibaté | sujeto activo | Correcto | El sujeto activo aparece solo para avisos, espectáculos, rifas y el impuesto de la Ley 181. Modificación de 58 pp. [T] |

Resumen: **10 de 15 rojos son correctos (67 %)**; 2 son fallo del motor (13 %); 2 ambiguos (13 %); 1 indecidible (7 %). Tres de los diez correctos son partes de un acuerdo partido en cuatro archivos (Briceño): el archivo no contiene el elemento, pero el acuerdo sí. Intervalo de Wilson al 95 % para la fracción de rojos correctos: unos 42 a 85 %.

Contexto del universo (512 rojos de 1.425 bloques en 95 documentos): 258 rojos están en documentos normales, 170 en documentos sin texto útil (escaneados o con más de la mitad de las páginas con texto corrupto; 285 bloques en total, con 44 % de rojos frente a 26 % en los documentos normales) y 84 en modificaciones o archivos "Parte" (más del 91 % de los bloques de esos documentos son rojos). Los bloques con más rojos son evidencia de la disminución (87 de 95), base presunta mínima (68 de 95), anticipo (62 de 95) y obligados a declarar o registrarse (55 de 95), que en muchos acuerdos no existen.

### C2. Diez amarillos

| # | Documento | Bloque | Por qué amarillo | Veredicto |
|---|---|---|---|---|
| Y1 | `525b00a3` Sopetrán | base presunta mínima | Valores no verificables (`no_aplica`) | Cita real (p. 165) y valores correctos: 1 UVT |
| Y2 | `99e07b61` Suárez | causación del ingreso | Página anotada 35, real 36 | Cita real; valores coherentes con el criterio |
| Y3 | `618d595e` Girón | base presunta mínima | Cita partida entre pp. 75 y 76 | Cita real; 6 SMDLV, valor correcto (el motor deja `no` en SMMLV, bien) |
| Y4 | `21fc7eb5` La Ceja | base presunta mínima | Valores no verificables | Cita real (p. 38); 1 UVT por mes, correcto |
| Y5 | `3f064a7d` Socorro | base gravable especial | Cita partida entre pp. 29 y 30 | Cita real; art. 55 (combustibles) y 57 (intermediación, IPS, servicios públicos) respaldan los `sí` |
| Y6 | `0da7760f` Boyacá | base gravable | Cita partida entre pp. 13 y 14 | Cita real; `no` en Ley 14 y Ley 1819 coherente (art. 39 no las cita) |
| Y7 | `39740eef` Sabaneta | base gravable | Página anotada 14, real 15 | Cita real; **un valor dudoso**: ley_1819 = `sí`, pero el documento no cita esa ley en la base gravable (el texto sigue su redacción) |
| Y8 | `39740eef` Sabaneta | anticipo | Cita partida entre pp. 116 y 117 | Cita real; anticipo del primer año (art. 256, p. 117). No hay un anticipo general con porcentaje en el documento |
| Y9 | `61b648ea` Chinú | anticipo | Cita partida entre pp. 22 y 23 | Cita real; 40 % sobre el impuesto de la declaración anual, correcto |
| Y10 | `ea166bb1` Jesús María | causación del ingreso | Página anotada 39, real 40 | Cita real; correcto |

Los 10 amarillos tienen cita real, y en 9 de 10 los valores son correctos aunque la página esté desplazada o la cita partida. Fuente: texto (ubicación de la cita por coincidencia en las páginas del documento) y lectura del artículo; sin imagen salvo Socorro p. 29.

## Parte D: causas

Sobre los 34 desacuerdos revisados (19 de Elementos y 15 de No Sujetas):

| # | Causa | Quién falla | Casos | Ejemplo concreto |
|---|---|---|---|---|
| 1 | La matriz marca un valor que su propia cita o el texto contradice | Matriz | 7 | El Roble, `de_forma_ocasional`: la cita dice "permanente u ocasional" y la matriz pone `no`. Capitanejo, `exportaciones`: la palabra no está en el PDF |
| 2 | La matriz omite un ítem que sí está en el texto (lista continuada en la página siguiente, regla fuera de los campos) | Matriz | 6 | Rioblanco, `produccion_primaria` y `exportaciones`: art. 48 empieza en la p. 42 y los ítems 1 y 2 siguen en la p. 43 |
| 3 | La matriz cita un artículo de otro tributo o trae un dato derivado que no está en el PDF | Matriz | 2 | Purísima, `empresas_unipersonales`: cita la contribución de contratos; Vetas, `equivalente_en_pesos`: 141.195 no aparece |
| 4 | La matriz confunde campos distintos | Matriz | 1 | Vetas, `produccion_primaria`: toma la "primera etapa de transformación" |
| 5 | El motor omite el elemento (bloque no encontrado o artículo en otra ubicación) | Motor | 2 | Tausa, `ips_y_eps_pos`: el art. 67 (p. 47) lo trata y el motor leyó solo el art. 50 (p. 38). San Antonio, evidencia: art. 45 y el bloque salió rojo |
| 6 | El motor toma el artículo de otro tributo | Motor | 1 | Purísima, `nacion`: lista de sujetos del predial |
| 7 | El motor marca `sí` en un campo "otros" sin sustento | Motor | 1 | Falan, `base_gravable.otros`: el art. 68 no cita ninguna norma |
| 8 | Criterio ambiguo o solapado del catálogo | Indecidible | 5 | Tibasosa y Gámbita, campos "otra/otros": regla general o regla aparte; Gámbita, `juegos_de_suerte_y_azar`: el criterio invierte el sentido |
| 9 | Alcance del bloque: artículo vecino | Indecidible | 2 | Zipacón: "hecho imponible" (art. 31) frente a "hecho generado" (art. 32) |
| 10 | La matriz infiere una obligación que el texto no dice expresamente | Indecidible | 4 | Galán y Gámbita, `declarar_ica`: "serán sujetos en lo relativo a esas actividades" |
| 11 | La matriz lee distinto una expresión equivalente | Indecidible | 1 | Barranquilla, `hospitales_vinculados`: "IPS en los planes obligatorios de salud" |
| 12 | Artefacto de medición (tipo del campo, vacío frente a `no`) | Medición | 2 | Tibasosa, `anticipo.cual`: el catálogo tipa `si_no`, la matriz guarda "30 y 40 %" |

Total: 34 (matriz errada 16, motor errado 4, ambiguo o artefacto 14).

**Texto libre (9 casos):** equivalente que no pasa el umbral de 90, 3 (Segovia 87,5, Vetas 75, Barranquilla 75); motor omite, 2; matriz con un valor fuera de lugar, 1; ambiguo, 3.

### Revisiones de contexto (solo texto, sin lectura a la vista)

Dos campos concentran desacuerdos y apuntan a criterios, no a lectura:

- **`ley_1819_de_2016` y `ley_14_de_1983` (base gravable):** 14 de 27 pares fallan en `ajuste` para la Ley 1819. De los 11 con matriz `sí` y motor `no`, en 5 la Ley 1819 aparece en el artículo de autorización legal contiguo (por ejemplo Vetas, p. 22) y en 6 no aparece en la página ni en la vecina. Con `no` en la matriz y `sí` en el motor, en 3 de 3 la ley sí aparece. El criterio pide "remitirse expresamente" a la ley al definir la base; no dice si basta la mención en el artículo de autorización.
- **`faccion_del_ano_inicio_fin` y `fecha_de_generacion_del_primer_ingreso_gravable` (causación):** fallan 9 de 19 y 8 de 19. Los dos criterios dicen `sí` cuando el ICA se causa desde el inicio de la actividad, así que cualquier artículo "desde la iniciación de las actividades" activa ambos. La matriz los separa de forma que el catálogo no explica (en Rioblanco la matriz pone `no` para un texto que el criterio cubre).

## Acierto corregido del motor contra el PDF (en la muestra)

Base: los pares comparables de `ajuste`, con la hipótesis de que los acuerdos son reales (los 20 controles lo fueron). Las filas de ambiguos se tratan de tres formas.

| Hoja | Acierto actual contra la matriz | Ambiguos como fallo (central) | Ambiguos a mitad | Ambiguos como acierto (techo) | Intervalo aproximado |
|---|---|---|---|---|---|
| Elementos del tributo (1.500 pares) | 83,2 % (1.248) | 91,1 % | 93,9 % | 96,7 % | 87 % a 97 % |
| Actividades No Sujetas (377 pares) | 85,1 % (321) | 94,3 % | 96,5 % | 98,6 % | 90 % a 99 % |

Cómo se calculó: acierto corregido = acuerdos + desacuerdos × fracción de "motor correcto". La fracción ponderada por bloque es 0,47 en Elementos y 0,62 en No Sujetas. El límite inferior usa el extremo inferior de Wilson al 95 % de esa fracción (0,23 y 0,36); el superior suma los ambiguos. Con 19 y 15 casos el intervalo es amplio y debe leerse como orden de magnitud. En el caso sin ponderar, Elementos da 90,3 % y No Sujetas 93,1 %.

Salvedades:

- El cálculo supone que los acuerdos son reales. Se comprobaron 20 y todos lo fueron, pero con 20 casos no se descartan unos pocos puntos porcentuales de acuerdos falsos. Si fueran un 3 %, el acierto corregido bajaría unos 3 puntos.
- El muestreo por bloques no cubre todos los campos con la misma densidad; los bloques de `sujeto_activo` y `actividades_ocasionales` (3 desacuerdos) no tienen muestra.
- La muestra del grupo `ajuste` (30 documentos) puede no representar a `prueba`.

## Conclusión

1. **El 85 % es un piso, no un techo.** En la muestra, el motor tiene razón contra el PDF en 8 de 19 desacuerdos de Elementos y en 8 de 15 de No Sujetas, y la matriz solo en 3 y 1. El resto (8 y 6) no se puede decidir con el criterio actual. El acierto del motor contra el PDF queda en el orden de 91 % (Elementos) y 94 % (No Sujetas) con los ambiguos como fallo, con un intervalo amplio por el tamaño de la muestra. La cifra contra la matriz subestima al motor, y sobre todo en cuatro lugares: la matriz contradice su propia cita o omite ítems de la página siguiente, y los criterios solapados de `otra/otros`, `ley_1819` y `faccion_del_ano`/`fecha_de_generacion` no tienen una respuesta única.
2. **Solo 4 de los 34 desacuerdos son claramente del motor** (omisión de un artículo en otra ubicación, artículo de otro tributo, un `otros` sin sustento). No hay un patrón de mala lectura de tablas ni de confusión de excepciones.
3. **Rojos del grupo `todos`:** 10 de 15 (67 %, intervalo 42 % a 85 %) son correctos: el acuerdo no tiene el elemento o el archivo es una parte o modificación. Extrapolado a los 512 rojos serían unos 340 (de 215 a 435), con la advertencia de que casi un tercio de los rojos está en documentos sin texto útil, donde el motor no pudo leer. Los fallos reales (2 de 15) son impuestos mínimos y causación dentro de artículos que hablan de otra cosa. Los amarillos son fiables: 10 de 10 con cita real y 9 de 10 con todos los valores correctos.

## Recomendaciones (no aplicadas)

1. **Aclarar tres criterios del catálogo** y re-medir sin tocar el motor: (a) separar `faccion_del_ano_inicio_fin` de `fecha_de_generacion_del_primer_ingreso_gravable` o marcar solo uno con `sí` para "desde el inicio de la actividad"; (b) para los campos `otra/otros` decir si cuenta la regla general del artículo o solo las reglas con ítem propio y que no tengan campo en el bloque; (c) en `ley_1819_de_2016`, `ley_14_de_1983` y `juegos_de_suerte_y_azar` precisar si basta la mención en el artículo de autorización legal y corregir el sentido invertido del último. Corregir también el tipo de `anticipo.cual`, `base_gravable_especial.cual` y `cual_2`, que siguen como `si_no`.
2. **Dejar de medir contra la matriz los campos sin respuesta única** (otra/otros, ley_1819, los dos de causación, `obligados_a` cuando el texto solo dice que "serán sujetos en lo relativo a esas actividades") o marcar su referencia como `revisar`, y revisar a mano un lote pequeño de referencias donde el valor contradice su propia cita (7 de los 34 casos). Para texto libre, normalizar "no aplica", números y unidades ("1UVT" frente a "una (1) UVT") antes de comparar; con el umbral actual de 90 se pierden equivalentes (15 de 39 pasan; con 80 pasarían 18 y con 75, 21, sin haber verificado que todos sean equivalentes).
3. **Pedidos y reporte del grupo `todos`:** (a) reportar aparte los rojos en documentos sin texto útil (unos 170 de 512), porque no son "no encontrado" sino "no legible"; (b) consolidar por municipio los acuerdos partidos en archivos "Parte" antes de contar rojos; (c) para el bloque cuyo elemento falló por estar en otro artículo (Tausa, art. 67; Almeida, impuesto mínimo en el parágrafo de las tarifas; Cajamarca, causación en el artículo de matrícula), probar un segundo intento de localización solo para los rojos con palabras clave ampliadas, con costo bajo por ser solo rojos.

## Límites de la validación

- Muestra pequeña: 19 casos en Elementos, 15 en No Sujetas, 15 rojos y 10 amarillos. Los intervalos son aproximados.
- El tope por bloque cambia la representación de los bloques; se corrigió con pesos por bloque, pero los bloques de uno o dos casos pesan mucho.
- Varios veredictos se apoyan solo en la capa de texto del PDF (marcados [T]). En los rojos de documentos escaneados o con OCR defectuoso (Nemocón, El Espino) no es posible buscar en todo el documento.
- Los rojos "correctos por archivo" lo son frente al archivo, no frente al acuerdo completo.
- El conteo de ley_1819 y de los campos de causación se hizo con la capa de texto y no se leyó a la vista.
- No se abrió ningún documento de `prueba`.
