# Aclaraciones a los criterios del oro, grupo de ajuste

`criterios-oro.md` quedó congelado y commiteado antes de adjudicar, y no se modificó. Este
archivo se escribe después de la adjudicación y no cambia ninguna regla: deja por escrito cómo
se interpretaron las reglas congeladas en los casos que el texto de los acuerdos dejó abiertos.
Se aplicaron igual a los ítems en desacuerdo y a los de la muestra de acuerdos, sin mirar la
respuesta del modelo. Quien audite puede discutirlas; el detalle por ítem está en
`motor/catalogo/oro_revision_ajuste.csv` (columna `nota`) y en `oro_correcciones.csv`.

- A1 (R02). Se trató como "concepto ausente" el caso en que el concepto solo aparece en
  artículos de otro tributo (predial, avisos y tableros, sobretasas, tasas) o fuera del
  artículo del ICA que regula ese elemento. El valor es `no`, sin evidencia y con nota.
- A2 (R01, R07). Cuando el acuerdo trae un artículo general de sujetos pasivos para todos los
  tributos municipales además del propio del ICA, mandó el del ICA. Lo que dice solo el
  artículo general no se usó para cambiar el oro: el ítem quedó en duda (R12).
- A3 (R11). Se usó también cuando el texto fija expresamente otro valor: período gravable
  anual (la declaración bimestral voluntaria no es el período) y actividades no sujetas cuyos
  contribuyentes el acuerdo dice que no están obligados a registrarse ni a declarar.
- A4 (R05). Una cita de la Ley 14 de 1983 que aparece solo en artículos hermanos de bases
  especiales, no en el de base gravable general, dejó el ítem en duda.
- A5 (R07). "Entidades descentralizadas del orden nacional, departamental y municipal" y
  "empresas industriales y comerciales del orden nacional, departamental y municipal" se
  contaron como mención expresa para los campos `nacion` y `departamento`; "entidades
  descentralizadas" sin más no contó como empresas industriales y comerciales del Estado.
- A6 (R08). Se contaron como elemento adicional de `otros` y `otra`: sujetos pasivos sin
  campo propio (empresas de servicios públicos, empresas de canteras y minas), actividades no
  sujetas sin campo propio (obligaciones del Gobierno por tratados, proyectos energéticos,
  iglesias, profesiones liberales, ajustes por inflación), bases especiales adicionales (fondos
  mutuos de inversión, servicios notariales, asesoría y consultoría), porcentajes de anticipo
  por año y la distribución de energía al usuario final. En causación, `otros` por "elementos
  esenciales" quedó en duda.
- A7 (R03). Un acuerdo posterior a 2016 cuyo artículo de base gravable no cita la Ley 1819 ni
  el artículo 28 del ET se corrigió a `no`, aunque la ley aparezca en los considerandos o en
  el artículo de autorización del impuesto.
- A8 (R09, R10). Solo la tabla CIIU de Medellín (art. 71) se pudo leer sin ambigüedad. El
  resto de las tarifas, por clases o categorías de actividad, no se mapea de forma unívoca a las
  secciones y quedó sin cambio (R12), igual que las tarifas de e-commerce.
- A9 (R12). Quedaron en duda el uso de TIC cuando el acuerdo solo trae la regla de
  territorialidad de ventas electrónicas, los equivalentes en pesos que dependen de la UVT de otra
  vigencia y los casos entre `no` y `no_aplica` cuando el acuerdo guarda silencio.
- A10 (R01). Para las modalidades del hecho generador, "que se ejerzan o realicen ... permanente
  u ocasional, con establecimiento o sin ellos" bastó para `realizacion_directa`,
  `de_forma_permanente`, `de_forma_ocasional`, `con_establecimiento` y `sin_establecimiento`;
  `realizacion_indirecta` exigió "directa o indirecta".

Cobertura. Los bloques extensos (bases gravables especiales, causación de servicios públicos y
tarifas) se leyeron de forma parcial en algunos documentos: un ítem sin cambio no siempre
significa que se comprobó con todo el texto. Por eso la corrección es conservadora: solo cambia
un valor cuando hay evidencia literal verificada o una ausencia comprobada en el documento.
