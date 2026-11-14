#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Instala UM arquivo zz_ em fontes_brain, deduplicado contra TUDO que ja esta la
(inclusive os outros zz_), e peneira so ele nos dois blooms.

Escreve APENAS o arquivo alvo - nao mexe nos outros - entao e seguro rodar
enquanto outra varredura esta lendo a pasta (ela ja fixou a lista dela e nao
vai ler um arquivo criado depois).

Uso:
  /opt/seed.voraxus.com/venv/bin/python -I instalar_e_checar_um.py <nome.txt>
"""
import os
import sys
import glob
import json
import time
import struct
import hashlib
import unicodedata

SEED_DIR = "/opt/seed.voraxus.com"
FONTES = os.path.join(SEED_DIR, "fontes_brain")
RAW_DIR = "/root/fontes_pt_tmp"
sys.path.insert(0, SEED_DIR)
import seed1_core as C  # noqa: E402

ALVO = sys.argv[1]
RAW = os.path.join(RAW_DIR, ALVO)
DEST = os.path.join(FONTES, ALVO)


def compacto(s):
    s = s.strip().lower()
    s = "".join(c for c in unicodedata.normalize("NFKD", s)
                if not unicodedata.combining(c))
    return s.replace(" ", "")


def carregar(p):
    with open(p, "rb") as f:
        if f.read(4) != b"BLM1":
            return None
        M, K, N = struct.unpack("<QiQ", f.read(20))
        return (M, K, f.read(), N)


def contem(b, key):
    if not b:
        return False
    M, K, bits, _ = b
    d = hashlib.sha256(key).digest()
    h1 = int.from_bytes(d[0:8], "little")
    h2 = int.from_bytes(d[8:16], "little") | 1
    for i in range(K):
        idx = (h1 + i * h2) % M
        if not ((bits[idx >> 3] >> (idx & 7)) & 1):
            return False
    return True


# 1) dedup contra tudo que ja esta em fontes_brain (menos o proprio alvo)
seen = set()
for arq in sorted(glob.glob(os.path.join(FONTES, "*.txt"))):
    if os.path.basename(arq) == ALVO:
        continue
    with open(arq, encoding="utf-8", errors="ignore") as f:
        for linha in f:
            k = compacto(linha)
            if k:
                seen.add(k)

mantidas = []
with open(RAW, encoding="utf-8", errors="ignore") as f:
    for linha in f:
        o = linha.strip()
        if not o:
            continue
        k = compacto(o)
        if not k or k in seen:
            continue
        seen.add(k)
        mantidas.append(o)

with open(DEST, "w", encoding="utf-8") as f:
    f.write("\n".join(mantidas) + "\n")
print("instalado %s: %d linhas mantidas (deduplicadas contra o corpus)"
      % (ALVO, len(mantidas)), flush=True)

# 2) peneira so o alvo nos blooms
bs = carregar(os.path.join(SEED_DIR, "funded_p2wpkh.bloom"))
ba = carregar(os.path.join(SEED_DIR, "recent_activity.bloom"))
LOG = os.path.join(SEED_DIR, "pt_corpus_hits.jsonl")
cand = 0
hits = 0
t0 = time.time()
with open(LOG, "a", encoding="utf-8") as lg:
    for linha in mantidas:
        for m in C.mutacoes(linha):
            cand += 1
            priv = C.brainwallet_priv(m)
            for it in C.itens_priv(priv):
                tipo, addr, h = it[0], it[1], it[2]
                if (bool(h) and contem(bs, h)) or contem(ba, addr.encode("utf-8")):
                    hits += 1
                    reg = {"frase": m, "origem": linha, "arquivo": ALVO,
                           "tipo": tipo, "endereco": addr, "ts": time.time()}
                    lg.write(json.dumps(reg, ensure_ascii=False) + "\n")
                    lg.flush()
                    os.fsync(lg.fileno())
                    print("HIT -> %s" % reg, flush=True)
print("%s: candidatos=%d  HITS=%d  %.1fs"
      % (ALVO, cand, hits, time.time() - t0), flush=True)
