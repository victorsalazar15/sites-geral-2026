# -*- coding: utf-8 -*-
"""
seed1_engine.py - seed1 como BLUEPRINT Flask, pra encaixar DENTRO do painel
seed.voraxus (painel_seeds.py) sem mexer no scanner que ja roda.

Integra assim (no painel_seeds.py):
    import seed1_engine
    seed1_engine.registrar(app)          # cria as rotas /seed1*
    # e um link no menu do dashboard apontando pra /seed1

Login: NAO implementa login proprio - herda o before_request do app host
(mesmo login do painel). Rodando dentro do painel, as rotas /seed1* ja ficam
protegidas pela sessao do painel.

Deteccao:
  - REAL: env SEED1_BLOOM_SALDO + SEED1_BLOOM_ATIV apontando pros .bloom (BLM1).
          saldo = hash160 no funded_p2wpkh; historico = endereco no activity.
          Em cada acerto, confirma o SALDO REAL no no (scantxoutset) se
          SEED1_NODE_VERIFY=1.
  - DEMO: sem blooms -> acertos plantados (pra testar o fluxo local).

Standalone (teste local):  python seed1_engine.py
"""
import os
import json
import time
import queue
import struct
import hashlib
import threading
import subprocess
import multiprocessing as mp
from datetime import datetime

from flask import Blueprint, Flask, Response, request, jsonify, render_template_string

import seed1_core as C

_DIR = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(_DIR, "seed1_achados.db")
FONTES_DIR = os.environ.get("SEED1_FONTES", os.path.join(_DIR, "fontes_brain"))
STATE_FILE = os.path.join(_DIR, "seed1_state.json")   # lembra modo + se estava rodando
WORKERS = int(os.environ.get("SEED1_WORKERS", str(min(4, os.cpu_count() or 2))))
HITS_LOG = os.path.join(_DIR, "seed1_hits_raw.jsonl")   # rede de seguranca
_hits_log_lock = threading.Lock()


def _log_hit_raw(entrada, modo, tipo, addr, bloom_saldo, hist):
    # Grava o acerto do bloom NA HORA, antes de confirmar no no (que pode
    # falhar/demorar). Assim um achado nunca se perde, mesmo se o no cair.
    try:
        linha = json.dumps({"ts": datetime.now().isoformat(timespec="seconds"),
                            "entrada": entrada, "modo": modo, "tipo": tipo,
                            "endereco": addr, "bloom_saldo": bool(bloom_saldo),
                            "historico": bool(hist)}, ensure_ascii=False)
        with _hits_log_lock:
            with open(HITS_LOG, "a", encoding="utf-8") as f:
                f.write(linha + "\n")
                f.flush()
                os.fsync(f.fileno())
    except Exception:
        pass

# ----------------------------------------------------------------- bloom (formato BLM1 do weak)
def _carregar_bloom(caminho):
    with open(caminho, "rb") as f:
        if f.read(4) != b"BLM1":
            return None
        M, K, N = struct.unpack("<QiQ", f.read(20))
        bits = f.read()
    return (M, K, bits)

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

# ----------------------------------------------------------------- confirmacao no no (saldo real)
def verifica_no(addr):
    """Saldo REAL do endereco pelo UTXO set do no (local, sem API). BTC ou None."""
    cont = os.environ.get("SEED1_BITCOIND", "btcpayserver_bitcoind")
    dd = os.environ.get("SEED1_BTC_DATADIR", "/data")
    try:
        out = subprocess.check_output(
            ["docker", "exec", cont, "bitcoin-cli", "-datadir=" + dd,
             "scantxoutset", "start", json.dumps(["addr(%s)" % addr])],
            timeout=180, stderr=subprocess.DEVNULL)
        return float(json.loads(out).get("total_amount", 0.0))
    except Exception:
        return None

# ----------------------------------------------------------------- detector (real x demo)
DEMO_SALDO_FRASE = "seed1 saldo demo"
DEMO_HIST_FRASE = "correct horse battery staple"
DEMO_BIP39 = ("abandon abandon abandon abandon abandon abandon "
              "abandon abandon abandon abandon abandon about")

