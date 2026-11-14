# utils/historico_generator.py
"""
Orquestrador da geração automática de histórico escolar.

Reaproveita o mesmo pipeline já usado por diploma/declaração:
  - dados do aluno vêm de `_fetch_user_bundle` (routes/diplomas.py) + tabela users
  - QR via utils/qr_generator.ensure_qr
  - proteção final via utils/pdf_proteger.proteger_pdf

Diferente de diploma/declaração: NÃO converte para WEBP. Gera só o PDF final,
salvo em public/documentos no padrão {numero_registro}_historico.pdf.
"""

from __future__ import annotations

import os
import re
import shutil
import tempfile
import unicodedata

import fitz  # PyMuPDF

from db import conectar
from utils.pdf_proteger import proteger_pdf
from utils.qr_generator import ensure_qr
from utils.historico_pdf_engine import detectar_e_planejar, aplicar_plano, substituir_qr, _digitos
from routes.diplomas import _fetch_user_bundle, QR_DISK_DIR
from routes.declaracao import formatar_data_extenso, UPLOAD_DIR as DOCUMENTOS_DIR

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
APP_ROOT = os.path.dirname(_THIS_DIR)

# Pasta onde ficam os PDF-modelo, um por curso. O nome do arquivo (sem extensão)
# é comparado com o "curso_superior" do aluno — não precisa de cadastro em lugar
# nenhum, é só colocar o PDF aqui com o nome do curso.
# Ex.: modelo/historicos/Engenharia de Produção.pdf
#
# Senha de abertura (se o PDF tiver): crie um arquivo de texto com o MESMO nome
# e extensão ".senha.txt" na mesma pasta, contendo só a senha.
# Ex.: modelo/historicos/Engenharia de Produção.senha.txt
MODELOS_DIR = os.path.join(APP_ROOT, "modelo", "historicos")
os.makedirs(MODELOS_DIR, exist_ok=True)


def slugify(s: str) -> str:
    s = (s or "").strip().lower()
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return s


# Convenção oficial de nome de arquivo-modelo: "<prefixo>_<nome-do-curso-sem-
# acento>.pdf" — ex.: curso "Bacharelado - Farmácia" -> arquivo
# "bacharel_farmacia.pdf". O prefixo vem do TIPO do curso (tabela tipos_curso;
# ver app_aluno.py, onde curso_superior é montado como "Tipo - Nome"). Mapeamento
# cobre todos os tipos cadastrados hoje; se surgir um tipo novo, cai no fallback
# (slug do próprio nome do tipo) — não precisa mexer aqui pra cada curso novo,
# só se surgir uma MODALIDADE nova.
TIPO_CURSO_PREFIXO = {
    "bacharelado": "bacharel",
    "licenciatura": "licenciatura",
    "tecnologo": "tecnologo",
    "mestrado": "mestrado",
    "doutorado": "doutorado",
    "mba": "mba",
    "especializacao": "especializacao",
    "pos_graduacao": "pos",
}

# palavras de grau/modalidade que variam entre o nome do curso no banco e o nome
# do arquivo-modelo — ignoradas na comparação por "núcleo" (fallback quando o
# arquivo não segue a convenção de prefixo, ex.: modelos antigos tipo
# "biomedicina.pdf" sem prefixo nenhum)
_PALAVRAS_GRAU_CURSO = {
    "bacharelado", "bacharel", "licenciatura", "licenciado", "tecnologia",
    "tecnologo", "tecnologico", "mestrado", "doutorado", "mba", "pos",
    "graduacao", "especializacao", "curso", "superior", "grau", "de", "em",
    "do", "da", "e", "a", "o",
}


def _slug_nucleo(slug: str) -> str:
    """Slug sem as palavras de grau/modalidade — só o "nome" do curso em si."""
    palavras = [p for p in slug.split("_") if p and p not in _PALAVRAS_GRAU_CURSO]
    return "_".join(palavras)


