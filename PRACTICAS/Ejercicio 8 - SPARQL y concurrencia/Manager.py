import threading
import csv
import rdflib
from itertools import islice
import Logger
import Monitor
import Query
import threading, time, random, datetime

class Manager(threading.Thread):               
    def __init__(self, id, delayInit, file, monitor):  
        threading.Thread.__init__(self)        
        self.id = id
        self.name = "Manager " + str(id)
        self.delayInit = delayInit
        self.file = file
        self.monitor = monitor
        self.g = rdflib.Graph()

    def run(self):  
        # Enviar todos los IRIs al monitor
        with open(self.file) as f:
            reader = csv.reader(f, delimiter='\t')
            for name, iri, *tail in reader:
                self.monitor.set_iri(iri)
                Logger.logger.debug(f"{self.name}: Enviado IRI {iri} al Monitor")

            Logger.logger.debug("Manager: Fin de enviar todos los IRIs")

        # Esperar a que todos los grafos estén disponibles
        while True:
            subgraph = self.monitor.get_graph()  # Obtener subgrafo procesado
            if subgraph:
                validated_graph = Query.validate_graph(subgraph)
                self.g += validated_graph
                Logger.logger.debug(f"{self.name}: Subgrafo validado y añadido al grafo final")
            else:
                Logger.logger.debug(f"{self.name}: No hay más grafos disponibles, esperando...")

                # Verificar si el sistema ha terminado y si no hay más grafos
                if self.monitor.isfinished() and not self.monitor.get_graph():
                    Logger.logger.info(f"{self.name}: Todos los grafos procesados. Terminando.")
                    break  # Salir del ciclo si todo ha terminado
                time.sleep(1)  # Espera un poco antes de comprobar de nuevo

        # Marcar el sistema como finalizado y guardar el grafo
        self.monitor.finish()  
        Logger.logger.info(f"{self.name}: Todos los grafos procesados. Sistema finalizado.")

        # Guardar el grafo final en el archivo TTL
        self.g.serialize('movies.ttl', format='ttl')
        Logger.logger.info("Archivo movies.ttl guardado exitosamente.")
        Logger.logger.info("Manager: Final del líder")






