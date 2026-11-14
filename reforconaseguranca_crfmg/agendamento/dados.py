"""Dados estaticos do agendamento (locais, servicos, horarios). Nao muda com
frequencia o suficiente pra justificar tabela no banco -- se um dia precisar
ser editavel pelo admin, migra pra uma tabela igual fizemos com andamentos."""

LOCAIS = [
    {
        "codigo": "bh",
        "nome": "Belo Horizonte (Sede)",
        "endereco": "Rua Rodrigues Caldas, 493 - Santo Agostinho - Belo Horizonte (MG)",
        "guiches": ["Guichê 4", "Guichê 5"],
    },
    {
        "codigo": "leste",
        "nome": "Leste de Minas",
        "endereco": "Rua Sete de Setembro, 2716 (Edifício Medical Center) - Sala 904 Centro - Governador Valadares/MG",
        "guiches": ["Guichê 1"],
    },
    {
        "codigo": "norte",
        "nome": "Norte de Minas",
        "endereco": "R. Correia Machado, 1025 - salas 403/404 - Centro - Montes Claros/MG. CEP: 39.400-090",
        "guiches": ["Guichê 1"],
    },
    {
        "codigo": "sul",
        "nome": "Sul de Minas",
        "endereco": "Rua São José, 336 (Espaço S) - Centro - Pouso Alegre/MG",
        "guiches": ["Guichê 1"],
    },
    {
        "codigo": "triangulo",
        "nome": "Triângulo Mineiro",
        "endereco": "R. Bahia, 1220 - Bairro Brasil - Uberlândia/MG",
        "guiches": ["Guichê 1"],
    },
    {
        "codigo": "aco",
        "nome": "Vale do Aço",
        "endereco": "Rua Vinhático, 15 (Edifício Horto Office) - Sala 905, Bairro Horto - Ipatinga/MG",
        "guiches": ["Guichê 1"],
    },
    {
        "codigo": "mata",
        "nome": "Zona da Mata",
        "endereco": "Ladeira Alexandre Leonel, nº 113 - Elevador/Andar A - B.q Spazio Coworking - Sala 07 Bairro São Mateus - Juiz de Fora/MG. CEP: 36.033.240",
        "guiches": ["Guichê 1"],
    },
]

SERVICOS = [
    {
        "codigo": "conclusao_inscricao",
        "nome": "Conclusão da inscrição on-line (DEFINITIVA, TRANSFERÊNCIA, SECUNDÁRIA E REATIVAÇÃO)",
        "aviso": (
            "ATENÇÃO: Favor aguardar retorno da análise de sua solicitação via e-mail do CRF/MG. "
            "Somente após parecer positivo da solicitação você deve realizar o AGENDAMENTO. Não será "
            "realizado atendimento presencial antes da conclusão da solicitação da inscrição on-line. "
            "Para conclusão das inscrições on-line (DEFINITIVA, TRANSFERÊNCIA, SECUNDÁRIA E REATIVAÇÃO) "
            "comparecer presencialmente de posse dos seguintes documentos: * Diploma original e cópia "
            "(frente e verso) para diplomas físicos. Duas cópias impressas para os diplomas digitais. "
            "* Histórico original. * Documentos pessoais originais. * E duas fotos 3x4 de frente, recentes "
            "com fundo branco. Para transferência ou inscrição secundária é necessário apresentar a "
            "certidão de transferência e CIP - Carteira de Identidade Profissional (marrom). O boleto será "
            "emitido no ato da inscrição. ATENÇÃO: As inscrições PROVISÓRIAS são realizadas totalmente de "
            "forma on-line."
        ),
    },
    {
        "codigo": "segunda_via_cip",
        "nome": "Emissão de 2ª via de Carteira (CIP) e/ou Cédula de Identidade Profissional (CI)",
        "aviso": (
            "Compareça com um documento de identidade oficial com foto e o comprovante de pagamento da "
            "taxa de emissão da 2ª via."
        ),
    },
    {
        "codigo": "provisoria_definitiva",
        "nome": "Transformação de inscrição provisória para definitiva",
        "aviso": (
            "Compareça com o diploma original e cópia (frente e verso), ou certidão de conclusão de "
            "curso, além dos documentos pessoais originais."
        ),
    },
]

HORARIOS_MANHA = ["08:00", "08:30", "09:00", "09:30", "10:00", "10:30", "11:00", "11:30"]
HORARIOS_TARDE = ["13:00", "13:30", "14:00", "14:30", "15:00", "15:30", "16:00", "16:30"]
TODOS_HORARIOS = HORARIOS_MANHA + HORARIOS_TARDE

# Feriados nacionais de data fixa. Feriados moveis (Carnaval, Corpus Christi,
# Sexta-feira Santa) nao entram aqui de proposito -- exigiriam calculo de
# Pascoa, e por enquanto a disponibilidade do calendario ja e simulada.
FERIADOS_FIXOS = {
    (1, 1),   # Confraternizacao Universal
    (4, 21),  # Tiradentes
    (5, 1),   # Dia do Trabalho
    (9, 7),   # Independencia
    (10, 12), # Nossa Senhora Aparecida
    (11, 2),  # Finados
    (11, 15), # Proclamacao da Republica
    (12, 25), # Natal
}


def get_local(codigo):
    return next((item for item in LOCAIS if item["codigo"] == codigo), None)


def get_servico(codigo):
    return next((item for item in SERVICOS if item["codigo"] == codigo), None)