def _parse_curso_superior(curso_superior: str) -> tuple[str, str]:
    """
    Quebra o "Tipo - Nome" salvo em curso_superior (montado em app_aluno.py como
    f"{tipo.capitalize()} - {nome}"). Se não achar o separador (curso_superior
    com formato diferente/manual), devolve tipo vazio e o texto inteiro como nome.
    """
    partes = (curso_superior or "").split(" - ", 1)
    if len(partes) == 2:
        return partes[0].strip(), partes[1].strip()
    return "", (curso_superior or "").strip()


def _prefixo_do_tipo(tipo_nome: str) -> str:
    slug_tipo = slugify(tipo_nome)
    return TIPO_CURSO_PREFIXO.get(slug_tipo, slug_tipo)


def nome_arquivo_modelo(curso_superior: str) -> str:
    """
    Monta o nome de arquivo-modelo esperado pra um curso, na convenção oficial
    "<prefixo-do-tipo>_<nome-do-curso>.pdf" (ver TIPO_CURSO_PREFIXO acima).
    Usado ao salvar um modelo enviado por upload, pra já nascer com o nome que
    resolver_modelo_curso() vai reconhecer sozinho depois.
    """
    tipo_display, nome_display = _parse_curso_superior(curso_superior)
    slug_nome = slugify(nome_display)
    if tipo_display:
        return f"{_prefixo_do_tipo(tipo_display)}_{slug_nome}.pdf"
    return f"{slug_nome}.pdf"


def _iso_para_br(iso: str) -> str:
    iso = (iso or "").strip()
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", iso)
    if not m:
        return ""
    ano, mes, dia = m.groups()
    return f"{dia}/{mes}/{ano}"


def listar_modelos() -> list:
    """Lista os PDFs de modelo encontrados na pasta (não depende de banco)."""
    if not os.path.isdir(MODELOS_DIR):
        return []
    modelos = []
    for f in sorted(os.listdir(MODELOS_DIR)):
        if not f.lower().endswith(".pdf"):
            continue
        nome_curso = os.path.splitext(f)[0]
        senha_path = os.path.join(MODELOS_DIR, nome_curso + ".senha.txt")
        modelos.append({
            "curso_nome": nome_curso,
            "curso_slug": slugify(nome_curso),
            "arquivo": f,
            "tem_senha": os.path.isfile(senha_path),
        })
    return modelos


def _carregar_modelo(arquivo: str, curso_nome: str) -> dict:
    senha_path = os.path.join(MODELOS_DIR, curso_nome + ".senha.txt")
    senha = None
    if os.path.isfile(senha_path):
        with open(senha_path, "r", encoding="utf-8") as fh:
            senha = fh.read().strip() or None
    return {"arquivo": arquivo, "senha_abertura": senha, "curso_nome": curso_nome}


def resolver_modelo_curso(curso_superior: str) -> dict | None:
    """
    Procura na pasta MODELOS_DIR um PDF cujo nome (sem extensão) bata com o curso
    do aluno, em 3 tentativas (da mais específica pra mais frouxa):

    1) convenção oficial: "<prefixo-do-tipo>_<nome-do-curso>" (ex.: curso
       "Bacharelado - Farmácia" -> arquivo "bacharel_farmacia.pdf"). Funciona
       automaticamente pra QUALQUER curso novo que apareça no banco, desde que o
       tipo dele (Bacharelado/Tecnólogo/Licenciatura/...) já esteja mapeado em
       TIPO_CURSO_PREFIXO — não precisa listar cursos aqui.
    2) slug completo de curso_superior bate igual com o nome do arquivo.
    3) "núcleo" do nome bate igual, ignorando palavras de grau/modalidade — cobre
       modelos antigos sem prefixo nenhum (ex.: "biomedicina.pdf").
    """
    if not os.path.isdir(MODELOS_DIR):
        return None

    arquivos = [f for f in os.listdir(MODELOS_DIR) if f.lower().endswith(".pdf")]

    tipo_display, nome_display = _parse_curso_superior(curso_superior)
    if tipo_display:
        slug_esperado = f"{_prefixo_do_tipo(tipo_display)}_{slugify(nome_display)}"
        for f in arquivos:
            nome_curso = os.path.splitext(f)[0]
            if slugify(nome_curso) == slug_esperado:
                return _carregar_modelo(f, nome_curso)

    slug_curso = slugify(curso_superior)
    if slug_curso:
        for f in arquivos:
            nome_curso = os.path.splitext(f)[0]
            if slugify(nome_curso) == slug_curso:
                return _carregar_modelo(f, nome_curso)

        nucleo_curso = _slug_nucleo(slug_curso)
        if nucleo_curso:
            for f in arquivos:
                nome_curso = os.path.splitext(f)[0]
                if _slug_nucleo(slugify(nome_curso)) == nucleo_curso:
                    return _carregar_modelo(f, nome_curso)

    return None


