# Alejandro Alonso
# 20251215

import threading, time, random, datetime
import GestorEventos, NotificarEventos, ProcesarEventos

notificarEventos =  5
procesarEventos  =  1
retardo          =  0.5
retardoVip       =  1
numTimes         =  5

notificar    = []
procesar     = []

second = datetime.datetime.now().second
random.seed(second)

# Crear el monitor

monitor = GestorEventos.GestorEventos()
print("--- INICIANDO SISTEMA ---")

# A las hebras hay que enviar el mismo monitor para la interacción
# Crea y arranque las tareas procesorEcentos y notificarEventos

# Hebras nootificadoras
for i in range(notificarEventos):
    t = NotificarEventos.NotificarEventos(i, retardo, numTimes, monitor)
    notificar.append(t)
    t.start()

# Hebra procesadora
# Mantenemos la multiplicación para evitar que el procesador muera antes de tiempo aunqeu la base sea 5
t_proc = ProcesarEventos.ProcesarEventos(0, retardo, numTimes * notificarEventos, monitor)
procesar.append(t_proc)
t_proc.start()

# Esperar a que las hebras terminen  
#Esperar a los notificadores 
for t in notificar:
    t.join()

print("--- Notificadores finalizados. Esperando cierre del procesador... ---")

# Ya no van a llegar más eventos: avisar al procesador para que termine
monitor.finalizarSistema()

# Esperar al procesador
for t in procesar:
    t.join()

print("--- FIN DEL PROGRAMA ---")
