from models import Production
from sparql import query
from flask import g, request
from mongoengine import Q


def read_productions():
     #Completar la función
    print("Reading movies...")

    # .objects() recupera todos los documentos de la coleccion
    productions = Production.objects()

    return productions

def read_productions_by_filter(min_number_of_awards, max_number_of_awards ):
    #Completar la función para filtar por rango de valores de galardones
    print(f"Filtering productions by awards between {min_number_of_awards} and {max_number_of_awards}...")

    #Usamos __gte (greater than or equal) y __lte (less than or equal)
    productions = Production.objects(
        number_of_awards__gte = min_number_of_awards,
        min_number_of_awards__lte =max_number_of_awards 
    )

    return productions


def read_production(alias):
    print("Reading Production...", alias)
    #Completar la función

    #Usamos .first() porque esperamos un solo resultado (el alías es único)
    production = Production.objects(alias=alias).first()
    
    return production


