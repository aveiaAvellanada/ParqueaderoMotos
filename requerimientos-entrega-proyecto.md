# Requerimientos y Guía de Entrega: Proyecto Final de Visión Artificial y Procesamiento de Lenguaje Natural

## 1. Descripción General del Proyecto

El proyecto final consiste en la integración de un módulo de **Procesamiento de Lenguaje Natural (PLN)** sobre el sistema de **Visión Computacional** desarrollado previamente durante el curso. El objetivo principal es lograr un sistema inteligente e interactivo capaz de comunicarse de forma bidireccional con el usuario mediante lenguaje hablado (oral) y escrito.

---

## 2. Componentes Obligatorios de la Entrega

### A. Módulo de Entrada de Audio (Speech-to-Text / Voz a Texto)
* **Captura de Voz**: El sistema debe recibir consultas habladas del usuario en tiempo real.
* **Hardware**: Se permite el uso del micrófono integrado de la laptop o un micrófono externo conectado al dispositivo.
* **Reconocimiento de Patrones**: Conversión de la señal analógica de audio (onda mecánica capturada por el micrófono) a datos digitales y texto (caracteres) utilizando algoritmos de reconocimiento de voz o modelos de PLN.

### B. Módulo de Procesamiento e Interpretación (PLN)
* **Procesamiento de Consultas**: El sistema debe interpretar la intención de la consulta realizada por el usuario.
* **Técnicas y Modelos**:
  * Implementación de técnicas de PLN como tokenización, eliminación de palabras de parada (stop words), lematización, agrupación por sinónimos, o integración con modelos de lenguaje (LLMs / diccionarios / NLTK / etc.).
  * Capacidad para consultar la base de conocimiento del sistema o interrogar la información proveniente del módulo de visión artificial.
* **Diversidad de Consultas**: Diseñar el sistema para responder a múltiples preguntas y escenarios curiosos o interesantes, superando respuestas binarias o limitadas.

### C. Módulo de Salida de Audio (Text-to-Speech / Texto a Audio)
* **Síntesis de Voz**: Transformación de la respuesta generada en texto a una señal de audio ejecutable.
* **Hardware**: Reproducción de la respuesta hablada a través de parlantes, baffles o altavoces integrados/externos.
* **Fluidez Bidireccional**: Garantizar una interacción continua donde el usuario pregunta por micrófono y el sistema responde verbalmente por parlantes.

### D. Integración con Visión Computacional
* **Continuidad**: El trabajo debe construirse sobre la base del proyecto previo de visión artificial (procesamiento de imágenes/video).
* **Sinergia**: Vincular las consultas de voz/texto con las capacidades de detección, clasificación o análisis visual que el sistema ya realiza.

---

## 3. Aspectos Técnicos y Tecnológicos

* **Lenguaje de Programación**: Python (recomendado por el desarrollo del curso).
* **Librerías y Herramientas**: Libertad de selección por parte de los estudiantes. Se pueden emplear librerías estándar o avanzadas de PLN y audio (como NLTK, SpeechRecognition, gTTS, pyttsx3, Whisper, entre otras).
* **Arquitectura del Sistema**: Estructura modular que conecte la captura de voz, el motor de visión/PLN y la síntesis de voz.

---

## 4. Plazos y Modalidad de Evaluación

* **Plazo de Desarrollo**: 15 días (dos semanas) a partir de la asignación del proyecto.
* **Fecha Límite / Cierre Académico**: Coincide con la última semana del periodo lectivo (primera semana de diciembre).
* **Modalidad de Entrega**:
  * **Demostración en Vivo**: Revisión funcional directa con el docente en clase.
  * **Prueba de Interacción**: Evaluación de la calidad del reconocimiento de voz, el procesamiento de la consulta y la reproducción de la respuesta por parlantes.
