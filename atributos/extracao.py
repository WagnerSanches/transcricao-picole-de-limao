"""Extracao de atributos quantitativos dos episodios do podcast.db (somente leitura).
Sem LLM: apenas regex e listas de palavras.  Uso:  python extracao.py  -> saida/atributos.csv
"""
import sys, os, re, csv, json, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import rows, norm, clean, quadro, segment

NI = 'nao_identificado'

# ---------------------------------------------------------------- qualidade da transcricao
def tem_loop(t, n=6, k=5):
    w = norm(t).split(); c = collections.Counter(tuple(w[i:i+n]) for i in range(len(w)-n))
    return bool(c) and c.most_common(1)[0][1] >= k

def sem_pontuacao(t):
    w = len(t.split()) or 1
    return (t.count('.') + t.count('?') + t.count('!')) / w < 0.01

LIBRAS = re.compile(r'adaptado\s+em\s+libras', re.I)
VINHETA = re.compile(r'refresco\s+[aá]cido|cheguei,?\s+cheguei', re.I)

# ---------------------------------------------------------------- genero do protagonista (bordao)
FEM_W = {'mae','irma','filha','avo','tia','prima','amiga','esposa','namorada','sogra','vizinha','dona','sua'}
MASC_W = {'pai','irmao','filho','avo','tio','primo','amigo','marido','namorado','sogro','vizinho','seu'}
def genero_protagonista(seg):
    m = seg['intro']
    if not m: return NI, 0
    art = norm(m.group(1)); resto = norm(m.group(2))
    # corta no fim do sintagma nominal
    resto = re.split(r'\b(?:entao|essa|esta|quem|que|uma|na|no|lembrando|antes|e acho|minha pequena)\b', resto)[0]
    gens = []
    first = 'f' if art.startswith('da') else 'm' if art.startswith('do') else None
    if first is None:  # "de dona X" / "de seu X"
        w = resto.split()[:1]
        first = 'f' if w and w[0] in ('dona', 'sua') else 'm' if w and w[0] in ('seu',) else None
    if first: gens.append(first)
    for mm in re.finditer(r'\be\s+(d[ao]s?|de)\s+(\w+)(?:\s+(\w+))?', resto):
        a = mm.group(1)
        if a.startswith('da'): gens.append('f')
        elif a.startswith('do'): gens.append('m')
        else:
            w = [x for x in (mm.group(2), mm.group(3)) if x]
            if any(x in ('irma','mae','filha','dona','esposa','amiga') for x in w): gens.append('f')
            elif any(x in ('irmao','pai','filho','seu','marido','amigo') for x in w): gens.append('m')
    if not gens: return NI, 0
    s = set(gens)
    return ('feminino' if s == {'f'} else 'masculino' if s == {'m'} else 'misto'), len(gens)

# ---------------------------------------------------------------- anuncios
SOZ = re.compile(r'n[aã]o\s+(?:t[oô]|estou)\s+sozinh[ao]', re.I)
COMIGO = re.compile(r'comigo(?:\s+hoje|\s+nesse\s+epis[oó]dio)?[\s,?.!]*(?:[eé]\s+)?(?:pela\s+primeira\s+vez\W+(?:e\s+eu\s+t[oô]\s+muito\s+feliz\W+)?[eé]\s+)?'
                    r'(?:(?:de\s+novo|novamente|mais\s+uma\s+vez)[\s,!?.]*(?:[eé]\s+)?)?(?:[ao]\s+)?(?:(?:minha|meu|nossa|nosso)\s+)?(?:amad[ao]\s+|querid\w*\s+|deliciosa\s+|maravilhos[ao]\s+)?'
                    r'([^.,!?]{1,60})', re.I)
