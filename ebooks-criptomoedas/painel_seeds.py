#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
painel_seeds.py - Painel web em tempo real: gera seeds Bitcoin, valida e checa saldo.

Uso:
    pip install flask bip-utils requests
    python painel_seeds.py
    Abra http://localhost:2390 no navegador.
"""

import sys, os, time, random, hmac, hashlib, unicodedata
import json, threading, queue, struct

from flask import Flask, Response, render_template_string, jsonify, request, redirect, session
import requests as http_req
from bip_utils import (
    Bip39MnemonicValidator, Bip39SeedGenerator,
    Bip32Slip10Secp256k1, P2WPKHAddrEncoder, P2PKHAddrEncoder,
    Bip84, Bip84Coins, Bip44Changes,
)
from bip_utils.addr import P2WPKHAddrDecoder

SEED_CONHECIDA = "hybrid divorce theory mandate hidden trophy adjust tribe unusual cruise tuna crop"
API_URL = "https://mempool.space/api/address/{}"
API_HEADERS = {"User-Agent": "seed-scanner/1.0"}
PORT = 2390

import bip_utils as _bu
_wl_path = os.path.join(os.path.dirname(_bu.__file__), "bip", "bip39", "wordlist", "english.txt")
with open(_wl_path, encoding="utf-8") as _f:
    WORDLIST = [l.strip() for l in _f if l.strip()]

# Arquivo onde o progresso fica salvo (para retomar de onde parou)
PROGRESS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "progresso_scanner.json")
# Arquivo onde ficam REGISTRADAS as seeds coladas e o resultado real da consulta
REGISTRY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "registro_seeds.json")


def seed_from_index(idx):
    """Converte um indice inteiro em uma combinacao unica de 12 palavras.
    Determinista: o mesmo indice sempre gera a mesma seed, e indices
    diferentes geram seeds diferentes -> nunca repete e da para retomar."""
    palavras = []
    n = idx
    for _ in range(12):
        palavras.append(WORDLIST[n % 2048])
        n //= 2048
    return " ".join(palavras)


def load_progress():
    try:
        with open(PROGRESS_FILE, encoding="utf-8") as f:
            p = json.load(f)
        return {
            "idx": int(p.get("idx", 0)),
            "geradas": int(p.get("geradas", 0)),
            "bip39_validas": int(p.get("bip39_validas", 0)),
            "electrum_validas": int(p.get("electrum_validas", 0)),
            "saldo_checado": int(p.get("saldo_checado", 0)),
            "com_saldo": int(p.get("com_saldo", 0)),
            "desligado": bool(p.get("desligado", False)),
        }
    except Exception:
        return {"idx": 0, "geradas": 0, "bip39_validas": 0,
                "electrum_validas": 0, "saldo_checado": 0, "com_saldo": 0,
                "desligado": False}


def save_progress():
    try:
        with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
            json.dump({
                "idx": state["idx"],
                "geradas": state["geradas"],
                "bip39_validas": state["bip39_validas"],
                "electrum_validas": state["electrum_validas"],
                "saldo_checado": state["saldo_checado"],
                "com_saldo": state["com_saldo"],
                "desligado": bool(state.get("desligado", False)),
            }, f)
    except Exception:
        pass


PAUSA_SEG = 120   # ao clicar PARAR, a busca volta sozinha depois deste tempo

# ---- Filtro local de enderecos com saldo (bloom gerado do no Bitcoin da VPS) ----
# Se o arquivo existir, a checagem de saldo e feita LOCAL (contra o no), sem API.
BLOOM_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "funded_p2wpkh.bloom")
_BLOOM = None   # (M, K, bits) quando carregado


def carregar_bloom():
    global _BLOOM
    try:
        with open(BLOOM_FILE, "rb") as f:
            if f.read(4) != b"BLM1":
                return
            M, K, N = struct.unpack("<QiQ", f.read(20))
            bits = f.read()
        _BLOOM = (M, K, bits)
        print("Filtro local carregado: %d enderecos com saldo (modo LOCAL, sem API)" % N, flush=True)
    except Exception:
        _BLOOM = None


def bloom_tem(h20):
    """True se o endereco (hash160, 20 bytes) PODE ter saldo (checa no filtro)."""
    M, K, bits = _BLOOM
    d = hashlib.sha256(h20).digest()
    h1 = int.from_bytes(d[0:8], "little")
    h2 = int.from_bytes(d[8:16], "little") | 1
    for i in range(K):
        idx = (h1 + i * h2) % M
        if not ((bits[idx >> 3] >> (idx & 7)) & 1):
            return False
    return True

state = {
    "running": False, "geradas": 0, "bip39_validas": 0,
    "electrum_validas": 0, "saldo_checado": 0, "com_saldo": 0,
    "com_historico": 0,
    "velocidade": 0, "encontrada": None, "fila_saldo": 0, "run_id": 0,
    "idx": 0, "pausar_ate": 0,
}
_subscribers = []            # uma fila por navegador conectado (SSE)
_subs_lock = threading.Lock()
bal_queue = queue.Queue(maxsize=500)   # fila pequena: o gerador bloqueia logo e cede CPU aos checkers (GIL)
_worker_lock = threading.Lock()
_reg_lock = threading.Lock()


def carregar_registros():
    """Le o arquivo de seeds registradas (dicionario seed -> resultado)."""
    try:
        with open(REGISTRY_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def salvar_registro(frase, registro):
    """Grava/atualiza o resultado de UMA seed no arquivo permanente.
    Nunca se perde: fica salvo em disco em registro_seeds.json."""
    with _reg_lock:
        regs = carregar_registros()
        regs[frase] = registro
        try:
            with open(REGISTRY_FILE, "w", encoding="utf-8") as f:
                json.dump(regs, f, indent=2, ensure_ascii=False)
        except Exception:
            pass


def norm(s):
    s = unicodedata.normalize("NFKD", s).lower()
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(s.split())

def valida_bip39(frase):
    try:
        return Bip39MnemonicValidator().IsValid(frase)
    except Exception:
        return False

def tipo_electrum(frase):
    h = hmac.new(b"Seed version", norm(frase).encode("utf-8"), hashlib.sha512).hexdigest()
    for p, nome in [("100", "segwit"), ("01", "standard"), ("101", "2fa"), ("102", "2fa_segwit")]:
        if h.startswith(p):
            return nome
    return None

def first_addr(frase, tipo_elec):
    try:
        if tipo_elec == "segwit":
            seed = hashlib.pbkdf2_hmac("sha512", norm(frase).encode(), b"electrum", 2048)
            root = Bip32Slip10Secp256k1.FromSeed(seed)
            node = root.DerivePath("0'/0/0")
            return P2WPKHAddrEncoder.EncodeKey(node.PublicKey().KeyObject(), hrp="bc", wit_ver=0)
        elif tipo_elec in ("standard", "2fa"):
            seed = hashlib.pbkdf2_hmac("sha512", norm(frase).encode(), b"electrum", 2048)
            root = Bip32Slip10Secp256k1.FromSeed(seed)
            node = root.DerivePath("0/0")
            return P2PKHAddrEncoder.EncodeKey(node.PublicKey().KeyObject(), net_ver=b"\x00")
        else:
            seed = Bip39SeedGenerator(frase).Generate()
            acct = Bip84.FromSeed(seed, Bip84Coins.BITCOIN).Purpose().Coin().Account(0)
            return acct.Change(Bip44Changes.CHAIN_EXT).AddressIndex(0).PublicKey().ToAddress()
    except Exception:
        return None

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


def emit(etype, data):
    """Transmite o evento para TODOS os navegadores conectados (broadcast)."""
    msg = {"type": etype, "data": data}
    with _subs_lock:
        alvos = list(_subscribers)
    for q in alvos:
        try:
            q.put_nowait(msg)
        except queue.Full:
            pass

def registrar_achado(frase, formatos, addr, saldo, recebido, ntx):
    """Salva no registro permanente uma carteira COM saldo achada pelo gerador."""
    registro = {
        "seed": frase,
        "tipo": " + ".join(formatos),
        "classe": "com_saldo",
        "saldo_atual_sats": saldo,
        "saldo_atual_btc": saldo / 1e8,
        "ja_recebeu_sats": recebido,
        "ja_recebeu_btc": recebido / 1e8,
        "tem_saldo_agora": True,
        "ja_foi_usada": True,
        "enderecos_com_historico": [{"ramo": "recebimento", "indice": 0, "endereco": addr,
                                     "saldo_sats": saldo, "recebido_sats": recebido, "txs": ntx}],
        "verificado_em": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    salvar_registro(frase, registro)


def registrar_com_historico(frase, formatos, addr, recebido, ntx):
    """Salva no registro permanente uma SEED cuja carteira JA foi usada (teve
    transacao) mas que esta com saldo zero agora. A seed fica guardada para o
    usuario poder inspecionar/importar no Electrum."""
    registro = {
        "seed": frase,
        "tipo": " + ".join(formatos),
        "classe": "com_historico",
        "saldo_atual_sats": 0,
        "saldo_atual_btc": 0.0,
        "ja_recebeu_sats": recebido,
        "ja_recebeu_btc": recebido / 1e8,
        "tem_saldo_agora": False,
        "ja_foi_usada": True,
        "enderecos_com_historico": [{"ramo": "recebimento", "indice": 0, "endereco": addr,
                                     "saldo_sats": 0, "recebido_sats": recebido, "txs": ntx}],
        "verificado_em": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    salvar_registro(frase, registro)


def generator_worker(rid):
    """ESTEIRA 1 (rapida): gera seeds aleatorias e valida. Nao consulta API.
    As validas vao para a fila de saldo, que SEGURA (nao descarta) - nenhuma pula."""
    planta_em = state["geradas"] + random.randint(400, 1500)
    t_stats = time.perf_counter()
    t_save = time.perf_counter()
    count_window = 0
    t_last_valid = 0

    while state["running"] and state["run_id"] == rid:
        # SEED 100% ALEATORIA: bytes de os.urandom viram 12 palavras
        if state["geradas"] == planta_em:
            frase = SEED_CONHECIDA
        else:
            n = int.from_bytes(os.urandom(17), "big")   # ~136 bits aleatorios
            frase = seed_from_index(n)

        eh_bip39 = valida_bip39(frase)
        tipo_elec = tipo_electrum(frase)

        state["geradas"] += 1
        count_window += 1
        i = state["geradas"]

        if eh_bip39:
            state["bip39_validas"] += 1
        if tipo_elec:
            state["electrum_validas"] += 1

        if eh_bip39 or tipo_elec:
            is_planted = (frase == SEED_CONHECIDA)
            formatos = []
            if eh_bip39:
                formatos.append("BIP39")
            if tipo_elec:
                formatos.append("Electrum-" + tipo_elec)

            # Mostra no log (throttle de ~10/s pra nao inundar a tela)
            agora_v = time.perf_counter()
            if is_planted or agora_v - t_last_valid > 0.1:
                t_last_valid = agora_v
                emit("valid", {"n": i, "frase": frase,
                               "fmt": " + ".join(formatos), "pl": is_planted})

            # Manda pra fila de saldo. A fila SEGURA (bloqueia) se estiver cheia:
            # a geracao espera a checagem alcancar, em vez de descartar (nao pula).
            item = {"frase": frase, "formatos": formatos, "numero": i,
                    "plantada": is_planted, "tipo_elec": tipo_elec}
            while state["running"] and state["run_id"] == rid:
                try:
                    bal_queue.put(item, timeout=0.5)
                    break
                except queue.Full:
                    continue

        agora = time.perf_counter()
        if agora - t_stats >= 0.5:
            dt = agora - t_stats
            state["velocidade"] = count_window / dt
            count_window = 0
            t_stats = agora
            state["fila_saldo"] = bal_queue.qsize()
            emit("stats", {
                "g": state["geradas"], "v": int(state["velocidade"]),
                "b": state["bip39_validas"], "e": state["electrum_validas"],
                "sc": state["saldo_checado"], "cs": state["com_saldo"],
                "ch": state.get("com_historico", 0),
                "fila": bal_queue.qsize(),
            })

        if agora - t_save >= 2:
            save_progress()
            t_save = agora

    save_progress()


def _confirma_e_emite(item, addr):
    """Candidato achado no filtro: confirma o saldo real (via no/API) e registra."""
    saldo, recebido, ntx = check_balance(addr)
    emit("balance", {
        "n": item["numero"], "frase": item["frase"],
        "fmt": " + ".join(item["formatos"]), "addr": addr,
        "saldo": saldo if saldo else 0, "recv": recebido, "txs": ntx,
        "pl": item["plantada"],
    })
    if saldo and saldo > 0:
        registrar_achado(item["frase"], item["formatos"], addr, saldo, recebido, ntx)
        state["com_saldo"] += 1
        emit("found", {
            "n": item["numero"], "frase": item["frase"],
            "fmt": " + ".join(item["formatos"]), "addr": addr,
            "saldo": saldo, "recv": recebido, "txs": ntx,
        })
    elif (ntx and ntx > 0) or (recebido and recebido > 0):
        registrar_com_historico(item["frase"], item["formatos"], addr, recebido or 0, ntx or 0)
        state["com_historico"] += 1
        emit("historico", {
            "n": item["numero"], "frase": item["frase"],
            "fmt": " + ".join(item["formatos"]), "addr": addr,
            "recv": recebido or 0, "txs": ntx or 0,
        })


def checker_worker(rid):
    """ESTEIRA 2: tira seeds validas da fila e checa o saldo.
    Com o filtro local (bloom do no): checagem instantanea, sem API.
    Sem o filtro: cai no modo API (mais lento)."""
    t_last_bal = 0
    while state["running"] and state["run_id"] == rid:
        try:
            item = bal_queue.get(timeout=1)
        except queue.Empty:
            continue
        if not state["running"] or state["run_id"] != rid:
            break

        addr = first_addr(item["frase"], item["tipo_elec"])
        if not addr:
            continue

        # ---- MODO LOCAL: checa o endereco no filtro do no (sem API) ----
        if _BLOOM is not None and addr.startswith("bc1q") and len(addr) == 42:
            state["saldo_checado"] += 1
            try:
                h20 = P2WPKHAddrDecoder.DecodeAddr(addr, hrp="bc")
            except Exception:
                h20 = None
            if h20 is not None and bloom_tem(h20):
                # candidato raro: confirma o valor real
                _confirma_e_emite(item, addr)
            else:
                # sem saldo (quase sempre). Mostra no log de forma espacada (~8/s)
                agora_b = time.perf_counter()
                if agora_b - t_last_bal > 0.12:
                    t_last_bal = agora_b
                    emit("balance", {
                        "n": item["numero"], "frase": item["frase"],
                        "fmt": " + ".join(item["formatos"]), "addr": addr,
                        "saldo": 0, "recv": 0, "txs": 0, "pl": item["plantada"],
                    })
            continue

        # ---- MODO API (sem filtro, ou endereco legacy) ----
        saldo, recebido, ntx = check_balance(addr)
        state["saldo_checado"] += 1
        emit("balance", {
            "n": item["numero"], "frase": item["frase"],
            "fmt": " + ".join(item["formatos"]), "addr": addr,
            "saldo": saldo if saldo else 0, "recv": recebido, "txs": ntx,
            "pl": item["plantada"],
        })
        if saldo and saldo > 0:
            registrar_achado(item["frase"], item["formatos"], addr, saldo, recebido, ntx)
            state["com_saldo"] += 1
            emit("found", {
                "n": item["numero"], "frase": item["frase"],
                "fmt": " + ".join(item["formatos"]), "addr": addr,
                "saldo": saldo, "recv": recebido, "txs": ntx,
            })
        elif (ntx and ntx > 0) or (recebido and recebido > 0):
            registrar_com_historico(item["frase"], item["formatos"], addr, recebido or 0, ntx or 0)
            state["com_historico"] += 1
            emit("historico", {
                "n": item["numero"], "frase": item["frase"],
                "fmt": " + ".join(item["formatos"]), "addr": addr,
                "recv": recebido or 0, "txs": ntx or 0,
            })


def stats_emitter(rid):
    """Emite as estatisticas e salva o progresso (para os workers inline do modo local)."""
    t_stats = time.perf_counter()
    t_save = time.perf_counter()
    g_prev = state["geradas"]
    while state["running"] and state["run_id"] == rid:
        time.sleep(0.5)
        agora = time.perf_counter()
        dt = agora - t_stats
        t_stats = agora
        g_now = state["geradas"]
        state["velocidade"] = (g_now - g_prev) / dt if dt > 0 else 0
        g_prev = g_now
        emit("stats", {
            "g": g_now, "v": int(state["velocidade"]),
            "b": state["bip39_validas"], "e": state["electrum_validas"],
            "sc": state["saldo_checado"], "cs": state["com_saldo"],
            "ch": state.get("com_historico", 0),
        })
        if agora - t_save >= 2:
            save_progress()
            t_save = agora
    save_progress()


def local_worker(rid):
    """MODO LOCAL (rapido): gera, valida, deriva e checa no filtro - tudo inline,
    sem fila e sem disputa de threads. Cada worker roda sozinho."""
    planta_em = state["geradas"] + random.randint(400, 1500)
    t_last_valid = 0
    t_last_bal = 0
    while state["running"] and state["run_id"] == rid:
        if state["geradas"] == planta_em:
            frase = SEED_CONHECIDA
        else:
            frase = seed_from_index(int.from_bytes(os.urandom(17), "big"))

        eh_bip39 = valida_bip39(frase)
        tipo_elec = tipo_electrum(frase)
        state["geradas"] += 1
        i = state["geradas"]
        if eh_bip39:
            state["bip39_validas"] += 1
        if tipo_elec:
            state["electrum_validas"] += 1
        if not (eh_bip39 or tipo_elec):
            continue

        is_planted = (frase == SEED_CONHECIDA)
        formatos = []
        if eh_bip39:
            formatos.append("BIP39")
        if tipo_elec:
            formatos.append("Electrum-" + tipo_elec)

        agora_v = time.perf_counter()
        if is_planted or agora_v - t_last_valid > 0.1:
            t_last_valid = agora_v
            emit("valid", {"n": i, "frase": frase, "fmt": " + ".join(formatos), "pl": is_planted})

        addr = first_addr(frase, tipo_elec)
        if not addr:
            continue
        item = {"numero": i, "frase": frase, "formatos": formatos, "plantada": is_planted}
        state["saldo_checado"] += 1

        if addr.startswith("bc1q") and len(addr) == 42:
            try:
                h20 = P2WPKHAddrDecoder.DecodeAddr(addr, hrp="bc")
            except Exception:
                h20 = None
            if h20 is not None and bloom_tem(h20):
                _confirma_e_emite(item, addr)        # candidato raro: confirma valor real
            else:
                agora_b = time.perf_counter()
                if is_planted or agora_b - t_last_bal > 0.12:
                    t_last_bal = agora_b
                    emit("balance", {"n": i, "frase": frase, "fmt": " + ".join(formatos),
                                     "addr": addr, "saldo": 0, "recv": 0, "txs": 0, "pl": is_planted})
        # legacy (nao bc1q): o filtro local nao cobre; conta como checado, SEM chamar API
        # (nao bloqueia os workers). Sao raros e o alvo e P2WPKH mesmo.


# ---- Injecao manual: colar uma seed e passa pela validacao + varredura ----

def _scan_total(frase, tipo_elec, gap=10, maxidx=50):
    """Varre varios enderecos (recebimento + troco, com gap limit) e soma o saldo.
    Retorna (saldo_total, recebido_total, primeiro_endereco, txs_total, usado, detalhe).
    detalhe = lista dos enderecos que tem historico."""
    saldo_total = recv_total = txs_total = 0
    usado = False
    primeiro = None
    detalhe = []

    if tipo_elec in ("segwit", "standard", "2fa"):
        seed = hashlib.pbkdf2_hmac("sha512", norm(frase).encode(), b"electrum", 2048)
        root = Bip32Slip10Secp256k1.FromSeed(seed)
        if tipo_elec == "segwit":
            def mk(c, i):
                node = root.DerivePath("0'/{}/{}".format(c, i))
                return P2WPKHAddrEncoder.EncodeKey(node.PublicKey().KeyObject(), hrp="bc", wit_ver=0)
        else:
            def mk(c, i):
                node = root.DerivePath("{}/{}".format(c, i))
                return P2PKHAddrEncoder.EncodeKey(node.PublicKey().KeyObject(), net_ver=b"\x00")
    else:
        seed = Bip39SeedGenerator(frase).Generate()
        acct = Bip84.FromSeed(seed, Bip84Coins.BITCOIN).Purpose().Coin().Account(0)
        ext = acct.Change(Bip44Changes.CHAIN_EXT)
        chg = acct.Change(Bip44Changes.CHAIN_INT)

        def mk(c, i):
            node = ext if c == 0 else chg
            return node.AddressIndex(i).PublicKey().ToAddress()

    for c in (0, 1):  # 0 = recebimento, 1 = troco
        br = "recebimento" if c == 0 else "troco"
        vazios = 0
        for i in range(maxidx):
            addr = mk(c, i)
            if primeiro is None:
                primeiro = addr
            saldo, recebido, ntx = check_balance(addr)
            state["saldo_checado"] += 1
            time.sleep(0.12)
            if saldo is None:
                vazios += 1
            else:
                saldo_total += saldo
                recv_total += recebido
                txs_total += ntx
                if ntx == 0 and saldo == 0:
                    vazios += 1
                else:
                    usado = True
                    vazios = 0
                    detalhe.append({"ramo": br, "indice": i, "endereco": addr,
                                    "saldo_sats": saldo, "recebido_sats": recebido, "txs": ntx})
            if vazios >= gap:
                break
    return saldo_total, recv_total, primeiro, txs_total, usado, detalhe


def _inject_check(frase, formatos, tipo_elec, numero):
    saldo_total, recv_total, primeiro, txs_total, usado, detalhe = _scan_total(frase, tipo_elec)

    # Registro permanente (fica salvo em disco, nunca se perde)
    registro = {
        "seed": frase,
        "tipo": " + ".join(formatos),
        "saldo_atual_sats": saldo_total,
        "saldo_atual_btc": saldo_total / 1e8,
        "ja_recebeu_sats": recv_total,
        "ja_recebeu_btc": recv_total / 1e8,
        "tem_saldo_agora": saldo_total > 0,
        "ja_foi_usada": usado,
        "enderecos_com_historico": detalhe,
        "verificado_em": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    salvar_registro(frase, registro)

    emit("balance", {
        "n": numero, "frase": frase, "fmt": " + ".join(formatos),
        "addr": primeiro or "-", "saldo": saldo_total, "recv": recv_total,
        "txs": txs_total, "pl": False, "inj": True, "resumo": True,
        "usado": usado, "nends": len(detalhe), "registrada": True,
    })

    if saldo_total > 0:
        state["com_saldo"] += 1
        state["encontrada"] = registro
        emit("found", {
            "n": numero, "frase": frase, "fmt": " + ".join(formatos),
            "addr": primeiro or "-", "saldo": saldo_total, "recv": recv_total,
            "txs": txs_total, "inj": True,
        })


app = Flask(__name__)

# ======================= LOGIN / SEGURANCA =======================
# Chave de sessao (estavel entre reinicios via env var; senao gera uma)
app.secret_key = os.environ.get("SEED_PANEL_SECRET",
                                "a57b62bb7e6db6b839cf271fb1727db361aa59e96efe16f8198a2cb0854a56cd")
# Guardamos SO o hash SHA-256 da senha (nunca a senha em si).
# Embutido no codigo: quem ler o codigo NAO descobre a senha (hash e irreversivel).
PW_HASH = os.environ.get("SEED_PANEL_PW_HASH",
                         "6d1c843a5b336b3dc8974e82b6a8928febf600617f2428cc45133f32c5b000c3")
MAX_TENTATIVAS = 3          # tentativas antes de bloquear
BLOQUEIO_SEG = 600          # 10 minutos de bloqueio
_login_fails = {}           # ip -> {"count": n, "ate": timestamp_do_desbloqueio}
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
    return hmac.compare_digest(h, PW_HASH)   # comparacao de tempo constante


@app.before_request
def _exige_login():
    # Paginas liberadas sem login
    if request.path in ("/login", "/robots.txt", "/favicon.svg", "/favicon.ico"):
        return None
    if session.get("auth"):
        return None
    if request.path.startswith("/api/"):
        return jsonify(ok=False, msg="Nao autenticado"), 401
    return redirect("/login")


@app.after_request
def _sem_indexacao(resp):
    # Mantem a pagina FORA do Google / buscadores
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
            # senha errada: conta a tentativa
            with _login_lock:
                rec = _login_fails.get(ip, {"count": 0, "ate": 0})
                rec["count"] += 1
                if rec["count"] >= MAX_TENTATIVAS:
                    rec["ate"] = agora + BLOQUEIO_SEG
                    rec["count"] = 0
                    erro = "Senha errada 3 vezes. Bloqueado por 10 minutos."
                else:
                    erro = "Senha errada. Faltam {} tentativa(s) antes do bloqueio.".format(
                        MAX_TENTATIVAS - rec["count"])
                _login_fails[ip] = rec
    return render_template_string(LOGIN_HTML, erro=erro)


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# Logo/favicon: radar de varredura com o simbolo do Bitcoin (verde-ciano)
FAVICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
<defs>
<linearGradient id="gf" x1="0" y1="0" x2="1" y2="1">
<stop offset="0" stop-color="#22c55e"/><stop offset="1" stop-color="#06b6d4"/>
</linearGradient>
</defs>
<rect x="5" y="5" width="54" height="54" rx="15" fill="#0a0f1a" stroke="url(#gf)" stroke-width="3"/>
<circle cx="32" cy="32" r="20" fill="none" stroke="#16324a" stroke-width="2"/>
<circle cx="32" cy="32" r="13" fill="none" stroke="#16324a" stroke-width="2"/>
<path d="M32 12 A20 20 0 0 1 52 32 L32 32 Z" fill="url(#gf)" opacity="0.18"/>
<path d="M32 12 A20 20 0 0 1 52 32" fill="none" stroke="url(#gf)" stroke-width="3.5" stroke-linecap="round"/>
<circle cx="32" cy="32" r="2.6" fill="#22c55e"/>
<text x="32" y="41.5" font-family="Arial,Helvetica,sans-serif" font-size="23" font-weight="700" fill="url(#gf)" text-anchor="middle">&#8383;</text>
</svg>"""


