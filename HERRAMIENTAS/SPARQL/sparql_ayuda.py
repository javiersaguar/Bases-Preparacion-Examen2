# -*- coding: utf-8 -*-
"""
ASISTENTE DE CONSULTAS SPARQL (ejercicio 2 del examen práctico)

    python sparql_ayuda.py                    busca el .ttl de la carpeta y abre el menú
    python sparql_ayuda.py sensors.ttl        lo mismo con un fichero concreto
    python sparql_ayuda.py sensors.ttl --mapa solo imprime clases, propiedades e idiomas
    python sparql_ayuda.py --online           recetas para DBpedia y Wikidata (sin .ttl)
    python sparql_ayuda.py directors.ttl --revisar knowledge_graph.py
                                              busca errores en las consultas que ya has escrito

1. Lee el grafo y saca el mapa: prefijos, clases, propiedades, idiomas y qué datos faltan.
2. Construye la consulta con preguntas y propone OPTIONAL cuando el dato no está siempre.
3. La ejecuta sobre el .ttl y, si no sale nada, dice qué parte de la consulta la deja vacía.
4. Escribe la función de Python con las llaves dobles, lista para knowledge_graph.py.

Ficheros que escribe:  consultas_generadas.rq  (historial de lo que has ido generando)

En cualquier pregunta:  <  cancela y vuelve al menú,  q  sale,  ?  enseña el mapa.
Necesita rdflib para los .ttl (pip install rdflib). El modo --online no necesita nada.
"""
import argparse
import ast
import difflib
import glob
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, OrderedDict

try:
    import rdflib
    from rdflib import RDF, BNode, Literal, URIRef
except ImportError:                                  # el modo online funciona igual
    rdflib = None

__version__ = "1.0"
HISTORIAL = "consultas_generadas.rq"
RDF_TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
XSD = "http://www.w3.org/2001/XMLSchema#"

PREFIJOS = OrderedDict([
    ("rdf", "http://www.w3.org/1999/02/22-rdf-syntax-ns#"),
    ("rdfs", "http://www.w3.org/2000/01/rdf-schema#"),
    ("xsd", XSD),
    ("owl", "http://www.w3.org/2002/07/owl#"),
    ("foaf", "http://xmlns.com/foaf/0.1/"),
    ("schema", "http://schema.org/"),
    ("dbo", "http://dbpedia.org/ontology/"),
    ("dbr", "http://dbpedia.org/resource/"),
    ("dbp", "http://dbpedia.org/property/"),
    ("wd", "http://www.wikidata.org/entity/"),
    ("wdt", "http://www.wikidata.org/prop/direct/"),
    ("skos", "http://www.w3.org/2004/02/skos/core#"),
])
ENDPOINTS = {"dbpedia": "https://dbpedia.org/sparql",
             "wikidata": "https://query.wikidata.org/sparql"}


class ErrorConsulta(Exception):
    """Problema que se le explica al usuario, sin traza de Python."""


# ---------------------------------------------------------------------------
# SALIDA POR PANTALLA
# ---------------------------------------------------------------------------
for _flujo in (sys.stdout, sys.stderr):
    if hasattr(_flujo, "reconfigure"):
        _flujo.reconfigure(encoding="utf-8", errors="replace")
COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
if COLOR and os.name == "nt":
    os.system("")


def pinta(texto, codigo):
    return "\033[%sm%s\033[0m" % (codigo, texto) if COLOR else texto


def titulo(texto):
    print("\n " + pinta(texto, "1;36"))


def aviso(texto):
    print("   " + pinta("[AVISO] " + texto, "33"))


def correcto(texto):
    print(" " + pinta("[OK] " + texto, "1;32"))


def tabla(filas, columnas, maximo=25):
    """Imprime una lista de diccionarios como tabla."""
    if not filas:
        print("   (0 filas)")
        return
    ancho = {}
    for c in columnas:
        ancho[c] = min(60, max([len(c)] + [len(str(f.get(c, "-"))) for f in filas[:maximo]]))
    print("   " + "  ".join(c.ljust(ancho[c]) for c in columnas))
    print("   " + "  ".join("-" * ancho[c] for c in columnas))
    for f in filas[:maximo]:
        print("   " + "  ".join(str(f.get(c, "-"))[:60].ljust(ancho[c]) for c in columnas))
    resto = "" if len(filas) <= maximo else "  (se enseñan %d)" % maximo
    print("   %d fila%s%s" % (len(filas), "" if len(filas) == 1 else "s", resto))


# ---------------------------------------------------------------------------
# CONSTRUCTOR DE CONSULTAS (no depende de rdflib ni del fichero)
# ---------------------------------------------------------------------------
class Parametro(object):
    """Valor que en la función de Python será un argumento: {sensor_type}."""

    def __init__(self, nombre, ejemplo=""):
        self.nombre, self.ejemplo = nombre, ejemplo


def variable_valida(texto):
    texto = re.sub(r"\W+", "_", texto.strip().lstrip("?$")).strip("_")
    return ("v" + texto if texto[:1].isdigit() else texto) or "valor"


def nombre_local(prop):
    trozo = re.split(r"[/|]", prop.strip("^<>*+?"))[-1] if not prop.startswith("<") else prop.strip("<>")
    return variable_valida(re.split(r"[:#/]", trozo.strip("<>*+?^"))[-1])


class Nodo(object):
    def __init__(self, var, fijo=False):
        self.var, self.fijo = var, fijo          # fijo: el nombre lo ha puesto el usuario
        self.hijos = OrderedDict()               # (propiedad, idioma) -> Nodo
        self.constantes = []                     # [(propiedad, término)]
        self.obligatorio = False
        self.filtros = []