CUPOM = re.compile(r'\bcupom\b|c[oó]digo\s+(?:de\s+desconto|promocional)|\bvaleu,?\s+(?-i:[A-Z])', re.I)
SPONSORS = [  # (regex sobre texto normalizado, nome canonico, setor)
    (r'pet\s*love', 'petlove', 'pets'),
    (r'\bair\s*b\w*|\berbimbi|\bairbimby', 'airbnb', 'turismo'),
    (r'\bh?[iy]dra[\s,]*ben[eiy]|hidraben[ei]', 'hidrabene', 'cosmeticos'),
    (r'\beba[cq]\w*|escola\s+britanica', 'ebac', 'educacao'),
    (r'conta\s*bili[sz]ei|contabilizei', 'contabilizei', 'financas'),
    (r'banco\s+do\s+brasil', 'banco_do_brasil', 'financas'),
    (r'\bemm?a\b', 'emma', 'casa'),
    (r'mercado\s*livre', 'mercado_livre', 'varejo'),
    (r'\bla\s*g[ou]a?pa|lagoapa|laguapa|guapone', 'la_guapa', 'alimentacao'),
    (r'\b(?:a?li?v\s*-?\s*a?u?p\w*|levanpe|levap\w*|lebup|livam\w*|livop\w*|alivupi?|aliva\w*|liveup|live\s*-?\s*up|levup)\b', 'liv_up', 'alimentacao'),
    (r'\bsanofi', 'sanofi', 'saude'), (r'clear\s*blue', 'clearblue', 'saude'), (r'astrazeneca', 'astrazeneca', 'saude'),
    (r'\bgsk\b', 'gsk', 'saude'), (r'amigo\s+h\b|einstein', 'einstein', 'saude'),
    (r'\bunfpa', 'unfpa', 'institucional'), (r'\bumani\b', 'umani', 'institucional'),
    (r'\bdove\b', 'dove', 'cosmeticos'), (r'\bavon\b', 'avon', 'cosmeticos'), (r'\bh?aps[ei]\b', 'apse', 'cosmeticos'),
    (r'\bsalve\b', 'salve', 'cosmeticos'),
    (r'audib\w+|audible', 'audible', 'livros_audio'), (r'skill?ow|skeelo', 'skeelo', 'livros_audio'),
    (r'\btag\b', 'tag_livros', 'livros_audio'),
    (r'host\w*gator|rochengar', 'hostgator', 'tecnologia'), (r'tintas\s+coral', 'coral', 'casa'),
    # marcas que apareceram na base de 354 episodios (grafias do Whisper entre parenteses)
    (r'boticario', 'boticario', 'cosmeticos'),
    (r'(?:e|el|li)?s\s*terine|listerine', 'listerine', 'cosmeticos'),          # "Elis Terine"
    (r'\blamb[iy]\b', 'lamby', 'casa'),                                       # "Lâmbi", perfumaria para casa
    (r'e?sparla[ck]\w*|\bcetol|setol\b', 'sparlack', 'casa'),                 # "Esparlax Setol"
    (r'citro[eë]?n', 'citroen', 'automotivo_transporte'),                    # "Marcitroen"
    (r'eco\s*rodovias', 'ecorodovias', 'automotivo_transporte'),
    (r'magalu|magazine\s+luiza', 'magalu', 'varejo'),
    (r'\ba?\s?pente\s+nova\b|panty\s*nova', 'pantynova', 'saude'),              # "Apente nova", bem-estar sexual
    (r'\bpitzi\b|\bpir\s+seguradora', 'pitzi', 'financas'),                    # "PIR Seguradora"
    (r'zap\s*si[gn]\w*', 'zapsign', 'tecnologia'),                            # "ZapSine"
    (r'\bhapp?e?n\b', 'happn', 'tecnologia'),                                 # "Happen"
    (r'\bwizard\b', 'wizard', 'educacao'),
    (r'\bo\s+ache\b|laboratorio\s+ache', 'ache', 'saude'),
    (r'sou\s+da\s+paz', 'instituto_sou_da_paz', 'institucional'),
    (r'senadonas', 'guia_senadonas', 'institucional'),
    (r'galinha\s+pintadinha', 'galinha_pintadinha', 'entretenimento_cultura'),
    (r'globo\s*play', 'globoplay', 'entretenimento_cultura'),
    (r'imagem\s+filmes', 'imagem_filmes', 'entretenimento_cultura'),
    (r'museu\s+d[oa]\s*a?\s*manha', 'museu_do_amanha', 'entretenimento_cultura'),
    (r'podcast\s+no\s+alvo|\bno\s+alvo\b.{0,40}\bicl\b', 'podcast_no_alvo', 'divulgacao_podcast'),
    (r'\baprenda\b.{0,40}podcast|podcast.{0,40}\baprenda\b|alvaro\s+le[im]', 'podcast_aprenda', 'divulgacao_podcast'),
    (r'lorenzet', 'lorenzetti', 'casa'), (r'\bamazon\b', 'amazon', 'varejo'), (r'\bmarisa\b', 'marisa', 'varejo'),
    (r'\besquilo\b', 'esquilo', 'livros_audio'),
    (r'radio\s+novelo', 'radio_novelo', 'divulgacao_podcast'),
    (r'podcast\s+o\s+que\s+te\s+trouxe|o\s+que\s+te\s+trouxe\s+aqui', 'podcast_o_que_te_trouxe_aqui', 'divulgacao_podcast'),
    (r'posso\s+mandar\s+audio|dani\s+calabresa', 'podcast_posso_mandar_audio', 'divulgacao_podcast'),
    (r'veneno\s+mora\s+ao\s+lado', 'podcast_o_veneno_mora_ao_lado', 'divulgacao_podcast'),
    (r'noia\s+minha', 'podcast_noia_minha', 'divulgacao_podcast'),
]
SPONSORS = [(re.compile(p), n, s) for p, n, s in SPONSORS]
def map_sponsor(txt):
    x = norm(txt)
    for p, n, s in SPONSORS:
        if p.search(x): return n, s
    return None

