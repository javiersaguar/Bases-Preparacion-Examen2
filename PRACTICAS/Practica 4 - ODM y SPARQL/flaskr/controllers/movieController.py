from models import Movie
from models import Review
from sparql import query
from flask import g, request
import mongoengine as db
from datetime import datetime
import sys


def read_movies():
    print("Reading movies...")
    movies = Movie.objects()
    print(movies)
    
    return movies

def read_movies_by_filter(title, genre, director):
    #Completar la función
    print("Filtrando películas...")
    if title:
        return Movie.objects(title__icontains=title)
    elif genre:
        return Movie.objects(genres__icontains=genre)
    elif director:
        return Movie.objects(director__icontains=director)
    else:
        #Si no hay filtros devolvemos todas
        return Movie.objects()
    


def read_movie(slug):
    print("Reading movie...", slug)
    #Completar la función 
    # a)Primero buscamos la película en nuestra base de datos
    movie = Movie.objects(slug=slug).first()

    # b) Si la película existe, intentamos enriquecerla con datos de Wikidata
    if movie:
        try:
            #Consulta SPARQL
            sparql_query = '''
            PREFIX wdt: <http://www.wikidata.org/prop/direct/>
            PREFIX wikibase: <http://wikiba.se/ontology#>
            PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
            SELECT ?label ?value
            WHERE {{
                #Pedimos 5 propiedades específicas
                VALUES ?prop {{
                    wdt:P57         #Director
                    wdt:P495        #País de origen
                    wdt:P364        #Idioma original
                    wdt:P2142       #Recaudación (Box Office)
                    wdt:P2130       #Coste  (Presupuesto)
                }}
                <{uri}> ?prop ?val .

                #wdt:P57 no tiene label: lo tiene la propiedad, y se llega a ella con directClaim
                ?p wikibase:directClaim ?prop ;
                   rdfs:label ?label .
                FILTER(LANG(?label) = "es")

                #Nombre del valor en español o, si no lo hay, en "mul" (común a todos los idiomas).
                #Los números no tienen label, por eso es OPTIONAL y se devuelve el propio valor
                OPTIONAL {{ ?val rdfs:label ?es . FILTER(LANG(?es) = "es") }}
                OPTIONAL {{ ?val rdfs:label ?mul . FILTER(LANG(?mul) = "mul") }}
                BIND(COALESCE(?es, ?mul, STR(?val)) AS ?value)
            }}
            LIMIT 10
            '''.format(uri=movie.uri)    

            #Ejecución de al consulta 
            results = query(sparql_query)

            #Guardamos el resultado en el campo 'extra' que definiriamos en models.py
            movie.extra = results

        except Exception as e:        
            #Si falla Wikidata o no hay internet, no rompemos la app, solo imprimimos el error
            print(f"Error lanzado SPARQL:{e}", file=sys.stderr)
            movie.extra = []

    return movie


def create_review(movie_slug, user_id, username, comment, rating):
    print("Creating review...", movie_slug)
    #Completar la función
    movie = Movie.objects(slug=movie_slug).first()
    if movie:
        # b) Creamos el objeto Review embebido
        review = Review(
            user_id = user_id,
            username=username,
            rating=int(rating), # Aseguramos que sea entero
            comment=comment,
            date=datetime.utcnow()
        )
        # c) Añadimos la review a la lista de la película
        movie.reviews.append(review)
        
        # d) Recalculamos la nota media (ratings) de la película
        total_ratings = [r.rating for r in movie.reviews]
        if total_ratings:
            movie.ratings = sum(total_ratings) / len(total_ratings)
        
        # e) Guardamos en MongoDB
        movie.save()
        return movie

    return None 