class Detector:
    def __init__(self):
        self.real = False
        self.bsaldo = None
        self.bativ = None
        self.saldo_set = set()
        self.hist_set = set()
        self._montar_demo()

    def _montar_demo(self):
        for _, a, _h in C.itens_priv(C.brainwallet_priv(DEMO_SALDO_FRASE)):
            self.saldo_set.add(a)
        for t, a in [("x", x) for x in C.addrs_from_bip39(DEMO_BIP39).values()]:
            self.saldo_set.add(a)
        for _, a, _h in C.itens_priv(C.brainwallet_priv(DEMO_HIST_FRASE)):
            self.hist_set.add(a)

    def garantir_real(self):
        """Carrega os blooms reais se os env estiverem setados (uma vez, no pai)."""
        if self.real:
            return True
        bs = os.environ.get("SEED1_BLOOM_SALDO")
        ba = os.environ.get("SEED1_BLOOM_ATIV")
        if bs and ba and os.path.exists(bs) and os.path.exists(ba):
            self.bsaldo = _carregar_bloom(bs)
            self.bativ = _carregar_bloom(ba)
            if self.bsaldo and self.bativ:
                self.real = True
        return self.real

    def checa(self, itens):
        hits = []
        if self.real:
            for tipo, addr, h160 in itens:
                saldo = bool(h160) and _bloom_contem(self.bsaldo, h160)
                hist = _bloom_contem(self.bativ, addr.encode("utf-8"))
                if saldo or hist:
                    hits.append((tipo, addr, saldo, hist))
        else:
            for tipo, addr, h160 in itens:
                saldo = addr in self.saldo_set
                hist = addr in self.hist_set
                if saldo or hist:
                    hits.append((tipo, addr, saldo, hist))
        return hits

_DETECTOR = Detector()

# ----------------------------------------------------------------- worker (nivel modulo)
def _proc(entrada, itens, modo, det, counter, hit_q, sample_q, i, cada):
    with counter.get_lock():
        counter.value += 1
    for tipo, addr, saldo, hist in det.checa(itens):
        try:
            hit_q.put_nowait((entrada, modo, tipo, addr, bool(saldo), bool(hist)))
        except queue.Full:
            pass
    if i % cada == 0:
        try:
            sample_q.put_nowait((entrada, itens[0][1]))
        except Exception:
            pass

def _worker(modo, counter, hit_q, sample_q, stop, wid, nworkers):
    det = _DETECTOR
    i = 0
    if modo == "brainwallet":
        idx = -1
        for cand in C.candidatos_brain(FONTES_DIR):
            idx += 1
            if idx % nworkers != wid:
                continue
            if stop.value:
                return
            i += 1
            _proc(cand, C.itens_priv(C.brainwallet_priv(cand)),
                  modo, det, counter, hit_q, sample_q, i, 10)
        return
    while not stop.value:
        i += 1
        if (not det.real) and i % 40000 == (wid + 1):
            entrada = DEMO_BIP39
        else:
            entrada = C.gen_bip39_mnemonic()
        _proc(entrada, C.itens_bip39(entrada),
              modo, det, counter, hit_q, sample_q, i, 250)

# ----------------------------------------------------------------- estado + infra
state = {"running": False, "modo": "brainwallet", "geradas": 0,
         "velocidade": 0, "com_saldo": 0, "com_historico": 0}
_geradas_base = 0   # total acumulado de rodadas ANTERIORES (persiste no disco)
_MP = mp.get_context()
_procs = []
_counter = _MP.Value("Q", 0)
_stop = _MP.Value("b", 0)
_hit_q = _MP.Queue(maxsize=10000)
_sample_q = _MP.Queue(maxsize=2000)
_lock = threading.Lock()
_subs = []
_subs_lock = threading.Lock()
_threads_on = False

def _publish(ev, data):
    msg = "event: %s\ndata: %s\n\n" % (ev, json.dumps(data))
    with _subs_lock:
        for q in list(_subs):
            try:
                q.put_nowait(msg)
            except queue.Full:
                pass