SOZ_AD = re.compile(r'n[aã]o\s+(?:t[oô]|estou)\s+sozinh[ao],?\s+meu\s+\w+|quem\s+t[aá]\s+aqui\s+comigo\s+hoje', re.I)
CUE = re.compile(r'comigo\s+hoje|\bcupo[mn]\b|n[oó]s\s*c[uo]p|c[oó]digo\s+(?:de\s+desconto|promocional)|\bvaleu,?\s+(?-i:[A-Z])'
                 r'|link\s+(?:que\s+eu\s+deixei\s+)?(?:aqui\s+)?na\s+descri|%\s+de\s+desconto|por\s+cento\s+de\s+desconto', re.I)
def _first_sponsor(w):
    for p, n, s in SPONSORS:
        mm = p.search(w)
        if mm: return mm.start(), n, s
    return None

def anuncios(seg):
    """Anuncios de terceiros. Marca so conta se aparecer numa janela de 250 caracteres
    em volta de uma pista de anuncio (cupom, 'comigo hoje', 'valeu X', link na descricao...)."""
    t = seg['t']; n = norm(t); L = len(t)
    abertura_ad = bool(SOZ_AD.search(t[:int(L*0.2)]))
    principal = None
    m0 = COMIGO.search(t[:int(L*0.25)])
    if m0:
        r = map_sponsor(m0.group(1)[:40])
        if r: principal = r
    marcas = []
    for m in CUE.finditer(t):
        a = max(0, m.start()-250)
        r = _first_sponsor(n[a:m.end()+250])
        if r and (r[1], r[2]) not in marcas: marcas.append((r[1], r[2]))
    if principal and principal not in marcas: marcas.insert(0, principal)
    if not principal and marcas: principal = marcas[0]
    tem = bool(marcas) or abertura_ad
    setores = {s for _, s in marcas}
    tipos = {'divulgacao_podcast' if s == 'divulgacao_podcast' else 'institucional' if s == 'institucional' else 'comercial' for s in setores}
    return dict(tem_anuncio=tem,
                tipo_anuncio='nenhum' if not tem else ('|'.join(sorted(tipos)) if tipos else NI),
                patrocinador_principal=principal[0] if principal else (NI if tem else 'nenhum'),
                setor_patrocinador=principal[1] if principal else (NI if tem else 'nenhum'),
                marcas_anunciadas='|'.join(x for x, _ in marcas), qtd_marcas=len(marcas))

