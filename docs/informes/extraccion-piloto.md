# Informe del piloto de extracción

Citas reales mide alucinación: de los bloques `ENCONTRADO`, cuántos tienen una cita que aparece en el documento (verde o amarillo). La cobertura se lee siempre junto a las citas reales: de los bloques confiables del set de oro, cuántos encontró el motor. El acierto en valores usa solo referencias `confiable`.

El 100 % de citas reales es una garantía del sistema, no una medida del modelo: el verificador descarta toda cita que no aparece en el documento y deja ese bloque en rojo. Lo que mide al modelo es la tasa de citas rechazadas: de las citas que devolvió, qué parte inventó o copió mal y fue descartada.

## Corrida prueba_completa

### Total

| Corrida | Citas reales | Citas rechazadas | Citas en verde | Cobertura | Página correcta | Acierto en valores | Hallazgos sin referencia |
|---|---|---|---|---|---|---|---|
| total | 100.0 % | 1.0 % | 80.5 % | 97.0 % (802/827) | 93.6 % | 83.7 % (5838/6972) | 382 |

Cifras con el oro original de la matriz.

### Oro original frente a oro corregido

La cifra de arriba usa el oro original de la matriz. Esta sección repite el acierto principal con las correcciones de `motor/catalogo/oro_correcciones.csv` (reglas de `docs/informes/criterios-oro.md`); el original no se edita. El evaluador es el mismo, con la misma comparación por presencia en e-commerce.

| Corte | Oro original | Oro corregido |
|---|---|---|
| Total | 83.7 % (5838/6972) | 90.7 % (6322/6972) |
| Actividades No Sujetas | 86.0 % (1044/1214) | 92.3 % (1120/1214) |
| Elementos del tributo | 85.8 % (4317/5029) | 92.2 % (4638/5029) |
| Tarifas | 65.4 % (477/729) | 77.4 % (564/729) |
| Semáforo verde | 87.9 % (4756/5413) | 93.7 % (5072/5413) |
| Semáforo amarillo | 74.1 % (1081/1459) | 85.6 % (1249/1459) |
| Semáforo sin extracción | 1.0 % (1/100) | 1.0 % (1/100) |

| Semáforo | Bloques correctos, oro original | Bloques correctos, oro corregido |
|---|---|---|
| verde | 57.3 % (397/693) | 75.3 % (522/693) |
| amarillo | 31.2 % (34/109) | 49.5 % (54/109) |
| sin extracción | 0.0 % (0/25) | 0.0 % (0/25) |

Correcciones evaluadas por regla; "desacuerdo" es un valor en que el modelo discrepaba del oro original y "acuerdo" uno en que coincidía (la corrección lo vuelve discrepante):

| Regla | En desacuerdo | En acuerdo | Total |
|---|---|---|---|
| R01 | 178 | 8 | 186 |
| R02 | 102 | 2 | 104 |
| R03 | 25 | 2 | 27 |
| R04 | 57 | 5 | 62 |
| R05 | 18 | 2 | 20 |
| R07 | 32 | 5 | 37 |
| R08 | 26 | 13 | 39 |
| R10 | 102 | 8 | 110 |
| R11 | 6 | 0 | 6 |
| Total | 546 | 45 | 591 |

### Acierto corregido ajustado

Se revisaron todos los desacuerdos pero solo una muestra de los acuerdos. En esa muestra el oro estaba mal en 45 de 1134 acuerdos (p = 4.0 %, Wilson 95 % 3.0 % a 5.3 %). Los acuerdos sin revisar probablemente tienen la misma tasa de error, y corregirlos convertiría aciertos en fallos, así que el acierto corregido sobrestima. El ajustado resta `p` por cada acierto no revisado: (aciertos corregidos - p x aciertos no revisados) / valores evaluables. El intervalo solo propaga la incertidumbre de `p`; no incluye la variación de cuáles acuerdos quedaron sin revisar.

Acierto corregido sin ajustar: 90.7 % (6322/6972); acuerdos sin revisar: 4704; errores esperados del oro entre ellos: 186.7.

| Corte | Acierto corregido | Aciertos sin revisar | Acierto corregido ajustado (IC 95 %) |
|---|---|---|---|
| Total | 90.7 % (6322/6972) | 4704 | 88.0 % [87.1 % a 88.7 %] |
| Actividades No Sujetas | 92.3 % (1120/1214) | 874 | 89.4 % [88.5 % a 90.1 %] |
| Elementos del tributo | 92.2 % (4638/5029) | 3605 | 89.4 % [88.4 % a 90.1 %] |
| Tarifas | 77.4 % (564/729) | 225 | 76.1 % [75.7 % a 76.4 %] |
| Semáforo amarillo | 85.6 % (1249/1459) | 710 | 83.7 % [83.0 % a 84.2 %] |
| Semáforo sin extracción | 1.0 % (1/100) | 0 | 1.0 % [1.0 % a 1.0 %] |
| Semáforo verde | 93.7 % (5072/5413) | 3994 | 90.8 % [89.8 % a 91.5 %] |

### Por hoja

| Hoja | Citas reales | Citas rechazadas | Citas en verde | Cobertura | Página correcta | Acierto en valores | Hallazgos sin referencia |
|---|---|---|---|---|---|---|---|
| Actividades No Sujetas | 100.0 % | 0.0 % | 88.3 % | 96.6 % (86/89) | 96.5 % | 86.0 % (1044/1214) | 40 |
| Elementos del tributo | 100.0 % | 1.3 % | 86.0 % | 97.0 % (681/702) | 93.1 % | 85.8 % (4317/5029) | 282 |
| Tarifas | 100.0 % | 0.0 % | 15.0 % | 97.2 % (35/36) | 97.1 % | 65.4 % (477/729) | 60 |

### Los 10 bloques con peor acierto

| Bloque | Citas reales | Citas rechazadas | Citas en verde | Cobertura | Página correcta | Acierto en valores | Hallazgos sin referencia |
|---|---|---|---|---|---|---|---|
| tarifas.tarifas_de_ica_e_commerce | 100.0 % | 0.0 % | 100.0 % | 0.0 % (0/1) | n/d | 0.0 % (0/3) | 4 |
| elementos_del_tributo.base_presunta_minima | 100.0 % | 0.0 % | 20.0 % | 60.0 % (6/10) | 100.0 % | 50.9 % (28/55) | 13 |
| elementos_del_tributo.evidencia_de_la_disminucion_de_la_base_gravable | 100.0 % | 0.0 % | 100.0 % | 55.6 % (5/9) | 100.0 % | 55.6 % (5/9) | 13 |
| tarifas.tarifas_actividades_economicas | 100.0 % | 0.0 % | 11.7 % | 100.0 % (35/35) | 97.1 % | 65.7 % (477/726) | 56 |
| actividades_no_sujetas.contribuyentes_que_realicen_actividades_no_sujetas_estan_obligados_a | 100.0 % | 0.0 % | 82.7 % | 89.3 % (25/28) | 92.0 % | 71.4 % (40/56) | 16 |
| elementos_del_tributo.causacion_del_ingreso_para_el_ica | 100.0 % | 2.2 % | 95.6 % | 94.4 % (67/71) | 94.0 % | 74.1 % (258/348) | 19 |
| elementos_del_tributo.base_gravable_especial | 100.0 % | 1.9 % | 53.9 % | 100.0 % (45/45) | 91.1 % | 76.9 % (558/726) | 36 |
| elementos_del_tributo.base_gravable | 100.0 % | 1.0 % | 95.1 % | 100.0 % (81/81) | 92.6 % | 77.1 % (249/323) | 13 |
| elementos_del_tributo.causacion_de_los_servicios_publicos_domiciliarios_para_el_ica | 100.0 % | 0.0 % | 89.0 % | 96.2 % (50/52) | 96.0 % | 86.3 % (264/306) | 29 |
| actividades_no_sujetas.actividades_no_sujetas | 100.0 % | 0.0 % | 91.2 % | 100.0 % (61/61) | 98.4 % | 86.7 % (1004/1158) | 24 |

### Los 10 bloques con mejor acierto

| Bloque | Citas reales | Citas rechazadas | Citas en verde | Cobertura | Página correcta | Acierto en valores | Hallazgos sin referencia |
|---|---|---|---|---|---|---|---|
| elementos_del_tributo.hecho_imponible | 100.0 % | 1.9 % | 92.2 % | 100.0 % (35/35) | 100.0 % | 100.0 % (35/35) | 65 |
| elementos_del_tributo.sujeto_activo | 100.0 % | 1.9 % | 89.1 % | 98.7 % (77/78) | 90.9 % | 97.4 % (76/78) | 18 |
| elementos_del_tributo.actividades_ocasionales | 100.0 % | 2.2 % | 90.0 % | 97.8 % (44/45) | 90.9 % | 93.3 % (42/45) | 39 |
| elementos_del_tributo.periodo_gravable | 100.0 % | 0.0 % | 88.7 % | 96.1 % (74/77) | 90.5 % | 92.7 % (508/548) | 13 |
| elementos_del_tributo.sujeto_pasivos | 100.0 % | 0.0 % | 83.7 % | 100.0 % (83/83) | 88.0 % | 90.2 % (1544/1711) | 7 |
| elementos_del_tributo.hecho_generador | 100.0 % | 1.9 % | 91.2 % | 98.9 % (87/88) | 96.6 % | 88.8 % (703/792) | 3 |
| elementos_del_tributo.anticipo | 100.0 % | 2.4 % | 95.1 % | 96.4 % (27/28) | 100.0 % | 88.7 % (47/53) | 14 |
| actividades_no_sujetas.actividades_no_sujetas | 100.0 % | 0.0 % | 91.2 % | 100.0 % (61/61) | 98.4 % | 86.7 % (1004/1158) | 24 |
| elementos_del_tributo.causacion_de_los_servicios_publicos_domiciliarios_para_el_ica | 100.0 % | 0.0 % | 89.0 % | 96.2 % (50/52) | 96.0 % | 86.3 % (264/306) | 29 |
| elementos_del_tributo.base_gravable | 100.0 % | 1.0 % | 95.1 % | 100.0 % (81/81) | 92.6 % | 77.1 % (249/323) | 13 |

### Precisión por color del semáforo

El color es el semáforo del bloque extraído; `sin extracción` agrupa los bloques que el motor no encontró. Los valores son los del acierto principal (referencias `confiable`, sin texto libre, mismas exclusiones), por eso la suma por color es el total. Un bloque "evaluable" tiene al menos un valor evaluable; "bloque correcto" es el que lo tiene todo bien.

| Color | Hoja | Bloques | Bloques evaluables | Valores correctos | Acierto en valores | Bloques correctos |
|---|---|---|---|---|---|---|
| verde | todas | 1065 | 693 | 4756/5413 | 87.9 % | 57.3 % (397/693) |
| verde | Actividades No Sujetas | 136 | 78 | 986/1141 | 86.4 % | 32.1 % (25/78) |
| verde | Elementos del tributo | 913 | 611 | 3742/4232 | 88.4 % | 60.4 % (369/611) |
| verde | Tarifas | 16 | 4 | 28/40 | 70.0 % | 75.0 % (3/4) |
| amarillo | todas | 258 | 109 | 1081/1459 | 74.1 % | 31.2 % (34/109) |
| amarillo | Actividades No Sujetas | 18 | 8 | 58/67 | 86.6 % | 50.0 % (4/8) |
| amarillo | Elementos del tributo | 149 | 70 | 574/706 | 81.3 % | 34.3 % (24/70) |
| amarillo | Tarifas | 91 | 31 | 449/686 | 65.5 % | 19.4 % (6/31) |
| sin extracción | todas | 445 | 25 | 1/100 | 1.0 % | 0.0 % (0/25) |
| sin extracción | Actividades No Sujetas | 54 | 3 | 0/6 | 0.0 % | 0.0 % (0/3) |
| sin extracción | Elementos del tributo | 290 | 21 | 1/91 | 1.1 % | 0.0 % (0/21) |
| sin extracción | Tarifas | 101 | 1 | 0/3 | 0.0 % | 0.0 % (0/1) |

Conciliación: 5838/6972 por color frente a 5838/6972 del total (coincide).

### Señales secundarias

- Campos de texto libre (texto normalizado, parecido >= 90): 72/165.
- Referencias `revisar` (no entran al acierto): 1369/1855 coinciden.
- Hallazgos sin referencia (no cuentan como error): 382.
- Costo y tiempo: 0.09 USD por documento (9.50 USD en 104 documentos), 61.5 s por documento.

### Ejemplos de desacuerdo

- `01d114da5b9e` elementos_del_tributo.hecho_generador.con_establecimiento: la matriz dice `si` y el motor `no`.
  Cita del motor: El hecho generador del Impuesto de Industria y Comercio está constituido por el ejercicio o realización directa o indirecta de cualquier actividad industrial, comercial o de servicios en la jurisdicción del Municipio de Buenavista.
- `01d114da5b9e` elementos_del_tributo.hecho_generador.de_forma_ocasional: la matriz dice `si` y el motor `no`.
  Cita del motor: El hecho generador del Impuesto de Industria y Comercio está constituido por el ejercicio o realización directa o indirecta de cualquier actividad industrial, comercial o de servicios en la jurisdicción del Municipio de Buenavista.
- `01d114da5b9e` elementos_del_tributo.hecho_generador.de_forma_permanente: la matriz dice `si` y el motor `no`.
  Cita del motor: El hecho generador del Impuesto de Industria y Comercio está constituido por el ejercicio o realización directa o indirecta de cualquier actividad industrial, comercial o de servicios en la jurisdicción del Municipio de Buenavista.
- `01d114da5b9e` elementos_del_tributo.hecho_generador.sin_establecimiento: la matriz dice `si` y el motor `no`.
  Cita del motor: El hecho generador del Impuesto de Industria y Comercio está constituido por el ejercicio o realización directa o indirecta de cualquier actividad industrial, comercial o de servicios en la jurisdicción del Municipio de Buenavista.
- `01d114da5b9e` elementos_del_tributo.sujeto_pasivos.departamento: la matriz dice `si` y el motor `no`.
  Cita del motor: Es sujeto pasivo del Impuesto de Industria y Comercio la persona natural o jurídica, o la sociedad de hecho, que realice el hecho generador de la obligación tributaria. 
Son contribuyentes del Impuesto de Industria y Comercio, las sociedades de economía mixta y las empresas industriales y comerciales del Estado.

## Corrida ajuste_completa (referencia de ajuste, no es la medición final)

### Total

| Corrida | Citas reales | Citas rechazadas | Citas en verde | Cobertura | Página correcta | Acierto en valores | Hallazgos sin referencia |
|---|---|---|---|---|---|---|---|
| total | 100.0 % | 0.5 % | 83.6 % | 97.6 % (242/248) | 94.2 % | 81.0 % (1765/2179) | 115 |

