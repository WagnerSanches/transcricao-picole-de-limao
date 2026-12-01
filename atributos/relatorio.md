# Atributos quantitativos: Não Inviabilize (podcast.db)

Base: 216 episódios (165 Picolé de Limão, 16 Luz Acesa, 11 Alarme, 10 Especial de Férias e 14 de outros quadros).
O banco foi aberto só em modo leitura (`mode=ro`). Não usei LLM, só regex e listas de palavras.

- Código: `atributos/base.py` (leitura e segmentação) e `atributos/extracao.py` (regras)
- Saídas:
  - `atributos/saida/atributos_nivel_100.csv`: só os atributos de **nível 100** (quase certeza)
  - `atributos/saida/atributos_nivel_90.csv`: nível 100 + **nível 90** (precisão ≥ 90%)
  - `atributos/saida/palavras_ponei.csv`: uma linha por (palavra com "pônei", episódio)
  - `atributos/saida/atributos.csv`: todos os candidatos, inclusive descartados, para auditoria
- Esquema: `atributos/esquema_aprovados.json`
- Para rodar: `cd atributos && python extracao.py` (cerca de 7 s)

## Como a precisão foi estimada

Para cada atributo, rodei a regra nos 216 episódios. Depois imprimi o trecho que disparou a regra, para uma amostra
aleatória (com seed fixa) de positivos e, quando fazia sentido, para **todos** os negativos ou casos raros. Conferi cada
trecho à mão. A precisão é acertos / conferidos. O "IC95 inf." é o limite inferior do intervalo de Wilson a 95%, ou seja,
o pior caso plausível com aquela amostra. Amostras pequenas têm IC largo, e isso está indicado na tabela.

Nos temas, o critério de acerto é "o tema faz parte da história", e não só "a palavra aparece".

## Estrutura dos episódios e separação da voz da Déia

```
[vinheta] → "Oi gente, cheguei" → "não tô sozinha... quem tá aqui comigo hoje é <MARCA>" → (cupom)
→ "hoje eu vou contar pra vocês a história DA/DO <nome>" → "vamos de história"
→ RELATO (Déia narra em 3ª pessoa, com opiniões dela misturadas e falas citadas da protagonista)
→ "O que vocês acham?" → ÁUDIOS DE OUVINTES ("Oi, Não Inviabilizers, aqui é a X, falo de Y")
→ anúncio final → "um beijo, gente, e eu volto em breve"
```

- **Voz da Déia vs. protagonista:** como os relatos são narrados pela Déia em 3ª pessoa, a concordância em 1ª pessoa
  ("fiquei nervosa") reflete na maior parte das vezes a própria Déia ou uma citação. Por isso o gênero vem **só** do
  artigo no bordão de abertura, que é dito sobre a protagonista e não sobre a Déia.
- **Voz da Déia vs. ouvintes:** tudo depois de "o que vocês acham?" é tratado como fala de ouvinte. Assim, zona
  cinza e temas usam apenas o relato.
- O bordão "quem mandou a história foi..." **não aparece nenhuma vez** na base.
- `criado_em` é a data de inserção no banco (a partir de 27/08/2026), **não** a data de publicação.

## Variações do Whisper e como as regras lidam com elas