class Consulta(object):
    """
    Una consulta descrita por lo que se pide, no por su sintaxis.

        c = Consulta("sensorUri", clase="iot:Sensor")
        c.donde(["iot:hasType"], "=", Parametro("sensor_type", "Temperature"))
        c.muestra("sensorUri", [])
        c.muestra("buildingName", ["iot:locatedIn", "rdfs:label"])
        c.muestra("zoneName", ["iot:locatedIn", "iot:hasZone", "rdfs:label"], opcional=True)
        print(c.sparql())
    """

    def __init__(self, sujeto="iri", clase=None, prefijos=None):
        self.sujeto, self.clase = variable_valida(sujeto), clase
        self.prefijos = dict(PREFIJOS)
        self.prefijos.update(prefijos or {})
        self.salidas, self.filtros, self.ausentes, self.agregados = [], [], [], []
        self.tener, self.orden, self.nombre = [], [], None
        self.distinto, self.limite, self.salto = False, None, None

    # --- descripción ------------------------------------------------------
    def muestra(self, var, ruta, opcional=False, idioma=None):
        self.salidas.append({"var": variable_valida(var), "ruta": list(ruta),
                             "opcional": opcional, "idioma": idioma})
        return self

    def donde(self, ruta, op, valor, idioma=None, conversion=None):
        self.filtros.append({"ruta": list(ruta), "op": op, "valor": valor,
                             "idioma": idioma, "conversion": conversion})
        return self

    def sin(self, ruta):
        self.ausentes.append(list(ruta))
        return self

    def calcula(self, funcion, var, ruta=(), distinto=False):
        self.agregados.append({"funcion": funcion.upper(), "var": variable_valida(var),
                               "ruta": list(ruta), "distinto": distinto})
        return self

    # --- generación -------------------------------------------------------
    def _termino(self, valor, idioma=None, texto=False):
        if isinstance(valor, Parametro):
            marca = "\x01%s\x02" % valor.nombre
            ejemplo = str(valor.ejemplo)
        else:
            marca = ejemplo = str(valor)
        if not texto and re.match(r"^[+-]?\d+(\.\d+)?$", ejemplo):
            return marca
        if not texto and re.match(r"^<[^>]+>$", ejemplo):
            return "<%s>" % marca if isinstance(valor, Parametro) else marca
        if not texto and re.match(r"^[A-Za-z][\w-]*:[\w.-]+$", ejemplo):
            return marca
        if not isinstance(valor, Parametro):
            marca = marca.replace("\\", "\\\\").replace('"', '\\"')
        return '"%s"%s' % (marca, "@" + idioma if idioma else "")

    def _nodo(self, ruta, idioma, obligatorio, var=None):
        """Recorre la ruta creando los nodos que falten; comparte los tramos comunes."""
        nodo = self.raiz
        for i, prop in enumerate(ruta):
            ultimo = i == len(ruta) - 1
            clave = (prop, idioma if ultimo else None)
            if clave not in nodo.hijos:
                nodo.hijos[clave] = Nodo(self._libre(nombre_local(prop)))
            nodo = nodo.hijos[clave]
            nodo.obligatorio = nodo.obligatorio or obligatorio
        if var and nodo is not self.raiz:
            if nodo.fijo and nodo.var != var:
                raise ErrorConsulta("?%s y ?%s piden el mismo dato" % (nodo.var, var))
            nodo.var, nodo.fijo = var, True
        return nodo

    def _libre(self, base):
        nombre, n = base, 2
        while nombre in self.usadas:
            nombre, n = "%s%d" % (base, n), n + 1
        self.usadas.add(nombre)
        return nombre

    def _condicion(self, var, filtro):
        op, valor, conv = filtro["op"], filtro["valor"], filtro["conversion"]
        if op in ("contiene", "empieza", "regex"):
            t = self._termino(valor, texto=True)
            return {"contiene": "CONTAINS(LCASE(STR(?%s)), LCASE(%s))" % (var, t),
                    "empieza": "STRSTARTS(STR(?%s), %s)" % (var, t),
                    "regex": 'REGEX(STR(?%s), %s, "i")' % (var, t)}[op]
        izquierda = {"anio": "YEAR(?%s)", "numero": "xsd:decimal(STR(?%s))",
                     "texto": "STR(?%s)"}.get(conv, "?%s") % var
        ejemplo = str(valor.ejemplo if isinstance(valor, Parametro) else valor)
        if conv == "fecha" or re.match(r"^\d{4}-\d{2}-\d{2}$", ejemplo):
            return "%s %s %s^^xsd:date" % (izquierda, op, self._termino(valor, texto=True))
        return "%s %s %s" % (izquierda, op,
                             self._termino(valor, filtro["idioma"], texto=conv == "texto"))

    def _tripla(self, nodo, prop, objeto):
        if prop.startswith("^") and not re.search(r"[/|]", prop):
            return "%s %s ?%s ." % (objeto, prop[1:], nodo.var)
        return "?%s %s %s ." % (nodo.var, prop, objeto)

    def _pinta(self, nodo, sangria, dentro_opcional):
        """Líneas del patrón que cuelga de un nodo."""
        lineas, directos, opcionales = [], [], []
        for (prop, idioma), hijo in nodo.hijos.items():
            (directos if hijo.obligatorio else opcionales).append((prop, idioma, hijo))
        if dentro_opcional and len(opcionales) == 1 and not directos:
            directos, opcionales = opcionales, []       # cadena simple: un solo OPTIONAL
        iguales = [(p, t) for p, t in nodo.constantes if not p.startswith("^")]
        iguales += [(p, "?" + h.var) for p, _, h in directos if not p.startswith("^")]
        if nodo is self.raiz and self.clase:
            tipo = self.clase if "/" in self.clase.strip("<>") and self.clase[0] != "<" else None
            iguales.insert(0, tuple(tipo.rsplit(" ", 1)) if tipo else ("a", self.clase))
        if iguales:
            lineas.append("%s?%s %s %s" % (sangria, nodo.var, iguales[0][0], iguales[0][1]))
            hueco = sangria + " " * (len(nodo.var) + 2)
            for p, t in iguales[1:]:
                lineas[-1] += " ;"
                lineas.append("%s%s %s" % (hueco, p, t))
            lineas[-1] += " ."
        for p, t in nodo.constantes:
            if p.startswith("^"):
                lineas.append(sangria + self._tripla(nodo, p, t))
        for prop, idioma, hijo in directos:
            if prop.startswith("^"):
                lineas.append(sangria + self._tripla(nodo, prop, "?" + hijo.var))
        for prop, idioma, hijo in directos:
            if idioma:
                lineas.append('%sFILTER(LANG(?%s) = "%s")' % (sangria, hijo.var, idioma))
            lineas += self._pinta(hijo, sangria, dentro_opcional)
        for prop, idioma, hijo in opcionales:
            lineas.append(sangria + "OPTIONAL {")
            lineas.append(sangria + "    " + self._tripla(nodo, prop, "?" + hijo.var))
            if idioma:
                lineas.append('%s    FILTER(LANG(?%s) = "%s")' % (sangria, hijo.var, idioma))
            lineas += self._pinta(hijo, sangria + "    ", True)
            lineas.append(sangria + "}")
        return lineas

    def _cuerpo(self):
        self.usadas = {self.sujeto} | {s["var"] for s in self.salidas + self.agregados}
        self.raiz = Nodo(self.sujeto, True)
        self.raiz.obligatorio = True
        for s in self.salidas:
            if s["ruta"]:
                self._nodo(s["ruta"], s["idioma"], not s["opcional"], s["var"])
            elif s["var"] != self.sujeto:
                self.usadas.discard(s["var"])
                self.sujeto = self.raiz.var = s["var"]
        for a in self.agregados:
            a["interna"] = self._nodo(a["ruta"], None, True).var
        condiciones, fijos = [], []
        if self.nombre:                      # Wikidata: etiqueta o alias, en inglés o en "todos" (mul)
            fijos = ["    VALUES ?etiqueta { %s }" % " ".join(
                         self._termino(self.nombre, i, True) for i in ("en", "mul")),
                     "    VALUES ?tipo { rdfs:label skos:altLabel }",
                     "    ?%s ?tipo ?etiqueta ." % self.sujeto]
        for f in self.filtros:
            if not f["ruta"] and f["op"] == "=":        # se parte de una IRI conocida
                fijos.append("    VALUES ?%s { %s }" % (self.sujeto, self._termino(f["valor"])))
                continue
            directo = (f["op"] == "=" and not f["conversion"] and f["ruta"])
            if directo:
                padre = self._nodo(f["ruta"][:-1], None, True)
                padre.constantes.append((f["ruta"][-1], self._termino(
                    f["valor"], f["idioma"], texto=f.get("texto", False))))
            else:
                nodo = self._nodo(f["ruta"], None, True) if f["ruta"] else self.raiz
                condiciones.append("FILTER(%s)" % self._condicion(nodo.var, f))
        lineas = fijos + self._pinta(self.raiz, "    ", False)
        lineas += ["    " + c for c in condiciones]
        for ruta in self.ausentes:
            triplas, actual = [], self.sujeto
            for i, p in enumerate(ruta):
                nuevo = self._libre("x" if len(ruta) == 1 else "x%d" % (i + 1))
                triplas.append(self._tripla(Nodo(actual), p, "?" + nuevo))
                actual = nuevo
            lineas.append("    FILTER NOT EXISTS { %s }" % " ".join(triplas))
        return lineas

    def _bruto(self):
        cuerpo = self._cuerpo()
        if not cuerpo:
            raise ErrorConsulta("La consulta no tiene ninguna condición")
        columnas = ["?" + s["var"] for s in self.salidas]
        for a in self.agregados:
            columnas.append("(%s(%s?%s) AS ?%s)" % (a["funcion"], "DISTINCT " if a["distinto"] else "",
                                                    a["interna"], a["var"]))
        lineas = ["SELECT %s%s" % ("DISTINCT " if self.distinto else "", " ".join(columnas) or "*"),
                  "WHERE {"] + cuerpo + ["}"]
        if self.agregados and self.salidas:
            lineas.append("GROUP BY " + " ".join("?" + s["var"] for s in self.salidas))
        if self.tener:
            por_var = {a["var"]: "%s(%s?%s)" % (a["funcion"], "DISTINCT " if a["distinto"] else "",
                                                a["interna"]) for a in self.agregados}
            lineas.append("HAVING (%s)" % " && ".join(
                "%s %s %s" % (por_var[v], op, self._termino(n)) for v, op, n in self.tener))
        if self.nombre:                      # si hay varios, el que se llama así antes que los alias
            lineas.append("ORDER BY ?tipo LANG(?etiqueta)")
        elif self.orden:
            lineas.append("ORDER BY " + " ".join(
                "DESC(?%s)" % v if desc else "?" + v for v, desc in self.orden))
        if self.limite is not None:
            lineas.append("LIMIT %s" % self.limite)
        if self.salto:
            lineas.append("OFFSET %s" % self.salto)
        texto = "\n".join(lineas)
        sin_textos = re.sub(r'"(?:[^"\\]|\\.)*"|<[^>]*>', " ", texto)
        usados = set(re.findall(r"(?<![\w?])([A-Za-z][\w-]*|):(?=[\w])", sin_textos))
        for f in self.filtros:                       # prefijos dentro del ejemplo de un parámetro
            if isinstance(f["valor"], Parametro):
                m = re.match(r"^([A-Za-z][\w-]*):[\w.-]+$", str(f["valor"].ejemplo))
                if m and not f.get("texto") and m.group(1) in self.prefijos:
                    usados.add(m.group(1))
        faltan = sorted(p for p in usados if p not in self.prefijos)
        if faltan:
            raise ErrorConsulta("No conozco el prefijo %s:" % faltan[0])
        cabecera = ["PREFIX %s: <%s>" % (p, self.prefijos[p]) for p in sorted(usados)]
        return "\n".join(cabecera + [""] * bool(cabecera) + [texto])

    def parametros(self):
        vistos = OrderedDict()
        for v in [self.nombre] + [f["valor"] for f in self.filtros] + [t[2] for t in self.tener]:
            if isinstance(v, Parametro):
                vistos[v.nombre] = v.ejemplo
        return vistos

    def sparql(self):
        """La consulta con los valores de ejemplo puestos, para ejecutarla tal cual."""
        texto = self._bruto()
        for nombre, ejemplo in self.parametros().items():
            ejemplo = re.sub(r"^<([^>]+)>$", r"\1", str(ejemplo))
            limpio = ejemplo.replace("\\", "\\\\").replace('"', '\\"')
            texto = texto.replace("\x01%s\x02" % nombre, limpio)
        return texto

    def plantilla(self):
        """El texto que va dentro de f''' ''': llaves dobles y {parametros}."""
        texto = self._bruto().replace("{", "{{").replace("}", "}}")
        return re.sub("\x01(\\w+)\x02", r"{\1}", texto)

    def python(self, funcion="get_info", uno=False, endpoint=None):
        """Función completa para knowledge_graph.py."""
        args = ", ".join(self.parametros())
        extra = ', endpoint="%s"' % ENDPOINTS[endpoint] if endpoint else ""
        cuerpo = "\n".join(("    " + l) if l else "" for l in self.plantilla().split("\n"))
        return ("def %s(%s) -> %s:\n    txt = f'''\n%s\n    '''\n    q = query(txt%s)\n    return %s\n"
                % (funcion, args, "dict" if uno else "list", cuerpo, extra,
                   "q[0] if q else None" if uno else "q"))


