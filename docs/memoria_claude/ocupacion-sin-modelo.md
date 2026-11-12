---
name: ocupacion-sin-modelo
description: "El profesor pidió el 2026-11-12 probar la ocupación sin modelos (homografía + lote limpio, OpenCV) en el video real; hecho ese día en pipeline/ocupacion_clasica.py, con el informe Ocupacion_sin_modelo.pdf"
metadata:
  node_type: memory
  type: project
  originSessionId: ce68f9e0-e15a-4155-8841-0eaca7f3f5e4
  modified: 2026-11-12T19:27:43.495Z
---

En la clase del 2026-11-12 el profesor dijo que la visión computacional no es solo modelos. Pidió probar en las grabaciones reales ([[sin-fotos-reales]]) lo siguiente:

- Corregir la perspectiva con una homografía (vista desde arriba).
- Parametrizar una vez los puestos.
- Marcar «algo encima» contra una imagen del lote limpio, sin reconocer motos, juntando las dos cámaras.

Quería verlo funcionar con pocas motos, ver por qué se desbarata con muchas y, a partir de ahí, pensar soluciones. Hizo hincapié en que no se aplique solo fuerza bruta.

Hecho el mismo día (commit en el PR #2 de `fase-8-demo`, 2026-11-12):

- `pipeline/ocupacion_clasica.py`, con salidas en `runs/clasica/`.
- El informe `Ocupacion_sin_modelo.pdf` en la raíz.

Funciona a las 13:00 si se descuenta la «sombra de perspectiva» de cada moto: 21 ocupados contra 18 del detector. A las 10:00, 105 puestos quedan tapados en las dos cámaras.

Ese mismo día, a pedido de Camilo, se probó juntarlo con el detector (`--juntar`). El sin modelo solo confirma libres; lo demás lo decide el detector. A las 13:00 los sin confirmar bajan de 59 a 36, y los 32 puestos que pasan a libre (sumando las dos horas) se revisaron a ojo y están bien. Para dar ocupados no sirve: de 24, solo 5 eran motos.

**Why:** el profesor quiere ver el potencial y los límites del procesamiento de imagen puro antes de seguir metiendo datos y modelos.

**How to apply:** las ideas que quedaron por probar están en el informe y en CLAUDE.md:

- Juntarlo con el detector: ya probado.
- Mirar solo dónde se apoyan las llantas.
- Un lote limpio por hora.

Antes de contar cualquiera de esas ideas como hecha, verificarlo.
