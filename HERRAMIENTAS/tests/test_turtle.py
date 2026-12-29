# -*- coding: utf-8 -*-
import contextlib
import io
import unittest

from rdflib.compare import isomorphic

from comun import GRAFO
import turtle_ayuda as t

RED = """
@prefix ex: <http://example.org/> .
@prefix foaf: <http://xmlns.com/foaf/0.1/> .
ex:ana a foaf:Person ; foaf:name "Ana" , "Anita"@es ; foaf:age 30 ;
    foaf:knows ex:luis , [ foaf:name "Eva" ; foaf:knows ex:luis ] .
ex:luis foaf:name "Ana" .
_:x foaf:knows _:y . _:y foaf:knows _:x .
_:z foaf:knows _:w . ex:luis foaf:knows _:w .
"""


def callado(f, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()) as salida:
        r = f(*a, **k)
    return r, salida.getvalue()


class Turtle(unittest.TestCase):
    def test_recuento(self):
        n = {k.strip(): len(v) for k, v in t.cuenta(t.lee_texto(RED)).items()}
        self.assertEqual((n["Triplas"], n["Sujetos distintos"], n["Predicados distintos"]), (13, 6, 4))
        self.assertEqual(n["de ellos, literales"], 4)       # "Ana" una vez, aunque salga dos

    def test_compactar_y_desplegar_no_cambian_el_grafo(self):
        """Con blank nodes compartidos, en ciclo y anidados."""
        with open(GRAFO, encoding="utf-8") as f:
            ejemplo = f.read()
        for texto in (RED, ejemplo):
            g = t.lee_texto(texto)
            for f in (t.compacta, t.triplas):
                with self.subTest(f=f.__name__):
                    self.assertTrue(isomorphic(g, t.lee_texto(f(g))), f(g))

    def test_iris_completas_se_abrevian(self):
        g = t.lee_texto('<http://a.es/x> <http://xmlns.com/foaf/0.1/mbox> <x@a.es> .')
        self.assertIn("foaf:mbox <x@a.es>", t.compacta(g))

    def test_unir_no_funde_blank_nodes(self):
        a = t.lee_texto("@prefix ex: <http://example.org/> . _:b1 ex:p ex:a . ex:a ex:p 1 .")
        b = t.lee_texto("@prefix ex: <http://example.org/> . _:b1 ex:p ex:a . ex:a ex:p 1 .")
        g, notas = t.une([a, b])
        self.assertEqual(len(g), 3)
        self.assertEqual(len(notas), 2)

    def test_errores_con_linea_y_pista(self):
        for texto, pista in [("@prefix ex: <http://e.org/>\nex:a ex:b ex:c .", "Línea 1: @prefix termina"),
                             ("@prefix ex: <http://e.org/> .\nex:a ex:b ex:c", "punto final"),
                             ("@prefix ex: <http://e.org/> .\nex:a ex:b Pepe .", "«Pepe»")]:
            with self.subTest(pista=pista), self.assertRaises(t.ErrorConsulta) as e:
                t.lee_texto(texto)
            self.assertIn(pista, str(e.exception))

    def test_tabla(self):
        for texto in ("Título;Director;Año;Nota\nSur;Ana Pérez;1999;7.5\nNorte;Ana Pérez;;\n",
                      "| Título | Director | Año | Nota |\n|---|---|---|---|\n| Sur | Ana Pérez | 1999 | 7.5 |\n"
                      "| Norte | Ana Pérez | | |\n"):
            cab, filas = t.lee_tabla(texto)
            self.assertEqual(cab, ["titulo", "director", "ano", "nota"])
            r = t.compacta(t.tabla_a_grafo(cab, filas, "schema:Movie", "titulo", {"director": "schema:Person"},
                                           idioma="es"))
            for trozo in ("ex:Norte a schema:Movie", 'schema:datePublished "1999"^^xsd:gYear', "ex:nota 7.5",
                          'ex:Ana_Perez a schema:Person ;\n    rdfs:label "Ana Pérez"@es'):
                self.assertIn(trozo, r)
            self.assertEqual(r.count("datePublished"), 1, "una celda vacía no genera tripla")

    def test_dibujo(self):
        mermaid, texto = t.dibuja(t.lee_texto("@prefix ex: <http://example.org/> . ex:a ex:p ex:b , 'x' ."))
        self.assertIn('N0(["ex:a"]) -- ex:p --> ', mermaid)
        self.assertIn('(ex:a) --ex:p--> ["x"]', texto)


if __name__ == "__main__":
    unittest.main()