# ---------------------------------------------------------------------------
# GRAFO LOCAL Y MAPA
# ---------------------------------------------------------------------------
class Propiedad(object):
    def __init__(self, uri, qname):
        self.uri, self.qname = uri, qname
        self.sujetos, self.valores = set(), 0
        self.idiomas, self.tipos, self.clases = Counter(), Counter(), Counter()
        self.ejemplos, self.recursos, self.maximo = [], 0, 0


class Grafo(object):
    def __init__(self, ruta):
        if rdflib is None:
            raise ErrorConsulta("Falta rdflib. Instálalo con:  python -m pip install rdflib")
        self.ruta = ruta
        self.g = rdflib.Graph(bind_namespaces="none")
        formato = {".rdf": "xml", ".xml": "xml", ".nt": "nt", ".jsonld": "json-ld"}.get(
            os.path.splitext(ruta)[1].lower(), "turtle")
        try:
            self.g.parse(ruta, format=formato)
        except Exception as e:
            raise ErrorConsulta("No se puede leer %s:\n%s" % (ruta, e))
        self.prefijos = {p: str(u) for p, u in self.g.namespaces()}
        for p, u in PREFIJOS.items():
            if p not in self.prefijos and u not in self.prefijos.values():
                self.prefijos[p] = u
        self.clases = OrderedDict()
        for s, o in sorted(self.g.subject_objects(RDF.type)):
            self.clases.setdefault(o, set()).add(s)

    def corto(self, uri):
        """IRI -> prefijo:nombre, o <iri> si no se puede abreviar."""
        if isinstance(uri, BNode):
            return "_:" + str(uri)[:6]
        texto, mejor = str(uri), None
        for p, base in self.prefijos.items():
            if texto.startswith(base) and re.match(r"^[A-Za-z0-9_]([\w.-]*[\w-])?$", texto[len(base):]):
                if mejor is None or len(base) > len(self.prefijos[mejor]):
                    mejor = p
        return "<%s>" % texto if mejor is None else "%s:%s" % (mejor, texto[len(self.prefijos[mejor]):])

    def largo(self, texto):
        texto = texto.strip()
        if texto == "a":
            return RDF.type
        if texto.startswith("<"):
            return URIRef(texto[1:-1])
        p, _, local = texto.partition(":")
        if p not in self.prefijos:
            raise ErrorConsulta("No conozco el prefijo %s: en «%s»" % (p, texto))
        return URIRef(self.prefijos[p] + local)

    def paso(self, nodos, prop):
        inversa = prop.startswith("^")
        uri = self.largo(prop.lstrip("^"))
        salida = set()
        for n in nodos:
            if inversa:
                salida.update(self.g.subjects(uri, n))
            elif not isinstance(n, Literal):
                salida.update(self.g.objects(n, uri))
        return salida

    def nodos(self, clase):
        if clase is None:
            return set(self.g.subjects())
        return self.clases.get(self.largo(clase), set())

    def cobertura(self, clase, ruta, idioma=None):
        """Cuántas instancias de la clase llegan a tener valor siguiendo la ruta."""
        total = con = 0
        for n in self.nodos(clase):
            total += 1
            actuales = {n}
            for p in ruta:
                actuales = self.paso(actuales, p)
            if idioma:
                actuales = {v for v in actuales if isinstance(v, Literal)
                            and (v.language or "").lower() == idioma.lower()}
            con += bool(actuales)
        return con, total

    def propiedades(self, nodos):
        mapa = OrderedDict()
        for n in sorted(nodos, key=str):
            if isinstance(n, Literal):
                continue
            por_prop = {}
            for p, o in sorted(self.g.predicate_objects(n)):
                if p == RDF.type:
                    continue
                por_prop.setdefault(p, []).append(o)
            for p, objetos in por_prop.items():
                info = mapa.setdefault(p, Propiedad(p, self.corto(p)))
                info.sujetos.add(n)
                info.maximo = max(info.maximo, len(objetos))
                for o in objetos:
                    info.valores += 1
                    if isinstance(o, Literal):
                        if o.language:
                            info.idiomas[o.language] += 1
                        else:
                            info.idiomas[None] += 1
                        info.tipos[str(o.datatype).split("#")[-1] if o.datatype else "texto"] += 1
                    else:
                        info.recursos += 1
                        for c in self.g.objects(o, RDF.type):
                            info.clases[self.corto(c)] += 1
                    muestra = str(o) if isinstance(o, Literal) else self.corto(o)
                    if muestra not in info.ejemplos and len(info.ejemplos) < 3:
                        info.ejemplos.append(muestra)
        return mapa

    def describe(self, info, total):
        if info.recursos:
            que = "→ " + ("/".join(info.clases) or "recurso sin tipo")
        else:
            que = ",".join(info.tipos)
            idiomas = [i for i in info.idiomas if i]
            if idiomas:
                que += " @" + ",@".join(idiomas) + (" y sin idioma" if None in info.idiomas else "")
        falta = total - len(info.sujetos)
        notas = ["falta en %d de %d → OPTIONAL" % (falta, total)] if falta else []
        if info.maximo > 1:
            notas.append("hasta %d valores" % info.maximo)
        return que, "; ".join(notas)

    def mapa(self):
        titulo("MAPA DE %s  (%d triplas)" % (os.path.basename(self.ruta), len(self.g)))
        declarados = [p for p, _ in self.g.namespaces()]
        for p in declarados:
            print("   PREFIX %s: <%s>" % (p, self.prefijos[p]))
        for clase, nodos in self.clases.items():
            print("\n   " + pinta(self.corto(clase), "1") + "  (%d)" % len(nodos))
            for info in self.propiedades(nodos).values():
                que, notas = self.describe(info, len(nodos))
                print("      %-22s %-26s p. ej. %s%s" % (
                    info.qname, que, ", ".join(info.ejemplos)[:48],
                    pinta("   [%s]" % notas, "33") if notas else ""))
        sueltos = {s for s in self.g.subjects() if (s, RDF.type, None) not in self.g}
        if sueltos:
            print("\n   Sin tipo (%d): no los encontrará «?x a Clase»" % len(sueltos))
            for info in self.propiedades(sueltos).values():
                print("      %-22s p. ej. %s" % (info.qname, ", ".join(info.ejemplos)[:60]))

    def ejecuta(self, consulta):
        """Mismo formato que query() del examen: lista de diccionarios de textos."""
        try:
            r = self.g.query(consulta)
        except Exception as e:
            raise ErrorConsulta("La consulta tiene un error de sintaxis:\n%s" % e)
        if r.type == "ASK":
            return ["ask"], [{"ask": str(bool(r.askAnswer)).lower()}]
        if r.type != "SELECT":
            return ["sujeto", "predicado", "objeto"], [
                dict(zip(("sujeto", "predicado", "objeto"),
                         [str(x) if isinstance(x, Literal) else self.corto(x) for x in t]))
                for t in r.graph]
        columnas = [str(v) for v in r.vars]
        return columnas, [{c: str(fila[c]) for c in columnas if fila[c] is not None} for fila in r]

    def ajusta_filtro(self, clase, ruta, valor):
        """Idioma y conversión que hacen falta para comparar con los valores reales."""
        nodos = self.nodos(clase)
        for p in ruta[:-1]:
            nodos = self.paso(nodos, p)
        valores = [v for v in self.paso(nodos, ruta[-1])] if ruta else []
        literales = [v for v in valores if isinstance(v, Literal)]
        if not literales:
            return None, None
        idiomas = {v.language for v in literales}
        tipos = {str(v.datatype or "").replace(XSD, "") for v in literales}
        texto = str(valor)
        if tipos & {"date", "dateTime"}:
            return None, "anio" if re.match(r"^\d{4}$", texto) else "fecha"
        if re.match(r"^[+-]?\d+(\.\d+)?$", texto):
            numericos = {"integer", "decimal", "double", "float", "int", "long"}
            return None, None if tipos <= numericos else "numero"
        if len(idiomas) == 1:
            return next(iter(idiomas)), None
        return None, "texto"


