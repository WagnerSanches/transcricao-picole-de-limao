"""
Extração de atributos narrativos com o Claude Code em modo headless (claude -p).

Usa a assinatura do Claude (login do Claude Code), não a API paga à parte.
Cada episódio é enviado num contexto novo, sem ferramentas, e a resposta vem
validada pelo esquema JSON abaixo (--json-schema).

Uso:
    python llm_extracao.py --limite 10          # piloto: só 10 episódios
    python llm_extracao.py                      # todos os que faltam
    python llm_extracao.py --ids=ID1,ID2        # episódios específicos
    python llm_extracao.py --so-csv             # só regera o CSV a partir do bruto

É retomável: o que já foi extraído (mesma VERSAO_PROMPT) fica em
saida/llm_bruto.jsonl e é pulado. Se a cota da assinatura acabar, o script para
sozinho; rode de novo mais tarde que ele continua de onde parou.
"""
import argparse, csv, json, os, shutil, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.stdout.reconfigure(encoding='utf-8')
from base import rows, segment, quadro

AQUI = os.path.dirname(os.path.abspath(__file__))
BRUTO = os.path.join(AQUI, 'saida', 'llm_bruto.jsonl')
CSV_SAIDA = os.path.join(AQUI, 'saida', 'atributos_llm.csv')

# Mude a versão sempre que alterar o prompt ou o esquema: os episódios são
# reprocessados e as linhas antigas ficam no bruto para comparação.
VERSAO_PROMPT = 'v5'  # v2: régua de drama; v3: gênero e orientação da protagonista; v4: final feliz; v5: zona cinza da Déia, só Picolé de Limão
QUADROS = {'picole_de_limao'}  # o projeto analisa só o quadro Picolé de Limão
MIN_PALAVRAS = 300  # avisos curtos (APCA, divulgação) não têm história

PAPEIS = ['mae', 'pai', 'sogra', 'sogro', 'marido', 'esposa', 'namorado', 'namorada', 'ex',
          'noivo_noiva', 'filho_filha', 'irmao_irma', 'outro_parente', 'amiga_amigo',
          'chefe', 'colega_trabalho', 'cliente', 'vizinho', 'professor', 'desconhecido',
          'empresa_instituicao', 'outro', 'nenhum']
TEMAS = ['traicao', 'dinheiro', 'familia', 'casamento', 'relacionamento_amoroso', 'amizade',
         'trabalho', 'escola_faculdade', 'golpe', 'saude', 'gravidez_filhos', 'vizinhanca',
         'festa_evento', 'viagem', 'internet_redes', 'religiao', 'violencia', 'justica_policia',
         'heranca', 'outro']
AMBIENTES = ['casa', 'familia_estendida', 'trabalho', 'escola_faculdade', 'festa_evento',
             'internet_redes', 'viagem', 'vizinhanca', 'comercio_servico', 'outro']

