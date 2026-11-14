from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    db_host: str = "localhost"
    db_port: int = 3306
    db_user: str = "root"
    db_password: str = ""
    db_name: str = "emprestimo_pessoal"

    secret_key: str = "troque-esta-chave"
    debug: bool = True

    admin_email: str = "admin@local"
    admin_senha: str = "admin123"

    # Conteudo da landing page publica
    empresa_nome: str = "Credito Pessoal"
    empresa_slogan: str = "Credito rapido, com regras claras"
    empresa_telefone: str = "(11) 90000-0000"
    empresa_whatsapp: str = "5511900000000"
    empresa_email: str = "contato@exemplo.com"
    taxa_padrao: float = 2.5
    valor_minimo: int = 500
    valor_maximo: int = 50000
    parcelas_maximo: int = 24

    @property
    def database_url(self) -> str:
        senha = f":{self.db_password}" if self.db_password else ""
        return (
            f"mysql+pymysql://{self.db_user}{senha}@{self.db_host}:{self.db_port}"
            f"/{self.db_name}?charset=utf8mb4"
        )

    @property
    def server_url(self) -> str:
        """URL do servidor sem a database, usada para criar o schema."""
        senha = f":{self.db_password}" if self.db_password else ""
        return f"mysql+pymysql://{self.db_user}{senha}@{self.db_host}:{self.db_port}/?charset=utf8mb4"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
