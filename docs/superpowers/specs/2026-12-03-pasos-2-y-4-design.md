# Diseño corto: citas en la página vecina (paso 2) y «no» con títulos de trámite (paso 4)

Fecha: 2026-12-03. Estado: borrador para aprobación del usuario. Hito 2, una sola medición en
holdout para los dos cambios.

## Por qué

- **Paso 4.** 783 valores `no` de `ajuste` quedan amarillos con `concepto_en_documento`: la palabra
  del campo aparece en algún artículo del ICA. El modelo acierta 488 de 537 comparables (91 %).
  Muchas apariciones están en artículos de trámite (notificaciones, sanciones, cobro, plazos,
  retención), que no regulan ningún elemento del impuesto.
- **Paso 2.** El plan suponía guiones de corte de línea. Los datos dicen otra cosa: de las citas
  con `cita_no_verificada` en `ajuste`, la mayoría están literales (puntaje 100) en el folio
  contiguo al anotado (el modelo cuenta los folios corridos en uno). Los guiones no aparecen.

## Simulación en `ajuste` (borrador, antes de construir)

| Cambio | Verdes nuevos | Correctos según el oro | Distintos del oro | Sin oro comparable |
|---|---|---|---|---|
| Paso 4 | 49 | 33 | 0 | 16 |
| Paso 2 | 20 | 3 | 1 | 16 |

«Sin oro comparable»: la celda del oro está marcada `dudosa` y no se evalúa; se revisan a mano
contra el PDF en la calibración. El distinto del paso 2 (`f96c9071`, cooperativas de trabajo
asociado) parece error del oro: el artículo «bases gravables especiales» (folio 28) fija la base
descontando las compensaciones de los asociados, que es justo lo que pide el criterio. Va a
revisión ciega antes de tocar el overlay. Ningún verde se pierde.

## Objetivo, no objetivos, antiobjetivo

- **Objetivo:** más verde en `si_no` sin ningún verde errado.
- **No objetivos:** citas cortas («los sindicatos»), citas entre dos folios, citas parafraseadas,
  apariciones en artículos de otros temas del ICA (tarifas, base gravable…), artículos sin título.
- **Antiobjetivo:** un solo verde errado en `ajuste` o en el holdout.

## Enfoques considerados (paso 4)

1. **Solo títulos de trámite (elegido por el usuario, 2026-12-03).** En la simulación: unos 34
   verdes nuevos correctos, ninguno errado.
2. **También títulos de otros elementos del ICA.** Descartado: 87 verdes nuevos, 2 errados (el uso
   de TIC regulado en el artículo de sujetos pasivos; canteras y minas en el de actividades
   industriales).
3. **Re-preguntar al modelo.** Descartado desde el arranque del Hito 2: no es una comprobación de
   programa.

## Diseño

### Paso 4: `concepto_en_ica` ignora artículos de trámite
- Interruptor `TRAMITE_EN_AUSENCIA` (encendido en v4). Una aparición del concepto no cuenta si el
  título del artículo donde cae (`doc.titulo_de_linea`) coincide con la lista cerrada
  `_TITULO_TRAMITE`: notificación, sanción, recurso, cobro, embargo, remate, devolución,
  compensación, prescripción, fiscalización, investigación, requerimiento, liquidaciones oficiales
  nombradas (de revisión, de aforo, provisional, de corrección), firmeza, corrección, declaración,
  plazos, pago, facilidades y acuerdos de pago, títulos ejecutivos, responsabilidad solidaria o
  subsidiaria, prelación, intereses, mora, extemporaneidad, certificados, presunción de veracidad,
  competencia, inspección, contabilidad, información, vigencia y derogatorias, apoderados,
  representación, dirección para notificaciones, ejecutoria, revocatoria, tránsito de legislación,
  términos, confesión, visitas, citaciones, formularios, escritos, error aritmético, contencioso,
  inembargabilidad, clausura, retención (agentes, retenedores, lo retenido).
- Un título vacío (texto antes del primer artículo) o de más de 90 caracteres (el lector tomó
  cuerpo del artículo como título) nunca es de trámite: la aparición cuenta.
- Aplica en todas las hojas, también en Actividades No Sujetas.

### Paso 2: cita literal en el folio contiguo
- Interruptor `CITA_FOLIO_VECINO` (encendido en v4). Una cita con estado `pagina_desplazada` se
  acepta como `pasa` en el folio encontrado si: el folio encontrado es el anotado ±1, la
  coincidencia no salió del camino de pares de folios, y la cita supera el umbral en **un solo**
  folio del documento (si aparece en dos, no se sabe qué artículo es).
- Después siguen todas las comprobaciones de la regla (artículo del ICA en el folio encontrado,
  concepto, número…), igual que con una cita en su folio.

## Medición (protocolo del Hito 2)
1. Calibrar en `ajuste`: revisar uno por uno los verdes nuevos contra el oro corregido. Cero
   errados. Los que el oro marca distinto se miran contra el PDF; un error del oro va a revisión
   ciega antes de tocar el overlay.
2. Congelar como `verde-congelado-v4`.
3. Holdout `nuevos2` (40 documentos nuevos), valores con v3 y v4, `revision-verdes-armar --base`,
   dos revisores Sonnet ciegos e independientes, adjudicación, `revision-verdes-medir --delta`.
   Un solo verde errado y el cambio no entra.
4. `prueba` no se toca.

## Pruebas
TDD: aparición en artículo de trámite no cuenta; en artículo sin título o de título largo sí
cuenta; interruptor apagado deja la salida igual a v3; cita en folio +1 y −1 pasa; cita en folio
+2, en dos folios o repartida entre folios no pasa. `uv run pytest -m "not datos"` debe pasar.

## Decisiones del constructor (2026-12-03)

- Usuario: «apruebo, constrúyelo», con la calibración y la medición para un agente en otra sesión.
- Los dos interruptores (`TRAMITE_EN_AUSENCIA`, `CITA_FOLIO_VECINO`) quedan **apagados**: la salida
  oficial sigue siendo la v3 hasta congelar la v4.
- Lista de trámite más estricta que la de la simulación: sin «pago», «sucesión» ni «interés»
  suelto, y un título que nombra un elemento del ICA (periodo, base gravable, sujeto,
  contribuyente, tarifa, exclusión, exención, causación, anticipo, actividad, territorialidad,
  tecnologías, sucesiones, consorcios, entidades, empresas, personas, sociedades…) nunca es de
  trámite. Motivo: «pago anticipado» es el anticipo, «periodo de declaración y pago» define el
  periodo, «sucesiones ilíquidas» es un sujeto pasivo. Cuesta algo de cobertura; no abre verdes.
- Calibración: `motor/scripts/calibrar_v4.py`.

## Lo que queda al constructor
La forma exacta de la expresión regular de trámite (palabras de la lista de arriba, sin ampliarla
sin medir en `ajuste`).