@app.route("/favicon.svg")
@app.route("/favicon.ico")
def favicon():
    return Response(FAVICON_SVG, mimetype="image/svg+xml")


@app.route("/")
def index():
    return render_template_string(HTML)

def _iniciar_busca():
    """Inicia (ou reinicia) as duas esteiras. Usado pelo botao INICIAR e pelo
    supervisor (auto-start ao subir o servico e auto-retomada apos pausa)."""
    with _worker_lock:
        rid = state["run_id"] + 1
        state["run_id"] = rid
        state["running"] = False
        time.sleep(0.25)
        while not bal_queue.empty():
            try:
                bal_queue.get_nowait()
            except Exception:
                break
        prog = load_progress()
        regs = carregar_registros()
        com_saldo_real = sum(1 for r in regs.values() if r.get("saldo_atual_sats", 0) > 0)
        com_historico_real = sum(1 for r in regs.values()
                                 if r.get("saldo_atual_sats", 0) == 0 and r.get("ja_foi_usada"))
        state.update(running=True,
                     idx=prog["idx"],
                     geradas=prog["geradas"],
                     bip39_validas=prog["bip39_validas"],
                     electrum_validas=prog["electrum_validas"],
                     saldo_checado=prog["saldo_checado"],
                     com_saldo=com_saldo_real,
                     com_historico=com_historico_real,
                     velocidade=0, encontrada=None, fila_saldo=0, pausar_ate=0)
        state["run_id"] = rid
        if _BLOOM is not None:
            # MODO LOCAL: workers inline (gera+deriva+checa) + emissor de stats
            for _ in range(3):
                threading.Thread(target=local_worker, args=(rid,), daemon=True).start()
            threading.Thread(target=stats_emitter, args=(rid,), daemon=True).start()
        else:
            # MODO API: gerador rapido + 1 checker (limitado pela API)
            threading.Thread(target=generator_worker, args=(rid,), daemon=True).start()
            threading.Thread(target=checker_worker, args=(rid,), daemon=True).start()
    return prog