def _proper_tipo(texto: str) -> str:
    """Porta a lógica de static/js/dados_geral.js:properTipo() pro back-end."""
    t = texto.lower()
    if re.search(r"renova(ç|c)[aã]o\s+de\s+reconhecimento", t):
        return "Renovação de Reconhecimento de Curso"
    if re.search(r"reconhecimento", t):
        return "Reconhecimento de Curso"
    if re.search(r"autoriza(ç|c)[aã]o", t):
        return "Autorização de Curso"
    if re.search(r"recredenciamento", t):
        return "Recredenciamento da Instituição"
    if re.search(r"credenciamento", t):
        return "Credenciamento da Instituição"
    if re.search(r"cria(ç|c)[aã]o(\s+de\s+curso)?", t):
        return "Criação de Curso"
    return ""


def _proper_ato(texto: str) -> str:
    """Porta static/js/dados_geral.js:properAto()."""
    t = texto.lower()
    if re.search(r"portaria\s+normativa", t):
        return "Portaria Normativa"
    if re.search(r"portaria", t):
        return "Portaria"
    if re.search(r"resolu(ç|c)[aã]o", t):
        return "Resolução"
    if re.search(r"decreto", t):
        return "Decreto"
    if re.search(r"parecer", t):
        return "Parecer"
    if re.search(r"\bato\b", t):
        return "Ato"
    return ""


def _extrair_numero_ato(texto: str) -> str:
    m = re.search(r"n[ºo°.\s]*([\d./-]+)", texto, re.I)
    if m and m.group(1):
        return m.group(1)
    m = re.search(r"\b(\d{1,6}(?:[./-]\d{1,4})?)\b", texto)
    return m.group(1) if m else ""


def _normalizar_data_reconhecimento(d: str) -> str:
    d = re.sub(r"[^\d/.\-]", "", d).strip()
    m = re.match(r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})$", d)
    if not m:
        return d
    dia, mes, ano = m.groups()
    if len(ano) == 2:
        ano = "20" + ano
    return f"{dia.zfill(2)}/{mes.zfill(2)}/{ano}"


def _extrair_datas_reconhecimento(texto: str) -> list:
    achados = re.findall(r"\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}", texto)
    return [_normalizar_data_reconhecimento(d) for d in achados]