def _db():
    con = __import__("sqlite3").connect(DB, check_same_thread=False)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.execute("""CREATE TABLE IF NOT EXISTS achados(
        id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, origem TEXT, entrada TEXT,
        tipo TEXT, endereco TEXT, saldo INTEGER, historico INTEGER, alerta INTEGER,
        saldo_btc REAL, UNIQUE(entrada, endereco))""")
    for _col in ("saldo_btc REAL", "wif TEXT"):   # migra tabelas antigas
        try:
            con.execute("ALTER TABLE achados ADD COLUMN " + _col)
        except Exception:
            pass
    con.commit()
    return con

_cnt_cache = {"t": 0.0, "s": 0, "h": 0}

def _contar_db():
    """Conta achados direto do banco (com cache curto) - assim o contador
    PERSISTE e bate com a lista, em vez de so contar a rodada atual."""
    now = time.time()
    if now - _cnt_cache["t"] < 1.5:
        return _cnt_cache["s"], _cnt_cache["h"]
    try:
        con = _db()
        s = con.execute("SELECT COUNT(*) FROM achados WHERE alerta=1").fetchone()[0]
        h = con.execute("SELECT COUNT(*) FROM achados WHERE alerta=0").fetchone()[0]
        con.close()
        _cnt_cache.update(t=now, s=s, h=h)
        return s, h
    except Exception:
        return _cnt_cache["s"], _cnt_cache["h"]

def _drenar_hits():
    con = _db()
    verif = os.environ.get("SEED1_NODE_VERIFY", "0") == "1"
    while True:
        item = _hit_q.get()
        if item is None:
            break
        entrada, modo, tipo, addr, bloom_saldo, hist = item
        _log_hit_raw(entrada, modo, tipo, addr, bloom_saldo, hist)   # salva NA HORA
        saldo_btc = None
        if bloom_saldo:                 # bloom de saldo bateu -> confirma valor no no
            if verif:
                saldo_btc = verifica_no(addr)
            tem_dinheiro = (saldo_btc is None) or (saldo_btc and saldo_btc > 0)
        else:                           # so historico: sem UTXO (bloom de saldo nao bateu)
            saldo_btc = 0.0
            tem_dinheiro = False
        alerta = 1 if tem_dinheiro else 0
        w = C.wif_do_achado(modo, entrada, tipo)
        cur = con.execute(
            "INSERT OR IGNORE INTO achados(ts,origem,entrada,tipo,endereco,saldo,historico,alerta,saldo_btc,wif)"
            " VALUES(?,?,?,?,?,?,?,?,?,?)",
            (datetime.now().isoformat(timespec="seconds"), modo, entrada, tipo, addr,
             alerta, int(bool(hist)), alerta, saldo_btc, w))
        con.commit()
        if cur.rowcount:
            _cnt_cache["t"] = 0.0          # forca recontar do banco no proximo stats
            with _lock:
                if alerta:
                    state["com_saldo"] += 1
                else:
                    state["com_historico"] += 1
            _publish("achado", {"entrada": entrada, "tipo": tipo, "endereco": addr,
                                "saldo": bool(alerta), "historico": bool(hist),
                                "alerta": bool(alerta), "origem": modo,
                                "saldo_btc": saldo_btc, "wif": w,
                                "ts": datetime.now().strftime("%H:%M:%S")})

def _monitor():
    prev = 0
    tprev = time.perf_counter()
    ult_save = 0.0
    while True:
        time.sleep(0.5)
        now = _counter.value
        t = time.perf_counter()
        v = (now - prev) / (t - tprev) if t > tprev else 0
        prev, tprev = now, t
        total = _geradas_base + now          # total acumulado (nunca reseta)
        with _lock:
            state["geradas"] = total
            state["velocidade"] = int(v)
        cs, ch = _contar_db()
        _publish("stats", {"geradas": total, "velocidade": int(v),
                           "com_saldo": cs, "com_historico": ch,
                           "running": state["running"], "modo": state["modo"]})
        if t - ult_save > 5:                 # grava o total no disco a cada ~5s
            ult_save = t
            _salvar_estado()
        for _ in range(30):
            try:
                ent, addr = _sample_q.get_nowait()
            except queue.Empty:
                break
            _publish("sample", {"entrada": ent, "endereco": addr})
        with _lock:
            rodando = state["running"]
        if rodando and _procs and all(not p.is_alive() for p in _procs):
            with _lock:
                state["running"] = False
            _salvar_estado()
            _publish("completo", {"geradas": _counter.value, "modo": state["modo"]})