Cifras con el oro original de la matriz.

### Oro original frente a oro corregido

La cifra de arriba usa el oro original de la matriz. Esta sección repite el acierto principal con las correcciones de `motor/catalogo/oro_correcciones.csv` (reglas de `docs/informes/criterios-oro.md`); el original no se edita. El evaluador es el mismo, con la misma comparación por presencia en e-commerce.

| Corte | Oro original | Oro corregido |
|---|---|---|
| Total | 81.0 % (1765/2179) | 88.0 % (1918/2179) |
| Actividades No Sujetas | 85.1 % (319/375) | 96.0 % (360/375) |
| Elementos del tributo | 84.3 % (1254/1488) | 91.5 % (1361/1488) |
| Tarifas | 60.8 % (192/316) | 62.3 % (197/316) |
| Semáforo verde | 84.5 % (1473/1743) | 92.5 % (1612/1743) |
| Semáforo amarillo | 68.4 % (292/427) | 71.7 % (306/427) |
| Semáforo sin extracción | 0.0 % (0/9) | 0.0 % (0/9) |

| Semáforo | Bloques correctos, oro original | Bloques correctos, oro corregido |
|---|---|---|
| verde | 52.3 % (113/216) | 70.8 % (153/216) |
| amarillo | 26.9 % (7/26) | 26.9 % (7/26) |
| sin extracción | 0.0 % (0/6) | 0.0 % (0/6) |

Correcciones evaluadas por regla; "desacuerdo" es un valor en que el modelo discrepaba del oro original y "acuerdo" uno en que coincidía (la corrección lo vuelve discrepante):

| Regla | En desacuerdo | En acuerdo | Total |
|---|---|---|---|
| R01 | 65 | 3 | 68 |
| R02 | 47 | 3 | 50 |
| R03 | 14 | 0 | 14 |
| R04 | 11 | 0 | 11 |
| R05 | 5 | 0 | 5 |
| R07 | 0 | 3 | 3 |
| R08 | 16 | 6 | 22 |
| R10 | 7 | 0 | 7 |
| R11 | 5 | 0 | 5 |
| Total | 170 | 15 | 185 |

### Acierto corregido ajustado

Se revisaron todos los desacuerdos pero solo una muestra de los acuerdos. En esa muestra el oro estaba mal en 15 de 414 acuerdos (p = 3.6 %, Wilson 95 % 2.2 % a 5.9 %). Los acuerdos sin revisar probablemente tienen la misma tasa de error, y corregirlos convertiría aciertos en fallos, así que el acierto corregido sobrestima. El ajustado resta `p` por cada acierto no revisado: (aciertos corregidos - p x aciertos no revisados) / valores evaluables. El intervalo solo propaga la incertidumbre de `p`; no incluye la variación de cuáles acuerdos quedaron sin revisar.

Acierto corregido sin ajustar: 88.0 % (1918/2179); acuerdos sin revisar: 1351; errores esperados del oro entre ellos: 48.9.

| Corte | Acierto corregido | Aciertos sin revisar | Acierto corregido ajustado (IC 95 %) |
|---|---|---|---|
| Total | 88.0 % (1918/2179) | 1351 | 85.8 % [84.4 % a 86.7 %] |
| Actividades No Sujetas | 96.0 % (360/375) | 263 | 93.5 % [91.9 % a 94.5 %] |
| Elementos del tributo | 91.5 % (1361/1488) | 1020 | 89.0 % [87.4 % a 90.0 %] |
| Tarifas | 62.3 % (197/316) | 68 | 61.6 % [61.1 % a 61.9 %] |
| Semáforo amarillo | 71.7 % (306/427) | 165 | 70.3 % [69.4 % a 70.8 %] |
| Semáforo sin extracción | 0.0 % (0/9) | 0 | 0.0 % [0.0 % a 0.0 %] |
| Semáforo verde | 92.5 % (1612/1743) | 1186 | 90.0 % [88.5 % a 91.0 %] |

### Por hoja

| Hoja | Citas reales | Citas rechazadas | Citas en verde | Cobertura | Página correcta | Acierto en valores | Hallazgos sin referencia |
|---|---|---|---|---|---|---|---|
| Actividades No Sujetas | 100.0 % | 0.0 % | 88.6 % | 92.6 % (25/27) | 96.0 % | 85.1 % (319/375) | 11 |
| Elementos del tributo | 100.0 % | 0.6 % | 89.8 % | 98.1 % (202/206) | 93.6 % | 84.3 % (1254/1488) | 87 |
| Tarifas | 100.0 % | 0.0 % | 18.2 % | 100.0 % (15/15) | 100.0 % | 60.8 % (192/316) | 17 |

### Los 10 bloques con peor acierto

| Bloque | Citas reales | Citas rechazadas | Citas en verde | Cobertura | Página correcta | Acierto en valores | Hallazgos sin referencia |
|---|---|---|---|---|---|---|---|
| tarifas.tarifas_de_ica_e_commerce | 100.0 % | 0.0 % | 100.0 % | 100.0 % (1/1) | 100.0 % | 41.7 % (5/12) | 2 |
| actividades_no_sujetas.contribuyentes_que_realicen_actividades_no_sujetas_estan_obligados_a | 100.0 % | 0.0 % | 78.6 % | 75.0 % (6/8) | 83.3 % | 50.0 % (8/16) | 5 |
| tarifas.tarifas_actividades_economicas | 100.0 % | 0.0 % | 10.0 % | 100.0 % (14/14) | 100.0 % | 61.5 % (187/304) | 15 |
| elementos_del_tributo.anticipo | 100.0 % | 0.0 % | 100.0 % | 88.9 % (8/9) | 100.0 % | 72.2 % (13/18) | 1 |
| elementos_del_tributo.base_presunta_minima | 100.0 % | 0.0 % | 30.0 % | 100.0 % (2/2) | 100.0 % | 75.0 % (9/12) | 8 |
| elementos_del_tributo.base_gravable_especial | 100.0 % | 3.4 % | 64.3 % | 100.0 % (15/15) | 93.3 % | 77.1 % (185/240) | 8 |
| elementos_del_tributo.base_gravable | 100.0 % | 0.0 % | 100.0 % | 100.0 % (27/27) | 100.0 % | 77.8 % (84/108) | 3 |
| elementos_del_tributo.causacion_del_ingreso_para_el_ica | 100.0 % | 0.0 % | 85.2 % | 100.0 % (19/19) | 89.5 % | 80.9 % (76/94) | 6 |
| elementos_del_tributo.hecho_generador | 100.0 % | 0.0 % | 96.7 % | 100.0 % (25/25) | 92.0 % | 81.2 % (182/224) | 2 |
| elementos_del_tributo.actividades_ocasionales | 100.0 % | 0.0 % | 91.7 % | 84.6 % (11/13) | 90.9 % | 84.6 % (11/13) | 12 |

### Los 10 bloques con mejor acierto

| Bloque | Citas reales | Citas rechazadas | Citas en verde | Cobertura | Página correcta | Acierto en valores | Hallazgos sin referencia |
|---|---|---|---|---|---|---|---|
| elementos_del_tributo.hecho_imponible | 100.0 % | 3.3 % | 100.0 % | 100.0 % (7/7) | 100.0 % | 100.0 % (7/7) | 20 |
| elementos_del_tributo.periodo_gravable | 100.0 % | 0.0 % | 90.0 % | 100.0 % (20/20) | 90.0 % | 95.8 % (136/142) | 6 |
| elementos_del_tributo.sujeto_activo | 100.0 % | 0.0 % | 100.0 % | 100.0 % (20/20) | 90.0 % | 95.0 % (19/20) | 9 |
| elementos_del_tributo.causacion_de_los_servicios_publicos_domiciliarios_para_el_ica | 100.0 % | 0.0 % | 100.0 % | 100.0 % (18/18) | 100.0 % | 87.7 % (93/106) | 6 |
| elementos_del_tributo.sujeto_pasivos | 100.0 % | 0.0 % | 83.3 % | 100.0 % (24/24) | 87.5 % | 87.1 % (433/497) | 4 |
| actividades_no_sujetas.actividades_no_sujetas | 100.0 % | 0.0 % | 93.3 % | 100.0 % (19/19) | 100.0 % | 86.6 % (311/359) | 6 |
| elementos_del_tributo.evidencia_de_la_disminucion_de_la_base_gravable | 100.0 % | 0.0 % | 100.0 % | 85.7 % (6/7) | 100.0 % | 85.7 % (6/7) | 2 |
| elementos_del_tributo.actividades_ocasionales | 100.0 % | 0.0 % | 91.7 % | 84.6 % (11/13) | 90.9 % | 84.6 % (11/13) | 12 |
| elementos_del_tributo.hecho_generador | 100.0 % | 0.0 % | 96.7 % | 100.0 % (25/25) | 92.0 % | 81.2 % (182/224) | 2 |
| elementos_del_tributo.causacion_del_ingreso_para_el_ica | 100.0 % | 0.0 % | 85.2 % | 100.0 % (19/19) | 89.5 % | 80.9 % (76/94) | 6 |

### Precisión por color del semáforo

El color es el semáforo del bloque extraído; `sin extracción` agrupa los bloques que el motor no encontró. Los valores son los del acierto principal (referencias `confiable`, sin texto libre, mismas exclusiones), por eso la suma por color es el total. Un bloque "evaluable" tiene al menos un valor evaluable; "bloque correcto" es el que lo tiene todo bien.

| Color | Hoja | Bloques | Bloques evaluables | Valores correctos | Acierto en valores | Bloques correctos |
|---|---|---|---|---|---|---|
| verde | todas | 326 | 216 | 1473/1743 | 84.5 % | 52.3 % (113/216) |
| verde | Actividades No Sujetas | 39 | 23 | 301/350 | 86.0 % | 17.4 % (4/23) |
| verde | Elementos del tributo | 281 | 190 | 1133/1317 | 86.0 % | 56.8 % (108/190) |
| verde | Tarifas | 6 | 3 | 39/76 | 51.3 % | 33.3 % (1/3) |
| amarillo | todas | 64 | 26 | 292/427 | 68.4 % | 26.9 % (7/26) |
| amarillo | Actividades No Sujetas | 5 | 2 | 18/21 | 85.7 % | 50.0 % (1/2) |
| amarillo | Elementos del tributo | 32 | 12 | 121/166 | 72.9 % | 8.3 % (1/12) |
| amarillo | Tarifas | 27 | 12 | 153/240 | 63.7 % | 41.7 % (5/12) |
| sin extracción | todas | 120 | 6 | 0/9 | 0.0 % | 0.0 % (0/6) |
| sin extracción | Actividades No Sujetas | 16 | 2 | 0/4 | 0.0 % | 0.0 % (0/2) |
| sin extracción | Elementos del tributo | 77 | 4 | 0/5 | 0.0 % | 0.0 % (0/4) |
| sin extracción | Tarifas | 27 | 0 | 0/0 | n/d | n/d (0/0) |

Conciliación: 1765/2179 por color frente a 1765/2179 del total (coincide).

### Señales secundarias

- Campos de texto libre (texto normalizado, parecido >= 90): 15/40.
- Referencias `revisar` (no entran al acierto): 307/391 coinciden.
- Hallazgos sin referencia (no cuentan como error): 115.
- Costo y tiempo: 0.09 USD por documento (2.66 USD en 30 documentos), 63.7 s por documento.

### Ejemplos de desacuerdo

- `0d6c42df9cd1` elementos_del_tributo.base_gravable.cuales: la matriz dice `no_aplica` y el motor `Artículo 33: la base gravable está constituida por la totalidad de los ingresos ordinarios y extraordinarios percibidos en el periodo gravable por actividades industriales, comerciales o de servicios, incluidos rendimientos financieros, comisiones y en general todos los no exceptuados que provengan de actividad gravada; se restan las exclusiones, exenciones y no sujeciones (prohibido gravamen); se aplican las reglas del artículo 28 del Estatuto Tributario Nacional.`.
  Cita del motor: 4.- BASE GRAVABLE GENERAL  
La base gravable del impuesto de Industria y Comercio está constituida por la totalidad de los ingresos ordinarios y extraordinarios percibidos en el periodo gravable por concepto de actividades industriales, comerciales o de servicios, incluidos los ingresos obtenidos por rendimientos financieros, comisiones y en general todos los que no estén expresamente exceptuados en el presente Estatuto, siempre y cuando provengan de la realización de una actividad gravada. 
Para determinar la base gravable, se resta del total de ingresos ordinarios y extraordinarios, los percibidos por concepto de exclusiones, exenciones y no sujeciones (prohibido gravamen). 
PARÁGRAFO 1. Las reglas previstas en el artículo 28 del Estatuto Tributario Nacional se aplicarán en lo pertinente para efectos de determinar los ingresos del impuesto de Industria y Comercio.
- `0d6c42df9cd1` elementos_del_tributo.causacion_del_ingreso_para_el_ica.faccion_del_ano_inicio_fin: la matriz dice `no` y el motor `si`.
  Cita del motor: El Impuesto de Industria y Comercio se causa desde el inicio de la actividad gravada siempre y cuando confluyan los elementos esenciales del gravamen.
- `0d6c42df9cd1` elementos_del_tributo.causacion_del_ingreso_para_el_ica.otros: la matriz dice `si` y el motor `no`.
  Cita del motor: El Impuesto de Industria y Comercio se causa desde el inicio de la actividad gravada siempre y cuando confluyan los elementos esenciales del gravamen.
- `0daa9849a906` actividades_no_sujetas.actividades_no_sujetas.otra: la matriz dice `no` y el motor `si`.
  Cita del motor: ARTICULO 117. ACTIVIDADES NO SUJETAS: Las actividades desarrolladas en ejercicio de profesiones liberales de manera individual, no son gravadas con el impuesto de industria y comercio teniendo en cuenta el artículo 199 del Decreto 1333 de 1986 que compila el 36 de la Ley 14 de 1983).
- `0daa9849a906` elementos_del_tributo.base_gravable.otros: la matriz dice `no` y el motor `si`.
  Cita del motor: La base gravable del impuesto de industria y comercio, es definido por el Articulo 33 de la ley 14 de 1983, en concordancia con el Articulo 196 del Decreto 1333 de 1986, el cual se liquidará sobre el promedio de ingresos brutos del año inmediatamente anterior, expresados en moneda nacional y obtenido por las personas naturales y jurídicas y Sociedades de hecho indicadas en el Artículo 32 de la ley 14 de 1983 y el Artículo 195 del decreto 1333 de 1986, con exclusión de: las devoluciones, los ingresos provenientes de la venta de activos fijos, el recaudo de   impuestos de aquellos productos cuyo precio esté regulado por el Estado y la percepción de subsidios.

## Corrida ajuste_localizada (referencia de ajuste, no es la medición final)

