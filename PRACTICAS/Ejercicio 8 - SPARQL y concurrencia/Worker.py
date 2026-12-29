import threading
import csv
import rdflib
from itertools import islice
import Logger
import Monitor
import Query
import threading, time, random, datetime

class Worker(threading.Thread):               
    def __init__(self, id, delayInit, monitor):  
        threading.Thread.__init__(self)        
        self.id = id
        self.name = "Worker " + str(id)                       
        self.delayInit = delayInit
        self.monitor = monitor
                                                   
    def run(self):       
        while not self.monitor.isfinished():
            # Obtengo el iri
            iri = self.monitor.get_iri(self.name)
            # Compruebo si no ha terminado el programa
            if iri is None:  # Si no hay más IRIs, terminamos el worker
                break

            # Proceso el iri
            Logger.logger.debug(f"{self.name}: Procesando IRI {iri}")
            g = Query.parse_iri("name", iri)
            # Retorno el grafo al monitor
            self.monitor.set_graph(iri, g, self.name)
            Logger.logger.debug("Worker: " + str(self.id) + " >>> Enviado resultado: " + iri)
        Logger.logger.info("Worker " + str(self.id) + ": Final")