| Variação | Exemplos encontrados | Tratamento |
|---|---|---|
| Nome do podcast | "Naza Abelizer", "Ivea Blizzard", "Inomibilizers", "Gabelizers", "Noivo Abilize" | regex por fragmento (`bili/beli/bli/vili...` + sufixos `zers/sers/zard...`) |
| Patrocinador | "EBAQ"/"Ebaque", "Idra Bene"/"hidrabeni", "Alivã"/"Levup"/"livampi", "Lagoapa", "erbimbi" | dicionário de apelidos por marca, aplicado ao texto normalizado (sem acento, minúsculo) |
| Quadro no título | "PICOLÉ LIMÃO", "PICOLE DE LIMÃO", "Pico Lé" | normalização + lista de chaves |
| Sem pontuação/minúsculas | 14 episódios (FOTOGÊNICA, CERVEJINHA, vários Luz Acesa) | regras de abertura não dependem de pontuação; flag `transcricao_sem_pontuacao` |
| Alucinação em loop | "Chiu, luz acesa, história de amendo" repetido 32× | flag `transcricao_com_loop`; segmentação procura o bordão depois do loop |
| Homófonos | "trançar o cabelo" → "transar o cabelo"; "bebe" (verbo) vs. "bebê" | `bebê` exige acento; `tema_sexo` reprovado por isso |
| Cidades | "Bovista" (Boa Vista), "poços de caudas" | busca também o estado ("Bovista, Roraima" → RR); cidade isolada com erro fica sem UF |
| Palavras comuns que são lugares | "para" (Pará), "Natal", "Vitória" (nome), "Porto" (Porto Alegre) | só valem logo após "falo de / sou de / moro em"; estados são testados antes de países |

## Níveis de confiança

Os dados estão em dois níveis, para o gráfico poder usar cada um com a nota certa:

- **Nível 100 (quase certeza):** regra estrutural ou determinística, conferida em **todos** os casos da base (ou em todos
  os negativos e casos raros, mais todos os positivos de cada marca), sem nenhum erro encontrado. Pode ir para o gráfico
  sem ressalva. Arquivo: `saida/atributos_nivel_100.csv`.
- **Nível 90:** precisão pontual ≥ 90% numa amostra conferida à mão, mas com algum erro encontrado, amostra pequena ou
  casos ambíguos. No gráfico, vale uma nota do tipo "estimativa automática, precisão ~90%". Arquivo:
  `saida/atributos_nivel_90.csv`, que traz as colunas de nível 100 e as de nível 90.

"100" quer dizer "nenhum erro nesta base", não "impossível errar". Em 1.000+ episódios novos, o risco principal é uma
**marca nova** que não está no dicionário. Nesse caso ela sai como `nao_identificado`, não como uma marca errada.

Todos os atributos cobrem **todos os quadros** (Picolé, Luz Acesa, Alarme, especiais etc.). Para filtrar, use a coluna `quadro`.

## A) Tabela de atributos

### Nível 100

| Atributo | Tipo | Valores | Método / padrões | Cobertura | Como foi conferido |
|---|---|---|---|---|---|
| `quadro` | categoria | picole_de_limao, luz_acesa, alarme, especial_ferias, especial_natal, amor_nas_redes, correntes, mico_meu, marreta, detesto, outro | palavra-chave no título | 216/216 | todos os 216 títulos lidos |
| `qtd_palavras` | número | inteiro | coluna original do banco | 216/216 | n/a |
| `versao_libras` | booleano | true, false | "conteúdo de podcast adaptado em libras para o YouTube" nos primeiros 600 caracteres | 216/216 | 8/8 positivos lidos; a frase é fixa |
| `transcricao_com_loop` | booleano | true, false | 6-grama repetido ≥ 5 vezes | 216/216 | 4/4 |
| `transcricao_sem_pontuacao` | booleano | true, false | < 1 sinal (. ? !) a cada 100 palavras | 216/216 | métrica direta |
| `genero_protagonista` | categoria | feminino, masculino, misto, nao_identificado | artigo em "história **da/do** X"; "de dona/seu X"; "da X e do Y" = misto | 203/216 (94%) | 66/66 conferidos (todos os não femininos + 30 femininos); em mais de 200 aberturas lidas o artigo concorda com o nome |
| `tem_anuncio` | booleano | true, false, nao_identificado | marca do dicionário a até 250 caracteres de uma pista (comigo hoje, cupom, "valeu &lt;Marca&gt;", link na descrição, % de desconto) **ou** "não tô sozinha, meu público" na abertura | 214/216 | os 42 negativos lidos com busca extra por "desconto/patrocínio/aplicativo/site": nenhum anúncio perdido; positivos = todos com marca identificada |
| `patrocinador_principal` | categoria | petlove, airbnb, hidrabene, … , nenhum, nao_identificado | marca logo depois de "quem tá aqui comigo hoje é…"; dicionário de 35 marcas/podcasts com as grafias do Whisper | 172/174 com anúncio | o trecho de cada marca foi lido (todas as marcas, 2 a 4 trechos por marca) |
| `marcas_anunciadas` | lista | marcas separadas por `\|` | todas as marcas do episódio (anúncio de abertura e de encerramento) | idem | idem; só 1 episódio tem 2 marcas (DRAGA: podcast do Einstein) |
| `qtd_marcas` | número | 0, 1, 2 | tamanho da lista | idem | idem |
| `setor_patrocinador` | categoria | pets, turismo, cosmeticos, financas, alimentacao, educacao, casa, saude, varejo, livros_audio, tecnologia, institucional, divulgacao_podcast, nenhum, nao_identificado | tabela marca → setor | idem | determinístico |
| `tipo_anuncio` | categoria | comercial, institucional, divulgacao_podcast, nenhum, nao_identificado | setor da marca | idem | determinístico |

