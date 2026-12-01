# Cobertura de las cámaras de vigilancia

Generado por `Scripts/cobertura_camaras.py`. Modelo: el de cada cámara (`pipeline/modelo_camara.py`: FOV,
centro óptico y lente de la imagen final). A y C tienen la pose calibrada de las cámaras reales 1 y 3
(`pipeline/camaras_reales.json`) y no se mueven; B, que no existe en el lote real, se apunta a lo que no ven
A y C. Un puesto cuenta como cubierto si ≥ 3 de 5 puntos de una moto a 55 cm de altura están en la imagen y
no los tapan copas (elipsoides al 85 % del radio medido en las mallas), troncos ni la caseta. Es una
aproximación: el follaje real deja ver entre las hojas.

| Cámara | Yaw / pitch inicial | Puestos (inicial) | Yaw / pitch ajustado | Puestos (ajustado) |
|---|---|---|---|---|
| CamaraVigilancia_A | 30.2° / -15.7° | 210 | 52.3° / -33.961° | 210 |
| CamaraVigilancia_B | -30.5° / -24.5° | 195 | -52.5° / -30.0° | 213 |
| CamaraVigilancia_C | 152.9° / -14.8° | 206 | 148.1° / -20.154° | 206 |

Troncos dentro del cuadro a menos de 5 m del lente (cruzan la imagen como franjas verticales):

- CamaraVigilancia_A: ninguno
- CamaraVigilancia_B: ninguno
- CamaraVigilancia_C: ninguno

**Unión:** 364 de 364 puestos los ve al menos una cámara; 0 no los ve ninguna.

## Puestos por cámara y módulo

| Módulo | CamaraVigilancia_A | CamaraVigilancia_B | CamaraVigilancia_C | Ninguna |
|---|---|---|---|---|
| Sencillo_N | 0/26 | 26/26 | 0/26 | 0 |
| Doble_1_N | 0/26 | 26/26 | 0/26 | 0 |
| Doble_1_S | 0/26 | 26/26 | 0/26 | 0 |
| Doble_2_N | 0/26 | 26/26 | 21/26 | 0 |
| Doble_2_S | 2/26 | 26/26 | 23/26 | 0 |
| Doble_3_N | 22/26 | 26/26 | 26/26 | 0 |
| Doble_3_S | 24/26 | 26/26 | 26/26 | 0 |
| Doble_4_N | 24/26 | 20/26 | 23/26 | 0 |
| Doble_4_S | 24/26 | 11/26 | 21/26 | 0 |
| Doble_5_N | 24/26 | 0/26 | 18/26 | 0 |
| Doble_5_S | 24/26 | 0/26 | 16/26 | 0 |
| Doble_6_N | 23/26 | 0/26 | 13/26 | 0 |
| Doble_6_S | 22/26 | 0/26 | 11/26 | 0 |
| Sencillo_S | 21/26 | 0/26 | 8/26 | 0 |

## Listas (números de Puesto_###)

- **CamaraVigilancia_A**: 109-110, 133-154, 159-182, 185-208, 211-234, 237-260, 263-286, 290-312, 317-338, 344-364
- **CamaraVigilancia_B**: 1-202, 212-222
- **CamaraVigilancia_C**: 79-99, 105-127, 131-205, 209-229, 235-252, 261-276, 287-299, 313-323, 339-346
- **Sin cobertura**: ninguno
