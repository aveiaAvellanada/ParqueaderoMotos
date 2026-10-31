# Cobertura de las cámaras de vigilancia

Generado por `Scripts/cobertura_camaras.py`. Modelo: 16:9, FOV horizontal 90°, cámara a 6 m; un puesto
cuenta como cubierto si ≥ 3 de 5 puntos de una moto a 55 cm de altura están en el cuadro y no los tapan
copas ni caseta. Las posiciones salen de la foto satelital (±30 cm) y las alturas de los árboles son
estimadas, así que es una aproximación.

**Aviso:** con el modelo de copas de la especificación (esfera de radio r con centro a 450 + 0,6·r) cada
cámara queda dentro de varias copas. Esas copas no se dibujan desde dentro (material de una cara), así que
aquí no se cuentan como obstáculo; está pendiente decidir con Camilo cómo tratarlas.

| Cámara | Dentro de las copas de |
|---|---|
| CamaraVigilancia_A | Arbol_120, Arbol_151, Arbol_248 |
| CamaraVigilancia_B | Arbol_145, Arbol_181 |
| CamaraVigilancia_C | Arbol_134, Arbol_205 |

| Cámara | Yaw / pitch inicial | Puestos (inicial) | Yaw / pitch ajustado | Puestos (ajustado) |
|---|---|---|---|---|
| CamaraVigilancia_A | 48.5° / -13.9° | 189 | 48.5° / -23.0° | 192 |
| CamaraVigilancia_B | -27.0° / -17.2° | 23 | 3.0° / -17.0° | 73 |
| CamaraVigilancia_C | 132.9° / -14.5° | 97 | 162.9° / -36.0° | 146 |

**Unión:** 302 de 340 puestos los ve al menos una cámara; 38 no los ve ninguna.

## Puestos por cámara y módulo

| Módulo | CamaraVigilancia_A | CamaraVigilancia_B | CamaraVigilancia_C | Ninguna |
|---|---|---|---|---|
| Sencillo_N | 0/26 | 0/26 | 25/26 | 1 |
| Doble_1_N | 16/24 | 0/24 | 24/24 | 0 |
| Doble_1_S | 24/24 | 0/24 | 24/24 | 0 |
| Doble_2_N | 24/24 | 0/24 | 21/24 | 0 |
| Doble_2_S | 24/24 | 0/24 | 18/24 | 0 |
| Doble_3_N | 22/24 | 0/24 | 13/24 | 0 |
| Doble_3_S | 19/24 | 0/24 | 11/24 | 0 |
| Doble_4_N | 16/24 | 0/24 | 6/24 | 2 |
| Doble_4_S | 14/24 | 0/24 | 4/24 | 6 |
| Doble_5_N | 11/24 | 0/24 | 0/24 | 13 |
| Doble_5_S | 9/24 | 5/24 | 0/24 | 10 |
| Doble_6_N | 6/24 | 24/24 | 0/24 | 0 |
| Doble_6_S | 5/24 | 24/24 | 0/24 | 0 |
| Sencillo_S | 2/26 | 20/26 | 0/26 | 6 |

## Listas (números de Puesto_###)

- **CamaraVigilancia_A**: 27-42, 51-122, 125-146, 152-170, 179-194, 205-218, 232-242, 258-266, 285-290, 310-314, 339-340
- **CamaraVigilancia_B**: 243-247, 267-314, 321-340
- **CamaraVigilancia_C**: 1-25, 27-95, 99-116, 123-135, 147-157, 171-176, 195-198
- **Sin cobertura**: 26, 177-178, 199-204, 219-231, 248-257, 315-320