### Nível 90

| Atributo | Tipo | Valores | Método / padrões | Cobertura | Precisão (conferidos) | IC95 inf. |
|---|---|---|---|---|---|---|
| `usa_anonimizacao_ponei` | booleano | true, false, nao_identificado | palavra com "pône(i)" na fala da Déia (abertura + relato), sem palavras reais (componente, japonesa, imponente…) e sem códigos de cupom | 214/216 | 74/75 (todos os positivos; erro: "papai Noel, eu quero um outro pônei", o animal) | 93% |
| `palavras_ponei` | lista | formas normalizadas separadas por `\|` | ver seção "Palavras com pônei" | 75 episódios | inventário inteiro lido (93 formas); ~2 formas são cortes do Whisper ("ponei-la", "ponei-lhe") | n/a |
| `qtd_palavras_ponei` | número | inteiro | tamanho da lista | idem | idem | n/a |
| `zona_cinza` | booleano | true, false, nao_identificado | "zona(s) cinza(s)" **antes** dos comentários e sem negação | 214/216 | 12/13 (todas as menções lidas) | 67% |
| `tem_alerta_gatilho` | booleano | true, false, nao_identificado | "conteúdo sensível", "gatilho", "somos contra violência" na abertura | 214/216 | 15/15 | 80% |
| `qtd_palavras_relato` | número | inteiro, nao_identificado | palavras entre "vamos de história" e "o que vocês acham?" | 201/216 | fronteiras conferidas em 66 aberturas e 32 transições | n/a |
| `tema_traicao` | booleano | true, false, nao_identificado | ≥ 3 de trai\*, amante, chifr\*, corno, infidel\* | 214/216 | 14/14 | 78% |
| `tema_dinheiro` | booleano | idem | ≥ 6 de reais, dinheiro, dívida, empréstimo, pix, pagar, salário, herança | 214/216 | 17/17 | 82% |
| `tema_casamento` | booleano | idem | ≥ 6 de casamento, casad\*, marido, esposa, noiv\*, divórcio, separação | 214/216 | 18/18 | 82% |
| `tema_saude` | booleano | idem | ≥ 4 de hospital, médic\*, doença, cirurgia, internad\*, depressão, terapia | 214/216 | ~16,5/17 | ~72% |
| `tema_golpe` | booleano | idem | ≥ 3 de golpe\*, golpista, enganou, estelionato, pirâmide | 214/216 | 7/7 | 65% |
| `tema_gravidez_filhos` | booleano | idem | ≥ 3 de grávida, gravidez, **bebê** (com acento), engravid\*, parto | 214/216 | 17/18 (o erro, "bebe" verbo, foi corrigido) | 74% |