### Total

| Corrida | Citas reales | Citas rechazadas | Citas en verde | Cobertura | Página correcta | Acierto en valores | Hallazgos sin referencia |
|---|---|---|---|---|---|---|---|
| total | 100.0 % | 0.3 % | 82.7 % | 94.0 % (233/248) | 92.3 % | 77.1 % (1680/2179) | 104 |

Cifras con el oro original de la matriz.

### Oro original frente a oro corregido

La cifra de arriba usa el oro original de la matriz. Esta sección repite el acierto principal con las correcciones de `motor/catalogo/oro_correcciones.csv` (reglas de `docs/informes/criterios-oro.md`); el original no se edita. El evaluador es el mismo, con la misma comparación por presencia en e-commerce.

| Corte | Oro original | Oro corregido |
|---|---|---|
| Total | 77.1 % (1680/2179) | 83.4 % (1818/2179) |
| Actividades No Sujetas | 79.7 % (299/375) | 89.9 % (337/375) |
| Elementos del tributo | 83.9 % (1248/1488) | 90.4 % (1345/1488) |
| Tarifas | 42.1 % (133/316) | 43.0 % (136/316) |
| Semáforo verde | 85.7 % (1409/1644) | 93.2 % (1533/1644) |
| Semáforo amarillo | 60.6 % (266/439) | 63.6 % (279/439) |
| Semáforo sin extracción | 5.2 % (5/96) | 6.2 % (6/96) |

| Semáforo | Bloques correctos, oro original | Bloques correctos, oro corregido |
|---|---|---|
| verde | 51.2 % (104/203) | 69.0 % (140/203) |
| amarillo | 36.7 % (11/30) | 30.0 % (9/30) |
| sin extracción | 0.0 % (0/15) | 13.3 % (2/15) |

Correcciones evaluadas por regla; "desacuerdo" es un valor en que el modelo discrepaba del oro original y "acuerdo" uno en que coincidía (la corrección lo vuelve discrepante):

| Regla | En desacuerdo | En acuerdo | Total |
|---|---|---|---|
| R01 | 57 | 11 | 68 |
| R02 | 49 | 1 | 50 |
| R03 | 13 | 1 | 14 |
| R04 | 7 | 4 | 11 |
| R05 | 5 | 0 | 5 |
| R07 | 2 | 1 | 3 |
| R08 | 19 | 3 | 22 |
| R10 | 6 | 1 | 7 |
| R11 | 5 | 0 | 5 |
| Total | 163 | 22 | 185 |

### Por hoja

| Hoja | Citas reales | Citas rechazadas | Citas en verde | Cobertura | Página correcta | Acierto en valores | Hallazgos sin referencia |
|---|---|---|---|---|---|---|---|
| Actividades No Sujetas | 100.0 % | 0.0 % | 84.1 % | 88.9 % (24/27) | 91.7 % | 79.7 % (299/375) | 12 |
| Elementos del tributo | 100.0 % | 0.0 % | 89.5 % | 95.1 % (196/206) | 92.3 % | 83.9 % (1248/1488) | 77 |
| Tarifas | 100.0 % | 3.3 % | 10.3 % | 86.7 % (13/15) | 92.3 % | 42.1 % (133/316) | 15 |

### Los 10 bloques con peor acierto

| Bloque | Citas reales | Citas rechazadas | Citas en verde | Cobertura | Página correcta | Acierto en valores | Hallazgos sin referencia |
|---|---|---|---|---|---|---|---|
| tarifas.tarifas_de_ica_e_commerce | 100.0 % | 0.0 % | 100.0 % | 0.0 % (0/1) | n/d | 33.3 % (4/12) | 2 |
| elementos_del_tributo.base_presunta_minima | 100.0 % | 0.0 % | 28.6 % | 50.0 % (1/2) | 100.0 % | 41.7 % (5/12) | 6 |
| tarifas.tarifas_actividades_economicas | 100.0 % | 3.6 % | 3.7 % | 92.9 % (13/14) | 92.3 % | 42.4 % (129/304) | 13 |
| actividades_no_sujetas.contribuyentes_que_realicen_actividades_no_sujetas_estan_obligados_a | 100.0 % | 0.0 % | 66.7 % | 75.0 % (6/8) | 66.7 % | 50.0 % (8/16) | 6 |
| elementos_del_tributo.anticipo | 100.0 % | 0.0 % | 100.0 % | 77.8 % (7/9) | 100.0 % | 66.7 % (12/18) | 0 |
| elementos_del_tributo.base_gravable_especial | 100.0 % | 0.0 % | 64.3 % | 93.3 % (14/15) | 92.9 % | 71.2 % (171/240) | 8 |
| elementos_del_tributo.base_gravable | 100.0 % | 0.0 % | 100.0 % | 100.0 % (27/27) | 100.0 % | 78.7 % (85/108) | 3 |
| elementos_del_tributo.causacion_del_ingreso_para_el_ica | 100.0 % | 0.0 % | 71.4 % | 100.0 % (19/19) | 89.5 % | 78.7 % (74/94) | 7 |
| actividades_no_sujetas.actividades_no_sujetas | 100.0 % | 0.0 % | 93.1 % | 94.7 % (18/19) | 100.0 % | 81.1 % (291/359) | 6 |
| elementos_del_tributo.hecho_generador | 100.0 % | 0.0 % | 96.7 % | 100.0 % (25/25) | 96.0 % | 84.4 % (189/224) | 2 |

### Los 10 bloques con mejor acierto

| Bloque | Citas reales | Citas rechazadas | Citas en verde | Cobertura | Página correcta | Acierto en valores | Hallazgos sin referencia |
|---|---|---|---|---|---|---|---|
| elementos_del_tributo.hecho_imponible | 100.0 % | 0.0 % | 100.0 % | 100.0 % (7/7) | 100.0 % | 100.0 % (7/7) | 21 |
| elementos_del_tributo.periodo_gravable | 100.0 % | 0.0 % | 96.3 % | 100.0 % (20/20) | 80.0 % | 95.8 % (136/142) | 4 |
| elementos_del_tributo.sujeto_pasivos | 100.0 % | 0.0 % | 86.7 % | 100.0 % (24/24) | 87.5 % | 89.1 % (443/497) | 4 |
| elementos_del_tributo.causacion_de_los_servicios_publicos_domiciliarios_para_el_ica | 100.0 % | 0.0 % | 100.0 % | 100.0 % (18/18) | 100.0 % | 86.8 % (92/106) | 6 |
| elementos_del_tributo.evidencia_de_la_disminucion_de_la_base_gravable | 100.0 % | 0.0 % | 100.0 % | 85.7 % (6/7) | 100.0 % | 85.7 % (6/7) | 3 |
| elementos_del_tributo.sujeto_activo | 100.0 % | 0.0 % | 95.7 % | 85.0 % (17/20) | 82.4 % | 85.0 % (17/20) | 5 |
| elementos_del_tributo.actividades_ocasionales | 100.0 % | 0.0 % | 95.0 % | 84.6 % (11/13) | 90.9 % | 84.6 % (11/13) | 8 |
| elementos_del_tributo.hecho_generador | 100.0 % | 0.0 % | 96.7 % | 100.0 % (25/25) | 96.0 % | 84.4 % (189/224) | 2 |
| actividades_no_sujetas.actividades_no_sujetas | 100.0 % | 0.0 % | 93.1 % | 94.7 % (18/19) | 100.0 % | 81.1 % (291/359) | 6 |
| elementos_del_tributo.causacion_del_ingreso_para_el_ica | 100.0 % | 0.0 % | 71.4 % | 100.0 % (19/19) | 89.5 % | 78.7 % (74/94) | 7 |

### Precisión por color del semáforo

El color es el semáforo del bloque extraído; `sin extracción` agrupa los bloques que el motor no encontró. Los valores son los del acierto principal (referencias `confiable`, sin texto libre, mismas exclusiones), por eso la suma por color es el total. Un bloque "evaluable" tiene al menos un valor evaluable; "bloque correcto" es el que lo tiene todo bien.

| Color | Hoja | Bloques | Bloques evaluables | Valores correctos | Acierto en valores | Bloques correctos |
|---|---|---|---|---|---|---|
| verde | todas | 305 | 203 | 1409/1644 | 85.7 % | 51.2 % (104/203) |
| verde | Actividades No Sujetas | 37 | 22 | 297/348 | 85.3 % | 13.6 % (3/22) |
| verde | Elementos del tributo | 265 | 180 | 1105/1271 | 86.9 % | 56.1 % (101/180) |
| verde | Tarifas | 3 | 1 | 7/25 | 28.0 % | 0.0 % (0/1) |
| amarillo | todas | 64 | 30 | 266/439 | 60.6 % | 36.7 % (11/30) |
| amarillo | Actividades No Sujetas | 7 | 2 | 2/4 | 50.0 % | 50.0 % (1/2) |
| amarillo | Elementos del tributo | 31 | 16 | 142/185 | 76.8 % | 31.2 % (5/16) |
| amarillo | Tarifas | 26 | 12 | 122/250 | 48.8 % | 41.7 % (5/12) |
| sin extracción | todas | 141 | 15 | 5/96 | 5.2 % | 0.0 % (0/15) |
| sin extracción | Actividades No Sujetas | 16 | 3 | 0/23 | 0.0 % | 0.0 % (0/3) |
| sin extracción | Elementos del tributo | 94 | 10 | 1/32 | 3.1 % | 0.0 % (0/10) |
| sin extracción | Tarifas | 31 | 2 | 4/41 | 9.8 % | 0.0 % (0/2) |

Conciliación: 1680/2179 por color frente a 1680/2179 del total (coincide).

### Señales secundarias

- Campos de texto libre (texto normalizado, parecido >= 90): 16/40.
- Referencias `revisar` (no entran al acierto): 306/391 coinciden.
- Hallazgos sin referencia (no cuentan como error): 104.
- Costo y tiempo: 0.04 USD por documento (1.19 USD en 30 documentos), 69.5 s por documento.

### Ejemplos de desacuerdo

- `0d6c42df9cd1` elementos_del_tributo.base_gravable.cuales: la matriz dice `no_aplica` y el motor `Artículo 33, numeral 4 (Base Gravable General): la base gravable está constituida por la totalidad de los ingresos ordinarios y extraordinarios percibidos en el periodo gravable por actividades industriales, comerciales o de servicios, incluidos rendimientos financieros, comisiones y en general todos los que no estén expresamente exceptuados, siempre que provengan de una actividad gravada; se restan las exclusiones, exenciones y no sujeciones (prohibido gravamen). Parágrafo 1: se aplican las reglas del artículo 28 del Estatuto Tributario Nacional. Parágrafo 2: la base gravable no podrá ser afectada por los valores del parágrafo 4 del artículo 903 y el artículo 912 de la Ley 2010 de 2019.`.
  Cita del motor: 4.- BASE GRAVABLE GENERAL  
La base gravable del impuesto de Industria y Comercio está constituida por la totalidad 
de los ingresos ordinarios y extraordinarios percibidos en el periodo gravable por 
concepto de actividades industriales, comerciales o de servicios, incluidos los ingresos 
obtenidos por rendimientos financieros, comisiones y en general todos los que no estén 
expresamente exceptuados en el presente Estatuto, siempre y cuando provengan de la 
realización de una actividad gravada. 
Para determinar la base gravable, se resta del total de ingresos ordinarios y 
extraordinarios, los percibidos por concepto de exclusiones, exenciones y no sujeciones 
(prohibido gravamen). 
PARÁGRAFO 1. Las reglas previstas en el artículo 28 del Estatuto Tributario Nacional 
se aplicarán en lo pertinente para efectos de determinar los ingresos del impuesto de 
Industria y Comercio. 
PARÁGRAFO 2. La base gravable establecida en el presente artículo, no podrá ser 
afectada por los valores de que trata el parágrafo 4 del artículo 903 y el artículo 912 de 
la Ley 2010 de 2019, las normas que lo modifiquen o adicionen.
- `0d6c42df9cd1` elementos_del_tributo.base_gravable.ley_1819_de_2016: la matriz dice `si` y el motor `no`.
  Cita del motor: 4.- BASE GRAVABLE GENERAL  
La base gravable del impuesto de Industria y Comercio está constituida por la totalidad 
de los ingresos ordinarios y extraordinarios percibidos en el periodo gravable por 
concepto de actividades industriales, comerciales o de servicios, incluidos los ingresos 
obtenidos por rendimientos financieros, comisiones y en general todos los que no estén 
expresamente exceptuados en el presente Estatuto, siempre y cuando provengan de la 
realización de una actividad gravada. 
Para determinar la base gravable, se resta del total de ingresos ordinarios y 
extraordinarios, los percibidos por concepto de exclusiones, exenciones y no sujeciones 
(prohibido gravamen). 
PARÁGRAFO 1. Las reglas previstas en el artículo 28 del Estatuto Tributario Nacional 
se aplicarán en lo pertinente para efectos de determinar los ingresos del impuesto de 
Industria y Comercio. 
PARÁGRAFO 2. La base gravable establecida en el presente artículo, no podrá ser 
afectada por los valores de que trata el parágrafo 4 del artículo 903 y el artículo 912 de 
la Ley 2010 de 2019, las normas que lo modifiquen o adicionen.
- `0d6c42df9cd1` elementos_del_tributo.base_gravable.otros: la matriz dice `no` y el motor `si`.
  Cita del motor: 4.- BASE GRAVABLE GENERAL  
La base gravable del impuesto de Industria y Comercio está constituida por la totalidad 
de los ingresos ordinarios y extraordinarios percibidos en el periodo gravable por 
concepto de actividades industriales, comerciales o de servicios, incluidos los ingresos 
obtenidos por rendimientos financieros, comisiones y en general todos los que no estén 
expresamente exceptuados en el presente Estatuto, siempre y cuando provengan de la 
realización de una actividad gravada. 
Para determinar la base gravable, se resta del total de ingresos ordinarios y 
extraordinarios, los percibidos por concepto de exclusiones, exenciones y no sujeciones 
(prohibido gravamen). 
PARÁGRAFO 1. Las reglas previstas en el artículo 28 del Estatuto Tributario Nacional 
se aplicarán en lo pertinente para efectos de determinar los ingresos del impuesto de 
Industria y Comercio. 
PARÁGRAFO 2. La base gravable establecida en el presente artículo, no podrá ser 
afectada por los valores de que trata el parágrafo 4 del artículo 903 y el artículo 912 de 
la Ley 2010 de 2019, las normas que lo modifiquen o adicionen.
- `0d6c42df9cd1` elementos_del_tributo.causacion_del_ingreso_para_el_ica.faccion_del_ano_inicio_fin: la matriz dice `no` y el motor `si`.
  Cita del motor: El Impuesto de Industria y Comercio se causa desde el inicio de la actividad gravada siempre y cuando confluyan los elementos esenciales del gravamen.
