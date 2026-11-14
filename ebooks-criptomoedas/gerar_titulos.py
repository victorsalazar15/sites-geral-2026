"""
gerar_titulos.py
----------------
Gera um corpus de TITULOS de musicas e NOMES de artistas (fatos, nao letra)
pra alimentar a varredura de brainwallet. Titulo/nome e dos insumos que mais
pegam, porque e o que a pessoa lembraria e digitaria como passphrase.

NAO baixa nada da internet: usa a lista que ja esta no baixar_letras.py.
Gera a forma com acento e a sem acento de cada item.

Uso:
    python gerar_titulos.py
"""

import os

from baixar_letras import MUSICAS, normalizar, normalizar_leve

SAIDA = os.path.join(
    os.path.dirname(__file__), "fontes_brain_novos", "zz_pt_musica_titulos.txt"
)


def main():
    linhas = set()
    for artista, musica in MUSICAS:
        combos = [
            musica,
            artista,
            f"{artista} {musica}",
            f"{musica} {artista}",
        ]
        for c in combos:
            linhas.add(normalizar_leve(c))  # com acento
            linhas.add(normalizar(c))       # sem acento

    linhas.discard("")

    # funde com o que ja existir no arquivo
    if os.path.exists(SAIDA):
        with open(SAIDA, "r", encoding="utf-8") as f:
            for l in f:
                linhas.add(l.strip())
    linhas.discard("")

    with open(SAIDA, "w", encoding="utf-8") as f:
        for l in sorted(linhas):
            f.write(l + "\n")

    print(f"titulos/nomes: {len(linhas)} linhas")
    print(f"salvo em: {SAIDA}")


if __name__ == "__main__":
    main()
