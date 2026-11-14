#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
check_seed.py - Valida UMA seed e consulta o saldo da carteira (Bitcoin).

O que faz, em ordem:
  1) VALIDA a frase em dois padroes independentes:
       - BIP39  (checksum matematico embutido na propria frase)
       - Electrum (HMAC-SHA512 com a chave "Seed version")
  2) Conforme o formato detectado, DERIVA os enderecos publicos (tudo OFFLINE;
     a seed nunca sai da sua maquina).
  3) CONSULTA cada endereco no explorer publico mempool.space:
       - "existe / ja foi usada"  = algum endereco tem historico de transacao
       - "saldo atual"            = soma de (recebido - gasto) dos enderecos
  4) Mede e imprime o TEMPO gasto.

Uso:
    pip install bip-utils requests
    python check_seed.py                      # usa a seed de teste abaixo
    python check_seed.py "palavra1 palavra2 ... palavra12"

Observacoes de desempenho:
    - A validacao e instantanea (matematica local, microssegundos).
    - A consulta de saldo depende da rede. Cada endereco = 1 requisicao.
      O mempool.space gratis limita rajadas; por isso existe o GAP abaixo:
      o scan para depois de GAP enderecos vazios seguidos em cada "ramo".
      GAP menor = mais rapido e menos completo; GAP maior = mais lento e completo.
