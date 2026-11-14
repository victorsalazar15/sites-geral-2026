# -*- coding: utf-8 -*-
"""
painel_seed1.py - Pagina secundaria "seed1": caca-niquel de seeds/chaves.

- Dois modos (interruptor): BIP39 (palavras, ~parede do PBKDF2) e brainwallet
  (texto -> SHA256, rapido).
- Cobertura completa por candidato: BIP44/49/84/86 + Electrum (modo BIP39);
  P2PKH comp/nao-comp + P2SH-P2WPKH + P2WPKH + P2TR (modo brainwallet).
- Resultado em dois niveis: SALDO = PRINCIPAL + ALERTA; HISTORICO = salvo sem alerta.
- Comeca INATIVO. PARAR trava de vez ate clicar INICIAR de novo.
- Guarda em SQLite (INSERT OR IGNORE, sem leitura previa, nao pesa).

Deteccao local (sem os blooms da VPS): modo DEMO, com acertos plantados pra
ver o fluxo. Na VPS, troca-se o Detector por consulta aos blooms reais.

Rodar local:  python painel_seed1.py   ->  http://127.0.0.1:2400/
"""
import os
import json
import time
import queue
import random
import sqlite3
import threading
import multiprocessing as mp
from datetime import datetime

from flask import Flask, Response, request, jsonify, render_template_string

import seed1_core as C

# ----------------------------------------------------------------- config
PORTA = int(os.environ.get("SEED1_PORT", "2400"))
WORKERS = int(os.environ.get("SEED1_WORKERS", str(min(4, os.cpu_count() or 2))))
DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "seed1_achados.db")
FONTES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fontes_brain")

# ----------------------------------------------------------------- detector (DEMO x REAL)
# Em DEMO, montamos conjuntos pequenos com enderecos plantados pra ver o fluxo.
# Na VPS, BLOOM_SALDO / BLOOM_HIST apontam pros blooms reais e trocamos isso.
DEMO = os.environ.get("SEED1_DETECTOR", "demo") == "demo"

DEMO_SALDO_FRASE = "seed1 saldo demo"
DEMO_HIST_FRASE = "correct horse battery staple"   # brainwallet classica (drenada)
DEMO_BIP39 = ("abandon abandon abandon abandon abandon abandon "
              "abandon abandon abandon abandon abandon about")  # seed de teste conhecida

SALDO_SET = set()
HIST_SET = set()

def _montar_demo():
    # frase com "saldo": todas as coberturas de brainwallet entram no SALDO
    for a in C.addrs_from_priv(C.brainwallet_priv(DEMO_SALDO_FRASE)).values():
        SALDO_SET.add(a)
    # seed BIP39 de teste: coberturas no SALDO tambem
    for a in C.addrs_from_bip39(DEMO_BIP39).values():
        SALDO_SET.add(a)
    if C.electrum_v2_is_valid(DEMO_BIP39):
        for a in C.addrs_from_electrum_v2(DEMO_BIP39).values():
            SALDO_SET.add(a)
    # frase com "historico" (brainwallet classica): entra no HISTORICO
    for a in C.addrs_from_priv(C.brainwallet_priv(DEMO_HIST_FRASE)).values():
        HIST_SET.add(a)

if DEMO:
    _montar_demo()

# ----------------------------------------------------------------- gerador de candidatos
_POOL = C.wordlist()

def _texto_brain(rng):
    return " ".join(rng.choice(_POOL) for _ in range(rng.randint(1, 3)))

# ----------------------------------------------------------------- worker (nivel modulo = seguro p/ spawn)
def _processa(entrada, addrs, modo, counter, hit_q, sample_q, i, cada):
    with counter.get_lock():
        counter.value += 1
    for tipo, addr in addrs.items():
        saldo = addr in SALDO_SET
        hist = addr in HIST_SET
        if saldo or hist:
            try:
                hit_q.put_nowait((entrada, modo, tipo, addr, bool(saldo), bool(hist)))
            except queue.Full:
                pass
    if i % cada == 0:
        try:
            k = next(iter(addrs))
            sample_q.put_nowait((entrada, addrs[k]))
        except Exception:
            pass

