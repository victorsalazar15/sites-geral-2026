"""
gerar_pessoais.py
-----------------
Gera o espaco de frases PESSOAIS com molde: alta memorabilidade (pra quem
escolheu) e baixa obviedade (poucos escolheram a mesma) -- o ponto doce da
recuperacao de brainwallet. Nada aqui e letra protegida: nome proprio e fato,
molde e combinacao.

Moldes: "eu amo <nome>", "<nome> te amo", "<nome> e <nome2>", "<nome><ano>",
"<nome><time>", "familia <sobrenome>", apelido de pet, e frases
auto-referentes de cripto em portugues.

Cada item sai com e sem acento. Depois vale passar pelo mutador_br.py.

Uso:
    python gerar_pessoais.py
"""

import os
import re
import unicodedata

PASTA = os.path.join(os.path.dirname(__file__), "fontes_brain_novos")
SAIDA = os.path.join(PASTA, "zz_pt_nomes_templates.txt")

NOMES = [
    "maria", "ana", "joao", "jose", "antonio", "francisco", "carlos", "paulo",
    "pedro", "lucas", "luiz", "marcos", "gabriel", "rafael", "daniel", "marcelo",
    "bruno", "eduardo", "felipe", "rodrigo", "mateus", "thiago", "tiago",
    "fernando", "gustavo", "guilherme", "vitor", "victor", "andre", "fabio",
    "leandro", "ricardo", "diego", "alexandre", "leonardo", "vinicius",
    "matheus", "caio", "igor", "renato", "sergio", "roberto", "wesley",
    "william", "jonas", "douglas", "anderson", "jefferson", "wellington",
    "juliana", "mariana", "fernanda", "patricia", "aline", "sandra", "camila",
    "amanda", "bruna", "jessica", "leticia", "vanessa", "carla", "adriana",
    "tatiane", "tatiana", "priscila", "debora", "raquel", "bianca", "larissa",
    "gabriela", "beatriz", "isabela", "carolina", "sabrina", "michele",
    "michelle", "renata", "cristiane", "cristina", "simone", "luana",
    "jaqueline", "viviane", "rosana", "rafaela", "monica", "andrea", "kelly",
    "kethlen", "nicole", "sophia", "sofia", "alice", "laura", "helena",
    "valentina", "manuela", "giovanna", "yasmin", "eduarda", "lorena",
    "milena", "clara", "heloisa", "livia", "emanuelly", "isadora", "pietra",
    "miguel", "arthur", "heitor", "davi", "theo", "bernardo", "enzo", "lorenzo",
    "benjamin", "samuel", "joaquim", "nicolas", "benicio", "murilo", "henrique",
    "ravi", "noah", "gael", "levi", "anthony", "isaac", "pietro", "caua",
    "robson", "claudio", "marcio", "cesar", "flavio", "alan", "alex",
    "cristiano", "emerson", "evandro", "gilberto", "ivan", "jair", "jorge",
    "junior", "luciano", "nilton", "osvaldo", "reginaldo", "sidney", "valdir",
]

NOMES_TOP = NOMES[:48]  # usado nos casais (cross-product controlado)

PETS = [
    "rex", "thor", "mel", "bidu", "nina", "frajola", "toto", "pipoca", "bob",
    "luke", "fred", "max", "lola", "amora", "bella", "lili", "tobias", "simba",
    "maggie", "spike", "billy", "chico", "neguinho", "pretinha", "paçoca",
]

SOBRENOMES = [
    "silva", "santos", "oliveira", "souza", "lima", "pereira", "costa",
    "rodrigues", "almeida", "nascimento", "ferreira", "carvalho", "gomes",
    "martins", "araujo", "ribeiro", "barbosa", "rocha", "alves", "dias",
    "mendes", "freitas", "cardoso", "ramos", "goncalves",
]

TIMES = [
    "flamengo", "corinthians", "saopaulo", "palmeiras", "vasco", "gremio",
    "internacional", "cruzeiro", "atletico", "santos", "fluminense", "botafogo",
]

ANOS = [str(a) for a in range(2009, 2016)]

CRIPTO_PT = [
    "meu bitcoin", "minha carteira", "carteira bitcoin", "minha senha",
    "senha do bitcoin", "fiquei rico", "vou ficar rico", "dinheiro",
    "bitcoin brasil", "satoshi nakamoto", "meu dinheiro", "minha riqueza",
    "liberdade financeira", "ganhei na mega sena", "bitcoin e o futuro",
    "guarde bem essa senha", "ninguem vai achar", "senha impossivel",
    "so eu sei", "segredo", "meu segredo", "cofre", "tesouro",
]


def sem_acento(t):
    nfkd = unicodedata.normalize("NFKD", t)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def add(linhas, frase):
    frase = re.sub(r"\s+", " ", frase.lower()).strip()
    if len(frase) >= 3:
        linhas.add(frase)
        linhas.add(sem_acento(frase))


def main():
    os.makedirs(PASTA, exist_ok=True)
    linhas = set()

    for n in NOMES:
        add(linhas, n)
        for t in (
            f"eu amo {n}", f"{n} te amo", f"te amo {n}", f"{n} meu amor",
            f"amo voce {n}", f"eu amo a {n}", f"eu amo o {n}", f"{n} linda",
            f"{n} amor", f"minha {n}", f"meu {n}",
        ):
            add(linhas, t)
            add(linhas, t.replace(" ", ""))

        grud = sem_acento(n)
        for ano in ANOS:
            add(linhas, grud + ano)
            add(linhas, grud + "amor" + ano)
        for time in TIMES:
            add(linhas, grud + time)

    # casais
    for a in NOMES_TOP:
        for b in NOMES_TOP:
            if a == b:
                continue
            add(linhas, f"{a} e {b}")
            add(linhas, a + b)
            add(linhas, a + "e" + b)

    # pets
    for p in PETS:
        add(linhas, p)
        gp = sem_acento(p)
        for ano in ANOS:
            add(linhas, gp + ano)

    # familia + sobrenome
    for s in SOBRENOMES:
        add(linhas, f"familia {s}")
        add(linhas, "familia" + sem_acento(s))

    # auto-referentes de cripto
    for c in CRIPTO_PT:
        add(linhas, c)
        add(linhas, c.replace(" ", ""))

    linhas.discard("")

    # funde com o que ja existir
    if os.path.exists(SAIDA):
        with open(SAIDA, "r", encoding="utf-8") as f:
            for l in f:
                linhas.add(l.strip())
    linhas.discard("")

    if not linhas:
        print("nada gerado; arquivo preservado.")
        return

    with open(SAIDA, "w", encoding="utf-8") as f:
        for l in sorted(linhas):
            f.write(l + "\n")

    print(f"moldes pessoais: {len(linhas)} linhas -> {SAIDA}")


if __name__ == "__main__":
    main()
