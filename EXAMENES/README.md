# Exámenes de la segunda parte

| Carpeta | Ejercicio 2 (SPARQL) | Ejercicio 3 (concurrencia) |
|---|---|---|
| `1 - Enero 2025 (Productoras, V1)` | Productoras en Wikidata o DBpedia | No encolar IRIs repetidas |
| `2 - Enero 2026 (Companias, V3)` | Directores en `directors.ttl` | Evento AVISO |
| `3 - Julio 2026 (Estaciones IoT, V4)` | Sensores en `sensors.ttl` | Pendientes y prioridad |
| `Teoria y problemas` | Teoría resuelta de 2021 a 2024 | Problemas de concurrencia de clase |

Cada examen práctico trae el enunciado y `codigo base`, sin resolver. El ejercicio 1 es de ODM.
Los comandos para cada uno están en el [README principal](../README.md).

## Errores en la teoría resuelta

- **Junio 2022, 1.5b.** Dice 5 objetos, pero son 7 distintos.
- **Julio 2023, 2.3.** `bloquearNorte` deja esperando a quien lo llama, en vez de impedir que entren los
  coches del norte. La solución correcta está en `HERRAMIENTAS/CONCURRENCIA/monitores/puente.py`.

Las preguntas de los exámenes de octubre son de la primera parte.
