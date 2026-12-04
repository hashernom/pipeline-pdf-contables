# Regla `verde-congelado-v4` (Hito 2, pasos 2 y 4): calibración y medición

Fecha: 2026-12-04. Estado: **vigente** (reemplaza a la v3).

## Qué cambia

Dos reglas deterministas en `motor/src/motor/verde_verificado.py`, diseño en
`docs/superpowers/specs/2026-12-03-pasos-2-y-4-design.md`:

- **Paso 2, `CITA_FOLIO_VECINO`:** una cita que el modelo anotó en el folio corrido en uno se
  acepta si está literal en el folio anotado ±1, no sale de unir dos folios y aparece en un solo
  folio del documento. Después siguen todas las comprobaciones del verde.
- **Paso 4, `TRAMITE_EN_AUSENCIA`:** un `no` deja de ser dudoso cuando la palabra del campo solo
  aparece en artículos de trámite (notificaciones, sanciones, cobro, plazos, retención…). Una
  aparición en un artículo que regula un elemento del ICA sigue contando.

## Calibración en `ajuste` (uno por uno)

`scripts/calibrar_v4.py --grupo ajuste`: 60 verdes nuevos (1.256 → 1.316 de 5.040 filas), 0
verdes perdidos.

| Paso | Coinciden con el oro | Distinto del oro | Sin oro comparable |
|---|---|---|---|
| 4 | 27 | 0 | 13 |
| 2 | 3 | 1 | 16 |

- El distinto (`f96c9071`, El Roble, cooperativas de trabajo asociado) era **error del oro**:
  revisión ciega, corregido en `oro_correcciones.csv` (R01, folio 28).
- Los 29 sin oro: revisión ciega (el revisor decidía el valor sin ver el del modelo). 29/29
  coinciden con el modelo. Caso más fino: Zipacón, `condiciones_de_periodicidad…` = `no`
  (art. 48: liquidación y declaración anuales; «bimestral» solo en retención y en una
  presunción de ingresos mínimos, R17).

En la misma sesión, la revisión ciega del oro corrigió 32 celdas: 30 tarifas de El Peñón (el
oro copió el art. 107 de informales; la tabla es el art. 108), Gámbita
`realizacion_indirecta` (`si` → `no`) y El Roble. Quedan sin corregir 4 tarifas de El Peñón
(agricultura y minas, sin filas en la tabla) y su bloque de comercio electrónico: ninguna regla
fija el valor.

## Medición en el holdout `nuevos2`

- 33 documentos nuevos (no 40: son todos los que quedan tras excluir el oro, la partición y los
  documentos y municipios de holdouts anteriores). Extraídos con Go, 3,91 USD de referencia.
- Base congelada v3: `valores_nuevos2_completa_v3.csv` (1.146 verdes). Con la v4: 1.175 verdes
  (+29). Lista ciega: `motor/catalogo/revision_nuevos2_delta.csv`; revisores A y B (Sonnet,
  independientes): `decisiones_nuevos2_A_1.csv`, `decisiones_nuevos2_B_1.csv`.

| | Resultado |
|---|---|
| Verdes nuevos correctos | **29/29** (Wilson 95 %: 88,3–100 %) |
| Acuerdo entre revisores | 29/29, sin dudas, sin adjudicación |
| Estrato `concepto_en_documento` (paso 4) | 26/26 (≥ 87,1 %) |
| Estrato `cita_no_verificada` (paso 2) | 3/3 (≥ 43,9 %) |

Decisión: **cero verdes errados → la v4 queda vigente.**

## Límites

- La muestra del paso 2 en el holdout es chica (3): la cota inferior es baja. En `ajuste` el
  paso 2 dio 20 verdes, todos correctos.
- El aumento de cobertura es modesto (+2,5 % de los verdes en el holdout). El paso 3 (tarifas
  CIIU) sigue apagado y el paso 5 (OCR, tablas en imagen) está pendiente.
- `prueba` no se tocó.