# ---------------------------------------------------------------- comentarios de ouvintes
NIV = r"(?i:[\wÀ-ú]*(?:bili|beli|bli|vili|veli|bil[ií]|bel[ií]|v[ie]a\s*bl)[\wÀ-ú]*)"
GREET = re.compile(
    r"\b(?i:oi|ol[aá]|al[oô])\b[^.?!]{0,30}?" + NIV +
    r"|\b(?i:oi|ol[aá])\s*,?\s*(?i:gente|pessoal|galera|d[eé]ia|andr[eé]ia)\b"
    r"|\b(?i:aqui)\s+(?:quem\s+fala\s+)?[eé]\s+(?:a\s+|o\s+)?[A-ZÀ-Ú]"
    r"|\b(?i:aqui)\s+(?:a|o)\s+[A-ZÀ-Ú]"
    r"|\b(?i:quem)\s+(?:t[aá]\s+)?fal(?:a|ando)\s+(?:aqui\s+)?[eé]\s+"
    r"|\b(?i:[\wÀ-ú]*(?:bili|beli|bli|vili|veli|bel|bil|bl)[\wÀ-ú]*?(?:zers?|sers?|zer|ser|zard\w*|zaram|zz\w*|zas|zes|ses)\b)"
    r"|(?<=[.!?]\s)(?i:n[aã]o\s+|na\s+)?(?i:[ie]?n?viabiliza\w*)\s+(?:[\wÀ-ú]+\s+){0,3}?(?i:d[eoa]s?)\s+[A-ZÀ-Ú]"
    r"|\b(?i:moro)\s+(?:aqui\s+)?(?:em|no|na)\s+[A-ZÀ-Ú]"
    r"|\b(?i:meu)\s+nome\s+[eé]\s+|\b(?i:me)\s+chamo\s+"
    r"|\b(?:(?i:eu)\s+)?falo\s+(?:aqui\s+|diretamente\s+)?d[eoa]s?\s+[A-ZÀ-Ú]"
    r"|\b(?:(?i:eu)\s+)?sou\s+(?:a\s+|o\s+)?[A-ZÀ-Ú][\wÀ-ú]+,?\s+(?:de|do|da)\s+[A-ZÀ-Ú]", re.U)
FECHO = re.compile(r"cupom|volto\s+em\s+breve|telegram|link\s+(?:que\s+est[aá]\s+)?na\s+descri", re.I)

def comentarios(seg):
    """retorna inicio dos comentarios (indice em t), qtd de ouvintes, lista de (pos, trecho)"""
    t = seg['t']; L = len(t)
    start_oqv = (len(seg['abertura']) + len(seg['relato'])) if seg['tem_oqv'] else None
    gs = [m for m in GREET.finditer(t) if m.start() > 0.5*L]
    if start_oqv is not None:
        gs = [m for m in gs if m.start() >= start_oqv - 20]
    s0 = start_oqv if start_oqv is not None else (gs[0].start() if gs else None)
    end = L
    if s0 is not None:
        for mm in FECHO.finditer(t, s0):
            end = mm.start(); break
        # o anuncio final costuma comecar algumas frases antes do cupom: recua ate marca conhecida
        win = t[s0:end]
        for p, n, s in SPONSORS:
            mm = p.search(norm(win))
            if mm and n != 'outro_podcast' and mm.start() > 200: end = min(end, s0 + mm.start())
    gs = [m for m in gs if m.start() < end]
    # descarta saudacoes dentro do discurso da Deia no encerramento ("oi gente" de anuncio final e raro)
    clusters = []
    if start_oqv is not None and len(t[s0:end].split()) > 60:
        clusters.append([s0, s0 + 1])  # 1o audio comeca logo apos "o que voces acham?"
    for m in gs:
        if clusters and (m.start() - clusters[-1][1] < 150 or m.start() - clusters[-1][0] < 150):
            clusters[-1][1] = m.end()
        else:
            clusters.append([m.start(), m.end()])
    start = s0
    return start, len(clusters), clusters, end

# ouvintes: genero e local pela autoapresentacao
OUV_ID = re.compile(r"\b(?:aqui\s+(?:quem\s+fala\s+)?(?:[eé]\s+)?|quem\s+fala\s+[eé]\s+|eu\s+sou\s+|sou\s+)(a|o)\s+([A-ZÀ-Ú][\wÀ-ú]+)", re.U)
def ouvintes_genero(t, clusters):
    f = m = 0
    for a, b in clusters:
        x = OUV_ID.search(t[a:b+120])
        if x:
            if x.group(1).lower() == 'a': f += 1
            else: m += 1
    return f, m

UFS = {'acre':'AC','alagoas':'AL','amapa':'AP','amazonas':'AM','bahia':'BA','ceara':'CE','distrito federal':'DF','brasilia':'DF',
 'espirito santo':'ES','goias':'GO','maranhao':'MA','mato grosso do sul':'MS','mato grosso':'MT','minas gerais':'MG','minas':'MG',
 'para':'PA','paraiba':'PB','parana':'PR','pernambuco':'PE','piaui':'PI','rio de janeiro':'RJ','rio grande do norte':'RN',
 'rio grande do sul':'RS','rondonia':'RO','roraima':'RR','santa catarina':'SC','sao paulo':'SP','sergipe':'SE','tocantins':'TO',
 # capitais e cidades frequentes
 'belo horizonte':'MG','salvador':'BA','fortaleza':'CE','recife':'PE','curitiba':'PR','porto alegre':'RS','manaus':'AM','belem':'PA',
 'goiania':'GO','florianopolis':'SC','vitoria':'ES','natal':'RN','joao pessoa':'PB','maceio':'AL','aracaju':'SE','teresina':'PI',
 'sao luis':'MA','cuiaba':'MT','campo grande':'MS','porto velho':'RO','boa vista':'RR','macapa':'AP','palmas':'TO','rio branco':'AC',
 'campinas':'SP','santos':'SP','guarulhos':'SP','osasco':'SP','sorocaba':'SP','ribeirao preto':'SP','niteroi':'RJ','londrina':'PR',
 'uberlandia':'MG','juiz de fora':'MG','joinville':'SC','feira de santana':'BA','sao bernardo':'SP','santo andre':'SP','abc':'SP'}
