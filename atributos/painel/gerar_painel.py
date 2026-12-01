"""Gera painel.html (visualização dos atributos extraídos pelo LLM).

Lê saida/atributos_llm.csv, embute os dados em painel_modelo.html e grava painel.html.
Rode de novo sempre que a extração crescer:  python painel/gerar_painel.py
"""
import csv, json, os
from datetime import datetime

AQUI = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(AQUI, '..', 'saida', 'atributos_llm.csv')
MODELO = os.path.join(AQUI, 'painel_modelo.html')
SAIDA = os.path.join(AQUI, 'painel.html')

with open(CSV, encoding='utf-8-sig') as f:
    linhas = [r for r in csv.DictReader(f) if r['tem_historia'].lower() == 'true' and r['quadro'] == 'picole_de_limao']  # o projeto analisa só o Picolé de Limão

dados = []
for r in linhas:
    try:
        intens = int(r['intensidade_drama'])
    except ValueError:
        intens = None
    dados.append({
        'id': r['id_video'], 't': r['titulo'], 'q': r['quadro'], 'r': r['resumo'],
        'g': r['genero_protagonista'], 'o': r['orientacao_protagonista'],
        'v': r['vilao'], 'vg': r['vilao_genero'], 'tm': r['tema_principal'],
        'ts': [t for t in r['temas_secundarios'].split('|') if t and t != r['tema_principal']],
        'a': r['ambiente'], 'd': r['desfecho'], 'f': r['final_feliz'], 'p': r['posicao_deia'],
        'i': intens, 'ev': r['evidencia_vilao'], 'ed': r['evidencia_desfecho'],
        'ep': r['evidencia_posicao'], 'ef': r['evidencia_final'],
    })

modelos = sorted({r['modelo'] for r in linhas})
meta = {
    'gerado': datetime.now().strftime('%d/%m/%Y'),
    'modelo': ', '.join(modelos),
    'prompt': ', '.join(sorted({r['versao_prompt'] for r in linhas})),
}

with open(MODELO, encoding='utf-8') as f:
    html = f.read()
js = json.dumps(dados, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
html = html.replace('__DADOS__', js).replace('__META__', json.dumps(meta, ensure_ascii=False))
with open(SAIDA, 'w', encoding='utf-8') as f:
    f.write(html)
print(f'{len(dados)} histórias -> {SAIDA} ({len(html)//1024} KB)')
