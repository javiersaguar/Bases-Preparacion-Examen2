# Monitor para la interacción entre manager y workers

from rdflib import Graph, Literal, RDF, URIRef
import threading
import Logger
import time

class Monitor:
    def __init__(self):
        self.__pendientes = []
        self.__terminadas = {}
        self.__estado     = False
        self.__mutex      = threading.Lock()
        self.__no_pendi   = threading.Condition(self.__mutex)
        self.__no_term    = threading.Condition(self.__mutex)

    def set_iri(self, iri: str):
        # El manager invoca este método para proporcionar un iri.
        with self.__no_pendi:
            self.__pendientes.append(iri)
            Logger.logger.debug(f"Monitor: IRI añadido a pendientes -> {iri}")
            self.__no_pendi.notify()

    def get_iri(self, name) -> str:
        # Un worker invoca a este método para obtener un iri.
        with self.__no_pendi:
            while not self.__pendientes and not self.__estado:
                Logger.logger.debug(f"{name}: Esperando IRIs disponibles...")
                self.__no_pendi.wait()

            if self.__pendientes:
                iri = self.__pendientes.pop(0)
                Logger.logger.debug(f"{name}: Obtenido IRI -> {iri}")
                return iri

            if self.__estado:
                return None

    def set_graph(self, iri: str, g: Graph, name) -> None:
        # Un worker invoca este método para proporcionar un grafo.
        with self.__no_term:
            self.__terminadas[name] = g
            Logger.logger.debug(f"Monitor: Grafo procesado recibido de {name}")
            self.__no_term.notify()

    def get_graph(self) -> Graph:
        # El manager invoca este método para obtener un grafo.
        # Si no hay grafos disponibles, hay que bloquear a la hebra
        # que invoca.
        start_time = time.time()  # Guarda el tiempo de inicio

        with self.__no_term:
            Logger.logger.debug("Manager: Esperando que se liberen los grafos disponibles...")

            # Establecer un tiempo máximo de espera (10 segundos)
            timeout = 60  # segundos

            while not self.__terminadas and not self.__estado:
                elapsed_time = time.time() - start_time  # Tiempo transcurrido
                remaining_time = timeout - elapsed_time  # Tiempo restante para el timeout

                if remaining_time <= 0:
                    Logger.logger.debug("Manager: Tiempo de espera alcanzado, no hay más grafos disponibles.")
                    self.__estado = True  # Marca el estado como finalizado
                    return None  # Salimos del método completo si se alcanza el timeout

                Logger.logger.debug(f"Manager: No hay grafos disponibles, esperando por {remaining_time:.2f} segundos...")
                self.__no_term.wait(timeout=remaining_time)  # Ajustamos el tiempo de espera restante

            # Si ya se ha terminado el proceso (estado finalizado)
            if self.__estado and not self.__terminadas:
                Logger.logger.debug("Manager: No más grafos disponibles, sistema finalizado.")
                return None

            # Si hay grafos, los devolvemos
            if self.__terminadas:
                name, graph = self.__terminadas.popitem()
                Logger.logger.debug(f"Manager: Grafo recibido de {name}")
                return graph

            # Si no se obtuvieron grafos, retornamos None
            Logger.logger.debug("Manager: No se pudo obtener un grafo.")
            return None

    def finish(self):
    # El manager invoca este método para indicar que ha finalizado 
    # la ejecución. Esto ocurre cuando no hay iri disponible para 
    # procesar y ya se han obtenido todos los grafos requeridos.
        with self.__mutex:
            if not self.__estado:  # Si ya está marcado como finalizado, no hacer nada
                self.__estado = True
                Logger.logger.info("Monitor: Sistema marcado como finalizado.")
                # Desbloquear todos los trabajadores esperando IRIs y grafos
                self.__no_pendi.notify_all()
                self.__no_term.notify_all()  # Desbloquear manager esperando grafos

    def isfinished(self):
        # Devuelve True si el sistema está marcado como finalizado
        return self.__estado

