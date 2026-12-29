# 📡 Proyecto Base: Monitoreo Ambiental de Smart Cities (IoT)

Este repositorio contiene la plantilla inicial de desarrollo para la realización de tu examen práctico sobre bases de datos no relacionales utilizando Flask y MongoEngine.

---

## 🛠️ Requisitos de Software
1. **Python 3.10+**
2. **MongoDB** en ejecución de forma local en el puerto predeterminado (`27017`).
   - *Comando para MacOS (Homebrew)*: `brew services start mongodb-community`
   - *Comando para Linux/Debian*: `sudo systemctl start mongod`
   - *Comando para Docker*: `docker run -d -p 27017:27017 --name mongodb mongo:latest`

---

## 🚀 Puesta en Marcha Inicial

1. **Instalar Dependencias**:
   Instala las dependencias necesarias indicadas en `requirements.txt`:
   ```bash
   pip install -r requirements.txt
   ```

2. **Cargar los Datos Iniciales (Semillado)**:
   Ejecuta el script de semillado para poblar la base de datos local `smart_cities_db` con los 5 dispositivos de prueba en `seeders/devices.json`:
   ```bash
   python seed.py
   ```
   *(Si el comando muestra un error de conexión, asegúrate de tener tu servidor MongoDB local iniciado en el puerto 27017).*

3. **Arrancar la Aplicación Flask**:
   Inicia el servidor de desarrollo local:
   ```bash
   python run.py
   ```
   Abre tu navegador en: [http://127.0.0.1:5000](http://127.0.0.1:5000)
   
   *(Nota: Inicialmente verás un banner rojo indicando error de carga de datos, ya que la aplicación tiene problemas de conexión y partes del código sin implementar).*


---

## 📋 Tareas a Resolver

### 1. Establecer la Conexión a la Base de Datos (`flaskr/models.py`)
La configuración inicial de la aplicación no logra comunicarse correctamente con la base de datos local MongoDB en el puerto estándar. Debes inspeccionar los parámetros de la función `connect()` y resolver el problema para restablecer la comunicación con la base de datos.

### 2. Completar el Esquema del Modelo (`flaskr/models.py`)
Completa los atributos faltantes de la clase `DeviceStation` utilizando tipos de datos de MongoEngine específicos y adecuados para representar la información de los dispositivos de monitorización.
- **Está prohibido el uso de `DictField`** para evitar la pérdida de tipado.
- `coordinates`: debe mapearse utilizando el tipo específico para datos geoespaciales `GeoPointField`.
- `hardware`: debe apuntar a un subdocumento embebido específico (`HardwareInfo`).
- `maintenance_logs`: debe ser una lista de subdocumentos embebidos (`MaintenanceLog`).
- `metrics_summary`: debe apuntar a un subdocumento embebido específico (`MetricsSummary`).

*Pista: Recuerda declarar primero los subdocumentos embebidos correspondientes (`EmbeddedDocument`).*

### 3. Implementar las Rutas del Controlador (`flaskr/deviceController.py`)
Implementa las siguientes funciones con la lógica de consulta ODM requerida:
- `read_all_stations()`: Consulta y retorna en formato JSON únicamente los dispositivos con estado `"active"`.
- `get_station_by_id(device_id)`: Busca un dispositivo por su identificador único `device_id`. Debe capturar la excepción `DoesNotExist` de MongoEngine en caso de no existir y retornar un JSON con código de error HTTP `404`.
- `filter_stations_by_maintenance_and_sensors()`: Recupera los query parameters `sensor` y `min_cost` de la petición. Realiza un filtrado avanzado en la base de datos combinando la presencia del sensor en la lista embebida e incorporando el operador mayor o igual (`gte`) sobre el coste de los mantenimientos.

### 4. Consulta SPARQL sobre el Grafo de Sensores IoT (`flaskr/knowledge_graph.py`)

Completa la función `get_sensors_by_type(sensor_type)` para que, dado un tipo de sensor (ej. `"Temperature"`, `"AirQuality"`), consulte el grafo RDF local `sensors.ttl` usando SPARQL y devuelva una lista de diccionarios con los sensores de ese tipo.

Cada diccionario de resultado debe contener las siguientes claves:
- `sensorUri`: IRI del sensor.
- `buildingName`: nombre del edificio donde está ubicado el sensor (obligatorio).
- `zoneName`: nombre de la zona urbana (opcional, puede no existir si el edificio no tiene zona asignada).

Puede comprobar los prefijos, propiedades y relaciones necesarias en el grafo RDF local `sensors.ttl`.

*Para ejecutar las pruebas de este ejercicio, ejecuta:*
```bash
cd flaskr && python knowledge_graph.py
```
