"""Servidor do Raio-X do Picolé de Limão (PI6, Senac).

Serve o painel e uma API somente leitura com as fichas das histórias.
Os dados ficam em dados/ (gerados por preparar.py); o servidor não acessa o podcast.db.

Rotas:
    /                       painel (HTML)
    /api/historias          lista das fichas (JSON); filtros por query string, ex.: ?vilao=sogra&desfecho=acordo
    /api/historias/<id>     ficha de um episódio
    /api/resumo             contagens por categoria
    /dados/picole.csv       CSV para download
    /saude                  verificação de saúde (para o host)
"""
import csv
import os
from collections import Counter

from flask import Flask, abort, jsonify, request, send_file
from flask_compress import Compress

AQUI = os.path.dirname(os.path.abspath(__file__))
DADOS = os.path.join(AQUI, 'dados')
PAINEL = os.path.join(DADOS, 'painel.html')
CSV = os.path.join(DADOS, 'picole.csv')

CAMPOS_FILTRO = ['vilao', 'vilao_genero', 'genero_protagonista', 'orientacao_protagonista', 'tema_principal',
                 'ambiente', 'desfecho', 'final_feliz', 'posicao_deia', 'intensidade_drama']


def carrega():
    with open(CSV, encoding='utf-8-sig') as f:
        linhas = [r for r in csv.DictReader(f) if r['tem_historia'].lower() == 'true']
    for r in linhas:
        r['temas_secundarios'] = [t for t in r['temas_secundarios'].split('|') if t]
        r['intensidade_drama'] = int(r['intensidade_drama']) if r['intensidade_drama'].isdigit() else None
        r.pop('tem_historia', None)
    return linhas


app = Flask(__name__)
app.json.ensure_ascii = False
app.json.sort_keys = False
Compress(app)
HISTORIAS = carrega()
POR_ID = {r['id_video']: r for r in HISTORIAS}


@app.after_request
def cabecalhos(resp):
    resp.headers.setdefault('X-Content-Type-Options', 'nosniff')
    resp.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
    resp.headers.setdefault('X-Frame-Options', 'SAMEORIGIN')
    if request.path.startswith('/api/'):
        resp.headers['Access-Control-Allow-Origin'] = '*'
        resp.headers.setdefault('Cache-Control', 'public, max-age=300')
    return resp


@app.get('/')
def painel():
    resp = send_file(PAINEL, mimetype='text/html')
    resp.headers['Cache-Control'] = 'public, max-age=300'
    return resp


@app.get('/api/historias')
def historias():
    filtros = {k: v for k, v in request.args.items() if k in CAMPOS_FILTRO}
    tema = request.args.get('tema')
    res = [r for r in HISTORIAS
           if all(str(r[k]) == v for k, v in filtros.items())
           and (not tema or tema == r['tema_principal'] or tema in r['temas_secundarios'])]
    return jsonify(total=len(res), historias=res)


@app.get('/api/historias/<id_video>')
def historia(id_video):
    r = POR_ID.get(id_video)
    if r is None:
        abort(404)
    return jsonify(r)


@app.get('/api/resumo')
def resumo():
    return jsonify(total=len(HISTORIAS),
                   **{k: dict(Counter(str(r[k]) for r in HISTORIAS).most_common()) for k in CAMPOS_FILTRO})


@app.get('/dados/picole.csv')
def baixar_csv():
    return send_file(CSV, mimetype='text/csv', as_attachment=True, download_name='picole_de_limao.csv')


@app.get('/saude')
def saude():
    return jsonify(ok=True, historias=len(HISTORIAS))


@app.errorhandler(404)
def nao_achou(_):
    return jsonify(erro='não encontrado'), 404


if __name__ == '__main__':  # só para testar localmente; em produção use gunicorn (ver Dockerfile)
    app.run(host='127.0.0.1', port=int(os.environ.get('PORT', 8000)), debug=False)
