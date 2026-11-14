"""
Configuracao do Gunicorn para producao (servidor Linux / aaPanel).

Rodar manualmente (dentro do venv):
    venv/bin/gunicorn --config gunicorn.conf.py wsgi:application

Na pratica quem chama isto e o servico systemd
(deploy/raphaelsouzaadvocacia.service).
"""

# Escuta apenas no localhost; o nginx do aaPanel faz o proxy reverso para ca.
# Use a MESMA porta aqui e no proxy do nginx. Se a 8000 ja estiver ocupada por
# outro projeto, troque nos dois lugares (aqui e em deploy/nginx-proxy.conf).
bind = "127.0.0.1:8000"

# 1 worker com varias threads: suficiente para um site de captacao de leads e
# mantem o limite de envios por IP (que fica em memoria) e o SQLite sem disputa
# entre processos. So aumente os workers se o trafego realmente justificar.
workers = 1
threads = 4
worker_class = "gthread"

timeout = 60
graceful_timeout = 30
keepalive = 5

# Logs vao para o journald do systemd.
# Ver com:  journalctl -u raphaelsouzaadvocacia -f
accesslog = "-"
errorlog = "-"
loglevel = "info"