- `0d6c42df9cd1` elementos_del_tributo.causacion_del_ingreso_para_el_ica.otros: la matriz dice `si` y el motor `no`.
  Cita del motor: El Impuesto de Industria y Comercio se causa desde el inicio de la actividad gravada siempre y cuando confluyan los elementos esenciales del gravamen.

## Rojos de la corrida todos_completa, por causa

Bloques `NO_ENCONTRADO`: 1172 de 3893 bloques de 229 archivos (30.1 %). Un rojo no siempre es un fallo del motor: se separan los de documentos sin texto útil (menos del 25 % de las páginas es digital o tiene capa OCR), los de archivos de modificación o partes de un acuerdo partido, y los de documentos normales. Solo los últimos son candidatos a mejora del motor.

| Causa | Rojos (archivo-bloque) | % de los rojos |
|---|---|---|
| Documento sin texto útil | 98 | 8.4 % |
| Archivo de modificación | 80 | 6.8 % |
| Parte de un acuerdo partido | 51 | 4.4 % |
| Documento normal | 943 | 80.5 % |

Por hoja:

| Hoja | Documento sin texto útil | Archivo de modificación | Parte de un acuerdo partido | Documento normal |
|---|---|---|---|---|
| Actividades No Sujetas | 12 | 10 | 6 | 115 |
| Elementos del tributo | 76 | 63 | 38 | 623 |
| Tarifas | 10 | 7 | 7 | 205 |

### Consolidado por acuerdo

De 226 acuerdos, 1 viene partido en varios archivos (`_ParteN`). Un bloque se da por encontrado si aparece en al menos una de las partes: 35 rojos de archivo se recuperan así. Tras consolidar quedan 1125 rojos de 3842 bloques por acuerdo (29.3 %).

| Causa (acuerdo-bloque) | Rojos | % de los rojos |
|---|---|---|
| Documento sin texto útil | 98 | 8.7 % |
| Archivo de modificación | 80 | 7.1 % |
| Parte de un acuerdo partido | 4 | 0.4 % |
| Documento normal | 943 | 83.8 % |

## Comparación de estrategias

### Grupo ajuste

| Estrategia | Citas reales | Citas rechazadas | Citas en verde | Cobertura | Página correcta | Acierto en valores | Hallazgos sin referencia |
|---|---|---|---|---|---|---|---|
| localizada | 100.0 % | 0.3 % | 82.7 % | 94.0 % (233/248) | 92.3 % | 77.1 % (1680/2179) | 104 |
| completa | 100.0 % | 0.5 % | 83.6 % | 97.6 % (242/248) | 94.2 % | 81.0 % (1765/2179) | 115 |

Estrategia elegida: **completa** (gana la de mejores citas reales y, a igualdad, la de mejor acierto; si empatan, `localizada` por costo y velocidad).

## Limitaciones

- Referencias de Tarifas excluidas de la métrica porque no son informativas (la matriz repite un mismo valor en todas las secciones del documento; regla en `claves_tarifa_no_informativas`), por corrida: `ajuste_completa`: 190, `ajuste_localizada`: 190, `prueba_completa`: 304.
- Referencias `no` de campos Sí/No que se excluyen porque la matriz contradice su propia cita (el nombre del campo, de dos palabras o más, aparece literal en la cita de la referencia; regla en `claves_referencia_contradictoria`), por corrida: `ajuste_completa`: 13, `ajuste_localizada`: 13, `prueba_completa`: 45.
- Claves excluidas por valores en conflicto entre filas de la matriz: 0.
- Documentos que fallaron y se omitieron, por corrida: `ajuste_completa`: 0, `ajuste_localizada`: 0, `prueba_completa`: 0.
- Bloques sin ejemplos en el grupo de ajuste (el pedido va sin ejemplos): ninguno.

## Criterios definidos por el equipo de desarrollo

Son criterios del equipo de desarrollo, sujetos a revisión. No provienen de la matriz de los estudiantes.

