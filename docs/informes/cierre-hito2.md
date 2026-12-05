# Cierre del Hito 2 (más verde sin errores en verde)

Fecha: 2026-12-04. Regla vigente al cierre: **`verde-congelado-v7`** (v6 más un concepto de
ausencia más estricto, ver abajo).

## Medición de cierre en `prueba` (regla v6)

`prueba` ya no era un grupo virgen: se midió una vez con la v1 y sus casos sirvieron para la v2
(`verde-verificado.md`, Hito 2a). Las reglas v4 a v6 se diseñaron solo con `ajuste` y nunca se
miraron en `prueba`, así que se midió su delta: lo que pasa a verde de la v3 a la v6.

- Base congelada: `valores_prueba_completa_v3.csv`, recalculada con el código de la etiqueta
  `verde-congelado-v3` (4.024 verdes, idéntica al archivo previo). Con la v6: 4.506 verdes
  (+487, 5 perdidos), 104 documentos, sin llamar a la API.
- Contra el oro corregido, los 487 verdes nuevos: 287 coinciden, 197 sin oro comparable, 3
  distintos (Prado, `6689924e`, error del oro: ver abajo).
- Revisión ciega: `motor/catalogo/revision_prueba_delta.csv`, 185 ítems (60 por estrato, 66
  documentos). Revisores A y B (Sonnet, independientes, tres lotes cada uno):
  `decisiones_v6_prueba_{A,B}_{1,2,3}.csv`. Adjudicación: `adjudicacion_v6_prueba.csv`.

| | Resultado |
|---|---|
| Confirmados por los dos revisores | 176/176 |
| Adjudicados por el agente | 9 (8 desacuerdos duda/valor, 1 duda de los dos) |
| Verdes nuevos correctos | **184/185 (99,5 %)**, Wilson 95 %: 97,0–99,9 % |
| `articulo_de_otro_elemento` (v5, v6) | 60/60 |
| `cita_no_verificada` (v4, paso 2) | 60/60 |
| `concepto_en_documento` (v4, paso 4) | 59/60 |
| Las dos causas juntas | 5/5 |

Adjudicaciones (el usuario delegó las dudas de dominio en el agente, que decide con la opción
conservadora): R20 en Ayapel (D085, D121); el texto literal del criterio en D108, D157 y D184; la
generación de energía sometida al art. 7 de la Ley 56 (D005, D047) y las actividades culturales
no sujetas (D015) se aceptaron como `si`. **D006 (Espinal, condiciones de periodicidad) se contó
como error:** el art. 64-1 permite una declaración bimestral voluntaria además del período
anual, y con R17 («salvo que el texto fije además períodos menores») hay dos lecturas.

## La v7: corrección del único error

Causa: la búsqueda de ausencia de `condiciones_de_periodicidad_si_son_mas_de_un_periodo` buscaba
«más de un período», «varios períodos» y «fracción», pero no «bimestral». En Espinal la palabra
«fracción» solo aparecía en artículos de trámite (sanciones), y el paso 4 dejó el `no` en verde.

Cambio: `CONCEPTOS_AUSENCIA` agrega bimestral, trimestral, cuatrimestral y semestral a ese
campo. Una forma más en la búsqueda de ausencia solo puede volver amarillo un `no`; nunca crea
un verde. Prueba nueva: `test_no_de_periodicidad_con_declaracion_bimestral_es_amarillo`.

Efecto (recálculo sin API): 0 verdes ganados en los cuatro grupos; perdidos, todos de ese campo:
`ajuste` 4, `nuevos` 2, `nuevos2` 0, `prueba` 3 (entre ellos D006).

## Oro

Prado (`6689924e`): `con_establecimiento`, `de_forma_permanente` y `sin_establecimiento` pasan de
`no` a `si` (R01, folio 21, art. 38: «que se cumplan en forma permanente, u ocasional, en
inmuebles determinados, con establecimientos de comercio o sin ellos»). Los dos revisores ciegos
coincidieron (X001–X003, `revision_prueba_prado.csv`). La celda `de_forma_ocasional` ya estaba
corregida con la misma frase.

## Cobertura verde a lo largo del Hito 2

| Grupo | Inicio | v4 | v5 | v6 | **v7** |
|---|---|---|---|---|---|
| `ajuste` (calibración) | 24,9 % (v3) | 26,1 % | 27,6 % | 29,1 % | **29,0 %** |
| `nuevos` | — | 21,6 % | 22,8 % | 23,5 % | **23,5 %** |
| `nuevos2` | 20,7 % (v3) | 21,2 % | 21,6 % | 22,2 % | **22,2 %** |
| `prueba` | 23,0 % (v3) | — | — | 25,8 % | **25,8 %** |

Mediciones de verdes nuevos con dos revisores ciegos: v4 29/29, v5 106/106, v6 84/84 (holdouts) y
v6 184/185 en `prueba` (el error se corrige en la v7).

## Lo que no dio más verde (estudiado y descartado)

- Segunda pregunta a los bloques no encontrados: casi todo lo que el modelo no encontró
  tampoco está en el acuerdo (`no-dudosos-estudio.md`).
- Los «no» dudosos restantes: 48 de 509 errados, sin señal determinista (`no-dudosos-estudio.md`).
- Tarifas: solo 6 de 30 documentos de `ajuste` tienen una tabla CIIU legible; techo de unas 30 a
  60 tarifas verdes (`tarifas-ciiu-calibracion.md`).
- OCR y tablas en imagen: fuera del alcance de este equipo.

## Límites

- Las cotas de los estratos son de 91–94 % con muestras de 60; la cota global es 97 %.
- Quedan sin experto: temporales y aseo y vigilancia (AIU), tarifa 0, y las adjudicaciones de
  esta medición (enmienda 2 y las de arriba).
- No quedan documentos digitales sin usar para un holdout nuevo.
