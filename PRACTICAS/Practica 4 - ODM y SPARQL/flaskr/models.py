import mongoengine as db
from datetime import datetime

# 1. MODELO USER (Debe ir primero porque Review podría referenciarlo)
class User(db.Document):
    _id = db.ObjectIdField(primary_key=True)
    username = db.StringField(required=True, unique=True)
    name = db.StringField(required=True)
    surname = db.StringField()
    email = db.StringField(required=True)
    password_hash = db.StringField(required=True)
    
    country = db.StringField()
    city = db.StringField()

    # Es una lista de diccionarios con {movie_id, title, slug}
    favorite_movies = db.ListField(db.DictField())
    
    created_at = db.DateTimeField(default=datetime.utcnow)
    updated_at = db.DateTimeField(default=datetime.utcnow)

    meta = {'collection': 'user'}

# 2. SUBDOCUMENTOS (Actor y Review)
class Actor(db.EmbeddedDocument):
    name = db.StringField(required=True)
    date_of_birth = db.StringField()
    biography = db.StringField()

class Review(db.EmbeddedDocument):
    # Usamos ObjectIdField para el user_id para evitar problemas de referencias circulares
    # y para coincidir con el JSON que usa ObjectId directamente.
    user_id = db.ObjectIdField()
    username = db.StringField(required=True)
    rating = db.IntField(min_value=0, max_value=10) # En el JSON sale 0 a 10
    comment = db.StringField()
    date = db.DateTimeField(default=datetime.utcnow)

# 3. MODELO MOVIE
class Movie(db.Document):
    _id = db.ObjectIdField(primary_key=True)
    title = db.StringField(required=True)
    uri = db.StringField(required=True)
    slug = db.StringField(required=True, unique=True)
    release_date = db.DateTimeField()
    genres = db.ListField(db.StringField())
    thumbnail = db.StringField()
    duration = db.IntField()
    director = db.StringField()
    
    # Lista de actores (Documento Embebido definido arriba)
    actors = db.ListField(db.EmbeddedDocumentField(Actor))
    
    ratings = db.FloatField()
    
    # Lista de reviews (Documento Embebido definido arriba)
    reviews = db.ListField(db.EmbeddedDocumentField(Review))
    
    created_at = db.DateTimeField(default=datetime.utcnow)
    updated_at = db.DateTimeField(default=datetime.utcnow)
    
    # Campo extra para guardar datos de SPARQL (no se guarda en BD, es temporal)
    extra = db.DictField()

    meta = {'collection': 'movie'}

# 4. MODELO CONTACT INFO
class ContactInfo(db.EmbeddedDocument):
    address = db.StringField()
    phone = db.StringField()
    email = db.StringField()

# 5. MODELO PRINCIPAL PRODUCTION
class Production(db.Document):
    # Meta datos para especificar la colección 'producción'
    meta = {'collection' : 'production'}

    # Campos obligatorios y únicos
    name = db.StringField(required = True)
    alias = db.StringField(required = True, unique = True)

    # Resto de campos 
    thumbnail = db.StringField()
    country = db.StringField()
    foundation_year = db.IntField()
    headquarters = db.StringField()

    # Mapeo de campos especiales usando db_field
    ceo = db.StringField(db_field = "CEO")
    website = db.StringField()
    number_of_awards = db.IntField(db_field="number of awards")

    # La lista de películas notables
    notable_movies = db.ListField(db.DynamicField(), db_field="notable movies")

    #Campo Embebido
    contact_info = db.EmbeddedDocumentField(ContactInfo, db_field="contact info")



