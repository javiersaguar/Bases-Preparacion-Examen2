# Alejandro Alonso
# 20251215

import threading, Eventos

class GestorEventos():

    def __init__(self):
        # Mecanismos de sincronización
        self._mutex = threading.Lock()
        self._cond = threading.Condition(self._mutex)

        # Variables de estado del sistema (Recursos compartidos)
        self._nLeves = 0                # Contador de eventos leves
        self._haySevero = False         # Flag para ver s hay un evento severo
        self._procesando = False        # Flag para saber  si se está procesando actualmente      
        self._finSistema = False        # Flag para saber si ya no van a llegar más eventos


    def notificarEvento(self, evento, id):
        with self._mutex:

            # 1. Sincronización: si se está procesando, nos bloqueamos
            while self._procesando:
                self._cond.wait()
        
            # 2. Lógiza de negocio: Registrar el evento
            if evento == Eventos.Evento.SEVERO:
                self._haySevero = True
                print(f"---{id} notifica: SEVERO")
            else:
                self._nLeves += 1
                print(f"---{id} notifica: LEVE (Acumulados: {self._nLeves})")
            # 3. Comprobar si debemos despertar al procesador
            # Condición: 1 Severo 0 3 Leves
            if self._haySevero or self._nLeves >= 3:
                self._cond.notify_all()


    def esperarEventos(self, id):
        with self._mutex:
            # 1. Sincronización: Esperar si NO se cumple las condiciones
            # (o hasta que se acabe el sistema)
            while not(self._haySevero or self._nLeves >=3 or self._finSistema):
                self._cond.wait()

            # Si no hay nada que procesar, ha despertado porque se acaba el sistema
            if not(self._haySevero or self._nLeves >=3):
                return False

            # 2. Cmabio de estado: Empezamos a procesar
            self._procesando = True
            print(f">>> {id} COMIENZA A PROCESAR (Severo:{self._haySevero}, Leves:{self._nLeves})")

            # 3. Gestión de contadores
            # Si hay severo, o procesamos los 3 leves, reiniciamos el sistema
            if self._haySevero:
                self._nLeves = 0            # El enunciado pide reiniciar leves a 0 si hay severo
                self._haySevero = False
            else:
                # Si hemos entrado por 3 leves, los consumimos
                self._nLeves = 0
            return True


    def finComprobar(self, id):
        with self._mutex:
            print (f"<<< {id} FIN DE PROCESAR")

            # 1. Liberar el estado de procesamiento
            self._procesando = False

            # 2. Despertar a las hebras notificadoras que estaban esperando
            self._cond.notify_all()


    def finalizarSistema(self):
        # Se llama cuando han terminado todos los notificadores
        with self._mutex:
            self._finSistema = True
            self._cond.notify_all()     # Despertar al procesador si está esperando
