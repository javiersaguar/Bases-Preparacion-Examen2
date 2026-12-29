# -*- coding: utf-8 -*-
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GRAFO = os.path.join(RAIZ, "SPARQL", "ejemplo", "biblioteca.ttl")
for carpeta in ("SPARQL", "CONCURRENCIA"):
    sys.path.insert(0, os.path.join(RAIZ, carpeta))