def _worker(modo, demo, counter, hit_q, sample_q, stop, wid, nworkers):
    i = 0
    if modo == "brainwallet":
        # DICIONARIO metodico: cada worker pega 1 a cada N candidatos (sem overlap,
        # sem repetir). Quando as fontes acabam, o worker termina.
        idx = -1
        for cand in C.candidatos_brain(FONTES_DIR):
            idx += 1
            if idx % nworkers != wid:
                continue
            if stop.value:
                return
            i += 1
            addrs = C.addrs_from_priv(C.brainwallet_priv(cand))
            _processa(cand, addrs, modo, counter, hit_q, sample_q, i, 10)
        return
    # BIP39 aleatorio (infinito)
    while not stop.value:
        i += 1
        if demo and i % 40000 == (wid % 40000 + 1):
            entrada = DEMO_BIP39
        else:
            entrada = C.gen_bip39_mnemonic()
        addrs = C.addrs_from_bip39(entrada)
        if C.electrum_v2_is_valid(entrada):
            addrs.update(C.addrs_from_electrum_v2(entrada))
        _processa(entrada, addrs, modo, counter, hit_q, sample_q, i, 250)

# ----------------------------------------------------------------- estado + flask
app = Flask(__name__)

@app.after_request
def _no_cache(resp):
    if resp.mimetype == "text/html":
        resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
    return resp

state = {
    "running": False,
    "modo": "brainwallet",
    "geradas": 0,
    "velocidade": 0,
    "com_saldo": 0,
    "com_historico": 0,
}
_MP = mp.get_context()
_procs = []
_counter = _MP.Value("Q", 0)
_stop = _MP.Value("b", 0)
_hit_q = _MP.Queue(maxsize=10000)
_sample_q = _MP.Queue(maxsize=2000)
_lock = threading.Lock()

# pub/sub SSE
_subs = []
_subs_lock = threading.Lock()

def _publish(ev, data):
    msg = "event: %s\ndata: %s\n\n" % (ev, json.dumps(data))
    with _subs_lock:
        for q in list(_subs):
            try:
                q.put_nowait(msg)
            except queue.Full:
                pass

# ----------------------------------------------------------------- SQLite
def _db():
    con = sqlite3.connect(DB, check_same_thread=False)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.execute("""CREATE TABLE IF NOT EXISTS achados(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts TEXT, origem TEXT, entrada TEXT, tipo TEXT, endereco TEXT,
        saldo INTEGER, historico INTEGER, alerta INTEGER,
        UNIQUE(entrada, endereco))""")
    con.commit()
    return con

def _drenar_hits():
    con = _db()
    while True:
        item = _hit_q.get()
        if item is None:
            break
        entrada, modo, tipo, addr, saldo, hist = item
        alerta = 1 if saldo else 0
        cur = con.execute(
            "INSERT OR IGNORE INTO achados(ts,origem,entrada,tipo,endereco,saldo,historico,alerta)"
            " VALUES(?,?,?,?,?,?,?,?)",
            (datetime.now().isoformat(timespec="seconds"), modo, entrada, tipo, addr,
             int(saldo), int(hist), alerta))
        con.commit()
        if cur.rowcount:
            with _lock:
                if saldo:
                    state["com_saldo"] += 1
                else:
                    state["com_historico"] += 1
            _publish("achado", {
                "entrada": entrada, "tipo": tipo, "endereco": addr,
                "saldo": saldo, "historico": hist, "alerta": bool(saldo),
                "origem": modo, "ts": datetime.now().strftime("%H:%M:%S"),
            })

def _monitor():
    prev = 0
    tprev = time.perf_counter()
    while True:
        time.sleep(0.5)
        now = _counter.value
        t = time.perf_counter()
        v = (now - prev) / (t - tprev) if t > tprev else 0
        prev, tprev = now, t
        with _lock:
            state["geradas"] = now
            state["velocidade"] = int(v)
        _publish("stats", {
            "geradas": now, "velocidade": int(v),
            "com_saldo": state["com_saldo"], "com_historico": state["com_historico"],
            "running": state["running"], "modo": state["modo"],
        })
        # amostras REAIS pro feed/reels (so uma amostra legivel do fluxo real)
        for _ in range(30):
            try:
                ent, addr = _sample_q.get_nowait()
            except queue.Empty:
                break
            _publish("sample", {"entrada": ent, "endereco": addr})
        # dicionario esgotado (workers do brainwallet terminaram sozinhos)
        with _lock:
            rodando = state["running"]
        if rodando and _procs and all(not p.is_alive() for p in _procs):
            with _lock:
                state["running"] = False
            _publish("completo", {"geradas": _counter.value, "modo": state["modo"]})

