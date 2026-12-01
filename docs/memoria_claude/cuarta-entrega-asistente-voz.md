---
name: cuarta-entrega-asistente-voz
description: "Cuarta y última entrega (PLN): asistente de voz en asistente_voz/, offline con lecturas guardadas y también como módulo del simulador; informe, manual y zip hechos el 2026-11-30 en Entrega_4/"
metadata:
  node_type: memory
  type: project
  originSessionId: e8c8d741-9acb-4479-baaf-07f63b3610f4
  modified: 2026-12-01T01:00:49.743Z
---

La cuarta y última entrega del curso es **procesamiento de lenguaje natural** sobre el mismo parqueadero (demo en vivo la primera semana de diciembre de 2026). El 2026-11-26 Camilo pidió algo **sencillo**: preguntar por voz y que responda por voz, con dos entradas y recomendación del mejor puesto desde cada una. Se hizo en `asistente_voz/`.

El 2026-11-30 Camilo aclaró que **lo que realmente buscaban es que sea un módulo del simulador**: la persona pregunta, se le recomienda un puesto, la moto entra a la escena de Unreal, el modelo de la tercera entrega lo ve ocupado (o sin confirmar) y a la siguiente persona ya no se le ofrece. Por eso hay dos modos: lecturas guardadas (`Iniciar.bat`, portátil sin internet ni GPU) y simulador (`AbrirAsistenteSimulador.bat`, en el equipo con Unreal).

Ese mismo día se terminaron los entregables en `Entrega_4/`: informe (41 páginas), manual de usuario (20 páginas) y `parqueadero-motos-entrega4.zip` (scripts, no el proyecto completo, igual que en la tercera). Sin commit al terminar.

**Why:** hay cortes de luz y de conexión en la ciudad, así que el modo de lecturas guardadas debe seguir funcionando solo; el modo simulador es el que muestra la integración con visión.

**How to apply:**
- Mantener los dos modos; no quitar el offline.
- La entrada 2 la corrigió Camilo: va de la orilla de abajo del pasillo 6 a la de arriba del pasillo 7, no es solo un pasillo.
- Las cifras del modo offline salen de las lecturas reales de 07:01, 10:01 y 13:01. Ver [[sin-fotos-reales]] y [[objetivo-puestos-libres]].
- Nada de los entregables puede mencionar a Claude. Ver [[feedback-sin-mencion-claude]].
