# -*- coding: utf-8 -*-
"""
seed3_engine.py - seed3 como BLUEPRINT Flask, dentro do painel seed.voraxus
(painel_seeds.py), em /seed3. Nao mexe no scanner principal nem no seed1.

O que ele faz de diferente dos outros:
  - SORTEIA de forma aleatoria, mas so gera BIP39 JA VALIDA (a 12a palavra e
    calculada pelo checksum, via C.gen_bip39_mnemonic). Aproveitamento 100%,
    contra 1 em 16 do painel principal, que sorteia e torce.
  - Checa os DOIS blooms em toda seed: SALDO (hash160 no funded_p2wpkh) e
    HISTORICO (endereco no recent_activity). O painel principal so checa saldo.
  - Cobertura completa de enderecos por seed: BIP44 + BIP49 + BIP84 + BIP86
    (Taproot). Se a frase por acaso tambem for Electrum valida, os enderecos
    Electrum entram de brinde (C.itens_bip39 ja faz isso).

Resultado em dois niveis, como o usuario pediu:
  - COM SALDO     -> alerta, o troféu
  - COM HISTORICO -> registrado tambem, sem alerta (carteira ja drenada)

Compartilha os blooms ja carregados pelo seed1_engine (copy-on-write no fork),
entao NAO gasta 1 GB a mais de memoria.

Integra assim (no painel_seeds.py):
    import seed3_engine
    seed3_engine.registrar(app)
"""
import os
import json
import time
import queue
import threading
import multiprocessing as mp
from datetime import datetime

from flask import Blueprint, Response, jsonify, render_template_string

import seed1_core as C
import seed1_engine as S1E          # reaproveita detector/blooms/verificacao no no

_DIR = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(_DIR, "seed3_achados.db")
STATE_FILE = os.path.join(_DIR, "seed3_state.json")
HITS_LOG = os.path.join(_DIR, "seed3_hits_raw.jsonl")
WORKERS = int(os.environ.get("SEED3_WORKERS", "2"))
MODO = "bip39"

_DETECTOR = S1E._DETECTOR           # mesmo detector: blooms carregados uma vez so
_hits_log_lock = threading.Lock()


def _log_hit_raw(entrada, tipo, addr, bloom_saldo, hist):
    """Rede de seguranca: grava o acerto NA HORA, antes de confirmar no no."""
    try:
        linha = json.dumps({"ts": datetime.now().isoformat(timespec="seconds"),
                            "entrada": entrada, "modo": MODO, "tipo": tipo,
                            "endereco": addr, "bloom_saldo": bool(bloom_saldo),
                            "historico": bool(hist)}, ensure_ascii=False)
        with _hits_log_lock:
            with open(HITS_LOG, "a", encoding="utf-8") as f:
                f.write(linha + "\n")
                f.flush()
                os.fsync(f.fileno())
    except Exception:
        pass


# ----------------------------------------------------------------- worker
def _worker(counter, checados, hit_q, sample_q, stop, wid):
    det = _DETECTOR
    i = 0
    while not stop.value:
        i += 1
        if (not det.real) and i % 40000 == (wid + 1):
            frase = S1E.DEMO_BIP39            # so em modo demo, pra testar o fluxo
        else:
            frase = C.gen_bip39_mnemonic()    # sempre valida: checksum calculado
        itens = C.itens_bip39(frase)
        with counter.get_lock():
            counter.value += 1
        with checados.get_lock():
            checados.value += len(itens)
        for tipo, addr, saldo, hist in det.checa(itens):
            try:
                hit_q.put_nowait((frase, tipo, addr, bool(saldo), bool(hist)))
            except queue.Full:
                pass
        if i % 250 == 0:
            try:
                sample_q.put_nowait((frase, itens[0][1]))
            except Exception:
                pass


# ----------------------------------------------------------------- estado + infra
state = {"running": False, "geradas": 0, "velocidade": 0,
         "enderecos": 0, "com_saldo": 0, "com_historico": 0}
