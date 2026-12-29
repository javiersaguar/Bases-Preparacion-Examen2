import json
import sys
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError

def seed_db():
    print("======================================================================")
    print("🌱 INICIANDO SEMILLADO DE LA BASE DE DATOS DE EXAMEN")
    print("======================================================================")
    
    mongo_uri = "mongodb://localhost:27017"
    db_name = "smart_cities_db"
    collection_name = "devices"
    
    print(f"Conectando a MongoDB en: {mongo_uri}...")
    client = MongoClient(mongo_uri, serverSelectionTimeoutMS=2000)
    
    try:
        client.admin.command('ping')
    except (ConnectionFailure, ServerSelectionTimeoutError) as e:
        print("\n❌ ERROR DE CONEXIÓN A MONGO DB")
        print("----------------------------------------------------------------------")
        print("No se pudo establecer conexión con el servidor de MongoDB local.")
        print("Por favor, asegúrate de que:")
        print(" 1. MongoDB está instalado y ejecutándose en tu equipo.")
        print(" 2. El servicio está escuchando en el puerto predeterminado 27017.")
        print("\nComando recomendado para iniciar MongoDB (según tu sistema):")
        print(" - MacOS (Homebrew): brew services start mongodb-community")
        print(" - Linux: sudo systemctl start mongod")
        print(" - Docker: docker run -d -p 27017:27017 --name mongodb mongo:latest")
        print("----------------------------------------------------------------------")
        sys.exit(1)

    db = client[db_name]
    collection = db[collection_name]
    
    seeder_file = "seeders/devices.json"
    try:
        with open(seeder_file, 'r', encoding='utf-8') as f:
            devices = json.load(f)
    except FileNotFoundError:
        print(f"❌ Error: No se encontró el archivo de datos '{seeder_file}'.")
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"❌ Error: Formato JSON inválido en '{seeder_file}': {e}")
        sys.exit(1)
        
    print(f"Limpiando la colección '{collection_name}'...")
    collection.delete_many({})
    
    print(f"Insertando {len(devices)} documentos de prueba en la base de datos '{db_name}'...")
    result = collection.insert_many(devices)
    
    print("\n✅ PROCESO COMPLETADO CON ÉXITO")
    print(f"Se han insertado {len(result.inserted_ids)} dispositivos de monitorización.")
    print("Ya puedes arrancar la aplicación Flask y comenzar con el examen.")
    print("======================================================================")

if __name__ == "__main__":
    seed_db()
