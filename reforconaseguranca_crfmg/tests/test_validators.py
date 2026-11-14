import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from security.sanitize import clean_text
from security.validators import formata_cpf, valida_cpf, valida_senha_forte


def test_cpf_valido_real():
    assert valida_cpf("020.621.616-54") is True
    assert valida_cpf("02062161654") is True


def test_cpf_com_digitos_verificadores_errados():
    assert valida_cpf("020.621.616-55") is False
    assert valida_cpf("123.456.789-00") is False


def test_cpf_sequencia_repetida_rejeitada():
    assert valida_cpf("111.111.111-11") is False
    assert valida_cpf("000.000.000-00") is False


def test_cpf_tamanho_invalido():
    assert valida_cpf("123") is False
    assert valida_cpf("") is False
    assert valida_cpf(None) is False


def test_formata_cpf():
    assert formata_cpf("02062161654") == "020.621.616-54"


def test_senha_forte():
    assert valida_senha_forte("Abcde1!") is True
    assert valida_senha_forte("abcdef") is False  # sem maiuscula/numero/especial
    assert valida_senha_forte("ABCDEF1!") is False  # sem minuscula
    assert valida_senha_forte("Ab1!") is False  # curta demais


def test_clean_text_remove_caracteres_de_controle_e_colapsa_espacos():
    entrada = "Nome\x00 Com\t\tEspacos   \x07Estranhos\n"
    assert clean_text(entrada) == "Nome Com Espacos Estranhos"


def test_clean_text_preserva_conteudo_mas_nao_escapa_html():
    # A sanitizacao de texto livre NAO e a defesa contra XSS (isso e o
    # autoescape do Jinja2, testado em test_inscricao_flow.py). Aqui so
    # garantimos que o texto e mantido intacto para o autoescape funcionar.
    payload = "<script>alert(1)</script>"
    assert clean_text(payload) == payload


def test_clean_text_limita_tamanho():
    assert len(clean_text("a" * 500, max_length=50)) == 50
