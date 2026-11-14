# utils/historico_pdf_engine.py
"""
Motor de detecção e substituição de campos pessoais em PDFs de histórico escolar.

Não reconstrói o PDF: localiza os valores do aluno-modelo pelo FORMATO (CPF, datas,
matrícula) e por RÓTULOS explícitos já impressos no documento ("Colação de Grau:",
"Código de Autenticidade:"), e substitui in-place (redação + reinserção de texto na
mesma posição/fonte), preservando grade curricular, carga horária, notas e nome da
instituição.
"""

from __future__ import annotations

import re
import unicodedata

import fitz  # PyMuPDF

CPF_RE = re.compile(r"^\d{3}\.\d{3}\.\d{3}-\d{2}$")
DATE_RE = re.compile(r"^\d{2}/\d{2}/\d{4}$")
MATRICULA_RE = re.compile(r"^\d{12}$")
# variação "quebrada"/antiga de matrícula (ex.: 2005.01.07842-6, 2020.01.386132-1)
# — o total de dígitos varia um pouco entre instituições (o "sequencial" no meio
# pode ter 5 ou 6 dígitos, por exemplo), por isso aceita uma faixa em vez de um
# número fixo — exigir exatamente 12 fazia matrícula de outros formatos (13
# dígitos) passar batido, sem ser substituída
MATRICULA_VARIANTE_RE = re.compile(r"^\d[\d.\-]{9,15}\d$")
RG_RE = re.compile(r"^\d[\d.]{4,12}-?\d?$")  # numérico, com ou sem pontuação/dígito verificador
# órgão expedidor: sigla + "/" + UF. A sigla varia bastante de tamanho entre
# estados (SSP, IFP, PC, CGPI, DETRAN, DETRAM...) — não trava num teto curto tipo
# 5 letras, senão sigla mais longa (ex.: "DETRAM") nunca bate e trava RG/UF junto
# (os 3 campos dessa linha são detectados só quando o órgão é encontrado)
ORGAO_EXP_RE = re.compile(r"^[A-Z]{2,10}/[A-Z]{2}$")


def _digitos(s: str) -> str:
    return "".join(ch for ch in s if ch.isdigit())

SIGNATURE_LINE_RE = re.compile(
    r"^(?P<cidade>.+?)\s*-\s*(?P<uf>[A-Z]{2}),\s*\d{1,2}\s+de\s+[A-Za-zçÇ]+\s+de\s+\d{4}$"
)

# Rótulos possíveis do bloco Reconhecimento/Renovação/Criação/Credenciamento do MEC
RECONHECIMENTO_KEYWORDS = ("Reconhecimento", "Renovação", "Autorização", "Criação",
                           "Credenciamento", "Recredenciamento")
RECONHECIMENTO_INICIO_RE = re.compile(
    r"^(" + "|".join(RECONHECIMENTO_KEYWORDS) + r")\b", re.IGNORECASE
)

# Variantes de particípio/adjetivo que aparecem no CONTEÚDO de alguns modelos em vez
# do substantivo (ex.: "Autorizado pela Portaria..." em vez de "Autorização pela
# Portaria..." — concorda com "[Curso] autorizado"). O RÓTULO impresso continua
# sempre no substantivo ("Autorização:"), só o conteúdo abaixo varia — por isso
# essa lista é usada SÓ pra ancorar a detecção do bloco pelo conteúdo real, nunca
# pra bater com o rótulo em si.
RECONHECIMENTO_VARIANTES_CONTEUDO = ("Autorizado", "Autorizada", "Reconhecido", "Reconhecida",
                                     "Renovado", "Renovada", "Criado", "Criada",
                                     "Credenciado", "Credenciada")
RECONHECIMENTO_CONTEUDO_RE = re.compile(
    r"^(" + "|".join(RECONHECIMENTO_KEYWORDS + RECONHECIMENTO_VARIANTES_CONTEUDO) + r")\b",
    re.IGNORECASE,
)

Y_TOL = 3.0  # tolerância vertical (pt) pra considerar duas palavras na mesma linha


def _slugify(s: str) -> str:
    s = (s or "").strip().lower()
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return s


def _group_words_by_line(page, y_tol: float = Y_TOL):
    """
    Agrupa as palavras de uma página em "linhas visuais" (mesma faixa de Y),
    já que a ordem de extração do PyMuPDF nem sempre segue a ordem de leitura
    em PDFs gerados por motor de relatório (colunas desenhadas fora de ordem).
    """
    words = page.get_text("words")  # (x0, y0, x1, y1, text, block, line, word_no)
    words = sorted(words, key=lambda w: (round(w[1] / y_tol) * y_tol, w[0]))

    lines = []
    current = []
    current_y = None
    for w in words:
        y0 = w[1]
        if current_y is None or abs(y0 - current_y) <= y_tol:
            current.append(w)
            current_y = y0 if current_y is None else current_y
        else:
            lines.append(sorted(current, key=lambda w: w[0]))
            current = [w]
            current_y = y0
    if current:
        lines.append(sorted(current, key=lambda w: w[0]))
    return lines


def _bordas_no_intervalo(page, x0, y0, x1, y1, margem: float = 3.0):
    """
    Acha linhas retas da grade (bordas de coluna/linha finas, tipo "s") que cruzam
    o retângulo [x0,y0,x1,y1] — tanto verticais (divisória entre colunas) quanto
    horizontais (divisória entre linhas/células). Usado quando um retângulo de
    redação/pintura precisa cobrir uma área que esbarra numa dessas bordas (ex.:
    bloco de Reconhecimento + coluna de D.O.U. na mesma linha visual, ou um rótulo
    "estimado" cuja caixa de pintura cai perto do limite de uma célula) e acabaria
    apagando visualmente um pedaço da borda. Essas bordas são redesenhadas por cima
    depois, restaurando a grade sem desfazer a substituição do texto.
    """
    encontradas = []
    for d in page.get_drawings():
        if d.get("type") != "s":
            continue
        r = d["rect"]
        vertical = abs(r.x1 - r.x0) <= 0.5
        horizontal = abs(r.y1 - r.y0) <= 0.5
        if not (vertical or horizontal):
            continue  # retângulo/forma grande (ex.: moldura externa), não é linha fina
        color = d.get("color") or (0.5, 0.5, 0.5)
        width = d.get("width") or 1.0
        if vertical:
            if not (x0 - margem <= r.x0 <= x1 + margem):
                continue
            if r.y1 < y0 or r.y0 > y1:
                continue
            p1 = (r.x0, max(r.y0, y0))
            p2 = (r.x0, min(r.y1, y1))
        else:
            if not (y0 - margem <= r.y0 <= y1 + margem):
                continue
            if r.x1 < x0 or r.x0 > x1:
                continue
            p1 = (max(r.x0, x0), r.y0)
            p2 = (min(r.x1, x1), r.y0)
        encontradas.append({"p1": p1, "p2": p2, "color": color, "width": width})
    return encontradas