# ----------------------------------------------------------------- controle
def _iniciar():
    with _lock:
        if state["running"]:
            return
        _stop.value = 0
        for n in range(WORKERS):
            p = _MP.Process(target=_worker,
                            args=(state["modo"], DEMO, _counter, _hit_q, _sample_q, _stop, n, WORKERS),
                            daemon=True)
            p.start()
            _procs.append(p)
        state["running"] = True

def _parar():
    with _lock:
        _stop.value = 1
        state["running"] = False
    for p in _procs:
        p.join(timeout=2)
    _procs.clear()

# ----------------------------------------------------------------- rotas
@app.route("/")
def home():
    return render_template_string(PAGINA, titulo="Painel", porta=PORTA)

@app.route("/seed1")
def seed1():
    return render_template_string(PAGINA, titulo="seed1", porta=PORTA)

@app.route("/api/start", methods=["POST"])
def api_start():
    modo = (request.json or {}).get("modo") if request.is_json else None
    if modo in ("bip39", "brainwallet"):
        with _lock:
            state["modo"] = modo
    _iniciar()
    return jsonify(ok=True, running=True, modo=state["modo"])

@app.route("/api/stop", methods=["POST"])
def api_stop():
    _parar()
    return jsonify(ok=True, running=False)

@app.route("/api/status")
def api_status():
    with _lock:
        return jsonify(**{k: state[k] for k in state},
                       demo=DEMO, workers=WORKERS)

@app.route("/api/registros")
def api_registros():
    con = _db()
    rows = con.execute(
        "SELECT ts,origem,entrada,tipo,endereco,saldo,historico,alerta "
        "FROM achados ORDER BY alerta DESC, id DESC LIMIT 200").fetchall()
    con.close()
    cols = ["ts", "origem", "entrada", "tipo", "endereco", "saldo", "historico", "alerta"]
    return jsonify([dict(zip(cols, r)) for r in rows])

@app.route("/api/events")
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

