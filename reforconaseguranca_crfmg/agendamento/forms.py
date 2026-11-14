from flask_wtf import FlaskForm
from wtforms import HiddenField, PasswordField, StringField
from wtforms.validators import DataRequired, Email, Length, Optional, ValidationError

from security.validators import valida_cpf


class AgendamentoLoginForm(FlaskForm):
    cpf = StringField("CPF", validators=[DataRequired(message="Informe o CPF.")])
    senha = PasswordField("Senha", validators=[DataRequired(message="Digite sua senha.")])

    def validate_cpf(self, field):
        if not valida_cpf(field.data):
            raise ValidationError("Informe um CPF válido.")


class AgendamentoForm(FlaskForm):
    nome = StringField("Nome completo", validators=[DataRequired(message="Informe seu nome completo."), Length(max=180)])
    email = StringField("E-mail", validators=[DataRequired(message="Informe seu e-mail."), Email(message="Informe um e-mail válido.")])
    telefone = StringField("Telefone", validators=[Optional(), Length(max=20)])
    numero_inscricao = StringField("Número de Inscrição", validators=[Optional(), Length(max=60)])
    local = HiddenField(validators=[DataRequired(message="Selecione o local.")])
    servico = HiddenField(validators=[DataRequired(message="Selecione o serviço.")])
    data = HiddenField(validators=[DataRequired(message="Selecione a data.")])
    horario = HiddenField(validators=[DataRequired(message="Selecione o horário.")])