def ejecuta_online(consulta, base):
    url = ENDPOINTS[base] + "?" + urllib.parse.urlencode({"query": consulta})
    peticion = urllib.request.Request(url, headers={
        "Accept": "application/sparql-results+json", "User-Agent": "BDNR-Practica/1.0"})
    try:
        with urllib.request.urlopen(peticion, timeout=40) as r:
            datos = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        cuerpo = e.read().decode("utf-8", "replace")
        raise ErrorConsulta("%s responde con error %s. %s" % (
            base, e.code, "Está caído o en mantenimiento: prueba con el otro." if "<html" in cuerpo.lower()
            else "\n" + cuerpo[:400]))
    except (urllib.error.URLError, ValueError, OSError) as e:
        raise ErrorConsulta("No se pudo consultar %s: %s" % (base, e))
    if "boolean" in datos:
        return ["ask"], [{"ask": str(datos["boolean"]).lower()}]
    return datos["head"]["vars"], [{k: d["value"] for k, d in b.items()}
                                   for b in datos["results"]["bindings"]]


def diagnostico(consulta, ejecuta):
    """Con 0 filas, quita las piezas de una en una para encontrar la culpable."""
    culpables = []
    for nombre, lista in (("la condición", consulta.filtros), ("el dato obligatorio", consulta.salidas),
                          ("NOT EXISTS de", consulta.ausentes)):
        for i, pieza in enumerate(list(lista)):
            ruta = pieza["ruta"] if isinstance(pieza, dict) else pieza
            if not ruta or (nombre.startswith("el dato") and (pieza["opcional"] or len(lista) == 1)):
                continue
            quitada = lista.pop(i)
            try:
                n = len(ejecuta(consulta.sparql())[1])
            except ErrorConsulta:
                n = 0
            lista.insert(i, quitada)
            if n:
                detalle = "/".join(ruta)
                if isinstance(pieza, dict) and pieza.get("op"):
                    v = pieza["valor"]
                    detalle += " %s %s" % (pieza["op"], v.ejemplo if isinstance(v, Parametro) else v)
                if isinstance(pieza, dict) and pieza.get("idioma"):
                    detalle += " @" + pieza["idioma"]
                culpables.append("sin %s %s saldrían %d filas" % (nombre, detalle, n))
    return culpables


# ---------------------------------------------------------------------------
# REVISIÓN DE CONSULTAS YA ESCRITAS
# ---------------------------------------------------------------------------
def consultas_de_python(ruta, valores):
    """Saca las consultas de un .py: [(línea, texto, [parámetros sin valor])]."""
    with open(ruta, encoding="utf-8-sig") as f:
        arbol = ast.parse(f.read(), ruta)
    dentro = {id(c) for n in ast.walk(arbol) if isinstance(n, ast.JoinedStr) for c in n.values}
    formato = {id(n.func.value) for n in ast.walk(arbol) if isinstance(n, ast.Call)
               and isinstance(n.func, ast.Attribute) and n.func.attr == "format"}
    salida = []
    for n in ast.walk(arbol):
        texto, faltan = None, []
        if isinstance(n, ast.JoinedStr):
            texto = ""
            for v in n.values:
                if isinstance(v, ast.Constant):
                    texto += str(v.value)
                else:
                    nombre = ast.unparse(v.value)
                    texto += valores.get(nombre, "\x01%s\x02" % nombre)
                    if nombre not in valores:
                        faltan.append(nombre)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in dentro:
            texto = n.value
            if id(n) in formato:
                nombres = re.findall(r"(?<!\{)\{(\w*)\}(?!\})", texto)
                for nombre in nombres:
                    if nombre not in valores:
                        faltan.append(nombre or "0")
                    texto = texto.replace("{%s}" % nombre, valores.get(nombre, "\x01%s\x02" % nombre), 1)
                texto = texto.replace("{{", "{").replace("}}", "}")
        if texto and re.search(r"\b(SELECT|ASK|CONSTRUCT|DESCRIBE)\b", texto) and "{" in texto:
            salida.append((n.lineno, texto, faltan))
    return sorted(salida)


def limpia(consulta):
    """Quita comentarios y vacía los textos para poder buscar con expresiones regulares."""
    sin = re.sub(r'"""(?:.|\n)*?"""|"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)*\'', '""', consulta)
    sin = re.sub(r"<[^<>\s]*>", lambda m: m.group(0).replace("#", "\x03"), sin)
    return re.sub(r"#[^\n]*", "", sin).replace("\x03", "#")