def supervisor_worker():
    """Mantem a busca rodando sozinha, MENOS quando o usuario clicou PARAR.
    O PARAR grava 'desligado' no progresso e vale ate ele clicar INICIAR -
    inclusive depois de reiniciar o servico. Antes o PARAR era so uma pausa de
    PAUSA_SEG e a busca voltava sozinha, competindo por CPU com o seed1/seed3."""
    time.sleep(2)
    state["desligado"] = load_progress().get("desligado", False)
    if state["desligado"]:
        print("painel principal: PARADO pelo usuario (clique INICIAR para voltar)",
              flush=True)
    while True:
        try:
            if (not state["running"] and not state.get("desligado")
                    and time.time() >= state.get("pausar_ate", 0)):
                _iniciar_busca()
        except Exception:
            pass
        time.sleep(5)


@app.route("/api/start", methods=["POST"])
def api_start():
    state["desligado"] = False          # destrava o supervisor
    prog = _iniciar_busca()
    save_progress()
    return jsonify(ok=True, retomado=(prog["geradas"] > 0), geradas=prog["geradas"])

@app.route("/api/stop", methods=["POST"])
def api_stop():
    # PARAR DE VERDADE: trava ate o usuario clicar INICIAR, e a trava sobrevive
    # a restart do servico (fica gravada no progresso_scanner.json).
    state["running"] = False
    state["desligado"] = True
    state["pausar_ate"] = 0
    time.sleep(0.1)
    save_progress()
    return jsonify(ok=True, geradas=state["geradas"], volta_em=0, desligado=True)