def parse_reconhecimento_mec(raw: str) -> list:
    """
    Faz o parse do texto bruto (users.reconhecimento_mec) em entradas estruturadas.
    Porta a mesma lógica de static/js/dados_geral.js:formatarReconhecimentoAutomaticamente(),
    usada hoje na tela de edição, pra manter os dois lugares consistentes.
    """
    linhas_brutas = [l.strip() for l in re.split(r"\r?\n", raw or "")]

    # Às vezes o tipo vem sozinho numa linha curta (ex.: "Reconhecimento de Curso.")
    # e o "pela <ato> n° ... de <data>" só aparece na linha seguinte — junta as
    # duas antes de processar, senão viram 2 entradas incompletas por engano.
    linhas = []
    i = 0
    while i < len(linhas_brutas):
        atual = linhas_brutas[i]
        proxima = linhas_brutas[i + 1] if i + 1 < len(linhas_brutas) else ""
        if (atual and not re.search(r"\bpela\b", atual, re.I)
                and not _extrair_datas_reconhecimento(atual)
                and re.match(r"^pela\b", proxima, re.I)):
            linhas.append(f"{atual} {proxima}".strip())
            i += 2
            continue
        linhas.append(atual)
        i += 1

    entradas = []
    for linha in linhas:
        linha = linha.strip()
        if not linha:
            continue

        # "D.O.U.: xx/xx/xxxx" numa linha própria pertence à entrada ANTERIOR,
        # não é uma entrada nova (formato comum no banco: tipo/ato/data numa
        # linha, D.O.U. na linha seguinte)
        m_dou_sozinho = re.match(r"^D\.?\s*O\.?\s*U\.?\s*:?\s*(.+)$", linha, re.I)
        if m_dou_sozinho and entradas:
            datas_dou = _extrair_datas_reconhecimento(m_dou_sozinho.group(1))
            if datas_dou:
                entradas[-1]["data_dou"] = datas_dou[-1]
            continue

        if re.search(r"\b(aumento|redu[cç][aã]o)\s+de\s+vagas\b", linha, re.I):
            continue
        linha = re.sub(r"\b(Vinculado ao Ciclo Avaliativo|Anterior|Pr[oó]ximo)\b", " ", linha, flags=re.I)
        linha = re.sub(r"[\(\[]?\s*[EÉ]\.?\s*A\.?\s*D\b\s*[\)\]]?", " ", linha, flags=re.I)
        linha = re.sub(r"\s{2,}", " ", linha).strip()
        if not linha:
            continue

        datas = _extrair_datas_reconhecimento(linha)
        tipo = _proper_tipo(linha)
        ato = _proper_ato(linha)
        numero = _extrair_numero_ato(linha)

        if not tipo:
            m = re.match(
                r"^(Reconhecimento|Autorização|Renovação de Reconhecimento|"
                r"Credenciamento|Recredenciamento|Criação(?:\s+de\s+Curso)?)",
                linha, re.I,
            )
            if m:
                tipo = m.group(0)

        if not (tipo or ato or numero or datas):
            continue

        entradas.append({
            "tipo": tipo.strip(),
            "ato": ato.strip(),
            "numero": numero.strip(),
            "data_principal": datas[0] if datas else "",
            "data_dou": datas[-1] if datas else "",
        })
    return entradas


def _montar_sentenca_reconhecimento(entrada: dict) -> str:
    partes = []
    if entrada.get("tipo"):
        partes.append(entrada["tipo"])
    if entrada.get("ato"):
        partes.append(f"pela {entrada['ato']}")
    if entrada.get("numero"):
        partes.append(f"n° {entrada['numero']}")
    if entrada.get("data_principal"):
        partes.append(f"de {entrada['data_principal']}")
    return " ".join(partes)


def _formatar_grau_curso(curso_superior: str) -> str:
    """'Bacharelado - Farmácia' -> 'Bacharelado em FARMÁCIA' (formato usado na caixa de código do MEC)."""
    partes = (curso_superior or "").split(" - ", 1)
    if len(partes) == 2:
        grau, nome = partes
        return f"{grau.strip()} em {nome.strip().upper()}"
    return (curso_superior or "").upper()