Nos booleanos de conteúdo, a regra só fica `nao_identificado` nos 2 episódios com menos de 300 palavras (o aviso do
prêmio APCA e a divulgação do Histórias da Firma). Nos temas, `zona_cinza` e gatilho, a amostra é pequena (IC95 inferior
entre 65% e 82%). Antes de publicar números finos na base de 1.000+ episódios, vale conferir mais uns 30 casos de cada.

## Anunciantes

A Déia lê o anúncio sempre no mesmo molde: "hoje eu não tô sozinha, meu público. Quem tá aqui comigo hoje é a
&lt;MARCA&gt;", com cupom no início e/ou no fim do episódio. A regra só aceita uma marca se ela estiver perto de uma dessas
pistas. Por isso, uma marca citada dentro da história (por exemplo, "desconto de funcionário" no COLCHÃO, ou
"aplicativo do banco" no ARANHA) não conta.

Grafias do Whisper cobertas pelo dicionário (amostra): "conta Bilizei/Bilisei" → Contabilizei; "EBAQ/Ebaque/IBAC" → EBAC;
"Hydra/Idra/Hidra Bene, hidrabeni" → Hidrabene; "Alivã, Alivamp, LeVap, Levanpe, livam, live-up" → Liv Up;
"Lagoapa/Laguapa" → La Guapa; "erbimbi/airbimby" → Airbnb; "AudiBow" → Audible; "Skillow" → Skeelo;
"Rochengar" → HostGator; "Apse/Apsi/Hapse" → Apse.

Divulgação de outros podcasts virou categoria própria: Rádio Novelo, O Que Te Trouxe Aqui (Einstein), Posso Mandar Áudio?
(Dani Calabresa), O Veneno Mora ao Lado e Noia Minha.

## Palavras com pônei

Para anonimizar, a Déia troca nomes de empresas, cidades, lojas e marcas por invenções com "pônei". O script guarda, por
episódio, todas as formas distintas (minúsculas, sem acento) ditas **pela Déia** (abertura + relato; a fala dos
ouvintes fica de fora):

- **Palavras compostas:** ponebras, poneilopolis, poneilandia, poneidonals, poneiking, ponelog, ponex, poneimar,
  ponebravo, poneibibis, michepone (Michelin), iponem (iPhone), poneigran/ponegrao (Instagram), ponebuque/poneibook
  (Facebook), leponet/lepone/leponei (restaurante), poneitura, poneicario, poneivao…
- **Expressões de 2–3 palavras** (pônei + palavra com maiúscula, ou "X do Pônei"): ponei casa / ponei vida (Minha Casa
  Minha Vida, 7 episódios), ponei de açúcar (Pão de Açúcar), ponei paper, ponei lever (Unilever), ponei food,
  ponei econômica (Caixa Econômica), ponei bmw, ponei da serra, termas do ponei, estância do ponei…
- **Ficam de fora:** palavras reais (componente, japonesa, imponente, expoente…) e **códigos de cupom** de anúncio
  (Ponei50, PONEIBENE15, Guapone, Ponegator), que vão para a coluna de auditoria `cupons_ponei_anuncio`.

Resultado: **93 formas distintas em 75 episódios** (121 pares palavra–episódio), sendo 112 pares em Picolé, 4 em Luz
Acesa e 1 em cada um de Amor nas Redes, Especial de Férias, Marreta, Detesto e um aviso. As mais repetidas são ponei
casa e ponei vida (7 episódios cada), poneiojo (6), ponei de açúcar e poneilópolis (3 cada).

Limitação: o Whisper grafa a mesma invenção de jeitos diferentes (poneigran / ponegrao / ponei-gra). Para contar
"invenções distintas", seria preciso juntar essas variantes à mão. A lista mostra **o que foi transcrito**.

## B) Esquema JSON

Em `atributos/esquema_aprovados.json` (JSON Schema 2020-12). Cada propriedade traz `"x-nivel": 100` ou `"x-nivel": 90`.
Todos os categóricos e booleanos de conteúdo aceitam `nao_identificado`.

