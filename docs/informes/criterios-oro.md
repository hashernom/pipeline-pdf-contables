# Criterios para corregir el set de oro (grupo de ajuste)

Estado: **congelado antes de adjudicar**. Las reglas se decidieron desde la intención del
catálogo (`motor/catalogo/variables.yaml`) y desde el texto de los acuerdos, no desde lo que
haría subir el acierto del modelo. Si durante la revisión aparece una convención que no está
aquí, no se improvisa: el ítem queda sin cambio con una nota y la regla se agrega en una
enmienda fechada al final de este archivo, antes de volver a mirar los ítems afectados.

Alcance: este documento rige las correcciones del grupo `ajuste`. Las del grupo `prueba` se
hacen después, con estas mismas reglas, en una tarea aparte.

Principios generales

- Una corrección solo se registra si el valor de oro es claramente incorrecto bajo la regla
  aplicable. Con duda, el valor de oro se deja como está y se anota.
- El valor correcto se decide únicamente con el texto del acuerdo y con estas reglas. La
  revisión se hace sin ver la respuesta ni la cita del modelo.
- Toda corrección a `si` lleva evidencia literal (texto del acuerdo, verificado en la página
  indicada). Una corrección a `no` por "concepto ausente" va sin evidencia y con la nota de
  la búsqueda hecha en todo el documento; una corrección a `no` por negación o exclusión
  lleva el texto que la muestra.
- El original (`datos/oro/set_de_oro.csv`) no se edita nunca. Las correcciones viven en
  `motor/catalogo/oro_correcciones.csv`.

## Reglas

### R01. Concepto literal en el texto, valor `si`

