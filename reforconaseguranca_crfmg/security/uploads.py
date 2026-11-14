"""Validacao de upload (diploma/RG do Passo 4).

Defesas aplicadas:
 - allow-list de extensao E de assinatura real do arquivo (magic bytes) --
   nunca confiar so na extensao ou no Content-Type informado pelo navegador.
 - limite de tamanho (reforcado tambem por MAX_CONTENT_LENGTH no Flask).
 - nome do arquivo trocado por um UUID; o nome original do usuario nunca e
   usado para montar um caminho em disco (evita path traversal).
 - arquivos gravados fora de static/, so acessiveis por rota autenticada.
"""

import uuid
from pathlib import Path

from werkzeug.utils import secure_filename

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB por arquivo (mesmo limite informado na pagina de anexos)

_SIGNATURES = {
    b"%PDF-": "application/pdf",
    b"\xff\xd8\xff": "image/jpeg",
    b"\x89PNG\r\n\x1a\n": "image/png",
}

_ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}


class UploadInvalido(Exception):
    pass


def _sniff_content_type(head_bytes):
    for signature, content_type in _SIGNATURES.items():
        if head_bytes.startswith(signature):
            return content_type
    return None


def valida_e_salva_upload(file_storage, destino_dir):
    """Recebe um werkzeug FileStorage, valida extensao + assinatura real do
    conteudo, e grava em `destino_dir` com um nome gerado por UUID.
    Retorna (nome_original_sanitizado, nome_armazenado, content_type, tamanho)."""
    if file_storage is None or not file_storage.filename:
        raise UploadInvalido("Nenhum arquivo enviado.")

    nome_original = secure_filename(file_storage.filename)
    extensao = Path(nome_original).suffix.lower()
    if extensao not in _ALLOWED_EXTENSIONS:
        raise UploadInvalido("Tipo de arquivo nao permitido. Envie PDF, JPG ou PNG.")

    head = file_storage.stream.read(16)
    file_storage.stream.seek(0)
    content_type = _sniff_content_type(head)
    if content_type is None:
        raise UploadInvalido("O conteudo do arquivo nao corresponde a um PDF/JPG/PNG valido.")

    file_storage.stream.seek(0, 2)  # fim do arquivo
    tamanho = file_storage.stream.tell()
    file_storage.stream.seek(0)
    if tamanho > MAX_UPLOAD_BYTES:
        raise UploadInvalido("Arquivo maior que o limite de 10 MB.")
    if tamanho == 0:
        raise UploadInvalido("Arquivo vazio.")

    destino_dir = Path(destino_dir)
    destino_dir.mkdir(parents=True, exist_ok=True)
    nome_armazenado = f"{uuid.uuid4().hex}{extensao}"
    file_storage.save(destino_dir / nome_armazenado)

    return nome_original, nome_armazenado, content_type, tamanho
