---
name: dataset-primera-tanda
description: "Dataset sintético completo (3000 imágenes, semillas 1-1000) y modelo final entrenado el 2026-11-02; cómo ampliarlo sin repetir semillas"
metadata:
  node_type: memory
  type: project
  originSessionId: 94071e0d-29b7-40ab-970b-b4838730bf49
  modified: 2026-11-02T15:36:28.431Z
---

Dataset terminado el 2026-11-02: 1000 escenas (semillas 1 a 1000), 3000 imágenes, 341.661 cajas en `dataset/crudo`; armado en `dataset/motos_yolo`. Modelo final en `runs/motos/final/weights/best.pt`: mAP50 0,987 y mAP50-95 0,843 en prueba sintética.

2026-11-12: con el simulador igual al lote real se capturó un dataset nuevo solo de A y C (1000 escenas, semillas 1-1000, 2000 imágenes) y se entrenó un modelo nuevo en `runs/motos/final`: mAP50 0,990 y mAP50-95 0,897 en prueba sintética. El de 3 cámaras quedó en `dataset/v1_3camaras` y `runs/motos/final_v1_3camaras`; la Release `modelo-final-v1` es ese, el viejo. Falta medir el modelo nuevo en el video real y volver a aprender `pesos_puestos.json`, y las dos cosas las decide Camilo ([[pedir-antes-dataset-reentrenar]]).

Todo el trabajo se fusionó en `main` el 2026-11-02 (commit `1ad48a5`, pull request #1). `runs/` y `dataset/` no van en git; `best.pt` y `motos_yolo.tar` tienen copia en la Release `modelo-final-v1` de GitHub (subida y comparada por SHA-256 el 2026-11-02).

**Why:** Camilo pidió las otras 2000 y entrenar el total; repetir semillas duplicaría escenas.

**How to apply:** para ampliar el dataset, seguir desde la semilla 1001. Antes de hacer commit, preguntarle a Camilo. A Camilo le preocupa la temperatura de la GPU: la captura llegó a 87 °C, por encima de su objetivo de 83 °C, con ventilador en automático (66-68 %). Al acabar una captura, apagar "Visor en tiempo real" porque el visor sigue a 97 % sin capturar (`capturar_dataset.py` lo reactiva al empezar). Ver [[unreal-mcp-particularidades]].
