from flask_wtf import FlaskForm
from wtforms import RadioField, StringField
from wtforms.validators import DataRequired, Length


class ConsultaFarmaceuticoForm(FlaskForm):
    tipo_busca = RadioField(
        "Buscar por",
        choices=[("nome", "Nome do profissional"), ("inscricao", "Inscrição no CRF/MG")],
        default="nome",
        validators=[DataRequired()],
    )
    valor_busca = StringField(
        "Nome ou inscrição",
        validators=[DataRequired(message="Informe o nome ou o número de inscrição."), Length(max=180)],
    )
