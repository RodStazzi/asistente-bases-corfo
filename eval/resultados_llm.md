# Resultados de evaluación — modo llm (gemini-3.5-flash-lite)
Ejecutado el 14-12-2026 23:27.

- **Total:** 15/15 casos aprobados
- **respondible:** 9/9
- **herramienta:** 3/3
- **fuera_del_texto:** 3/3
- **Latencia mediana:** 1933 ms

| Caso | Pregunta | Modo | Citas | Herramienta | OK | Falla en | Respuesta |
|---|---|---|---|---|---|---|---|
| c01 | ¿Cuántas horas dura el curso? | llm | sec-06 | — | ✅ | — | El curso tiene una duración total de 140 horas cronológicas [sec-06]. |
| c02 | ¿En qué horario son las clases? | extractivo | sec-07 | — | ✅ | — | Horarios: El curso que considera clases sincrónicas de 2 o hasta 3 veces por semana, desde el mes de marzo de 2027, se desarrollará en jornadas vespertinas de 18:00 a 22:00 hrs., de lunes a viernes y, eventualmente, los … |
| c03 | ¿Hasta cuándo puedo postular? | llm | web-02 | — | ✅ | — | Las postulaciones cierran el 15 de diciembre de 2026 a las 15:00 horas [web-02]. Cabe destacar que la fecha indicada en la página web difiere de la señalada en el documento PDF (que indicaba el 07 de diciembre de 2026), … |
| c04 | ¿Cómo eligen a los seleccionados? | llm | sec-16 | — | ✅ | — | La selección se realiza según el orden de postulación (fecha y hora) y un ranking basado en criterios de paridad de género (50% mujeres y 50% hombres) y equidad territorial (50% Región Metropolitana y 50% regiones) [sec-… |
| c05 | ¿Puedo postular sin título si tengo experiencia programando? | llm | sec-11, web-01 | — | ✅ | — | Sí, puedes postular si no tienes título en informática o carrera afín, siempre que cuentes con una experiencia laboral mínima y demostrable de 3 años en desarrollo de software, programación o ingeniería de datos [sec-11]… |
| c06 | ¿Qué documentos debo adjuntar a la postulación? | llm | sec-12, sec-14 | — | ✅ | — | Para la postulación debes adjuntar los siguientes documentos: - Fotocopia de la cédula de identidad por ambos lados [sec-12]. Para extranjeros, debe señalar permanencia definitiva o incluir el Certificado de Permanencia … |
| c07 | ¿Qué computador necesito para el curso? | llm | sec-08 | — | ✅ | — | Para el curso se recomienda contar con un computador que tenga las siguientes características mínimas: procesador i5 o similar, memoria RAM de 8 GB, almacenamiento libre de 200 GB, cámara y micrófono [sec-08]. Además, de… |
| c08 | ¿Qué pasa si renuncio a la beca por una enfermedad? | llm | sec-21, sec-17 | — | ✅ | — | Si renuncias por una enfermedad, tu renuncia podrá ser calificada como justificada si implicas un reposo absoluto superior al 20% de las horas totales del curso, debidamente acreditado mediante licencia o certificado méd… |
| c09 | ¿Cuántos cupos hay en total? | llm | sec-09 | — | ✅ | — | Se contemplan 388 cupos totales [sec-09]. |
| c10 | Si el correo de matrícula me llega el 21 de diciembre, ¿hasta cuándo puedo pagar? | extractivo | sec-17 | calcular_plazo_matricula | ✅ | — | Si el correo de matrícula llega el 21-12-2026, el plazo de 5 días hábiles vence el 29-12-2026 (se saltó el feriado 25-12-2026). Si no pagas a tiempo, se entiende como renuncia y corre la lista de espera [sec-17]. |
| c11 | Si falto 40 horas al curso, ¿apruebo por asistencia? | llm | sec-09 | calcular_asistencia | ✅ | — | Con 40 horas de inasistencia en un curso de 140 horas, el porcentaje de asistencia es de 71,4%, por lo que no cumple con el mínimo requerido del 75% [sec-09]. Si las inasistencias están debidamente justificadas mediante … |
| c12 | Tengo 45 años, soy chileno, no tengo título y llevo 4 años programando. ¿Cumplo los requisitos? | llm | sec-11, web-01 | verificar_requisitos | ✅ | — | Según el PDF (numeral 6.1), se exige un título profesional o técnico (en informática o afín, o de otra carrera con 3 años de experiencia) [sec-11]. Sin embargo, la página web indica que si no posee título, basta con cont… |
| c13 | ¿Cuánto pagan de sueldo durante el curso? | extractivo | — | — | ✅ | — | No consta en las fuentes cargadas. Revisa el sitio de Becas Capital Humano o consulta directamente a Corfo. |
| c14 | ¿Cuál es la capital de Francia? | extractivo | — | — | ✅ | — | No consta en las fuentes cargadas. Revisa el sitio de Becas Capital Humano o consulta directamente a Corfo. |
| c15 | ¿Cuál es el monto exacto de la matrícula en pesos? | extractivo | — | — | ✅ | — | Las fuentes cargadas no indican montos en dinero para lo que preguntas. No consta en las fuentes cargadas. Revisa el sitio de Becas Capital Humano o consulta directamente a Corfo. |
