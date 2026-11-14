#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Testa SO o corpus novo (zz_pt_*.txt) contra os dois blooms, aplicando as
mesmas mutacoes do scanner. Nao toca nos scanners que ja estao rodando: so
le os blooms e deriva enderecos. Se algo bater no bloom, grava na hora em
pt_corpus_hits.jsonl (rede de seguranca) e imprime.

Rodar com o python do venv (tem coincurve + RIPEMD160):
  /opt/seed.voraxus.com/venv/bin/python -I checar_corpus_pt.py
"""
import os
import sys
import glob
import json
import time
import struct
import hashlib

SEED_DIR = os.environ.get("SEED1_DIR", "/opt/seed.voraxus.com")
sys.path.insert(0, SEED_DIR)
import seed1_core as C  # noqa: E402

FONTES = os.path.join(SEED_DIR, "fontes_brain")
BLOOM_SALDO = os.path.join(SEED_DIR, "funded_p2wpkh.bloom")
BLOOM_ATIV = os.path.join(SEED_DIR, "recent_activity.bloom")
LOG = os.path.join(SEED_DIR, "pt_corpus_hits.jsonl")


def carregar(caminho):
    with open(caminho, "rb") as f:
        if f.read(4) != b"BLM1":
            return None
        M, K, N = struct.unpack("<QiQ", f.read(20))
        bits = f.read()
    return (M, K, bits, N)


def contem(bloom, key):
    if bloom is None:
        return False
    M, K, bits, _ = bloom
    d = hashlib.sha256(key).digest()
    h1 = int.from_bytes(d[0:8], "little")
    h2 = int.from_bytes(d[8:16], "little") | 1
    for i in range(K):
        idx = (h1 + i * h2) % M
        if not ((bits[idx >> 3] >> (idx & 7)) & 1):
            return False
    return True


def main():
    print("carregando blooms (2 x 500MB)...", flush=True)
    b_saldo = carregar(BLOOM_SALDO)
    b_ativ = carregar(BLOOM_ATIV)
    print("saldo: %s enderecos | atividade: %s enderecos"
          % (b_saldo[3] if b_saldo else "ERRO",
             b_ativ[3] if b_ativ else "ERRO"), flush=True)

    arquivos = sorted(glob.glob(os.path.join(FONTES, "zz_*.txt")))
    print("arquivos: %s" % ", ".join(os.path.basename(a) for a in arquivos),
          flush=True)

    base = 0
    cand = 0
    hits = 0
    t0 = time.time()
    with open(LOG, "a", encoding="utf-8") as logf:
        for arq in arquivos:
            with open(arq, encoding="utf-8", errors="ignore") as f:
                for linha in f:
                    linha = linha.strip()
                    if not linha:
                        continue
                    base += 1
                    for m in C.mutacoes(linha):
                        cand += 1
                        priv = C.brainwallet_priv(m)
                        for item in C.itens_priv(priv):
                            tipo, addr, h160 = item[0], item[1], item[2]
                            saldo = bool(h160) and contem(b_saldo, h160)
                            hist = contem(b_ativ, addr.encode("utf-8"))
                            if saldo or hist:
                                hits += 1
                                reg = {
                                    "frase": m, "origem": linha,
                                    "arquivo": os.path.basename(arq),
                                    "tipo": tipo, "endereco": addr,
                                    "saldo_bloom": saldo, "hist_bloom": hist,
                                    "ts": time.time(),
                                }
                                logf.write(json.dumps(reg, ensure_ascii=False) + "\n")
                                logf.flush()
                                os.fsync(logf.fileno())
                                print("HIT -> %s" % reg, flush=True)

    print("-" * 60, flush=True)
    print("linhas base: %d | candidatos testados: %d | HITS no bloom: %d | %.1fs"
          % (base, cand, hits, time.time() - t0), flush=True)
    if hits == 0:
        print("Nenhum acerto no bloom (esperado). Material fica em fontes_brain/"
              " pro scanner pegar numa varredura de dicionario.", flush=True)


if __name__ == "__main__":
    main()