def revisa(consulta, grafo=None):
    """Lista de problemas frecuentes. Una lista vacía no garantiza que responda al enunciado."""
    problemas, t = [], limpia(consulta)
    if re.search(r"@prefix", t, re.I):
        problemas.append("@prefix es de Turtle; en SPARQL es  PREFIX nombre: <iri>  sin punto final")
    if re.search(r"PREFIX\s+[\w-]*:\s*<[^>]*>\s*\.", t, re.I):
        problemas.append("PREFIX no lleva punto al final")
    if "{{" in consulta or "}}" in re.sub(r"\}\s+\}", "", consulta):
        problemas.append("Hay llaves dobles: solo se escriben así dentro de un f-string de Python")
    if t.count("{") != t.count("}"):
        problemas.append("Llaves descompensadas: %d { y %d }" % (t.count("{"), t.count("}")))
    declarados = set(re.findall(r"PREFIX\s+([\w-]*):", t, re.I))
    cuerpo = re.sub(r"PREFIX\s+[\w-]*:\s*<[^>]*>\s*\.?", " ", t, flags=re.I)
    cuerpo_sin_iri = re.sub(r"<[^<>\s]*>", " ", cuerpo)
    qnames = re.findall(r"(?<![\w?$@])([A-Za-z][\w-]*|):([A-Za-z0-9_][\w.-]*)", cuerpo_sin_iri)
    usados = {p for p, _ in qnames}
    for p in sorted(usados - declarados):
        extra = "  →  PREFIX %s: <%s>" % (p, PREFIJOS[p]) if p in PREFIJOS else ""
        problemas.append("Falta declarar el prefijo %s:%s" % (p, extra))
    for p, iri in re.findall(r"PREFIX\s+([\w-]*):\s*<([^>]*)>", t, re.I):
        real = (grafo.prefijos if grafo else PREFIJOS).get(p)
        if real and real != iri:
            problemas.append("El prefijo %s: apunta a <%s>, y aquí debería ser <%s>" % (p, iri, real))
    if usados & {"wd", "wdt"} and usados & {"dbo", "dbr", "dbp"}:
        problemas.append("Mezcla propiedades de Wikidata (wdt:) y de DBpedia (dbo:)")
    m = re.search(r"SELECT\s+(?:DISTINCT\s+|REDUCED\s+)?(.*?)(?:WHERE\s*)?\{", cuerpo_sin_iri, re.I | re.S)
    if m:
        dentro = set(re.findall(r"[?$](\w+)", cuerpo_sin_iri[m.end():]))
        cabecera = re.sub(r"\(.*?\bAS\s+[?$]\w+\s*\)", " ", m.group(1), flags=re.I | re.S)
        sueltas = re.findall(r"[?$](\w+)", cabecera)
        for v in sueltas:
            if v not in dentro:
                parecida = [d for d in dentro if d.lower() == v.lower()] or difflib.get_close_matches(v, dentro, 1)
                problemas.append("?%s está en el SELECT pero no en el WHERE%s" % (
                    v, " (¿querías decir ?%s?)" % parecida[0] if parecida else ""))
        if re.search(r"\b(COUNT|SUM|AVG|MIN|MAX)\s*\(", m.group(1), re.I) and sueltas:
            grupo = re.search(r"GROUP\s+BY([^{}]*)", cuerpo_sin_iri, re.I)
            agrupadas = set(re.findall(r"[?$](\w+)", grupo.group(1))) if grupo else set()
            for v in sueltas:
                if v not in agrupadas:
                    problemas.append("Con COUNT/SUM/AVG, ?%s tiene que ir en GROUP BY" % v)
    sin_opcional, anterior = cuerpo_sin_iri, None
    opcionales = set()
    while anterior != sin_opcional:
        anterior = sin_opcional
        for bloque in re.findall(r"OPTIONAL\s*\{([^{}]*)\}", sin_opcional, re.I):
            opcionales.update(re.findall(r"[?$](\w+)", bloque))
        sin_opcional = re.sub(r"OPTIONAL\s*\{[^{}]*\}", " ", sin_opcional, flags=re.I)
    seguras = set(re.findall(r"[?$](\w+)", re.sub(r"FILTER[^\n]*", " ", sin_opcional, flags=re.I)[
        sin_opcional.find("{") + 1:])) if "{" in sin_opcional else set()
    for linea in re.findall(r"FILTER[^\n]*", sin_opcional, re.I):
        if re.search(r"\bBOUND\b|EXISTS|COALESCE", linea, re.I):
            continue
        for v in set(re.findall(r"[?$](\w+)", linea)) & (opcionales - seguras):
            problemas.append("El FILTER sobre ?%s está fuera del OPTIONAL: elimina las filas que no lo tienen" % v)
    if grafo:
        conocidos = {str(x) for t3 in grafo.g for x in t3 if isinstance(x, URIRef)}
        nombres = {grafo.corto(URIRef(u)): u for u in conocidos}
        for p, local in OrderedDict.fromkeys(qnames):
            if p not in grafo.prefijos or p == "xsd":
                continue
            if grafo.prefijos[p] + local not in conocidos:
                q = "%s:%s" % (p, local)
                cerca = difflib.get_close_matches(q, nombres, 1, 0.6)
                problemas.append("%s no aparece en el grafo%s" % (q, " (¿%s?)" % cerca[0] if cerca else ""))
        presentes = {(o.language or "").lower() for o in grafo.g.objects() if isinstance(o, Literal)}
        pedidos = set(re.findall(r'LANG\([^)]*\)\s*\)?\s*=\s*["\'](\w[\w-]*)["\']', consulta, re.I))
        pedidos |= set(re.findall(r'"@([A-Za-z][\w-]*)', consulta))
        for i in sorted(pedidos):
            if i.lower() not in presentes:
                hay = ", ".join("@" + x for x in sorted(presentes) if x) or "ninguna etiqueta"
                problemas.append("Pide textos en @%s y el grafo solo tiene %s" % (i, hay))
        try:
            grafo.g.query(consulta)
        except Exception as e:
            problemas.append("rdflib no la entiende: %s" % str(e).split("\n")[0])
    return problemas


# ---------------------------------------------------------------------------
# RECETAS PARA DBPEDIA Y WIKIDATA
# ---------------------------------------------------------------------------
# campo: (texto, propiedad en DBpedia, propiedad en Wikidata, es recurso con etiqueta)
CATALOGO = OrderedDict([
    ("productora", {
        "clase": ("dbo:Company", "wd:Q1762059"),
        "campos": OrderedDict([
            ("pais", ("país", "dbo:locationCountry", "wdt:P17", True)),
            ("fundacion", ("año o fecha de fundación", "dbo:foundingYear", "wdt:P571", False)),
            ("sede", ("sede", "dbo:headquarter", "wdt:P159", True)),
            ("fundador", ("fundador", "dbo:foundedBy", "wdt:P112", True)),
            ("web", ("página web", "foaf:homepage", "wdt:P856", False)),
        ])}),
    ("persona", {
        "clase": ("dbo:Person", "wd:Q5"),
        "campos": OrderedDict([
            ("nacimiento", ("fecha de nacimiento", "dbo:birthDate", "wdt:P569", False)),
            ("lugarNacimiento", ("lugar de nacimiento", "dbo:birthPlace", "wdt:P19", True)),
            ("nacionalidad", ("nacionalidad", "dbo:nationality", "wdt:P27", True)),
            ("ocupacion", ("ocupación", "dbo:occupation", "wdt:P106", True)),
            ("fallecimiento", ("fecha de fallecimiento", "dbo:deathDate", "wdt:P570", False)),
            ("premio", ("premios", "dbo:award", "wdt:P166", True)),
        ])}),
    ("pelicula", {
        "clase": ("dbo:Film", "wd:Q11424"),
        "campos": OrderedDict([
            ("director", ("director", "dbo:director", "wdt:P57", True)),
            ("actor", ("reparto", "dbo:starring", "wdt:P161", True)),
            ("pais", ("país de origen", "dbo:country", "wdt:P495", True)),
            ("estreno", ("fecha de estreno", "dbo:releaseDate", "wdt:P577", False)),
            ("duracion", ("duración", "dbo:runtime", "wdt:P2047", False)),
            ("genero", ("género", "dbo:genre", "wdt:P136", True)),
            ("guionista", ("guionista", "dbo:writer", "wdt:P58", True)),
            ("compositor", ("música", "dbo:musicComposer", "wdt:P86", True)),
            ("productora", ("productora", "dbo:productionCompany", "wdt:P272", True)),
            ("recaudacion", ("recaudación", "dbo:gross", "wdt:P2142", False)),
            ("presupuesto", ("presupuesto", "dbo:budget", "wdt:P2130", False)),
        ])}),
])