SCHEMA = {
    'type': 'object',
    'additionalProperties': False,
    'properties': {
        'tem_historia': {'type': 'boolean', 'description': 'false se o texto não contém um relato (aviso, divulgação, transcrição quebrada)'},
        'resumo': {'type': 'string', 'description': 'uma frase, no máximo 25 palavras'},
        'genero_protagonista': {'type': 'string', 'enum': ['feminino', 'masculino', 'nao_binario', 'casal_ou_grupo', 'nao_identificado']},
        'orientacao_protagonista': {'type': 'string', 'enum': ['heterossexual', 'gay', 'lesbica', 'bissexual', 'outra', 'nao_identificado'],
                                    'description': 'só com evidência no texto (parceiro/a afetivo ou sexual, ou autodeclaração); sem isso, nao_identificado'},
        'evidencia_orientacao': {'type': 'string', 'description': 'trecho literal curto (até 20 palavras) que justifica a orientação; vazio se nao_identificado'},
        'vilao': {'type': 'string', 'enum': PAPEIS, 'description': 'papel de quem causa o conflito em relação à protagonista'},
        'vilao_genero': {'type': 'string', 'enum': ['feminino', 'masculino', 'grupo', 'nao_se_aplica']},
        'tema_principal': {'type': 'string', 'enum': TEMAS},
        'temas_secundarios': {'type': 'array', 'items': {'type': 'string', 'enum': TEMAS}, 'maxItems': 3},
        'ambiente': {'type': 'string', 'enum': AMBIENTES},
        'desfecho': {'type': 'string', 'enum': ['protagonista_venceu', 'protagonista_perdeu', 'ambos_perderam', 'acordo', 'em_aberto']},
        'final_feliz': {'type': 'string', 'enum': ['sim', 'nao', 'agridoce', 'em_aberto'],
                        'description': 'se a história termina bem para a protagonista, do ponto de vista emocional'},
        'evidencia_final': {'type': 'string', 'description': 'trecho literal curto (até 20 palavras) que justifica o final_feliz'},
        'posicao_deia': {'type': 'string', 'enum': ['apoia_protagonista', 'critica_protagonista', 'dividida', 'zona_cinza', 'neutra']},
        'intensidade_drama': {'type': 'integer', 'minimum': 1, 'maximum': 5,
                              'description': '1 leve/engraçada, 2 desentendimento pequeno, 3 briga séria/mágoa, 4 rompimento/prejuízo grande/traição, 5 violência/crime/morte/saúde'},
        'evidencia_vilao': {'type': 'string', 'description': 'trecho literal curto (até 20 palavras) que justifica o vilão'},
        'evidencia_desfecho': {'type': 'string', 'description': 'trecho literal curto (até 20 palavras) que justifica o desfecho'},
        'evidencia_posicao': {'type': 'string', 'description': 'trecho literal curto (até 20 palavras) que justifica a posição da Déia'},
    },
    'required': ['tem_historia', 'resumo', 'genero_protagonista', 'orientacao_protagonista', 'evidencia_orientacao', 'vilao', 'vilao_genero', 'tema_principal', 'temas_secundarios',
                 'ambiente', 'desfecho', 'final_feliz', 'posicao_deia', 'intensidade_drama',
                 'evidencia_vilao', 'evidencia_desfecho', 'evidencia_final', 'evidencia_posicao'],
}

SYSTEM = """Você classifica episódios do podcast brasileiro "Não Inviabilize", em que a Déia (Déia Freitas) \
narra em 3ª pessoa histórias enviadas por ouvintes, misturando a narração com opiniões dela.

O texto é uma transcrição automática (Whisper): pode ter erros de grafia, nomes trocados e falta de pontuação. \
Nomes de empresas e lugares costumam ser trocados por palavras inventadas com "pônei" para anonimizar.

Regras:
- A protagonista é quem viveu a história e mandou o relato. O vilão é quem causa o conflito; classifique pelo \
papel que ele tem EM RELAÇÃO À PROTAGONISTA. Se não há antagonista claro, use "nenhum".
- "orientacao_protagonista" vale para qualquer gênero e diz respeito à PROTAGONISTA, não a outras pessoas da \
história (um amigo gay, um irmão que se assumiu, uma discussão sobre o tema não mudam a orientação da protagonista). \
Use só evidência do texto: o gênero de quem é ou foi parceiro/a afetivo ou sexual dela (namorado/a, marido/esposa, \
ficante, ex), ou ela se declarar gay, lésbica, bi etc. Se ela teve parceiros de gêneros diferentes, ou se declara bi, \
use "bissexual". Se a história não mostra nenhum relacionamento ou interesse afetivo da protagonista, use \
"nao_identificado": nunca presuma heterossexual por falta de informação. Atenção a erros do Whisper na \
concordância (namorado/namorada, ele/ela): confira pelo contexto antes de decidir.
- "posicao_deia" é a opinião da Déia sobre a protagonista, a partir dos comentários dela durante a narração. \n"dividida" = ela apoia a protagonista em alguns pontos e critica em outros. "zona_cinza" = ela diz que a situação \nnão tem certo e errado claro, que os dois lados têm razão (ou culpa), ou que não consegue decidir e devolve a pergunta \naos ouvintes. "neutra" = ela só narra, sem opinar.
- "desfecho" é como a história termina para a protagonista. Se o relato acaba sem conclusão, use "em_aberto".
- "final_feliz" é diferente do desfecho: diz se a protagonista termina bem (feliz, aliviada, em paz). Ela pode "vencer" e ainda assim terminar triste (ex.: descobre a traição e fica sozinha e arrasada) — aí é "agridoce" ou "nao". "sim" = termina bem; "nao" = termina mal; "agridoce" = ganhou algo mas perdeu algo importante; "em_aberto" = sem conclusão.
- "intensidade_drama", pela régua abaixo (use o nível mais alto que a história atinge):
  1 = engraçada, constrangimento leve, sem conflito real
  2 = desentendimento pequeno, resolvido ou sem consequência
  3 = briga séria, mágoa, quebra de confiança
  4 = rompimento, prejuízo financeiro grande, traição descoberta
  5 = violência, crime, morte, risco à saúde
- As evidências devem ser trechos copiados do texto, não paráfrases.
- Se o texto não tiver uma história, marque tem_historia=false e preencha o resto com "nenhum"/"outro"/"em_aberto" (desfecho e final_feliz)/"neutra"/1 e evidências vazias.
Responda apenas com o JSON pedido."""


