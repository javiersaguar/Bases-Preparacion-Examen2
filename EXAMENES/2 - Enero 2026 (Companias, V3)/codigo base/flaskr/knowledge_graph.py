import json
import time
from sparql import query

import json
import time
from sparql import query

def get_director_info(director_name) -> dict:
    """
    Ejercicio 2 (3 puntos): Obtener información completa del director
    
    Obtiene: IRI, fecha de nacimiento y nacionalidad (el nombre en español).
    Los nombres con los que se devuelven deben ser: 'iri', 'birthDate', 'nationalityName'.
    """
    txt = f'''
    Escriba aquí su consulta SPARQL. No modifique el resto del código.
    '''
    q = query(txt)
    return q[0] if q else None



# ============================================
# PRUEBAS. NO MODIFICAR ESTA SECCIÓN
# ============================================

print("=" * 80)
print("EJERCICIO 2: DIRECTORES CON SPARQL Y DBPEDIA")
print("=" * 80)

# Leer directores del fichero movie.json
with open('seeders/movie.json') as f:
    movies_data = json.load(f)
    directors_set = set()
    
    for movie in movies_data:
        if 'director' in movie and movie['director']:
            directors_set.add(movie['director'])
    
    directors = [{"name": d} for d in directors_set]

print(f"\nSe encontraron {len(directors)} directores únicos en movie.json\n")

# ============================================
# Información completa del director
# ============================================
print("=" * 80)
print("Información de directores")
print("=" * 80)

successful_directors = []

for director in directors:
    print(f"\nDirector: {director['name']}")
    
    info = get_director_info(director['name'])
    
    if not info:
        print("No se pudo encontrar información en DBpedia")
        continue
    
    print(f"    IRI: {info.get('iri', 'N/A')}")
    print(f"    Fecha de nacimiento: {info.get('birthDate', 'N/A')}")
    print(f"    Nacionalidad: {info.get('nationalityName', 'N/A')}")
    
    time.sleep(1) 