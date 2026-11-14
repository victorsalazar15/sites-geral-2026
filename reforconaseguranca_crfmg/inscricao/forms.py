from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField, FileRequired, MultipleFileField
from wtforms import (
    BooleanField,
    DateField,
    PasswordField,
    RadioField,
    SelectField,
    StringField,
)
from wtforms.validators import (
    DataRequired,
    Email,
    EqualTo,
    Length,
    Optional,
    Regexp,
    ValidationError,
)

from security.validators import valida_celular, valida_cpf, valida_senha_forte

# Lista curada dos orgaos expedidores de RG mais comuns (subconjunto da lista
# completa do site original, que tem ~150 orgaos). Os codigos/labels sao os
# mesmos usados no site oficial.
ORGAOS_EMISSORES = [
    ("SSP", "SSP - Secretaria de Estado da Segurança Pública"),
    ("DETRAN", "DETRAN - Departamento Estadual de Trânsito"),
    ("PC", "PC - Polícia Civil"),
    ("PM", "PM - Polícia Militar"),
    ("PF", "PF - Polícia Federal"),
    ("IIRGD", "IIRGD - Instituto de Identificação Ricardo Gumbleton Daunt"),
    ("IFP", "IFP - Instituto Félix Pacheco"),
    ("IGP", "IGP - Instituto Geral de Perícias"),
    ("ITEP", "ITEP - Instituto Técnico-Científico de Perícia"),
    ("DIC", "DIC - Diretoria de Identificação Civil"),
    ("EB", "EB - Exército Brasileiro"),
    ("MB", "MB - Marinha do Brasil"),
    ("FAB", "FAB - Força Aérea Brasileira"),
    ("CRF", "CRF - Conselho Regional de Farmácia"),
    ("OAB", "OAB - Ordem dos Advogados do Brasil"),
    ("CREA", "CREA - Conselho Regional de Engenharia e Agronomia"),
    ("CRM", "CRM - Conselho Regional de Medicina"),
    ("COREN", "COREN - Conselho Regional de Enfermagem"),
    ("CTPS", "CTPS - Carteira de Trabalho e Previdência Social"),
    ("TRE", "TRE - Tribunal Regional Eleitoral"),
    ("TJ", "TJ - Tribunal de Justiça"),
    ("FUNAI", "FUNAI - Fundação Nacional do Índio"),
    ("XXX", "XXX - Órgão Estrangeiro"),
    ("ZZZ", "ZZZ - Outro"),
]

ESTADO_CIVIL_OPCOES = [
    ("S", "Solteiro(a)"), ("C", "Casado(a)"), ("D", "Divorciado(a)"),
    ("V", "Viúvo(a)"), ("Q", "Desquitado(a)"), ("O", "Outros"),
]

TIPO_SANGUINEO_OPCOES = [
    ("A+", "A+"), ("A-", "A-"), ("B+", "B+"), ("B-", "B-"),
    ("AB+", "AB+"), ("AB-", "AB-"), ("O+", "O+"), ("O-", "O-"),
]

ESTADOS_BR = [
    ("AC", "Acre"), ("AL", "Alagoas"), ("AM", "Amazonas"), ("AP", "Amapá"),
    ("BA", "Bahia"), ("CE", "Ceará"), ("DF", "Distrito Federal"), ("ES", "Espírito Santo"),
    ("GO", "Goiás"), ("MA", "Maranhão"), ("MG", "Minas Gerais"), ("MS", "Mato Grosso do Sul"),
    ("MT", "Mato Grosso"), ("PA", "Pará"), ("PB", "Paraíba"), ("PE", "Pernambuco"),
    ("PI", "Piauí"), ("PR", "Paraná"), ("RJ", "Rio de Janeiro"), ("RN", "Rio Grande do Norte"),
    ("RO", "Rondônia"), ("RR", "Roraima"), ("RS", "Rio Grande do Sul"), ("SC", "Santa Catarina"),
    ("SP", "São Paulo"), ("SE", "Sergipe"), ("TO", "Tocantins"),
]


def campo_cpf_valido(form, field):
    if not valida_cpf(field.data):
        raise ValidationError("CPF inválido.")


class Passo00Form(FlaskForm):
    cpf = StringField("CPF", validators=[DataRequired(message="Informe o CPF."), campo_cpf_valido])
    tipo_inscricao = RadioField(
        "Inscrever-me como",
        choices=[("farmaceutico", "Farmacêutico"), ("tecnico", "Técnico em Análises Clínicas")],
        default="farmaceutico",
        validators=[DataRequired(message="Selecione o tipo de inscrição.")],
    )


class LoginForm(FlaskForm):
    senha = PasswordField("Senha", validators=[DataRequired(message="Digite sua senha.")])


