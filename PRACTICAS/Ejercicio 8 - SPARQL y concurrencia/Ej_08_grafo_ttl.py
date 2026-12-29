# Inicio de la aplicación
# Crea el monitor y las hebras. Luego espera a que terminen.

import threading, time, random, datetime
import Manager
import Monitor
import Worker
import Logger

nWorkers     = 24
delay        = 10
tasksManager = []
tasksWork    = []
file         = "uris_wikidata.tsv"
#file         = "pocos_uris_wikidata.tsv"

t0 = datetime.datetime.now() 

# Crear el monitor
monitor = Monitor.Monitor()

# A las hebras hay que enviar el mismo monitor para la interacción
# Arrancar el gestor (manager)
manager = Manager.Manager(id=1, delayInit=0, file=file, monitor=monitor)
tasksManager.append(manager)
manager.start()

# Creo y arranque los workers
for i in range(nWorkers):
    delayInit = random.randint(0, delay)  # Retraso inicial aleatorio para cada Worker
    worker = Worker.Worker(id=(i + 1), delayInit=delayInit, monitor=monitor)
    tasksWork.append(worker)
    worker.start()

# Esperar a que el Manager termine
tasksManager[0].join()

t1 = datetime.datetime.now()
Logger.logger.info("T. Ejecución: " + str(t1 - t0))

# Esperar a que los workers terminen                   
tasksManager[0].join()

t1 = datetime.datetime.now() 
Logger.logger.info("T. Ejecución: " + str(t1 - t0))

for i in range(0, nWorkers):                     
    tasksWork[i].join()

Logger.logger.info("Todos los Workers han finalizado.")

        