UFS.pop('para'); UFS['do para'] = 'PA'; UFS['no para'] = 'PA'
# chaves que tambem sao palavras comuns: so valem logo apos "falo de / sou de / moro em"
AMBIG = {'natal', 'vitoria', 'palmas', 'minas', 'santos', 'abc', 'porto', 'eua', 'chile', 'paris'}
PAISES = ['portugal','estados unidos','eua','canada','alemanha','inglaterra','irlanda','franca','italia','espanha','japao','australia',
          'suica','holanda','argentina','chile','londres','lisboa','porto','dublin','nova york','paris','toronto','suecia','noruega','mexico']
LOC = re.compile(r"\b(?:falo|falando|sou|moro|aqui)\s+(?:aqui\s+)?(?:d[eoa]s?|em|no|na)\s+([^.,!?]{2,45})")
def ouvintes_local(t, clusters):
    locs = []
    for a, b in clusters:
        w = norm(t[a:b+160])
        x = LOC.search(w)
        cand = x.group(1) if x else w
        ok = lambda k: x is not None or k not in AMBIG
        hit = None
        # estados/cidades brasileiras primeiro (evita "porto" casar em "porto alegre")
        for k in sorted(UFS, key=len, reverse=True):
            if ok(k) and re.search(r'\b' + k + r'\b', cand): hit = UFS[k]; break
        if not hit:
            for p in PAISES:
                if ok(p) and re.search(r'\b' + p + r'\b', cand): hit = 'exterior'; break
        locs.append(hit)
    return locs

# ---------------------------------------------------------------- zona cinza
ZC = re.compile(r'zonas?\s+cinzas?', re.I)  # "zona cinzinha" (PROTECAO) e a Deia falando do proprio conselho: nao incluir
NEG_ZC = re.compile(r'(?:n[aã]o|nem|nenhuma?|zero|sem)\s+(?:\w+\s+){0,4}$', re.I)
def zona_cinza(seg, com_start):
    t = seg['t']
    pos = []
    for m in ZC.finditer(t):
        if com_start is not None and m.start() >= com_start: continue  # fala de ouvinte
        ctx_before = t[max(0, m.start()-40):m.start()]
        ctx_after = t[m.end():m.end()+30]
        if NEG_ZC.search(ctx_before) or re.match(r'\W*n[aã]o\b', ctx_after, re.I) and re.search(r'tem\s+$', ctx_before):
            continue
        pos.append(m.start())
    return bool(pos), len(pos)

