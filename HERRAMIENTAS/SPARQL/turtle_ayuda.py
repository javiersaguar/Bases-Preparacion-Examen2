# -*- coding: utf-8 -*-
"""
ASISTENTE DE RDF Y TURTLE (preguntas de teoría de datos enlazados)

    python turtle_ayuda.py                          menú
    python turtle_ayuda.py contar grafo.ttl         sujetos, predicados, objetos, literales, blank nodes
    python turtle_ayuda.py compactar grafo.ttl      triplas sueltas -> Turtle con ; y ,
    python turtle_ayuda.py triplas grafo.ttl        Turtle -> una tripla por línea
    python turtle_ayuda.py validar grafo.ttl        dice en qué línea está el error y cómo arreglarlo
    python turtle_ayuda.py unir a.ttl b.ttl         junta grafos y avisa de los blank nodes
    python turtle_ayuda.py dibujar grafo.ttl        diagrama Mermaid y versión en texto
    python turtle_ayuda.py tabla datos.csv --clase schema:Movie --id titulo
                                                    tabla o CSV -> Turtle

Con  -o salida.ttl  guarda el resultado. En el menú se puede pegar el texto en vez de dar un fichero.
Necesita rdflib (pip install rdflib).
"""
import argparse
import csv
import io
import os
import re
import sys
import unicodedata
from collections import OrderedDict

from sparql_ayuda import (PREFIJOS, Asistente, ErrorConsulta, Salir, Volver, aviso, correcto,
                          pinta, rdflib, tabla, titulo)

if rdflib is not None:
    from rdflib import RDF, XSD, BNode, Literal, URIRef

__version__ = "1.0"
EJEMPLO = "http://example.org/"
RELATIVA = "http://relativa.invalid/"        # base de las IRI sin dominio, como <bob@example.com>
# Nombre de columna -> propiedad habitual. Lo que no esté aquí va al vocabulario propio (ex:)
VOCABULARIO = [
    (r"^(nombre|name|titulo|title)$", "rdfs:label"),
    (r"^(director|directora)$", "schema:director"),
    (r"^(autor|autora|author)$", "schema:author"),
    (r"^(actor|actriz|reparto|actores)$", "schema:actor"),
    (r"^(fecha_?nacimiento|nacimiento|birth_?date)$", "schema:birthDate"),
    (r"^(anio|ano|year|fecha|estreno|fecha_?publicacion)$", "schema:datePublished"),
    (r"^(genero|genre)$", "schema:genre"),
    (r"^(duracion|duration)$", "schema:duration"),
    (r"^(edad|age)$", "foaf:age"),
    (r"^(correo|email|mail)$", "foaf:mbox"),
    (r"^(web|url|pagina)$", "foaf:homepage"),
    (r"^(conoce|knows)$", "foaf:knows"),
    (r"^(precio|price)$", "schema:price"),
    (r"^(descripcion|description)$", "schema:description"),
    (r"^(isbn)$", "schema:isbn"),
    (r"^(paginas|pages)$", "schema:numberOfPages"),
]


def exige_rdflib():
    if rdflib is None:
        raise ErrorConsulta("Falta rdflib. Instálalo con:  python -m pip install rdflib")