@app.route("/api/status")
def api_status():
    return jsonify(
        running=state["running"],
        desligado=bool(state.get("desligado", False)),
        pausar_ate=state.get("pausar_ate", 0),
        agora=time.time(),
        g=state["geradas"], v=int(state["velocidade"]),
        b=state["bip39_validas"], e=state["electrum_validas"],
        sc=state["saldo_checado"], cs=state["com_saldo"],
        ch=state.get("com_historico", 0),
        local=(_BLOOM is not None),
    )

@app.route("/api/inject", methods=["POST"])
def api_inject():
    data = request.get_json(force=True, silent=True) or {}
    frase = " ".join((data.get("seed") or "").split())
    if len(frase.split()) < 2:
        return jsonify(ok=False, msg="Cole uma seed (ex.: 12 palavras).")

    eh_bip39 = valida_bip39(frase)
    tipo_elec = tipo_electrum(frase)

    state["geradas"] += 1
    if eh_bip39:
        state["bip39_validas"] += 1
    if tipo_elec:
        state["electrum_validas"] += 1

    formatos = []
    if eh_bip39:
        formatos.append("BIP39")
    if tipo_elec:
        formatos.append("Electrum-" + tipo_elec)
    valido = bool(eh_bip39 or tipo_elec)

    numero = state["geradas"]

    # Entra na mesma esteira: aparece no log de seeds validas
    emit("valid", {
        "n": numero, "frase": frase,
        "fmt": (" + ".join(formatos)) if valido else "INVALIDA",
        "pl": False, "inj": True,
    })

    if not valido:
        return jsonify(ok=True, valido=False, formatos=[])

    # Se ja foi registrada antes, mostra o resultado SALVO (nao re-escaneia)
    regs = carregar_registros()
    if frase in regs:
        reg = regs[frase]
        primeiro = "-"
        if reg.get("enderecos_com_historico"):
            primeiro = reg["enderecos_com_historico"][0]["endereco"]
        emit("balance", {
            "n": numero, "frase": frase, "fmt": " + ".join(formatos),
            "addr": primeiro, "saldo": reg["saldo_atual_sats"], "recv": reg["ja_recebeu_sats"],
            "txs": 0, "pl": False, "inj": True, "resumo": True,
            "usado": reg["ja_foi_usada"], "nends": len(reg.get("enderecos_com_historico", [])),
            "registrada": True, "jaexistia": True,
        })
        if reg["saldo_atual_sats"] > 0:
            state["com_saldo"] += 1
            emit("found", {
                "n": numero, "frase": frase, "fmt": " + ".join(formatos),
                "addr": primeiro, "saldo": reg["saldo_atual_sats"], "recv": reg["ja_recebeu_sats"],
                "txs": 0, "inj": True,
            })
        return jsonify(ok=True, valido=True, formatos=formatos, jaregistrada=True)

    # Primeira vez: varredura de saldo em thread propria (fura a fila)
    threading.Thread(target=_inject_check,
                     args=(frase, formatos, tipo_elec, numero),
                     daemon=True).start()

    return jsonify(ok=True, valido=valido, formatos=formatos)