# ---------------------------------------------------------------- lexicos (apenas no relato)
PAPEIS = {
 'marido': r'marido|esposo', 'esposa': r'esposa', 'namorado': r'namorado|noivo|boy\w*', 'namorada': r'namorada|noiva',
 'ex': r'\bex\b|ex-\w+|ex\s+marido|ex\s+namorad\w', 'sogra': r'sogra', 'sogro': r'sogro', 'cunhada': r'cunhada', 'cunhado': r'cunhado',
 'mae': r'\bm[aã]e\b|\bm[aã]ezinha', 'pai': r'\bpai\b|\bpaizinho', 'irma': r'\birm[aã]\b', 'irmao': r'\birm[aã]o\b',
 'filho_filha': r'\bfilh[oa]s?\b', 'avo': r'\bav[oóô]s?\b|\bvov[oóô]', 'tio_tia': r'\bti[oa]s?\b', 'primo_prima': r'\bprim[oa]s?\b',
 'amigo_amiga': r'\bamig[oa]s?\b', 'vizinho_vizinha': r'\bvizinh[oa]s?\b', 'chefe': r'\bchefe|\bpatr[aã]o|\bpatroa|\bgerente|\bsupervisor\w*|\bcoordenador\w*',
 'colega': r'\bcolegas?\b', 'amante': r'\bamante|\bamante|\boutra\s+mulher', 'policia': r'\bpol[ií]cia|\bpolicial|\bdelegad\w+',
 'advogado': r'\badvogad\w+', 'medico': r'\bm[eé]dic[oa]s?\b', 'cliente': r'\bclientes?\b', 'professor': r'\bprofessor\w*',
}
PAPEIS = {k: re.compile(v, re.I) for k, v in PAPEIS.items()}
TEMAS = {  # termos fortes; o tema e marcado se houver >= limiar ocorrencias no relato
 'traicao': (r'\btrai\w*|\bchifr\w+|\bamante\b|\bcorn[oa]\b|\bpular\s+a\s+cerca|\bte\s+traindo|\binfidel\w*', 3),
 'dinheiro': (r'\breais\b|\bR\$|\bdinheiro|\bd[ií]vidas?\b|\bemprest\w+|\bpix\b|\bpagar\w*|\bpagou|\bsal[aá]rio|\bheran[cç]a|\bconta\s+banc', 6),
 'trabalho': (r'\btrabalh\w+|\bempresa|\bemprego|\bchefe|\bcolegas?\s+de\s+trabalho|\bdemiti\w+|\bdemiss\w+|\bescrit[oó]rio|\bcontrat\w+', 8),
 'casamento': (r'\bcasamento|\bcasad[oa]s?\b|\bcasou|\bcasar\b|\bmarido|\besposa|\bnoiv\w+|\bdiv[oó]rci\w+|\bseparar\w*|\bsepara[cç][aã]o', 6),
 'violencia': (r'\bagress\w+|\bagrediu|\bbateu\b|\bsoco\b|\btapa\b|\bviol[eê]ncia|\bespancou|\bameaç\w+|\bmedida\s+protetiva|\babus\w+', 3),
 'policia_justica': (r'\bpol[ií]cia|\bdelegacia|\bboletim\s+de\s+ocorr[eê]ncia|\bb\.?\s*o\.?\b|\bprocesso\s+(?:judicial|trabalhista|na\s+justi)\w*|\bprocessa\w+|\badvogad\w+|\bjuiz|\bjusti[cç]a|\bpres[oa]\b|\bcadeia', 3),
 'gravidez_filhos': (r'\bgr[aá]vida|\bgravidez|\bbebê\b|\bbebezinh\w+|\bnenê|\bparto|\bengravid\w+|\bgesta[cç][aã]o', 3),
 'saude': (r'\bhospital|\bm[eé]dic[oa]|\bdoen[cç]a|\bc[aâ]ncer|\bcirurgia|\binternad\w+|\btratamento|\bdiagn[oó]stic\w+|\bdepress[aã]o|\bterapia|\bpsic[oó]log\w+', 4),
 'golpe': (r'\bgolpe\w*|\bgolpista|\benganou|\bestelionat\w+|\bpir[aâ]mide', 3),
 'sexo': (r'\bsexo\b|\btransar\w*|\btransou|\bnude|\bpelad[oa]|\bmotel', 2),
 'religiao': (r'\bigreja|\bpastor|\bcrente|\bevang[eé]lic\w+|\bdeus\b|\bculto\b|\bmissa|\bpadre', 4),
}
TEMAS = {k: (re.compile(v, re.I), th) for k, (v, th) in TEMAS.items()}

PONEI = re.compile(r'\bp[oô]n[eê]i?\w*', re.I)

# palavras compostas com "ponei" (anonimizacao da Deia: Ponebras, Poneilandia, Poneidonals, Leponei...)
PONEI_TOK = re.compile(r'[\wÀ-ú]+(?:-[\wÀ-ú]+)*', re.U)
PONEI_NUC = re.compile(r'p[oô]n[eêé]', re.I)
# palavras reais do portugues que contem "pone" (componente, japonesa, imponente, expoente...)
PONEI_REAL = re.compile(r'^(?:\w*compon|\w*impon|\w*expon|\w*propon|\w*depon|\w*opon|\w*japon|\w*dispon|\w*repon|\w*transpon|\w*sobrepon|\w*contrapon|\w*pospon|poner$|ponencia)', re.I)
PONEI_SIMPLES = {'ponei', 'poneis', 'pone', 'ponem', 'poney', 'ponie'}
PONEI_STOP = set('e o a os as de da do um uma que pra para com na no em se ele ela eu voce mas ja nao sim tudo isso esse essa ai la ne gente entao porque quando mesmo'.split())
AD_CTX = re.compile(r'meu\s+kit|link\s+(?:que\s+est[aá]\s+)?na\s+descri|cupo[mn]|n[oó]s\s*c[uo]p|desconto|mai[uú]sculo|tudo\s+junto|numeral|sem\s+acento|sem\s+assento', re.I)

