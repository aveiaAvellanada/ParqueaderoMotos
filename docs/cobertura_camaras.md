# Cobertura de las cámaras de vigilancia

Generado por `Scripts/cobertura_camaras.py`. Modelo: 16:9, FOV horizontal 90°, cámara a 6 m; un puesto
cuenta como cubierto si ≥ 3 de 5 puntos de una moto a 55 cm de altura están en el cuadro y no los tapan
copas, troncos ni caseta. Las posiciones salen de la foto satelital (±30 cm) y las alturas de los árboles
son estimadas, así que es una aproximación.

Las copas que envolvían una cámara o quedaban a menos de 1 m se subieron hasta que su base quedara a
6,5 m (sección 10.1 de la especificación): C: 075, 134, 182, 205, 288, A: 119, 120, 151, 248, 251, B: 126, 145, 181, 283.

| Cámara | Yaw / pitch inicial | Puestos (inicial) | Yaw / pitch ajustado | Puestos (ajustado) |
|---|---|---|---|---|
| CamaraVigilancia_A | 48.5° / -13.9° | 170 | 23.5° / -35.0° | 203 |
| CamaraVigilancia_B | -27.0° / -17.2° | 193 | -9.0° / -31.0° | 233 |
| CamaraVigilancia_C | 132.9° / -14.5° | 273 | 145.9° / -19.0° | 301 |

Troncos dentro del cuadro a menos de 5 m del lente (cruzan la imagen como franjas verticales):

- CamaraVigilancia_A: Arbol_248 (187 cm)
- CamaraVigilancia_B: Arbol_283 (247 cm)
- CamaraVigilancia_C: ninguno

**Unión:** 340 de 340 puestos los ve al menos una cámara; 0 no los ve ninguna.

## Puestos por cámara y módulo

| Módulo | CamaraVigilancia_A | CamaraVigilancia_B | CamaraVigilancia_C | Ninguna |
|---|---|---|---|---|
| Sencillo_N | 25/26 | 7/26 | 9/26 | 0 |
| Doble_1_N | 22/24 | 9/24 | 21/24 | 0 |
| Doble_1_S | 12/24 | 9/24 | 22/24 | 0 |
| Doble_2_N | 17/24 | 9/24 | 24/24 | 0 |
| Doble_2_S | 23/24 | 11/24 | 24/24 | 0 |
| Doble_3_N | 22/24 | 18/24 | 24/24 | 0 |
| Doble_3_S | 19/24 | 19/24 | 24/24 | 0 |
| Doble_4_N | 16/24 | 21/24 | 24/24 | 0 |
| Doble_4_S | 14/24 | 23/24 | 23/24 | 0 |
| Doble_5_N | 11/24 | 24/24 | 22/24 | 0 |
| Doble_5_S | 9/24 | 24/24 | 22/24 | 0 |
| Doble_6_N | 6/24 | 24/24 | 21/24 | 0 |
| Doble_6_S | 5/24 | 21/24 | 20/24 | 0 |
| Sencillo_S | 2/26 | 14/26 | 21/26 | 0 |

## Listas (números de Puesto_###)

- **CamaraVigilancia_A**: 2-26, 29-54, 67-91, 99-121, 125-146, 152-170, 179-194, 205-218, 232-242, 258-266, 285-290, 310-314, 339-340
- **CamaraVigilancia_B**: 20-26, 41-49, 63-71, 83-90, 98, 105-111, 119-122, 125-131, 136-146, 148-152, 157-171, 175-194, 196-290, 294-314, 327-340
- **CamaraVigilancia_C**: 1-9, 27-47, 51-72, 75-217, 219-240, 243-264, 267-287, 291-310, 315-335
- **Sin cobertura**: ninguno
