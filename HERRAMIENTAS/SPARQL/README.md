# SPARQL y Turtle

## sparql_ayuda.py

```powershell
python sparql_ayuda.py                       # busca el .ttl en la carpeta y en flaskr
python sparql_ayuda.py ejemplo\biblioteca.ttl  # para practicar
```

Al abrir enseña el **mapa del grafo**: clases, propiedades, a qué apunta cada una, idiomas y qué datos
faltan en algunos recursos. Lo que falta es lo que va en `OPTIONAL`.

En cualquier pregunta: `<` vuelve al menú, `q` sale y `?` enseña el mapa.

| Opción | Función |
|---|---|
| 1 | Buscar recursos con una condición y sacar sus datos. Es lo que cae en el examen. |
| 2 | Contar, sumar o hacer medias, por grupos y con `HAVING`. |
| 3 | Recursos a los que les falta un dato (`FILTER NOT EXISTS`). |
| 4 | Pegar una consulta, revisarla y ejecutarla. Termina con una línea que solo tenga `;`. |
| 5 | Ver el mapa. |
| 6 | Revisar las consultas de un `.py` o un `.rq`. |
| 7 | Recetas para DBpedia y Wikidata: productoras, personas y películas. |

La función que genera lleva las llaves dobles que exige un f-string. Si el enunciado dice que no se
modifique el resto del código, copia solo lo que va entre `f'''` y `'''`. Las consultas quedan guardadas
en `consultas_generadas.rq`.

Si una consulta no devuelve nada, dice qué condición la deja vacía.

### Sin preguntas

```powershell
python sparql_ayuda.py flaskr\sensors.ttl --clase iot:Sensor --parametro sensor_type=iot:hasType --probar sensor_type=Temperature --salida sensorUri=. --salida buildingName=iot:locatedIn/rdfs:label --salida "zoneName=iot:locatedIn/iot:hasZone/rdfs:label?" --funcion get_sensors_by_type
```

```powershell
python sparql_ayuda.py flaskr\directors.ttl --clase dbo:Person --parametro director_name=rdfs:label --probar "director_name=Christopher Nolan" --salida iri=. --salida birthDate=dbo:birthDate --salida "nationalityName=dbo:nationality/rdfs:label?" --funcion get_director_info --uno
```

En `--salida`, el punto es el propio recurso, la barra baja al siguiente y `?` al final lo hace opcional.
`--uno` devuelve `q[0]` y añade `LIMIT 1`.

### Revisar lo que ya has escrito

```powershell
python sparql_ayuda.py flaskr\directors.ttl --revisar flaskr\knowledge_graph.py --probar "director_name=Greta Gerwig"
```

Encuentra prefijos sin declarar, variables mal escritas, clases y propiedades que no están en el grafo,
idiomas que no existen, un `FILTER` fuera del `OPTIONAL`, un `GROUP BY` que falta y llaves mal puestas.
Que no avise no garantiza que la consulta responda al enunciado: mira también las filas.

### DBpedia o Wikidata

Para las productoras de Enero 2025, **Wikidata**: encuentra las seis. En DBpedia dos no aparecen con el
nombre del JSON y casi ninguna tiene el país. La receta busca por etiqueta y por alias, en inglés y en
`mul` (el código que usa Wikidata cuando el nombre es igual en todos los idiomas). Si un dato tiene
varios valores, `LIMIT 1` se queda con uno cualquiera.

## turtle_ayuda.py

```powershell
python turtle_ayuda.py
```

| Comando | Función |
|---|---|
| `contar g.ttl` | Triplas, sujetos, predicados, objetos, literales y blank nodes **distintos**. |
| `compactar g.ttl` | Agrupa con `;` y `,`, y mete los blank nodes en `[ ]`. |
| `triplas g.ttl` | Lo contrario: una tripla por línea. |
| `validar g.ttl` | Dice la línea del error y la causa probable. |
| `unir a.ttl b.ttl` | Junta dos grafos. Los blank nodes no se funden aunque se llamen igual. |
| `dibujar g.ttl` | El grafo en texto y en Mermaid. |
| `tabla d.csv --clase schema:Movie --id titulo --recurso director=schema:Person --idioma es` | Tabla a Turtle. |

En el menú se puede pegar el texto en lugar de dar un fichero. Con `-o` se guarda el resultado.
Las propiedades que propone para una tabla son una sugerencia: lo que no reconoce va a `ex:`.
