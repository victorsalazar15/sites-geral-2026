import re

import requests

CEP_RE = re.compile(r"^\d{8}$")


def busca_cep(cep):
    """Consulta a ViaCEP e devolve {logradouro, bairro, cidade, uf} ou None
    se o CEP for invalido, nao existir, ou a consulta falhar por qualquer
    motivo (rede, timeout, resposta inesperada) -- nunca propaga excecao,
    o formulario sempre continua preenchivel manualmente."""
    digits = re.sub(r"\D", "", cep or "")
    if not CEP_RE.match(digits):
        return None

    try:
        resp = requests.get(f"https://viacep.com.br/ws/{digits}/json/", timeout=5)
        resp.raise_for_status()
        dados = resp.json()
    except (requests.RequestException, ValueError):
        return None

    if not isinstance(dados, dict) or dados.get("erro"):
        return None

    return {
        "logradouro": dados.get("logradouro") or "",
        "bairro": dados.get("bairro") or "",
        "cidade": dados.get("localidade") or "",
        "uf": dados.get("uf") or "",
    }