def palavras_ponei(t):
    """retorna (compostas, qtd_simples, cupons): compostas = lista ordenada de formas normalizadas distintas"""
    comp, cup = [], []; simples = 0
    for m in PONEI_TOK.finditer(t):
        w = m.group(0)
        if not PONEI_NUC.search(w): continue
        k = norm(w).strip('-')
        if PONEI_REAL.match(k): continue
        ctx = t[max(0, m.start()-120):m.end()+120]
        if AD_CTX.search(ctx) or re.search(r'\d', k):  # codigo de cupom de anuncio (Ponei50, PONEIBENE15, Guapone)
            if k not in cup: cup.append(k)
            continue
        if k in PONEI_SIMPLES:
            simples += 1
            # expressao de 2-3 palavras: "Ponei Paper", "ponei de acucar", "Termas do Ponei", "Pone Casa Pone Vida"
            pal = lambda s: re.findall(r'[\wÀ-ú]+', s)
            depois = pal(t[m.end():m.end()+40]); antes = pal(t[max(0, m.start()-30):m.start()])
            cap = lambda x: x[:1].isupper()
            exp = None
            if len(depois) >= 2 and depois[0] in ('de', 'da', 'do') and norm(depois[1]) not in PONEI_STOP \
                    and re.match(r'\s+\w+\s', t[m.end():m.end()+6]):
                exp = f'ponei {depois[0]} {norm(depois[1])}'
            elif depois and re.match(r'\s+[\wÀ-ú]', t[m.end():m.end()+3]) and \
                    (cap(depois[0]) or norm(depois[0]) in ('casa', 'vida')) and norm(depois[0]) not in PONEI_STOP:
                exp = 'ponei ' + norm(depois[0])
            elif len(antes) >= 2 and antes[-1] in ('do', 'da') and cap(antes[-2]):
                exp = f'{norm(antes[-2])} {antes[-1]} ponei'
            if exp and exp not in comp: comp.append(exp)
            continue
        if k not in comp: comp.append(k)
    return comp, simples, cup
GATILHO = re.compile(r'gatilho|conte[uú]do\s+sens[ií]vel|somos\s+contra\s+(?:a\s+)?viol[eê]ncia|hist[oó]ria\s+(?:muito\s+)?(?:pesada|sens[ií]vel|dura|forte)', re.I)
REAIS = re.compile(r'R\$\s*\d|\b\d[\d.,]*\s*(?:mil\s+)?reais\b|\b(?:mil|cem|cinquenta|vinte|trinta|quarenta|cem)\s+(?:mil\s+)?reais\b', re.I)
ANDREIA = re.compile(r'\b(?:andr[eé]ia|d[eé]ia)\b', re.I)

def lexicos(rel):
    out = {}
    pres = [k for k, p in PAPEIS.items() if p.search(rel)]
    out['papeis'] = '|'.join(pres); out['qtd_papeis'] = len(pres)
    for k, (p, th) in TEMAS.items():
        n = len(p.findall(rel)); out[f'n_{k}'] = n; out[f'tema_{k}'] = n >= th
    return out

