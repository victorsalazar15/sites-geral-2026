# utils/pdf_proteger.py
"""
Aplica proteção por senha nos PDFs gerados/enviados.

Regras:
  - Sem senha de abertura  → qualquer pessoa abre, visualiza e imprime
  - Senha de proprietário  → necessária para editar, remover restrições, etc.
  - Permissões liberadas   → impressão alta resolução, impressão baixa resolução
  - Permissões bloqueadas  → edição de qualquer tipo, cópia de conteúdo, formulários
"""

import os
import shutil
import tempfile

OWNER_PASSWORD = "Scorpion@318"


def proteger_pdf(filepath: str) -> bool:
    """
    Protege o PDF em `filepath` IN-PLACE com as permissões definidas acima.
    Retorna True em caso de sucesso, False em caso de falha (sem interromper o fluxo).
    """
    if not os.path.isfile(filepath):
        print(f"[PDF-PROT][erro] arquivo não encontrado: {filepath}", flush=True)
        return False

    try:
        import pikepdf
        from pikepdf import Pdf, Encryption, Permissions

        tmp_fd, tmp_path = tempfile.mkstemp(suffix=".pdf")
        os.close(tmp_fd)

        try:
            with Pdf.open(filepath) as pdf:
                pdf.save(
                    tmp_path,
                    encryption=Encryption(
                        owner=OWNER_PASSWORD,
                        user="",          # sem senha de abertura
                        R=4,              # AES-128 (compatível com Acrobat 5+)
                        allow=Permissions(
                            print_highres=True,
                            print_lowres=True,
                            extract=False,
                            modify_annotation=False,
                            modify_assembly=False,
                            modify_form=False,
                            modify_other=False,
                        )
                    )
                )
            shutil.move(tmp_path, filepath)
            os.chmod(filepath, 0o644)  # garante leitura pelo nginx
            print(f"[PDF-PROT][ok] {os.path.basename(filepath)}", flush=True)
            return True

        except Exception as e:
            print(f"[PDF-PROT][erro ao salvar] {e}", flush=True)
            try:
                os.remove(tmp_path)
            except Exception:
                pass
            return False

    except ImportError:
        print("[PDF-PROT][warn] pikepdf não instalado — PDF gerado SEM proteção.", flush=True)
        return False
    except Exception as e:
        print(f"[PDF-PROT][erro inesperado] {e}", flush=True)
        return False