def _achar_caixa_ao_redor(page, y_ref: float):
    """
    Acha a moldura (caixa retangular) desenhada como 4 linhas retas que envolve
    verticalmente uma posição de referência (y_ref) — usado pra achar a caixa do
    rodapé (nome da instituição + endereço + campus) e poder apagar TUDO que tem
    dentro dela de uma vez, sem deixar resíduo de conteúdo antigo, e depois
    centralizar o texto novo dentro da caixa toda.
    Devolve o fitz.Rect da caixa, ou None se não achar uma moldura ao redor.
    """
    horizontais = []
    verticais = []
    for d in page.get_drawings():
        if d.get("type") != "s":
            continue
        items = d.get("items") or []
        if len(items) != 1 or items[0][0] != "l":
            continue
        p1, p2 = items[0][1], items[0][2]
        if abs(p1.y - p2.y) < 0.5 and abs(p1.x - p2.x) > 300:
            horizontais.append((min(p1.y, p2.y), min(p1.x, p2.x), max(p1.x, p2.x)))
        elif abs(p1.x - p2.x) < 0.5 and abs(p1.y - p2.y) > 10:
            verticais.append((min(p1.x, p2.x), min(p1.y, p2.y), max(p1.y, p2.y)))

    acima = [h for h in horizontais if h[0] <= y_ref]
    abaixo = [h for h in horizontais if h[0] >= y_ref]
    if not acima or not abaixo or not verticais:
        return None

    topo = max(acima, key=lambda h: h[0])
    base = min(abaixo, key=lambda h: h[0])
    x0 = min(topo[1], base[1]); x1 = max(topo[2], base[2])
    y0 = topo[0]; y1 = base[0]

    # confere que existe pelo menos uma linha vertical em cada ponta (senão não é
    # uma caixa fechada, é só um sublinhado ou uma borda de tabela qualquer)
    tem_esquerda = any(abs(v[0] - x0) < 3 and v[1] <= y0 + 2 and v[2] >= y1 - 2 for v in verticais)
    tem_direita = any(abs(v[0] - x1) < 3 and v[1] <= y0 + 2 and v[2] >= y1 - 2 for v in verticais)
    if not (tem_esquerda and tem_direita):
        return None

    return fitz.Rect(x0, y0, x1, y1)


def _redact_and_write(page, rect: fitz.Rect, new_text: str, fontsize: float, align_right: bool = False,
                       extra_textos: list | None = None, pintar_por_cima: bool = False,
                       bordas_verticais: list | None = None, centralizar: bool = False):
    """
    Cobre a área antiga e escreve o novo texto na mesma posição.
    `extra_textos`: pedaços adicionais [(x, y1, fontsize, texto), ...] escritos dentro
    da MESMA cobertura (útil quando duas peças de texto ficam na mesma linha visual,
    ex.: frase + valor de D.O.U. numa coluna à parte — evita uma sobrepor e cortar a
    outra quando o texto novo muda de tamanho).
    `pintar_por_cima`: em vez de REDAÇÃO (que pode remover vetores/bordas vizinhas
    mesmo com margem de segurança), pinta um retângulo branco opaco só visualmente
    por cima do conteúdo antigo — não apaga nada da página, só encobre. Mais seguro
    pra posições ESTIMADAS (sem texto real ali pra mirar o retângulo com precisão),
    onde há risco de tocar bordas de tabela vizinhas.
    `centralizar`: em vez de alinhar à esquerda (ou à direita, com align_right),
    centraliza o texto tanto na horizontal quanto na vertical dentro de `rect` —
    usado quando o retângulo cobre uma caixa inteira (não só a linha do texto
    original) e o texto novo deve ficar bem no meio dela.
    """
    if pintar_por_cima:
        page.draw_rect(rect, color=None, fill=(1, 1, 1), fill_opacity=1)
    else:
        page.add_redact_annot(rect, fill=(1, 1, 1))
        # PIXELS (não NONE): alguns rótulos são arte de fundo (imagem), não texto —
        # sem isso, imagem antiga pode "vazar" por baixo do texto novo. Como o
        # retângulo é sempre bem justo ao campo específico, não risca fotos/QR vizinhos.
        page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_PIXELS, graphics=1)

    # a cobertura branca (redação ou pintura) pode encobrir visualmente uma borda
    # vertical da grade que passava por dentro do retângulo (ex.: divisória entre a
    # coluna de conteúdo e a coluna de D.O.U., quando as duas ficam na mesma linha
    # visual e o retângulo precisa cobrir as duas) — redesenha essas bordas por cima
    # pra grade não ficar "quebrada"
    for b in (bordas_verticais or []):
        page.draw_line(b["p1"], b["p2"], color=b["color"], width=b["width"])

    if new_text:
        x = rect.x0
        baseline_y = rect.y1 - 2.2  # aproxima a linha de base original
        if centralizar:
            text_width = fitz.get_text_length(new_text, fontname="helv", fontsize=fontsize)
            x = rect.x0 + max(0.0, (rect.width - text_width) / 2)
            baseline_y = rect.y0 + rect.height / 2 + fontsize * 0.32
        elif align_right:
            # aproxima a largura do texto novo pra manter alinhamento à direita quando aplicável
            text_width = fitz.get_text_length(new_text, fontname="helv", fontsize=fontsize)
            x = max(rect.x0, rect.x1 - text_width)
        page.insert_text((x, baseline_y), new_text, fontsize=fontsize, fontname="helv", color=(0, 0, 0))

    for x_extra, y1_extra, fs_extra, texto_extra in (extra_textos or []):
        if not texto_extra:
            continue
        page.insert_text((x_extra, y1_extra - 2.2), texto_extra, fontsize=fs_extra, fontname="helv", color=(0, 0, 0))


