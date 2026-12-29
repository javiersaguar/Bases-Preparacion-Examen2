# -*- coding: utf-8 -*-
import contextlib
import io
import os
import tempfile
import unittest
from unittest import mock

from comun import GRAFO
import sparql_ayuda as s


def silencio(f, *a):
    with contextlib.redirect_stdout(io.StringIO()) as salida:
        r = f(*a)
    return r, salida.getvalue()


class Local(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = s.Grafo(GRAFO)

    def libros(self):
        return s.Consulta("libro", "bib:Libro", self.g.prefijos).muestra("libro", [])

    def filas(self, c):
        return self.g.ejecuta(c.sparql())[1]

    def test_opcional_conserva_las_filas(self):
        """El dato que falta a dos saltos no elimina el libro ni al autor."""
        c = self.libros().donde(["bib:genero"], "=", s.Parametro("genero", "novela"))
        c.muestra("autor", ["bib:autor", "rdfs:label"])
        c.muestra("pais", ["bib:autor", "bib:pais", "rdfs:label"], True, "es")
        r = {f["autor"]: f.get("pais") for f in self.filas(c)}
        self.assertEqual(r, {"Rosalía Vega": "España", "Lía Soto": None})
        self.assertEqual(c.sparql().count("bib:autor ?"), 1, "el tramo común se comparte")

    def test_todo_opcional_en_cadena(self):
        c = self.libros().muestra("autor", ["bib:autor", "rdfs:label"], True)
        self.assertEqual(len({f["libro"] for f in self.filas(c)}), 4)

    def test_cobertura(self):
        self.assertEqual(self.g.cobertura("bib:Libro", ["bib:autor"]), (3, 4))
        self.assertEqual(self.g.cobertura("bib:Libro", ["rdfs:label"], "en"), (1, 4))

    def test_filtros(self):
        for ruta, op, valor, n in [(["bib:paginas"], ">", "200", 2), (["bib:paginas"], "=", "90", 1),
                                   (["bib:genero"], "!=", "novela", 2), (["rdfs:label"], "contiene", "MAREA", 1),
                                   (["bib:autor", "bib:nacimiento"], "=", "1980", 2),
                                   (["bib:autor", "bib:nacimiento"], "<", "1960-01-01", 1),
                                   (["bib:autor"], "=", "bib:lia", 2)]:
            with self.subTest(ruta=ruta, op=op, valor=valor):
                idioma, conv = self.g.ajusta_filtro("bib:Libro", ruta, valor)
                if op == "contiene":
                    idioma = conv = None
                c = self.libros().donde(ruta, op, valor, idioma, conv)
                self.assertEqual(len({f["libro"] for f in self.filas(c)}), n, c.sparql())

    def test_agrupar_having_y_media(self):
        c = s.Consulta("libro", "bib:Libro", self.g.prefijos).muestra("genero", ["bib:genero"])
        c.calcula("COUNT", "total", [], True)
        c.tener.append(("total", ">", "1"))
        self.assertEqual(self.filas(c), [{"genero": "novela", "total": "2"}])
        c = s.Consulta("libro", "bib:Libro", self.g.prefijos).calcula("AVG", "media", ["bib:paginas"])
        self.assertEqual(float(self.filas(c)[0]["media"]), 181.25)

    def test_ruta_inversa_y_ausentes(self):
        c = s.Consulta("autor", "bib:Autor", self.g.prefijos).muestra("autor", [])
        c.muestra("libro", ["^bib:autor", "rdfs:label"], idioma="es")
        self.assertEqual(len(self.filas(c)), 4)
        self.assertEqual([f["libro"][-2:] for f in self.filas(self.libros().sin(["bib:autor"]))], ["l4"])

    def test_la_funcion_generada_funciona_en_python(self):
        c = self.libros().donde(["rdfs:label"], "=", s.Parametro("titulo", "Norte"), "es")
        c.filtros[-1]["texto"] = True
        c.muestra("paginas", ["bib:paginas"])
        c.limite = 1
        espacio = {"query": lambda q: self.g.ejecuta(q)[1]}
        exec(c.python("get_libro", True), espacio)
        self.assertEqual(espacio["get_libro"]("La marea")["paginas"], "310")
        self.assertIsNone(espacio["get_libro"]("No existe"))

    def test_diagnostico(self):
        c = self.libros().donde(["bib:genero"], "=", "novela").donde(["bib:paginas"], ">", "9999")
        d = s.diagnostico(c, self.g.ejecuta)
        self.assertEqual(len(d), 1)
        self.assertIn("bib:paginas > 9999", d[0])

    def test_revision(self):
        P = ("PREFIX bib: <http://example.org/biblioteca#>\n"
             "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>\n")
        for consulta, pista in [
                ("SELECT ?l WHERE { ?l a bib:Libro }", "declarar el prefijo bib:"),
                (P + "SELECT ?l ?Titulo WHERE { ?l rdfs:label ?titulo }", "¿querías decir ?titulo?"),
                (P + "SELECT ?l WHERE { ?l a bib:Libros }", "¿bib:Libro?"),
                (P + 'SELECT ?l WHERE { ?l rdfs:label "Tide"@fr }', "@fr"),
                (P + "SELECT ?g (COUNT(?l) AS ?n) WHERE { ?l bib:genero ?g }", "GROUP BY"),
                (P + "SELECT ?l ?a WHERE { ?l a bib:Libro . OPTIONAL { ?l bib:autor ?a }\n"
                     "FILTER(?a != bib:lia) }", "fuera del OPTIONAL"),
                (P + "SELECT ?l WHERE { ?l a bib:Libro ", "descompensadas"),
                (P + "SELECT ?l WHERE {{ ?l a bib:Libro }}", "llaves dobles")]:
            with self.subTest(pista=pista):
                self.assertTrue(any(pista in p for p in s.revisa(consulta, self.g)), s.revisa(consulta, self.g))
        self.assertEqual(s.revisa(P + "SELECT ?g (COUNT(?l) AS ?n) WHERE { ?l bib:genero ?g } GROUP BY ?g", self.g), [])

    def test_las_consultas_generadas_pasan_la_revision(self):
        c = self.libros().donde(["bib:genero"], "=", "novela")
        c.muestra("pais", ["bib:autor", "bib:pais", "rdfs:label"], True, "es")
        self.assertEqual(s.revisa(c.sparql(), self.g), [])

    def test_menu_completo(self):
        """Recorre el asistente como en el examen: libros de un género con su autor."""
        props = [p.qname for p in self.g.propiedades(self.g.nodos("bib:Libro")).values()]
        autor = [p.qname for p in self.g.propiedades(self.g.nodos("bib:Autor")).values()]
        clases = [self.g.corto(c) for c in self.g.clases]

        def n(lista, x):
            return str(lista.index(x) + 1)
        teclas = ["1", n(clases, "bib:Libro"), "libro", "s", n(props, "bib:genero"), "1", "poesía", "s", "genero",
                  "n", n(props, "bib:autor"), "s", n(autor, "rdfs:label"), "autor", "", "n", "n", "", "s",
                  "get_libros", "n", "q"]
        with tempfile.TemporaryDirectory() as d:
            aqui = os.getcwd()
            os.chdir(d)
            try:
                with mock.patch("builtins.input", side_effect=teclas):
                    _, texto = silencio(s.Asistente(self.g).menu)
            finally:
                os.chdir(aqui)
        self.assertIn("def get_libros(genero) -> list:", texto)
        self.assertIn('bib:genero "{genero}"', texto)
        self.assertIn("2 filas", texto)


class Online(unittest.TestCase):
    def test_recetas_sin_red(self):
        c = s.receta("wikidata", "productora", ["pais", "fundacion"], ejemplo="Syncopy", idioma_salida="es")
        q = c.sparql()
        for trozo in ('"Syncopy"@mul', "skos:altLabel", "wdt:P17", "wdt:P571", "LIMIT 1"):
            self.assertIn(trozo, q)
        self.assertEqual(s.revisa(q), [])
        q = s.receta("dbpedia", "persona", ["nacionalidad"], parametro="uri", por_iri=True,
                     ejemplo="http://dbpedia.org/resource/Ada_Lovelace")
        self.assertIn("VALUES ?iri { <http://dbpedia.org/resource/Ada_Lovelace> }", q.sparql())
        self.assertIn("<{uri}>", q.python())

    def test_los_programas_compilan(self):
        c = s.receta("wikidata", "productora", ["fundacion"], ejemplo="Syncopy")
        compile(s.programa_online(c, "get_info", "wikidata", "p.json"), "a", "exec")
        t = s.programa_online(s.receta("wikidata", "productora"), "otras", "wikidata", "p.json", guardar="x.json")
        compile(t, "b", "exec")
        self.assertIn("LIMIT 150", t)       # margen para quitar las que ya estaban

    def test_carpeta_de_ejecucion(self):
        """Como en Enero 2026: el .ttl se busca desde la raíz y el .json desde flaskr."""
        with tempfile.TemporaryDirectory() as d:
            flaskr = os.path.join(d, "flaskr")
            os.makedirs(os.path.join(flaskr, "seeders"))
            kg = os.path.join(flaskr, "kg.py")
            for ruta, texto in [(kg, "with open('seeders/m.json') as f: pass"),
                                (os.path.join(flaskr, "sparql.py"), 'g.parse(os.getcwd()+"/flaskr/x.ttl")'),
                                (os.path.join(flaskr, "x.ttl"), ""), (os.path.join(flaskr, "seeders", "m.json"), "")]:
                with open(ruta, "w", encoding="utf-8") as f:
                    f.write(texto)
            self.assertEqual(s.carpeta_de_ejecucion(kg), (None, ["seeders/m.json"]))
            os.makedirs(os.path.join(d, "seeders"))
            with open(os.path.join(d, "seeders", "m.json"), "w"):
                pass
            self.assertEqual(os.path.normcase(s.carpeta_de_ejecucion(kg)[0]), os.path.normcase(os.path.abspath(d)))

    def test_aviso_de_user_agent(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = os.path.join(d, "sparql.py")
            with open(ruta, "w", encoding="utf-8") as f:
                f.write("requests.get(e, headers={'Accept': f})")
            self.assertIn("User-Agent", s.falta_user_agent(d))
            with open(ruta, "w", encoding="utf-8") as f:
                f.write("requests.get(e, headers={'Accept': f, 'User-Agent': 'x'})")
            self.assertIsNone(s.falta_user_agent(d))


if __name__ == "__main__":
    unittest.main()