def acha_claude():
    """No Windows o npm instala um claude.cmd; chamamos o .exe direto para o cmd.exe não estragar as aspas do JSON."""
    if os.environ.get('CLAUDE_BIN'):
        return os.environ['CLAUDE_BIN']
    p = shutil.which('claude')
    if not p:
        sys.exit('Não achei o comando "claude". Instale o Claude Code ou defina CLAUDE_BIN.')
    if p.lower().endswith('.cmd'):
        exe = os.path.join(os.path.dirname(p), 'node_modules', '@anthropic-ai', 'claude-code', 'bin', 'claude.exe')
        if os.path.exists(exe):
            return exe
    return p


def texto_do_episodio(transcricao):
    """Abertura + relato (sem os áudios de ouvintes). Se a segmentação falhar, manda tudo."""
    s = segment(transcricao)
    return (s['abertura'] + ' ' + s['relato']).strip() if s['tem_oqv'] else s['t']


class CotaEsgotada(Exception):
    pass


SINAIS_COTA = ('usage limit', 'rate limit', 'limit reached', 'quota', 'out of extra usage', '429')


def chama_claude(claude, args, titulo, texto):
    prompt = f'Título do episódio: {titulo}\n\nTranscrição:\n<transcricao>\n{texto}\n</transcricao>'
    cmd = [claude, '-p', '--output-format', 'json', '--no-session-persistence',
           '--tools', '', '--strict-mcp-config', '--disable-slash-commands', '--setting-sources', '',
           '--model', args.modelo, '--effort', args.effort,
           '--system-prompt', SYSTEM, '--json-schema', json.dumps(SCHEMA, ensure_ascii=False)]
    for tentativa in range(5):
        try:
            r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding='utf-8', timeout=600)
            break
        except FileNotFoundError:
            # o Claude Code se atualiza sozinho e o executável some por alguns segundos/minutos
            if tentativa == 4:
                raise
            time.sleep(30 * (tentativa + 1))
            cmd[0] = acha_claude()
    saida = (r.stdout or '').strip()
    try:
        d = json.loads(saida)
    except json.JSONDecodeError:
        msg = (saida + ' ' + (r.stderr or '')).strip()[:500]
        if any(s in msg.lower() for s in SINAIS_COTA):
            raise CotaEsgotada(msg)
        raise RuntimeError(f'saída não é JSON (código {r.returncode}): {msg}')
    if d.get('is_error') or not d.get('structured_output'):
        msg = str(d.get('result') or d.get('subtype') or d)[:500]
        if any(s in msg.lower() for s in SINAIS_COTA) or d.get('api_error_status') == 429:
            raise CotaEsgotada(msg)
        raise RuntimeError(msg)
    u = d.get('usage', {})
    return d['structured_output'], {
        'tokens_entrada': u.get('input_tokens', 0) + u.get('cache_creation_input_tokens', 0) + u.get('cache_read_input_tokens', 0),
        'tokens_saida': u.get('output_tokens', 0),
        'duracao_s': round(d.get('duration_ms', 0) / 1000, 1),
    }


def le_bruto():
    linhas = []
    if os.path.exists(BRUTO):
        with open(BRUTO, encoding='utf-8') as f:
            linhas = [json.loads(l) for l in f if l.strip()]
    return linhas