_geradas_base = 0
_enderecos_base = 0
_MP = mp.get_context()
_procs = []
_counter = _MP.Value("Q", 0)
_checados = _MP.Value("Q", 0)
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
        id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, entrada TEXT,
        tipo TEXT, endereco TEXT, saldo INTEGER, historico INTEGER, alerta INTEGER,
        saldo_btc REAL, wif TEXT, UNIQUE(entrada, endereco))""")
    con.commit()
    return con


_cnt_cache = {"t": 0.0, "s": 0, "h": 0}


def _contar_db():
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
        entrada, tipo, addr, bloom_saldo, hist = item
        _log_hit_raw(entrada, tipo, addr, bloom_saldo, hist)
        saldo_btc = None
        if bloom_saldo:
            if verif:
                saldo_btc = S1E.verifica_no(addr)
            tem_dinheiro = (saldo_btc is None) or (saldo_btc and saldo_btc > 0)
        else:
            saldo_btc = 0.0
            tem_dinheiro = False
        alerta = 1 if tem_dinheiro else 0
        w = C.wif_do_achado(MODO, entrada, tipo)
        cur = con.execute(
            "INSERT OR IGNORE INTO achados(ts,entrada,tipo,endereco,saldo,historico,"
            "alerta,saldo_btc,wif) VALUES(?,?,?,?,?,?,?,?,?)",
            (datetime.now().isoformat(timespec="seconds"), entrada, tipo, addr,
             alerta, int(bool(hist)), alerta, saldo_btc, w))
        con.commit()
        if cur.rowcount:
            _cnt_cache["t"] = 0.0
            _publish("achado", {"entrada": entrada, "tipo": tipo, "endereco": addr,
                                "saldo": bool(alerta), "historico": bool(hist),
                                "alerta": bool(alerta), "saldo_btc": saldo_btc,
                                "wif": w, "ts": datetime.now().strftime("%H:%M:%S")})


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
        total = _geradas_base + now
        ends = _enderecos_base + _checados.value
        with _lock:
            state["geradas"] = total
            state["velocidade"] = int(v)
            state["enderecos"] = ends
        cs, ch = _contar_db()
        _publish("stats", {"geradas": total, "velocidade": int(v), "enderecos": ends,
                           "com_saldo": cs, "com_historico": ch,
                           "running": state["running"], "real": _DETECTOR.real})
        if t - ult_save > 5:
            ult_save = t
            _salvar_estado()
        for _ in range(30):
            try:
                ent, addr = _sample_q.get_nowait()
            except queue.Empty:
                break
            _publish("sample", {"entrada": ent, "endereco": addr})


def _garantir_threads():
    global _threads_on
    if _threads_on:
        return
    _threads_on = True
    threading.Thread(target=_drenar_hits, daemon=True).start()
    threading.Thread(target=_monitor, daemon=True).start()


def _salvar_estado():
    try:
        json.dump({"running": state["running"],
                   "geradas": _geradas_base + _counter.value,
                   "enderecos": _enderecos_base + _checados.value},
                  open(STATE_FILE, "w"))
    except Exception:
        pass


def _carregar_estado():
    global _geradas_base, _enderecos_base
    try:
        d = json.load(open(STATE_FILE))
        _geradas_base = int(d.get("geradas", 0))
        _enderecos_base = int(d.get("enderecos", 0))
        return bool(d.get("running"))
    except Exception:
        return False


def retomar():
    if _carregar_estado():
        def _go():
            time.sleep(4)
            try:
                _iniciar()
                print("seed3 retomou sozinho", flush=True)
            except Exception as e:
                print("seed3 auto-resume falhou:", e, flush=True)
        threading.Thread(target=_go, daemon=True).start()


def _iniciar():
    with _lock:
        if state["running"]:
            return
    _DETECTOR.garantir_real()        # carrega blooms no PAI antes do fork
    _garantir_threads()
    with _lock:
        _stop.value = 0
        _procs.clear()
        for n in range(WORKERS):
            p = _MP.Process(target=_worker,
                            args=(_counter, _checados, _hit_q, _sample_q, _stop, n),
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
        p.join(timeout=3)            # colhe os filhos: nao deixa zumbi
    _procs.clear()
    _salvar_estado()


# ----------------------------------------------------------------- blueprint
bp = Blueprint("seed3", __name__, url_prefix="/seed3")


@bp.route("")
@bp.route("/")
def pagina():
    return render_template_string(PAGINA)


@bp.route("/api/start", methods=["POST"])
def api_start():
    _iniciar()
    return jsonify(ok=True, running=True)


@bp.route("/api/stop", methods=["POST"])
def api_stop():
    _parar()
    return jsonify(ok=True, running=False)


@bp.route("/api/status")
def api_status():
    with _lock:
        d = {k: state[k] for k in state}
    d["geradas"] = _geradas_base + _counter.value
    d["enderecos"] = _enderecos_base + _checados.value
    d["com_saldo"], d["com_historico"] = _contar_db()
    d["real"] = _DETECTOR.real
    d["workers"] = WORKERS
    return jsonify(**d)


@bp.route("/api/registros")
def api_registros():
    con = _db()
    rows = con.execute(
        "SELECT ts,entrada,tipo,endereco,saldo,historico,alerta,saldo_btc,wif "
        "FROM achados ORDER BY alerta DESC, id DESC LIMIT 200").fetchall()
    con.close()
    cols = ["ts", "entrada", "tipo", "endereco", "saldo", "historico",
            "alerta", "saldo_btc", "wif"]
    return jsonify([dict(zip(cols, r)) for r in rows])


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
    """Chame no painel_seeds.py: seed3_engine.registrar(app)."""
    app.register_blueprint(bp)
    retomar()
    return bp


# ----------------------------------------------------------------- UI (URLs sob /seed3)
PAGINA = r"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow, noarchive, nosnippet">
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<title>Seed 3 - BIP39 puro</title>
<style>
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
:root{
  --bg:#070b14;--surface:#0f1629;--border:#1a2340;
  --text:#d1d5db;--text-dim:#6b7280;--text-bright:#f3f4f6;
  --blue:#3b82f6;--green:#22c55e;--amber:#f59e0b;--red:#ef4444;--cyan:#06b6d4;
}
html{font-size:14px}
body{background:var(--bg);color:var(--text);font-family:system-ui,-apple-system,sans-serif;
  min-height:100vh;padding:16px}
header{display:flex;align-items:center;justify-content:space-between;
  padding:12px 20px;background:var(--surface);border:1px solid var(--border);
  border-radius:10px;margin-bottom:16px;flex-wrap:wrap;gap:10px}
header h1{font-size:1.25rem;color:var(--text-bright);font-weight:800;letter-spacing:.02em}
header h1 span{background:linear-gradient(90deg,var(--green),var(--cyan));
  -webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent}
.controls{display:flex;align-items:center;gap:10px}
.controls a{color:var(--text-dim);text-decoration:none;font-size:.8rem;font-weight:600;
  border:1px solid var(--border);padding:8px 14px;border-radius:6px}
.controls a:hover{color:var(--text);border-color:var(--text-dim)}
.controls button{padding:8px 20px;border:none;border-radius:6px;font-weight:600;
  font-size:.85rem;cursor:pointer;transition:all .15s}
#btn-start{background:var(--green);color:#fff}
#btn-stop{background:var(--red);color:#fff}
#btn-start:disabled,#btn-stop:disabled{opacity:.4;cursor:not-allowed}
#status-badge{padding:4px 12px;border-radius:20px;font-size:.75rem;font-weight:600;
  text-transform:uppercase;letter-spacing:.05em}
.status-stopped{background:#1f2937;color:var(--text-dim)}
.status-running{background:rgba(34,197,94,.15);color:var(--green);animation:pulse 2s infinite}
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
.val-green{color:var(--green)}.val-amber{color:var(--amber)}.val-red{color:var(--red)}
.nota{background:rgba(59,130,246,.07);border:1px solid rgba(59,130,246,.3);
  border-radius:8px;padding:10px 14px;margin-bottom:16px;font-size:.8rem;
  color:var(--text-dim);line-height:1.6}
.nota b{color:var(--text-bright)}
.secao{background:var(--surface);border:1px solid var(--border);border-radius:10px;
  margin-bottom:16px;overflow:hidden}
.secao.alerta{border-color:rgba(34,197,94,.45)}
.secao.hist{border-color:rgba(245,158,11,.35)}
.secao h2{font-size:.78rem;text-transform:uppercase;letter-spacing:.06em;
  padding:11px 16px;border-bottom:1px solid var(--border);color:var(--text-bright)}
.secao.alerta h2{color:var(--green)}
.secao.hist h2{color:var(--amber)}
.vazio{padding:22px 16px;text-align:center;color:var(--text-dim);font-size:.82rem}
.item{padding:11px 16px;border-bottom:1px solid var(--border);font-size:.82rem}
.item:last-child{border-bottom:none}
.item .frase{font-family:'SF Mono',Consolas,monospace;color:var(--text-bright);
  word-break:break-word;margin-bottom:4px}
.item .meta{color:var(--text-dim);font-size:.74rem;font-family:'SF Mono',Consolas,monospace;
  word-break:break-all}
.cols{display:grid;grid-template-columns:1fr;gap:16px}
@media(min-width:900px){.cols{grid-template-columns:1fr}}
.feed{height:320px;overflow:hidden;padding:8px 16px;
  font-family:'SF Mono',Consolas,monospace;font-size:.72rem;line-height:1.7}
.feed div{color:var(--text-dim);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.feed div b{color:var(--text)}
</style>
</head>
<body>
<header>
  <h1>SEED <span>3</span> - BIP39 puro, sorteio aleatorio</h1>
  <div class="controls">
    <span id="status-badge" class="status-stopped">parado</span>
    <button id="btn-start">INICIAR</button>
    <button id="btn-stop">PARAR</button>
    <a href="/">Painel principal</a>
    <a href="/seed1">seed1</a>
  </div>
</header>

<div class="nota">
  Sorteia entropia de 128 bits e <b>calcula a 12a palavra pelo checksum</b>, entao
  <b>toda seed gerada ja nasce valida</b> - sem desperdicar 15 de cada 16 como o painel
  principal. Cada seed e derivada em <b>BIP44 + BIP49 + BIP84 + BIP86 (Taproot)</b> e
  checada nos <b>dois filtros</b>: saldo atual e historico de transacao.
  <span id="modo-real"></span>
</div>

<div class="stats-grid">
  <div class="stat-card"><div class="stat-label">Seeds testadas</div>
    <div class="stat-value val-blue" id="s-geradas">0</div></div>
  <div class="stat-card"><div class="stat-label">Velocidade</div>
    <div class="stat-value val-cyan" id="s-vel">0/s</div></div>
  <div class="stat-card"><div class="stat-label">Aproveitamento</div>
    <div class="stat-value val-green" id="s-aproveit">100%</div></div>
  <div class="stat-card"><div class="stat-label">Enderecos checados</div>
    <div class="stat-value val-amber" id="s-ends">0</div></div>
  <div class="stat-card"><div class="stat-label">Com saldo</div>
    <div class="stat-value val-green" id="s-saldo">0</div></div>
  <div class="stat-card"><div class="stat-label">Com historico</div>
    <div class="stat-value val-amber" id="s-hist">0</div></div>
</div>

<div class="secao alerta">
  <h2>Carteiras com saldo (alerta - salvas para sempre)</h2>
  <div id="lista-saldo"><div class="vazio">Nenhuma carteira com saldo ainda.</div></div>
</div>

<div class="secao hist">
  <h2>Seeds com historico de transacao (sem saldo atual)</h2>
  <div id="lista-hist"><div class="vazio">Nenhuma seed com historico ainda.</div></div>
</div>

<div class="cols">
  <div class="secao">
    <h2>Seeds passando agora</h2>
    <div class="feed" id="feed"></div>
  </div>
</div>

<script>
function fmt(n){return (n||0).toLocaleString('pt-BR');}

function setBadge(on){
  var b=document.getElementById('status-badge');
  b.textContent = on ? 'rodando' : 'parado';
  b.className = on ? 'status-running' : 'status-stopped';
  document.getElementById('btn-start').disabled = on;
  document.getElementById('btn-stop').disabled = !on;
}

function aplicaStats(s){
  document.getElementById('s-geradas').textContent = fmt(s.geradas);
  document.getElementById('s-vel').textContent = fmt(s.velocidade)+'/s';
  document.getElementById('s-ends').textContent = fmt(s.enderecos);
  document.getElementById('s-saldo').textContent = fmt(s.com_saldo);
  document.getElementById('s-hist').textContent = fmt(s.com_historico);
  if(typeof s.running !== 'undefined') setBadge(s.running);
  if(typeof s.real !== 'undefined'){
    document.getElementById('modo-real').textContent =
      s.real ? 'Filtros REAIS ligados.' : 'Modo DEMO (sem blooms): acertos plantados.';
  }
}

function itemHTML(r){
  var btc = (r.saldo_btc===null||typeof r.saldo_btc==='undefined') ? '?' : r.saldo_btc;
  return '<div class="item"><div class="frase">'+r.entrada+'</div>'+
         '<div class="meta">'+r.ts+' | '+r.tipo+' | '+r.endereco+
         ' | saldo '+btc+' BTC'+(r.wif?(' | WIF '+r.wif):'')+'</div></div>';
}

function carregaRegistros(){
  fetch('/seed3/api/registros').then(function(r){return r.json();}).then(function(rows){
    var cs=[], ch=[];
    rows.forEach(function(r){ (r.alerta? cs : ch).push(itemHTML(r)); });
    document.getElementById('lista-saldo').innerHTML =
      cs.length ? cs.join('') : '<div class="vazio">Nenhuma carteira com saldo ainda.</div>';
    document.getElementById('lista-hist').innerHTML =
      ch.length ? ch.join('') : '<div class="vazio">Nenhuma seed com historico ainda.</div>';
  });
}

document.getElementById('btn-start').onclick=function(){
  fetch('/seed3/api/start',{method:'POST'}).then(function(){setBadge(true);});
};
document.getElementById('btn-stop').onclick=function(){
  fetch('/seed3/api/stop',{method:'POST'}).then(function(){setBadge(false);});
};

fetch('/seed3/api/status').then(function(r){return r.json();}).then(aplicaStats);
carregaRegistros();

var feed=document.getElementById('feed');
var es=new EventSource('/seed3/api/events');
es.addEventListener('stats', function(e){ aplicaStats(JSON.parse(e.data)); });
es.addEventListener('sample', function(e){
  var d=JSON.parse(e.data);
  var el=document.createElement('div');
  el.innerHTML='<b>'+d.entrada+'</b> -&gt; '+d.endereco;
  feed.insertBefore(el, feed.firstChild);
  while(feed.childNodes.length>26) feed.removeChild(feed.lastChild);
});
es.addEventListener('achado', function(e){ carregaRegistros(); });
</script>
</body>
</html>"""