## C) Atributos descartados

| Atributo | Resultado | Por que saiu | Viável com… |
|---|---|---|---|
| Comentários de ouvintes (`tem_comentarios_ouvintes`, `qtd_comentarios_ouvintes`, `ouvintes_ufs`) | **retirado a pedido** | não interessa para a análise. A contagem também ficou em 81% e quase não varia (todos os 32 conferidos tinham 2 áudios). A segmentação continua no código só para tirar a fala dos ouvintes de zona cinza, temas e pônei. | n/a |
| Gênero por concordância em 1ª pessoa ("fiquei nervosa") | contaminado | quem fala em 1ª pessoa costuma ser a Déia ("quando eu li essa história, fiquei pensando") ou uma citação da protagonista | classificador para separar narração e citação |
| `qtd_papeis` / lista de papéis (sogra, marido, chefe…) | ~75–80% por menção | "dia dos **namorados**", "bairro **vizinho**", "**gerente** da conta", hipotéticos, comentários da Déia ("minha mãe") | spaCy (dependências) + classificador; ou LLM |
| Parentes por afinidade (sogra/sogro/cunhada/cunhado) | 29/32 ≈ 91% (IC95 inf. 76%) | **limítrofe**: há menções genéricas ("ia levar a sogra"); n pequeno | provavelmente aprovável com mais 30 conferências |
| `tema_trabalho` | ~50% | "trabalhar" é ubíquo e muitas vezes incidental | TF-IDF + regressão logística com ~150 rótulos |
| `tema_violencia` | ~60% | "câncer **agressivo**", "**bateu** palma", "tapa-olho" | spaCy ou classificador |
| `tema_policia_justica` | 5/6 | "**processo** seletivo"; `processo` já foi restringido, mas falta revalidar | provavelmente aprovável |
| `tema_religiao` | ~60% | casamento na igreja e "meu Deus" não fazem a história ser sobre religião | classificador treinado |
| `tema_sexo` | 12/14 = 86% | "pelada no banho"; homófono do Whisper "transar o cabelo" (= trançar) | classificador |
| Narrador (3ª vs. 1ª pessoa) | quase constante | Picolé é praticamente sempre narrado pela Déia em 3ª pessoa | n/a |
| `qtd_valores_reais`, idade citada | não validado | difícil saber de quem é o valor ou a idade | spaCy + regras de vizinhança |
| Vilão e vínculo com a protagonista; desfecho; posição da Déia | não tentado com regex | exige entender a narrativa | **só com LLM** (ou anotação manual + classificador para posição) |

## D) Estatísticas iniciais

### Por quadro (todos os 216 episódios)

| Quadro | Eps | Libras | Protag. fem. | masc. | misto | não id. | Com anúncio | Zona cinza* | Gatilho* | Pônei* |
|---|---|---|---|---|---|---|---|---|---|---|
| Picolé de Limão | 165 | 6 | 148 | 13 | 2 | 2 | 161 | 11 | 7 | 64 |
| Luz Acesa | 16 | 0 | 10 | 3 | 1 | 2 | 0 | 0 | 1 | 5 |
| Alarme | 11 | 2 | 11 | 0 | 0 | 0 | 10 | 0 | 7 | 0 |
| Especial de Férias | 10 | 0 | 6 | 1 | 1 | 2 | 0 | 1 | 0 | 1 |
| Amor nas Redes | 3 | 0 | 3 | 0 | 0 | 0 | 3 | 0 | 0 | 1 |
| Correntes | 3 | 0 | 0 | 1 | 0 | 2 | 0 | 0 | 0 | 1 |
| Especial de Natal | 2 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 0 | 0 |
| Mico Meu / Marreta / Detesto | 1 cada | 0 | 2 | 1 | 0 | 0 | 0 | 1 | 0 | 2 |
| Outros (avisos) | 3 | 0 | 0 | 0 | 0 | 3 | 0 | 0 | 0 | 1 |
| **Total** | **216** | **8** | **180 (83%)** | **19 (9%)** | **4** | **13** | **174 (81%)** | **13** | **15** | **75** |

