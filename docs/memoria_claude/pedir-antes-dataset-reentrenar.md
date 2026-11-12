---
name: pedir-antes-dataset-reentrenar
description: "Generar dataset, reentrenar y medir puestos solo cuando Camilo lo pide; todo lo demás del trabajo, seguido y sin pedir permiso"
metadata:
  node_type: memory
  type: feedback
  originSessionId: ce68f9e0-e15a-4155-8841-0eaca7f3f5e4
  modified: 2026-11-12T01:04:15.377Z
---

Mientras se igualaba el simulador al lote real (2026-11-11), Camilo dijo sobre "nuevo dataset, reentrenar y medir puestos": "esto no lo hagas, me avisas; en cambio, todo lo demás hazlo seguido sin pedir permiso".

**Why:** Esas tres tareas ocupan el equipo (la GPU y el editor) durante horas, y él decide cuándo correrlas. El resto del trabajo lo quiere hecho sin interrupciones.

**How to apply:**
- No lanzar `capturar_dataset.py` en serio, `cadena_final.ps1`, `entrenar.py` ni `evaluar_puestos.py`. Al terminar, decirle que hacen falta y con qué comando.
- Las mediciones, los renders de prueba, los cambios a los scripts y la reconstrucción del nivel se hacen seguido, sin preguntar.

Relacionado: [[simulador-igual-real]].
