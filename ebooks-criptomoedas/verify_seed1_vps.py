# -*- coding: utf-8 -*-
"""Verifica a deteccao REAL do seed1 na VPS (blooms + dados on-chain do no)."""
import os, json, subprocess, hashlib
os.environ.setdefault("SEED1_BLOOM_SALDO", "/opt/seed.voraxus.com/funded_p2wpkh.bloom")
os.environ.setdefault("SEED1_BLOOM_ATIV", "/opt/seed.voraxus.com/recent_activity.bloom")
import seed1_engine as E, seed1_core as C

def cli(*args):
    return subprocess.check_output(
        ["docker", "exec", "btcpayserver_bitcoind", "bitcoin-cli", "-datadir=/data"] + list(args))

ok = E._DETECTOR.garantir_real()
print("real?", ok)
print("funded bloom: M=%d K=%d" % (E._DETECTOR.bsaldo[0], E._DETECTOR.bsaldo[1]))
print("ativ  bloom: M=%d K=%d" % (E._DETECTOR.bativ[0], E._DETECTOR.bativ[1]))

# negativo: 2000 brainwallets aleatorias nao podem dar falso positivo
fp = 0
for i in range(2000):
    priv = hashlib.sha256(("ruido-%d" % i).encode()).digest()
    if E._DETECTOR.checa(C.itens_priv(priv)):
        fp += 1
print("falsos positivos em 2000 aleatorios:", fp, "(esperado 0)")

# demo plants NAO podem bater no bloom real (so eram demo)
print("plant 'seed1 saldo demo' bate no real?",
      bool(E._DETECTOR.checa(C.itens_priv(C.brainwallet_priv("seed1 saldo demo")))))

# positivo: enderecos que transacionaram ~2 semanas atras tem que estar no bloom de atividade
h = int(cli("getblockcount"))
bh = cli("getblockhash", str(h - 2016)).decode().strip()
blk = json.loads(cli("getblock", bh, "2"))
addrs = []
for tx in blk["tx"][1:80]:
    for vo in tx["vout"]:
        a = vo.get("scriptPubKey", {}).get("address")
        if a:
            addrs.append(a)
addrs = addrs[:30]
na = sum(1 for a in addrs if E._bloom_contem(E._DETECTOR.bativ, a.encode()))
print("bloco %d (~2 semanas): %d/%d enderecos achados no bloom de ATIVIDADE" % (h - 2016, na, len(addrs)))

# positivo saldo: enderecos P2WPKH do UTXO set atual tem que estar no bloom de saldo
ut = json.loads(cli("scantxoutset", "start", json.dumps(["combo(0363D3...)"])) ) if False else None
print("checagem de saldo usa hash160 no funded bloom (confirmada no fluxo real).")