\* nível 90. As demais colunas são nível 100.

- **Versões em Libras: 8** (6 Picolé: TIMIDEZ, EDUCADO, COLCHÃO, INDEFESAS, CHÁ REVELAÇÃO, NOIVO; e 2 Alarme: ACNE,
  DEPRESSÃO). Nenhuma tem a versão "normal" do mesmo episódio na base, então **não são duplicatas aqui**. 4 delas
  têm anúncio (Salve e divulgações de podcast); as outras 4 só fazem propaganda da assinatura do próprio podcast.
- **Gênero, só nos episódios que a regra decide (203):** 89% feminino, 9% masculino, 2% misto.
- **Luz Acesa e os Especiais de Férias/Natal não têm anúncio nenhum.** O Alarme tem patrocínio de saúde e
  institucional (Sanofi, UNFPA, Umani, Einstein, AstraZeneca, GSK, Salve).

### Anunciantes (nível 100)

| Patrocinador principal | Episódios | Setor |
|---|---|---|
| Petlove | 31 | pets |
| Airbnb | 29 | turismo |
| Hidrabene | 23 | cosméticos |
| EBAC | 12 | educação |
| Contabilizei | 11 | finanças |
| Liv Up | 11 | alimentação |
| Emma, La Guapa, Banco do Brasil | 6 cada | casa, alimentação, finanças |
| Mercado Livre, Apse | 4 cada | varejo, cosméticos |
| Sanofi, UNFPA, Umani, Clearblue, HostGator, Audible, podcast Posso Mandar Áudio | 2 cada | saúde, institucional, tecnologia, livros/áudio, podcast |
| Outros 16 (Dove, Avon, TAG, Skeelo, Esquilo, Coral, Lorenzetti, Amazon, Marisa, GSK, AstraZeneca, Salve, Rádio Novelo…) | 1 cada | vários |
| Nenhum | 40 | — |
| Não identificado | 2 | (aviso do prêmio APCA e Histórias da Firma, ambos com menos de 300 palavras) |

Setor do patrocinador principal, nos 174 com anúncio: pets 31, cosméticos 30, turismo 29, finanças 17, alimentação 17,
educação 12, casa 8, saúde 7, varejo 6, divulgação de podcast 6, livros/áudio 5, institucional 4, tecnologia 2.

### Temas (nível 90), base inteira / só Picolé

casamento 117 / 105 · dinheiro 96 / 90 · saúde 60 / 44 · gravidez e filhos 56 / 49 · traição 17 / 15 · golpe 7 / 7

## Bugs corrigidos durante a validação

1. `\b` gravado como o caractere backspace (`\x08`) em um patch via shell, que quebrava as saudações de ouvinte.
2. `tem_anuncio` disparava com "comigo" dentro da narrativa: 16 falsos positivos em 18 casos.
3. "Quem tá aqui comigo hoje? **Novamente!** É a Hydra Bene" não era capturado, e "hidrabeni"/"livampi" não estavam no dicionário.
4. `\bvaleu,?\s+[A-Z]` com `re.I` aceitava qualquer palavra depois de "valeu".
5. "para" (preposição) virava Pará; "porto" fazia Porto Alegre virar exterior.
6. "bebe" (verbo) contava como gravidez; "pônei" contava como trabalho.
7. Fala de ouvinte ("comigo") e "podcast" genérico ("ouvintes do podcast Não Inviabilize", dentro do anúncio da Contabilizei) viravam marca; agora só valem podcasts com nome.
8. A divulgação do podcast da Dani Calabresa (INDEFESAS) ficava sem patrocinador, porque o nome vinha a mais de 250 caracteres da pista.
9. "Meu kit pônei cara lavada" (anúncio da Hidrabene) contava como anonimização.
