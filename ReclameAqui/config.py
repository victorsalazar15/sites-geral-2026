# config.py
SECRET_KEY = "super-secret-key-mude-isso-em-producao"
DATABASE = "database.db"

# URL final após "sucesso" (ex: site real que você quer redirecionar)
FINAL_REDIRECT_URL = "https://www.reclameaqui.com.br/"  # ← mude para o que quiser

# Simulação: em produção usaria SMTP real e Twilio/SMS gateway
# Aqui vamos só simular (mostrar no console)
SIMULATE_EMAIL_OTP = True
SIMULATE_SMS_OTP = True