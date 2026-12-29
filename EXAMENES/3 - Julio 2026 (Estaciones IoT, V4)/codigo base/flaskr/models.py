from mongoengine import Document, EmbeddedDocument, StringField, IntField, FloatField, ListField, EmbeddedDocumentField, GeoPointField, connect

# ==============================================================================
# CONFIGURACIÓN DE CONEXIÓN A MONGODB
# ==============================================================================
# Configuración inicial de la base de datos para la aplicación.
# Asegúrate de que los parámetros de conexión se correspondan con tu servidor local
# para permitir una comunicación exitosa.
connect(db="smart_cities_db", host="locahost", port=27018)


# ==============================================================================
# MODELOS DE MONGOENGINE
# ==============================================================================

class MaintenanceLog(EmbeddedDocument):
    """
    Subdocumento embebido que representa un registro de mantenimiento.
    """
    technician = StringField(required=True)
    date = StringField(required=True)
    action = StringField(required=True)
    cost = FloatField(required=True)


# TODO: Define aquí (o usa directamente en los campos) las clases embebidas
# necesarias para mapear de forma tipada 'hardware' y 'metrics_summary' evitando
# el uso de DictField genéricos.
#
# Pista: Define clases que hereden de EmbeddedDocument.


class DeviceStation(Document):
    """
    Clase principal del documento en MongoDB para las estaciones de dispositivos IoT.
    """
    meta = {
        'collection': 'devices'
    }
    
    device_id = StringField(required=True, unique=True)
    location_name = StringField(required=True)
    status = StringField(required=True, choices=["active", "inactive"])
    
    # TODO: Completa estos atributos usando los tipos de MongoEngine específicos (Evitar DictField).
    # Nota: coordinates debe usar GeoPointField.
    #
    # hardware = ...
    # coordinates = ...
    # maintenance_logs = ...
    # metrics_summary = ...
