---
name: simulador-igual-real
description: "El simulador se igualó al lote real (cámaras A/C = reales 1/3, pintura, piso, topes, fondo, procesado de cámara) el 2026-11-11; el dataset y el modelo final quedaron desactualizados"
metadata:
  node_type: memory
  type: project
  originSessionId: ce68f9e0-e15a-4155-8841-0eaca7f3f5e4
  modified: 2026-11-12T01:04:10.634Z
---

El 2026-11-11 el simulador de Unreal se igualó al video real de las cámaras 1 y 3. Quedó en la rama `fase-8-demo`, con commit el 2026-11-12 en el PR #2 hacia `main`:

- Las cámaras A y C son las reales 1 y 3.
- Se igualaron el plano de 364 puestos, la pintura y su desgaste medido (`desgaste_lineas.py`), el tono del piso (`piso_lote.py`) y los topes de 10 cm con su perfil.
- Se agregaron el fondo real (`generar_fondo_real.py`) y las sombras del Este (`sombras_este.py`).
- `aspecto_camara.py` cambió: `BALANCE`, `CROMA_MAX_LUZ` y `CROMA_SIGMA` por cámara.

El detalle está en CLAUDE.md, sección "Simulador igual al lote real".

**Why:** Camilo quiere que el simulador y el lote real sean "exactamente iguales en lo posible". Si hace falta, se genera un dataset nuevo y se reentrena.

**How to apply:**
- El dataset `motos_yolo` y `runs/motos/final` son de antes de estos cambios: [[dataset-primera-tanda]] ya no describe el simulador actual.
- No hay que seguir desde la semilla 1001: hay que capturar un dataset nuevo entero, reentrenar y volver a medir los puestos. Eso se hace solo cuando Camilo lo pida ([[pedir-antes-dataset-reentrenar]]).
- Para comparar con el video:
  1. Una toma cruda en el lienzo, pasada por `aspecto_camara.degradar`.
  2. Guardar los bytes del JPEG tal cual, porque `cv2.imwrite` les pone 4:2:0 y les quita el color a las líneas finas.
  3. Medir en los mismos puntos del lote, con `modelo_camara`.
- Lo que queda distinto:
  - A las 07:00 cada cámara real balancea distinto.
  - Las líneas al sol de la mañana salen más frías en el simulador.
  - De noche no hay video para comparar.