"""

import sys
import time
import hmac
import hashlib
import unicodedata

import requests
from bip_utils import (
    Bip39MnemonicValidator,
    Bip32Slip10Secp256k1, P2WPKHAddrEncoder, P2PKHAddrEncoder,
    Bip44, Bip44Coins, Bip44Changes,
    Bip49, Bip49Coins,
    Bip84, Bip84Coins,
)

# ----------------------------------------------------------------------
# Seed de teste (troque pela sua, ou passe como argumento na linha de comando)
SEED_PADRAO = "hybrid divorce theory mandate hidden trophy adjust tribe unusual cruise tuna crop"

GAP = 8            # enderecos vazios seguidos ate parar cada ramo (8 = rapido; 20 = rigoroso)
MAX_INDEX = 50     # teto de seguranca por ramo
API = "https://mempool.space/api/address/{}"
HEADERS = {"User-Agent": "check-seed/1.0"}
# ----------------------------------------------------------------------


def norm(s: str) -> str:
    """Normalizacao de texto (NFKD, minusculas, espacos) usada pelo Electrum."""
    s = unicodedata.normalize("NFKD", s).lower()
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(s.split())


# ======================= 1) VALIDACAO =================================

def valida_bip39(frase: str) -> bool:
    """True se a frase for uma seed BIP39 valida (checksum bate)."""
    try:
        return Bip39MnemonicValidator().IsValid(frase)
    except Exception:
        return False


def tipo_electrum(frase: str):
    """
    Retorna o tipo de seed Electrum ('segwit'/'standard'/'2fa'/'2fa_segwit')
    ou None. Electrum NAO usa BIP39: a frase e valida se o HMAC-SHA512 com a
    chave 'Seed version' comecar com um prefixo conhecido.
    """
    h = hmac.new(b"Seed version", norm(frase).encode("utf-8"), hashlib.sha512).hexdigest()
    prefixos = {"100": "segwit", "01": "standard", "101": "2fa", "102": "2fa_segwit"}
    for p, nome in prefixos.items():
        if h.startswith(p):
            return nome, h[:6]
    return None, h[:6]


# ======================= 2) DERIVACAO ================================

def addrs_electrum_segwit(frase, change, i):
    root = _electrum_root(frase)
    node = root.DerivePath("0'/{}/{}".format(change, i))
    return P2WPKHAddrEncoder.EncodeKey(node.PublicKey().KeyObject(), hrp="bc", wit_ver=0)


def addrs_electrum_legacy(frase, change, i):
    root = _electrum_root(frase)
    node = root.DerivePath("{}/{}".format(change, i))
    return P2PKHAddrEncoder.EncodeKey(node.PublicKey().KeyObject(), net_ver=b"\x00")


_ELEC_CACHE = {}
def _electrum_root(frase):
    if frase not in _ELEC_CACHE:
        seed = hashlib.pbkdf2_hmac("sha512", norm(frase).encode("utf-8"), b"electrum", 2048)
        _ELEC_CACHE[frase] = Bip32Slip10Secp256k1.FromSeed(seed)
    return _ELEC_CACHE[frase]


def monta_ramos_bip39(frase):
    """Para seed BIP39: retorna ramos (nome, funcao_endereco) de BIP84/49/44."""
    from bip_utils import Bip39SeedGenerator
    seed = Bip39SeedGenerator(frase).Generate()
    ramos = []
    for nome, cls, coin in [("BIP84 bc1", Bip84, Bip84Coins.BITCOIN),
                            ("BIP49 3...", Bip49, Bip49Coins.BITCOIN),
                            ("BIP44 1...", Bip44, Bip44Coins.BITCOIN)]:
        acct = cls.FromSeed(seed, coin).Purpose().Coin().Account(0)
        ext = acct.Change(Bip44Changes.CHAIN_EXT)
        chg = acct.Change(Bip44Changes.CHAIN_INT)
        ramos.append((nome + " recv", lambda i, n=ext: n.AddressIndex(i).PublicKey().ToAddress()))
        ramos.append((nome + " chg",  lambda i, n=chg: n.AddressIndex(i).PublicKey().ToAddress()))
    return ramos


# ======================= 3) CONSULTA DE SALDO ========================

def saldo_endereco(addr):
    """Consulta 1 endereco. Retorna (saldo_sats, recebido_sats, n_transacoes)."""
    for tentativa in range(5):
        try:
            r = requests.get(API.format(addr), headers=HEADERS, timeout=20)
            if r.status_code == 429:          # limite de requisicoes: espera e repete
                time.sleep(2 * (tentativa + 1))
                continue
            r.raise_for_status()
            d = r.json()
            cs = d.get("chain_stats", {})
            ms = d.get("mempool_stats", {})
            recebido = cs.get("funded_txo_sum", 0) + ms.get("funded_txo_sum", 0)
            gasto = cs.get("spent_txo_sum", 0) + ms.get("spent_txo_sum", 0)
            ntx = cs.get("tx_count", 0) + ms.get("tx_count", 0)
            return recebido - gasto, recebido, ntx
        except Exception:
            if tentativa == 4:
                return None, 0, 0
            time.sleep(1.5 * (tentativa + 1))
    return None, 0, 0


def escaneia_ramo(nome, func_endereco, gap, max_index, stats):
    """Varre um ramo (ex.: recebimento de um padrao) ate GAP vazios seguidos."""
    vazios = 0
    for i in range(max_index):
        addr = func_endereco(i)
        saldo, recebido, ntx = saldo_endereco(addr)
        stats["chamadas"] += 1
        time.sleep(0.1)                        # educado com a API
        if saldo is None:
            print("    [{} #{}] {}  ERRO na consulta".format(nome, i, addr))
            vazios += 1
        else:
            stats["saldo"] += saldo
            if ntx == 0 and saldo == 0:
                vazios += 1
            else:
                vazios = 0
                stats["usada"] = True
                if saldo > 0:
                    stats["com_saldo"].append((nome, i, addr, saldo))
                print("    [{} #{}] {}  saldo={} sats  recebido={} sats  txs={}".format(
                    nome, i, addr, saldo, recebido, ntx))
        if vazios >= gap:
            break


# ============================= MAIN ==================================

def main():
    frase = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else SEED_PADRAO
    frase = " ".join(frase.split())
    palavras = frase.split()

    print("=" * 60)
    print("Seed ({} palavras): {}".format(len(palavras), frase))
    print("=" * 60)

    # ---------- 1) VALIDACAO ----------
    t_val = time.perf_counter()
    eh_bip39 = valida_bip39(frase)
    tipo_elec, hmac_prefix = tipo_electrum(frase)
    dt_val = time.perf_counter() - t_val

    print("\n[1] VALIDACAO  (tempo: {:.4f} ms)".format(dt_val * 1000))
    print("    BIP39 (checksum)      : {}".format("VALIDA" if eh_bip39 else "invalida"))
    print("    Electrum (Seed ver.)  : {}  [hmac {}...]".format(
        tipo_elec if tipo_elec else "invalida", hmac_prefix))

    if not eh_bip39 and not tipo_elec:
        print("\n>> A frase NAO e valida em nenhum padrao. Nao existe carteira. Fim.")
        return

    # ---------- 2) + 3) DERIVACAO E SALDO ----------
    stats = {"saldo": 0, "chamadas": 0, "usada": False, "com_saldo": []}
    t_bal = time.perf_counter()

    print("\n[2+3] DERIVACAO E CONSULTA DE SALDO")
    if tipo_elec == "segwit":
        print("    Formato: Electrum SegWit (m/0'/c/i, enderecos bc1...)")
        print("    1o endereco de recebimento:", addrs_electrum_segwit(frase, 0, 0))
        escaneia_ramo("ElecSegwit recv", lambda i: addrs_electrum_segwit(frase, 0, i), GAP, MAX_INDEX, stats)
        escaneia_ramo("ElecSegwit chg",  lambda i: addrs_electrum_segwit(frase, 1, i), GAP, MAX_INDEX, stats)
    elif tipo_elec in ("standard", "2fa"):
        print("    Formato: Electrum Legacy (m/c/i, enderecos 1...)")
        print("    1o endereco de recebimento:", addrs_electrum_legacy(frase, 0, 0))
        escaneia_ramo("ElecLegacy recv", lambda i: addrs_electrum_legacy(frase, 0, i), GAP, MAX_INDEX, stats)
        escaneia_ramo("ElecLegacy chg",  lambda i: addrs_electrum_legacy(frase, 1, i), GAP, MAX_INDEX, stats)
    elif eh_bip39:
        print("    Formato: BIP39 (testando BIP84/49/44)")
        for nome, func in monta_ramos_bip39(frase):
            escaneia_ramo(nome, func, GAP, MAX_INDEX, stats)

    dt_bal = time.perf_counter() - t_bal

    # ---------- RESULTADO ----------
    print("\n" + "=" * 60)
    print("RESULTADO")
    print("    Carteira existe / ja foi usada : {}".format("SIM" if stats["usada"] else "NAO (nunca usada)"))
    if stats["com_saldo"]:
        print("    !! ENDERECOS COM SALDO ATUAL:")
        for nome, i, addr, saldo in stats["com_saldo"]:
            print("       {} #{}  {}  = {} sats".format(nome, i, addr, saldo))
    print("    SALDO ATUAL : {} sats = {:.8f} BTC".format(stats["saldo"], stats["saldo"] / 1e8))
    print("-" * 60)
    print("    Consultas a API      : {}".format(stats["chamadas"]))
    print("    Tempo validacao      : {:.4f} ms".format(dt_val * 1000))
    print("    Tempo consulta saldo : {:.2f} s".format(dt_bal))
    print("    Tempo TOTAL          : {:.2f} s".format(dt_val + dt_bal))
    print("=" * 60)


if __name__ == "__main__":
    main()