# ----------------------------------------------------------------- UI
PAGINA = r"""<!doctype html><html lang="pt-br"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>SEED1 - caca-niquel</title>
<style>
:root{--bg:#07090d;--pan:#0e131b;--ln:#1c2634;--tx:#cfe3d6;--dim:#5f7183;
--ok:#39d98a;--al:#ff4d4d;--hi:#f2c14e;--ac:#2ea8ff;}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--tx);
font-family:"Consolas","SFMono-Regular",ui-monospace,monospace;font-size:14px}
header{display:flex;align-items:center;gap:14px;padding:12px 18px;
border-bottom:1px solid var(--ln);background:var(--pan)}
header b{color:var(--ok);letter-spacing:2px}
nav a{color:var(--dim);text-decoration:none;margin-right:14px}
nav a.on{color:var(--ac)}
.wrap{display:grid;grid-template-columns:260px minmax(0,1fr) 340px;gap:14px;padding:14px}
.wrap>div,.wrap>.card{min-width:0}
@media(max-width:1060px){.wrap{grid-template-columns:1fr}}
.card{background:var(--pan);border:1px solid var(--ln);border-radius:10px;padding:14px}
.stat{display:flex;justify-content:space-between;padding:7px 0;border-bottom:1px dashed var(--ln)}
.stat b{color:var(--ok);font-size:18px}
.big{font-size:26px;color:var(--ok)}
button{width:100%;padding:11px;border:0;border-radius:8px;font-weight:700;
cursor:pointer;margin-top:8px;font-family:inherit}
.ini{background:#13492f;color:#8ff0bf}.par{background:#5a1616;color:#ffb3b3}
.modo{display:flex;gap:6px;margin:8px 0}
.modo button{margin:0;background:#16202c;color:var(--dim)}
.modo button.sel{background:#123047;color:var(--ac);outline:1px solid var(--ac)}
.reels{display:flex;gap:8px;justify-content:center;height:260px;overflow:hidden;
position:relative;background:#05070a;border-radius:10px;border:1px solid var(--ln)}
.reel{width:70px;overflow:hidden;position:relative}
.reel .col{position:absolute;animation:roll linear infinite}
.reel .w{height:26px;line-height:26px;text-align:center;color:#3d5a49;font-size:12px}
@keyframes roll{from{top:0}to{top:-50%}}
.pay{position:absolute;left:0;right:0;top:50%;height:28px;margin-top:-14px;
border-top:1px solid var(--al);border-bottom:1px solid var(--al);
background:rgba(255,77,77,.06);pointer-events:none}
.feed{height:150px;overflow:hidden;font-size:12px;color:var(--dim);margin-top:10px}
.feed div{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
h3{margin:0 0 8px;font-size:12px;color:var(--dim);letter-spacing:1px;text-transform:uppercase}
.achado{padding:8px;border-radius:7px;margin-bottom:7px;font-size:12px;word-break:break-all}
.a-saldo{background:#2a0d0d;border:1px solid var(--al)}
.a-hist{background:#15202c;border:1px solid var(--ln)}
.tag{display:inline-block;padding:1px 7px;border-radius:5px;font-weight:700;font-size:10px}
.t-al{background:var(--al);color:#fff}.t-hi{background:var(--hi);color:#000}
.demo{color:var(--hi);font-size:11px}
small{color:var(--dim)}
</style></head><body>
<header>
  <b>SEED1</b>
  <nav><a href="/" class="{{ 'on' if titulo=='Painel' else '' }}">Principal</a>
  <a href="/seed1" class="on">seed1</a></nav>
  <span id="estado" style="margin-left:auto;color:var(--dim)">inativo</span>
</header>
<div class="wrap">
  <!-- esquerda: controles + stats -->
  <div>
    <div class="card">
      <h3>Gerador</h3>
      <div class="modo">
        <button id="m-brain" class="sel" onclick="setModo('brainwallet')">Brainwallet</button>
        <button id="m-bip39" onclick="setModo('bip39')">BIP39</button>
      </div>
      <small id="modo-txt">dicionario PT: le fontes_brain/, em ordem, sem repetir</small>
      <button class="ini" id="btnIni" onclick="iniciar()">INICIAR</button>
      <button class="par" id="btnPar" onclick="parar()">PARAR</button>
      <small id="demo-aviso" class="demo"></small>
    </div>
    <div class="card" style="margin-top:14px">
      <h3>Numeros</h3>
      <div class="stat">velocidade <b><span id="vel">0</span>/s</b></div>
      <div class="stat">geradas <span id="ger">0</span></div>
      <div class="stat">com saldo <b style="color:var(--al)"><span id="sal">0</span></b></div>
      <div class="stat">com historico <span style="color:var(--hi)"><span id="his">0</span></span></div>
    </div>
  </div>
  <!-- centro: caca-niquel -->
  <div class="card">
    <h3>Caca-niquel — fluxo REAL (<span id="fluxo">0</span>/s, amostra legivel)</h3>
    <div class="reels" id="reels"><div class="pay"></div></div>
    <div class="feed" id="feed"></div>
  </div>
  <!-- direita: achados -->
  <div class="card">
    <h3>Achados — saldo (alerta) e historico</h3>
    <div id="lista"></div>
  </div>
</div>
<audio id="beep" src="data:audio/wav;base64,UklGRl9vAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA="></audio>
<script>
var MODO="brainwallet";
function setModo(m){MODO=m;
  document.getElementById('m-brain').classList.toggle('sel',m=='brainwallet');
  document.getElementById('m-bip39').classList.toggle('sel',m=='bip39');
  document.getElementById('modo-txt').textContent = m=='brainwallet'
    ? 'dicionario PT: le fontes_brain/, em ordem, sem repetir'
    : 'palavras BIP39 aleatorio (parede do PBKDF2)';
}
// reels alimentados por candidatos REAIS do servidor (nao e enfeite)
var realWords=[], reelEls=[], reelFac=[];
(function(){var r=document.getElementById('reels');
for(var c=0;c<8;c++){var reel=document.createElement('div');reel.className='reel';
var col=document.createElement('div');col.className='col';
if(c%2)col.style.animationDirection='reverse';
col.style.animationDuration='3s';col.innerHTML='<div class="w">.</div>';
reel.appendChild(col);r.appendChild(reel);reelEls.push(col);reelFac.push(0.7+Math.random()*0.7);}})();
function pushWords(txt){txt.split(/\s+/).forEach(function(w){if(w)realWords.push(w);});
  if(realWords.length>500)realWords.splice(0,realWords.length-500);}
function refreshReels(){if(realWords.length<3)return;
  for(var c=0;c<reelEls.length;c++){var h='';
    for(var k=0;k<24;k++){h+='<div class="w">'+realWords[(Math.random()*realWords.length)|0]+'</div>';}
    reelEls[c].innerHTML=h+h;}}
function setSpin(vel){var base=Math.max(0.35,Math.min(6,4500/(vel+300)));
  for(var c=0;c<reelEls.length;c++)reelEls[c].style.animationDuration=(base*reelFac[c]).toFixed(2)+'s';}
setInterval(refreshReels,1200);

function iniciar(){fetch('/api/start',{method:'POST',headers:{'Content-Type':'application/json'},
  body:JSON.stringify({modo:MODO})}).then(r=>r.json()).then(d=>{});}
function parar(){fetch('/api/stop',{method:'POST'});}

function addAchado(a){
  var l=document.getElementById('lista');
  var d=document.createElement('div');
  d.className='achado '+(a.alerta?'a-saldo':'a-hist');
  d.innerHTML=(a.alerta?'<span class="tag t-al">SALDO / ALERTA</span>':'<span class="tag t-hi">historico</span>')
    +' <small>'+a.ts+' · '+a.origem+' · '+a.tipo+'</small><br><b>'+a.entrada+'</b><br><small>'+a.endereco+'</small>';
  l.insertBefore(d,l.firstChild);
  if(a.alerta){try{document.getElementById('beep').play();}catch(e){}}
}
var es=new EventSource('/api/events');
es.addEventListener('stats',e=>{var s=JSON.parse(e.data);
  document.getElementById('vel').textContent=s.velocidade;
  document.getElementById('ger').textContent=s.geradas.toLocaleString('pt-BR');
  document.getElementById('sal').textContent=s.com_saldo;
  document.getElementById('his').textContent=s.com_historico;
  document.getElementById('estado').textContent=s.running?'RODANDO':'parado';
  document.getElementById('estado').style.color=s.running?'var(--ok)':'var(--dim)';
  document.getElementById('fluxo').textContent=s.velocidade.toLocaleString('pt-BR');
  setSpin(s.velocidade);
});
es.addEventListener('sample',e=>{var s=JSON.parse(e.data);pushWords(s.entrada);var f=document.getElementById('feed');
  var d=document.createElement('div');d.textContent='> '+s.entrada+'  ->  '+s.endereco;
  f.insertBefore(d,f.firstChild);while(f.childNodes.length>12)f.removeChild(f.lastChild);});
es.addEventListener('achado',e=>addAchado(JSON.parse(e.data)));
es.addEventListener('completo',e=>{var s=JSON.parse(e.data);
  var el=document.getElementById('estado');el.textContent='VARREDURA COMPLETA';el.style.color='var(--hi)';
  var f=document.getElementById('feed');var d=document.createElement('div');d.style.color='var(--hi)';
  d.textContent='== dicionario varrido: '+s.geradas.toLocaleString('pt-BR')+' testes. Jogue mais .txt em fontes_brain/ pra ampliar. ==';
  f.insertBefore(d,f.firstChild);});
// carrega achados ja salvos
fetch('/api/registros').then(r=>r.json()).then(rs=>rs.forEach(a=>addAchado({
  ts:a.ts.slice(11,19),origem:a.origem,tipo:a.tipo,entrada:a.entrada,
  endereco:a.endereco,alerta:!!a.alerta})));
fetch('/api/status').then(r=>r.json()).then(s=>{
  if(s.demo)document.getElementById('demo-aviso').textContent=
    'modo DEMO: acertos plantados pra ver o fluxo ('+s.workers+' workers)';});
</script></body></html>"""

def _start_threads():
    threading.Thread(target=_drenar_hits, daemon=True).start()
    threading.Thread(target=_monitor, daemon=True).start()

if __name__ == "__main__":
    _start_threads()
    print("seed1 em http://127.0.0.1:%d/  (workers=%d, demo=%s)" % (PORTA, WORKERS, DEMO))
    app.run(host="127.0.0.1", port=PORTA, threaded=True, debug=False, use_reloader=False)
