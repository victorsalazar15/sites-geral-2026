"""
mutador_br.py
-------------
Pega um arquivo de frases (uma por linha) e gera as variantes do jeito que o
brasileiro REALMENTE digitava na era do brainwallet: internetes/miguxes,
caos de acento, concatenacao e sufixo de ano/time. Ataca o espaco que as
wordlists prontas (traduzidas do ingles) nao cobrem.

Uso:
    python mutador_br.py <arquivo_entrada> [arquivo_saida]

Se nao passar saida, grava ao lado com sufixo _mut.txt.
O arquivo de saida pode ser o mesmo entre varias rodadas: ele FUNDE, nao
atropela (e nunca grava vazio por cima de cheio).
"""

import os
import re
import sys
import unicodedata

# substituicao estilo internetes (chaves ja sem acento)
INTERNETES = {
    "voce": "vc", "voces": "vcs", "nao": "naum", "que": "q",
    "porque": "pq", "com": "c", "muito": "mto", "muita": "mta",
    "tambem": "tbm", "beleza": "blz", "aqui": "aki", "aquele": "akele",
    "aquela": "akela", "cade": "kd", "valeu": "vlw", "falou": "flw",
    "para": "pra", "esta": "ta", "estou": "to", "coracao": "s2",
    "tudo": "td", "demais": "dmais", "saudade": "sdd", "saudades": "sdds",
    "beijo": "bjo", "beijos": "bjos", "obrigado": "brigado", "amo": "amu",
}

TIMES = [
    "flamengo", "corinthians", "saopaulo", "palmeiras", "vasco", "gremio",
    "internacional", "cruzeiro", "atletico", "santos", "fluminense", "botafogo",
]
ANOS = [str(a) for a in range(2009, 2016)]


def sem_acento(t):
    nfkd = unicodedata.normalize("NFKD", t)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def internetes(frase):
    """Troca palavras pelo equivalente internetes. None se nao mudou nada."""
    out = []
    mudou = False
    for w in frase.split():
        chave = sem_acento(w.lower())
        if chave in INTERNETES:
            out.append(INTERNETES[chave])
            mudou = True
        else:
            out.append(w)
    r = " ".join(out)
    return r if mudou else None


def variantes(frase):
    frase = frase.strip()
    if not frase:
        return set()

    v = set()
    base = frase.lower()
    v.add(base)
    v.add(sem_acento(base))

    # internetes (com e sem acento)
    it = internetes(base)
    if it:
        v.add(it)
        v.add(sem_acento(it))

    # concatenacao: sem espaco, com _ e com .
    for f in list(v):
        v.add(f.replace(" ", ""))
        v.add(f.replace(" ", "_"))
        v.add(f.replace(" ", "."))

    # sufixo de ano e de time: so em frase curta (ate 4 palavras),
    # que e onde o padrao "frase+ano" / "frase+time" realmente aparece
    if len(base.split()) <= 4:
        grudada = sem_acento(base).replace(" ", "")
        if len(grudada) >= 3:
            for ano in ANOS:
                v.add(grudada + ano)
            for t in TIMES:
                v.add(grudada + t)

    # limpeza final
    out = set()
    for f in v:
        f = re.sub(r"\s+", " ", f).strip()
        if len(f) >= 3:
            out.add(f)
    return out


def main():
    if len(sys.argv) < 2:
        print("uso: python mutador_br.py <entrada> [saida]")
        sys.exit(1)

    entrada = sys.argv[1]
    if not os.path.exists(entrada):
        print(f"entrada nao existe: {entrada}")
        sys.exit(1)

    if len(sys.argv) > 2:
        saida = sys.argv[2]
    else:
        saida = re.sub(r"\.txt$", "", entrada) + "_mut.txt"

    linhas = set()
    lidas = 0
    with open(entrada, "r", encoding="utf-8") as f:
        for l in f:
            lidas += 1
            linhas.update(variantes(l))

    # funde com saida existente (nao atropela)
    if os.path.exists(saida):
        with open(saida, "r", encoding="utf-8") as f:
            for l in f:
                linhas.add(l.strip())
    linhas.discard("")

    # trava: nunca grava vazio por cima de cheio
    if not linhas:
        print("nada gerado; arquivo preservado.")
        return

    with open(saida, "w", encoding="utf-8") as f:
        for l in sorted(linhas):
            f.write(l + "\n")

    print(f"entrada: {entrada} ({lidas} linhas)")
    print(f"mutacoes acumuladas: {len(linhas)} linhas -> {saida}")


if __name__ == "__main__":
    main()