def extrai(r):
    idv, tit, raw, qtd, criado = r
    seg = segment(raw); t = seg['t']
    g, nprot = genero_protagonista(seg)
    ad = anuncios(seg)
    cst, nouv, clusters, cend = comentarios(seg)
    rel = seg['relato'] if seg['tem_oqv'] else t[len(seg['abertura']):cst] if cst else seg['relato']
    zc, nzc = zona_cinza(seg, cst)
    comp, simples, cup = palavras_ponei(t[:cst] if cst else t)  # so a voz da Deia (abertura + relato)
    W = lambda s: len(s.split())
    d = dict(id_video=idv, titulo=tit, quadro=quadro(tit), qtd_palavras=qtd,
             versao_libras=bool(LIBRAS.search(t[:600])), tem_vinheta=bool(VINHETA.search(t[:800])),
             transcricao_com_loop=tem_loop(t), transcricao_sem_pontuacao=sem_pontuacao(t),
             estrutura_completa=seg['tem_intro'] and seg['tem_vamos'] and cst is not None,
             genero_protagonista=g, qtd_protagonistas_intro=nprot,
             **ad,
             zona_cinza=zc, qtd_mencoes_zona_cinza=nzc,
             qtd_palavras_abertura=W(seg['abertura']), qtd_palavras_relato=W(rel),
             qtd_palavras_comentarios=W(t[cst:cend]) if cst else 0,
             usa_anonimizacao_ponei=bool(comp) or simples > 0,
             palavras_ponei='|'.join(comp), qtd_palavras_ponei=len(comp), qtd_ponei_simples=simples,
             cupons_ponei_anuncio='|'.join(cup),
             tem_alerta_gatilho=bool(GATILHO.search(t[:int(len(t)*0.15)] + seg['abertura'])),
             qtd_valores_reais=len(REAIS.findall(rel)),
             qtd_vocativo_andreia_relato=len(ANDREIA.findall(rel)),
             **lexicos(rel))
    return d, seg, cst, clusters, cend

# ---------------------------------------------------------------- niveis de confianca
# NIVEL 100: regra estrutural/deterministica, conferida em TODOS os casos (ou em todos os negativos e
#            raros + amostra grande) sem nenhum erro. Pode ir direto para o grafico.
# NIVEL 90:  precisao pontual >= 90% em amostra conferida a mao, mas com amostra menor ou casos ambiguos.
#            Use com nota de rodape ("estimativa, precisao ~90%").
MIN_PALAVRAS = 300  # abaixo disso a transcricao esta truncada e as regras de conteudo nao decidem

NIVEL_100 = ['quadro', 'qtd_palavras', 'versao_libras', 'transcricao_com_loop', 'transcricao_sem_pontuacao',
             'genero_protagonista', 'tem_anuncio', 'patrocinador_principal', 'setor_patrocinador',
             'marcas_anunciadas', 'qtd_marcas', 'tipo_anuncio']
TEMAS_OK = ['traicao', 'dinheiro', 'casamento', 'saude', 'golpe', 'gravidez_filhos']
NIVEL_90 = ['usa_anonimizacao_ponei', 'zona_cinza', 'tem_alerta_gatilho', 'palavras_ponei', 'qtd_palavras_ponei', 'qtd_palavras_relato'] + \
           ['tema_' + k for k in TEMAS_OK]
BOOL_CONTEUDO = {'tem_anuncio', 'usa_anonimizacao_ponei', 'zona_cinza', 'tem_alerta_gatilho'} | {'tema_' + k for k in TEMAS_OK}

def nivelado(d, colunas):
    curta = (d['qtd_palavras'] or 0) < MIN_PALAVRAS
    o = dict(id_video=d['id_video'], titulo=d['titulo'])
    for k in colunas:
        v = d[k]
        if k in BOOL_CONTEUDO:
            v = NI if curta else str(bool(v)).lower()
        elif isinstance(v, bool):
            v = str(v).lower()
        elif k == 'qtd_palavras_relato' and not d['estrutura_completa']:
            v = NI
        elif curta and v == 'nenhum':
            v = NI
        o[k] = v
    return o

def salva(path, linhas):
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0].keys())); w.writeheader(); w.writerows(linhas)

def inventario_ponei(rs):
    """uma linha por (palavra composta, episodio) para o grafico de vocabulario"""
    linhas = []
    for d in rs:
        for w in filter(None, d['palavras_ponei'].split('|')):
            linhas.append(dict(palavra=w, id_video=d['id_video'], titulo=d['titulo'], quadro=d['quadro']))
    return linhas

if __name__ == '__main__':
    os.makedirs('saida', exist_ok=True)
    out = [extrai(r)[0] for r in rows()]
    salva('saida/atributos.csv', out)                                    # todos os candidatos (auditoria)
    salva('saida/atributos_nivel_100.csv', [nivelado(d, NIVEL_100) for d in out])
    salva('saida/atributos_nivel_90.csv', [nivelado(d, NIVEL_100 + NIVEL_90) for d in out])
    inv = inventario_ponei(out)
    if inv: salva('saida/palavras_ponei.csv', inv)
    print(len(out), 'episodios -> saida/atributos.csv, atributos_nivel_100.csv, atributos_nivel_90.csv;',
          len(inv), 'linhas em palavras_ponei.csv')