def receta(base, entidad, campos=(), parametro="nombre", ejemplo="", idioma="en", idioma_salida=None,
           por_iri=False, limite=1):
    """Consulta para un recurso buscado por nombre, por IRI, o un listado si no hay ejemplo."""
    lado = {"dbpedia": 0, "wikidata": 1}[base]
    ficha = CATALOGO[entidad]
    c = Consulta("iri", clase=ficha["clase"][0] if lado == 0 else None)
    c.muestra("iri", [])
    if por_iri:
        c.clase = None
        c.filtros.append({"ruta": [], "op": "=", "valor": Parametro(parametro, "<%s>" % ejemplo.strip("<>")),
                          "idioma": None, "conversion": None})
    elif ejemplo:
        # En Wikidata una productora puede ser estudio, empresa, distribuidora...: no se filtra por clase
        if lado:
            c.nombre = Parametro(parametro, ejemplo)
            if entidad != "productora":
                c.donde(["wdt:P31"], "=", ficha["clase"][1])
        else:
            c.donde(["rdfs:label"], "=", Parametro(parametro, ejemplo), idioma=idioma)
            c.filtros[-1]["texto"] = True
    else:
        if lado:
            c.donde(["wdt:P31"], "=", ficha["clase"][1])
        c.muestra("nombre", ["rdfs:label"], idioma=idioma)
        c.distinto = True
    for campo in campos:
        info = ficha["campos"][campo]
        ruta = [info[1 + lado]]
        if info[3]:
            c.muestra(campo, ruta + ["rdfs:label"], opcional=True, idioma=idioma_salida or idioma)
        else:
            c.muestra(campo, ruta, opcional=True)
    c.limite = limite
    return c


def falta_user_agent(carpeta="."):
    """Wikidata rechaza las peticiones de requests que no llevan User-Agent propio."""
    for ruta in (os.path.join(carpeta, "sparql.py"), os.path.join(carpeta, "flaskr", "sparql.py")):
        if os.path.exists(ruta):
            with open(ruta, encoding="utf-8-sig") as f:
                texto = f.read()
            if "requests." in texto and "user-agent" not in texto.lower():
                return ("%s no envía User-Agent y Wikidata lo rechaza (JSONDecodeError). Cambia la cabecera por:\n"
                        "           headers={'Accept': f, 'User-Agent': 'BDNR-Practica/1.0'}" % ruta)
    return None


def carpeta_de_ejecucion(ruta):
    """
    Desde qué carpeta hay que lanzar knowledge_graph.py. Los exámenes mezclan rutas: sparql.py puede
    buscar <carpeta actual>/flaskr/x.ttl y knowledge_graph.py, seeders/x.json (Enero 2026).
    Devuelve (carpeta o None, [lo que falta desde la raíz del proyecto]).
    """
    flaskr = os.path.dirname(os.path.abspath(ruta))
    sparql = os.path.join(flaskr, "sparql.py")
    textos = []
    for f in (ruta, sparql):
        if os.path.exists(f):
            with open(f, encoding="utf-8-sig") as abierto:
                textos.append(abierto.read())
    rutas = re.findall(r"open\(\s*['\"]([\w./-]+)['\"]\s*[,)](?!\s*['\"][wa])", textos[0]) if textos else []
    if len(textos) > 1:
        rutas += [x.lstrip("/") for x in re.findall(r"getcwd\(\)\s*\+\s*['\"]([^'\"]+)['\"]", textos[1])]
    raiz = os.path.dirname(flaskr)
    for carpeta in (raiz, flaskr):
        if all(os.path.exists(os.path.join(carpeta, x)) for x in rutas):
            return carpeta, []
    return None, [x for x in rutas if not os.path.exists(os.path.join(raiz, x))
                  and os.path.exists(os.path.join(flaskr, x))]


def programa_online(consulta, funcion, base, seeder=None, campo="name", guardar=None, cuantos=100):
    """Función + recorrido del seeder; con guardar, N ejemplos que no estén en el seeder."""
    if guardar:
        consulta.limite = cuantos + 50 if seeder else cuantos
    uno = not guardar
    trozos = ["import json", "import time", "from sparql import query", "", "",
              consulta.python(funcion, uno=uno, endpoint=base), ""]
    if not guardar:
        columnas = [s["var"] for s in consulta.salidas]
        trozos += ["with open('%s', encoding='utf-8') as f:" % seeder, "    datos = json.load(f)", "",
                   "for d in datos:", "    info = %s(d['%s']) or {}" % (funcion, campo),
                   "    print(d['%s'])" % campo]
        for c in columnas:
            corte = "[:4]" if c == "fundacion" else ""     # piden el año y Wikidata da la fecha
            trozos.append("    print('   %s:', info['%s']%s if '%s' in info else 'No disponible')"
                          % (c, c, corte, c))
        trozos += ["    time.sleep(1)     # para no saturar el servidor"]
    else:
        trozos.append("resultados = %s()" % funcion)
        if seeder:
            trozos += ["with open('%s', encoding='utf-8') as f:" % seeder,
                       "    conocidas = {d['%s'] for d in json.load(f)}" % campo,
                       "resultados = [r for r in resultados if r['nombre'] not in conocidas][:%d]" % cuantos]
        trozos += ["for r in resultados:",
                   "    print(r['iri'], '-', r['nombre'])", "",
                   "with open('%s', 'w', encoding='utf-8') as f:" % guardar,
                   "    json.dump(resultados, f, ensure_ascii=False, indent=2)"]
    return "\n".join(trozos) + "\n"


# ---------------------------------------------------------------------------
# ASISTENTE
# ---------------------------------------------------------------------------
class Salir(Exception):
    pass


class Volver(Exception):
    pass


