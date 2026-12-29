import sys, os
import requests
from rdflib import Graph
from rdflib.plugins.sparql import prepareQuery

graph = Graph()
graph.parse(os.getcwd()+"/flaskr/directors.ttl", format="turtle")

def query(q, endpoint=None, f='application/json'):
    """
    Ejecuta una consulta SPARQL contra el grafo RDF local
    
    Args:
        q (str): Consulta SPARQL a ejecutar
        endpoint: Ignorado (para compatibilidad)
        f: Ignorado (para compatibilidad)
    
    Returns:
        list: Lista de diccionarios con los resultados
    """
    try:
        # Ejecutar consulta sobre el grafo local
        results = graph.query(q)
        
        # Convertir a formato compatible (lista de diccionarios)
        output = []
        for row in results:
            result_dict = {}
            for var in results.vars:
                value = row[var]
                if value is not None:
                    result_dict[str(var)] = str(value)
            output.append(result_dict)
        
        return output
        
    except Exception as e:
        print("ERROR ejecutando la consulta SPARQL:")
        print("Query:", q[:200], "...")
        print("Exception:", e)
        return []