def _montar_dados_novo_aluno(user_id: int) -> dict:
    bundle = _fetch_user_bundle(user_id)
    if not bundle:
        raise ValueError("Aluno não encontrado")
    ctx = bundle["ctx"]

    conn = conectar(); cur = conn.cursor(dictionary=True)
    cur.execute("SELECT matricula, data_ingresso_superior FROM users WHERE id=%s", (user_id,))
    row = cur.fetchone() or {}
    cur.execute("""
        SELECT ud.escola_medio, ud.data_conclusao_medio, ud.orgao_expedidor,
               eb.sigla AS uf_ensino_medio
          FROM user_details ud
          LEFT JOIN estados_brasil eb ON eb.id = ud.estado_ensino_medio
         WHERE ud.user_id=%s
    """, (user_id,))
    detalhes = cur.fetchone() or {}
    cur.close(); conn.close()
    matricula = (row.get("matricula") or "").strip()

    # ano em que o aluno começou o curso (data_ingresso_superior, já calculado em
    # app_aluno.py a partir da duração do curso) — usado pra deslocar os períodos
    # letivos no lugar de tentar extrair o ano da matrícula (formato varia entre
    # alunos e pode colidir com outro código numérico de 12 dígitos no modelo)
    ano_ingresso = str(row.get("data_ingresso_superior") or "")[:4]
    if not ano_ingresso.isdigit():
        ano_ingresso = ""

    data_registro_br = _iso_para_br(ctx.get("data_registro_diploma"))
    cidade = (ctx.get("cidade_conclusao_superior") or "").strip()
    uf = (ctx.get("estado_sigla") or "").strip()

    assinatura_local_data = ""
    if cidade and uf and ctx.get("data_registro_diploma"):
        data_extenso = formatar_data_extenso(ctx.get("data_registro_diploma"))
        assinatura_local_data = f"{cidade} - {uf}, {data_extenso}"

    # UF do ensino médio: vem só da coluna própria (user_details.estado_ensino_medio).
    # Sem fallback por naturalidade — se não estiver preenchida, fica em branco em
    # vez de arriscar um valor errado (naturalidade nem sempre termina em "- UF").
    uf_ensino_medio = (detalhes.get("uf_ensino_medio") or "").strip()

    # orgao_expedidor vem salvo como "SSP/SP": o que vem ANTES da barra é o órgão,
    # o que vem DEPOIS é a UF do RG. Sem barra, não dá pra saber a UF -> fica em branco.
    orgao_expedidor_raw = (detalhes.get("orgao_expedidor") or "").strip()
    if "/" in orgao_expedidor_raw:
        _org_parte, _uf_parte = orgao_expedidor_raw.split("/", 1)
        orgao_expedidor = _org_parte.strip()
        uf_expedidor = _uf_parte.strip()
    else:
        orgao_expedidor = orgao_expedidor_raw
        uf_expedidor = ""

    ano_conclusao_medio = str(detalhes.get("data_conclusao_medio") or "").strip()

    # carga_horaria vem como texto (varchar) e às vezes tem sufixo tipo "4208 horas" —
    # usa só os dígitos, no mesmo formato numérico puro do modelo (ex.: "4060")
    carga_horaria = _digitos(ctx.get("carga_horaria") or "")

    # Reconhecimento/Renovação/Criação/Credenciamento do MEC: até 2 entradas, na
    # mesma ordem que aparecem no campo (1ª -> bloco de cima, 2ª -> bloco de baixo)
    entradas_reconhecimento = parse_reconhecimento_mec(ctx.get("reconhecimento_mec", ""))
    rec1 = entradas_reconhecimento[0] if len(entradas_reconhecimento) > 0 else None
    rec2 = entradas_reconhecimento[1] if len(entradas_reconhecimento) > 1 else None

    return {
        "user_id": user_id,
        "ctx": ctx,
        "matricula_presente": bool(matricula),
        "novo": {
            "nome": ctx.get("nome", ""),
            "cpf": ctx.get("cpf", ""),
            "rg": ctx.get("rg", ""),
            "data_nascimento": _iso_para_br(ctx.get("data_nascimento")),
            "naturalidade": ctx.get("naturalidade", ""),
            "matricula": matricula,
            "ano_ingresso": ano_ingresso,
            "data_colacao": _iso_para_br(ctx.get("data_colacao")),
            "data_expedicao_diploma": data_registro_br,
            "data_registro_diploma": data_registro_br,
            "codigo_consulta": ctx.get("codigo_consulta", ""),
            "assinatura_local_data": assinatura_local_data,
            "orgao_expedidor": orgao_expedidor,
            "uf_expedidor": uf_expedidor,
            "escola_medio": (detalhes.get("escola_medio") or "").strip(),
            "ano_conclusao_medio": ano_conclusao_medio,
            "uf_escola_medio": uf_ensino_medio,
            "instituicao": ctx.get("instituicao", ""),
            "ies_codigo_mec": ctx.get("ies_codigo_mec", ""),
            "codigo_curso_emec": ctx.get("codigo_curso_emec", ""),
            "curso_grau_texto": _formatar_grau_curso(ctx.get("curso_superior", "")),
            "endereco_universidade": ctx.get("endereco_universidade", ""),
            "carga_horaria": carga_horaria,
            "reconhecimento_1_label": rec1["tipo"].split(" ")[0] if rec1 and rec1.get("tipo") else "",
            "reconhecimento_1_texto": _montar_sentenca_reconhecimento(rec1) if rec1 else "",
            "reconhecimento_1_dou": rec1["data_dou"] if rec1 else "",
            "reconhecimento_2_label": rec2["tipo"].split(" ")[0] if rec2 and rec2.get("tipo") else "",
            "reconhecimento_2_texto": _montar_sentenca_reconhecimento(rec2) if rec2 else "",
            "reconhecimento_2_dou": rec2["data_dou"] if rec2 else "",
        },
    }