def _word_fontsize(page, word) -> float:
    """Estima o tamanho de fonte original olhando os spans da região da palavra."""
    x0, y0, x1, y1 = word[0], word[1], word[2], word[3]
    rect = fitz.Rect(x0 - 1, y0 - 1, x1 + 1, y1 + 1)
    d = page.get_text("dict", clip=rect)
    for block in d.get("blocks", []):
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                if span.get("size"):
                    return float(span["size"])
    return max(7.0, (y1 - y0) * 0.8)


def detectar_e_planejar(doc: "fitz.Document", novo: dict) -> dict:
    """
    Varre o documento, localiza os campos pessoais do aluno-molde e monta um
    plano de substituição (lista de {page, rect, novo_texto, fontsize}).

    `novo` é um dict com os dados do ALUNO NOVO:
      nome, cpf, rg, data_nascimento (dd/mm/yyyy), naturalidade, escola_medio,
      matricula, cidade_conclusao, uf_conclusao, data_colacao, data_registro_diploma,
      data_expedicao_diploma, codigo_consulta, sexo, nacionalidade
    """
    plano = []
    avisos = []
    encontrados = {}

    matricula_matches = []  # (page_index, word)
    colacao_ano_modelo = {"valor": None}  # data de colação ORIGINAL do modelo (dd/mm/yyyy)
    ingresso_candidato = {"pno": None, "word": None}  # data de ingresso ORIGINAL do modelo
    carga_horaria_modelo = {"valor": None}  # carga horária ORIGINAL do modelo (ex.: "4060")

    for pno in range(doc.page_count):
        page = doc[pno]
        lines = _group_words_by_line(page)

        for line_idx, line in enumerate(lines):
            texts = [w[4] for w in line]
            joined = " ".join(texts)

            # ---- caixa "(Código) Nome da IES:" / "(Código) Grau:" — o valor fica
            # na linha logo abaixo do rótulo, no formato "(codigo) Texto..." (alguns
            # modelos colam o código junto do texto sem espaço, ex.: "(163)UNIVERSIDADE
            # ESTÁCIO..." — o tokenizador do PyMuPDF junta isso numa palavra só, por
            # isso o regex casa só o PREFIXO "(nnn)", sem exigir fim de palavra) ----
            if "Nome" in joined and "IES" in joined and "ies_codigo_mec" not in encontrados and line_idx + 1 < len(lines):
                valor_line = lines[line_idx + 1]
                if valor_line and re.match(r"^\(\d+\)", valor_line[0][4]):
                    # código + nome trocados juntos, numa única redação (evita uma
                    # sobrepor a outra e cortar o parêntese de fechamento)
                    novo_texto = f"({novo.get('ies_codigo_mec', '')}) {novo.get('instituicao', '')}"
                    x0 = min(w[0] for w in valor_line); y0 = min(w[1] for w in valor_line)
                    x1 = max(w[2] for w in valor_line); y1 = max(w[3] for w in valor_line)
                    fs = _word_fontsize(page, valor_line[0])
                    plano.append({"page": pno, "rect": fitz.Rect(x0, y0, x1, y1),
                                  "texto": novo_texto, "fontsize": fs})
                    encontrados["ies_codigo_mec"] = True
                    encontrados["instituicao"] = True

            if (joined.strip().rstrip(":") == "(Código) Grau" and "codigo_curso_emec" not in encontrados
                    and line_idx + 1 < len(lines)):
                valor_line = lines[line_idx + 1]
                if valor_line and re.match(r"^\(\d+\)", valor_line[0][4]):
                    novo_texto = f"({novo.get('codigo_curso_emec', '')}) {novo.get('curso_grau_texto', '')}"
                    x0 = min(w[0] for w in valor_line); y0 = min(w[1] for w in valor_line)
                    x1 = max(w[2] for w in valor_line); y1 = max(w[3] for w in valor_line)
                    fs = _word_fontsize(page, valor_line[0])
                    plano.append({"page": pno, "rect": fitz.Rect(x0, y0, x1, y1),
                                  "texto": novo_texto, "fontsize": fs})
                    encontrados["codigo_curso_emec"] = True
                    encontrados["curso_grau_texto"] = True

            # ---- rodapé: nome da instituição é REMOVIDO (apagado, não substituído) —
            # o espaço que sobra vira parte da caixa do endereço, que passa a usar a
            # largura inteira (nome + endereço somados). Antes o nome e o endereço
            # dividiam a mesma largura de caixa e o endereço podia "vazar" pra fora
            # quando o texto era mais longo; sem o nome ali, sobra espaço de sobra.
            # Repete em toda página (rodapé aparece em todas as páginas do PDF).
            #
            # IMPORTANTE: só considera linha no terço de baixo da página (rodapé de
            # verdade). O TÍTULO do topo (logo + nome da instituição da página 1) NUNCA
            # deve ser tocado — é fixo e não muda por aluno/campus. Em alguns modelos
            # o título do topo também contém a palavra "UNIVERSIDADE" sem "UNESA"/
            # "HISTÓRICO" na mesma linha visual, o que sem essa checagem de posição
            # fazia esse bloco confundir o título do topo com o rodapé e sobrescrevê-lo.
            if ("UNIVERSIDADE" in joined.upper() and "UNESA" not in joined.upper()
                    and "HISTÓRICO" not in joined.upper()
                    and min(w[1] for w in line) > page.rect.height * 0.85):
                x0_nome = min(w[0] for w in line); y0_nome = min(w[1] for w in line)
                x1_nome = max(w[2] for w in line); y1_nome = max(w[3] for w in line)
                fs = _word_fontsize(page, line[0])
                encontrados["instituicao_rodape"] = True
                texto_endereco = novo.get("endereco_universidade", "")

                # tenta achar a moldura (caixa retangular) que envolve o bloco todo
                # (nome + endereço + linha de campus/site) pra apagar TUDO de uma vez —
                # inclusive resíduo de conteúdo antigo que nunca era tocado antes (ex.:
                # "CAMPUS X - Site: ..." de um campus errado) — e escrever só o
                # endereço novo, centralizado na caixa toda.
                caixa = _achar_caixa_ao_redor(page, (y0_nome + y1_nome) / 2)

                if caixa is not None:
                    margem = 2.0
                    interior = fitz.Rect(caixa.x0 + margem, caixa.y0 + margem,
                                          caixa.x1 - margem, caixa.y1 - margem)
                    plano.append({"page": pno, "rect": interior, "texto": "",
                                  "fontsize": fs, "pintar_por_cima": True})

                    fse = fs
                    largura_disponivel = interior.width
                    largura_necessaria = fitz.get_text_length(texto_endereco, fontname="helv", fontsize=fse)
                    if largura_necessaria > largura_disponivel > 0:
                        fse = max(5.0, fse * (largura_disponivel / largura_necessaria))

                    plano.append({"page": pno, "rect": interior, "texto": texto_endereco,
                                  "fontsize": fse, "centralizar": True})
                    encontrados["endereco_universidade"] = True
                else:
                    # fallback (moldura não é 4 linhas retas simples nesse modelo):
                    # mantém o comportamento anterior — apaga só o nome e alarga a
                    # caixa do endereço com o espaço que sobrou.
                    plano.append({"page": pno, "rect": fitz.Rect(x0_nome, y0_nome, x1_nome, y1_nome),
                                  "texto": "", "fontsize": fs, "pintar_por_cima": True})

                    # o endereço pode vir na linha logo antes OU logo depois do nome
                    # (a ordem varia entre modelos, por isso confere os dois lados).
                    candidatos_idx = [i for i in (line_idx - 1, line_idx + 1) if 0 <= i < len(lines)]
                    for idx_vizinho in candidatos_idx:
                        endereco_line = lines[idx_vizinho]
                        endereco_texto = " ".join(w[4] for w in endereco_line)
                        if re.search(r"\d", endereco_texto) and "estacio.br" not in endereco_texto.lower():
                            x0e = min(w[0] for w in endereco_line); y0e = min(w[1] for w in endereco_line)
                            x1e = max(w[2] for w in endereco_line); y1e = max(w[3] for w in endereco_line)
                            fse = _word_fontsize(page, endereco_line[0])

                            x0_total = min(x0_nome, x0e); x1_total = max(x1_nome, x1e)
                            largura_disponivel = x1_total - x0_total
                            largura_necessaria = fitz.get_text_length(texto_endereco, fontname="helv", fontsize=fse)
                            if largura_necessaria > largura_disponivel > 0:
                                fse = max(5.0, fse * (largura_disponivel / largura_necessaria))

                            plano.append({"page": pno, "rect": fitz.Rect(x0_total, y0e, x1_total, y1e),
                                          "texto": texto_endereco, "fontsize": fse})
                            encontrados["endereco_universidade"] = True
                            break

            # ---- data de ingresso: linha isolada com só uma data, no bloco de
            # cabeçalho (rótulo "Período/Ano de Ingresso:" costuma ser arte fixa,
            # não texto extraível — por isso identifica pela posição isolada) ----
            if (pno == 0 and len(line) == 1 and DATE_RE.match(line[0][4])
                    and line[0][1] < 300 and ingresso_candidato["word"] is None):
                ingresso_candidato["pno"] = pno
                ingresso_candidato["word"] = line[0]

            # ---- linha com CPF (+ naturalidade + data de nascimento) ----
            for w in line:
                if CPF_RE.match(w[4]) and "cpf" not in encontrados:
                    fontsize = _word_fontsize(page, w)
                    rect = fitz.Rect(w[0], w[1], w[2], w[3])
                    plano.append({"page": pno, "rect": rect, "texto": novo.get("cpf", ""), "fontsize": fontsize})
                    encontrados["cpf"] = True

                    # data de nascimento: outra palavra na MESMA linha, formato de data
                    for w2 in line:
                        if w2 is w:
                            continue
                        if DATE_RE.match(w2[4]) and "data_nascimento" not in encontrados:
                            fs2 = _word_fontsize(page, w2)
                            r2 = fitz.Rect(w2[0], w2[1], w2[2], w2[3])
                            plano.append({"page": pno, "rect": r2, "texto": novo.get("data_nascimento", ""), "fontsize": fs2})
                            encontrados["data_nascimento"] = True

                    # naturalidade: palavras restantes da linha, que não são CPF nem data
                    resto = [w2 for w2 in line if w2 is not w and not DATE_RE.match(w2[4])]
                    if resto and "naturalidade" not in encontrados:
                        x0 = min(w2[0] for w2 in resto)
                        y0 = min(w2[1] for w2 in resto)
                        x1 = max(w2[2] for w2 in resto)
                        y1 = max(w2[3] for w2 in resto)
                        fs = _word_fontsize(page, resto[0])
                        plano.append({
                            "page": pno, "rect": fitz.Rect(x0, y0, x1, y1),
                            "texto": novo.get("naturalidade", ""), "fontsize": fs,
                        })
                        encontrados["naturalidade"] = True

            # ---- linha da RG + órgão expedidor + UF expedidor (fica logo abaixo da linha do CPF) ----
            if "rg" not in encontrados and "cpf" in encontrados:
                orgao_words = [w for w in line if ORGAO_EXP_RE.match(w[4])]
                if orgao_words:
                    rg_words = [w for w in line if RG_RE.match(w[4]) and not ORGAO_EXP_RE.match(w[4])]
                    if rg_words:
                        w = rg_words[0]
                        fontsize = _word_fontsize(page, w)
                        rect = fitz.Rect(w[0], w[1], w[2], w[3])
                        plano.append({"page": pno, "rect": rect, "texto": novo.get("rg", ""), "fontsize": fontsize})
                        encontrados["rg"] = True

                    # órgão expedidor: o próprio token "SSP/XX"
                    w_org = orgao_words[0]
                    fontsize = _word_fontsize(page, w_org)
                    rect = fitz.Rect(w_org[0], w_org[1], w_org[2], w_org[3])
                    plano.append({"page": pno, "rect": rect, "texto": novo.get("orgao_expedidor", ""), "fontsize": fontsize})
                    encontrados["orgao_expedidor"] = True

                    # UF expedidor: token de 2 letras maiúsculas isolado, depois do órgão
                    uf_words = [w for w in line if w[0] > w_org[2] and re.match(r"^[A-Z]{2}$", w[4])]
                    if uf_words:
                        w_uf = uf_words[0]
                        fontsize = _word_fontsize(page, w_uf)
                        rect = fitz.Rect(w_uf[0], w_uf[1], w_uf[2], w_uf[3])
                        plano.append({"page": pno, "rect": rect, "texto": novo.get("uf_expedidor", ""), "fontsize": fontsize})
                        encontrados["uf_expedidor"] = True

            # ---- linha da escola de ensino médio + UF + ano de conclusão ----
            # (sem rótulo extraível — identifica pelo padrão: ... <UF de 2 letras> <ano 19xx/20xx>)
            if pno == 0 and "escola_medio" not in encontrados and len(line) >= 2:
                ultimo = line[-1]
                penultimo = line[-2]
                if (re.match(r"^(19|20)\d{2}$", ultimo[4]) and re.match(r"^[A-Z]{2}$", penultimo[4])
                        and not CPF_RE.match(line[0][4]) and not any(ch.isdigit() for ch in line[0][4])):
                    nome_words = line[:-2]
                    x0 = min(w[0] for w in nome_words); y0 = min(w[1] for w in nome_words)
                    x1 = max(w[2] for w in nome_words); y1 = max(w[3] for w in nome_words)
                    fs = _word_fontsize(page, nome_words[0])
                    plano.append({"page": pno, "rect": fitz.Rect(x0, y0, x1, y1),
                                  "texto": novo.get("escola_medio", ""), "fontsize": fs})
                    encontrados["escola_medio"] = True

                    fs_uf = _word_fontsize(page, penultimo)
                    rect_uf = fitz.Rect(penultimo[0], penultimo[1], penultimo[2], penultimo[3])
                    plano.append({"page": pno, "rect": rect_uf,
                                  "texto": novo.get("uf_escola_medio", ""), "fontsize": fs_uf})
                    encontrados["uf_escola_medio"] = True

                    fs_ano = _word_fontsize(page, ultimo)
                    rect_ano = fitz.Rect(ultimo[0], ultimo[1], ultimo[2], ultimo[3])
                    plano.append({"page": pno, "rect": rect_ano,
                                  "texto": novo.get("ano_conclusao_medio", ""), "fontsize": fs_ano})
                    encontrados["ano_conclusao_medio"] = True

            # ---- Carga horária mínima: (rótulo extraível; usa como âncora pra
            # capturar o valor antigo e trocar as outras ocorrências na página 1) ----
            if "Carga" in joined and "horária" in joined and "mínima" in joined:
                hits = page.search_for("Carga horária mínima:")
                for hit in hits:
                    candidatos = [w for w in line if w[0] > hit.x1 and re.match(r"^\d{3,6}$", w[4])]
                    if candidatos:
                        w = min(candidatos, key=lambda w: w[0])
                        carga_horaria_modelo["valor"] = w[4]
                        fontsize = _word_fontsize(page, w)
                        rect = fitz.Rect(w[0], w[1], w[2], w[3])
                        plano.append({"page": pno, "rect": rect, "texto": novo.get("carga_horaria", ""), "fontsize": fontsize})
                        encontrados["carga_horaria"] = True

            # ---- matrícula: token numérico de 12 dígitos, em qualquer linha ----
            # (exclui a linha do Código de Autenticidade, que também tem 12 dígitos —
            # comparação sem diferenciar maiúsc./minúsc., já que alguns modelos
            # imprimem o rótulo todo em minúsculas: "código de autenticidade:")
            # Aceita também variações "quebradas" (ex.: 2005.01.07842-6, 2020.01.386132-1)
            # — o total de dígitos varia por instituição (11 a 14, faixa que cobre os
            # formatos já vistos), então não trava num número fixo. Exclui explicitamente
            # o formato de CPF (sempre 3.3.3-2) pra não confundir os dois quando a faixa
            # de dígitos aceitos se sobrepõe (CPF tem 11 dígitos).
            joined_lower = joined.lower()
            if "autenticidade" not in joined_lower and "código" not in joined_lower:
                for w in line:
                    if MATRICULA_RE.match(w[4]) or (
                        MATRICULA_VARIANTE_RE.match(w[4]) and not CPF_RE.match(w[4])
                        and 11 <= len(_digitos(w[4])) <= 14
                    ):
                        matricula_matches.append((pno, w))

            # ---- rótulos explícitos: Colação / Expedição / Registro ----
            if "Colação" in joined and "Grau" in joined:
                for label, key in [
                    ("Colação de Grau:", "data_colacao"),
                    ("Expedição de Diploma:", "data_expedicao_diploma"),
                    ("Registro de Diploma:", "data_registro_diploma"),
                ]:
                    hits = page.search_for(label)
                    for hit in hits:
                        # valor = próxima data à direita do rótulo, na mesma linha (y aprox.)
                        candidatos = [w for w in line if w[0] > hit.x1 and DATE_RE.match(w[4])]
                        if candidatos:
                            w = min(candidatos, key=lambda w: w[0])
                            if key == "data_colacao":
                                colacao_ano_modelo["valor"] = w[4]
                            fontsize = _word_fontsize(page, w)
                            rect = fitz.Rect(w[0], w[1], w[2], w[3])
                            plano.append({"page": pno, "rect": rect, "texto": novo.get(key, ""), "fontsize": fontsize})
                            encontrados[key] = True

            # ---- Código de Autenticidade ----
            # busca case-insensitive e direto nas palavras da própria linha (não usa
            # page.search_for, que é case-sensitive) — alguns modelos imprimem o rótulo
            # todo em minúsculo ("código de autenticidade:"), o que antes fazia esse
            # bloco nunca disparar e o código de consulta nunca ser substituído
            if "autenticidade" in joined.lower() and "codigo_consulta" not in encontrados:
                idx_rotulo = next((i for i, w in enumerate(line) if "autenticidade" in w[4].lower()), None)
                if idx_rotulo is not None:
                    x1_rotulo = line[idx_rotulo][2]
                    candidatos = [w for w in line if w[0] > x1_rotulo]
                    # exige que sobre pelo menos um dígito depois do rótulo — algumas
                    # frases de aviso no modelo também citam "autenticidade" no meio de
                    # uma frase comum (sem nenhum código depois), e sem essa checagem
                    # o bloco confundia essa frase com a linha real do código
                    if candidatos and any(re.search(r"\d", w[4]) for w in candidatos):
                        x0 = min(w[0] for w in candidatos)
                        y0 = min(w[1] for w in candidatos)
                        x1 = max(w[2] for w in candidatos)
                        y1 = max(w[3] for w in candidatos)
                        fs = _word_fontsize(page, candidatos[0])
                        plano.append({
                            "page": pno, "rect": fitz.Rect(x0, y0, x1, y1),
                            "texto": novo.get("codigo_consulta", ""), "fontsize": fs,
                        })
                        encontrados["codigo_consulta"] = True

            # ---- linha de assinatura final: "Cidade - UF, DD de mês de YYYY" ----
            m = SIGNATURE_LINE_RE.match(joined.strip())
            if m and "assinatura_local_data" not in encontrados:
                x0 = min(w[0] for w in line)
                y0 = min(w[1] for w in line)
                x1 = max(w[2] for w in line)
                y1 = max(w[3] for w in line)
                fs = _word_fontsize(page, line[0])
                novo_texto = novo.get("assinatura_local_data", "")
                plano.append({"page": pno, "rect": fitz.Rect(x0, y0, x1, y1), "texto": novo_texto, "fontsize": fs})
                encontrados["assinatura_local_data"] = True

    # nome do aluno: primeira linha da página 1 que começa com texto alfabético
    # (às vezes vem com a matrícula "grudada" no final da mesma linha — ignora esse trecho)
    nome_antigo = None
    page0 = doc[0]
    for line in _group_words_by_line(page0):
        joined_upper = " ".join(w[4] for w in line).upper()
        if "UNIVERSIDADE" in joined_upper or "HISTÓRICO" in joined_upper or "ESCOLAR" in joined_upper:
            continue

        nome_words = []
        for w in line:
            token = w[4]
            if any(ch.isdigit() for ch in token):
                break  # matrícula/código grudado no fim da linha
            nome_words.append(w)

        joined = " ".join(w[4] for w in nome_words).strip()
        # nome de pessoa sempre tem nome + sobrenome (2+ palavras) — isso evita
        # falso positivo com rótulos de 1 palavra só (ex.: "Folha:" antes de "1/3")
        if len(joined) < 5 or len(nome_words) < 2:
            continue

        nome_antigo = joined
        x0 = min(w[0] for w in nome_words); y0 = min(w[1] for w in nome_words)
        x1 = max(w[2] for w in nome_words); y1 = max(w[3] for w in nome_words)
        fs = _word_fontsize(page0, nome_words[0])
        plano.append({"page": 0, "rect": fitz.Rect(x0, y0, x1, y1), "texto": novo.get("nome", ""), "fontsize": fs})
        encontrados["nome"] = True
        break

    # o nome costuma se repetir em cabeçalhos das páginas seguintes — troca todas as ocorrências
    if nome_antigo:
        for pno in range(1, doc.page_count):
            page = doc[pno]
            for hit in page.search_for(nome_antigo):
                fs = _word_fontsize(page, (hit.x0, hit.y0, hit.x1, hit.y1, nome_antigo))
                plano.append({"page": pno, "rect": hit, "texto": novo.get("nome", ""), "fontsize": fs})

        # trava de segurança: confere se existe outro nome de aluno "grudado" no documento
        # (ex.: PDF montado colando páginas de outro histórico por engano).
        # Só considera "candidato a nome" a linha seguida de algo parecido com
        # matrícula/código (padrão real observado: HISTÓRICO ESCOLAR / NOME / MATRÍCULA)
        # -- isso evita falso positivo com títulos de curso/instituição.
        def _parece_codigo(s: str) -> bool:
            s = s.strip()
            return bool(s) and sum(ch.isdigit() for ch in s) >= max(4, len(s) // 2)

        paginas_suspeitas = set()
        for pno in range(doc.page_count):
            page = doc[pno]
            txt_lines = page.get_text("text").splitlines()
            for i, l in enumerate(txt_lines):
                if l.strip().upper() != "HISTÓRICO ESCOLAR" or i + 2 >= len(txt_lines):
                    continue
                candidato = txt_lines[i + 1].strip()
                proxima = txt_lines[i + 2].strip()
                if (candidato and not any(ch.isdigit() for ch in candidato)
                        and candidato.upper() != nome_antigo.upper()
                        and len(candidato) > 5
                        and _parece_codigo(proxima)):
                    paginas_suspeitas.add(pno)
                    avisos.append(
                        f"nome divergente encontrado na página {pno + 1}: '{candidato}' "
                        f"(esperado '{nome_antigo}') — possível PDF-modelo com páginas misturadas; NÃO alterado, revise manualmente"
                    )
        # não confia em matrícula encontrada numa página com nome divergente
        matricula_matches = [(pno, w) for pno, w in matricula_matches if pno not in paginas_suspeitas]

    # ---- Reconhecimento/Renovação/Criação/Credenciamento do MEC ----
    # O rótulo impresso (ex.: "Reconhecimento:") às vezes não bate com o conteúdo
    # real (ex.: PDF-modelo com rótulos trocados) e às vezes nem é texto extraível
    # (arte fixa). Por isso ancora pelo CONTEÚDO (linha que começa com um dos
    # rótulos possíveis, tem "pela" e pelo menos 1 data) e não pelo rótulo em si.
    # A 1ª ocorrência (de cima pra baixo) vira o bloco de cima, a 2ª o de baixo.
    linhas_pagina0 = _group_words_by_line(page0)
    blocos_reconhecimento = []
    for line in linhas_pagina0:
        joined_r = " ".join(w[4] for w in line)
        if RECONHECIMENTO_CONTEUDO_RE.match(joined_r.strip()) and " pela " in f" {joined_r} ":
            if any(DATE_RE.match(w[4]) for w in line):
                blocos_reconhecimento.append(line)
    blocos_reconhecimento.sort(key=lambda ln: ln[0][1])

    def _escrever_bloco_reconhecimento(sufixo, x0, y0, x1, y1, dou_rect=None, pintar_por_cima=False):
        texto_novo = novo.get(f"reconhecimento_{sufixo}_texto", "")
        dou_novo = novo.get(f"reconhecimento_{sufixo}_dou", "")
        if not texto_novo:
            return
        fs = _word_fontsize(page0, (x0, y0, x1, y1, texto_novo))
        extra_textos = []
        limite_direito = x1
        if dou_rect and dou_novo:
            extra_textos.append((dou_rect[0], dou_rect[3], fs, dou_novo))
            limite_direito = dou_rect[0] - 12

        largura_disponivel = limite_direito - x0
        largura_necessaria = fitz.get_text_length(texto_novo, fontname="helv", fontsize=fs)
        if largura_necessaria > largura_disponivel > 0:
            fs = max(5.0, fs * (largura_disponivel / largura_necessaria))

        # o retângulo cobre a coluna de conteúdo + a coluna de D.O.U. na mesma linha
        # visual, então pode cruzar a borda divisória entre as duas — recupera essa(s)
        # borda(s) aqui (com a página ainda intacta) pra redesenhar depois de pintar
        bordas = _bordas_no_intervalo(page0, x0, y0, x1, y1)

        plano.append({"page": 0, "rect": fitz.Rect(x0, y0, x1, y1), "texto": texto_novo, "fontsize": fs,
                      "extra_textos": extra_textos, "pintar_por_cima": pintar_por_cima,
                      "bordas_verticais": bordas})
        encontrados[f"reconhecimento_{sufixo}"] = True

    for idx_bloco, line in enumerate(blocos_reconhecimento[:2]):
        sufixo = "1" if idx_bloco == 0 else "2"
        label_novo = novo.get(f"reconhecimento_{sufixo}_label", "")
        if not novo.get(f"reconhecimento_{sufixo}_texto"):
            continue

        # só separa a última palavra como "valor do D.O.U." se houver 2+ datas na
        # linha (senão a única data é do próprio ato, não uma coluna D.O.U. à parte)
        qtd_datas = sum(1 for w in line if DATE_RE.match(w[4]))
        tem_dou_separado = qtd_datas >= 2 and len(line) > 1 and DATE_RE.match(line[-1][4])
        dou_w = line[-1] if tem_dou_separado else None

        x0 = min(w[0] for w in line); y0 = min(w[1] for w in line)
        x1 = max(w[2] for w in line); y1 = max(w[3] for w in line)
        _escrever_bloco_reconhecimento(sufixo, x0, y0, x1, y1, dou_w)

        # rótulo (ex.: "Reconhecimento:") — procura logo acima do conteúdo; se não
        # achar (às vezes é arte fixa), só não mexe no rótulo e segue o jogo
        rotulo_encontrado = False
        if label_novo:
            y_conteudo = line[0][1]
            for linha2 in linhas_pagina0:
                y2 = linha2[0][1]
                if y_conteudo - 25 < y2 < y_conteudo - 2 and len(linha2) == 1:
                    texto_linha2 = linha2[0][4].rstrip(":")
                    if RECONHECIMENTO_INICIO_RE.match(texto_linha2):
                        fs_lb = _word_fontsize(page0, linha2[0])
                        plano.append({"page": 0, "rect": fitz.Rect(*linha2[0][:4]),
                                      "texto": f"{label_novo}:", "fontsize": fs_lb})
                        rotulo_encontrado = True
                        break
            if not rotulo_encontrado:
                avisos.append(f"rótulo do bloco {sufixo} de reconhecimento/renovação não encontrado "
                               f"(arte fixa) — só o conteúdo foi trocado")

    # só 1 bloco impresso no modelo, mas o aluno tem 2 entradas -> NÃO inventa uma
    # posição pro 2º bloco. Antes isso "criava" o 2º bloco adivinhando uma posição
    # (mesmo x do 1º bloco, descendo um deslocamento fixo), mas essa é só uma
    # ESTIMATIVA sem nenhuma âncora real — em modelos com espaçamento de linha
    # diferente do esperado, a estimativa cai em cima de uma linha TOTALMENTE
    # não relacionada (ex.: "Duração Máxima do Curso: / Cursados pelo Aluno:"),
    # e mesmo pintando uma área generosa por cima, ainda corre o risco de apagar
    # ou colidir com conteúdo de outra célula que não tem nada a ver com
    # reconhecimento/criação. Não vale o risco: melhor deixar o campo de fora e
    # avisar pra revisão manual do que arriscar sobrescrever algo errado.
    if len(blocos_reconhecimento) == 1 and novo.get("reconhecimento_2_texto"):
        avisos.append("modelo só tem 1 bloco de reconhecimento/renovação/criação impresso, mas "
                       "o aluno tem 2 registros — 2º registro NÃO foi inserido (evita adivinhar "
                       "posição e sobrescrever outra linha por engano); adicione o 2º bloco "
                       "manualmente no PDF gerado ou ajuste o modelo")

    # matrícula: só substitui se todas as ocorrências encontradas forem o MESMO valor
    # (evita confundir com outro código numérico coincidente)
    valores_matricula = {w[4] for _, w in matricula_matches}
    if len(valores_matricula) == 1 and matricula_matches:
        for pno, w in matricula_matches:
            page = doc[pno]
            fontsize = _word_fontsize(page, w)
            rect = fitz.Rect(w[0], w[1], w[2], w[3])
            plano.append({"page": pno, "rect": rect, "texto": novo.get("matricula", ""), "fontsize": fontsize})
        encontrados["matricula"] = True
    elif len(valores_matricula) > 1:
        avisos.append(f"matrícula ambígua: {len(valores_matricula)} valores distintos de 12 dígitos encontrados — campo não alterado")

    # ---- Carga horária: propaga o valor pras outras ocorrências (Plano de Curso /
    # Carga Horária Plena, na tabela "Situação do Aluno" da página 1) ----
    # Usa como referência o valor capturado no rótulo "Carga horária mínima:" pra
    # achar as demais ocorrências EXATAMENTE iguais no documento, sem tocar nas
    # horas de cada disciplina (números bem menores, na tabela de notas).
    if carga_horaria_modelo["valor"] and novo.get("carga_horaria"):
        valor_antigo = carga_horaria_modelo["valor"]
        qtd_ch = 0
        for pno in range(doc.page_count):
            page = doc[pno]
            if page.search_for("Carga horária mínima:"):
                continue  # essa ocorrência já foi tratada acima
            for w in page.get_text("words"):
                if w[4] == valor_antigo:
                    fontsize = _word_fontsize(page, w)
                    rect = fitz.Rect(w[0], w[1], w[2], w[3])
                    plano.append({"page": pno, "rect": rect, "texto": novo["carga_horaria"], "fontsize": fontsize})
                    qtd_ch += 1
        if qtd_ch:
            encontrados["carga_horaria"] = True
    elif "carga_horaria" not in encontrados:
        avisos.append("campo 'carga_horaria' não encontrado no modelo (rótulo 'Carga horária mínima:' ausente) — não foi alterado")

    # ---- Períodos letivos (2021/1, 2021/2, ...): desloca pro ano real do aluno novo ----
    # O ano de início do curso vem do "Período/Ano de Ingresso" (quando a pessoa
    # entrou no curso) — NÃO da matrícula: o formato da matrícula varia entre alunos
    # e o modelo às vezes tem outro código numérico de 12 dígitos (ex.: código de
    # autenticidade) que passa despercebido pelo filtro e é confundido com matrícula,
    # gerando um deslocamento absurdo (anos negativos). O ano de ingresso é um dado
    # isolado e sem ambiguidade, tanto no modelo quanto no aluno novo.
    ano_modelo = None
    if ingresso_candidato["word"] is not None:
        ano_modelo = int(ingresso_candidato["word"][4].split("/")[-1])

    ano_novo = None
    if (novo.get("ano_ingresso") or "").isdigit():
        ano_novo = int(novo["ano_ingresso"])

    # fallback: se não der pra usar o ano de ingresso, usa a Colação de Grau
    if ano_novo is None or ano_modelo is None:
        m_novo = DATE_RE.match((novo.get("data_colacao") or "").strip())
        m_modelo = DATE_RE.match(colacao_ano_modelo["valor"] or "")
        if m_novo and m_modelo:
            ano_novo = int(novo["data_colacao"].split("/")[-1])
            ano_modelo = int(colacao_ano_modelo["valor"].split("/")[-1])

    if ano_novo is not None and ano_modelo is not None:
        shift = ano_novo - ano_modelo

        if shift != 0:
            periodo_re = re.compile(r"^(\d{4})/([12])$")
            qtd = 0
            for pno in range(doc.page_count):
                page = doc[pno]
                for w in page.get_text("words"):
                    m = periodo_re.match(w[4])
                    if not m:
                        continue
                    ano_original, semestre = m.groups()
                    novo_periodo = f"{int(ano_original) + shift}/{semestre}"
                    fontsize = _word_fontsize(page, w)
                    rect = fitz.Rect(w[0], w[1], w[2], w[3])
                    plano.append({"page": pno, "rect": rect, "texto": novo_periodo, "fontsize": fontsize})
                    qtd += 1
            if qtd:
                encontrados["periodos_letivos"] = True

            # data de ingresso segue o mesmo deslocamento (mesma linha do tempo do curso)
            if ingresso_candidato["word"] is not None:
                w = ingresso_candidato["word"]
                dia, mes, ano_ing = w[4].split("/")
                novo_ingresso = f"{dia}/{mes}/{int(ano_ing) + shift}"
                page = doc[ingresso_candidato["pno"]]
                fontsize = _word_fontsize(page, w)
                rect = fitz.Rect(w[0], w[1], w[2], w[3])
                plano.append({"page": ingresso_candidato["pno"], "rect": rect, "texto": novo_ingresso, "fontsize": fontsize})
                encontrados["data_ingresso"] = True
        else:
            encontrados["periodos_letivos"] = True  # já bate, nada a fazer
            encontrados["data_ingresso"] = True
    else:
        avisos.append("não foi possível calcular o deslocamento dos períodos letivos "
                       "(faltou matrícula e Colação de Grau do modelo ou do aluno novo) — períodos não alterados")

    obrigatorios = ["nome", "cpf"]
    faltando = [c for c in obrigatorios if c not in encontrados]

    opcionais = ["rg", "data_nascimento", "naturalidade", "matricula",
                 "data_colacao", "data_expedicao_diploma", "data_registro_diploma",
                 "codigo_consulta", "assinatura_local_data", "periodos_letivos", "data_ingresso",
                 "orgao_expedidor", "uf_expedidor", "escola_medio", "uf_escola_medio", "ano_conclusao_medio",
                 "instituicao", "ies_codigo_mec", "codigo_curso_emec", "curso_grau_texto",
                 "instituicao_rodape", "endereco_universidade"]  # carga_horaria tem aviso próprio, acima
    for c in opcionais:
        if c not in encontrados:
            avisos.append(f"campo '{c}' não encontrado no modelo — não foi alterado")

    return {"plano": plano, "encontrados": encontrados, "faltando_obrigatorios": faltando, "avisos": avisos}


def aplicar_plano(doc: "fitz.Document", plano: list):
    por_pagina = {}
    for item in plano:
        por_pagina.setdefault(item["page"], []).append(item)

    for pno, itens in por_pagina.items():
        page = doc[pno]
        for item in itens:
            _redact_and_write(page, item["rect"], item["texto"], item["fontsize"],
                              extra_textos=item.get("extra_textos"), pintar_por_cima=item.get("pintar_por_cima", False),
                              bordas_verticais=item.get("bordas_verticais"), centralizar=item.get("centralizar", False))


def substituir_qr(doc: "fitz.Document", qr_png_path: str):
    """
    Localiza a imagem quadrada (QR code) na página que contém 'Código de Autenticidade'
    e substitui pela nova imagem, mantendo posição/tamanho.
    """
    for pno in range(doc.page_count):
        page = doc[pno]
        if not page.search_for("Autenticidade"):
            continue
        for img in page.get_images(full=True):
            xref = img[0]
            rects = page.get_image_rects(xref)
            for rect in rects:
                w, h = rect.width, rect.height
                if w > 60 and abs(w - h) < 5:  # imagem quadrada = provável QR
                    page.add_redact_annot(rect, fill=(1, 1, 1))
                    page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE)
                    page.insert_image(rect, filename=qr_png_path)
                    return True
    return False
