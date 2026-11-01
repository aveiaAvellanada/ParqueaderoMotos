# Cobertura de las cámaras de vigilancia

Generado por `Scripts/cobertura_camaras.py`. Modelo: 16:9, FOV horizontal 90°, cámaras a la altura de su
poste (A y C a 5,5 m, B a 7,5 m); un puesto cuenta como cubierto si ≥ 3 de 5 puntos de una moto a 55 cm
de altura están en el cuadro y no los tapan copas (elipsoides al 85 % del radio medido en las mallas),
troncos ni la caseta. Postes y árboles: los que marcó Camilo el 2026-11-01. Es una aproximación: el
follaje real deja ver entre las hojas.

| Cámara | Yaw / pitch inicial | Puestos (inicial) | Yaw / pitch ajustado | Puestos (ajustado) |
|---|---|---|---|---|
| CamaraVigilancia_A | 36.8° / -17.2° | 257 | 43.8° / -29.0° | 265 |
| CamaraVigilancia_B | -30.5° / -24.5° | 251 | -39.5° / -36.0° | 260 |
| CamaraVigilancia_C | 144.1° / -16.7° | 208 | 158.1° / -25.0° | 245 |

Troncos dentro del cuadro a menos de 5 m del lente (cruzan la imagen como franjas verticales):

- CamaraVigilancia_A: ninguno
- CamaraVigilancia_B: ninguno
- CamaraVigilancia_C: ninguno

**Unión:** 340 de 340 puestos los ve al menos una cámara; 0 no los ve ninguna.

## Puestos por cámara y módulo

| Módulo | CamaraVigilancia_A | CamaraVigilancia_B | CamaraVigilancia_C | Ninguna |
|---|---|---|---|---|
| Sencillo_N | 0/26 | 24/26 | 3/26 | 0 |
| Doble_1_N | 0/24 | 24/24 | 13/24 | 0 |
| Doble_1_S | 0/24 | 24/24 | 19/24 | 0 |
| Doble_2_N | 23/24 | 24/24 | 22/24 | 0 |
| Doble_2_S | 24/24 | 24/24 | 23/24 | 0 |
| Doble_3_N | 24/24 | 24/24 | 24/24 | 0 |
| Doble_3_S | 24/24 | 24/24 | 23/24 | 0 |
| Doble_4_N | 24/24 | 24/24 | 21/24 | 0 |
| Doble_4_S | 24/24 | 24/24 | 20/24 | 0 |
| Doble_5_N | 24/24 | 23/24 | 18/24 | 0 |
| Doble_5_S | 24/24 | 21/24 | 17/24 | 0 |
| Doble_6_N | 24/24 | 0/24 | 15/24 | 0 |
| Doble_6_S | 24/24 | 0/24 | 14/24 | 0 |
| Sencillo_S | 26/26 | 0/26 | 13/26 | 0 |

## Listas (números de Puesto_###)

- **CamaraVigilancia_A**: 76-340
- **CamaraVigilancia_B**: 3-218, 220-242, 246-266
- **CamaraVigilancia_C**: 1-3, 27-39, 51-69, 75-96, 99-121, 123-169, 171-191, 195-214, 219-236, 243-259, 267-281, 291-304, 315-327
- **Sin cobertura**: ninguno
