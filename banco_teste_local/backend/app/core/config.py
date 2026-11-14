from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./banco.db"
    secret_key: str = "change-this-secret-key-in-production"
    # The app's own PIN/biometric lock is what re-secures the session on reopen,
    # so the backend token itself should effectively never expire on its own —
    # only an explicit logout or reinstall should end the session.
    access_token_expire_minutes: int = 60 * 24 * 365 * 10
    algorithm: str = "HS256"
    admin_username: str = "admin"
    admin_password: str = "change-this-admin-password"

    public_web_base_url: str = "https://bank.diretordiploma.com"

    # Optional SMTP config for sending password-reset emails. Left blank by default —
    # when smtp_host is empty, email sending is skipped and the admin panel still shows
    # the reset link for manual delivery.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    smtp_from_name: str = "AçaíBank"


settings = Settings()
