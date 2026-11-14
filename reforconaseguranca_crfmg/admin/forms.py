from flask_wtf import FlaskForm
from wtforms import IntegerField, PasswordField, SelectField, StringField
from wtforms.validators import DataRequired, Length, NumberRange, Optional


class AdminLoginForm(FlaskForm):
    senha = PasswordField("Senha", validators=[DataRequired(message="Digite a senha.")])


class NovoAndamentoForm(FlaskForm):
    texto = StringField(
        "Nova etapa",
        validators=[DataRequired(message="Descreva a nova etapa."), Length(max=280)],
    )


class SituacaoForm(FlaskForm):
    situacao = SelectField(
        "Situação do cadastro",
        choices=[
            ("pendente", "Pendente"),
            ("deferido", "Deferido"),
            ("indeferido", "Indeferido"),
            ("regular", "Regular"),
        ],
        validators=[DataRequired()],
    )


class ProtocoloForm(FlaskForm):
    protocolo = StringField("Protocolo", validators=[Optional(), Length(max=60)])
    inscricao_crfmg = StringField("Inscrição CRF-MG", validators=[Optional(), Length(max=60)])
    prazo_estimado_dias = IntegerField(
        "Prazo estimado (dias úteis)", validators=[DataRequired(message="Informe o prazo em dias."), NumberRange(min=1, max=365)]
    )
