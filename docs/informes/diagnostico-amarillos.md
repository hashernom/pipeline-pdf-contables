# Diagnóstico de amarillos (paso 0 del Hito 2)

## ajuste

5040 valores; verde 1256, amarillo 3038, sin extracción 746. Cobertura verde: **24.9 %**.

| Clase de campo | Valores | Verde | Amarillo | Sin extracción | Cobertura |
|---|---|---|---|---|---|
| presencia | 480 | 332 | 42 | 106 | 69.2 % |
| si_no | 2640 | 924 | 1541 | 175 | 35.0 % |
| numero | 120 | 0 | 40 | 80 | 0.0 % |
| tarifa | 1470 | 0 | 1173 | 297 | 0.0 % |
| texto_libre | 330 | 0 | 242 | 88 | 0.0 % |

| Hoja | Valores | Cobertura |
|---|---|---|
| Actividades No Sujetas | 660 | 59.8 % |
| Elementos del tributo | 2850 | 29.1 % |
| Tarifas | 1530 | 2.1 % |

| Motivo de amarillo | Único | En cualquier posición | Correctos (único, con oro) |
|---|---|---|---|
| `tarifa_sin_recalculo` | 908 | 922 | 58.5 % (193/330) |
| `concepto_en_documento` | 746 | 783 | 90.6 % (465/513) |
| `sin_valor` | 282 | 282 | 4.8 % (4/84) |
| `generico_no_verificable` | 265 | 280 | 84.1 % (127/151) |
| `articulo_de_otro_elemento` | 199 | 216 | 100.0 % (102/102) |
| `texto_libre` | 96 | 232 | — (0/0) |
| `si_requiere_criterio` | 81 | 87 | 83.3 % (40/48) |
| `sin_soporte` | 68 | 91 | 95.1 % (39/41) |
| `remision_generica` | 34 | 57 | 100.0 % (34/34) |
| `cita_no_verificada` | 33 | 72 | 60.0 % (3/5) |
| `otro_tributo` | 25 | 56 | 57.1 % (8/14) |
| `articulo_no_identificado` | 19 | 20 | 100.0 % (17/17) |
| `numero_sin_medir` | 9 | 20 | 100.0 % (2/2) |
| `ica_no_nombrado` | 8 | 11 | 100.0 % (5/5) |
| `cita_corta_insuficiente` | 7 | 10 | 100.0 % (6/6) |
| `articulo_de_exenciones` | 3 | 3 | — (0/0) |
| `presencia_no` | 1 | 2 | 100.0 % (1/1) |
| `texto_no_en_cita` | 0 | 123 | — (0/0) |
| `sin_ubicacion` | 0 | 14 | — (0/0) |
| `cita_entre_folios` | 0 | 14 | — (0/0) |
| `numero_sin_valor` | 0 | 9 | — (0/0) |
| `generico_sin_cita_propia` | 0 | 8 | — (0/0) |
| `numero_no_en_cita` | 0 | 1 | — (0/0) |

Verdes numéricos: 0.

## nuevos

6720 valores; verde 1402, amarillo 4026, sin extracción 1292. Cobertura verde: **20.9 %**.

| Clase de campo | Valores | Verde | Amarillo | Sin extracción | Cobertura |
|---|---|---|---|---|---|
| presencia | 640 | 393 | 69 | 178 | 61.4 % |
| si_no | 3520 | 1009 | 2030 | 481 | 28.7 % |
| numero | 160 | 0 | 44 | 116 | 0.0 % |
| tarifa | 1960 | 0 | 1575 | 385 | 0.0 % |
| texto_libre | 440 | 0 | 308 | 132 | 0.0 % |

| Hoja | Valores | Cobertura |
|---|---|---|
| Actividades No Sujetas | 880 | 40.6 % |
| Elementos del tributo | 3800 | 26.5 % |
| Tarifas | 2040 | 1.9 % |

| Motivo de amarillo | Único | En cualquier posición |
|---|---|---|
| `tarifa_sin_recalculo` | 1023 | 1252 |
| `concepto_en_documento` | 860 | 963 |
| `sin_valor` | 370 | 370 |
| `generico_no_verificable` | 306 | 350 |
| `articulo_de_otro_elemento` | 211 | 277 |
| `texto_libre` | 103 | 288 |
| `si_requiere_criterio` | 96 | 108 |
| `remision_generica` | 92 | 132 |
| `otro_tributo` | 88 | 229 |
| `sin_soporte` | 79 | 137 |
| `ica_no_nombrado` | 54 | 250 |
| `articulo_no_identificado` | 32 | 36 |
| `cita_no_verificada` | 19 | 74 |
| `numero_sin_medir` | 9 | 19 |
| `cita_corta_insuficiente` | 8 | 30 |
| `cita_entre_folios` | 2 | 24 |
| `no_aplica` | 2 | 2 |
| `presencia_no` | 1 | 1 |
| `texto_no_en_cita` | 0 | 145 |
| `sin_ubicacion` | 0 | 20 |
| `generico_sin_cita_propia` | 0 | 11 |
| `numero_sin_valor` | 0 | 9 |
| `numero_no_en_cita` | 0 | 1 |

Verdes numéricos: 0.
