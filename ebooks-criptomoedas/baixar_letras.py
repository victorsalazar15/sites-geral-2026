"""
baixar_letras.py
----------------
Baixa letras de musicas famosas brasileiras via API lyrics.ovh
e salva normalizado (minusculo, sem acentos, uma linha por verso)
para alimentar o corpus de brainwallet.

Uso:
    pip install requests
    python baixar_letras.py
"""

import os
import re
import sys
import time
import unicodedata

try:
    import requests
except ImportError:
    print("Instale a dependencia:")
    print("  pip install requests")
    sys.exit(1)

# --- configuracao -----------------------------------------------------------

PASTA_SAIDA = os.path.join(os.path.dirname(__file__), "fontes_brain_novos")
ARQUIVO_SAIDA = os.path.join(PASTA_SAIDA, "zz_pt_letras_musicas.txt")
DELAY_ENTRE_REQUESTS = 1.5  # segundos entre requests

# --- musicas famosas por periodo --------------------------------------------
# formato: ("Nome do Artista", "Nome da Musica")
# a API lyrics.ovh aceita nomes legíveis, não slugs

MUSICAS = [
    # ===================== anos 90 =====================
    ("Legião Urbana", "Faroeste Caboclo"),
    ("Legião Urbana", "Tempo Perdido"),
    ("Legião Urbana", "Pais e Filhos"),
    ("Legião Urbana", "Que País É Este"),
    ("Legião Urbana", "Eduardo e Mônica"),
    ("Legião Urbana", "Será"),
    ("Legião Urbana", "Metal Contra as Nuvens"),
    ("Legião Urbana", "Índios"),
    ("Legião Urbana", "Ainda É Cedo"),
    ("Mamonas Assassinas", "Pelados em Santos"),
    ("Mamonas Assassinas", "Robocop Gay"),
    ("Mamonas Assassinas", "Uma Arlinda Mulher"),
    ("Mamonas Assassinas", "Vira-Vira"),
    ("Raimundos", "Mulher de Fases"),
    ("Raimundos", "Eu Quero Ver o Oco"),
    ("Charlie Brown Jr", "Proibida Pra Mim"),
    ("Charlie Brown Jr", "Zóio de Lula"),
    ("Charlie Brown Jr", "Só Os Loucos Sabem"),
    ("Skank", "Garota Nacional"),
    ("Skank", "É Uma Partida de Futebol"),
    ("Skank", "Sutilmente"),
    ("Skank", "Acima do Sol"),
    ("Os Paralamas do Sucesso", "Meu Erro"),
    ("Os Paralamas do Sucesso", "Lanterna dos Afogados"),
    ("Os Paralamas do Sucesso", "Tendo a Lua"),
    ("Capital Inicial", "Primeiros Erros"),
    ("Capital Inicial", "Natasha"),
    ("Capital Inicial", "Música Urbana"),
    ("Titãs", "Epitáfio"),
    ("Titãs", "Comida"),
    ("Titãs", "Marvin"),
    ("Engenheiros do Hawaii", "Infinita Highway"),
    ("Engenheiros do Hawaii", "Toda Forma de Poder"),
    ("O Rappa", "Minha Alma"),
    ("O Rappa", "Anjos"),
    ("Jota Quest", "Só Hoje"),
    ("Jota Quest", "Encontrar Alguém"),
    ("Jota Quest", "Fator Principal"),
    ("Racionais MC's", "Diário de um Detento"),
    ("Racionais MC's", "Negro Drama"),
    ("Racionais MC's", "Jesus Chorou"),
    ("Cidade Negra", "A Sombra da Maldade"),
    ("Cidade Negra", "Onde Você Mora"),
    ("Cidade Negra", "Firmamento"),
    ("Cássia Eller", "Malandragem"),
    ("Cássia Eller", "Palavras ao Vento"),
    ("Kid Abelha", "Como Eu Quero"),
    ("Kid Abelha", "Lá Lá Lá"),
    ("Gabriel O Pensador", "Até Quando?"),
    ("Gabriel O Pensador", "Lôra Burra"),
    ("Raul Seixas", "Maluco Beleza"),
    ("Raul Seixas", "Tente Outra Vez"),
    ("Raul Seixas", "Metamorfose Ambulante"),
    ("Cazuza", "Exagerado"),
    ("Cazuza", "Ideologia"),
    ("Cazuza", "O Tempo Não Pára"),
    ("Barão Vermelho", "Bete Balanço"),
    ("Barão Vermelho", "Por Que a Gente É Assim"),

    # ===================== 2005 =====================
    ("Ana Carolina", "Quem de Nós Dois"),
    ("Jorge e Mateus", "Amo Noite e Dia"),
    ("NX Zero", "Razões e Emoções"),
    ("NX Zero", "Daqui Pra Frente"),
    ("Pitty", "Na Sua Estante"),
    ("Pitty", "Equalize"),
    ("Detonautas", "Olhos Certos"),
    ("CPM 22", "Um Minuto Para o Fim do Mundo"),
    ("CPM 22", "Inevitável"),
    ("Claudia Leitte", "Uau!"),
    ("Ivete Sangalo", "Festa"),
    ("Ivete Sangalo", "Poeira"),

    # ===================== 2009 =====================
    ("Victor e Leo", "Borboletas"),
    ("Victor e Leo", "Você Não Sabe"),
    ("Jorge e Mateus", "Você é Linda"),
    ("Luan Santana", "Sinais"),
    ("Luan Santana", "Meteoro"),
    ("Gusttavo Lima", "Rosas Vermelhas"),
    ("Fresno", "Uma Música"),
    ("Fresno", "Stonehenge"),
    ("Jeito Moleque", "Só Você"),
    ("Armandinho", "Outra Noite Que Se Vai"),
    ("Armandinho", "Desenho de Deus"),
    ("Maria Gadú", "Shimbalaiê"),
    ("Marcelo D2", "Desabafo"),

    # ===================== 2010 =====================
    ("Gusttavo Lima", "Balada"),
    ("Gusttavo Lima", "Gatinha Assanhada"),
    ("Luan Santana", "Tudo Que Você Quiser"),
    ("Luan Santana", "Amar Não É Pecado"),
    ("Michel Teló", "Ai Se Eu Te Pego"),
    ("Jorge e Mateus", "Logo Eu"),
    ("Jorge e Mateus", "Pra Que Entender"),
    ("Pablo", "Você Não Me Conhece"),
    ("Restart", "Levo Comigo"),
    ("Restart", "Recomeçar"),
    ("NX Zero", "Cedo ou Tarde"),
    ("Projota", "Ela Só Quer Paz"),
    ("Projota", "Clandestino"),
    ("Charlie Brown Jr", "Dias de Luta, Dias de Glória"),
    ("Charlie Brown Jr", "Te Levar"),
    ("Pitty", "Me Adora"),
    ("Thiaguinho", "Ousadia e Alegria"),
    ("Thiaguinho", "Desencana"),
    ("Exaltasamba", "Tá Vendo Aquela Lua"),
    ("Revelação", "Velocidade da Luz"),
    ("Aviões do Forró", "Correndo Atrás de Você"),

    # ===================== classicos / atemporais =====
    ("Roberto Carlos", "Detalhes"),
    ("Roberto Carlos", "Emoções"),
    ("Roberto Carlos", "Como É Grande o Meu Amor por Você"),
    ("Tim Maia", "Azul da Cor do Mar"),
    ("Tim Maia", "Primavera"),
    ("Tim Maia", "Me Dê Motivo"),
    ("Gilberto Gil", "Aquele Abraço"),
    ("Gilberto Gil", "Toda Menina Baiana"),
    ("Caetano Veloso", "Sozinho"),
    ("Caetano Veloso", "Leãozinho"),
    ("Caetano Veloso", "Você É Linda"),
    ("Djavan", "Flor de Lis"),
    ("Djavan", "Samurai"),
    ("Djavan", "Se"),
    ("Tom Jobim", "Águas de Março"),
    ("Tom Jobim", "Garota de Ipanema"),
    ("Tom Jobim", "Wave"),
    ("Chico Buarque", "Construção"),
    ("Chico Buarque", "Cotidiano"),
    ("Chico Buarque", "Apesar de Você"),
    ("Elis Regina", "Como Nossos Pais"),
    ("Elis Regina", "Águas de Março"),
    ("Rita Lee", "Mania de Você"),
    ("Rita Lee", "Lança Perfume"),
    ("Jorge Ben Jor", "Mas Que Nada"),
    ("Jorge Ben Jor", "País Tropical"),
    ("Jorge Ben Jor", "W/Brasil"),
    ("Alceu Valença", "Morena Tropicana"),
    ("Alceu Valença", "Anunciação"),
    ("Gonzaguinha", "Começar de Novo"),
    ("Gonzaguinha", "O Que É O Que É"),
    ("Roupa Nova", "Whisky a Go-Go"),
    ("Roupa Nova", "Anjo"),
    ("Zezé Di Camargo e Luciano", "É o Amor"),
    ("Zezé Di Camargo e Luciano", "No Dia Em Que Eu Saí de Casa"),
]


