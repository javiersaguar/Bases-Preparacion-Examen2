# Alejandro Alonso
# 20251215
from enum import Enum
import threading, time, random, datetime, Eventos

second = datetime.datetime.now().second
random.seed(second)

class NotificarEventos(threading.Thread):               
    def __init__(self, id, retardo, numTimes, monitor):  
        threading.Thread.__init__(self)
        self.__id        = int(id)
        self.__name      = "Notificar_" + str(id)                      
        self.__retardo   = retardo
        self.__numTimes  = numTimes
        self.__num       = 0
        self.__monitor   = monitor


    def run(self):
        time.sleep(self.__retardo * 1)
        
        for i in list(range(self.__numTimes)):
            #print('+++ Hebra sensor ' + self.__name + ' envía el valor ' + str(valor))
            nEvento = random.uniform(0, 5)
            if nEvento <= 1:
                unEvento = Eventos.Evento.SEVERO
            else:
                unEvento = Eventos.Evento.LEVE

            # Invocamos al monitor para notificar el evento
            # # Si el monitor está procesando, esta linea se bloqueará hasta que termine
            self.__monitor.notificarEvento(unEvento, self.__name)

            time.sleep(random.uniform(0, self.__retardo))
            self.__num = self.__num + 1     
        
        print('Finished thread Notificar %s.' % (self.name))

