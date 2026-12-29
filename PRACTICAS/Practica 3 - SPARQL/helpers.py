'''
Helper functions and ipython magic for the SPARQL exercises.

The tests in the notebooks rely on the `LAST_RESULT` variable, which is updated by the `%%sparql` magic after every query.
This variable contains the full query used (`LAST_RESULT.query`), the endpoint it was sent to (`LAST_RESULT.endpoint`), and a dictionary with the response of the endpoint (`LAST_RESULT.results`).
For convenience, the results are also given as tuples (`LAST_RESULT.tuples`), and as a dictionary of of `{column:[values]}` (`LAST_RESULT.columns`).
'''
from IPython.core.magic import (register_line_magic, register_cell_magic,
                                register_line_cell_magic)
from IPython.display import HTML, display, Image, display_javascript
from urllib.request import Request, urlopen
from urllib.parse import quote_plus, urlencode
from urllib.error import HTTPError

import ssl
import json
import sys
import random
import rdflib

# js = "IPython.CodeCell.options_default.highlight_modes['magic_sparql'] = {'reg':[/^%%sparql/]};"
# display_javascript(js, raw=True)

DEFAULT_ENDPOINT = "file://graph.ttl"
LOADED = {}

def send_query(query, endpoint='https://query.wikidata.org/sparql'):
    FORMATS = ",".join(["application/sparql-results+json",
                        "text/javascript",
                        "application/json"])

    data = {'query': query}

    r = Request(endpoint,
                data=urlencode(data).encode('utf-8'),
                headers={'content-type': 'application/x-www-form-urlencoded',
                         'accept': FORMATS},
                method='POST')
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE

    res = urlopen(r, context=context)
    data = res.read().decode('utf-8')
    if res.getcode() == 200:
        try:
            return json.loads(data)
        except Exception:
            print('Got: ', data, file=sys.stderr)
            raise
    raise Exception('Error getting results: {}'.format(data))

def local_query(query, file):
    if file not in LOADED:
        g = rdflib.Graph()
        g.parse(file.lstrip("file://"))
        LOADED[file] = g
    else:
        g = LOADED[file]
    res = g.query(query)
    columns = [str(c) for c in res.vars]
    values = [columns] + list(tuple(str(c) if c is not None else '' for c in t) for t in list(res))
    return values

def tabulate(tuples, header=None):
    if not header:
        header, tuples = tuples[0], tuples[1:]
    header = '<tr>{}<tr>'.format(''.join('<th>{}</th>'.format(h) for h in header))
    rows = []
    for row in tuples:
        inner = ''.join('<td>{}</td>'.format(c) for c in row)
        rows.append('<tr>{}</tr>'.format(inner))
    body = ''.join(rows)
    table = '<table><thead>{header}</thead><tbody>{body}</tbody></table>'.format(body=body,
                                                                                 header=header)
    return table

LAST_RESULT = None

class Result:
    def __init__(self,
                 query,
                 endpoint,
                 results,
                 tuples=None,
                 ):
        self.tuples = tuples or to_table(results)
        self.results = results
        self.endpoint = endpoint
        self.query = query
        self.columns = {}
        self.header, self.values = tuples[0], tuples[1:]
    
        for ix, h in enumerate(self.header):
            self.columns[h] = []
            for row in self.values:
                self.columns[h].append(row[ix])
    
    def __getitem__(self, key):
        return self.columns[key]

    def __iter__(self, key):
        yield from self.values

    def __contains__(self, tup):
        return tup in self.values
    
    def __len__(self):
        return len(self.values)

def results():
    global LAST_RESULT
    return LAST_RESULT

def query(query, endpoint=None, print_table=False, update_last=True):
    global LAST_RESULT

    endpoint = endpoint or DEFAULT_ENDPOINT
    
    # Detectar si es un archivo local
    if endpoint.startswith("file://"):
        tuples = local_query(query, endpoint)
        results = None  # No hay resultados JSON para archivos locales
    else:
        results = send_query(query, endpoint)
        tuples = to_table(results)

    if update_last:
        LAST_RESULT = Result(
            query=query,
            endpoint=endpoint,
            results=results,
            tuples=tuples)

    if not print_table:
        return tuples
    return HTML(tabulate(tuples))

def assert_results(template, qtype="ASK", k=None):
    global LAST_RESULT
    sample = LAST_RESULT.values
    if k is not None:
        sample = random.sample(sample, k=k)
    for t in sample:
        q = template
        for c, v in zip(LAST_RESULT.header, t):
            q = q.replace(f'${c}', v) 
        res = send_query(q)
        if qtype == "ASK":
            b = res["boolean"]
        elif qtype == "SELECT":
            b = res
        else:
            raise ValueError(f"Unknown query type {qtype}")
        assert b, f"Check failed: {q}. Got: {b}"

def to_table(results):
    table = []
    header = results['head']['vars']
    table.append(header)
    for result in results["results"]["bindings"]:
        table.append(tuple(result.get(h, {}).get('value', "") for h in header))
    return table

@register_cell_magic
def sparql(line, cell):
    '''
    Sparql magic command for ipython. It can be used in a cell like this:
    
    ```
    %%sparql
    
    ... Your SPARQL query ...
    
    ```
    
    You can specify a a different endpoint for the query like this:
    
    ```
    %%sparql http://my-sparql-endpoint...
    
    ... Your SPARQL query ...
    ```

    You may also change the default endpoint with the `endpoint` magic:
    ```
    %endpoint https://query.wikidata.org/sparql
    ```
    
    '''
    try:
        return query(cell, endpoint=line, print_table=True)
    except HTTPError as ex:
        error_message = ex.read().decode('utf-8')
        print('Error {}. Reason: {}'.format(ex.status, ex.reason))
        print(error_message, file=sys.stderr)

@register_line_magic
def endpoint(line):
    '''
    Sparql magic command for ipython. It can be used in a cell like this:
    
    ```
    %endpoint https://query.wikidata.org/sparql

    ```
    
    by default.
    '''
    global DEFAULT_ENDPOINT
    line = line.strip()
    if line:
        print("Previous endpoint:", DEFAULT_ENDPOINT)
        DEFAULT_ENDPOINT = line
    print("SPARQL queries will use this endpoint:", DEFAULT_ENDPOINT)

def show_photos(values):
    for value in values:
        if 'http://' in value:
            display(Image(url=value))
