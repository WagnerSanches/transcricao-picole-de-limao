"""Copia para servidor/dados/ o que vai para produção: o painel gerado e o CSV só do Picolé de Limão.

Rode depois de cada extração/regeração do painel, antes de construir a imagem:
    python atributos/llm_extracao.py --so-csv
    python atributos/painel/gerar_painel.py
    python servidor/preparar.py
"""
import csv
import os
import shutil

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
ORIGEM_CSV = os.path.join(RAIZ, 'atributos', 'saida', 'atributos_llm.csv')
ORIGEM_PAINEL = os.path.join(RAIZ, 'atributos', 'painel', 'painel.html')
DADOS = os.path.join(AQUI, 'dados')

os.makedirs(DADOS, exist_ok=True)
shutil.copyfile(ORIGEM_PAINEL, os.path.join(DADOS, 'painel.html'))

with open(ORIGEM_CSV, encoding='utf-8-sig') as f:
    leitor = csv.DictReader(f)
    campos = leitor.fieldnames
    linhas = [r for r in leitor if r['quadro'] == 'picole_de_limao']
with open(os.path.join(DADOS, 'picole.csv'), 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=campos)
    w.writeheader()
    w.writerows(linhas)

print(f'dados/painel.html e dados/picole.csv ({len(linhas)} episódios) prontos em {DADOS}')
