import csv
import rdflib
import Logger
import datetime
from itertools import islice
import Query

t0 = datetime.datetime.now() 
g = rdflib.Graph()

with open("pocos_uris_wikidata.tsv") as f:
    reader = csv.reader(f, delimiter='\t')
    for name, iri, *tail in reader: #islice(reader, 11, 12):
        g += Query.parse_iri(name, iri)

gFinal = Query.validate_graph(g)

gFinal.serialize('movies.ttl', format='ttl')

t1 = datetime.datetime.now() 
Logger.logger.info("T. Ejecución: " + str(t1 - t0))