class HistoricoGeracaoErro(Exception):
    pass


def _carregar_modelo_por_arquivo(arquivo: str) -> dict:
    """Usa um arquivo específico da pasta de modelos, ignorando a detecção automática por curso."""
    nome_seguro = os.path.basename(arquivo)  # evita path traversal
    caminho = os.path.join(MODELOS_DIR, nome_seguro)
    if not os.path.isfile(caminho):
        raise HistoricoGeracaoErro(f"Modelo selecionado não existe na pasta: {nome_seguro}")
    return _carregar_modelo(nome_seguro, os.path.splitext(nome_seguro)[0])


def gerar_historico(user_id: int, modelo_arquivo: str | None = None) -> dict:
    """
    Gera o histórico do aluno reaproveitando o modelo PDF do curso dele.

    `modelo_arquivo`: nome de um arquivo específico dentro de MODELOS_DIR pra usar
    no lugar da detecção automática por curso (seleção manual feita no painel).

    Retorna {success, pdf, avisos, modelo_usado} ou levanta HistoricoGeracaoErro em falha bloqueante.
    """
    dados = _montar_dados_novo_aluno(user_id)
    ctx = dados["ctx"]
    curso = ctx.get("curso_superior") or ""

    if not dados["matricula_presente"]:
        raise HistoricoGeracaoErro(
            "Aluno não tem matrícula cadastrada (users.matricula) — preencha antes de gerar o histórico."
        )

    if modelo_arquivo:
        modelo = _carregar_modelo_por_arquivo(modelo_arquivo)
    else:
        modelo = resolver_modelo_curso(curso)
        if not modelo:
            raise HistoricoGeracaoErro(
                f"Nenhum modelo de histórico encontrado pra o curso '{curso}'. "
                f"Coloque um PDF-modelo pra esse curso na pasta, ou selecione um manualmente."
            )

    modelo_path = os.path.join(MODELOS_DIR, modelo["arquivo"])
    if not os.path.isfile(modelo_path):
        raise HistoricoGeracaoErro(f"Arquivo do modelo não encontrado em disco: {modelo_path}")

    numero_registro = (ctx.get("numero_registro") or ctx.get("numero_registro_inativo") or f"user_{user_id}").strip()

    try:
        doc = fitz.open(modelo_path)
        if doc.is_encrypted:
            senha = modelo.get("senha_abertura") or ""
            if not doc.authenticate(senha):
                doc.close()
                raise HistoricoGeracaoErro("Não foi possível abrir o PDF-modelo: senha incorreta ou ausente.")
    except HistoricoGeracaoErro:
        raise
    except Exception as e:
        raise HistoricoGeracaoErro(f"Falha ao abrir PDF-modelo: {e}")

    resultado = detectar_e_planejar(doc, dados["novo"])
    if resultado["faltando_obrigatorios"]:
        doc.close()
        raise HistoricoGeracaoErro(
            f"Campos obrigatórios não encontrados no modelo ({', '.join(resultado['faltando_obrigatorios'])}) — "
            f"geração abortada para não produzir um histórico incorreto."
        )

    aplicar_plano(doc, resultado["plano"])

    avisos = list(resultado["avisos"])
    if not dados["novo"].get("uf_escola_medio"):
        avisos.append("estado do ensino médio não cadastrado para esse aluno — campo UF do "
                       "ensino médio ficou em branco no histórico (preencha em Ensino Médio > Estado)")
    if dados["novo"].get("orgao_expedidor") and not dados["novo"].get("uf_expedidor"):
        avisos.append("órgão expedidor do aluno não está no formato 'SSP/UF' — campo UF "
                       "Expedidor ficou em branco no histórico")
    try:
        img_url, _ = ensure_qr(ctx)
        qr_filename = os.path.basename(img_url)
        qr_path = os.path.join(QR_DISK_DIR, qr_filename)
        if os.path.isfile(qr_path):
            if not substituir_qr(doc, qr_path):
                avisos.append("QR code não encontrado no modelo — imagem original mantida")
    except Exception as e:
        avisos.append(f"falha ao gerar/inserir QR: {e}")

    # o PDF-modelo carrega metadado /Title (e outros) do documento ORIGINAL de onde
    # ele foi exportado (ex.: CorelDRAW) — sem isso, todo histórico gerado a partir
    # desse modelo mostra o nome de OUTRO aluno na aba do navegador/propriedades do
    # PDF, mesmo com o conteúdo da página certo. Reseta pro aluno atual.
    doc.set_metadata({
        "title": f"Histórico Escolar - {ctx.get('nome') or ''}".rstrip(" -"),
        "author": "",
        "subject": "",
        "keywords": "",
        "creator": "",
        "producer": "",
    })

    filename = f"{numero_registro}_historico.pdf"
    os.makedirs(DOCUMENTOS_DIR, exist_ok=True)
    final_path = os.path.join(DOCUMENTOS_DIR, filename)

    tmp_fd, tmp_path = tempfile.mkstemp(suffix=".pdf")
    os.close(tmp_fd)
    doc.save(tmp_path)
    doc.close()

    # remove versões antigas (mesmo padrão usado pelo upload manual)
    for f in os.listdir(DOCUMENTOS_DIR):
        if f.startswith(f"{numero_registro}_historico."):
            try:
                os.remove(os.path.join(DOCUMENTOS_DIR, f))
            except Exception:
                pass

    shutil.move(tmp_path, final_path)
    proteger_pdf(final_path)

    conn = conectar(); cur = conn.cursor()
    cur.execute("UPDATE users SET historico=NULL WHERE id=%s", (user_id,))
    cur.execute("UPDATE users SET historico_inativa=%s WHERE id=%s", (filename, user_id))
    conn.commit(); cur.close(); conn.close()

    # cache-busting: /public/documentos/ é servido pelo nginx com "expires 30d"
    # (ver painel.diretordiploma.com.conf) e o nome do arquivo não muda entre
    # gerações — sem o "?v=" o navegador abriria a versão antiga em cache.
    versao = int(os.path.getmtime(final_path))

    return {
        "success": True,
        "pdf": f"/public/documentos/{filename}?v={versao}",
        "avisos": avisos,
        "modelo_usado": modelo["arquivo"],
    }