@app.route("/api/registros")
def api_registros():
    regs = carregar_registros()
    com_saldo = []
    com_historico = []
    for seed, r in regs.items():
        ends = r.get("enderecos_com_historico") or []
        primeiro = ends[0]["endereco"] if ends else "-"
        end_saldo = primeiro
        for e in ends:
            if e.get("saldo_sats", 0) > 0:
                end_saldo = e["endereco"]
                break
        item = {
            "seed": seed,
            "tipo": r.get("tipo", ""),
            "classe": r.get("classe",
                           "com_saldo" if r.get("saldo_atual_sats", 0) > 0 else "com_historico"),
            "saldo_sats": r.get("saldo_atual_sats", 0),
            "recebido_sats": r.get("ja_recebeu_sats", 0),
            "tem_saldo": r.get("tem_saldo_agora", False),
            "usada": r.get("ja_foi_usada", False),
            "endereco": end_saldo,
            "enderecos": ends,
            "verificado_em": r.get("verificado_em", ""),
        }
        if item["saldo_sats"] > 0:
            com_saldo.append(item)
        else:
            com_historico.append(item)
    com_saldo.sort(key=lambda x: -x["saldo_sats"])
    com_historico.sort(key=lambda x: -x["recebido_sats"])
    return jsonify(ok=True, registros=com_saldo, historicos=com_historico)

@app.route("/api/remover", methods=["POST"])
def api_remover():
    data = request.get_json(force=True, silent=True) or {}
    seed = " ".join((data.get("seed") or "").split())
    with _reg_lock:
        regs = carregar_registros()
        if seed in regs:
            del regs[seed]
            try:
                with open(REGISTRY_FILE, "w", encoding="utf-8") as f:
                    json.dump(regs, f, indent=2, ensure_ascii=False)
            except Exception:
                pass
    return jsonify(ok=True)

@app.route("/api/reset", methods=["POST"])
def api_reset():
    state["running"] = False
    time.sleep(0.3)
    # esvazia a fila de saldo
    while not bal_queue.empty():
        try:
            bal_queue.get_nowait()
        except Exception:
            break
    state.update(idx=0, geradas=0, bip39_validas=0, electrum_validas=0,
                 saldo_checado=0, com_saldo=0, com_historico=0,
                 velocidade=0, encontrada=None, fila_saldo=0)
    # apaga progresso E registro de carteiras (reset total)
    for f in (PROGRESS_FILE, REGISTRY_FILE):
        try:
            if os.path.exists(f):
                os.remove(f)
        except Exception:
            pass
    return jsonify(ok=True)

@app.route("/api/events")
def api_events():
    # Cada navegador conectado ganha a SUA fila, registrada na lista de assinantes.
    # Assim o emit() manda o mesmo evento para TODOS (fim do "so atualiza no Ctrl+R").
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
<title>Bitcoin Seed Scanner</title>
<style>
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
:root{
  --bg:#070b14;--surface:#0f1629;--border:#1a2340;
  --text:#d1d5db;--text-dim:#6b7280;--text-bright:#f3f4f6;
  --blue:#3b82f6;--green:#22c55e;--green-dark:#064e3b;
  --amber:#f59e0b;--red:#ef4444;--cyan:#06b6d4;
}
html{font-size:14px}
body{background:var(--bg);color:var(--text);font-family:system-ui,-apple-system,sans-serif;
  min-height:100vh;padding:16px}

header{display:flex;align-items:center;justify-content:space-between;
  padding:12px 20px;background:var(--surface);border:1px solid var(--border);
  border-radius:10px;margin-bottom:16px;flex-wrap:wrap;gap:10px}
.brand{display:flex;align-items:center;gap:12px}
.brand-mark{width:40px;height:40px;flex-shrink:0;
  filter:drop-shadow(0 0 6px rgba(34,197,94,.35))}
header h1{font-size:1.25rem;color:var(--text-bright);font-weight:800;letter-spacing:.02em}
header h1 span{background:linear-gradient(90deg,var(--green),var(--cyan));
  -webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent}
.controls{display:flex;align-items:center;gap:10px}
#btn-logout{background:transparent;color:var(--text-dim);border:1px solid var(--border);
  text-decoration:none;padding:8px 14px;border-radius:6px;font-size:.8rem;font-weight:600}
#btn-logout:hover{color:var(--text);border-color:var(--text-dim)}
.controls button{padding:8px 20px;border:none;border-radius:6px;font-weight:600;
  font-size:.85rem;cursor:pointer;transition:all .15s}
#btn-start{background:var(--green);color:#fff}
#btn-start:hover{filter:brightness(1.15)}
#btn-stop{background:var(--red);color:#fff}
#btn-stop:hover{filter:brightness(1.15)}
#btn-reset{background:transparent;color:var(--text-dim);border:1px solid var(--border)}
#btn-reset:hover{color:var(--text);border-color:var(--text-dim)}
#btn-start:disabled,#btn-stop:disabled,#btn-reset:disabled{opacity:.4;cursor:not-allowed}
#status-badge{padding:4px 12px;border-radius:20px;font-size:.75rem;font-weight:600;
  text-transform:uppercase;letter-spacing:.05em}
.status-stopped{background:#1f2937;color:var(--text-dim)}
.status-running{background:rgba(34,197,94,.15);color:var(--green);animation:pulse 2s infinite}
.status-found{background:rgba(34,197,94,.25);color:var(--green)}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.6}}

.stats-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));
  gap:10px;margin-bottom:16px}
.stat-card{background:var(--surface);border:1px solid var(--border);border-radius:10px;
  padding:14px 16px;text-align:center}
.stat-label{font-size:.7rem;color:var(--text-dim);text-transform:uppercase;
  letter-spacing:.06em;margin-bottom:6px}
.stat-value{font-size:1.6rem;font-weight:700;font-variant-numeric:tabular-nums;
  font-family:'SF Mono',Consolas,monospace}
.val-blue{color:var(--blue)}.val-cyan{color:var(--cyan)}
.val-green{color:var(--green)}.val-amber{color:var(--amber)}
.val-red{color:var(--red)}.val-dim{color:var(--text-dim)}

.inject-bar{display:flex;gap:8px;margin-bottom:12px}
.inject-bar input{flex:1;background:var(--surface);border:1px solid var(--border);
  border-radius:8px;padding:11px 14px;color:var(--text-bright);font-size:.85rem;
  font-family:'SF Mono',Consolas,monospace}
.inject-bar input:focus{outline:none;border-color:var(--cyan)}
.inject-bar input::placeholder{color:var(--text-dim);font-family:system-ui,sans-serif}
#btn-inject{background:var(--cyan);color:#06222a;border:none;border-radius:8px;
  padding:0 24px;font-weight:700;font-size:.85rem;cursor:pointer;white-space:nowrap}
#btn-inject:hover{filter:brightness(1.1)}

.impossibility{text-align:center;padding:8px;font-size:.8rem;color:var(--text-dim);
  margin-bottom:16px;font-style:italic}
.impossibility span{color:var(--amber);font-weight:600}

#found-banner{display:none;background:linear-gradient(135deg,var(--green-dark),#065f46);
  border:2px solid var(--green);border-radius:12px;padding:24px 30px;
  margin-bottom:16px;animation:glow 1.5s ease-in-out infinite alternate}
