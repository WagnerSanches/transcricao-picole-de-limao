import os, sqlite3, re, unicodedata, sys
sys.stdout.reconfigure(encoding='utf-8')
# podcast.db fica na raiz do projeto, um nível acima desta pasta (funciona em qualquer computador)
DB = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'podcast.db')).replace(os.sep, '/')

def rows():
    c = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
    r = c.execute('select id_video,titulo,transcricao,qtd_palavras,criado_em from episodios order by criado_em').fetchall()
    c.close(); return r

def norm(s):
    s = unicodedata.normalize('NFKD', s.lower())
    return ''.join(ch for ch in s if not unicodedata.combining(ch))

def clean(t): return re.sub(r'\s+', ' ', t or '').strip()

QUADROS = [('picole','picole_de_limao'),('pico le','picole_de_limao'),('luz acesa','luz_acesa'),('alarme','alarme'),
 ('especial de ferias','especial_ferias'),('especial ferias','especial_ferias'),('especial de natal','especial_natal'),
 ('amor nas redes','amor_nas_redes'),('correntes','correntes'),('mico meu','mico_meu'),('marreta','marreta'),('detesto','detesto')]
def quadro(titulo):
    t = norm(titulo)
    for k, v in QUADROS:
        if k in t: return v
    return 'outro'

# ---------- segmentacao ----------
INTRO = re.compile(r'(?:contar|conhecer)\s+(?:[\wÀ-ú]+\s+){0,4}?(?:a|uma)\s+hist[oó]ria\s+(d[ao]s?|de(?=\s+(?:dona|seu|sua|seus)\b))\s+([^.?!]{0,90})', re.I)
VAMOS = re.compile(r'vamos\s+(?:l[aá][,.!?]?\s+)?(?:vamos\s+)?(?:de|da|na|à|a|pra|para)?\s*hist[oó]ria', re.I)
OQV = re.compile(r'(?:o\s+)?que\s+(?:que\s+)?voc[eê]s\s+(?:acham|achariam|fariam|teriam\s+feito)', re.I)
def segment(raw):
    """retorna dict com abertura, relato, pos (comentarios+encerramento) e flags"""
    t = clean(raw); L = len(t) or 1
    mi = INTRO.search(t[:int(L*0.3)])
    mv = None
    for m in VAMOS.finditer(t[:int(L*0.35)]):
        if not mi or m.start() >= mi.start(): mv = m; break
    if mv: s0 = mv.end()
    elif mi: s0 = mi.end()
    else: s0 = 0
    cut = None
    for m in OQV.finditer(t):
        if m.start() > 0.45*L: cut = m; break
    e = cut.end() if cut else L
    return dict(t=t, abertura=t[:s0], relato=t[s0:e], pos=t[e:], tem_intro=bool(mi), tem_vamos=bool(mv), tem_oqv=bool(cut), intro=mi)