class Asistente(object):
    def __init__(self, grafo=None):
        self.grafo = grafo
        self.ultima = None

    # --- preguntas --------------------------------------------------------
    def leer(self, mensaje, defecto=None):
        while True:
            try:
                r = input("   %s%s: " % (mensaje, " [%s]" % defecto if defecto not in (None, "") else "")).strip()
            except (EOFError, KeyboardInterrupt):
                raise Salir()
            if r == "<":
                raise Volver()
            if r.lower() == "q":
                raise Salir()
            if r == "?" and self.grafo:
                self.grafo.mapa()
                continue
            return r or ("" if defecto is None else str(defecto))

    def si_no(self, mensaje, defecto=True):
        r = self.leer(mensaje + (" (S/n)" if defecto else " (s/N)")).lower()
        return defecto if not r else r[0] in "sy1"

    def elige(self, mensaje, opciones, defecto=1):
        for i, o in enumerate(opciones, 1):
            print("     %2d) %s" % (i, o))
        while True:
            r = self.leer(mensaje, defecto)
            if r.isdigit() and 1 <= int(r) <= len(opciones):
                return int(r) - 1
            parecidas = [i for i, o in enumerate(opciones) if r.lower() in o.split("  ")[0].lower()]
            if len(parecidas) == 1:
                return parecidas[0]
            print("     Escribe un número del 1 al %d" % len(opciones))

    # --- recorrido del grafo ----------------------------------------------
    def elige_clase(self, mensaje="¿De qué clase son los recursos que se piden?"):
        clases = list(self.grafo.clases)
        i = self.elige(mensaje, ["%s  (%d)" % (self.grafo.corto(c), len(self.grafo.clases[c])) for c in clases])
        return self.grafo.corto(clases[i])

    def elige_ruta(self, clase, mensaje):
        """Baja por el grafo hasta el dato: devuelve (ruta, idiomas del valor final)."""
        nodos, ruta = self.grafo.nodos(clase), []
        while True:
            props = list(self.grafo.propiedades(nodos).values())
            if not props:
                return ruta, Counter()
            textos = []
            for p in props:
                que, notas = self.grafo.describe(p, len(nodos))
                textos.append("%-20s  %s  p. ej. %s%s" % (p.qname, que, ", ".join(p.ejemplos)[:40],
                                                          "  [%s]" % notas if notas else ""))
            entrantes = sorted({self.grafo.corto(p) for n in nodos for _, p in self.grafo.g.subject_predicates(n)
                                if p != RDF.type})
            textos += ["^%s  (al revés: quién apunta aquí)" % e for e in entrantes]
            i = self.elige(mensaje if not ruta else "¿Y desde ahí?", textos)
            prop = props[i].qname if i < len(props) else "^" + entrantes[i - len(props)]
            ruta.append(prop)
            nodos = self.grafo.paso(nodos, prop)
            if i < len(props) and not props[i].recursos:
                return ruta, props[i].idiomas
            if self.si_no("%s lleva a otro recurso. ¿Quieres un dato suyo (nombre, etc.)? Si no, su IRI" % prop):
                continue
            return ruta, Counter()

    def pide_salidas(self, c, clase):
        print("\n   Datos que hay que devolver (sin contar la IRI).")
        while True:
            ruta, idiomas = self.elige_ruta(clase, "¿Qué dato?")
            propuesta = nombre_local(ruta[-1])
            if propuesta == "label":
                propuesta = nombre_local(ruta[-2]) + "Name" if len(ruta) > 1 else "nombre"
            var = self.leer("Nombre de la variable (el que diga el enunciado)", propuesta)
            idioma, distintos = None, [i for i in idiomas if i]
            if len(idiomas) > 1:
                idioma = self.leer("Hay textos en %s. ¿Cuál? (vacío = todos)" % ", ".join(distintos),
                                   "es" if "es" in distintos else "en" if "en" in distintos else "") or None
            elif distintos:
                print("     Solo hay textos en @%s: no hace falta FILTER de idioma." % distintos[0])
            con, total = self.grafo.cobertura(clase, ruta, idioma)
            falta = total - con
            if falta:
                print("     Falta en %d de %d recursos." % (falta, total))
            opcional = self.si_no("¿Puede faltar? (OPTIONAL)", bool(falta))
            if falta and not opcional:
                aviso("Los %d recursos sin ese dato desaparecerán del resultado" % falta)
            c.muestra(var, ruta, opcional, idioma)
            if not self.si_no("¿Otro dato?", False):
                return

    def pide_filtros(self, c, clase, primera):
        while self.si_no(primera, True) if not c.filtros else self.si_no("¿Otra condición?", False):
            ruta, _ = self.elige_ruta(clase, "¿Sobre qué dato es la condición?")
            ops = ["=", "!=", ">", ">=", "<", "<=", "contiene", "empieza", "regex"]
            op = ops[self.elige("Comparación", ["igual", "distinto", "mayor", "mayor o igual", "menor",
                                                "menor o igual", "contiene el texto", "empieza por",
                                                "expresión regular"])]
            valor = self.leer("Valor (uno que exista, para probar)")
            idioma, conversion = self.grafo.ajusta_filtro(clase, ruta, valor)
            if op in ("contiene", "empieza", "regex"):
                idioma = conversion = None
            if self.si_no("¿Ese valor es un parámetro de la función?", not c.parametros()):
                valor = Parametro(variable_valida(self.leer("Nombre del parámetro", nombre_local(ruta[-1]))), valor)
            c.donde(ruta, op, valor, idioma, conversion)
            c.filtros[-1]["texto"] = idioma is not None

    def pide_final(self, c):
        columnas = [s["var"] for s in c.salidas] + [a["var"] for a in c.agregados]
        if self.si_no("¿Ordenar?", False):
            i = self.elige("¿Por cuál?", columnas)
            c.orden.append((columnas[i], self.si_no("¿De mayor a menor?", bool(c.agregados))))
        n = self.leer("¿Límite de filas? (vacío = todas)")
        if n.isdigit():
            c.limite = int(n)

    # --- resultado --------------------------------------------------------
    def entrega(self, c, base=None):
        consulta = c.sparql()
        titulo("CONSULTA")
        print(consulta)
        ejecuta = (lambda t: ejecuta_online(t, base)) if base else self.grafo.ejecuta
        if not base or self.si_no("¿Ejecutarla ahora en %s?" % base):
            columnas, filas = ejecuta(consulta)
            titulo("RESULTADO")
            tabla(filas, columnas)
            if not filas and not base:
                for d in diagnostico(c, ejecuta):
                    aviso(d)
            claves = [f.get(c.sujeto) for f in filas if f.get(c.sujeto)]
            if len(claves) > len(set(claves)):
                aviso("Hay recursos repetidos: alguno tiene varios valores en un dato (o en varios idiomas)")
        with open(HISTORIAL, "a", encoding="utf-8") as f:
            f.write(consulta + "\n\n")
        self.ultima = c
        if self.si_no("¿Generar la función de Python?"):
            funcion = variable_valida(self.leer("Nombre de la función", "get_info"))
            uno = self.si_no("¿Devuelve un solo diccionario (q[0])? Si no, la lista entera", c.limite == 1)
            titulo("PEGAR EN knowledge_graph.py")
            print(c.python(funcion, uno, base))

    # --- opciones del menú ------------------------------------------------
    def op_ficha(self):
        clase = self.elige_clase()
        c = Consulta("iri", clase, self.grafo.prefijos)
        c.muestra(self.leer("Nombre de la variable para la IRI", "iri"), [])
        self.pide_filtros(c, clase, "¿Hay alguna condición (tipo, nombre, año...)?")
        self.pide_salidas(c, clase)
        self.pide_final(c)
        self.entrega(c)

    def op_agrupa(self):
        clase = self.elige_clase("¿Qué se cuenta o se suma?")
        c = Consulta(nombre_local(clase).lower(), clase, self.grafo.prefijos)
        funciones = ["COUNT", "SUM", "AVG", "MIN", "MAX"]
        f = funciones[self.elige("Cálculo", ["contar", "sumar", "media", "mínimo", "máximo"])]
        ruta = [] if f == "COUNT" else self.elige_ruta(clase, "¿Qué dato se calcula?")[0]
        if self.si_no("¿Agrupado por algo («por cada...»)?"):
            por, _ = self.elige_ruta(clase, "¿Por cada qué?")
            c.muestra(self.leer("Nombre de esa columna", nombre_local(por[-2] if len(por) > 1 else por[-1])), por)
        c.calcula(f, self.leer("Nombre del resultado", "total"), ruta, distinto=f == "COUNT")
        if c.salidas and self.si_no("¿Quedarse solo con grupos de más de N? (HAVING)", False):
            c.tener.append((c.agregados[0]["var"], ">", self.leer("N", "1")))
        self.pide_final(c)
        self.entrega(c)

    def op_ausente(self):
        clase = self.elige_clase()
        c = Consulta("iri", clase, self.grafo.prefijos).muestra("iri", [])
        c.sin(self.elige_ruta(clase, "¿Qué dato NO deben tener?")[0])
        self.entrega(c)

    def op_manual(self):
        print("   Escribe o pega la consulta. Termina con una línea que solo tenga un punto y coma (;)")
        lineas = []
        while True:
            try:
                linea = input()
            except (EOFError, KeyboardInterrupt):
                raise Salir()
            if linea.strip() == ";":
                break
            lineas.append(linea)
        consulta = "\n".join(lineas)
        problemas = revisa(consulta, self.grafo)
        for p in problemas:
            aviso(p)
        columnas, filas = self.grafo.ejecuta(consulta)
        tabla(filas, columnas)

    def op_revisar(self):
        revisa_fichero(self.leer("Fichero .py o .rq", "knowledge_graph.py"), self.grafo, {}, self)

    def op_online(self):
        base = ["wikidata", "dbpedia"][self.elige("¿Dónde?", ["Wikidata", "DBpedia"])]
        entidad = list(CATALOGO)[self.elige("¿Sobre qué?", list(CATALOGO))]
        modo = self.elige("¿Qué piden?", ["Datos de cada elemento de un seeder, por su nombre",
                                          "Datos de un recurso del que ya tengo la IRI (campo uri)",
                                          "N ejemplos cualquiera (IRI y nombre)"])
        ficha = CATALOGO[entidad]["campos"]
        campos, seeder = [], None
        if modo < 2:
            for i, (k, v) in enumerate(ficha.items(), 1):
                print("     %2d) %s" % (i, v[0]))
            numeros = self.leer("Datos, separados por comas (vacío = solo la IRI)")
            campos = [list(ficha)[int(n) - 1] for n in re.findall(r"\d+", numeros) if 0 < int(n) <= len(ficha)]
            ejemplo = self.leer("Nombre en inglés para probar" if modo == 0 else "IRI para probar")
            salida = self.leer("Idioma de los datos", "es" if base == "wikidata" else "en")
            c = receta(base, entidad, campos, "nombre" if modo == 0 else "uri", ejemplo, "en", salida, modo == 1)
        else:
            cuantos = self.leer("¿Cuántos?", "100")
            cuantos = int(cuantos) if cuantos.isdigit() else 100
            c = receta(base, entidad, limite=cuantos)
        self.entrega(c, base)
        if base == "wikidata" and falta_user_agent():
            aviso(falta_user_agent())
        if modo == 0 and self.si_no("¿Generar también el recorrido del seeder?"):
            seeder = self.leer("Fichero", "seeders/production.json")
            print(programa_online(c, "get_info", base, seeder, self.leer("Campo con el nombre", "name")))
        elif modo == 2 and self.si_no("¿Generar también el guardado en JSON?"):
            guardar = self.leer("Fichero que hay que escribir", "seeders/production_extra.json")
            seeder = self.leer("Fichero con las que ya tienes, para no repetirlas (vacío = ninguno)",
                               "seeders/production.json" if entidad == "productora" else "")
            print(programa_online(c, "other_examples", base, seeder or None, guardar=guardar, cuantos=cuantos))

    def menu(self):
        opciones = []
        if self.grafo:
            opciones = [("Buscar recursos y sacar sus datos  (lo que cae en el examen)", self.op_ficha),
                        ("Contar, sumar o hacer medias por grupos", self.op_agrupa),
                        ("Recursos a los que les falta un dato  (NOT EXISTS)", self.op_ausente),
                        ("Pegar una consulta, revisarla y ejecutarla", self.op_manual),
                        ("Ver el mapa del grafo", self.grafo.mapa)]
        otras = [("Revisar las consultas de un .py o .rq", self.op_revisar),
                 ("DBpedia y Wikidata  (exámenes con internet)", self.op_online)]
        opciones += otras if self.grafo else otras[::-1]        # sin .ttl, lo primero es internet
        while True:
            titulo("MENÚ")
            try:
                i = self.elige("Opción  (< vuelve, q sale, ? mapa)", [o[0] for o in opciones])
                opciones[i][1]()
            except Volver:
                continue
            except ErrorConsulta as e:
                aviso(str(e))
            except Salir:
                print()
                return


