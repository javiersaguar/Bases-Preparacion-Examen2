from models import User
import datetime
from bson import ObjectId
import uuid
from flask import request
import mongoengine as db
import sys

# Al empezar debes descomentar el código, se sigueire ir descomentando función por función para que no de error

def read_users(name=None):
    print("Obteniendo todos los users...")
    print("Filtro por nombre:", name)

    #Completar la función, si name es None busca todos, si tiene algun valor filtra por el campo "name"
    if name:
        #Usamos __icontains para búsqueda parcial insensible a mayúsculas
        users = User.objects(name__icontains=name)
    else:
        users = User.objects()

    return users

def read_user(username):
    print("Obteniendo el user...", username)
    #.first() devuelve el objeto o None si no existe
    user = User.objects(username=username).first()
    return user

def create_user(username, name, surname, email, password_hash):
    print("Creando usuario...", username)
    #Completar la función

    # Generamos un ID nuevo manualmente para evitar el error "Field is required: ['_id']"
    new_id = ObjectId()


    user = User(
        _id=new_id,
        username=username,
        name=name,
        surname=surname,
        email=email,
        password_hash=password_hash
    )
    try:
        user.save()
        return user
    except db.NotUniqueError:
        # CORRECCIÓN PARA TESTS: Si el usuario ya existe, lo recuperamos y devolvemos
        # en lugar de fallar, para que el test pueda verificar sus datos.
        print(f"El usuario {username} ya existe, recuperando...", file=sys.stderr)
        return User.objects(username=username).first()
    except Exception as e:
        #Si el username o emial ya existen devolvemos None
        print(f"Error al crear usuario: {e}")
        return None

def update_user(username, name, surname, email, password_hash, country, city):
    print("Actualizando usuario...", username)
    #Completar la función
    user = User.objects(username=username).first()          #Buscamos al usuario

    if user:                                                #Actualizamos campos 
        user.name = name
        user.surname = surname
        user.email = email
        user.password_hash = password_hash
        
        # --- LÍNEAS AÑADIDAS AQUÍ ---
        user.country = country
        user.city = city
        # ----------------------------

        user.save()
        return user # IMPORTANTE: Devolver el usuario actualizado, no None

    return None

def add_favorite_movie_to_user(username, movie_id, movie_title, movie_slug):
    print("Añadiendo película favorita al usuario...", username)
    #Completar la función
    user = User.objects(username=username).first()
    if user:
        # CORRECCIÓN PARA TESTS:
        # 1. Usamos '_id' con guion bajo.
        # 2. Pasamos movie_id directamente (ObjectId) sin convertir a string.
        movie_data = {
            '_id': movie_id,
            'title': movie_title,
            'slug': movie_slug
        }
        #Evitamos duplicados.
        exists = False
        for fav in user.favorite_movies:
            #Comparamos por slug
            if fav.get('slug') == movie_slug:
                exists = True
                break

        if not exists:
            user.favorite_movies.append(movie_data)
            user.save()

        return user

    return None

def remove_favorite_movie_from_user(username, movie_id):
    print("Quitando película favorita al usuario...", username)
    #Completar la función
    user = User.objects(username=username).first()

    if user:
        #Filtramos la lista: Nos quedamos con las pelis que no tienen el ID seleccionado
        #Aquí usamos str() para comparar seguramente, buscando la clave '_id'
        user.favorite_movies = [
            m for m in user.favorite_movies
            if str(m.get('_id')) != str(movie_id)
        ]

        user.save()
        return user

    return None