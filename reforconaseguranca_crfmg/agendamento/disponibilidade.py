"""Disponibilidade do calendario de agendamento.

O status "tem vaga / lotado" de cada DIA e simulado (pseudo-aleatorio, mas
estavel -- a mesma combinacao local+data sempre da o mesmo resultado, entao
a tela nao fica "piscando" disponibilidade diferente a cada carregamento).
Isso e proposital: ainda nao existe um painel de capacidade real por dia.

Ja a disponibilidade de HORARIO dentro de um dia "com vaga" e real: consulta
a tabela `agendamentos` e so mostra horarios/guiches que ninguem reservou
ainda.
"""

import calendar
import random
from datetime import date

from db.connection import query_all

from .dados import FERIADOS_FIXOS, TODOS_HORARIOS, get_local

STATUS_PASSADO = "passado"
STATUS_FECHADO = "fechado"
STATUS_DISPONIVEL = "disponivel"
STATUS_LOTADO = "lotado"

PROBABILIDADE_DIA_DISPONIVEL = 0.6


def _e_feriado(dia):
    return (dia.month, dia.day) in FERIADOS_FIXOS


def status_dia(local_codigo, dia, hoje=None):
    hoje = hoje or date.today()
    if dia < hoje:
        return STATUS_PASSADO
    if dia.weekday() >= 5:  # 5=sabado, 6=domingo
        return STATUS_FECHADO
    if _e_feriado(dia):
        return STATUS_FECHADO

    semente = f"{local_codigo}-{dia.isoformat()}"
    sorteio = random.Random(semente)
    return STATUS_DISPONIVEL if sorteio.random() < PROBABILIDADE_DIA_DISPONIVEL else STATUS_LOTADO


def status_mes(local_codigo, ano, mes):
    hoje = date.today()
    _, dias_no_mes = calendar.monthrange(ano, mes)
    return {
        date(ano, mes, dia).isoformat(): status_dia(local_codigo, date(ano, mes, dia), hoje)
        for dia in range(1, dias_no_mes + 1)
    }


def horarios_disponiveis(local_codigo, data_str):
    """Retorna uma lista de {horario, guiche} -- o guiche mostrado e o que
    seria de fato atribuido se a pessoa reservar aquele horario agora (o
    primeiro guiche livre, mesma regra de `proximo_guiche_livre`). Como o
    guiche so e confirmado de verdade no INSERT (ver confirmar() em
    agendamento/routes.py), uma reserva concorrente entre a consulta e o
    clique ainda e pega pela unique index -- isso aqui e so a previa."""
    dia = date.fromisoformat(data_str)
    if status_dia(local_codigo, dia) != STATUS_DISPONIVEL:
        return []

    local = get_local(local_codigo)
    if local is None:
        return []

    ocupados = query_all(
        "SELECT horario, guiche FROM agendamentos WHERE local_codigo = ? AND data_agendamento = ?",
        (local_codigo, data_str),
    )
    ocupados_set = {(linha["horario"], linha["guiche"]) for linha in ocupados}

    disponiveis = []
    for horario in TODOS_HORARIOS:
        guiche = next((g for g in local["guiches"] if (horario, g) not in ocupados_set), None)
        if guiche is not None:
            disponiveis.append({"horario": horario, "guiche": guiche})
    return disponiveis


def proximo_guiche_livre(local_codigo, data_str, horario):
    local = get_local(local_codigo)
    if local is None:
        return None

    ocupados = query_all(
        "SELECT guiche FROM agendamentos WHERE local_codigo = ? AND data_agendamento = ? AND horario = ?",
        (local_codigo, data_str, horario),
    )
    ocupados_set = {linha["guiche"] for linha in ocupados}
    return next((guiche for guiche in local["guiches"] if guiche not in ocupados_set), None)
