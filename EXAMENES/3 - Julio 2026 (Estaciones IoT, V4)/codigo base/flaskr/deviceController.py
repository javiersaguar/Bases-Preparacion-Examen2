import json
from flask import jsonify, request
from flaskr.models import DeviceStation

def read_all_stations():
    """
    Retorna un JSON con todas las estaciones cuyo estado sea 'active'.
    
    TODO: El alumno debe implementar esta función para consultar MongoDB usando MongoEngine.
    Debe retornar un JSON con la lista de dispositivos y código de estado HTTP 200.
    """
    # Pistas:
    # 1. Utiliza el modelo para realizar la consulta.
    # 2. Convierte el conjunto de resultados a un formato serializable (ej. a una lista de diccionarios o serializando cada documento).
    # 3. Usa jsonify() de Flask para enviar la respuesta.

    #Al finalizar debes quitar la línea raise NotImplementedError("El alumno debe implementar la lógica de lectura de estaciones activas")

    try:
        # Buscamos estaciones con status active
        stations = ""
        # Serializamos usando to_json() de MongoEngine y lo convertimos a lista de python
        data = json.loads(stations.to_json())
        return jsonify(data), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


    raise NotImplementedError("El alumno debe implementar la lógica de lectura de estaciones activas")


def get_station_by_id(device_id):
    """
    Busca una estación específica por su 'device_id'.
    
    TODO: Implementar esta función.
    Si el dispositivo existe, devuelve su información detallada (JSON) y HTTP 200.
    Si no existe, debe capturar la excepción correspondiente de MongoEngine (DoesNotExist)
    y retornar un mensaje de error legible con HTTP 404.
    """
    # Pistas:
    # 1. Utiliza el modelo para buscar por el campo específico.
    # 2. Usa un bloque try/except capturando excepciones de MongoEngine.

    #Al finalizar debes quitar la línea raise NotImplementedError("El alumno debe implementar la lógica de lectura de estaciones activas")

    try:
        # Buscamos usando el campo único
        station = ""
        return jsonify(json.loads(station.to_json())), 200
    except DeviceStation.DoesNotExist:
        return jsonify({"error": f"Dispositivo con ID '{device_id}' no encontrado"}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    raise NotImplementedError("Implementar la lógica de búsqueda por ID")


def filter_stations_by_maintenance_and_sensors():
    """
    Filtra estaciones basándose en parámetros de consulta (query parameters) en la URL:
    - 'sensor': nombre del sensor requerido (ej. 'CO2')
    - 'min_cost': coste mínimo registrado en alguno de sus mantenimientos (ej. 100.0)
    
    TODO: Implementar esta función.
    Debe obtener los parámetros de la petición (request.args).
    Debe realizar un filtrado avanzado en MongoEngine usando operadores de campos embebidos y listas.
    Debe retornar el listado filtrado en formato JSON con HTTP 200.
    """
    # Pistas:
    # 1. Recupera los query params usando request.args.get('sensor') y request.args.get('min_cost').
    # 2. Recuerda que 'min_cost' llegará como String, debes castearlo a Float.
    # 3. Realiza la consulta avanzada. En MongoEngine, para consultar campos de subdocumentos
    #    o filtros en arrays se utiliza la sintaxis con doble guión bajo (__).
    #    Ejemplo: hardware__sensors=sensor, maintenance_logs__cost__gte=min_cost

    #Al finalizar debes quitar la línea raise NotImplementedError("El alumno debe implementar la lógica de lectura de estaciones activas")
    sensor = request.args.get('sensor')
    min_cost_str = request.args.get('min_cost')

    try:
        # Consultamos en la base de datos con los filtros
        stations = ""
        data = json.loads(stations.to_json())
        return jsonify(data), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    raise NotImplementedError("Implementar la lógica de filtrado avanzado")
