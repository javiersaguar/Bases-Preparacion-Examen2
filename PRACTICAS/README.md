# Prácticas 3, 4 y 5 y ejercicio 8

| Carpeta | Qué es | En el examen |
|---|---|---|
| `Practica 3 - SPARQL` | Cuaderno con las consultas a DBpedia resueltas y sus resultados. Necesita `helpers.py` al lado. | Ejercicio 2 |
| `Practica 4 - ODM y SPARQL` | Aplicación Flask de películas (MongoEngine y Wikidata). El `README.md` es el enunciado. | Ejercicios 1 y 2 |
| `Practica 5 - Concurrencia` | Monitor `GestorEventos` con notificadores y procesador. Se lanza con `python Ej_09_Eventos.py`. | Ejercicio 3 |
| `Ejercicio 8 - SPARQL y concurrencia` | Un gestor reparte IRIs de Wikidata entre 24 *workers*, que descargan los grafos, y los une en `movies.ttl`. Se lanza con `python Ej_08_grafo_ttl.py`. | Ejercicios 2 y 3 |

## Práctica 4: la consulta de `read_movie()`

La primera versión no devolvía datos y no se notaba, porque el `except` deja `movie.extra` vacío.
Ya está corregida. Tenía dos fallos que conviene recordar para el examen:

1. `sparql.py` no enviaba `User-Agent` y Wikidata respondía 403.
2. `wdt:P57` no tiene `rdfs:label`: la etiqueta la tiene la propiedad, y se llega a ella con
   `wikibase:directClaim`. Además, los números no tienen etiqueta, así que hay que pedirla con `OPTIONAL`.

`mul` hace falta porque algunos nombres propios, como Christopher Nolan, ya no tienen etiqueta en `es`.

De esta práctica faltan `extra_movies.json` y el `movies.ttl` que también pide el enunciado. El `movies.ttl`
del ejercicio 8 es otro fichero.

## Práctica 5: fin de sistema

`finalizarSistema()` despierta al procesador cuando ya no van a llegar más eventos. Sin él, el programa
se queda colgado al terminar.

## Ejercicio 8: SPARQL y concurrencia

Necesita `rdflib` e internet. `movies.ttl` ya está generado, con las 24 películas de `uris_wikidata.tsv`,
y sirve para practicar consultas sin conexión:

```powershell
python ..\..\HERRAMIENTAS\SPARQL\sparql_ayuda.py movies.ttl
```

`Ej_08_grafo_ttl.py` y `Secuencial.py` sobrescriben `movies.ttl`. `Secuencial.py` lo deja solo con las 2
películas de `pocos_uris_wikidata.tsv`. Para recuperar el original: `git checkout movies.ttl`.

El código está como se hizo. `movies.ttl` se genera bien, pero el monitor tiene dos fallos:

1. **No termina.** Cuando ya no quedan grafos, el gestor espera 60 segundos y `get_graph()` pone
   `__estado = True` sin despertar a nadie. Después, `finish()` ve que ya está a `True` y no hace el
   `notify_all()`, así que los *workers* se quedan bloqueados en `get_iri()`. Hay que cerrarlo con Ctrl+C.
2. **Puede perder grafos.** `__terminadas` usa como clave el nombre del *worker*. Si uno entrega dos grafos
   antes de que el gestor recoja el primero, el segundo lo borra. La clave tendría que ser el IRI.
