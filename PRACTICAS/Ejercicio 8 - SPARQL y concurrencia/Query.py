# Proporciona dos métodos para analizar un iri y validar un grafo

import csv
import rdflib
import Logger

def parse_iri(name, iri) -> rdflib.Graph():
	g = rdflib.Graph()
	Logger.logger.info('Reading ' + name + " " + iri)
	g.parse(iri)
	return g

def validate_graph(g : rdflib.Graph()) -> rdflib.Graph():
	for triple in g:
		for term in triple:
			if isinstance(term, rdflib.term.URIRef):
				if not rdflib.term._is_valid_uri(term):
					g.remove(triple)
	return g