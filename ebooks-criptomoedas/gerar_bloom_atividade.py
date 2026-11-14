#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gerar_bloom_atividade.py - Gera um filtro bloom com TODOS os enderecos que
tiveram transacao nos blocos que o no local (podado) ainda guarda (~6 meses).

Roda na VPS, le os blocos via `docker exec ... bitcoin-cli getblock`, extrai os
enderecos dos outputs e grava um bloom no mesmo formato BLM1 do funded_p2wpkh.

Usa varios processos com prioridade MINIMA (nice 19) pra nao tirar CPU dos
outros servicos. Escreve o progresso em bloom_atividade_status.json.

Saida: recent_activity.bloom (indexado por sha256(endereco_em_texto)).
"""
import subprocess, json, hashlib, struct, sys, os, time
from multiprocessing import Process

M = 4_000_000_000          # bits (500 MB), igual ao funded
K = 16
NPROC = int(os.environ.get("NPROC", "4"))
OUT = os.environ.get("OUT_BLOOM", "/opt/seed.voraxus.com/recent_activity.bloom")
STATUS = os.path.join(os.path.dirname(OUT), "bloom_atividade_status.json")
PARCIAL = os.path.join(os.path.dirname(OUT), "parcial_{}.bin")
CONTAINER = os.environ.get("BTC_CONTAINER", "btcpayserver_bitcoind")


def cli(*args):
    r = subprocess.run(
        ["docker", "exec", CONTAINER, "bitcoin-cli", "-datadir=/data", *args],
        capture_output=True, text=True)
    return r.stdout


def _set_bit(bits, key):
    d = hashlib.sha256(key).digest()
    h1 = int.from_bytes(d[0:8], "little")
    h2 = int.from_bytes(d[8:16], "little") | 1
    for i in range(K):
        pos = (h1 + i * h2) % M
        bits[pos >> 3] |= (1 << (pos & 7))


def worker(lo, hi, idx):
    try:
        os.nice(19)
    except Exception:
        pass
    bits = bytearray(M // 8)
    n = 0
    t0 = time.time()
    for h in range(lo, hi):
        try:
            bh = cli("getblockhash", str(h)).strip()
            if not bh:
                continue
            blk = json.loads(cli("getblock", bh, "2"))
        except Exception:
            continue
        for tx in blk.get("tx", []):
            for vout in tx.get("vout", []):
                a = vout.get("scriptPubKey", {}).get("address")
                if a:
                    _set_bit(bits, a.encode())
                    n += 1
        if h % 200 == 0:
            vel = (h - lo + 1) / max(0.1, time.time() - t0)
            falta = (hi - h) / max(0.1, vel)
            print("[w%d] bloco %d/%d  n=%d  %.1f blk/s  ~%.0f min restantes"
                  % (idx, h, hi, n, vel, falta / 60), flush=True)
            try:
                with open(PARCIAL.format(idx) + ".prog", "w") as f:
                    json.dump({"idx": idx, "pos": h, "hi": hi, "n": n}, f)
            except Exception:
                pass
    with open(PARCIAL.format(idx), "wb") as f:
        f.write(bits)
    with open(PARCIAL.format(idx) + ".prog", "w") as f:
        json.dump({"idx": idx, "pos": hi, "hi": hi, "n": n, "done": True}, f)
    print("[w%d] DONE n=%d" % (idx, n), flush=True)


def main():
    tip = int(cli("getblockcount").strip())
    info = json.loads(cli("getblockchaininfo"))
    start = int(info["pruneheight"]) + 1
    total = tip - start + 1
    print("Gerando bloom de atividade: blocos %d..%d (%d blocos), %d processos"
          % (start, tip, total, NPROC), flush=True)
    with open(STATUS, "w") as f:
        json.dump({"fase": "processando", "start": start, "tip": tip,
                   "total": total, "inicio": time.time()}, f)

    step = total // NPROC
    procs = []
    for i in range(NPROC):
        lo = start + i * step
        hi = tip + 1 if i == NPROC - 1 else start + (i + 1) * step
        p = Process(target=worker, args=(lo, hi, i))
        p.start()
        procs.append(p)
    for p in procs:
        p.join()

    print("Merge dos blooms parciais...", flush=True)
    merged = 0
    total_n = 0
    for i in range(NPROC):
        with open(PARCIAL.format(i), "rb") as f:
            part = f.read()
        merged |= int.from_bytes(part, "little")
        try:
            with open(PARCIAL.format(i) + ".prog") as f:
                total_n += json.load(f).get("n", 0)
        except Exception:
            pass
    bits = merged.to_bytes(M // 8, "little")

    tmp = OUT + ".tmp"
    with open(tmp, "wb") as f:
        f.write(b"BLM1")
        f.write(struct.pack("<QiQ", M, K, total_n))
        f.write(bits)
    os.replace(tmp, OUT)

    for i in range(NPROC):
        for ext in ("", ".prog"):
            try:
                os.remove(PARCIAL.format(i) + ext)
            except Exception:
                pass

    with open(STATUS, "w") as f:
        json.dump({"fase": "pronto", "arquivo": OUT, "enderecos": total_n,
                   "fim": time.time()}, f)
    print("PRONTO: %s  (%d enderecos indexados)" % (OUT, total_n), flush=True)


if __name__ == "__main__":
    main()
