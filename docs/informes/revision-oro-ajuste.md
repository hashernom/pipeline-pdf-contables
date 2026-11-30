# Revisión del oro, grupo de ajuste

Adjudicación ciega y simétrica de los valores del oro del grupo de ajuste (30 documentos), con los criterios de `criterios-oro.md` (congelado antes de adjudicar) y las aclaraciones de `criterios-oro-aclaraciones.md`. El revisor decidió cada valor solo con el texto del acuerdo, sin ver la respuesta ni la cita del modelo.

## Lista de revisión

- Valores evaluables del acierto principal (referencias `confiable`, sin texto libre, mismas exclusiones): 2179.
- Desacuerdos entre el modelo (corrida `ajuste_completa`) y el oro original: 414.
- Muestra de acuerdos de igual tamaño, tomada de los mismos campos (si un campo no tenía acuerdos, del mismo bloque y luego de la misma hoja), sin repetir: 414.
- Semilla de la muestra y del barajado: 20261130. Código: `motor/src/motor/revision_oro.py`.
- Total revisado: 828 valores, mezclados. El detalle de cada uno está en `motor/catalogo/oro_revision_ajuste.csv`.

## Resultado

| Tipo de ítem | Revisados | Corregidos | Sin cambio | En duda |
|---|---|---|---|---|
| desacuerdo | 414 | 170 | 82 | 162 |
| acuerdo | 414 | 15 | 269 | 130 |

El número de correcciones sobre acuerdos muestra que la revisión no fue unilateral: algunos valores en que el modelo coincidía con el oro resultaron errores del oro y la corrección los vuelve discrepantes.

## Correcciones por regla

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

## Límites

- Las tarifas por clases de actividad no se corrigieron salvo la tabla CIIU de Medellín (regla R10 y R12): su mapeo a secciones no es unívoco.
- Las tarifas de e-commerce no se corrigieron; el evaluador las compara por presencia (R09).
- Los ítems en duda quedan con el valor original y la nota de por qué.
- Solo se corrigieron valores revisados (desacuerdos y muestra de acuerdos); el resto del oro del grupo de ajuste no se tocó.
- El grupo de prueba no se revisó ni se usó para decidir nada; el overlay solo tiene documentos de ajuste.