class Passo01Form(FlaskForm):
    nome = StringField("Nome", validators=[DataRequired(), Length(max=180)])
    data_nascimento = DateField("Data de Nascimento", format="%d/%m/%Y", validators=[DataRequired()])
    sexo = SelectField("Sexo", choices=[("", "-Selecione-"), ("F", "Feminino"), ("M", "Masculino"), ("O", "Outro")], validators=[DataRequired()])
    nacionalidade = SelectField(
        "Nacionalidade",
        choices=[("", "-Selecione-"), ("brasileira", "Brasileira"), ("naturalizado", "Estrangeira Naturalizada"), ("estrangeira", "Estrangeira Não Naturalizada")],
        validators=[DataRequired()],
    )
    uf_naturalidade = SelectField("UF Naturalidade", choices=[("", "Selecione")] + ESTADOS_BR, validators=[Optional()])
    naturalidade = SelectField(
        "Cidade de Naturalidade", choices=[("", "Selecione")], validate_choice=False, validators=[Optional(), Length(max=120)]
    )
    passaporte = StringField("Passaporte", validators=[Optional(), Length(max=30)])
    pais_origem = StringField("País de Origem", validators=[Optional(), Length(max=80)])
    naturalidade_estrangeira = StringField("Cidade de Naturalidade (estrangeira)", validators=[Optional(), Length(max=120)])

    identidade_rg = StringField("RG", validators=[Optional(), Length(max=20)])
    identidade_data_emissao = DateField("Data Expedição", format="%d/%m/%Y", validators=[Optional()])
    uf_identidade = SelectField("UF Expedição", choices=[("", "-Selecione-")] + ESTADOS_BR, validators=[Optional()])
    orgao_emissor = SelectField("Órgão Expedidor", choices=[("", "-Selecione-")] + ORGAOS_EMISSORES, validators=[Optional()])

    estado_civil = SelectField("Estado Civil", choices=[("", "-Selecione-")] + ESTADO_CIVIL_OPCOES, validators=[DataRequired()])
    tipo_sanguineo = SelectField("Grupo Sanguíneo e Fator RH", choices=[("", "-Selecione-")] + TIPO_SANGUINEO_OPCOES, validators=[DataRequired()])

    certificado_militar = StringField("Certificado Militar", validators=[Optional(), Length(max=30)])
    titulo_eleitoral = StringField("Título Eleitoral", validators=[Optional(), Regexp(r"^\d{0,12}$", message="Somente números, até 12 dígitos.")])
    titulo_eleitoral_zona = StringField("Zona", validators=[Optional(), Regexp(r"^\d{0,3}$", message="Somente números, até 3 dígitos.")])
    titulo_eleitoral_secao = StringField("Seção", validators=[Optional(), Regexp(r"^\d{0,4}$", message="Somente números, até 4 dígitos.")])
    uf_titulo_eleitoral = SelectField("UF Título Eleitoral", choices=[("", "-Selecione-")] + ESTADOS_BR, validators=[Optional()])

    nome_mae = StringField("Nome da Mãe", validators=[DataRequired(), Length(max=180)])
    nome_pai = StringField("Nome do Pai", validators=[Optional(), Length(max=180)])

    email = StringField("Email", validators=[DataRequired(), Email(message="Email inválido."), Length(max=254)])
    celular = StringField("Celular", validators=[DataRequired(message="Informe o celular.")])
    telefone = StringField("Telefone", validators=[Optional()])

    senha = PasswordField("Senha", validators=[Optional()])
    senha_confirmacao = PasswordField(
        "Confirme a senha",
        validators=[Optional(), EqualTo("senha", message="As senhas não coincidem.")],
    )

    def validate_celular(self, field):
        if field.data and not valida_celular(field.data):
            raise ValidationError("Celular inválido.")

    def validate_senha(self, field):
        if field.data and not valida_senha_forte(field.data):
            raise ValidationError(
                "A senha deve ter 6+ caracteres, maiúscula, minúscula, número e caractere especial."
            )

    def validate_uf_naturalidade(self, field):
        if self.nacionalidade.data == "brasileira" and not field.data:
            raise ValidationError("Informe a UF de naturalidade.")

    def validate_naturalidade(self, field):
        if self.nacionalidade.data == "brasileira" and not field.data:
            raise ValidationError("Informe a cidade de naturalidade.")

    def validate_passaporte(self, field):
        if self.nacionalidade.data in ("naturalizado", "estrangeira") and not field.data:
            raise ValidationError("Informe o passaporte.")

    def validate_pais_origem(self, field):
        if self.nacionalidade.data in ("naturalizado", "estrangeira") and not field.data:
            raise ValidationError("Informe o país de origem.")

    def validate_naturalidade_estrangeira(self, field):
        if self.nacionalidade.data in ("naturalizado", "estrangeira") and not field.data:
            raise ValidationError("Informe a cidade de naturalidade.")

    def validate_identidade_rg(self, field):
        if self.nacionalidade.data == "brasileira" and not field.data:
            raise ValidationError("Informe o RG.")