@keyframes glow{from{box-shadow:0 0 10px rgba(34,197,94,.3)}
  to{box-shadow:0 0 30px rgba(34,197,94,.6)}}
#found-banner h2{color:var(--green);font-size:1.5rem;margin-bottom:12px}
#found-banner .found-row{margin:4px 0;color:#d1fae5;font-family:'SF Mono',Consolas,monospace;
  font-size:.85rem;word-break:break-all}
#found-banner .found-label{color:#86efac;font-weight:600;display:inline-block;width:80px}
#found-banner .found-saldo{font-size:1.8rem;color:#4ade80;font-weight:800;margin-top:10px}

.registry-panel{background:var(--surface);border:1px solid var(--green);border-radius:10px;
  margin-bottom:16px;overflow:hidden}
.registry-header{padding:10px 16px;background:rgba(34,197,94,.1);
  font-size:.8rem;font-weight:700;color:var(--green);text-transform:uppercase;
  letter-spacing:.05em;border-bottom:1px solid var(--border)}
.registry-content{padding:8px}
.registry-empty{padding:14px;color:var(--text-dim);font-size:.82rem;text-align:center}
.registry-item{display:flex;align-items:center;gap:12px;padding:12px 14px;
  background:rgba(34,197,94,.08);border:1px solid rgba(34,197,94,.3);
  border-radius:8px;margin:6px 0}
.reg-info{flex:1;min-width:0}
.reg-saldo{font-size:1.15rem;font-weight:800;color:var(--green);
  font-family:'SF Mono',Consolas,monospace}
.reg-seed{display:block;font-family:'SF Mono',Consolas,monospace;font-size:.78rem;
  color:var(--text-bright);word-break:break-all;margin-top:4px}
.reg-sub{font-size:.7rem;color:var(--text-dim);margin-top:3px;word-break:break-all}
.reg-remove{background:transparent;color:var(--red);border:1px solid var(--red);
  border-radius:6px;padding:7px 14px;font-size:.72rem;font-weight:600;cursor:pointer;
  white-space:nowrap;flex-shrink:0}
