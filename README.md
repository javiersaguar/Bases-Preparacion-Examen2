# Bases de datos no relacionales: segunda parte

- [`HERRAMIENTAS`](HERRAMIENTAS): asistentes de terminal para resolver los ejercicios.
- [`PRACTICAS`](PRACTICAS): prácticas 3 (SPARQL), 4 (ODM y SPARQL) y 5 (concurrencia), y ejercicio 8 (las dos cosas).
- [`EXAMENES`](EXAMENES): enunciados y código base de enero 2025, enero 2026 y julio 2026, y teoría.

## Herramientas

Asistentes de terminal para los ejercicios de **SPARQL / datos enlazados** y **concurrencia**.
Siguen el mismo estilo que los de MongoDB, ODM y XML de la primera parte.

| Carpeta | Programa | Para qué |
|---|---|---|
| `HERRAMIENTAS/SPARQL` | `sparql_ayuda.py` | Lee el `.ttl`, construye la consulta con preguntas, la prueba y escribe la función de Python. También revisa consultas ya escritas y tiene recetas para DBpedia y Wikidata. |
| `HERRAMIENTAS/SPARQL` | `turtle_ayuda.py` | Teoría de RDF: contar elementos, compactar, tabla a Turtle, unir, validar y dibujar. |
| `HERRAMIENTAS/CONCURRENCIA` | `monitor_ayuda.py` | Modifica `GestorEventos` según el enunciado, con los nombres de tu práctica. Incluye 10 monitores resueltos. |
| `HERRAMIENTAS/CONCURRENCIA` | `comprobar_monitor.py` | Busca fallos en un monitor y lo prueba con hebras. Avisa si el programa se cuelga. |

## Preparación

Python 3.9 o posterior. Solo SPARQL y Turtle necesitan una biblioteca:

```powershell
python -m pip install "rdflib>=7.0.0"
```

Hazlo antes del examen por si no hay internet. No separes los ficheros de una misma carpeta:
se usan entre ellos.

## Qué usar en cada examen

Los comandos de SPARQL se lanzan desde `codigo base` y los de `GestorEventos.py`, desde la práctica 5.
Cambia `H` por la ruta de `HERRAMIENTAS`.

| Examen | Ejercicio | Comando |
|---|---|---|
| Enero 2025 | 2. Productoras (internet) | `python H\SPARQL\sparql_ayuda.py --online` |
| Enero 2025 | 3. IRIs repetidas | `python H\CONCURRENCIA\monitor_ayuda.py --ver iris` |
| Enero 2026 | 2. Directores | `python H\SPARQL\sparql_ayuda.py flaskr\directors.ttl` |
| Enero 2026 | 3. Evento AVISO | `python H\CONCURRENCIA\monitor_ayuda.py --base GestorEventos.py --aviso` |
| Julio 2026 | 2. Sensores | `python H\SPARQL\sparql_ayuda.py flaskr\sensors.ttl` |
| Julio 2026 | 3. Pendientes y prioridad | `python H\CONCURRENCIA\monitor_ayuda.py --base GestorEventos.py --pendientes --prioridad` |
| Teoría 2022-2023 | Contar, compactar, unir, tabla a RDF | `python H\SPARQL\turtle_ayuda.py` |
| Teoría 2023 | Puente con `bloquearNorte` | `python H\CONCURRENCIA\monitor_ayuda.py --ver puente` |

### Tres trampas de los códigos base

- **Enero 2025.** Wikidata rechaza ahora las peticiones sin `User-Agent`, y el `sparql.py` del examen no
  lo envía: falla con `JSONDecodeError`. La cabecera tiene que ser
  `headers={'Accept': f, 'User-Agent': 'BDNR-Practica/1.0'}`.
- **Enero 2026.** `sparql.py` busca el grafo desde la raíz y `knowledge_graph.py` busca `seeders` dentro
  de `flaskr`, así que no arranca desde ninguna carpeta. Desde la raíz:
  `Copy-Item -Recurse flaskr\seeders seeders` y después `python flaskr\knowledge_graph.py`.
- **Enero 2026.** El enunciado habla de la nacionalidad «en español», pero el grafo solo tiene etiquetas
  en inglés. Con `FILTER(LANG(?x) = "es")` sale siempre vacía.

`sparql_ayuda.py --revisar flaskr\knowledge_graph.py flaskr\directors.ttl` avisa de las tres.

## Pruebas

```powershell
cd HERRAMIENTAS
python -m unittest discover -s tests
```

Tardan unos 15 segundos. No usan internet. El grafo de `SPARQL/ejemplo` es inventado.