class Passo02Form(FlaskForm):
    cep = StringField("CEP", validators=[DataRequired(message="Informe o CEP."), Regexp(r"^\d{5}-?\d{3}$", message="CEP inválido.")])
    logradouro = StringField("Endereço Residencial", validators=[DataRequired(message="Informe o endereço."), Length(max=180)])
    numero = StringField("Número", validators=[DataRequired(message="Informe o número."), Length(max=10)])
    complemento = StringField("Complemento", validators=[Optional(), Length(max=120)])
    bairro = StringField("Bairro", validators=[DataRequired(message="Informe o bairro."), Length(max=120)])
    uf = SelectField("UF", choices=ESTADOS_BR, default="MG", validators=[DataRequired(message="Selecione a UF.")])
    cidade = SelectField(
        "Cidade", choices=[("", "Selecione")], validate_choice=False,
        validators=[DataRequired(message="Selecione a cidade.")],
    )


FORMAS_INGRESSO = [
    ("primaria", "Inscrição Primária"),
    ("secundaria", "Inscrição Secundária"),
    ("transferencia", "Transferência"),
]


class Passo03Form(FlaskForm):
    forma_ingresso = SelectField(
        "Forma de Ingresso",
        choices=[("", "-Selecione-")] + FORMAS_INGRESSO,
        validators=[DataRequired(message="Selecione a forma de ingresso.")],
    )


class Passo04Form(FlaskForm):
    instituicao = StringField("Instituição de Ensino", validators=[DataRequired(message="Informe a instituição de ensino."), Length(max=180)])
    data_colacao_grau = DateField("Data Colação de Grau", format="%d/%m/%Y", validators=[DataRequired(message="Informe a data de colação de grau.")])
    uf_instituicao = SelectField("UF Instituição de Ensino", choices=ESTADOS_BR, default="MG", validators=[DataRequired(message="Selecione a UF.")])
    cidade_instituicao = SelectField(
        "Cidade Instituição de Ensino", choices=[("", "Selecione")], validate_choice=False,
        validators=[DataRequired(message="Selecione a cidade.")],
    )


class Passo05Form(FlaskForm):
    aceite_veracidade = BooleanField(
        "Declaro, para os devidos fins, que as informações contidas no formulário preenchido são verdadeiras e "
        "assumo o compromisso de apresentar, quando solicitado, os comprovantes originais, bem como as "
        "penalidades por quaisquer informações falsas.",
        validators=[DataRequired(message="É necessário aceitar esta declaração para continuar.")],
    )
    aceite_responsabilidade = BooleanField(
        "Declaro para os devidos fins e em especial perante o CRF/MG não estar impedido de exercer a profissão "
        "e que após a efetivação de minha inscrição estarei sujeito ao pagamento da respectiva anuidade nos "
        "termos da Lei Federal nº 3820/60 e Lei Federal nº 12.514/2011. Declaro ainda que o fato gerador para "
        "cobrança de anuidade é a inscrição, sendo irrelevante o exercício da profissão.",
        validators=[DataRequired(message="É necessário aceitar esta declaração para continuar.")],
    )


DOCUMENTO_ALLOWED = FileAllowed(["pdf", "jpg", "jpeg", "png"], "Envie um PDF, JPG ou PNG.")


class AnexosForm(FlaskForm):
    rg_frente = FileField("RG - Frente", validators=[FileRequired(message="Anexe a frente do RG."), DOCUMENTO_ALLOWED])
    rg_verso = FileField("RG - Verso", validators=[FileRequired(message="Anexe o verso do RG."), DOCUMENTO_ALLOWED])
    cpf_arquivo = FileField("CPF", validators=[FileRequired(message="Anexe o CPF."), DOCUMENTO_ALLOWED])
    titulo_eleitor = FileField("Título de Eleitor", validators=[FileRequired(message="Anexe o título de eleitor."), DOCUMENTO_ALLOWED])
    diploma = MultipleFileField(
        "Diploma de Graduação OU Declaração de Colação de Grau",
        validators=[FileRequired(message="Anexe o diploma ou a declaração de colação de grau."), DOCUMENTO_ALLOWED],
    )
    historico = MultipleFileField(
        "Histórico Graduação",
        validators=[FileRequired(message="Anexe o histórico de graduação."), DOCUMENTO_ALLOWED],
    )
    outros = MultipleFileField("Outros", validators=[Optional(), DOCUMENTO_ALLOWED])
