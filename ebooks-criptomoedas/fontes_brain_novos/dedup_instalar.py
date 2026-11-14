#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Instala o corpus cultural em portugues em fontes_brain/, sem repetir nada que
ja esta la. A chave de comparacao e a forma COMPACTA (minuscula, sem acento,
sem espaco) - exatamente o ponto em que as mutacoes do scanner colidiriam.
Assim duas frases que o scanner testaria igual contam como repetida.

Idempotente: ignora os proprios arquivos zz_pt_* ao montar o conjunto "ja
existe", entao pode rodar de novo sem zerar o resultado anterior.
"""
import os
import glob
import unicodedata

FONTES = os.environ.get("FONTES_DIR", "/opt/seed.voraxus.com/fontes_brain")
RAW = os.environ.get("RAW_DIR", "/root/fontes_pt_tmp")
PREFIXO = "zz_"


def compacto(s):
    s = s.strip().lower()
    s = "".join(c for c in unicodedata.normalize("NFKD", s)
                if not unicodedata.combining(c))
    return s.replace(" ", "")


def montar_existentes():
    seen = set()
    for arq in sorted(glob.glob(os.path.join(FONTES, "*.txt"))):
        if os.path.basename(arq).startswith(PREFIXO):
            continue  # nao conta os nossos proprios arquivos (idempotente)
        try:
            with open(arq, encoding="utf-8", errors="ignore") as f:
                for linha in f:
                    k = compacto(linha)
                    if k:
                        seen.add(k)
        except Exception as e:
            print("aviso: nao li %s (%s)" % (arq, e))
    return seen


def main():
    seen = montar_existentes()
    print("linhas unicas ja existentes (forma compacta): %d" % len(seen))
    print("-" * 60)

    total_mantidas = 0
    total_descartadas = 0
    for raw in sorted(glob.glob(os.path.join(RAW, PREFIXO + "*.txt"))):
        base = os.path.basename(raw)
        mantidas = []
        tot = 0
        drop = 0
        with open(raw, encoding="utf-8", errors="ignore") as f:
            for linha in f:
                orig = linha.strip()
                if not orig:
                    continue
                tot += 1
                k = compacto(orig)
                if not k or k in seen:
                    drop += 1
                    continue
                seen.add(k)
                mantidas.append(orig)
        dest = os.path.join(FONTES, base)
        with open(dest, "w", encoding="utf-8") as f:
            f.write("\n".join(mantidas) + "\n")
        total_mantidas += len(mantidas)
        total_descartadas += drop
        print("%-28s total=%4d  mantidas=%4d  repetidas=%4d"
              % (base, tot, len(mantidas), drop))

    print("-" * 60)
    print("TOTAL de linhas base novas: %d" % total_mantidas)
    print("TOTAL descartadas por ja existir: %d" % total_descartadas)
    print("Candidatos SHA256 gerados (~11 mutacoes por linha): ~%d"
          % (total_mantidas * 11))


if __name__ == "__main__":
    main()
