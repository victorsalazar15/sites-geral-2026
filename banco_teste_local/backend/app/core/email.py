import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from app.core.config import settings


def send_email(to_email: str, subject: str, html_body: str) -> bool:
    """Sends an email via SMTP if configured. Returns False (never raises) when SMTP
    isn't configured or sending fails — callers should always keep a manual fallback
    (e.g. showing a link in the admin panel) rather than depending on this succeeding."""
    if not settings.smtp_host:
        return False

    message = MIMEMultipart("alternative")
    message["Subject"] = subject
    from_email = settings.smtp_from_email or settings.smtp_username
    message["From"] = f"{settings.smtp_from_name} <{from_email}>"
    message["To"] = to_email
    message.attach(MIMEText(html_body, "html"))

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
            server.starttls()
            if settings.smtp_username:
                server.login(settings.smtp_username, settings.smtp_password)
            server.sendmail(from_email, [to_email], message.as_string())
        return True
    except Exception:
        return False


def build_password_reset_email_html(user_name: str, reset_link: str) -> str:
    return f"""\
<!doctype html>
<html lang="pt-br">
<body style="margin:0;padding:0;background:#f5f6fa;font-family:system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;">
  <div style="max-width:480px;margin:0 auto;padding:32px 20px;">
    <div style="background:linear-gradient(135deg,#6b2fb3,#4b1f80);color:#fff;border-radius:16px 16px 0 0;padding:24px;">
      <div style="font-size:1.3rem;font-weight:800;">AçaíBank</div>
    </div>
    <div style="background:#ffffff;border-radius:0 0 16px 16px;padding:28px 24px;box-shadow:0 4px 16px rgba(31,36,48,0.08);">
      <p style="margin:0 0 12px;color:#1f2430;font-size:1rem;">Olá, {user_name}!</p>
      <p style="margin:0 0 20px;color:#6b7280;font-size:0.92rem;line-height:1.5;">
        Recebemos um pedido para redefinir a senha da sua conta AçaíBank. Toque no botão
        abaixo para criar uma nova senha. Este link expira em 1 hora.
      </p>
      <a href="{reset_link}"
         style="display:block;text-align:center;padding:14px;background:#6b2fb3;color:#fff;
                text-decoration:none;border-radius:12px;font-weight:700;font-size:0.95rem;">
        Redefinir minha senha
      </a>
      <p style="margin:20px 0 0;color:#6b7280;font-size:0.8rem;">
        Se você não pediu essa redefinição, pode ignorar este email com segurança.
      </p>
    </div>
  </div>
</body>
</html>
"""
