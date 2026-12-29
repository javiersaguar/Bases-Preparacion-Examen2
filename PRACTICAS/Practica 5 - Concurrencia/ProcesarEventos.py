# Alejandro Alonso
# 20251215

import threading, time, random, datetime

second = datetime.datetime.now().second
random.seed(second)

class ProcesarEventos(threading.Thread):               
    def __init__(self, id, retardo, numTimes, monitor):  
        threading.Thread.__init__(self)
        self.__id        = int(id)
        self.__name      = "Procesar_" + str(id)                      
        self.__retardo   = retardo
        self.__numTimes  = numTimes
        self.__num       = 0
        self.__monitor   = monitor


    def run(self):
        time.sleep(self.__retardo * 1)
        
        for i in list(range(self.__numTimes)):
            #print('+++ Hebra sensor ' + self.__name + ' envía el valor ' + str(valor))
            # 1. Bloqueo: Esperamos a que el monitor nos dé paso
            # (Cuando haya 1 severo o 3 leves)
            # Devuelve False cuando se acaba el sistema y no queda nada que procesar
            if not self.__monitor.esperarEventos(self.__name):
                break

            # 2. Simulación de trabajo (procesamiento)
            print(f"*** {self.__name} analizando sistema...")
            time.sleep(random.uniform(0, self.__retardo))

            # 3. Desbloqueo: Avisamos de que hemos terminado
            self.__monitor.finComprobar(self.__name)

            self.__num = self.__num + 1

        print('Finished thread Procesar %s.' % (self.name))

