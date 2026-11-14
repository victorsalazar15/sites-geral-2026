#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verificar_consulta.py - PROVA que a consulta de saldo e real e correta.

Por que confiar na consulta? Porque ela passa em 3 provas independentes:

  PROVA 1 - Enderecos com resultado CONHECIDO de antemao
      Testamos enderecos cujo saldo ja sabemos por fora:
        - O SEU proprio endereco (voce sabe: 0 de saldo, 2 txs, 351750 sats recebidos)
        - O endereco genesis do Bitcoin (saldo publico, qualquer um ve)
        - Um endereco recem-criado que nunca foi usado (TEM que dar 0 e 0 txs)
      Se o script acerta esses valores que voce ja conhece, ele nao esta inventando.

  PROVA 2 - Cruzamento de DUAS APIs independentes
      Perguntamos o saldo do mesmo endereco em dois explorers diferentes,
      de empresas diferentes (mempool.space e blockstream.info).
      Se os dois dao o MESMO numero, a consulta esta correta - seria impossivel
      duas empresas independentes mentirem exatamente igual.

  PROVA 3 - Link do explorer
      Imprimimos o link de cada endereco para voce conferir com o olho no site.

Uso:
    pip install requests
    python verificar_consulta.py
"""

import time
import hashlib
import os
import requests

# Duas APIs independentes (mesmo formato Esplora, operadores diferentes)
APIS = {
    "mempool.space":    "https://mempool.space/api/address/{}",
    "blockstream.info": "https://blockstream.info/api/address/{}",
}
EXPLORER_WEB = "https://mempool.space/address/{}"
HEADERS = {"User-Agent": "verificador/1.0"}


def consulta_saldo(base_url, addr):
    """Consulta UM endereco em UMA API. Retorna (saldo, recebido, gasto, txs)."""
    for tentativa in range(4):
        try:
            r = requests.get(base_url.format(addr), headers=HEADERS, timeout=20)
            if r.status_code == 429:
                time.sleep(2 * (tentativa + 1))
                continue
            r.raise_for_status()
            d = r.json()
            cs = d.get("chain_stats", {})
            ms = d.get("mempool_stats", {})
            recebido = cs.get("funded_txo_sum", 0) + ms.get("funded_txo_sum", 0)
            gasto = cs.get("spent_txo_sum", 0) + ms.get("spent_txo_sum", 0)
            txs = cs.get("tx_count", 0) + ms.get("tx_count", 0)
            return recebido - gasto, recebido, gasto, txs
        except Exception as e:
            if tentativa == 3:
                return None, None, None, None
            time.sleep(1.5 * (tentativa + 1))
    return None, None, None, None


def endereco_novo_nunca_usado():
    """Cria um endereco P2WPKH a partir de bytes aleatorios.
    A chance de alguem ja ter usado = praticamente zero, entao TEM que dar 0 saldo."""
    from bip_utils import Bip32Slip10Secp256k1, P2WPKHAddrEncoder
    semente = os.urandom(32)
    root = Bip32Slip10Secp256k1.FromSeed(semente)
    return P2WPKHAddrEncoder.EncodeKey(root.PublicKey().KeyObject(), hrp="bc", wit_ver=0)


def sats_btc(s):
    return "{:,} sats ({:.8f} BTC)".format(s, s / 1e8)


def testa_endereco(titulo, addr, esperado=None):
    """Consulta o endereco nas DUAS APIs e compara. esperado = dict opcional com
    'saldo' e 'txs' que voce ja conhece de antemao."""
    print("\n" + "=" * 68)
    print(titulo)
    print("  Endereco: {}".format(addr))
    print("  Confira no site: {}".format(EXPLORER_WEB.format(addr)))
    print("-" * 68)

    resultados = {}
    for nome, url in APIS.items():
        saldo, recebido, gasto, txs = consulta_saldo(url, addr)
        resultados[nome] = (saldo, recebido, gasto, txs)
        if saldo is None:
            print("  {:<18}: ERRO (nao respondeu)".format(nome))
        else:
            print("  {:<18}: saldo={}  recebido={}  txs={}".format(
                nome, sats_btc(saldo), sats_btc(recebido), txs))
        time.sleep(0.3)

    # PROVA 2: as duas APIs concordam?
    vals = [v for v in resultados.values() if v[0] is not None]
    if len(vals) == 2:
        iguais = (vals[0][0] == vals[1][0] and vals[0][3] == vals[1][3])
        print("-" * 68)
        if iguais:
            print("  [PROVA 2 OK] As duas APIs independentes deram o MESMO valor.")
        else:
            print("  [PROVA 2 FALHOU] As APIs discordaram - investigar.")
    else:
        print("  [PROVA 2] Nao deu para cruzar (uma API nao respondeu).")

    # PROVA 1: bate com o que voce ja sabia?
    if esperado is not None and vals:
        saldo_real, _, _, txs_real = vals[0]
        ok_saldo = (saldo_real == esperado["saldo"])
        ok_txs = (txs_real == esperado["txs"])
        print("-" * 68)
        print("  Voce ja sabia de antemao: saldo={}  txs={}".format(
            sats_btc(esperado["saldo"]), esperado["txs"]))
        if ok_saldo and ok_txs:
            print("  [PROVA 1 OK] O script retornou EXATAMENTE o que voce ja sabia.")
        else:
            print("  [PROVA 1 ATENCAO] saldo_ok={}  txs_ok={}".format(ok_saldo, ok_txs))

    return resultados


def main():
    print("#" * 68)
    print("# VERIFICACAO DA CONSULTA DE SALDO")
    print("# Objetivo: provar que a consulta realmente le a blockchain,")
    print("# e nao inventa nem retorna zero sempre.")
    print("#" * 68)

    # ---- PROVA 1a: o SEU endereco (voce ja conhece os numeros) ----
    testa_endereco(
        "TESTE 1: Seu endereco (voce ja conhece o resultado por fora)",
        "bc1qhufw98l6k8nxa95mha63hssqxn5jh4g88yk0cw",
        esperado={"saldo": 0, "txs": 2},   # 0 de saldo agora, 2 transacoes (entrou e saiu)
    )

    # ---- PROVA 1b: endereco genesis do Bitcoin (saldo publico, nao-zero) ----
    testa_endereco(
        "TESTE 2: Endereco genesis do Bitcoin (saldo publico, tem que ser > 0)",
        "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa",
    )

    # ---- PROVA 1c: endereco novo que nunca foi usado (tem que dar 0 / 0) ----
    novo = endereco_novo_nunca_usado()
    testa_endereco(
        "TESTE 3: Endereco recem-criado, nunca usado (tem que dar 0 saldo e 0 txs)",
        novo,
        esperado={"saldo": 0, "txs": 0},
    )

    print("\n" + "#" * 68)
    print("# CONCLUSAO")
    print("#   Se o TESTE 1 bateu com o que voce ja sabia (0 saldo, 2 txs),")
    print("#   o TESTE 2 mostrou saldo > 0 no genesis,")
    print("#   o TESTE 3 deu 0/0 no endereco novo,")
    print("#   e as duas APIs concordaram em todos,")
    print("#   entao a consulta de saldo esta REAL e CORRETA.")
    print("#" * 68)


if __name__ == "__main__":
    main()