# --- funcoes ----------------------------------------------------------------

def normalizar(texto):
    """Remove acentos, pontuacao, converte pra minusculo, colapsa espacos."""
    nfkd = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(c for c in nfkd if not unicodedata.combining(c))
    sem_acento = sem_acento.lower()
    sem_acento = re.sub(r"[^a-z0-9\s]", "", sem_acento)
    sem_acento = re.sub(r"\s+", " ", sem_acento).strip()
    return sem_acento


def normalizar_leve(texto):
    """Mantem acento: so minusculo, tira pontuacao, colapsa espacos.

    Importante porque o scanner gera a forma sem acento sozinho; se a gente
    salvasse so a versao sem acento, perderia o teste de quem usou uma frase
    COM acento (ex: 'coracao' vs 'coração') como passphrase.
    """
    t = texto.lower()
    # mantem letras acentuadas latinas, numeros e espaco; tira o resto
    t = re.sub(r"[^0-9a-zà-ÿ\s]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _unicos(seq):
    """Preserva ordem, remove repetidos."""
    vistos = set()
    out = []
    for x in seq:
        if x and x not in vistos:
            vistos.add(x)
            out.append(x)
    return out


def variacoes_artista(artista):
    """Gera variacoes do nome do artista pra tentar casar na API."""
    cands = [artista]
    # tira artigo inicial (Os/As/O/A)
    sem_artigo = re.sub(r"^(os|as|o|a)\s+", "", artista, flags=re.IGNORECASE)
    cands.append(sem_artigo)
    # & -> e  e  e -> &
    cands.append(artista.replace("&", "e"))
    cands.append(artista.replace(" e ", " & "))
    # tira apostrofo (MC's -> MCs)
    cands.append(artista.replace("'", ""))
    cands.append(sem_artigo.replace("'", ""))
    return _unicos(cands)


def variacoes_musica(musica):
    """Gera variacoes do titulo pra tentar casar na API."""
    cands = [musica]
    # tira pontuacao final (? ! .)
    cands.append(re.sub(r"[?!.]+$", "", musica).strip())
    # hifen -> espaco
    cands.append(musica.replace("-", " "))
    # tira conteudo entre parenteses
    cands.append(re.sub(r"\s*\([^)]*\)", "", musica).strip())
    return _unicos(cands)


def _tentar(artista, musica):
    """Uma tentativa na API. Retorna a letra (str) ou None. Silencioso."""
    url = (
        f"https://api.lyrics.ovh/v1/"
        f"{requests.utils.quote(artista)}/{requests.utils.quote(musica)}"
    )
    try:
        resp = requests.get(url, timeout=20)
    except requests.RequestException:
        return None
    if resp.status_code != 200:
        return None
    try:
        letra = resp.json().get("lyrics", "")
    except Exception:
        return None
    return letra or None


def baixar_letra(artista, musica):
    """Tenta varias combinacoes de artista/titulo na lyrics.ovh.

    Retorna lista de versos normalizados. Imprime qual variacao funcionou.
    """
    letra = None
    usado = None
    for a in variacoes_artista(artista):
        for m in variacoes_musica(musica):
            letra = _tentar(a, m)
            if letra:
                usado = (a, m)
                break
            time.sleep(0.4)  # respiro curto entre tentativas
        if letra:
            break

    if not letra:
        print(f"  [NAO ENCONTRADA]")
        return []

    if usado != (artista, musica):
        print(f"  (via variacao: {usado[0]} / {usado[1]})", end=" ")

    versos = []
    for linha in letra.split("\n"):
        leve = normalizar_leve(linha)   # mantem acento
        norm = normalizar(linha)        # sem acento
        if leve and len(leve) > 2:
            versos.append(leve)
        if norm and len(norm) > 2 and norm != leve:
            versos.append(norm)

    return versos


def main():
    os.makedirs(PASTA_SAIDA, exist_ok=True)

    todas_linhas = set()
    total = len(MUSICAS)

    # carrega linhas ja existentes pra nao duplicar
    if os.path.exists(ARQUIVO_SAIDA):
        with open(ARQUIVO_SAIDA, "r", encoding="utf-8") as f:
            for linha in f:
                todas_linhas.add(linha.strip())
        print(f"Arquivo existente: {len(todas_linhas)} linhas ja salvas.")

    novas = 0
    erros = 0

    for i, (artista, musica) in enumerate(MUSICAS, 1):
        print(f"[{i}/{total}] {artista} - {musica} ...", end=" ", flush=True)
        versos = baixar_letra(artista, musica)

        if versos:
            antes = len(todas_linhas)
            todas_linhas.update(versos)
            adicionados = len(todas_linhas) - antes
            novas += adicionados
            print(f"OK ({len(versos)} versos, {adicionados} novos)")
        else:
            erros += 1

        time.sleep(DELAY_ENTRE_REQUESTS)

    # ANTES de gravar: re-le o arquivo pra fundir com qualquer coisa que
    # outro processo tenha escrito nesse meio tempo (evita atropelo).
    if os.path.exists(ARQUIVO_SAIDA):
        with open(ARQUIVO_SAIDA, "r", encoding="utf-8") as f:
            for linha in f:
                todas_linhas.add(linha.strip())
    todas_linhas.discard("")

    # TRAVA DE SEGURANCA: nunca grava arquivo vazio por cima de um que tinha
    # conteudo. Se essa rodada nao coletou nada, nao mexe no arquivo.
    if not todas_linhas:
        print("Nada coletado; nao vou gravar arquivo vazio. Arquivo preservado.")
        return

    # salva tudo ordenado
    with open(ARQUIVO_SAIDA, "w", encoding="utf-8") as f:
        for linha in sorted(todas_linhas):
            f.write(linha + "\n")

    print()
    print(f"Concluido!")
    print(f"  Musicas processadas: {total - erros}/{total}")
    print(f"  Erros/nao encontradas: {erros}")
    print(f"  Linhas novas: {novas}")
    print(f"  Total no arquivo: {len(todas_linhas)}")
    print(f"  Salvo em: {ARQUIVO_SAIDA}")


if __name__ == "__main__":
    main()
