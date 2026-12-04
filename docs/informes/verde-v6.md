# Regla `verde-congelado-v6` (Hito 2, paso 7): base especial por título y servicios públicos

Fecha: 2026-12-04. Estado: **vigente** (reemplaza a la v5, `docs/informes/verde-v5.md`).

## Qué cambia (`motor/src/motor/verde_verificado.py`)

- **`BASE_ESPECIAL_POR_TITULO`:** un artículo titulado «BASE GRAVABLE PARA/DE <sujeto>» cuenta
  como base especial si el título nombra el sujeto del campo (`SUJETO_BASE`: cooperativas,
  combustibles, gas propano, agencias de publicidad y corredores, transporte, EPS/IPS,
  mercancías en consignación). Fuera: patrimonios autónomos (caso W010), temporales y aseo y
  vigilancia (el criterio pide el AIU; los acuerdos dicen «ingresos menos salarios»: convención
  sin decidir), industriales e impuesto al consumo.
- **`CAUSACION_SP_POR_TITULO`:** las reglas de causación de servicios públicos citadas de
  artículos de base gravable, bases especiales, territorialidad o causación cuentan como del
  elemento.
- **Más estricto (siempre):** para que esas reglas sean verdes la cita o su artículo deben
  nombrar lo que decide cada una: «Ley 56 de 1981» (generación), «subestación» (transmisión),
  «puerta» (gas). Esto quitó un verde de la v5 en `ajuste` (Boavita, gas: dice «dentro de la
  jurisdicción», no «puerta de ciudad»).

## Calibración en `ajuste`

`scripts/calibrar_regla.py`: 30 verdes nuevos de base especial (7 coinciden con el oro, 23 sin
oro correctos en revisión ciega) y 43 de servicios públicos (22 con el oro, 21 sin oro correctos
en revisión ciega). El único distinto del oro (El Roble, `ips_eps_arl_y_ars`) era error del oro:
corregido por R16 tras revisión ciega.

## Medición en `nuevos` y `nuevos2`

Base: valores con la v5. Se revisaron **todos** los verdes nuevos, dos revisores Sonnet ciegos e
independientes por holdout, con la instrucción de aplicar el criterio tal cual y marcar duda
ante cualquier diferencia.

| Holdout | Verdes nuevos | Confirmados por A y B | Dudas (las mismas en A y B) | Errores |
|---|---|---|---|---|
| `nuevos` | 49 | 47 | 2 | 0 |
| `nuevos2` | 35 | 31 | 4 | 0 |

Las 6 dudas no tenían regla en `criterios-oro.md`; **el usuario las decidió** (enmienda 2):

- R20: transmisión y gas valen `si` con «ingresos obtenidos/brutos» en vez de «promedio» si el
  acuerdo fija el lugar de causación (5 casos).
- R15 (aclaración): «los distribuidores» sin restringir vale para mayorista y minorista aunque
  solo se explique un margen (1 caso, Guaca).

Adjudicación: `motor/catalogo/adjudicacion_v6_{nuevos,nuevos2}.csv`. Resultado final: **84/84
correctos** (Wilson 95 % ≥ 95,6 %). Decisión: la v6 queda vigente.

## Cobertura verde

| Grupo | v3 | v4 | v5 | v6 |
|---|---|---|---|---|
| `ajuste` | 24,9 % | 26,1 % | 27,6 % | **29,1 %** |
| `nuevos` | — | 21,6 % | 22,8 % | **23,5 %** |
| `nuevos2` | 20,7 % | 21,2 % | 21,6 % | **22,2 %** |

## Límites y pendientes

- 6 de 84 se decidieron por convención nueva, no por regla previa: la cifra depende de esa
  decisión.
- Pendiente de decidir: base de temporales/aseo y vigilancia (AIU frente a ingresos menos
  salarios).
- `nuevos` y `nuevos2` ya sirvieron para medir la v5 y la v6. Siguen siendo válidos para reglas
  diseñadas solo con `ajuste`, pero cada uso los desgasta.
