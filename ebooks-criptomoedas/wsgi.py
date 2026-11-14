"""
Ponto de entrada WSGI para servidores de producao (gunicorn, uWSGI).

    gunicorn --config gunicorn.conf.py wsgi:application

O servico systemd (deploy/raphaelsouzaadvocacia.service) ja chama assim.
"""

from app import app as application

if __name__ == "__main__":
    application.run()