- `elementos_del_tributo.sujeto_activo (presencia)`: Se asigna 'si' cuando el acuerdo municipal identifica expresamente al municipio o distrito como sujeto activo del impuesto de industria y comercio dentro de su jurisdicción, o le atribuye las potestades tributarias de administración, control, fiscalización, determinación, discusión, liquidación, cobro, recaudo, devolución e imposición de sanciones. Si el texto no menciona ni atribuye dicha titularidad o potestades al ente territorial, se asigna 'no'.
- `elementos_del_tributo.sujeto_pasivos (presencia)`: Marque 'si' cuando el acuerdo municipal defina o describa expresamente quiénes son los sujetos pasivos del tributo (personas naturales, jurídicas, sociedades de hecho, consorcios, uniones temporales, patrimonios autónomos, etc.) indicando que son quienes realizan el hecho generador. Marque 'no' si el texto no contiene dicha definición y 'no_aplica' si el acuerdo no regula la materia del tributo correspondiente.
- `elementos_del_tributo.sujeto_pasivos.persona_natural`: Marque 'si' cuando el acuerdo municipal incluya expresamente a las personas naturales dentro de la definición de sujetos pasivos del tributo, ya sea de forma individual o junto con otras categorías de sujetos. Si el texto no las menciona como sujetos pasivos, evalúe 'no' o 'no_aplica' según corresponda.
- `elementos_del_tributo.sujeto_pasivos.persona_juridica`: Marque 'si' cuando el acuerdo municipal incluya expresamente a las personas jurídicas (sociedades, empresas unipersonales, entidades públicas o privadas, consorcios, uniones temporales, patrimonios autónomos, etc.) dentro de la definición de sujetos pasivos del tributo; marque 'no' si la norma excluye o no contempla a las personas jurídicas como sujetos pasivos, y 'no_aplica' si el texto no regula la determinación de sujetos pasivos.
- `elementos_del_tributo.sujeto_pasivos.sociedad_de_hecho`: Seleccione 'si' cuando el acuerdo municipal incluya expresamente a las sociedades de hecho dentro de la enumeración de sujetos pasivos del impuesto; seleccione 'no' cuando el texto no las mencione o las excluya de dicha enumeración.
- `elementos_del_tributo.sujeto_pasivos.comunidades_organizadas`: Marque 'si' si el acuerdo municipal incluye expresamente a las comunidades organizadas como sujetos pasivos del impuesto; marque 'no' si la enumeración de sujetos pasivos no las menciona y se limita a personas naturales, jurídicas, sociedades de hecho, consorcios, uniones temporales o patrimonios autónomos; use 'no_aplica' si el texto no regula sujetos pasivos.
- `elementos_del_tributo.sujeto_pasivos.sucesiones_iliquidas`: Marque 'si' si el acuerdo municipal incluye expresamente a las sucesiones ilíquidas dentro de la enumeración de sujetos pasivos del impuesto; marque 'no' si la lista de sujetos pasivos omite mencionarlas, y 'no_aplica' si el texto no regula la materia de sujetos pasivos.
- `elementos_del_tributo.sujeto_pasivos.consorcios`: Selecciona 'si' cuando el acuerdo municipal mencione expresamente a los consorcios (junto con uniones temporales o patrimonios autónomos) como sujetos pasivos del impuesto; selecciona 'no' cuando la definición de sujeto pasivo no los incluya y 'no_aplica' cuando el texto no regule la materia de sujetos pasivos.
- `elementos_del_tributo.sujeto_pasivos.empresas_unipersonales`: Marque 'si' si el acuerdo municipal incluye expresamente a las empresas unipersonales dentro de la enumeración de sujetos pasivos del impuesto; marque 'no' si la lista de sujetos pasivos no las menciona, y 'no_aplica' si el texto no regula la determinación de sujetos pasivos.
- `elementos_del_tributo.sujeto_pasivos.uniones_temporales`: Marque 'si' cuando el acuerdo municipal incluya expresamente a las uniones temporales dentro de la enumeración de sujetos pasivos del impuesto, y marque 'no' cuando la norma no las mencione o solo se refiera a personas naturales, jurídicas, sociedades de hecho y patrimonios autónomos sin incluirlas.
- `elementos_del_tributo.sujeto_pasivos.patrimonios_autonomos`: Marque 'si' cuando el acuerdo municipal incluya expresamente a los patrimonios autónomos dentro de la enumeración de sujetos pasivos del impuesto; marque 'no' cuando la norma defina los sujetos pasivos sin mencionarlos o los excluya, y use 'no_aplica' si el texto no regula la materia de sujetos pasivos.
- `elementos_del_tributo.sujeto_pasivos.fiducias`: Marque 'si' únicamente si el acuerdo municipal menciona expresamente a las fiducias o a los patrimonios autónomos derivados de contratos de fiducia como sujetos pasivos del impuesto; en caso contrario, marque 'no'. Si el texto no regula la materia de sujetos pasivos o no permite determinar la inclusión de las fiducias, marque 'no_aplica'.
- `elementos_del_tributo.sujeto_pasivos.cuentas_de_participacion`: Marque 'si' cuando el acuerdo municipal incluya expresamente las cuentas de participación (o figuras contractuales asimiladas) dentro de la enumeración de sujetos pasivos del impuesto; marque 'no' cuando la norma solo mencione consorcios, uniones temporales y patrimonios autónomos sin referirse a cuentas de participación; y use 'no_aplica' si el texto no regula la determinación de sujetos pasivos.
- `elementos_del_tributo.sujeto_pasivos.entidades_sin_animo_de_lucro`: Seleccione 'si' si el acuerdo municipal incluye expresamente a las entidades sin ánimo de lucro dentro de la definición de sujetos pasivos del impuesto; seleccione 'no' si la definición de sujetos pasivos solo menciona personas naturales, jurídicas, sociedades de hecho, consorcios, uniones temporales, patrimonios autónomos u otras entidades sin referirse a las entidades sin ánimo de lucro; y seleccione 'no_aplica' si el texto no aborda la determinación de sujetos pasivos.
- `elementos_del_tributo.sujeto_pasivos.propiedad_horizontal`: Marque 'si' cuando el acuerdo municipal incluya expresamente a la propiedad horizontal (o a las personas jurídicas que la conforman) dentro de la enumeración de sujetos pasivos del impuesto; marque 'no' cuando la lista de sujetos pasivos no la mencione y se limite a personas naturales, jurídicas, sociedades de hecho, consorcios, uniones temporales y patrimonios autónomos; use 'no_aplica' si el texto no regula sujetos pasivos.
- `elementos_del_tributo.sujeto_pasivos.establecimientos_publicos`: Marque 'si' cuando el acuerdo municipal incluya expresamente a los establecimientos públicos dentro de la enumeración de sujetos pasivos del impuesto; marque 'no' cuando la norma solo mencione personas naturales, jurídicas, sociedades de hecho, consorcios, uniones temporales o patrimonios autónomos sin referirse a los establecimientos públicos, y use 'no_aplica' si el texto no regula la materia de sujetos pasivos.
- `elementos_del_tributo.sujeto_pasivos.empresas_industriales_y_comerciales_del_estado`: Se asigna 'si' cuando el acuerdo municipal incluye expresamente a las Empresas Industriales y Comerciales del Estado (de cualquier orden: nacional, departamental o municipal) dentro de la enumeración de sujetos pasivos del impuesto; se asigna 'no' cuando la norma no las menciona o solo alude a entidades públicas o privadas en términos genéricos sin referirlas de manera expresa.
- `elementos_del_tributo.sujeto_pasivos.sociedades_de_economia_mixta`: Marque 'si' si el acuerdo municipal menciona expresamente a las sociedades de economía mixta como sujetos pasivos del impuesto; marque 'no' si la enumeración de sujetos pasivos no las incluye o solo se refiere a otras entidades; use 'no_aplica' si el texto no regula sujetos pasivos.
- `elementos_del_tributo.sujeto_pasivos.unidades_administrativas_con_regimen_especial`: Selecciona 'si' únicamente si el acuerdo municipal menciona de forma expresa que ciertas unidades administrativas (por ejemplo, establecimientos públicos, empresas industriales y comerciales del Estado o entidades descentralizadas) están sujetas a un régimen tributario especial como sujetos pasivos del ICA; en caso contrario, selecciona 'no' cuando la definición de sujeto pasivo no contemple dicho régimen especial, y 'no_aplica' si el texto no aborda el tema de sujetos pasivos.
- `elementos_del_tributo.sujeto_pasivos.departamento`: Marque 'si' cuando el acuerdo municipal defina expresamente como sujeto pasivo del impuesto a las entidades del orden departamental (o incluya entidades públicas departamentales entre los sujetos pasivos); marque 'no' cuando la definición de sujeto pasivo se limite a personas naturales, jurídicas, sociedades de hecho, consorcios, uniones temporales y patrimonios autónomos sin mencionar entidades departamentales, y 'no_aplica' si el texto no regula sujetos pasivos.
- `elementos_del_tributo.sujeto_pasivos.nacion`: Marque 'si' cuando el acuerdo municipal incluya expresamente a las entidades públicas del orden nacional (como empresas industriales y comerciales del Estado nacionales) dentro de la enumeración de sujetos pasivos del impuesto; marque 'no' cuando la definición de sujetos pasivos se limite a personas naturales, jurídicas, sociedades de hecho, consorcios, uniones temporales o patrimonios autónomos sin mencionar entidades del orden nacional, y 'no_aplica' si el texto no aborda la determinación de sujetos pasivos.
- `elementos_del_tributo.sujeto_pasivos.otros`: Marque 'si' solo si el acuerdo municipal menciona expresamente, como sujeto pasivo del impuesto, a un sujeto adicional que no corresponde a ninguno de los demás campos del bloque. Cite el texto que lo menciona. Una regla general que solo repite o resume lo ya cubierto por los demás campos no cuenta. Marque 'no' si no hay ninguno.
- `elementos_del_tributo.sujeto_pasivos.cuales`: Identifique en el texto del acuerdo municipal las personas naturales o jurídicas, o las actividades económicas, señaladas expresamente como sujetos pasivos del impuesto; si la norma remite a una definición general, transcriba o resuma esa descripción tal como aparece en el articulado.
- `elementos_del_tributo.hecho_generador (presencia)`: Se asigna 'si' cuando el acuerdo municipal define o describe expresamente el hecho generador del impuesto (presupuesto o causa que origina la obligación tributaria, o la realización de actividades industriales, comerciales o de servicios en la jurisdicción). Se asigna 'no' cuando el texto no contiene dicha definición ni descripción del hecho generador, y 'no_aplica' cuando el campo no resulta pertinente para el bloque analizado.
- `elementos_del_tributo.hecho_generador.realizacion_directa`: Marque 'si' cuando el texto del acuerdo describa la realización efectiva de actividades industriales, comerciales, de servicios o financieras en la jurisdicción del municipio, ya sea de forma directa o indirecta, permanente u ocasional, con o sin establecimiento de comercio. Marque 'no' cuando la cita se limite a definir el hecho generador en abstracto como presupuesto jurídico del tributo, sin referirse a la realización concreta de dichas actividades.
- `elementos_del_tributo.hecho_generador.realizacion_indirecta`: Marque 'si' cuando el texto del acuerdo establezca expresamente que el hecho generador del impuesto se realiza de forma directa o indirecta; marque 'no' cuando la definición del hecho generador no contemple la realización indirecta, y 'no_aplica' si el acuerdo no regula el hecho generador del ICA.
- `elementos_del_tributo.hecho_generador.de_forma_permanente`: Se asigna 'si' cuando el texto del acuerdo menciona expresamente que las actividades gravadas pueden realizarse de forma permanente u ocasional (o solo permanente) como parte de la descripción del hecho generador; se asigna 'no' cuando la norma se limita a definir el hecho generador de manera genérica sin referirse a la permanencia de la actividad, y 'no_aplica' si el apartado no aborda el hecho generador.
- `elementos_del_tributo.hecho_generador.de_forma_ocasional`: Marque 'si' cuando el texto del acuerdo incluya expresamente la realización ocasional de las actividades gravadas dentro de la descripción del hecho generador (por ejemplo, 'en forma permanente u ocasional'); marque 'no' cuando el hecho generador se defina de manera general sin mencionar la forma ocasional; y use 'no_aplica' si el acuerdo no regula el hecho generador del ICA.
- `elementos_del_tributo.hecho_generador.con_establecimiento`: Asigne 'si' cuando el texto del acuerdo mencione expresamente que las actividades gravadas se realizan con establecimiento de comercio (o en inmuebles destinados como tal), y 'no' cuando el hecho generador se describa sin referencia a establecimientos de comercio o se limite a la definición genérica del presupuesto del tributo.
- `elementos_del_tributo.hecho_generador.sin_establecimiento`: Marque 'si' cuando el texto del acuerdo mencione explícitamente que el hecho generador del impuesto se causa con o sin establecimiento de comercio (o expresiones equivalentes como 'con establecimientos de comercio o sin ellos'); marque 'no' cuando la definición del hecho generador no haga referencia alguna a la existencia o ausencia de establecimiento de comercio.
- `elementos_del_tributo.hecho_generador.a_traves_del_uso_de_las_tic`: Marque 'si' cuando el texto del acuerdo incluya explícitamente el uso de tecnologías de la información y la comunicación (TIC) como parte del hecho generador del impuesto de industria y comercio; en caso contrario, marque 'no'.
- `elementos_del_tributo.hecho_generador.otros`: Marque 'si' solo si el acuerdo municipal menciona expresamente una modalidad adicional del hecho generador que no corresponde a ninguna de las de los demás campos del bloque. Cite el texto que lo menciona. Una regla general que solo repite o resume lo ya cubierto por los demás campos no cuenta. Marque 'no' si no hay ninguno.
- `elementos_del_tributo.hecho_generador.cuales`: Identifique en el texto del acuerdo municipal el aparte que define el hecho generador del ICA; si se limita a señalar que es el presupuesto o causa que tipifica el tributo y origina la obligación tributaria, registre 'Presupuesto'; si el aparte describe las actividades gravadas sin definir el presupuesto, registre 'no_aplica'.
- `elementos_del_tributo.hecho_imponible (presencia)`: Marque 'si' cuando el acuerdo municipal defina expresamente el hecho imponible del ICA, señalando que el gravamen recae sobre las actividades comerciales, industriales, de servicios y/o financieras que se ejerzan o realicen en la jurisdicción del municipio; use 'no' si el texto no contiene dicha definición y 'no_aplica' si el bloque no resulta pertinente para el acuerdo analizado.
- `elementos_del_tributo.periodo_gravable (presencia)`: Marque 'si' cuando el acuerdo municipal defina o regule expresamente el período gravable del impuesto (por ejemplo, indicando que es anual, bimestral o que corresponde al año calendario o a una fracción de año); marque 'no' si el texto no menciona ni determina el período gravable, y 'no_aplica' si la disposición no regula el impuesto de Industria y Comercio.
- `elementos_del_tributo.periodo_gravable.anual`: Se asigna 'si' cuando el acuerdo municipal establece expresamente que el período gravable del impuesto de Industria y Comercio es anual, comprendido entre el 1 de enero y el 31 de diciembre del respectivo año calendario. Se asigna 'no' cuando el texto define un período gravable distinto al anual, como el bimestral u otra periodicidad inferior.
- `elementos_del_tributo.periodo_gravable.semestral`: Selecciona 'si' únicamente si el acuerdo municipal establece expresamente que el período gravable del impuesto de Industria y Comercio es semestral; si define el período como anual, bimestral u otra periodicidad distinta, selecciona 'no', y si el texto no menciona la periodicidad del período gravable, selecciona 'no_aplica'.
- `elementos_del_tributo.periodo_gravable.cuatrimestral`: Selecciona 'si' únicamente si el acuerdo municipal establece expresamente que el período gravable del impuesto de Industria y Comercio es cuatrimestral; si define el período como anual, bimestral u otra periodicidad distinta, selecciona 'no', y usa 'no_aplica' cuando el texto no regule el período gravable.
- `elementos_del_tributo.periodo_gravable.trimestral`: Seleccione 'si' únicamente si el acuerdo municipal establece expresamente que el período gravable del impuesto de Industria y Comercio es trimestral; si define el período como anual, bimestral u otra periodicidad distinta, seleccione 'no', y use 'no_aplica' cuando el texto no regule el período gravable.
- `elementos_del_tributo.periodo_gravable.bimestral`: Se asigna 'si' cuando el acuerdo municipal establece expresamente que el período gravable del impuesto de Industria y Comercio es bimestral; se asigna 'no' cuando define el período gravable como anual o como el año calendario (1 de enero a 31 de diciembre), y 'no_aplica' cuando el texto no menciona ni define el período gravable del impuesto.
- `elementos_del_tributo.periodo_gravable.mensual`: Marque 'si' solo si el acuerdo municipal establece expresamente que el período gravable del impuesto de Industria y Comercio es mensual; si define el período como anual, bimestral u otra periodicidad distinta, o no lo determina, marque 'no' o 'no_aplica' según corresponda.
- `elementos_del_tributo.periodo_gravable.condiciones_de_periodicidad_si_son_mas_de_un_periodo`: Marque 'si' cuando el acuerdo municipal establezca que el periodo gravable comprende o se compone de más de un periodo (por ejemplo, periodos bimestrales, semestrales o anuales con fracciones internas); marque 'no' cuando el periodo gravable sea único y no se subdivida en varios periodos, y 'no_aplica' cuando el texto no regule periodos gravables o no permita determinar su periodicidad.
- `elementos_del_tributo.causacion_del_ingreso_para_el_ica (presencia)`: Asigne 'si' cuando el texto del acuerdo municipal establezca de forma expresa el momento o hecho a partir del cual se causa el Impuesto de Industria y Comercio (por ejemplo, el inicio de la actividad gravada, la confluencia de los elementos esenciales del tributo, la fecha de iniciación de actividades o el último día del año o período gravable). Asigne 'no' si el acuerdo no menciona ni regula la causación del ingreso para el ICA, y 'no_aplica' si la disposición no guarda relación con este impuesto.
- `elementos_del_tributo.causacion_del_ingreso_para_el_ica.fecha_de_generacion_del_primer_ingreso_gravable`: Asigne 'si' solo cuando el texto del acuerdo fije la causación a partir de la generación del primer ingreso gravable (por ejemplo, 'la fecha de generación del primer ingreso gravable' o 'la primera venta o prestación del servicio') o de un hecho puntual como la compra o la adquisición del bien o servicio. Decir solo que se causa desde el inicio o la iniciación de las actividades NO basta: eso corresponde al campo de la facción del año. Asigne 'no' cuando la norma se limite a la causación general, al inicio de actividades o al período gravable, y 'no_aplica' cuando el acuerdo no trate el tema.
- `elementos_del_tributo.causacion_del_ingreso_para_el_ica.faccion_del_ano_inicio_fin`: Marque 'si' cuando el texto del acuerdo indique que el ICA se causa desde el inicio o la iniciación de las actividades gravadas (o desde el inicio del período) hasta su terminación o hasta el cierre del período, o que existen períodos menores por fracción de año. Mencionar solo la fecha del primer ingreso, la primera venta o la compra NO basta: eso corresponde al otro campo. Marque 'no' cuando la cita se refiera a otros aspectos de la causación (elementos esenciales del tributo, reteica, causación al final del año) sin señalar el inicio ni la fracción de año, y 'no_aplica' si el acuerdo no aborda la causación del ingreso.
- `elementos_del_tributo.causacion_del_ingreso_para_el_ica.realizacion_del_ingreso_art_28_et`: Asigna 'si' únicamente si el acuerdo municipal remite expresamente al artículo 28 del Estatuto Tributario o adopta la realización del ingreso como base para determinar la causación del ICA; asigna 'no' si la causación se regula con otros criterios (inicio de actividad, elementos esenciales del gravamen, período gravable, compra o adquisición del bien o servicio) sin mencionar dicha norma; asigna 'no_aplica' si el texto no aborda la causación del ingreso.
- `elementos_del_tributo.causacion_del_ingreso_para_el_ica.otros`: Marque 'si' solo si el acuerdo municipal menciona expresamente un momento de causación adicional que no corresponde a ninguno de los de los demás campos del bloque (el inicio de actividades y el primer ingreso ya tienen campo propio). Cite el texto que lo menciona. Una regla general que solo repite o resume lo ya cubierto por los demás campos no cuenta. Marque 'no' si no hay ninguno.
- `elementos_del_tributo.causacion_del_ingreso_para_el_ica.cuales`: Identifique en el texto del acuerdo municipal el hecho o momento a partir del cual se entiende causado el Impuesto de Industria y Comercio (por ejemplo, el inicio de la actividad gravada), verificando que se mencionen los elementos esenciales del gravamen, y transcriba ese hecho generador como valor del campo.
- `elementos_del_tributo.causacion_de_los_servicios_publicos_domiciliarios_para_el_ica (presencia)`: Marque 'si' cuando el acuerdo municipal establezca que el impuesto de industria y comercio por la prestación de servicios públicos domiciliarios se causa en el municipio donde se presta el servicio al usuario final sobre el valor promedio mensual facturado, o incluya reglas de causación para generación, transmisión/conexión de energía, transporte de gas o compraventa de energía; marque 'no' si el texto no contempla dicha causación y 'no_aplica' si el acuerdo no regula la materia.
- `elementos_del_tributo.causacion_de_los_servicios_publicos_domiciliarios_para_el_ica.generacion_de_energia_ley_56_de_1981`: Seleccione 'si' cuando el acuerdo municipal disponga que la generación de energía eléctrica continúa gravada por el ICA conforme al artículo 7 de la Ley 56 de 1981; en caso contrario, o si el texto no regula este supuesto, seleccione 'no' o 'no_aplica' según corresponda.
- `elementos_del_tributo.causacion_de_los_servicios_publicos_domiciliarios_para_el_ica.transmision_y_conexion_de_energia`: Selecciona 'si' cuando el acuerdo municipal establezca que, en las actividades de transmisión y conexión de energía eléctrica, el ICA se causa en el municipio donde se encuentre ubicada la subestación, sobre los ingresos promedio obtenidos en dicho municipio; en caso contrario, selecciona 'no'.
- `elementos_del_tributo.causacion_de_los_servicios_publicos_domiciliarios_para_el_ica.transporte_de_gas_combustible`: El campo se marca 'si' cuando el acuerdo municipal establece expresamente que, en las actividades de transporte de gas combustible, el impuesto de industria y comercio se causa sobre los ingresos promedio obtenidos por esa actividad, siempre que la puerta de ciudad esté ubicada en jurisdicción del respectivo municipio o distrito; en caso contrario, se marca 'no'.
- `elementos_del_tributo.causacion_de_los_servicios_publicos_domiciliarios_para_el_ica.energia_electrica_de_empresas_no_generadoras`: Selecciona 'si' cuando el acuerdo municipal establezca que la compraventa de energía eléctrica realizada por empresas no generadoras, cuyos destinatarios no sean usuarios finales, causa el ICA en el municipio del domicilio del vendedor sobre el valor promedio mensual facturado; selecciona 'no' si el texto no contempla esta regla específica para empresas no generadoras.
- `elementos_del_tributo.causacion_de_los_servicios_publicos_domiciliarios_para_el_ica.otros`: Marque 'si' solo si el acuerdo municipal menciona expresamente una regla de causación para servicios públicos domiciliarios adicional que no corresponde a ninguna de las de los demás campos del bloque (por ejemplo, la distribución de energía al usuario final). Cite el texto que lo menciona. Una regla general que solo repite o resume lo ya cubierto por los demás campos no cuenta. La regla general de que se causa donde se presta el servicio al usuario final no cuenta si ya la cubre otro campo. Marque 'no' si no hay ninguno.
- `elementos_del_tributo.causacion_de_los_servicios_publicos_domiciliarios_para_el_ica.cuales`: Identificar y transcribir las reglas específicas de causación del ICA para servicios públicos domiciliarios señaladas en el acuerdo municipal (generación de energía, subestaciones de transmisión, transporte de gas, compraventa de energía, entre otras), indicando en qué supuestos y condiciones se causa el impuesto en la jurisdicción.
- `elementos_del_tributo.base_gravable (presencia)`: Marque 'si' cuando el acuerdo municipal defina o regule expresamente la base gravable del impuesto de industria y comercio, indicando los ingresos que la constituyen y las exclusiones aplicables; marque 'no' si el texto no contiene disposición alguna sobre la base gravable, y 'no_aplica' si la norma no regula el impuesto de industria y comercio.
- `elementos_del_tributo.base_gravable.ley_14_de_1983`: Marque 'si' si el acuerdo municipal fundamenta o desarrolla la base gravable del ICA citando expresamente la Ley 14 de 1983 (por ejemplo, su artículo 33) o su concordancia con el Decreto 1333 de 1986; marque 'no' si define la base gravable sin referirse a dicha ley.
- `elementos_del_tributo.base_gravable.ley_1819_de_2016`: Marque 'si' cuando el acuerdo municipal defina la base gravable del ICA remitiéndose o aplicando expresamente la Ley 1819 de 2016 (por ejemplo, al incorporar las reglas del artículo 28 del Estatuto Tributario Nacional para determinar los ingresos); marque 'no' cuando la base gravable se sustente únicamente en normas anteriores o distintas (Ley 14 de 1983, Decreto 1333 de 1986 u otras) sin referencia a dicha ley.
- `elementos_del_tributo.base_gravable.otros`: Marque 'si' cuando el acuerdo municipal fundamente la base gravable en una norma distinta de la Ley 14 de 1983 y la Ley 1819 de 2016; marque 'no' si no hay otra.
- `elementos_del_tributo.base_gravable.cuales`: Identificar en el acuerdo municipal el artículo que define la base gravable del impuesto de Industria y Comercio y transcribir o resumir los conceptos que la conforman (ingresos ordinarios y extraordinarios, exclusiones, exenciones y no sujeciones); si el acuerdo no regula este elemento, asignar 'no_aplica'.
- `elementos_del_tributo.base_gravable_especial (presencia)`: Marque 'si' cuando el acuerdo municipal establezca reglas especiales para determinar la base gravable del ICA de ciertos contribuyentes o actividades (por ejemplo, margen bruto de comercialización de combustibles, honorarios y comisiones, AIU, ingresos propios de EPS/IPS, valor promedio facturado en servicios públicos domiciliarios), distintas de la regla general de ingresos brutos; marque 'no' si solo se remite a la base gravable general sin excepciones y 'no_aplica' si el texto no regula la base gravable del impuesto.
- `elementos_del_tributo.base_gravable_especial.intermediacion_agencias_de_publicidad_administradoras_y_corredoras_de_bienes_inmuebles_y_corredores_de_seguros`: Marque 'si' cuando el acuerdo municipal establezca una base gravable especial para las agencias de publicidad, administradoras y corredoras de bienes inmuebles y corredores de seguros, determinada por los ingresos brutos ordinarios y extraordinarios entendidos como honorarios, comisiones y demás ingresos propios percibidos para sí; marque 'no' si el texto no contempla dicha regla especial para estas actividades de intermediación.
- `elementos_del_tributo.base_gravable_especial.mercancias_en_consignacion`: Seleccione 'si' únicamente si el acuerdo municipal incluye expresamente las mercancías en consignación como un componente o regla especial para determinar la base gravable del ICA; en caso contrario, seleccione 'no'.
- `elementos_del_tributo.base_gravable_especial.distribuido_de_gas_propano`: Seleccione 'si' si el acuerdo municipal establece una base gravable especial para los distribuidores de gas propano (derivados del petróleo y demás combustibles), típicamente el margen bruto de comercialización; seleccione 'no' si solo regula otras bases especiales sin incluir el gas propano, y 'no_aplica' si el texto no aborda bases gravables especiales.
- `elementos_del_tributo.base_gravable_especial.cooperativas_de_trabajo_asociado`: Seleccione 'si' si el acuerdo municipal establece una base gravable especial para las cooperativas de trabajo asociado, determinándola sobre los ingresos netos una vez descontadas las compensaciones entregadas a los trabajadores asociados cooperados o sobre la parte correspondiente al AIU; en caso contrario, seleccione 'no'.
- `elementos_del_tributo.base_gravable_especial.temporales_y_aseo_y_vigilancia`: Marque 'si' cuando el acuerdo municipal incluya expresamente, dentro de las bases gravables especiales del ICA, a los servicios temporales o a los servicios integrales de aseo y vigilancia (y transporte de valores), señalando que su base gravable es la parte correspondiente al AIU del contrato; en caso contrario, marque 'no'.
- `elementos_del_tributo.base_gravable_especial.ips_eps_arl_y_ars`: Selecciona 'si' cuando el acuerdo municipal establezca expresamente una base gravable especial para las EPS, IPS, ARL o ARS, determinando que su base está constituida por el total de ingresos propios no excluidos o precisando qué recursos del sistema de salud no forman parte de la base gravable; en caso contrario, selecciona 'no'.
- `elementos_del_tributo.base_gravable_especial.industriales`: Marque 'si' cuando el acuerdo municipal establezca reglas especiales para determinar la base gravable del impuesto de industria y comercio aplicables a actividades industriales (o a sujetos con base gravable especial dentro de la actividad industrial); marque 'no' cuando el texto solo contemple bases gravables especiales para otras actividades (comerciales, de servicios, financieras, etc.) sin referirse a industriales, y 'no_aplica' cuando el acuerdo no regule bases gravables especiales.
- `elementos_del_tributo.base_gravable_especial.margen_bruto_de_comercializacion_de_los_combustibles_distribuidor_mayorista`: Marque 'si' cuando el acuerdo municipal establezca que los distribuidores mayoristas de derivados del petróleo y demás combustibles liquidan el ICA tomando como base gravable el margen bruto de comercialización, definido como la diferencia entre el precio de compra al productor o importador y el precio de venta al público o al distribuidor minorista; marque 'no' si el texto no contempla dicha base especial para el distribuidor mayorista y 'no_aplica' si la disposición no regula la base gravable de combustibles.
- `elementos_del_tributo.base_gravable_especial.margen_bruto_de_comercializacion_de_los_combustibles_distribuidor_minorista`: Marque 'si' cuando el acuerdo municipal establezca que los distribuidores minoristas de combustibles liquidan el impuesto de industria y comercio tomando como base gravable el margen bruto de comercialización, entendido como la diferencia entre el precio de compra al distribuidor mayorista o intermediario y el precio de venta al público, descontando sobretasas y demás gravámenes adicionales; en caso contrario, marque 'no' o 'no_aplica' según corresponda.
- `elementos_del_tributo.base_gravable_especial.distribucion_de_ingresos_transporte_terrestre_entre_empresa_y_propietario`: Marque 'si' si el acuerdo municipal establece una regla especial de base gravable que distribuya los ingresos del transporte terrestre entre la empresa y el propietario del vehículo; marque 'no' si el texto no contempla dicha distribución entre empresa y propietario; y 'no_aplica' si el acuerdo no regula el transporte terrestre ni bases gravables especiales.
- `elementos_del_tributo.base_gravable_especial.impuesto_al_consumo`: Seleccione 'si' cuando el acuerdo municipal incluya, dentro de las bases gravables especiales del impuesto de industria y comercio, una regla específica para distribuidores de productos gravados con el impuesto al consumo cedido a los departamentos; en caso contrario, seleccione 'no'.
- `elementos_del_tributo.base_gravable_especial.venta_de_medios_de_pago`: Seleccione 'si' si el acuerdo municipal incluye expresamente la venta de medios de pago como un supuesto de base gravable especial del ICA; seleccione 'no' si el texto no la contempla entre las bases gravables especiales; y 'no_aplica' si el acuerdo no regula bases gravables especiales o no menciona el tema.
- `elementos_del_tributo.base_gravable_especial.patrimonios_autonomos`: Marque 'si' si el acuerdo municipal incluye expresamente a los patrimonios autónomos dentro de las reglas de base gravable especial del ICA; marque 'no' si la sección de bases gravables especiales no los menciona; y 'no_aplica' si el texto no regula bases gravables especiales.
- `elementos_del_tributo.base_gravable_especial.cual`: Marque 'si' solo si el acuerdo municipal menciona expresamente una base gravable especial adicional que no corresponde a ninguna de las de los demás campos del bloque. Cite el texto que lo menciona. Una regla general que solo repite o resume lo ya cubierto por los demás campos no cuenta. Marque 'no' si no hay ninguno.
- `elementos_del_tributo.base_gravable_especial.arrendamientos`: Marque 'si' únicamente si el acuerdo municipal establece expresamente una base gravable especial para los ingresos por arrendamientos; en caso contrario, marque 'no' si la norma no contempla dicha base especial para arrendamientos, y 'no_aplica' si el texto no regula la materia o no permite determinarlo.
- `elementos_del_tributo.base_gravable_especial.cual_2`: Marque 'si' solo si el acuerdo municipal menciona expresamente una segunda base gravable especial adicional, distinta de las de los demás campos del bloque. Cite el texto que lo menciona. Una regla general que solo repite o resume lo ya cubierto por los demás campos no cuenta. Marque 'no' si no hay ninguno.
- `elementos_del_tributo.base_gravable_especial.otra`: Marque 'si' solo si el acuerdo municipal menciona expresamente otros contribuyentes o actividades con regla especial de base gravable que no corresponden a ninguno de los demás campos del bloque. Cite el texto que lo menciona. Una regla general que solo repite o resume lo ya cubierto por los demás campos no cuenta. Marque 'no' si no hay ninguno.
- `elementos_del_tributo.base_gravable_especial.cual_3`: Identifique en el texto del acuerdo municipal si se enuncian sujetos o actividades con base gravable especial (agencias de publicidad, corredores de seguros e inmuebles, distribuidores de combustibles, fondos mutuos de inversión, servicios integrales de aseo, cafetería, vigilancia y transporte de valores, servicios temporales y cooperativas de trabajo asociado, distribuidores de productos gravados con impuesto al consumo y servicios públicos domiciliarios) y determine a cuál de esos sectores o actividades corresponde la regla descrita, registrando su denominación.
- `elementos_del_tributo.base_presunta_minima (presencia)`: Marque 'si' cuando el acuerdo municipal establezca una base presunta mínima o impuesto mínimo a liquidar (por ejemplo, en UVT o en pesos) para los contribuyentes del ICA cuyas bases declaradas sean inferiores a un umbral determinado; en caso contrario, o si no se contempla dicha figura, marque 'no' o 'no_aplica' según corresponda.
- `elementos_del_tributo.base_presunta_minima.valor_expresado_uvt`: Marque 'si' cuando el acuerdo municipal exprese la base presunta mínima del impuesto en unidades de UVT (por ejemplo, 2.0 UVT o 3.0 UVT) o remita a la UVT fijada por la DIAN para determinar dicho valor mínimo; en caso contrario, marque 'no' o 'no_aplica' según corresponda.
- `elementos_del_tributo.base_presunta_minima.cuantas_uvt`: Identifique en el texto del acuerdo municipal el número de UVT que se asigna como base presunta mínima o impuesto mínimo a liquidar, tomando el valor numérico expresado (por ejemplo, 1, 2 o 3 UVT) según el sector o la condición del contribuyente.
- `elementos_del_tributo.base_presunta_minima.equivalente_en_pesos`: Identificar en el texto del acuerdo municipal el número de UVT que corresponde a la base presunta mínima (tarifa mínima del impuesto) y multiplicarlo por el valor de la UVT establecido por la DIAN para la vigencia respectiva, registrando el resultado en pesos como equivalente numérico.
- `elementos_del_tributo.base_presunta_minima.valor_expresado_smmlv`: Marque 'no' si la base presunta mínima o el impuesto mínimo se expresa en UVT (unidades de valor tributario) o en pesos, y marque 'si' únicamente cuando el acuerdo municipal exprese dicho valor en salarios mínimos mensuales legales vigentes (SMMLV). Si el texto no menciona base presunta mínima, use 'no_aplica'.
- `elementos_del_tributo.base_presunta_minima.cuantas_smmlv`: Identifique en el acuerdo municipal el número de salarios mínimos mensuales legales vigentes (SMMLV) que se fija como base presunta mínima para determinar la renta o ingreso gravable del contribuyente; si el texto remite a una tabla, anexo o artículo específico, extraiga allí la cifra exacta en SMMLV.
- `elementos_del_tributo.base_presunta_minima.equivalente_en_pesos_2`: Identifique en el acuerdo municipal el monto o equivalente en pesos de la base presunta mínima (o el valor en UVT que la determina) y registre ese valor numérico; si la norma remite a la UVT vigente de la DIAN o no fija un monto expreso en pesos, registre 0.
- `elementos_del_tributo.base_presunta_minima.otra`: Marque 'si' solo si el acuerdo municipal expresa la base presunta mínima en una unidad distinta de UVT y SMMLV. Cite el texto que lo dice. Marque 'no' si solo usa esas unidades o no hay base presunta.
- `elementos_del_tributo.base_presunta_minima.cual`: Identificar en el acuerdo municipal el monto de base gravable o ingresos que activa la base presunta mínima y la tarifa mínima expresada en UVT que debe pagar el contribuyente; si el texto distingue sector urbano y rural, aplicar el valor en UVT correspondiente al rango en que se ubica el contribuyente según su declaración privada.
- `elementos_del_tributo.evidencia_de_la_disminucion_de_la_base_gravable (presencia)`: Se asigna 'si' cuando el acuerdo municipal exige que toda detracción o disminución de la base gravable del ICA esté sustentada en documentos y soportes contables que el contribuyente debe conservar y exhibir ante la autoridad tributaria, so pena de desconocimiento de dichos valores y sanciones. Se asigna 'no' cuando el texto no impone ni regula dicha exigencia de evidencia, y 'no_aplica' cuando el acuerdo no contempla detracciones o disminuciones de la base gravable.
- `elementos_del_tributo.actividades_ocasionales (presencia)`: Marque 'si' cuando el acuerdo municipal defina, regule o mencione expresamente las actividades ocasionales o transitorias gravadas con ICA (incluyendo su período gravable, causación, declaración y pago); marque 'no' si el texto aborda el ICA pero no contempla ni alude a actividades ocasionales; y 'no_aplica' si el acuerdo no regula la materia del impuesto de industria y comercio.
- `elementos_del_tributo.anticipo (presencia)`: Marque 'si' cuando el acuerdo municipal establezca expresamente un anticipo del impuesto de industria y comercio a cargo del contribuyente, indicando su porcentaje o forma de liquidación y su carácter descontable del impuesto del año o periodo gravable siguiente. Marque 'no' cuando el texto no contemple anticipo alguno y 'no_aplica' cuando la disposición no regule este aspecto.
- `elementos_del_tributo.anticipo.tarifa_porcentual`: Identificar en el texto del acuerdo municipal el porcentaje o tarifa fijada para el anticipo del impuesto de Industria y Comercio (por ejemplo, 'veinte por ciento (20%)', 'cuarenta por ciento (40%)' o 'tres por mil (3 x 1000)') y extraer únicamente la cifra numérica que representa dicho porcentaje o tarifa.
- `elementos_del_tributo.anticipo.sobre_que_base`: Identifique en el texto del acuerdo municipal la base gravable o el monto sobre el cual se calcula el anticipo (por ejemplo, ingresos brutos, ingresos netos, ventas o el impuesto del periodo anterior) y transcriba esa base tal como la define la norma.
- `elementos_del_tributo.anticipo.otra`: Marque 'si' solo si el acuerdo municipal menciona expresamente una modalidad de anticipo adicional que no corresponde a la de los demás campos del bloque. Cite el texto que lo menciona. Una regla general que solo repite o resume lo ya cubierto por los demás campos no cuenta. Una retención o un cobro anticipado que no es un anticipo descontable del impuesto no cuenta. Marque 'no' si no hay ninguno.
- `elementos_del_tributo.anticipo.cual`: Identifique en el texto del acuerdo municipal la modalidad de anticipo adicional o los porcentajes por año del anticipo tal como aparecen (por ejemplo, '30 y 40 %'). Registre 'no_aplica' si no hay anticipo.
- `actividades_no_sujetas.actividades_no_sujetas (presencia)`: Marque 'si' cuando el acuerdo municipal enumere o describa expresamente actividades, ingresos o sujetos que no están gravados con el impuesto de industria y comercio (por ejemplo, producción primaria, exportaciones, establecimientos educativos, entidades sin ánimo de lucro, hospitales, minería con regalías, entre otras); marque 'no' si el texto no contempla ninguna exclusión o prohibición de gravamen, y 'no_aplica' si el acuerdo no regula la materia o no resulta pertinente para el análisis.
- `actividades_no_sujetas.actividades_no_sujetas.produccion_primaria_agricola_ganadera_y_avicola_sin_proceso_industrial`: Marque 'si' cuando el acuerdo municipal establezca expresamente que la producción primaria agrícola, ganadera y avícola no está sujeta al impuesto de industria y comercio, siempre que no incluya fábricas de productos alimenticios ni industrias con proceso de transformación, por elemental que sea. Marque 'no' cuando el texto no contemple esta exclusión o sujete dicha actividad al gravamen, y 'no_aplica' si el acuerdo no regula la materia.
- `actividades_no_sujetas.actividades_no_sujetas.establecimientos_educativos_publicos`: Se marca 'si' cuando el acuerdo municipal establece expresamente que las actividades realizadas por establecimientos educativos públicos (de propiedad de la Nación, el departamento o el municipio) no son sujetas o no están gravadas con el impuesto de industria y comercio; se marca 'no' cuando el texto no contempla dicha exclusión o la condiciona a que no realicen actividades distintas de su objeto, y 'no_aplica' si el acuerdo no regula la materia.
- `actividades_no_sujetas.actividades_no_sujetas.actividades_de_beneficencia`: Marque 'si' cuando el acuerdo municipal incluya expresamente a las entidades de beneficencia entre las actividades no sujetas o no gravadas con el impuesto de industria y comercio; marque 'no' cuando el texto trate de actividades gravadas o no contemple esta exclusión, y 'no_aplica' si el acuerdo no regula la materia de actividades no sujetas.
- `actividades_no_sujetas.actividades_no_sujetas.entidades_culturales`: Se marca 'si' cuando el acuerdo municipal establece expresamente que las entidades culturales (sin ánimo de lucro) no son sujetas del impuesto de industria y comercio por las actividades propias de su objeto; se marca 'no' cuando el texto no las exonera o las sujeta al gravamen; y 'no_aplica' cuando el acuerdo no regula la materia.
- `actividades_no_sujetas.actividades_no_sujetas.entidades_deportivas`: Marque 'si' cuando el acuerdo municipal establezca expresamente que las entidades deportivas (o las actividades realizadas por ellas) están dentro de las actividades no sujetas o prohibidas de gravar con el impuesto de industria y comercio; marque 'no' cuando el texto no las incluya como no sujetas y 'no_aplica' cuando el acuerdo no regule la materia o no mencione entidades deportivas.
- `actividades_no_sujetas.actividades_no_sujetas.sindicatos`: Marque 'si' cuando el acuerdo municipal incluya expresamente a los sindicatos dentro de las actividades no sujetas o no gravadas con el impuesto de industria y comercio; marque 'no' cuando el texto no los contemple como actividad no sujeta y 'no_aplica' si el acuerdo no regula la materia o no menciona actividades no sujetas.
- `actividades_no_sujetas.actividades_no_sujetas.asociaciones_profesionales_sin_lucro`: Marque 'si' cuando el acuerdo municipal exima del impuesto de industria y comercio a las asociaciones de profesionales sin ánimo de lucro, siempre que no realicen actividades industriales, comerciales o de servicios distintas de su objeto; marque 'no' si el texto no contempla dicha exención o la excluye expresamente, y 'no_aplica' si el acuerdo no regula la materia.
- `actividades_no_sujetas.actividades_no_sujetas.asociaciones_gremiales_sin_lucro`: Marque 'si' cuando el acuerdo municipal establezca expresamente que las asociaciones gremiales sin ánimo de lucro no son sujetas del impuesto de industria y comercio por las actividades propias de su objeto social; marque 'no' si el texto no las exonera o no las menciona como actividad no sujeta, y 'no_aplica' si el acuerdo no regula la materia o no contiene disposiciones sobre sujetos pasivos o actividades no gravadas.
- `actividades_no_sujetas.actividades_no_sujetas.partidos_politicos`: Marque 'si' cuando el acuerdo municipal incluya expresamente a los partidos y movimientos políticos dentro de las actividades no sujetas o prohibidas de gravar con el impuesto de industria y comercio; marque 'no' cuando el texto no los mencione como actividad no sujeta y 'no_aplica' cuando el acuerdo no regule la materia de actividades no sujetas.
- `actividades_no_sujetas.actividades_no_sujetas.hospitales_vinculados_al_sistema_de_salud`: Marque 'si' cuando el acuerdo municipal establezca expresamente que los servicios prestados por hospitales adscritos o vinculados al Sistema Nacional de Salud no son sujetos del impuesto de industria y comercio; marque 'no' si el texto no contempla dicha exclusión o la limita a otros sujetos, y 'no_aplica' si el acuerdo no regula actividades no sujetas.
- `actividades_no_sujetas.actividades_no_sujetas.primera_etapa_de_transformacion_de_predios_rurales_cuando_se_trate_de_actividades_agropecuarias`: Marque 'si' cuando el acuerdo municipal establezca expresamente que la primera etapa de transformación realizada en predios rurales, tratándose de actividades de producción agropecuaria, no está sujeta al impuesto de industria y comercio; marque 'no' si no la excluye y 'no_aplica' si el texto no regula la materia.
- `actividades_no_sujetas.actividades_no_sujetas.la_explotacion_de_canteras_y_minas_diferentes_a_las_de_sal_esmeraldas_y_metales_preciosos`: Marque 'si' cuando el acuerdo municipal establezca que la explotación de canteras y minas diferentes a las de sal, esmeraldas y metales preciosos no está sujeta al impuesto de industria y comercio (por ejemplo, cuando las regalías o participaciones para el municipio sean iguales o superiores al impuesto); marque 'no' si el texto no contempla dicha exclusión o la condiciona de otra forma, y 'no_aplica' si el acuerdo no regula la materia.
- `actividades_no_sujetas.actividades_no_sujetas.exportaciones`: Marque 'si' cuando el acuerdo municipal incluya expresamente la exportación de bienes y servicios (o la producción nacional de artículos destinados a la exportación) dentro del listado de actividades no sujetas o prohibidas para gravar con ICA; marque 'no' cuando el texto no contemple dicha exclusión entre las actividades no sujetas.
- `actividades_no_sujetas.actividades_no_sujetas.mercancia_en_transito_ley_26_de_1904`: Marque 'si' cuando el acuerdo municipal establezca como actividad no sujeta al impuesto de industria y comercio el tránsito o cruce de mercancías por la jurisdicción, en aplicación de las prohibiciones de la Ley 26 de 1904; marque 'no' si el texto no contempla dicha exclusión y 'no_aplica' si el bloque no regula actividades no sujetas.
- `actividades_no_sujetas.actividades_no_sujetas.propiedad_horizontal_ley_675_de_2001_y_decreto_1060_de_2019`: Marque 'si' cuando el acuerdo municipal establezca expresamente que las actividades de las propiedades horizontales (Ley 675 de 2001 y Decreto 1060 de 2019), en sus bienes o áreas comunes o las de uso residencial propias de su objeto social, no son sujetas o no se gravan con ICA; marque 'no' si el texto no contempla dicha exclusión o la limita a otros sujetos, y 'no_aplica' si el acuerdo no regula la materia.
- `actividades_no_sujetas.actividades_no_sujetas.ips_y_eps_por_los_ingresos_del_pos`: Determine si el acuerdo municipal establece expresamente que los ingresos de las IPS y EPS por concepto del POS (Plan Obligatorio de Salud) no están sujetos al impuesto de industria y comercio; si el texto los excluye o prohíbe gravarlos, marque 'si', si no los menciona o los considera gravados, marque 'no', y si el acuerdo no regula la materia, marque 'no_aplica'.
- `actividades_no_sujetas.actividades_no_sujetas.juegos_de_suerte_y_azar_ley_643_de_2001_art_49`: Marque 'si' cuando el acuerdo municipal establezca expresamente que los juegos de suerte y azar (incluidos los juegos localizados como bingos, video bingos, esferódromos y máquinas tragamonedas) NO están sujetos al impuesto de industria y comercio, es decir, que los excluye como actividad no sujeta, igual que los demás campos del bloque. Marque 'no' cuando no los mencione entre las actividades no sujetas o cuando los grave, y 'no_aplica' si el texto no regula la materia.
- `actividades_no_sujetas.actividades_no_sujetas.otra`: Marque 'si' solo si el acuerdo municipal menciona expresamente otra actividad no sujeta que no corresponde a ninguna de las de los demás campos del bloque, o una cláusula que remita a ellas. Cite el texto que lo menciona. Una regla general que solo repite o resume lo ya cubierto por los demás campos no cuenta. Marque 'no' si no hay ninguno.
- `actividades_no_sujetas.actividades_no_sujetas.cual`: Identifique en el texto del acuerdo municipal el listado o enunciado de las actividades, hechos o sujetos que la norma excluye expresamente del gravamen del impuesto de industria y comercio, y transcriba o describa la actividad no sujeta específica que corresponda al caso consultado, tal como aparece enunciada en el acuerdo.
- `actividades_no_sujetas.contribuyentes_que_realicen_actividades_no_sujetas_estan_obligados_a (presencia)`: Marque 'si' cuando el acuerdo municipal diga expresamente si quienes realizan actividades no sujetas están o no obligados a registrarse en el ICA o a presentar declaración; marque 'no' si el texto no regula esa obligación.
- `actividades_no_sujetas.contribuyentes_que_realicen_actividades_no_sujetas_estan_obligados_a.registrarse_en_ica`: Marque 'si' cuando el acuerdo municipal establezca que quienes realizan actividades no sujetas están obligados a registrarse en el ICA; marque 'no' cuando diga expresamente que no están obligados a registrarse.
- `actividades_no_sujetas.contribuyentes_que_realicen_actividades_no_sujetas_estan_obligados_a.declarar_ica`: Marque 'si' cuando el acuerdo municipal establezca que quienes realizan actividades no sujetas están obligados a presentar declaración del ICA; marque 'no' cuando diga expresamente que no están obligados a declarar.
- `tarifas.tarifas_actividades_economicas (presencia)`: Marque 'si' cuando el acuerdo municipal contenga de forma expresa las tarifas del impuesto de industria y comercio aplicables a las actividades económicas (industriales, comerciales, de servicios, financieras o informales), ya sea mediante listados de códigos de actividad con sus respectivas tarifas por mil o mediante la descripción de los sectores y sus rangos tarifarios; en caso contrario, marque 'no' o 'no_aplica' según corresponda.
- `tarifas.tarifas_actividades_economicas.agricultura_ganaderia_caza_silvicultura_y_pesca_minimo`: Identificar en el acuerdo municipal la tarifa mínima (en por mil) aplicable a las actividades económicas de agricultura, ganadería, caza, silvicultura y pesca dentro del sector industrial o primario, y registrar ese valor numérico como el mínimo de la tarifa.
- `tarifas.tarifas_actividades_economicas.agricultura_ganaderia_caza_silvicultura_y_pesca_maximo`: Identificar la tarifa máxima aplicable a las actividades de agricultura, ganadería, caza, silvicultura y pesca dentro de la tabla de tarifas del acuerdo municipal, tomando el valor numérico expresado por mil (x1.000) que corresponda a dicha categoría o, en su defecto, el límite superior de la tarifa general para el sector industrial (siete por mil).
- `tarifas.tarifas_actividades_economicas.explotacion_de_minas_y_canteras_minimo`: Identificar la tarifa mínima aplicable a la actividad de explotación de minas y canteras dentro del bloque de tarifas de industria y comercio, tomando el valor numérico expresado en por mil (x1.000) que el acuerdo municipal asigne a dicha actividad extractiva.
- `tarifas.tarifas_actividades_economicas.explotacion_de_minas_y_canteras_maximo`: Identificar la tarifa máxima aplicable a la actividad de explotación de minas y canteras dentro del sector industrial o extractivo, tomando el valor numérico expresado por mil (x1.000) que la norma municipal asigne a dicha actividad o, en su defecto, el límite superior de la tabla de tarifas del sector correspondiente.
- `tarifas.tarifas_actividades_economicas.industrias_manufactureras_minimo`: Identificar la tarifa mínima aplicable a las industrias manufactureras dentro del rango establecido para el sector industrial (entre 2 y 7 por mil), tomando como referencia la tarifa más baja asignada a las actividades industriales listadas, como imprentas y editoriales (4x1.000) o fabricación de veladoras y parafinas (3x1.000).
- `tarifas.tarifas_actividades_economicas.industrias_manufactureras_maximo`: Identificar la tarifa máxima aplicable a las actividades del sector industrial (industrias manufactureras), tomando el límite superior del rango establecido para dicho sector (por ejemplo, entre 2 y 7 por mil) o la tarifa más alta asignada a las actividades industriales específicas dentro de la tabla de tarifas del acuerdo municipal.
- `tarifas.tarifas_actividades_economicas.suministro_de_electricidad_gas_vapor_y_aire_acondicionado_minimo`: Identificar en el acuerdo municipal la tarifa mínima (en por mil) aplicable a las actividades de suministro de electricidad, gas, vapor y aire acondicionado dentro del sector industrial o de servicios, tomando el valor numérico más bajo que la norma asigne a dicha actividad.
- `tarifas.tarifas_actividades_economicas.suministro_de_electricidad_gas_vapor_y_aire_acondicionado_maximo`: Identificar en el acuerdo municipal la tarifa máxima (en por mil) aplicable a las actividades de suministro de electricidad, gas, vapor y aire acondicionado dentro del sector industrial o de servicios, y registrar ese valor numérico como el máximo permitido para dicha actividad.
- `tarifas.tarifas_actividades_economicas.distribucion_de_agua_evacuacion_y_tratamiento_de_aguas_residuales_gestion_de_desechos_y_actividades_minimo`: Identificar en el acuerdo municipal la tarifa mínima (en por mil) aplicable a las actividades de distribución de agua, evacuación y tratamiento de aguas residuales, gestión de desechos y actividades conexas, tomando el valor numérico que la norma fije como límite inferior para dicho código de actividad.
- `tarifas.tarifas_actividades_economicas.distribucion_de_agua_evacuacion_y_tratamiento_de_aguas_residuales_gestion_de_desechos_y_actividades_maximo`: Identificar la tarifa máxima aplicable a las actividades de distribución de agua, evacuación y tratamiento de aguas residuales, gestión de desechos y actividades conexas dentro del sector de servicios, tomando el valor más alto del rango tarifario (entre 2 y 10 por mil) que el acuerdo municipal asigne a dichas actividades.
- `tarifas.tarifas_actividades_economicas.construccion_minimo`: Identificar la tarifa mínima aplicable a las actividades de construcción según la clasificación del acuerdo municipal, tomando el menor valor expresado por mil (x1.000) entre las tarifas asignadas a construcción, oficinas de constructores y contratistas, o actividades industriales conexas.
- `tarifas.tarifas_actividades_economicas.construccion_maximo`: Identificar la tarifa máxima aplicable a las actividades de construcción (incluidas las oficinas de constructores y contratistas de la construcción) dentro del bloque de tarifas de industria y comercio, tomando el mayor valor expresado por mil que el acuerdo municipal asigne a dicha actividad.
- `tarifas.tarifas_actividades_economicas.comercio_al_por_mayor_y_al_por_menor_reparacion_de_vehiculos_automotores_y_motocicletas_minimo`: Identificar la tarifa mínima aplicable a las actividades de comercio al por mayor y al por menor y reparación de vehículos automotores y motocicletas, tomando el menor valor expresado por mil (x1.000) que el acuerdo municipal asigne a dichas actividades comerciales dentro del rango legal (2 a 10 por mil).
- `tarifas.tarifas_actividades_economicas.comercio_al_por_mayor_y_al_por_menor_reparacion_de_vehiculos_automotores_y_motocicletas_maximo`: Identificar la tarifa máxima aplicable a las actividades de comercio al por mayor y al por menor y reparación de vehículos automotores y motocicletas dentro del sector comercial, tomando el valor más alto expresado por mil (x1.000) entre las clasificaciones tarifarias de dicho sector, excluyendo las tarifas de otros sectores (industrial, servicios o financiero).
- `tarifas.tarifas_actividades_economicas.transporte_y_almacenamiento_minimo`: Se debe identificar la tarifa mínima aplicable a las actividades de transporte y almacenamiento dentro del sector servicios, tomando el menor valor expresado en por mil (x1.000) que el acuerdo municipal asigne a dichas actividades, como en el caso de servicios relacionados con el transporte de pasajeros y carga.
- `tarifas.tarifas_actividades_economicas.transporte_y_almacenamiento_maximo`: Identificar la tarifa máxima aplicable a las actividades de transporte y almacenamiento dentro del sector servicios, tomando el valor más alto expresado por mil (x1.000) que el acuerdo municipal asigne a los servicios relacionados con el transporte de pasajeros y carga u otras actividades de transporte y almacenamiento.
- `tarifas.tarifas_actividades_economicas.alojamiento_y_servicios_de_comida_minimo`: Identificar la tarifa mínima aplicable a las actividades de alojamiento y servicios de comida (hoteles, hospedajes, restaurantes, cafeterías y similares) dentro del rango del sector servicios, tomando el límite inferior entre dos y diez por mil (2-10x1.000) según la clasificación de la actividad en el acuerdo municipal.
- `tarifas.tarifas_actividades_economicas.alojamiento_y_servicios_de_comida_maximo`: Se debe identificar la tarifa máxima aplicable a las actividades de alojamiento y servicios de comida (hoteles, hospedajes, restaurantes, cafeterías, bares y similares) dentro del sector servicios, tomando el mayor valor expresado por mil que el acuerdo municipal asigne a dichas actividades, el cual no puede exceder el límite legal de diez por mil (10x1.000).
- `tarifas.tarifas_actividades_economicas.informacion_y_comunicaciones_minimo`: Identificar la tarifa mínima aplicable a las actividades económicas del sector de información y comunicaciones (servicios), expresada como factor por mil (x1.000), tomando el valor numérico más bajo que el acuerdo municipal asigne a dichas actividades dentro del rango tarifario de servicios.
- `tarifas.tarifas_actividades_economicas.informacion_y_comunicaciones_maximo`: Identificar la tarifa máxima aplicable a las actividades económicas del sector de información y comunicaciones dentro de la tabla de tarifas del acuerdo municipal, tomando el valor numérico expresado por mil (x1.000) que corresponda a la actividad de mayor tarifa de ese sector.
- `tarifas.tarifas_actividades_economicas.actividades_financieras_y_de_seguros_minimo`: Identificar la tarifa mínima aplicable a las actividades financieras y de seguros dentro del rango establecido para el sector financiero y asegurador (por ejemplo, cinco por mil), tomando como referencia el límite inferior de las tarifas señaladas para dicho sector en el acuerdo municipal.
- `tarifas.tarifas_actividades_economicas.actividades_financieras_y_de_seguros_maximo`: Identificar la tarifa máxima aplicable a las actividades financieras y de seguros dentro del sistema financiero y asegurador, tomando el mayor valor expresado por mil (x1.000) que el acuerdo municipal asigne a dicho sector.
- `tarifas.tarifas_actividades_economicas.actividades_inmobiliarias_minimo`: Identificar la tarifa mínima aplicable a las actividades inmobiliarias (compraventa y administración de bienes inmuebles) dentro del sector servicios, tomando el menor valor expresado en por mil (x1.000) que el acuerdo municipal asigne a dicha actividad.
- `tarifas.tarifas_actividades_economicas.actividades_inmobiliarias_maximo`: Identificar la tarifa máxima aplicable a las actividades inmobiliarias (compraventa y administración de bienes inmuebles) dentro del sector servicios, tomando el mayor valor expresado por mil en la escala tarifaria del acuerdo municipal.
- `tarifas.tarifas_actividades_economicas.actividades_profesionales_cientificas_y_tecnicas_minimo`: Identificar la tarifa mínima aplicable a las actividades profesionales, científicas y técnicas dentro del sector servicios, tomando el menor valor expresado por mil (x1.000) entre las tarifas asignadas a consultoría profesional, interventorías, oficinas de profesionales y afines; si el acuerdo no discrimina esta categoría, se toma el límite inferior del rango tarifario del sector servicios (2x1.000).
- `tarifas.tarifas_actividades_economicas.actividades_profesionales_cientificas_y_tecnicas_maximo`: Identificar la tarifa máxima aplicable a las actividades profesionales, científicas y técnicas dentro del sector servicios, tomando el mayor valor expresado por mil (x1.000) entre las tarifas asignadas a consultoría profesional, interventorías, oficinas de profesionales y demás servicios conexos, y registrarla como número decimal (por ejemplo, 10 para diez por mil).
- `tarifas.tarifas_actividades_economicas.actividades_de_servicios_administrativos_y_de_apoyo_minimo`: Identificar la tarifa mínima aplicable a las actividades de servicios administrativos y de apoyo dentro del rango establecido para el sector servicios (entre 2 y 10 por mil), tomando el límite inferior de dicho rango cuando la actividad no tenga una tarifa específica asignada.
- `tarifas.tarifas_actividades_economicas.actividades_de_servicios_administrativos_y_de_apoyo_maximo`: Identificar en el acuerdo municipal la tarifa máxima aplicable a las actividades de servicios administrativos y de apoyo dentro del sector servicios, tomando el porcentaje por mil más alto que la norma asigne a dichas actividades o, en su defecto, la tarifa máxima general del sector servicios (10x1.000).
- `tarifas.tarifas_actividades_economicas.administracion_publica_y_defensa_planes_de_seguridad_social_de_afiliacion_obligatoria_minimo`: Identificar la tarifa mínima aplicable a las actividades de administración pública y defensa; planes de seguridad social de afiliación obligatoria dentro de la tabla de tarifas del impuesto de industria y comercio, tomando el valor porcentual o por mil más bajo asignado a dicha actividad en el acuerdo municipal.
- `tarifas.tarifas_actividades_economicas.administracion_publica_y_defensa_planes_de_seguridad_social_de_afiliacion_obligatoria_maximo`: Identificar en el acuerdo municipal la tarifa máxima (por mil) aplicable a las actividades de administración pública y defensa; planes de seguridad social de afiliación obligatoria dentro de la tabla de tarifas del impuesto de industria y comercio, y registrar dicho valor numérico como máximo para esa categoría.
- `tarifas.tarifas_actividades_economicas.educacion_minimo`: Identificar la tarifa mínima aplicable a las actividades económicas del sector educación (educación privada, formal y no formal) dentro del bloque de tarifas de industria y comercio, tomando el valor numérico expresado por mil (x1.000) que corresponda a dicha actividad según el acuerdo municipal.
- `tarifas.tarifas_actividades_economicas.educacion_maximo`: Identificar la tarifa máxima aplicable a las actividades económicas del sector servicios, tomando el límite superior del rango tarifario (hasta 10x1.000) o la tarifa específica más alta asignada a dichas actividades, como la de servicios de educación privada formal y no formal (10x1.000).
- `tarifas.tarifas_actividades_economicas.actividades_de_atencion_de_la_salud_humana_y_de_asistencia_social_minimo`: Identificar la tarifa mínima aplicable a las actividades de atención de la salud humana y de asistencia social dentro del sector servicios, tomando el menor valor expresado en por mil (x1.000) que el acuerdo municipal asigne a dichas actividades, como clínicas, consultorios o establecimientos para la salud.
- `tarifas.tarifas_actividades_economicas.actividades_de_atencion_de_la_salud_humana_y_de_asistencia_social_maximo`: Identificar la tarifa máxima aplicable a las actividades de atención de la salud humana y de asistencia social dentro del sector servicios, tomando el mayor valor por mil (x1.000) que el acuerdo municipal asigne expresamente a clínicas, consultorios, establecimientos para la salud y actividades afines de asistencia social.
- `tarifas.tarifas_actividades_economicas.actividades_artisticas_de_entretenimiento_y_recreacion_minimo`: Identificar la tarifa mínima aplicable a las actividades artísticas, de entretenimiento y recreación dentro del sector de servicios, tomando el límite inferior del rango tarifario (2x1.000) o la tarifa específica asignada a dicha actividad en el acuerdo municipal.
- `tarifas.tarifas_actividades_economicas.actividades_artisticas_de_entretenimiento_y_recreacion_maximo`: Identificar la tarifa máxima aplicable a las actividades artísticas, de entretenimiento y recreación dentro del sector de servicios, tomando el mayor valor expresado por mil (x1.000) que el acuerdo municipal asigne a dichas actividades o, en su defecto, el límite superior del rango tarifario general para el sector servicios.
- `tarifas.tarifas_actividades_economicas.otras_actividades_de_servicios_minimo`: Identifique la tarifa mínima aplicable a las actividades de servicios no clasificadas expresamente, tomando el límite inferior del rango tarifario del sector servicios (2x1.000) o, si el acuerdo asigna una tarifa específica a 'otros servicios no clasificados', el valor numérico de esa tarifa expresado por mil.
- `tarifas.tarifas_actividades_economicas.otras_actividades_de_servicios_maximo`: Identificar la tarifa máxima aplicable a las actividades de servicios, tomando el límite superior del rango establecido para el sector servicios (entre 2 y 10 por mil) y, en particular, la tarifa asignada a 'Otros servicios no clasificados' cuando corresponda a la categoría de otras actividades de servicios.
- `tarifas.tarifas_de_ica_e_commerce (presencia)`: Marque 'si' cuando el acuerdo municipal mencione o regule explícitamente tarifas de ICA aplicables a actividades de comercio electrónico o economía digital; 'no' si el texto no contempla dichas tarifas, y 'no_aplica' si el acuerdo no aborda la materia de ICA.
- `tarifas.tarifas_de_ica_e_commerce.servicio_de_procesamiento`: Tarifa del ICA en por mil que el acuerdo municipal fije expresamente para la actividad de comercio electrónico 'servicio de procesamiento'; deje vacío si el acuerdo no establece una tarifa para ella.
- `tarifas.tarifas_de_ica_e_commerce.almacenamiento_masivo_de_datos`: Tarifa del ICA en por mil que el acuerdo municipal fije expresamente para la actividad de comercio electrónico 'almacenamiento masivo de datos'; deje vacío si el acuerdo no establece una tarifa para ella.
- `tarifas.tarifas_de_ica_e_commerce.comercio_de_datos`: Tarifa del ICA en por mil que el acuerdo municipal fije expresamente para la actividad de comercio electrónico 'comercio de datos'; deje vacío si el acuerdo no establece una tarifa para ella.
- `tarifas.tarifas_de_ica_e_commerce.plataformas_digitales_de_economia_colaborativa`: Tarifa del ICA en por mil que el acuerdo municipal fije expresamente para la actividad de comercio electrónico 'plataformas digitales de economía colaborativa'; deje vacío si el acuerdo no establece una tarifa para ella.
- `tarifas.tarifas_de_ica_e_commerce.descarga_o_consumo_de_contenidos_digitales`: Tarifa del ICA en por mil que el acuerdo municipal fije expresamente para la actividad de comercio electrónico 'descarga o consumo de contenidos digitales'; deje vacío si el acuerdo no establece una tarifa para ella.
- `tarifas.tarifas_de_ica_e_commerce.servicios_de_mensajeria_de_uso_de_plataformas`: Tarifa del ICA en por mil que el acuerdo municipal fije expresamente para la actividad de comercio electrónico 'servicios de mensajería  de uso de plataformas'; deje vacío si el acuerdo no establece una tarifa para ella.
- `tarifas.tarifas_de_ica_e_commerce.venta_de_bienes_y_servicios_a_traves_de_plataformas_de_e_commerce`: Tarifa del ICA en por mil que el acuerdo municipal fije expresamente para la actividad de comercio electrónico 'venta de bienes y servicios  a través de plataformas de e-commerce'; deje vacío si el acuerdo no establece una tarifa para ella.
- `tarifas.tarifas_de_ica_e_commerce.publicidad_online`: Tarifa del ICA en por mil que el acuerdo municipal fije expresamente para la actividad de comercio electrónico 'publicidad online.'; deje vacío si el acuerdo no establece una tarifa para ella.
- `tarifas.tarifas_de_ica_e_commerce.servicios_de_transmision_libre`: Tarifa del ICA en por mil que el acuerdo municipal fije expresamente para la actividad de comercio electrónico 'servicios de transmisión libre'; deje vacío si el acuerdo no establece una tarifa para ella.
- `tarifas.tarifas_de_ica_e_commerce.las_suscripciones_digitales_a_medios_audiovisuales`: Tarifa del ICA en por mil que el acuerdo municipal fije expresamente para la actividad de comercio electrónico 'las suscripciones digitales a medios audiovisuales'; deje vacío si el acuerdo no establece una tarifa para ella.
- `tarifas.tarifas_de_ica_e_commerce.no_precisa_los_hechos_sujetos_a_ica`: Tarifa en por mil que el acuerdo municipal fije para las actividades de comercio electrónico cuando no precisa los hechos sujetos al ICA; deje vacío si no se establece una tarifa para ese caso.