def sin_tildes(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")


def nombre_iri(texto):
    """«El señor de los anillos» -> El_senor_de_los_anillos (válido detrás de ex:)."""
    limpio = re.sub(r"[^A-Za-z0-9]+", "_", sin_tildes(texto)).strip("_")
    return limpio or "recurso"


# ---------------------------------------------------------------------------
# LEER Y VALIDAR
# ---------------------------------------------------------------------------
def completa_prefijos(texto):
    """En los enunciados se suelen omitir los @prefix: añade los conocidos que falten."""
    limpio = re.sub(r'"(?:[^"\\\n]|\\.)*"|<[^>\n]*>|#[^\n]*', " ", texto)
    declarados = set(re.findall(r"(?:@prefix|PREFIX)\s+([\w-]*)\s*:", limpio, re.I))
    cuerpo = re.sub(r"(?:@prefix|PREFIX)\s+[\w-]*\s*:", " ", limpio, flags=re.I)
    usados = set(re.findall(r"(?<![\w:?])([A-Za-z][\w-]*|):(?=[\w])", cuerpo)) - {"_"}
    faltan = sorted(usados - declarados)
    lineas = ["@prefix %s: <%s> ." % (p, PREFIJOS.get(p, EJEMPLO + (p + "/" if p else ""))) for p in faltan]
    return "\n".join(lineas + [texto]) if lineas else texto, faltan


def pistas(texto):
    """Errores típicos al escribir Turtle a mano."""
    salida, abierta = [], 0
    for n, linea in enumerate(texto.split("\n"), 1):
        limpia = re.sub(r'"(?:[^"\\]|\\.)*"', '""', linea)
        limpia = re.sub(r"<[^>]*>", "<>", limpia)
        limpia = re.sub(r"#.*", "", limpia).strip()
        if not limpia:
            continue
        if limpia.count('"') % 2:
            salida.append("Línea %d: comillas sin cerrar" % n)
        if re.match(r"@prefix\b", limpia) and not limpia.endswith("."):
            salida.append("Línea %d: @prefix termina en punto" % n)
        if re.match(r"PREFIX\b", limpia) and limpia.endswith("."):
            salida.append("Línea %d: PREFIX (estilo SPARQL) va sin punto; con punto es @prefix" % n)
        if re.search(r"\[\s*\w*$|^[^\[]*\]", limpia) and limpia.count("[") != limpia.count("]"):
            abierta += limpia.count("[") - limpia.count("]")
        if re.search(r"[;,]\s*\.$", limpia):
            salida.append("Línea %d: sobra el ; o la , antes del punto" % n)
        m = re.search(r"(?<=\s)([A-Za-zÁ-ú]+)(?=\s*[;,.]?$)", limpia)
        if m and m.group(1) not in ("true", "false", "a") and ":" in limpia and not limpia.startswith("@"):
            salida.append("Línea %d: «%s» no lleva prefijo ni comillas" % (n, m.group(1)))
    ultima = re.sub(r"#[^\n<>]*$", "", texto.strip()).strip()
    if ultima and not ultima.endswith((".", "}")):
        salida.append("Falta el punto final de la última tripla")
    if abierta:
        salida.append("Hay corchetes [ ] sin emparejar")
    return salida


def lee_texto(texto, avisa=True):
    """Texto Turtle -> grafo de rdflib."""
    exige_rdflib()
    completo, faltan = completa_prefijos(texto)
    if faltan and avisa:
        aviso("Faltan los @prefix de: %s (los pongo yo; en el examen, escríbelos)" % ", ".join(
            p + ":" for p in faltan))
    g = rdflib.Graph(bind_namespaces="none")
    try:
        g.parse(data=completo, format="turtle", publicID=RELATIVA)
    except Exception as e:
        detalle = str(e)
        m = re.search(r"at line (\d+)", detalle)
        donde = " en la línea %d" % (int(m.group(1)) - len(faltan)) if m else ""
        motivo = re.search(r"Bad syntax \((.*?)\) at", detalle, re.S)
        raise ErrorConsulta("\n".join(
            ["Turtle incorrecto%s: %s" % (donde, motivo.group(1) if motivo else detalle.split("\n")[0])]
            + ["           " + p for p in pistas(texto)]))
    ligados = dict(g.namespaces())
    for p, u in PREFIJOS.items():                    # vocabularios escritos con la IRI completa
        if p not in ligados and u not in map(str, ligados.values()) and any(
                str(x).startswith(u) for t in g for x in t if isinstance(x, URIRef) and x != RDF.type):
            g.bind(p, u)
    return g


def lee(ruta):
    if not os.path.exists(ruta):
        raise ErrorConsulta("No existe %s" % ruta)
    with open(ruta, encoding="utf-8-sig") as f:
        texto = f.read()
    ext = os.path.splitext(ruta)[1].lower()
    if ext in (".rdf", ".xml", ".jsonld"):
        exige_rdflib()
        g = rdflib.Graph(bind_namespaces="none")
        g.parse(data=texto, format="xml" if ext != ".jsonld" else "json-ld")
        return g
    return lee_texto(texto)


# ---------------------------------------------------------------------------
# CONTAR
# ---------------------------------------------------------------------------
def muestra(g, termino):
    if isinstance(termino, BNode):
        return "_:" + str(termino)[-6:]
    if isinstance(termino, Literal):
        tipo = str(termino.datatype or "")
        if tipo.startswith(str(XSD)):
            local = tipo[len(str(XSD)):]
            if (local == "integer" and re.match(r"^[+-]?\d+$", termino)
                    or local == "decimal" and re.match(r"^[+-]?\d*\.\d+$", termino)
                    or local == "boolean" and str(termino) in ("true", "false")):
                return str(termino)                      # Turtle los admite sin comillas
            return "%s^^xsd:%s" % (Literal(str(termino)).n3(), local)
        return termino.n3()
    if termino == RDF.type:
        return "rdf:type"
    if str(termino).startswith(RELATIVA):
        return "<%s>" % str(termino)[len(RELATIVA):]
    for p, base in g.namespaces():
        if str(termino).startswith(str(base)) and re.match(r"^[\w.-]+$", str(termino)[len(str(base)):]):
            return "%s:%s" % (p, str(termino)[len(str(base)):])
    return "<%s>" % termino


def cuenta(g):
    """Todo cuenta términos distintos. Un literal con otro idioma o tipo es otro literal."""
    s, p, o = set(g.subjects()), set(g.predicates()), set(g.objects())
    recursos = {x for t in g for x in t if isinstance(x, URIRef)}
    return OrderedDict([
        ("Triplas", set(g)),
        ("Sujetos distintos", s),
        ("Predicados distintos", p),
        ("Objetos distintos", o),
        ("  de ellos, literales", {x for x in o if isinstance(x, Literal)}),
        ("  de ellos, recursos (IRI)", {x for x in o if isinstance(x, URIRef)}),
        ("  de ellos, blank nodes", {x for x in o if isinstance(x, BNode)}),
        ("Blank nodes en total", {x for x in s | o if isinstance(x, BNode)}),
        ("Nodos del grafo (sujetos u objetos)", s | o),
        ("Sujetos que también son objetos", s & o),
        ("IRIs distintas en total", recursos),
    ])


def informe(g):
    titulo("RECUENTO")
    for nombre, conjunto in cuenta(g).items():
        detalle = ""
        if nombre != "Triplas" and conjunto:
            nombres = sorted(muestra(g, x) for x in conjunto)
            detalle = ", ".join(nombres[:8]) + (" ..." if len(nombres) > 8 else "")
        print("   %-38s %3d   %s" % (nombre, len(conjunto), detalle[:110]))
    if any(p == RDF.type for p in g.predicates()):
        print("   «a» es rdf:type: cuenta como predicado, y la clase cuenta como objeto.")


# ---------------------------------------------------------------------------
# ESCRIBIR TURTLE
# ---------------------------------------------------------------------------
def cabecera(g, usados=None):
    prefijos = dict(((p, str(u)) for p, u in g.namespaces()), xsd=str(XSD))
    if usados is None:
        usados = {p for p, u in prefijos.items() if any(
            str(x).startswith(u) or p == "xsd" and str(getattr(x, "datatype", "")).startswith(u)
            for t in g for x in t if x != RDF.type)}
    lineas = ["@prefix %s: <%s> ." % (p, prefijos[p]) for p in sorted(usados) if p in prefijos]
    return "\n".join(lineas) + "\n\n" if lineas else ""


def compacta(g):
    """Turtle agrupado: ; repite sujeto, , repite sujeto y predicado, [ ] para blank nodes."""
    orden = OrderedDict()
    for s in sorted(set(g.subjects()), key=lambda x: (isinstance(x, BNode), str(x))):
        orden[s] = True
    usos = {}
    for _, _, o in g:
        if isinstance(o, BNode):
            usos[o] = usos.get(o, 0) + 1
    nombres, usados = {}, set()

    def texto(t):
        r = "a" if t == RDF.type else muestra(g, t)
        m = re.match(r"^([\w-]*):", r) if isinstance(t, URIRef) else None
        if m:
            usados.add(m.group(1))
        if isinstance(t, Literal) and t.datatype:
            if "^^xsd:" in r:
                usados.add("xsd")
        return r

    def en_ciclo(b, visto):
        if b in visto:
            return True
        return any(en_ciclo(o, visto | {b}) for o in g.objects(b) if isinstance(o, BNode))

    def objeto(o, sangria):
        if isinstance(o, BNode):
            if usos.get(o) == 1 and not en_ciclo(o, set()):
                dentro = cuerpo(o, sangria + 4)
                return "[\n%s%s\n%s]" % (" " * (sangria + 4), dentro, " " * sangria) if dentro else "[]"
            return nombres.setdefault(o, "_:b%d" % (len(nombres) + 1))
        return texto(o)

    def cuerpo(s, sangria):
        partes = []
        for p in sorted(set(g.predicates(s)), key=lambda x: (x != RDF.type, str(x))):
            objetos = [objeto(o, sangria) for o in sorted(g.objects(s, p), key=str)]
            partes.append("%s %s" % (texto(p), " , ".join(objetos)))
        return (" ;\n" + " " * sangria).join(partes)

    bloques = []
    for s in orden:
        if isinstance(s, BNode):
            if usos.get(s) == 1 and not en_ciclo(s, set()):
                continue                               # ya sale dentro de los corchetes
            cabeza = nombres.setdefault(s, "_:b%d" % (len(nombres) + 1)) if usos.get(s) else "[]"
        else:
            cabeza = texto(s)
        bloques.append("%s %s ." % (cabeza, cuerpo(s, 4)))
    return cabecera(g, usados) + "\n\n".join(bloques) + "\n"


def triplas(g):
    return cabecera(g) + "\n".join(sorted("%s %s %s ." % (
        muestra(g, s), "a" if p == RDF.type else muestra(g, p), muestra(g, o)) for s, p, o in g)) + "\n"


# ---------------------------------------------------------------------------
# UNIR Y DIBUJAR
# ---------------------------------------------------------------------------
def une(grafos):
    """La unión de RDF: las triplas iguales se funden y los blank nodes NO."""
    total = rdflib.Graph(bind_namespaces="none")
    for i, g in enumerate(grafos):
        for p, u in g.namespaces():
            total.bind(p, u)
        propios = {}

        def cambia(x, i=i, propios=propios):
            return propios.setdefault(x, BNode("g%d%s" % (i + 1, x))) if isinstance(x, BNode) else x
        for t in g:
            total.add(tuple(cambia(x) for x in t))
    suma = sum(len(g) for g in grafos)
    notas = ["%s = %d triplas; tras unir quedan %d%s" % (
        " + ".join(str(len(g)) for g in grafos), suma, len(total),
        " (%d repetidas)" % (suma - len(total)) if suma != len(total) else "")]
    if sum(any(isinstance(x, BNode) for t in g for x in t) for g in grafos) > 1:
        notas.append("Los blank nodes de cada fichero son distintos aunque se llamen igual (_:b1): "
                     "no se funden. Para identificar lo mismo en los dos hace falta una IRI.")
    return total, notas


def dibuja(g):
    """Diagrama Mermaid: óvalos para recursos, cajas para literales."""
    ids, lineas = {}, ["graph LR"]

    def nodo(x):
        if isinstance(x, Literal):                       # cada literal se dibuja aparte
            clave = "L%d" % len(ids)
            ids[clave] = clave
            return '%s["%s"]' % (clave, muestra(g, x).replace('"', "'"))
        if x not in ids:
            ids[x] = "N%d" % len(ids)
        return '%s(["%s"])' % (ids[x], "blank node" if isinstance(x, BNode) else muestra(g, x))
    texto = []
    for s, p, o in sorted(g):
        pred = "a" if p == RDF.type else muestra(g, p)
        lineas.append("    %s -- %s --> %s" % (nodo(s), pred, nodo(o)))
        objeto = "[%s]" % muestra(g, o) if isinstance(o, Literal) else "(%s)" % muestra(g, o)
        texto.append("   (%s) --%s--> %s" % (muestra(g, s), pred, objeto))
    return "\n".join(lineas), "\n".join(texto)


# ---------------------------------------------------------------------------
# TABLA O CSV A TURTLE
# ---------------------------------------------------------------------------
def lee_tabla(texto):
    """CSV con coma, punto y coma o tabulador; también tablas con barras |."""
    lineas = [l for l in texto.strip().split("\n") if l.strip() and not re.match(r"^[\s|:+-]+$", l)]
    if not lineas:
        raise ErrorConsulta("La tabla está vacía")
    if lineas[0].count("|") >= 1:
        filas = [[c.strip() for c in l.strip().strip("|").split("|")] for l in lineas]
    else:
        sep = max(",;\t", key=lineas[0].count)
        filas = [[c.strip() for c in f] for f in csv.reader(io.StringIO("\n".join(lineas)), delimiter=sep)]
    cabecera = [re.sub(r"\W+", "_", sin_tildes(c).lower().replace("ñ", "n")).strip("_") for c in filas[0]]
    for i, f in enumerate(filas[1:], 2):
        if len(f) != len(cabecera):
            aviso("La fila %d tiene %d celdas y la cabecera %d" % (i, len(f), len(cabecera)))
    return cabecera, [dict(zip(cabecera, f)) for f in filas[1:]]


def propiedad(columna):
    for patron, p in VOCABULARIO:
        if re.match(patron, columna):
            return p
    return "ex:" + columna


def literal(valor, idioma=None):
    if re.match(r"^[+-]?\d+$", valor) and not re.match(r"^0\d", valor):
        return Literal(int(valor))
    if re.match(r"^[+-]?\d+\.\d+$", valor):
        return Literal(valor, datatype=XSD.decimal)
    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", valor)
    if m:
        valor = "%s-%02d-%02d" % (m.group(3), int(m.group(2)), int(m.group(1)))
    if re.match(r"^\d{4}-\d{2}-\d{2}$", valor):
        return Literal(valor, datatype=XSD.date)
    if valor.lower() in ("true", "false"):
        return Literal(valor.lower() == "true")
    return Literal(valor, lang=idioma) if idioma else Literal(valor)


def tabla_a_grafo(cabecera, filas, clase, columna_id, recursos=None, mapa=None, idioma=None):
    """
    recursos: {columna: clase} para las celdas que son otro recurso (se crean con su rdfs:label).
    Una celda vacía no genera tripla. Varios valores en una celda se separan con ; o con / .
    """
    exige_rdflib()
    recursos, mapa = recursos or {}, mapa or {}
    prefijos = dict(PREFIJOS, ex=EJEMPLO)
    g = rdflib.Graph(bind_namespaces="none")
    for p, u in prefijos.items():
        g.bind(p, u)

    def iri(q):
        if q.startswith("<"):
            return URIRef(q[1:-1])
        p, _, local = q.partition(":")
        if p not in prefijos:
            raise ErrorConsulta("No conozco el prefijo %s:" % p)
        return URIRef(prefijos[p] + local)
    if columna_id not in cabecera:
        raise ErrorConsulta("No hay columna «%s». Hay: %s" % (columna_id, ", ".join(cabecera)))
    for n, fila in enumerate(filas, 1):
        clave = fila.get(columna_id, "")
        if not clave:
            aviso("La fila %d no tiene %s: se numera" % (n, columna_id))
        sujeto = URIRef(EJEMPLO + (nombre_iri(clave) if clave else "fila_%d" % n))
        if (sujeto, RDF.type, iri(clase)) in g:
            aviso("%s se repite: las dos filas acaban en el mismo recurso" % clave)
        g.add((sujeto, RDF.type, iri(clase)))
        for col in cabecera:
            valor = fila.get(col, "")
            if not valor:
                continue
            p = iri(mapa.get(col, propiedad(col)))
            for v in [x.strip() for x in re.split(r"\s*;\s*", valor) if x.strip()]:
                if col in recursos:
                    o = URIRef(EJEMPLO + nombre_iri(v))
                    g.add((o, RDF.type, iri(recursos[col])))
                    g.add((o, iri("rdfs:label"), literal(v, idioma)))
                    g.add((sujeto, p, o))
                else:
                    if p == iri("rdfs:label"):
                        o = Literal(v, lang=idioma)
                    elif re.match(r"^(anio|ano|year)", col) and re.match(r"^\d{4}$", v):
                        o = Literal(v, datatype=XSD.gYear)
                    else:
                        o = literal(v, idioma)
                    g.add((sujeto, p, o))
    return g


# ---------------------------------------------------------------------------
# MENÚ Y LÍNEA DE COMANDOS
# ---------------------------------------------------------------------------
def guarda(texto, ruta):
    if ruta:
        with open(ruta, "w", encoding="utf-8", newline="\n") as f:
            f.write(texto)
        correcto("Guardado en %s" % ruta)
    else:
        print(texto)


class Menu(Asistente):
    def entrada(self, que="Fichero .ttl"):
        """Un fichero, o texto pegado si se deja vacío."""
        ruta = self.leer(que + " (vacío = pegar el texto)")
        if ruta:
            if not os.path.exists(ruta):
                raise ErrorConsulta("No existe %s" % ruta)
            with open(ruta, encoding="utf-8-sig") as f:
                return f.read()
        print("   Pega el texto y termina con una línea que ponga FIN")
        lineas = []
        while True:
            try:
                linea = input()
            except (EOFError, KeyboardInterrupt):
                raise Salir()
            if linea.strip().upper() == "FIN":
                return "\n".join(lineas)
            lineas.append(linea)

    def op_contar(self):
        informe(lee_texto(self.entrada()))

    def op_compactar(self):
        print("\n" + compacta(lee_texto(self.entrada())))

    def op_triplas(self):
        print("\n" + triplas(lee_texto(self.entrada())))

    def op_validar(self):
        g = lee_texto(self.entrada())
        correcto("Turtle correcto: %d triplas" % len(g))

    def op_unir(self):
        g, notas = une([lee_texto(self.entrada("Primer fichero")), lee_texto(self.entrada("Segundo fichero"))])
        for n in notas:
            aviso(n)
        print("\n" + compacta(g))

    def op_dibujar(self):
        mermaid, texto = dibuja(lee_texto(self.entrada()))
        print("\n" + texto + "\n\n" + mermaid)

    def op_tabla(self):
        cabecera, filas = lee_tabla(self.entrada("Fichero .csv"))
        tabla(filas, cabecera, 5)
        clase = self.leer("Clase de cada fila (schema:Movie, foaf:Person...)", "schema:Thing")
        columna = cabecera[self.elige("¿Qué columna identifica la fila?", cabecera)]
        mapa, recursos = {}, {}
        for c in cabecera:
            mapa[c] = self.leer("Propiedad para «%s»" % c, propiedad(c))
            if c != columna and self.si_no("  ¿«%s» es otro recurso (persona, país...) y no un texto?" % c, False):
                recursos[c] = self.leer("  Clase de ese recurso", "schema:Person")
        idioma = self.leer("Idioma de los textos (vacío = sin idioma)", "es") or None
        print("\n" + compacta(tabla_a_grafo(cabecera, filas, clase, columna, recursos, mapa, idioma)))

    def menu(self):
        opciones = [("Contar sujetos, predicados, objetos y literales", self.op_contar),
                    ("Compactar triplas a Turtle  (; , [ ])", self.op_compactar),
                    ("Desplegar Turtle en triplas", self.op_triplas),
                    ("Tabla o CSV a Turtle", self.op_tabla),
                    ("Comprobar si un Turtle está bien escrito", self.op_validar),
                    ("Unir dos grafos", self.op_unir),
                    ("Dibujar el grafo", self.op_dibujar)]
        while True:
            titulo("MENÚ DE RDF Y TURTLE")
            try:
                opciones[self.elige("Opción  (< vuelve, q sale)", [o[0] for o in opciones])][1]()
            except Volver:
                continue
            except ErrorConsulta as e:
                aviso(str(e))
            except Salir:
                print()
                return


def main(argumentos=None):
    p = argparse.ArgumentParser(description="Asistente de RDF y Turtle")
    p.add_argument("accion", nargs="?", choices=["contar", "compactar", "triplas", "validar", "unir",
                                                "dibujar", "tabla"])
    p.add_argument("ficheros", nargs="*")
    p.add_argument("-o", "--salida")
    p.add_argument("--clase", default="schema:Thing", help="clase de cada fila de la tabla")
    p.add_argument("--id", help="columna que identifica la fila (por defecto, la primera)")
    p.add_argument("--recurso", action="append", default=[], metavar="COLUMNA=CLASE",
                   help="columna cuyas celdas son otro recurso")
    p.add_argument("--propiedad", action="append", default=[], metavar="COLUMNA=PROPIEDAD")
    p.add_argument("--idioma", help="idioma de los textos, p. ej. es")
    a = p.parse_args(argumentos)
    try:
        if not a.accion:
            Menu().menu()
            return 0
        if len(a.ficheros) < (2 if a.accion == "unir" else 1):
            raise ErrorConsulta("Indica %s" % ("dos ficheros" if a.accion == "unir" else "el fichero"))
        if a.accion == "tabla":
            with open(a.ficheros[0], encoding="utf-8-sig") as f:
                cabecera, filas = lee_tabla(f.read())
            g = tabla_a_grafo(cabecera, filas, a.clase, a.id or cabecera[0],
                              dict(x.split("=", 1) for x in a.recurso),
                              dict(x.split("=", 1) for x in a.propiedad), a.idioma)
            guarda(compacta(g), a.salida)
            return 0
        grafos = [lee(f) for f in a.ficheros]
        if a.accion == "unir":
            g, notas = une(grafos)
            for n in notas:
                aviso(n)
            guarda(compacta(g), a.salida)
            return 0
        g = grafos[0]
        if a.accion == "contar":
            informe(g)
        elif a.accion == "validar":
            correcto("Turtle correcto: %d triplas" % len(g))
        elif a.accion == "dibujar":
            mermaid, texto = dibuja(g)
            print(texto + "\n")
            guarda(mermaid, a.salida)
        else:
            guarda(compacta(g) if a.accion == "compactar" else triplas(g), a.salida)
        return 0
    except (ErrorConsulta, OSError) as e:
        aviso(str(e))
        return 2


if __name__ == "__main__":
    sys.exit(main())