# ---------------------------------------------------------------------------
# LÍNEA DE COMANDOS
# ---------------------------------------------------------------------------
def revisa_fichero(ruta, grafo, valores, asistente=None):
    """Devuelve el número de consultas con problemas."""
    if not os.path.exists(ruta):
        raise ErrorConsulta("No existe %s" % ruta)
    if ruta.lower().endswith(".py"):
        consultas = consultas_de_python(ruta, valores)
    else:
        with open(ruta, encoding="utf-8-sig") as f:
            consultas = [(1, f.read(), [])]
    if not consultas:
        aviso("No hay ninguna consulta SPARQL en %s" % ruta)
        return 1
    malas = 0
    problema = falta_user_agent(os.path.dirname(ruta) or ".")
    if problema and any("wdt:" in c[1] or "wikidata" in c[1] for c in consultas):
        aviso(problema)
        malas += 1
    if ruta.lower().endswith(".py"):
        carpeta, copiar = carpeta_de_ejecucion(ruta)
        if copiar:
            nombre = os.path.basename(os.path.dirname(os.path.abspath(ruta)))
            aviso("Tal como está no arranca desde ninguna carpeta: sparql.py y %s buscan los ficheros en sitios "
                  "distintos.\n           Desde la carpeta que contiene %s, sin tocar código:" % (
                      os.path.basename(ruta), nombre))
            for d in sorted({x.split("/")[0] for x in copiar}):
                print("               Copy-Item -Recurse %s\\%s %s" % (nombre, d, d))
            print("               python %s\\%s" % (nombre, os.path.basename(ruta)))
    for linea, texto, faltan in consultas:
        titulo("%s, línea %d" % (os.path.basename(ruta), linea))
        for nombre in OrderedDict.fromkeys(faltan):
            valor = asistente.leer("Valor de prueba para %s" % nombre) if asistente else "PRUEBA"
            texto = texto.replace("\x01%s\x02" % nombre, valor)
        problemas = revisa(texto, grafo)
        for p in problemas:
            aviso(p)
        malas += bool(problemas)
        if not problemas:
            correcto("Sin errores conocidos")
        if grafo and not (faltan and not asistente):
            try:
                columnas, filas = grafo.ejecuta(texto)
                tabla(filas, columnas)
            except ErrorConsulta as e:
                aviso(str(e))
        elif faltan:
            print("   Para ejecutarla: " + " ".join('--probar %s="..."' % n for n in OrderedDict.fromkeys(faltan)))
    return malas


def ruta_de_texto(texto):
    """'iot:locatedIn/rdfs:label' -> lista. '.' es el propio recurso."""
    if texto in (".", ""):
        return []
    return re.findall(r"\^?(?:<[^>]+>|[^/<>]+)", texto)


def busca_ttl():
    hallados = [f for patron in ("*.ttl", "flaskr/*.ttl", "*/flaskr/*.ttl") for f in sorted(glob.glob(patron))]
    return list(OrderedDict.fromkeys(os.path.normpath(f) for f in hallados))


def main(argumentos=None):
    p = argparse.ArgumentParser(description="Asistente de consultas SPARQL", add_help=True)
    p.add_argument("fichero", nargs="?", help="grafo .ttl")
    p.add_argument("--mapa", action="store_true", help="imprime el mapa del grafo y termina")
    p.add_argument("--online", action="store_true", help="recetas de DBpedia y Wikidata")
    p.add_argument("--revisar", metavar="FICHERO", help="revisa las consultas de un .py o .rq")
    p.add_argument("--probar", action="append", default=[], metavar="PARAM=VALOR")
    p.add_argument("--clase", help="genera sin preguntas: clase de los recursos, p. ej. iot:Sensor")
    p.add_argument("--parametro", action="append", default=[], metavar="PARAM=RUTA",
                   help="condición de igualdad, p. ej. sensor_type=iot:hasType")
    p.add_argument("--salida", action="append", default=[], metavar="VAR=RUTA[?]",
                   help="dato pedido; '.' es la IRI y ? al final lo hace OPTIONAL")
    p.add_argument("--funcion", default="get_info")
    p.add_argument("--uno", action="store_true", help="la función devuelve q[0] y se añade LIMIT 1")
    a = p.parse_args(argumentos)
    valores = dict(v.split("=", 1) for v in a.probar if "=" in v)
    try:
        ruta = a.fichero
        if not ruta and not a.online:
            hallados = busca_ttl()
            if len(hallados) == 1:
                ruta = hallados[0]
            elif hallados:
                ruta = hallados[Asistente().elige("¿Qué grafo?", hallados)]
            elif not a.revisar:
                aviso("No hay ningún .ttl aquí: solo están disponibles las opciones sin grafo")
        grafo = Grafo(ruta) if ruta else None
        if a.revisar:
            return 1 if revisa_fichero(a.revisar, grafo, valores) else 0
        if a.mapa:
            if not grafo:
                raise ErrorConsulta("Indica el fichero .ttl")
            grafo.mapa()
            return 0
        if a.clase:
            if not grafo:
                raise ErrorConsulta("Indica el fichero .ttl")
            c = Consulta("iri", a.clase, grafo.prefijos)
            for texto in a.salida:
                var, _, camino = texto.partition("=")
                c.muestra(var, ruta_de_texto(camino.rstrip("?")), camino.endswith("?"))
            for texto in a.parametro:
                nombre, _, camino = texto.partition("=")
                camino, valor = ruta_de_texto(camino), valores.get(nombre, "")
                idioma, conversion = grafo.ajusta_filtro(a.clase, camino, valor or "x")
                c.donde(camino, "=", Parametro(nombre, valor), idioma, conversion)
                c.filtros[-1]["texto"] = idioma is not None
            c.limite = 1 if a.uno else None
            for s in c.salidas:
                con, total = grafo.cobertura(a.clase, s["ruta"])
                if s["ruta"] and con < total and not s["opcional"]:
                    aviso("?%s falta en %d de %d recursos y no es OPTIONAL" % (s["var"], total - con, total))
            print(c.python(a.funcion, a.uno))
            if set(c.parametros()) <= set(valores):
                columnas, filas = grafo.ejecuta(c.sparql())
                tabla(filas, columnas)
                for d in ([] if filas else diagnostico(c, grafo.ejecuta)):
                    aviso(d)
            return 0
        if grafo:
            grafo.mapa()
        Asistente(grafo).menu()
        return 0
    except ErrorConsulta as e:
        aviso(str(e))
        return 2
    except (Salir, Volver):
        return 0


if __name__ == "__main__":
    sys.exit(main())