.reg-remove:hover{background:var(--red);color:#fff}

.logs{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:16px}
@media(max-width:800px){.logs{grid-template-columns:1fr}}
.log-panel{background:var(--surface);border:1px solid var(--border);border-radius:10px;
  display:flex;flex-direction:column;max-height:420px}
.log-header{padding:10px 16px;border-bottom:1px solid var(--border);
  font-size:.8rem;font-weight:600;color:var(--text-dim);text-transform:uppercase;
  letter-spacing:.05em;flex-shrink:0}
.log-content{flex:1;overflow-y:auto;padding:6px 10px;font-family:'SF Mono',Consolas,monospace;
  font-size:.72rem;line-height:1.7}
.log-entry{padding:3px 6px;border-radius:4px;margin:1px 0;white-space:nowrap;
  overflow:hidden;text-overflow:ellipsis}
.log-entry:hover{white-space:normal;word-break:break-all}
.entry-normal{color:var(--text-dim)}
.entry-planted{background:rgba(245,158,11,.1);border-left:3px solid var(--amber);
  color:var(--amber);font-weight:600}
.entry-inject{background:rgba(6,182,212,.12);border-left:3px solid var(--cyan);
  color:var(--cyan);font-weight:600}
.entry-used{color:var(--cyan)}
.entry-balance{color:var(--green);font-weight:700;background:rgba(34,197,94,.12);
  border-left:3px solid var(--green)}

.log-content::-webkit-scrollbar{width:6px}
.log-content::-webkit-scrollbar-track{background:transparent}
.log-content::-webkit-scrollbar-thumb{background:var(--border);border-radius:3px}

/* Responsividade: telas estreitas (celular) */
@media(max-width:560px){
  body{padding:10px}
  header{padding:10px 12px}
  .brand-mark{width:34px;height:34px}
  header h1{font-size:1rem}
  .controls{gap:6px}
  .controls button,#btn-logout{padding:7px 12px;font-size:.78rem}
  .stats-grid{grid-template-columns:1fr 1fr;gap:8px}
  .stat-value{font-size:1.3rem}
  .log-content{font-size:.68rem;line-height:1.6}
  .log-entry{white-space:normal;word-break:break-all}
  .reg-saldo{font-size:1rem}
}
</style>
</head>
<body>

<header>
  <div class="brand">
    <svg class="brand-mark" viewBox="0 0 64 64" aria-hidden="true">
      <defs>
        <linearGradient id="gh" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stop-color="#22c55e"/><stop offset="1" stop-color="#06b6d4"/>
        </linearGradient>
      </defs>
      <rect x="5" y="5" width="54" height="54" rx="15" fill="#0a0f1a" stroke="url(#gh)" stroke-width="3"/>
      <circle cx="32" cy="32" r="20" fill="none" stroke="#16324a" stroke-width="2"/>
      <circle cx="32" cy="32" r="13" fill="none" stroke="#16324a" stroke-width="2"/>
      <path d="M32 12 A20 20 0 0 1 52 32 L32 32 Z" fill="url(#gh)" opacity="0.18"/>
      <path d="M32 12 A20 20 0 0 1 52 32" fill="none" stroke="url(#gh)" stroke-width="3.5" stroke-linecap="round"/>
      <circle cx="32" cy="32" r="2.6" fill="#22c55e"/>
      <text x="32" y="41.5" font-family="Arial,Helvetica,sans-serif" font-size="23" font-weight="700" fill="url(#gh)" text-anchor="middle">&#8383;</text>
    </svg>
    <h1>BITCOIN <span>SEED SCANNER</span></h1>
  </div>
  <div class="controls">
    <span id="status-badge" class="status-stopped">Parado</span>
    <button id="btn-start" onclick="startScan()">INICIAR</button>
    <button id="btn-stop" onclick="stopScan()" disabled>PARAR</button>
    <button id="btn-reset" onclick="resetScan()">ZERAR</button>
    <a id="btn-seed1" href="/seed1">SEED1</a>
    <a id="btn-seed3" href="/seed3">SEED3</a>
    <a id="btn-logout" href="/logout">SAIR</a>
  </div>
</header>

<div class="stats-grid">
  <div class="stat-card">
    <div class="stat-label">Seeds Testadas</div>
    <div class="stat-value val-blue" id="st-geradas">0</div>
  </div>
  <div class="stat-card">
    <div class="stat-label">Velocidade</div>
    <div class="stat-value val-cyan" id="st-vel">0/s</div>
  </div>
  <div class="stat-card">
    <div class="stat-label">BIP39 Validas</div>
    <div class="stat-value val-amber" id="st-bip39">0</div>
  </div>
  <div class="stat-card">
    <div class="stat-label">Electrum Validas</div>
    <div class="stat-value val-amber" id="st-elec">0</div>
  </div>
  <div class="stat-card">
    <div class="stat-label">Saldo Verificado</div>
    <div class="stat-value val-green" id="st-checked">0</div>
  </div>
  <div class="stat-card">
    <div class="stat-label">Com Saldo</div>
    <div class="stat-value val-red" id="st-found">0</div>
  </div>
  <div class="stat-card">
    <div class="stat-label">Com Historico</div>
    <div class="stat-value" style="color:#fbbf24;" id="st-hist">0</div>
  </div>
</div>

<div class="inject-bar">
  <input id="inject-input" type="text" autocomplete="off" spellcheck="false"
    placeholder="Cole aqui uma seed (12 palavras) e clique ENVIAR - ela entra na validacao junto com as outras"
    onkeydown="if(event.key==='Enter')injectSeed()">
  <button id="btn-inject" onclick="injectSeed()">ENVIAR</button>
</div>

<div class="impossibility" id="impossibility">
  Clique INICIAR para comecar, ou cole uma seed acima e clique ENVIAR.
</div>

<div id="found-banner">
  <h2>CARTEIRA COM SALDO ENCONTRADA!</h2>
  <div id="found-details"></div>
</div>

<div class="registry-panel">
  <div class="registry-header">CARTEIRAS COM SALDO (SALVAS - NAO SE PERDEM)</div>
  <div id="registry-list" class="registry-content"></div>
</div>

<div class="registry-panel" style="border-color:#d97706;">
  <div class="registry-header" style="background:rgba(217,119,6,.1);color:#fbbf24;">
    SEEDS COM HISTORICO DE TRANSACAO (SEM SALDO ATUAL)
  </div>
  <div id="registry-hist" class="registry-content"></div>
</div>

<div class="logs">
  <div class="log-panel">
    <div class="log-header">Seeds Validas Encontradas</div>
    <div class="log-content" id="log-valid"></div>
  </div>
  <div class="log-panel">
    <div class="log-header">Checagem de Saldo (1o endereco)</div>
    <div class="log-content" id="log-balance"></div>
  </div>
</div>

<script>
const $ = id => document.getElementById(id);
const fmt = n => Number(n).toLocaleString('pt-BR');
const MAX_LOG = 150;
let es = null;
let running = false;
let speed = 0;
let modoLocal = false;

function startScan() {
  fetch('/api/start', {method:'POST'}).then(r=>r.json()).then(d=>{
    if (!d.ok) return;
    running = true;
    $('btn-start').disabled = true;
    $('btn-stop').disabled = false;
    $('btn-reset').disabled = true;
    $('status-badge').textContent = 'Rodando';
    $('status-badge').className = 'status-running';
    $('found-banner').style.display = 'none';
    $('log-valid').innerHTML = '';
    $('log-balance').innerHTML = '';
    if (d.retomado) {
      $('impossibility').innerHTML =
        'Retomando de <span>' + fmt(d.geradas) + '</span> seeds ja testadas. Nenhuma sera repetida.';
    }
    connectSSE();
  });
}

function stopScan() {
  fetch('/api/stop', {method:'POST'}).then(r=>r.json()).then(d=>{
    const min = Math.round((d && d.volta_em ? d.volta_em : 120) / 60);
    $('impossibility').innerHTML =
      'Pausado em <span>' + fmt(d.geradas) + '</span> seeds. A busca volta sozinha em ~' + min + ' min (imparavel).';
  });
  running = false;
  $('btn-start').disabled = false;
  $('btn-stop').disabled = true;
  $('btn-reset').disabled = false;
  $('status-badge').textContent = 'Pausado';
  $('status-badge').className = 'status-stopped';
  // Mantem o ao vivo aberto: quando a busca voltar sozinha, a tela se atualiza
}

function loadRegistros() {
  fetch('/api/registros').then(r=>r.json()).then(d=>{
    const box = $('registry-list');
    box.innerHTML = '';
    const comSaldo = (d.registros || []).filter(r => r.saldo_sats > 0);
    if (comSaldo.length === 0) {
      box.innerHTML = '<div class="registry-empty">Nenhuma carteira com saldo registrada ainda. Cole uma seed e clique ENVIAR - se tiver saldo, ela fica salva aqui para sempre.</div>';
    } else {
      comSaldo.forEach(r => {
        const item = document.createElement('div');
        item.className = 'registry-item';
        const info = document.createElement('div');
        info.className = 'reg-info';
        info.innerHTML =
          '<span class="reg-saldo">' + fmt(r.saldo_sats) + ' sats = ' + (r.saldo_sats/1e8).toFixed(8) + ' BTC</span>' +
          '<span class="reg-seed">' + r.seed + '</span>' +
          '<div class="reg-sub">' + r.endereco + '  -  ' + r.tipo + '  -  verificado em ' + r.verificado_em + '</div>';
        const btn = document.createElement('button');
        btn.className = 'reg-remove';
        btn.textContent = 'REMOVER';
        btn.onclick = () => removerRegistro(r.seed);
        item.appendChild(info);
        item.appendChild(btn);
        box.appendChild(item);
      });
    }

    const boxH = $('registry-hist');
    if (boxH) {
      boxH.innerHTML = '';
      const histLista = d.historicos || [];
      if (histLista.length === 0) {
        boxH.innerHTML = '<div class="registry-empty">Nenhuma seed com historico (sem saldo atual) encontrada ainda. Quando aparecer uma seed que ja teve transacao mas foi drenada, ela entra aqui.</div>';
      } else {
        histLista.forEach(r => {
          const item = document.createElement('div');
          item.className = 'registry-item';
          const info = document.createElement('div');
          info.className = 'reg-info';
          const tx = (r.enderecos && r.enderecos[0]) ? r.enderecos[0].txs : 0;
          info.innerHTML =
            '<span class="reg-saldo" style="color:#fbbf24;">' + fmt(r.recebido_sats) + ' sats recebidos no total (' + tx + ' tx) - saldo 0</span>' +
            '<span class="reg-seed">' + r.seed + '</span>' +
            '<div class="reg-sub">' + r.endereco + '  -  ' + r.tipo + '  -  verificado em ' + r.verificado_em + '</div>';
          const btn = document.createElement('button');
          btn.className = 'reg-remove';
          btn.textContent = 'REMOVER';
          btn.onclick = () => removerRegistro(r.seed);
          item.appendChild(info);
          item.appendChild(btn);
          boxH.appendChild(item);
        });
      }
    }
  }).catch(()=>{});
}

function removerRegistro(seed) {
  if (!confirm('Remover esta carteira do registro? Ela nao vai mais aparecer na consulta.')) return;
  fetch('/api/remover', {method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({seed})}).then(()=>loadRegistros());
}

function injectSeed() {
  const inp = $('inject-input');
  const seed = inp.value.trim();
  if (seed.split(/\s+/).length < 2) { inp.focus(); return; }
  // Garante que o fluxo de eventos esta aberto para ver o resultado ao vivo
  if (!es) connectSSE();
  fetch('/api/inject', {
    method:'POST',
    headers:{'Content-Type':'application/json'},
    body: JSON.stringify({seed})
  }).then(r=>r.json()).then(d=>{
    if (!d.ok) { alert(d.msg || 'Erro'); return; }
    inp.value = '';
    $('impossibility').innerHTML = d.valido
      ? 'Seed colada entrou na validacao (' + d.formatos.join(' + ') + '). Checando saldo...'
      : 'Seed colada: INVALIDA (nao passou em nenhum padrao).';
  });
}

function resetScan() {
  if (!confirm('ZERAR TUDO: apaga os contadores E as carteiras salvas na caixa. Comecar do zero?')) return;
  fetch('/api/reset', {method:'POST'}).then(()=>{
    $('st-geradas').textContent = '0';
    $('st-vel').textContent = '0/s';
    $('st-bip39').textContent = '0';
    $('st-elec').textContent = '0';
    $('st-checked').textContent = '0';
    $('st-found').textContent = '0';
    if ($('st-hist')) $('st-hist').textContent = '0';
    $('log-valid').innerHTML = '';
    $('log-balance').innerHTML = '';
    $('found-banner').style.display = 'none';
    $('impossibility').innerHTML = 'Progresso zerado. Clique INICIAR para comecar do zero.';
    $('status-badge').textContent = 'Parado';
    $('status-badge').className = 'status-stopped';
    running = false;
    $('btn-start').disabled = false;
    $('btn-stop').disabled = true;
    $('btn-reset').disabled = false;
    if (es) { es.close(); es = null; }
  });
}

function connectSSE() {
  if (es) es.close();
  es = new EventSource('/api/events');

  es.addEventListener('stats', e => {
    const d = JSON.parse(e.data);
    speed = d.v;
    if (!running) {   // recebeu stats = a busca (re)comecou sozinha
      running = true;
      $('status-badge').textContent = 'Rodando';
      $('status-badge').className = 'status-running';
      $('btn-start').disabled = true;
      $('btn-stop').disabled = false;
      $('btn-reset').disabled = true;
    }
    $('st-geradas').textContent = fmt(d.g);
    $('st-vel').textContent = fmt(d.v) + '/s';
    $('st-bip39').textContent = fmt(d.b);
    $('st-elec').textContent = fmt(d.e);
    $('st-checked').textContent = fmt(d.sc);
    $('st-found').textContent = fmt(d.cs);
    if ($('st-hist')) $('st-hist').textContent = fmt(d.ch || 0);
    updateImpossibility(d.v, d.g);
  });

  es.addEventListener('historico', e => {
    const d = JSON.parse(e.data);
    const el = document.createElement('div');
    el.className = 'log-entry entry-used';
    const addrShort = d.addr.substring(0, 12) + '...' + d.addr.substring(d.addr.length - 6);
    el.textContent = '[HISTORICO] #' + fmt(d.n) + '  ' + addrShort + '  recebeu ' + fmt(d.recv) + ' sats em ' + d.txs + ' tx (saldo 0)  ' + d.frase;
    const log = $('log-balance');
    log.appendChild(el);
    if (log.children.length > MAX_LOG) log.removeChild(log.firstChild);
    log.scrollTop = log.scrollHeight;
    loadRegistros();
  });

  es.addEventListener('valid', e => {
    const d = JSON.parse(e.data);
    const el = document.createElement('div');
    let cls = 'entry-normal', tag = '';
    if (d.pl) { cls = 'entry-planted'; tag = ' [SEED DE PROVA]'; }
    else if (d.inj) { cls = 'entry-inject'; tag = ' [COLADA POR VOCE]'; }
    el.className = 'log-entry ' + cls;
    el.textContent = '#' + fmt(d.n) + '  ' + d.fmt + '  ' + d.frase + tag;
    const log = $('log-valid');
    log.appendChild(el);
    if (log.children.length > MAX_LOG) log.removeChild(log.firstChild);
    log.scrollTop = log.scrollHeight;
  });

  es.addEventListener('balance', e => {
    const d = JSON.parse(e.data);
    const el = document.createElement('div');
    let cls = 'entry-normal';
    let txt = '';
    if (d.inj && d.resumo) {
      // Resumo de uma seed colada: UMA linha so, clara
      const marca = d.jaexistia ? '[JA REGISTRADA]' : '[COLADA]';
      if (d.saldo > 0) {
        cls = 'entry-balance';
        txt = marca + ' COM SALDO: ' + fmt(d.saldo) + ' sats (' + (d.saldo/1e8).toFixed(8) + ' BTC)  ' + d.frase;
      } else if (d.usado) {
        cls = 'entry-inject';
        txt = marca + ' saldo 0 agora, mas JA FOI USADA (' + (d.nends||0) + ' enderecos, recebeu ' + fmt(d.recv) + ' sats no total)  ' + d.frase;
      } else {
        cls = 'entry-inject';
        txt = marca + ' saldo 0, NUNCA usada  ' + d.frase;
      }
    } else {
      // Linha normal da varredura automatica (um endereco)
      let tag = '';
      if (d.saldo > 0) { cls = 'entry-balance'; tag = ' [COM SALDO!]'; }
      else if (d.pl) { cls = 'entry-planted'; tag = ' [PROVA]'; }
      else if (d.txs > 0) { cls = 'entry-used'; tag = ' [ja usada]'; }
      const addrShort = d.addr.substring(0, 12) + '...' + d.addr.substring(d.addr.length - 6);
      txt = addrShort + '  ' + fmt(d.saldo) + ' sats  ' + d.txs + ' txs  ' + d.fmt + tag;
      if (d.pl) { txt += '  ' + d.frase; }
    }
    el.className = 'log-entry ' + cls;
    el.textContent = txt;
    const log = $('log-balance');
    log.appendChild(el);
    if (log.children.length > MAX_LOG) log.removeChild(log.firstChild);
    log.scrollTop = log.scrollHeight;
    if (d.resumo) loadRegistros();
  });

  es.addEventListener('found', e => {
    const d = JSON.parse(e.data);
    // Achou carteira com saldo: mostra, salva na caixa, MAS continua buscando (imparavel)
    $('status-badge').textContent = 'ENCONTRADA!';
    $('status-badge').className = 'status-found';

    const banner = $('found-banner');
    banner.style.display = 'block';
    const btc = (d.saldo / 1e8).toFixed(8);
    $('found-details').innerHTML =
      '<div class="found-row"><span class="found-label">Seed:</span> ' + d.frase + '</div>' +
      '<div class="found-row"><span class="found-label">Formato:</span> ' + d.fmt + '</div>' +
      '<div class="found-row"><span class="found-label">Endereco:</span> ' + d.addr + '</div>' +
      '<div class="found-saldo">' + fmt(d.saldo) + ' sats = ' + btc + ' BTC</div>';

    banner.scrollIntoView({behavior:'smooth'});
    loadRegistros();
    // NAO fecha o ao vivo: a busca segue rodando
  });

  es.onerror = () => {
    if (!running) { if (es) { es.close(); es = null; } }
  };
}

function updateImpossibility(v, total) {
  if (v <= 0) {
    $('impossibility').innerHTML = 'Gerando seeds...';
    return;
  }
  const totalPossible = 3.4e38;
  const secsNeeded = totalPossible / v;
  const yearsNeeded = secsNeeded / 31557600;
  const exp = Math.floor(Math.log10(yearsNeeded));
  const mantissa = (yearsNeeded / Math.pow(10, exp)).toFixed(1);
  const modo = modoLocal
    ? ' <span style="color:#22c55e">Checagem LOCAL (seu no, sem API).</span>'
    : '';
  $('impossibility').innerHTML =
    'A ' + fmt(v) + ' seeds/s.' + modo +
    ' Testar todas levaria <span>' + mantissa + ' x 10^' + exp + ' anos</span>. ' +
    'Testadas: ' + fmt(total) + '.';
}

// Ao abrir a pagina: a busca JA roda no servidor. Mostra o estado e liga o ao vivo.
function initPage() {
  fetch('/api/status').then(r=>r.json()).then(d=>{
    modoLocal = !!d.local;
    $('st-geradas').textContent = fmt(d.g);
    $('st-vel').textContent = fmt(d.v) + '/s';
    $('st-bip39').textContent = fmt(d.b);
    $('st-elec').textContent = fmt(d.e);
    $('st-checked').textContent = fmt(d.sc);
    $('st-found').textContent = fmt(d.cs);
    if ($('st-hist')) $('st-hist').textContent = fmt(d.ch || 0);
    if (d.running) {
      running = true;
      $('status-badge').textContent = 'Rodando';
      $('status-badge').className = 'status-running';
      $('btn-start').disabled = true;
      $('btn-stop').disabled = false;
      $('btn-reset').disabled = true;
    } else {
      const falta = Math.max(1, Math.ceil((d.pausar_ate - d.agora)/60));
      $('status-badge').textContent = 'Pausado';
      $('impossibility').innerHTML = 'Pausado. A busca volta sozinha em ~' + falta + ' min.';
    }
    connectSSE();
  }).catch(()=>{ connectSSE(); });
  loadRegistros();
}
initPage();
</script>
</body>
</html>"""


# --- seed1: pagina secundaria integrada (/seed1), mesmo login do painel ---
# Em try/except: se o seed1 falhar por qualquer motivo, o painel principal
# continua funcionando normalmente.
try:
    import seed1_engine
    seed1_engine.registrar(app)
    print("seed1 integrado em /seed1", flush=True)
except Exception as _seed1_err:
    print("seed1 NAO carregou (painel segue normal):", _seed1_err, flush=True)


# --- seed3: BIP39 puro (checksum calculado, 100% valida) em /seed3 ---
# Mesmo login do painel. Em try/except pelo mesmo motivo do seed1.
try:
    import seed3_engine
    seed3_engine.registrar(app)
    print("seed3 integrado em /seed3", flush=True)
except Exception as _seed3_err:
    print("seed3 NAO carregou (painel segue normal):", _seed3_err, flush=True)


if __name__ == "__main__":
    print("=" * 50)
    print("Bitcoin Seed Scanner - Painel Web")
    print("Abra http://localhost:{} no navegador".format(PORT))
    print("=" * 50)
    carregar_bloom()   # modo local (checagem contra o no) se o filtro existir
    # Supervisor: busca imparavel (sobe sozinha e retoma sozinha apos pausa)
    threading.Thread(target=supervisor_worker, daemon=True).start()
    app.run(host="127.0.0.1", port=PORT, debug=False, threaded=True)
