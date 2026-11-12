---
name: objetivo-puestos-libres
description: El objetivo real del proyecto es saber en todo momento cuántos puestos hay libres y dónde; la etapa ya existe en pipeline/puestos.py, medida el 2026-11-02
metadata:
  node_type: memory
  type: project
  originSessionId: 94071e0d-29b7-40ab-970b-b4838730bf49
  modified: 2026-11-02T16:37:55.249Z
---

Camilo aclaró el 2026-11-02 que el trabajo de visión computacional debe decir en todo momento cuántos puestos hay libres, su ubicación y cuántas motos hay, juntando las 3 cámaras. El detector de [[dataset-primera-tanda]] solo da cajas por imagen; la etapa de puestos va encima y no necesita reentrenar ni generar imágenes.

**Why:** ese es el entregable que evalúa el trabajo; el mAP del detector solo es un medio. Con [[sin-fotos-reales]], todo lo medido es sobre imágenes sintéticas.

**How to apply:** el método, los resultados y los límites están en la sección "Puestos libres" de `CLAUDE.md`. El 2026-11-02 se subió a la rama `fase-7-puestos-libres` (`2ceefcc`), todavía sin fusionar en `main` al escribir esto: comprobar antes de darlo por fusionado. El conjunto de prueba ya se midió dos veces (la segunda, con la regla de oscuridad): cualquier cambio futuro debe elegirse en validación.

2026-11-12: con el modelo nuevo de A y C se volvió a aprender `pesos_puestos.json` (Camilo lo aprobó) y se midió la prueba del dataset nuevo: 95,55 % decidiendo en los 278 puestos vistos, 7,87 % sin confirmar, libre 98,05 %, ocupado 98,20 %. La prueba se corrió dos veces ese día, pero la segunda solo cambió cómo se cuentan las motos fuera de puesto (ahora solo las que ve alguna cámara), no la decisión por puesto. Lo de 3 cámaras quedó en `runs/puestos/v1_3camaras/`.
