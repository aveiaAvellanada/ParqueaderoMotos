---
name: sin-fotos-reales
description: Grabaciones reales de las cámaras 1 y 3 (grabacionesReales/, 2026-11-10); modelo real, calibración y puestos libres reales hechos ese día
metadata:
  node_type: memory
  type: project
  originSessionId: 94071e0d-29b7-40ab-970b-b4838730bf49
  modified: 2026-11-12T20:56:32.498Z
---

Hasta el 2026-11-01 Camilo había dicho que no habría fotos reales ("no se puede, solo con esto"). El 2026-11-10 consiguió grabaciones de las cámaras reales 1 y 3 (no hay cámara 2 por ahora) y las dejó en `grabacionesReales/`. Son 6 clips: `cam1 (1..3).mp4` y `cam3 (1..3).mp4`, del lunes 2026-11-09 a las 07:00, 10:00 y 13:00, en HEVC 2560×1440 a 8-12 fps. Pesan unos 90 MB, no están en el `.gitignore` y no deben ir a git.

Al compararlas se ve que la cámara real 1 equivale a la cámara sintética A y la 3 a la C.

Entre el 11 % y el 29 % de los cuadros salen grises, en ráfagas de unos 50, al decodificarlos con OpenCV. Leer el video de corrido funciona; saltar a un cuadro concreto con seek falla. Muestras buenas, predicciones y comparaciones en `runs/reales/`.

Resultado con el modelo final sobre esos cuadros:
- **Cámara 1:** casi no ve motos; a las 10:00 encuentra 4 seguras de unas 60.
- **Cámara 3:** algo mejor; con el lote casi vacío encuentra 7 de unas 10.
- **YOLO26s de COCO** (clase moto), sin entrenar aquí, encuentra más motos en la cámara 1.

Etiquetado sin trabajo manual (2026-11-10, a pedido de Camilo: "no lo vamos a hacer manual"). `pipeline/etiquetar_reales.py` usa tres maestros:
- YOLO26x de COCO,
- RT-DETR-X a 640,
- YOLOE-26x con la palabra "motorcycle".

Los tres trabajan por pedazos y se cruzan con una votación en el tiempo. Pesos en `runs/pesos/`. Salieron 357 cuadros en `dataset/reales_auto/`.

`pipeline/entrenar_reales.py` entrena con copias a 1280×720 (a 2560×1440 se llenan los 16 GB de RAM) y mezcla 300 imágenes sintéticas de noche, transición y lluvia. El modelo `runs/reales/reales_v1/weights/best.pt` sacó mAP50 0,947 en los clips de las 13:00, que no se usaron para entrenar, frente a 0,478 del modelo final sintético. Esa nota se mide contra etiquetas de los maestros, no contra una verdad revisada.

El 2026-11-12 se midió en esos mismos cuadros el modelo sintético nuevo (de A y C, con el simulador igual al lote real), que no vio ninguna imagen real. Sacó mAP50 0,823, contra 0,478 del de 3 cámaras. Informe: `Modelo_grabaciones_reales.pdf`, en la raíz. Ese día también se probó la ocupación sin modelos que pidió el profesor ([[ocupacion-sin-modelo]]).

También el 2026-11-12, a pedido de Camilo ("el de viejos ya no es útil"), se entrenó `runs/reales/reales_v2` partiendo del modelo sintético nuevo. Sacó mAP50 0,931 contra 0,947 de `reales_v1`: prácticamente empatados. Tiene más precisión (0,969) y algo menos de recall (0,874). `vigilar_reales.py` sigue usando `reales_v1`. La guía de estudio para la sustentación (`Guia_estudio_sustentacion.pdf`, en la raíz) ya lo incluye.

SAM 3 todavía no está conectado: sus pesos exigen que Camilo pida acceso en Hugging Face.

Calibración y puestos (2026-11-10): `calibrar_reales.py` (11 parámetros, topes numerados + filas + líneas Norte-Sur por LSD; cam1 2,0 px, cam3 1,4 px; las cámaras coinciden en el piso con 15 cm de mediana) → `camaras_reales.json`; `puestos_reales.py` (364 puestos reales, 278 vistos; regla explícita por votos porque los pesos sintéticos daban 38 ocupados con el lote lleno) y `vigilar_reales.py` (lecturas sincronizadas por la hora impresa). Detalle en CLAUDE.md, sección "Cámaras reales". Sin verdad revisada: los conteos no están medidos contra nada.

Falta: más grabaciones (de noche y de otros días), una verdad a mano de algunos cuadros para medir los puestos, y elegir el diseño del aviso (se mostraron las maquetas A/B/C, Camilo no ha elegido).

La salida final es un aviso en la entrada de la universidad que dice a los estudiantes en moto dónde hay puestos libres. Las imágenes llegarán en vivo, una cada 10 s; mientras tanto, por grabaciones enviadas por correo.

**Why:** se pasó de "solo sintético" a tener video real. Las métricas sintéticas (mAP50 0,987) no se trasladan a las cámaras reales: hay brecha de dominio.

**How to apply:** al reportar métricas, separar las de imágenes sintéticas de las de las cámaras reales. Pasos siguientes que tienen sentido:
- etiquetado automático, modelo real, calibración y lectura de puestos ya están hechos (2026-11-10; con commit en el PR #2 del 2026-11-12);
- lo siguiente: probar de noche, medir contra una verdad revisada y armar el aviso de la entrada.

Ver [[dataset-primera-tanda]] y [[objetivo-puestos-libres]].
