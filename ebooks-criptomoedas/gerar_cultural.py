"""
gerar_cultural.py
-----------------
Gera corpora culturais brasileiros pra varredura de brainwallet.
Tudo dominio publico ou fato cultural (folclore, rezas tradicionais,
saudacoes de religiao de matriz africana, giria regional, cultura web da
era do brainwallet). NAO e letra de musica protegida.

Cada frase sai em duas formas: COM acento e SEM acento.

Uso:
    python gerar_cultural.py
"""

import os
import re
import unicodedata

PASTA = os.path.join(os.path.dirname(__file__), "fontes_brain_novos")


def normalizar(texto):
    """Sem acento, sem pontuacao, minusculo."""
    nfkd = unicodedata.normalize("NFKD", texto)
    t = "".join(c for c in nfkd if not unicodedata.combining(c))
    t = t.lower()
    t = re.sub(r"[^a-z0-9\s]", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def normalizar_leve(texto):
    """Mantem acento: minusculo, sem pontuacao, espacos colapsados."""
    t = texto.lower()
    t = re.sub(r"[^0-9a-zà-ÿ\s]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


# -- folclore: parlendas, trava-linguas, cantigas tradicionais (dominio publico)
FOLCLORE = [
    "hoje é domingo pede cachimbo",
    "um dois feijão com arroz",
    "cadê o toucinho que estava aqui",
    "corre cutia na casa da tia",
    "escravos de jó jogavam caxangá",
    "atirei o pau no gato",
    "ciranda cirandinha",
    "o cravo brigou com a rosa",
    "marcha soldado cabeça de papel",
    "se essa rua fosse minha",
    "a canoa virou",
    "fui no itororó beber água não achei",
    "samba lelê está doente",
    "terezinha de jesus",
    "peixe vivo",
    "borboletinha está na cozinha",
    "o sapo não lava o pé",
    "capelinha de melão",
    "pirulito que bate bate",
    "o rato roeu a roupa do rei de roma",
    "três pratos de trigo para três tigres tristes",
    "o doce perguntou pro doce qual é o doce mais doce",
    "a aranha arranha a rã",
    "num ninho de mafagafos",
    "batatinha quando nasce espalha a rama pelo chão",
    "pedro pregou um prego na porta preta",
    "o tempo perguntou pro tempo quanto tempo o tempo tem",
    "sabia que o sabiá sabia assobiar",
]

# -- rezas e oracoes tradicionais (dominio publico)
REZAS = [
    "santo anjo do senhor meu zeloso guardador",
    "com deus me deito com deus me levanto",
    "anjo da guarda minha companhia",
    "ave maria cheia de graça",
    "pai nosso que estais no céu",
    "deus é fiel",
    "jesus cristo é o senhor",
    "o senhor é meu pastor nada me faltará",
    "com deus eu vou com deus eu venho",
    "em nome do pai do filho e do espírito santo",
    "nossa senhora aparecida rogai por nós",
    "deus é maior que todas as coisas",
    "entrego nas mãos de deus",
]

# -- saudacoes de religiao de matriz africana (umbanda e candomble)
UMBANDA = [
    "saravá",
    "laroyê exu",
    "okê arô oxóssi",
    "ora ieiê ô oxum",
    "epa babá oxalá",
    "eparrei oyá",
    "kao kabecilê xangô",
    "odoyá iemanjá",
    "atotô obaluaê",
    "salve as almas",
    "salve a umbanda",
    "exu mojubá",
    "a bença meu pai",
    "saravá seu sete",
    "saravá vovó maria conga",
]

# -- giria regional datada
GIRIA = [
    "oxe", "vixe", "vixe maria", "arretado", "arretado da peste",
    "égua", "égua pá", "mano", "mó", "visse", "bah", "bah tchê",
    "tchê", "uai", "uai sô", "eita", "eita gireia", "diacho",
    "trem bão", "trem bom demais", "arre égua", "cabra da peste",
    "oxente", "ara", "massa", "show de bola", "da hora", "sinistro",
]

# -- cultura web da era do brainwallet (orkut, msn, memes 2008-2014)
CULTURA_WEB = [
    "eu odeio acordar cedo",
    "nossa já é segunda feira",
    "cem por cento brasileiro",
    "eu amo dormir",
    "odeio segunda feira",
    "eu finjo que não mas vi",
    "senta que lá vem história",
    "cala boca galvão",
    "luiza está no canadá",
    "tapa na pantera",
    "não existe amor em sp",
    "que deselegante",
    "nunca nem vi",
    "pobre é foda",
    "tá rindo do quê palhaço",
    "amo muito tudo isso",
    "não é assim uma brastemp",
    "tomou doril a dor sumiu",
    "você conhece você confia",
    "sempre ok",
    "saudade",
    "saudades eternas",
    "te amo pra sempre",
    "amor da minha vida",
]

GRUPOS = {
    "zz_pt_folclore.txt": FOLCLORE,
    "zz_pt_rezas_tradicionais.txt": REZAS,
    "zz_pt_umbanda.txt": UMBANDA,
    "zz_pt_giria_regional.txt": GIRIA,
    "zz_pt_cultura_web.txt": CULTURA_WEB,
}


def gravar(nome, frases):
    caminho = os.path.join(PASTA, nome)
    linhas = set()
    for fr in frases:
        linhas.add(normalizar_leve(fr))
        linhas.add(normalizar(fr))
    linhas.discard("")

    # funde com o que ja existir (nao atropela)
    if os.path.exists(caminho):
        with open(caminho, "r", encoding="utf-8") as f:
            for l in f:
                linhas.add(l.strip())
    linhas.discard("")

    if not linhas:
        print(f"  {nome}: nada a gravar, preservado")
        return 0

    with open(caminho, "w", encoding="utf-8") as f:
        for l in sorted(linhas):
            f.write(l + "\n")
    return len(linhas)


def main():
    os.makedirs(PASTA, exist_ok=True)
    total = 0
    for nome, frases in GRUPOS.items():
        n = gravar(nome, frases)
        total += n
        print(f"  {nome}: {n} linhas")
    print(f"Total cultural: {total} linhas em {len(GRUPOS)} arquivos.")


if __name__ == "__main__":
    main()
