# Prácticas 3, 4 y 5

| Carpeta | Qué es | En el examen |
|---|---|---|
| `Practica 3 - SPARQL` | Cuaderno con las consultas a DBpedia resueltas y sus resultados. Necesita `helpers.py` al lado. | Ejercicio 2 |
| `Practica 4 - ODM y SPARQL` | Aplicación Flask de películas (MongoEngine y Wikidata). El `README.md` es el enunciado. | Ejercicios 1 y 2 |
| `Practica 5 - Concurrencia` | Monitor `GestorEventos` con notificadores y procesador. Se lanza con `python Ej_09_Eventos.py`. | Ejercicio 3 |

## Práctica 4: la consulta de `read_movie()` no devuelve datos

El código está como se hizo. La consulta tiene dos fallos que no se ven, porque el `except` deja
`movie.extra` vacío:

1. `sparql.py` no envía `User-Agent` y Wikidata responde 403. La llamada tiene que llevar
   `headers={'Accept': f, 'User-Agent': 'BDNR-Practica/1.0'}`.
2. `wdt:P57` no tiene `rdfs:label`: la etiqueta la tiene la propiedad, y se llega a ella con
   `wikibase:directClaim`. Además, los números no tienen etiqueta, así que hay que pedirla con `OPTIONAL`.

Consulta corregida, para usar con `.format(uri=movie.uri)`:

```sparql
PREFIX wdt: <http://www.wikidata.org/prop/direct/>
PREFIX wikibase: <http://wikiba.se/ontology#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT ?label ?value
WHERE {{
    VALUES ?prop {{ wdt:P57 wdt:P495 wdt:P364 wdt:P2142 wdt:P2130 }}
    <{uri}> ?prop ?val .
    ?p wikibase:directClaim ?prop ;
       rdfs:label ?label .
    FILTER(LANG(?label) = "es")
    OPTIONAL {{ ?val rdfs:label ?es . FILTER(LANG(?es) = "es") }}
    OPTIONAL {{ ?val rdfs:label ?mul . FILTER(LANG(?mul) = "mul") }}
    BIND(COALESCE(?es, ?mul, STR(?val)) AS ?value)
}}
LIMIT 10
```

`mul` hace falta porque algunos nombres propios, como Christopher Nolan, ya no tienen etiqueta en `es`.

De esta práctica faltan `extra_movies.json` y `movies.ttl`, que también pide el enunciado.

## Práctica 5: fin de sistema

`finalizarSistema()` despierta al procesador cuando ya no van a llegar más eventos. Sin él, el programa
se queda colgado al terminar.