Un campo `si_no` de enumeración (sujetos pasivos, modalidades del hecho generador, actividades
no sujetas, bases especiales, etc.) vale `si` cuando el acuerdo nombra el concepto de forma
afirmativa en el artículo que regula ese elemento. El criterio del catálogo ("incluya
expresamente") es la regla correcta y se mantiene. Si la cita que la propia matriz da como
evidencia contiene el concepto afirmativamente, el `no` del oro es un error.
Sinónimos admitidos: variantes de número y redacción ("sociedades de hecho", "cuenta en
participación"). No se admiten inferencias ("personas jurídicas" no implica "entidades sin
ánimo de lucro").

### R02. Concepto ausente del documento, valor `no`

Un `si` del oro para un concepto que no aparece en ninguna parte del documento (búsqueda en
todas las páginas, con sinónimos y variantes de redacción) vale `no`. No se busca el concepto
solo en la página que cita el oro: un acuerdo puede tratarlo en otro artículo.

### R03. Ley 1819 de 2016 y anacronismos

Se mantiene el criterio del catálogo: `ley_1819_de_2016` vale `si` solo si el artículo de base
gravable se remite o aplica expresamente la Ley 1819 de 2016, o incorpora las reglas del
artículo 28 del Estatuto Tributario Nacional para determinar los ingresos. Precisiones:

- Un acuerdo expedido antes de 2017 (ley sancionada el 29 de diciembre de 2016) no puede
  remitirse a ella: vale `no` salvo que el texto la cite literalmente (acuerdo con texto
  posterior incorporado). Un `si` en acuerdos de 2006 a 2013 es un error de oro.
- La referencia al artículo 28 del ET solo cuenta si el acuerdo es posterior a la Ley 1819 o
  si el texto citado la nombra.
- Una mención a la Ley 1819 en otro elemento (p. ej. sanciones, renta) no cuenta para el
  bloque de base gravable.

### R04. Causación: fecha del primer ingreso frente a facción del año

Se mantienen los criterios del catálogo, que son excluyentes:

- `fecha_de_generacion_del_primer_ingreso_gravable`: `si` solo si la causación se fija en el
  primer ingreso, la primera venta o un hecho puntual (compra, adquisición). "Desde el inicio
  de las actividades" no basta.
- `faccion_del_ano_inicio_fin`: `si` si la causación es desde el inicio o iniciación de las
  actividades (o del período) hasta su terminación o cierre, o hay períodos menores por
  fracción de año. Que el texto añada "siempre que confluyan los elementos esenciales" no
  cambia que el momento sea el inicio.
- `otros` de causación: `si` solo con un momento adicional (por ejemplo el último día del año
  o período, el pago, la facturación) distinto del inicio, del primer ingreso y del art. 28 ET.

### R05. Base gravable: leyes citadas expresamente

El catálogo pide "citando expresamente" la Ley 14 de 1983 (o su concordancia con el Decreto
1333 de 1986) y se mantiene. La fórmula ("promedio de ingresos brutos del año anterior") no es
una cita: sin nombrar la ley o el decreto compilador en el artículo de base gravable, vale
`no`. Se toma por cita el nombre de la ley, su número o la compilación en el Decreto 1333 de
1986 (art. 195 a 197). `otros` de base gravable: `si` solo si el artículo se fundamenta en una
norma distinta de la Ley 14 de 1983 y de la Ley 1819 de 2016 (Ley 1430 de 2010, Ley 788 de
2002, Decreto 1333, etc. no cuentan como "otras" cuando se citan solo como concordancia).

### R06. "Hecho imponible" frente a "hecho generador"

Los dos bloques se evalúan por el contenido, no por el rótulo del artículo. El artículo
titulado "hecho imponible" (o "hecho gravado") cuenta para el bloque de hecho generador
cuando define el presupuesto que origina la obligación o describe la realización de las
actividades gravadas en la jurisdicción, que es lo que pide el criterio de presencia del hecho
generador. Las modalidades (directa o indirecta, permanente u ocasional, con o sin
establecimiento, TIC) se toman del texto de cualquiera de los dos artículos cuando
describen cómo se realiza la actividad gravada. Un artículo que solo habla de tarifas o de
base no cuenta. Cambio pendiente: el prompt y el criterio de presencia del hecho generador
deben decir que el artículo de hecho imponible también vale.

### R07. Figuras nombradas en los parágrafos del artículo de sujetos pasivos

Para `empresas_industriales_y_comerciales_del_estado`, `cuentas_de_participacion` y las demás
figuras de sujetos pasivos: cuenta como enumeración el artículo de sujetos pasivos completo,
incluidos sus parágrafos, siempre que el texto afirme que la figura es sujeto pasivo o fija
sus obligaciones como tal (p. ej. "en los contratos de cuenta de participación el responsable
es el socio gestor", dentro del artículo de sujetos pasivos). No cuenta una mención en otro
artículo (base gravable de intermediación, retención, exclusiones, procedimiento) ni una
referencia genérica a "entidades públicas". Cambio pendiente: el criterio del catálogo de
estos campos dice "dentro de la enumeración"; debe decir "en la enumeración o en los
parágrafos del artículo de sujetos pasivos". El prompt del extractor debe reflejarlo.

### R08. Campos `otra` y `otros`

Se mantiene el criterio del catálogo: `si` solo si el acuerdo menciona expresamente un elemento
adicional que no corresponde a ningún otro campo del bloque, y se cita el texto que lo
menciona. Una regla general que repite o resume los demás campos, o una cláusula abierta
("las demás que determine la ley") sin elemento concreto, no cuenta: vale `no`. Un `no` del oro
se corrige a `si` cuando hay un elemento concreto adicional y literal (p. ej. una actividad no
sujeta que no tiene campo propio). Para decidir hay que mirar todos los campos del bloque.

### R09. Tarifas de e-commerce: se comparan por presencia

El catálogo define estos campos como numéricos (tarifa en por mil), pero la matriz de los
estudiantes los llenó con `si`/`no` (el acuerdo fija o no una tarifa para esa actividad). Regla
de comparación, fija:

- Si el oro del campo es `si` o `no`, se compara por presencia: el motor vale `si` cuando
  devuelve una tarifa numérica distinta de 0 y `no` cuando no devuelve valor o devuelve 0 o
  `no_aplica`.
- Si el oro es numérico, se compara el número como cualquier tarifa.
- El criterio del catálogo no cambia (sigue siendo numérico: es lo que sirve al producto). No
  hay cambio de prompt. El cambio es del evaluador y aplica por igual al oro original y al
  corregido.
- Corrección del oro: `si` donde el acuerdo no fija ninguna tarifa para esa actividad
  (concepto ausente, R02) y `no` donde la fija con valor literal en el texto.

### R10. Tarifas numéricas de actividades económicas

La tarifa es la expresada en por mil que el acuerdo fija a la sección: el mínimo es el menor
valor y el máximo el mayor entre las filas de la sección; si el acuerdo fija una sola tarifa,
mínimo y máximo son iguales. Una tarifa en porcentaje se pasa a por mil (0,7 % = 7). Solo se
corrige el oro cuando la tabla es legible en el texto extraído del PDF y la fila de la
sección se puede leer sin ambigüedad. Una tabla desalineada, partida o con columnas mezcladas
no se corrige.

### R11. Negación y exclusión

Un concepto que el texto menciona solo para negarlo o excluirlo ("no son sujetos pasivos las
...", "salvo", "se exceptúan") no cuenta como inclusión: el campo vale `no`. Un `si` del oro
apoyado en una frase de ese tipo se corrige a `no`, con el texto de la exclusión como evidencia.

### R12. Duda

Si el texto es ambiguo, el documento está ilegible, la tabla no se puede leer o dos lecturas
razonables dan valores distintos, el oro queda como está y se anota como duda. Nunca se
corrige para mejorar el acierto.

## Cambios pendientes en el catálogo y el prompt (no aplicados en esta tarea)

| Regla | Cambio |
|---|---|
| R06 | Criterio de presencia y prompt del hecho generador: el artículo de hecho imponible también cuenta. |
| R07 | Criterios de EICE y cuentas de participación: "en la enumeración o en los parágrafos del artículo de sujetos pasivos". |
| R09 | Ninguno en el catálogo; el evaluador compara por presencia. |
| R03, R04, R05, R08 | Ninguno: el catálogo ya dice lo que la regla exige. El prompt debería recordar que la fórmula de la base gravable no es una cita y que "inicio de actividades" no es primer ingreso. |
| R13 | Quitar «o una cláusula que remita a ellas» del criterio de `actividades_no_sujetas.actividades_no_sujetas.otra`. |
| R15 | Criterio de `base_gravable_especial.distribuido_de_gas_propano`: `si` solo si el texto nombra el gas propano, GLP o gas licuado; «demás combustibles» no basta. |
| R16 | Criterio de `actividades_no_sujetas.ips_y_eps_por_los_ingresos_del_pos`: «no forman parte de la base gravable» no es no sujeción. |
| R19 | Criterio de `actividades_no_sujetas.cual`: transcribir todas las actividades que sostienen `otra = si`, separadas por `;`. |

Estos cambios de catálogo cambian el prompt y, con él, la caché del LLM. Se aplican junto con una
corrida nueva de `ajuste` y su medición, no por separado.

## Enmienda 1 (2026-12-02): convenciones pendientes de la revisión de `prueba`

Origen: la sección «Convenciones sin regla» de `docs/informes/revision-oro-prueba.md` y la
revisión del holdout `nuevos`. Decididas por el usuario el 2026-12-02, antes de mirar los ítems
afectados. Rigen para todos los grupos desde esta fecha.

### R13. Remisión genérica a la ley en no sujetas

Un artículo que declara no sujetas «las actividades señaladas en el artículo 39 de la Ley 14 de
1983» (o en el Decreto 1333 de 1986, art. 259) sin nombrarlas no hace `si` a ningún campo. Cada
campo vale `si` solo si el acuerdo nombra el concepto (R01); los demás valen `no`. La remisión
tampoco hace `si` a `otra`: es una cláusula abierta sin elemento concreto (R08). Esto contradice
el texto actual del criterio de `otra` («o una cláusula que remita a ellas»), que se corrige en
el catálogo.

### R14. Exenciones frente a no sujeciones

Una exención no es una no sujeción: el exento es sujeto pasivo con un beneficio. Una actividad
que el acuerdo solo declara exenta (o exonerada) vale `no` en el bloque de no sujetas. Excepción,
por contenido (como R06): si el artículo, aunque se titule de exenciones, dice que la actividad
«no está sujeta», «no causa el impuesto» o «no podrá gravarse», cuenta como no sujeta.

### R15. Margen bruto de combustibles sin separar mayorista y minorista

Si el acuerdo fija el margen bruto de comercialización para «los distribuidores» de derivados del
petróleo y demás combustibles sin restringir el tipo, valen `si` el campo de mayorista y el de
minorista. Si nombra solo uno de los dos, solo ese vale `si`. `distribuido_de_gas_propano` vale
`si` solo si el texto nombra el gas propano, el GLP o el gas licuado; «demás combustibles» no
basta.

### R16. EPS e IPS: base especial frente a no sujeción

- `base_gravable_especial.ips_eps_arl_y_ars` vale `si` cuando el acuerdo precisa qué recursos del
  sistema de salud no forman parte de la base gravable o cuáles son los únicos gravables (por
  ejemplo, «solo son gravables las primas de sobreaseguramiento» o «lo que exceda el POS»).
- `actividades_no_sujetas.ips_y_eps_por_los_ingresos_del_pos` vale `si` solo si el texto dice que
  esos ingresos no están sujetos, no están gravados o no podrán gravarse. «No forman parte de la
  base gravable» no basta: es una regla de base, no una no sujeción.
- Efecto sobre adjudicaciones anteriores: las correcciones del overlay que pusieron `si` en el
  campo de no sujetas con una frase de base (por ejemplo Tausa, `f9b56568`) se revisan con esta
  regla y, si no hay una frase de no sujeción, pasan a duda.

### R17. Período gravable como «número de meses del año»

«El período gravable es el número de meses del año en los cuales se desarrolla la actividad» (la
definición del Decreto 1333) es un período anual con fracción para el inicio y el cese:
`anual = si`. La fracción de año no es un período compuesto:
`condiciones_de_periodicidad_si_son_mas_de_un_periodo = no`, salvo que el texto fije además
períodos menores (bimestrales u otros).

### R18. Filas genéricas en las tablas de tarifas

Una fila genérica («demás actividades comerciales», «otras actividades de servicios») que está
dentro de una sección de la tabla es una fila más de esa sección y cuenta para el mínimo y el
máximo (R10). Una fila general para todo lo no clasificado, fuera de cualquier sección, no entra
en ninguna sección. Si no se puede saber a qué sección pertenece, es duda (R12).

### R19. Campos `otra` frente a `cual`

- `actividades_no_sujetas.cual` (texto libre) transcribe las actividades concretas que sostienen
  `otra = si`, todas, separadas por `;`. Si `otra = no`, `cual` queda vacío.
- Dos lecturas del mismo artículo con distinta redacción, o una actividad válida frente a la
  lista completa, no son un error de valor del motor: el texto libre se evalúa como cita
  verificada, no como valor (y nunca es verde).
- Los campos `cual`, `cual_2` y `cual_3` de base gravable especial son `si_no` en el catálogo y
  se rigen como `otra` (R08).

## Enmienda 2 (2026-12-04), recomendada por el agente y aceptada por el usuario (sin revisión de un experto tributario)

Salió de la medición de la regla `verde-congelado-v6` en los holdouts `nuevos` y `nuevos2`: los
dos revisores ciegos dejaron en duda los mismos casos, que ninguna regla resolvía.

### R20. Causación de servicios públicos sin «ingresos promedio»

`transmision_y_conexion_de_energia` y `transporte_de_gas_combustible` valen `si` cuando el
acuerdo fija dónde se causa el impuesto (el municipio de la subestación, o el de la puerta de
ciudad para el gas) aunque diga «ingresos obtenidos» o «ingresos brutos» en vez de «ingresos
promedio». Lo que decide la regla es el lugar de causación, no la palabra «promedio».

### R15 (aclaración). Margen bruto con una sola definición

Si el acuerdo fija el margen bruto de comercialización para «los distribuidores» sin restringir
el tipo, valen `si` el mayorista y el minorista aunque el texto solo explique cómo se calcula uno
de los dos márgenes.

### Pendiente: base de temporales y de aseo y vigilancia

El criterio de `temporales_y_aseo_y_vigilancia` pide la base del AIU; muchos acuerdos dicen
«ingresos menos salarios y prestaciones de los trabajadores en misión». Sin decidir: esos campos
no pueden ser verdes por título (`SUJETO_BASE` no los incluye). Revisar si hay un experto.
