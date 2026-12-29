import os
from rdflib import Graph
from rdflib.plugins.sparql import prepareQuery

_graph_dir = os.path.dirname(os.path.abspath(__file__))
graph = Graph()
graph.parse(os.path.join(_graph_dir, "sensors.ttl"), format="turtle")

def query(q, endpoint=None, f='application/json'):
    """
    Ejecuta una consulta SPARQL contra el grafo RDF local de sensores IoT.
    
    Args:
        q (str): Consulta SPARQL a ejecutar
        endpoint: Ignorado (para compatibilidad)
        f: Ignorado (para compatibilidad)
    
    Returns:
        list: Lista de diccionarios con los resultados
    """
    try:
        results = graph.query(q)
        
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