def gera_csv():
    """Uma linha por episódio do Picolé de Limão: a extração mais recente da versão mais nova disponível
    (durante uma migração de prompt, episódios ainda não reprocessados ficam com a versão anterior)."""
    num = lambda v: int(str(v).lstrip('v') or 0)
    ultimo = {}
    for l in le_bruto():
        if 'dados' not in l or l.get('quadro') not in QUADROS:
            continue
        a = ultimo.get(l['id_video'])
        if a is None or num(l.get('versao_prompt', 'v0')) >= num(a.get('versao_prompt', 'v0')):
            ultimo[l['id_video']] = l
    campos = ['id_video', 'titulo', 'quadro'] + list(SCHEMA['properties']) + ['protagonista_hetero', 'modelo', 'versao_prompt']
    with open(CSV_SAIDA, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        for l in ultimo.values():
            d = dict(l['dados'])
            d['temas_secundarios'] = '|'.join(d.get('temas_secundarios', []))
            o = d.get('orientacao_protagonista', 'nao_identificado')
            d['protagonista_hetero'] = 'nao_identificado' if o == 'nao_identificado' else str(o == 'heterossexual').lower()
            w.writerow({'id_video': l['id_video'], 'titulo': l['titulo'], 'quadro': l['quadro'],
                        'modelo': l['modelo'], 'versao_prompt': l['versao_prompt'], **d})
    print(f'CSV: {CSV_SAIDA} ({len(ultimo)} episódios)')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--limite', type=int, help='processa no máximo N episódios nesta rodada')
    ap.add_argument('--ids', type=lambda s: [x.strip() for x in s.split(',') if x.strip()],
                    help='processa só estes id_video, separados por vírgula: --ids=ID1,ID2 (use "=", pois IDs podem começar com "-")')
    ap.add_argument('--modelo', default='claude-sonnet-5-5', help='id completo do modelo (padrão claude-sonnet-5-5; ex.: claude-opus-5-5, claude-haiku-5-5)')
    ap.add_argument('--effort', default='low', choices=['low', 'medium', 'high', 'xhigh', 'max'])
    ap.add_argument('--paralelo', type=int, default=2, help='episódios ao mesmo tempo (padrão 2)')
    ap.add_argument('--todos-quadros', action='store_true', help='inclui episódios de outros quadros além do Picolé de Limão')
    ap.add_argument('--so-csv', action='store_true', help='não chama o Claude, só regera o CSV')
    args = ap.parse_args()

    if args.so_csv:
        return gera_csv()

    feitos = {l['id_video'] for l in le_bruto() if l.get('versao_prompt') == VERSAO_PROMPT and 'dados' in l}
    fila = []
    for id_video, titulo, transcricao, qtd, _ in rows():
        if args.ids and id_video not in args.ids:
            continue
        if id_video in feitos or (qtd or 0) < MIN_PALAVRAS:
            continue
        if not args.ids and not args.todos_quadros and quadro(titulo) not in QUADROS:
            continue
        fila.append((id_video, titulo, transcricao))
    if args.limite is not None:
        fila = fila[:args.limite]
    print(f'{len(feitos)} já extraídos, {len(fila)} na fila (modelo={args.modelo}, effort={args.effort}, paralelo={args.paralelo})')
    if not fila:
        return gera_csv()

    claude = acha_claude()
    os.makedirs(os.path.dirname(BRUTO), exist_ok=True)
    trava = threading.Lock()
    parar = threading.Event()
    cont = {'ok': 0, 'erro': 0}
    t0 = time.time()

    def processa(item):
        id_video, titulo, transcricao = item
        if parar.is_set():
            return
        reg = {'id_video': id_video, 'titulo': titulo, 'quadro': quadro(titulo), 'modelo': args.modelo,
               'effort': args.effort, 'versao_prompt': VERSAO_PROMPT, 'quando': time.strftime('%Y-%m-%d %H:%M:%S')}
        try:
            dados, uso = chama_claude(claude, args, titulo, texto_do_episodio(transcricao))
            reg.update(dados=dados, **uso)
            cont['ok'] += 1
            status = f"ok  {dados['vilao']:<18} {dados['desfecho']}"
        except CotaEsgotada as e:
            parar.set()
            print(f'\nCota da assinatura esgotada ou limite atingido: {e}\nRode de novo mais tarde; o script continua de onde parou.')
            return
        except Exception as e:
            reg['erro'] = str(e)[:500]
            cont['erro'] += 1
            status = f'ERRO {reg["erro"][:80]}'
        with trava:
            with open(BRUTO, 'a', encoding='utf-8') as f:
                f.write(json.dumps(reg, ensure_ascii=False) + '\n')
            n = cont['ok'] + cont['erro']
            print(f'[{n}/{len(fila)}] {id_video} {titulo[:40]:<40} {status}')

    with ThreadPoolExecutor(max_workers=max(1, args.paralelo)) as ex:
        for fut in as_completed([ex.submit(processa, it) for it in fila]):
            fut.result()

    print(f"\n{cont['ok']} ok, {cont['erro']} com erro, {round(time.time() - t0)} s")
    gera_csv()


if __name__ == '__main__':
    main()