def _garantir_threads():
    global _threads_on
    if _threads_on:
        return
    _threads_on = True
    threading.Thread(target=_drenar_hits, daemon=True).start()
    threading.Thread(target=_monitor, daemon=True).start()

def _salvar_estado():
    try:
        json.dump({"running": state["running"], "modo": state["modo"],
                   "geradas": _geradas_base + _counter.value},
                  open(STATE_FILE, "w"))
    except Exception:
        pass

def _carregar_estado():
    """Restaura modo + total de geradas salvo; devolve True se estava rodando."""
    global _geradas_base
    try:
        d = json.load(open(STATE_FILE))
        if d.get("modo") in ("bip39", "brainwallet"):
            state["modo"] = d["modo"]
        _geradas_base = int(d.get("geradas", 0))   # continua de onde parou
        return bool(d.get("running"))
    except Exception:
        return False

def retomar():
    """Na subida do painel: lembra o modo e, se estava rodando, volta sozinho."""
    estava = _carregar_estado()
    if estava:
        def _go():
            time.sleep(3)     # espera o app subir antes de forkar os workers
            try:
                _iniciar()
                print("seed1 retomou sozinho (modo %s)" % state["modo"], flush=True)
            except Exception as e:
                print("seed1 auto-resume falhou:", e, flush=True)
        threading.Thread(target=_go, daemon=True).start()

def _iniciar():
    with _lock:
        if state["running"]:
            return
    _DETECTOR.garantir_real()           # carrega blooms no PAI antes do fork
    _garantir_threads()
    with _lock:
        _stop.value = 0
        _procs.clear()
        for n in range(WORKERS):
            p = _MP.Process(target=_worker,
                            args=(state["modo"], _counter, _hit_q, _sample_q, _stop, n, WORKERS),
                            daemon=True)
            p.start()
            _procs.append(p)
        state["running"] = True
    _salvar_estado()

def _parar():
    with _lock:
        _stop.value = 1
        state["running"] = False
    for p in _procs:
        p.join(timeout=2)
    _procs.clear()
    _salvar_estado()

# ----------------------------------------------------------------- blueprint
bp = Blueprint("seed1", __name__, url_prefix="/seed1")

@bp.route("")
@bp.route("/")
def pagina():
    return render_template_string(PAGINA)

@bp.route("/api/start", methods=["POST"])
def api_start():
    modo = (request.json or {}).get("modo") if request.is_json else None
    if modo in ("bip39", "brainwallet"):
        with _lock:
            state["modo"] = modo
    _iniciar()
    return jsonify(ok=True, running=True, modo=state["modo"])

@bp.route("/api/stop", methods=["POST"])
def api_stop():
    _parar()
    return jsonify(ok=True, running=False)

@bp.route("/api/status")
def api_status():
    with _lock:
        d = {k: state[k] for k in state}
    d["geradas"] = _geradas_base + _counter.value        # total acumulado
    d["com_saldo"], d["com_historico"] = _contar_db()   # do banco, persiste
    d["real"] = _DETECTOR.real
    d["workers"] = WORKERS
    return jsonify(**d)

@bp.route("/api/registros")
def api_registros():
    con = _db()
    rows = con.execute(
        "SELECT ts,origem,entrada,tipo,endereco,saldo,historico,alerta,saldo_btc,wif "
        "FROM achados ORDER BY alerta DESC, id DESC LIMIT 200").fetchall()
    con.close()
    cols = ["ts", "origem", "entrada", "tipo", "endereco", "saldo", "historico", "alerta", "saldo_btc", "wif"]
    out = []
    for r in rows:
        d = dict(zip(cols, r))
        if not d.get("wif"):                       # calcula na hora p/ registros antigos
            d["wif"] = C.wif_do_achado(d["origem"], d["entrada"], d["tipo"])
        out.append(d)
    return jsonify(out)

@bp.route("/api/events")
def api_events():
    q = queue.Queue(maxsize=200)
    with _subs_lock:
        _subs.append(q)
    def gen():
        try:
            yield "event: hello\ndata: {}\n\n"
            while True:
                try:
                    yield q.get(timeout=15)
                except queue.Empty:
                    yield ": keepalive\n\n"
        finally:
            with _subs_lock:
                if q in _subs:
                    _subs.remove(q)
    return Response(gen(), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

def registrar(app):
    """Chame no painel_seeds.py: seed1_engine.registrar(app)."""
    app.register_blueprint(bp)
    retomar()           # lembra o modo e volta sozinho se estava rodando
    return bp

# ----------------------------------------------------------------- UI (URLs sob /seed1)
PAGINA = r"""<!doctype html><html lang="pt-br"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>SEED1</title>
<style>
:root{--bg:#07090d;--pan:#0e131b;--ln:#1c2634;--tx:#cfe3d6;--dim:#5f7183;
--ok:#39d98a;--al:#ff4d4d;--hi:#f2c14e;--ac:#2ea8ff;}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--tx);font-family:"Consolas",ui-monospace,monospace;font-size:14px}
header{display:flex;align-items:center;gap:14px;padding:12px 18px;border-bottom:1px solid var(--ln);background:var(--pan)}
header b{color:var(--ok);letter-spacing:2px}
nav a{color:var(--dim);text-decoration:none;margin-right:14px}
nav a.on{color:var(--ac)}
.wrap{display:grid;grid-template-columns:260px minmax(0,1fr) 340px;gap:14px;padding:14px}
.wrap>div,.wrap>.card{min-width:0}
@media(max-width:1060px){.wrap{grid-template-columns:1fr}}
.card{background:var(--pan);border:1px solid var(--ln);border-radius:10px;padding:14px}
.stat{display:flex;justify-content:space-between;padding:7px 0;border-bottom:1px dashed var(--ln)}
.stat b{color:var(--ok);font-size:18px}
button{width:100%;padding:11px;border:0;border-radius:8px;font-weight:700;cursor:pointer;margin-top:8px;font-family:inherit}
.ini{background:#13492f;color:#8ff0bf}.par{background:#5a1616;color:#ffb3b3}
.modo{display:flex;gap:6px;margin:8px 0}
.modo button{margin:0;background:#16202c;color:var(--dim)}
.modo button.sel{background:#123047;color:var(--ac);outline:1px solid var(--ac)}
.reels{display:flex;gap:8px;justify-content:center;height:260px;overflow:hidden;position:relative;background:#05070a;border-radius:10px;border:1px solid var(--ln)}
.reel{width:70px;overflow:hidden;position:relative}
.reel .col{position:absolute;left:0;right:0;top:0;will-change:transform}
.reel .w{height:26px;line-height:26px;text-align:center;color:#3d5a49;font-size:12px}
/* rolos: rolagem suave via requestAnimationFrame (sem keyframes, sem reiniciar) */
.pay{position:absolute;left:0;right:0;top:50%;height:28px;margin-top:-14px;border-top:1px solid var(--al);border-bottom:1px solid var(--al);background:rgba(255,77,77,.06);pointer-events:none}
.feed{height:150px;overflow:hidden;font-size:12px;color:var(--dim);margin-top:10px}
.feed div{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
h3{margin:0 0 8px;font-size:12px;color:var(--dim);letter-spacing:1px;text-transform:uppercase}
.achado{padding:8px;border-radius:7px;margin-bottom:7px;font-size:12px;word-break:break-all}
.a-saldo{background:#2a0d0d;border:1px solid var(--al)}
.a-hist{background:#15202c;border:1px solid var(--ln)}
.tag{display:inline-block;padding:1px 7px;border-radius:5px;font-weight:700;font-size:10px}
.t-al{background:var(--al);color:#fff}.t-hi{background:var(--hi);color:#000}
small{color:var(--dim)}
.aviso{font-size:11px;margin-top:6px}
</style></head><body>
<header><b>SEED1</b>
<nav><a href="/">Painel principal</a><a href="/seed1" class="on">seed1</a></nav>
<span id="estado" style="margin-left:auto;color:var(--dim)">inativo</span></header>
<div class="wrap">
  <div>
    <div class="card">
      <h3>Gerador</h3>
      <div class="modo">
        <button id="m-brain" class="sel" onclick="setModo('brainwallet')">Brainwallet</button>
        <button id="m-bip39" onclick="setModo('bip39')">BIP39</button>
      </div>
      <small id="modo-txt">dicionario PT: le fontes_brain/, em ordem, sem repetir</small>
      <button class="ini" onclick="iniciar()">INICIAR</button>
      <button class="par" onclick="parar()">PARAR</button>
      <div id="aviso" class="aviso"></div>
    </div>
    <div class="card" style="margin-top:14px">
      <h3>Numeros</h3>
      <div class="stat">velocidade <b><span id="vel">0</span>/s</b></div>
      <div class="stat">geradas <span id="ger">0</span></div>
      <div class="stat">com saldo <b style="color:var(--al)"><span id="sal">0</span></b></div>
      <div class="stat">com historico <span style="color:var(--hi)"><span id="his">0</span></span></div>
    </div>
  </div>
  <div class="card">
    <h3>Caca-niquel — fluxo REAL (<span id="fluxo">0</span>/s, amostra legivel)</h3>
    <div class="reels" id="reels"><div class="pay"></div></div>
    <div class="feed" id="feed"></div>
  </div>
  <div class="card"><h3>Achados — saldo (alerta) e historico</h3><div id="lista"></div></div>
</div>
<script>
var MODO="brainwallet";
function setModo(m){MODO=m;
  document.getElementById('m-brain').classList.toggle('sel',m=='brainwallet');
  document.getElementById('m-bip39').classList.toggle('sel',m=='bip39');
  document.getElementById('modo-txt').textContent = m=='brainwallet'
    ? 'dicionario PT: le fontes_brain/, em ordem, sem repetir'
    : 'palavras BIP39 aleatorio (parede do PBKDF2)';}
var realWords=[], reels=[], spinRows=1.2;
var WH=26, NW=14;
function rnd(){return realWords.length?realWords[(Math.random()*realWords.length)|0]:'.';}
(function(){var r=document.getElementById('reels');
  for(var c=0;c<8;c++){var reel=document.createElement('div');reel.className='reel';
    var col=document.createElement('div');col.className='col';var ws=[];
    for(var k=0;k<NW;k++){var w=document.createElement('div');w.className='w';w.textContent=rnd();col.appendChild(w);ws.push(w);}
    reel.appendChild(col);r.appendChild(reel);
    reels.push({col:col,ws:ws,off:0,fac:0.78+Math.random()*0.34});}
  var last=0;
  function frame(now){if(!last)last=now;var dt=(now-last)/1000;last=now;if(dt>0.1)dt=0.1;
    var pxps=spinRows*WH;
    for(var i=0;i<reels.length;i++){var R=reels[i];R.off+=pxps*R.fac*dt;
      while(R.off>=WH){R.off-=WH;var top=R.ws.shift();top.textContent=rnd();R.col.appendChild(top);R.ws.push(top);}
      R.col.style.transform='translateY('+(-R.off).toFixed(2)+'px)';}
    requestAnimationFrame(frame);}
  requestAnimationFrame(frame);})();
function pushWords(t){t.split(/\s+/).forEach(function(w){if(w)realWords.push(w);});if(realWords.length>500)realWords.splice(0,realWords.length-500);}
function setSpin(v){var t=Math.min(1,v/3000);spinRows=1.2+4.3*t;}
function iniciar(){fetch('/seed1/api/start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({modo:MODO})});}
function parar(){fetch('/seed1/api/stop',{method:'POST'});}
function addAchado(a){var l=document.getElementById('lista');var d=document.createElement('div');
  d.className='achado '+(a.alerta?'a-saldo':'a-hist');
  var sval=(a.saldo_btc!=null)?(a.saldo_btc+' BTC'):(a.alerta?'confirmando...':'0 BTC');
  var scor=(a.saldo_btc&&a.saldo_btc>0)?'var(--al)':(a.alerta?'var(--hi)':'var(--al)');
  var saldoln='<div style="margin:5px 0;font-weight:700;color:'+scor+'">SALDO: '+sval+'</div>';
  var wifln=a.wif?('<small style="color:var(--ac)">WIF (importar chave privada): <span style="user-select:all;cursor:pointer" onclick="navigator.clipboard&&navigator.clipboard.writeText(this.textContent)" title="clique pra copiar">'+a.wif+'</span></small>'):'';
  d.innerHTML=(a.alerta?'<span class="tag t-al">SALDO / ALERTA</span>':'<span class="tag t-hi">historico</span>')
    +' <small>'+a.ts+' · '+a.origem+' · '+a.tipo+'</small>'
    +saldoln+'<b>'+a.entrada+'</b><br><small>'+a.endereco+'</small><br>'+wifln;
  l.insertBefore(d,l.firstChild);}
var es=new EventSource('/seed1/api/events');
es.addEventListener('stats',e=>{var s=JSON.parse(e.data);
  document.getElementById('vel').textContent=s.velocidade;
  document.getElementById('ger').textContent=s.geradas.toLocaleString('pt-BR');
  document.getElementById('sal').textContent=s.com_saldo;
  document.getElementById('his').textContent=s.com_historico;
  document.getElementById('estado').textContent=s.running?'RODANDO':'parado';
  document.getElementById('estado').style.color=s.running?'var(--ok)':'var(--dim)';
  document.getElementById('fluxo').textContent=s.velocidade.toLocaleString('pt-BR');setSpin(s.velocidade);
  if(s.running)setModo(s.modo);});
es.addEventListener('sample',e=>{var s=JSON.parse(e.data);pushWords(s.entrada);var f=document.getElementById('feed');
  var d=document.createElement('div');d.textContent='> '+s.entrada+'  ->  '+s.endereco;
  f.insertBefore(d,f.firstChild);while(f.childNodes.length>12)f.removeChild(f.lastChild);});
es.addEventListener('achado',e=>addAchado(JSON.parse(e.data)));
es.addEventListener('completo',e=>{var s=JSON.parse(e.data);var el=document.getElementById('estado');
  el.textContent='VARREDURA COMPLETA';el.style.color='var(--hi)';var f=document.getElementById('feed');
  var d=document.createElement('div');d.style.color='var(--hi)';
  d.textContent='== dicionario varrido: '+s.geradas.toLocaleString('pt-BR')+' testes. Jogue mais .txt em fontes_brain/. ==';
  f.insertBefore(d,f.firstChild);});
fetch('/seed1/api/registros').then(r=>r.json()).then(rs=>rs.forEach(a=>addAchado({
  ts:a.ts.slice(11,19),origem:a.origem,tipo:a.tipo,entrada:a.entrada,endereco:a.endereco,
  alerta:!!a.alerta,saldo_btc:a.saldo_btc})));
fetch('/seed1/api/status').then(r=>r.json()).then(s=>{setModo(s.modo);document.getElementById('aviso').innerHTML=
  s.real?'<span style="color:var(--ok)">blooms REAIS ligados ('+s.workers+' workers)</span>'
        :'<span style="color:var(--hi)">modo DEMO: acertos plantados ('+s.workers+' workers)</span>';});
</script></body></html>"""

# ----------------------------------------------------------------- standalone (teste local)
if __name__ == "__main__":
    app = Flask(__name__)
    registrar(app)

    @app.route("/")
    def _home():
        return '<a href="/seed1">ir pro seed1</a>'

    porta = int(os.environ.get("SEED1_PORT", "2400"))
    print("seed1 (standalone) em http://127.0.0.1:%d/seed1  (workers=%d)" % (porta, WORKERS))
    app.run(host="127.0.0.1", port=porta, threaded=True, use_reloader=False)
