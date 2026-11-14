# utils/qr_generator.py

import os
import qrcode
from PIL import Image, ImageDraw
import requests

# =====================================================================
# GERADOR DE QR CODE
# =====================================================================

def gerar_qr_code(
    link: str,
    caminho_destino: str,
    cor: str = "black",
    fundo: str = "white",
    imagem_central: str | None = None,
    formato: str = "padrao"
):
    """
    Gera um QR Code usando EXATAMENTE a URL recebida.

    Regras:
    - Não altera a URL
    - Não remove parâmetros
    - Não adiciona nada automaticamente
    """

    if not link:
        raise ValueError("URL do QR vazia")

    link = link.strip()

    print(f"[QR] Gerando QR para: {link}")

    pasta_destino = os.path.dirname(caminho_destino)
    os.makedirs(pasta_destino, exist_ok=True)

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=4
    )

    qr.add_data(link)
    qr.make(fit=True)

    img_qr = qr.make_image(
        fill_color=cor,
        back_color=fundo
    ).convert("RGBA")

    # ==========================================================
    # LOGO CENTRAL
    # ==========================================================

    if imagem_central and os.path.exists(imagem_central):

        try:

            logo = Image.open(imagem_central).convert("RGBA")

            tamanho_logo = img_qr.size[0] // 4

            logo = logo.resize(
                (tamanho_logo, tamanho_logo),
                Image.LANCZOS
            )

            borda = 10

            fundo_logo = Image.new(
                "RGBA",
                (tamanho_logo + borda * 2, tamanho_logo + borda * 2),
                (255, 255, 255, 255)
            )

            mask = Image.new("L", fundo_logo.size, 0)

            draw = ImageDraw.Draw(mask)

            draw.ellipse(
                (0, 0, fundo_logo.size[0], fundo_logo.size[1]),
                fill=255
            )

            fundo_logo.paste(logo, (borda, borda), logo)

            pos = (
                (img_qr.size[0] - fundo_logo.size[0]) // 2,
                (img_qr.size[1] - fundo_logo.size[1]) // 2
            )

            img_qr.paste(fundo_logo, pos, mask)

        except Exception as e:
            print(f"[QR] erro logo: {e}")

    # ==========================================================
    # FORMATOS
    # ==========================================================

    if formato == "circulo":
        img_qr = _formatar_circular(img_qr)

    elif formato == "arredondado":
        img_qr = _formatar_arredondado(img_qr)

    # ==========================================================
    # SALVAR
    # ==========================================================

    img_qr.convert("RGB").save(caminho_destino)

    # permissão segura
    os.chmod(caminho_destino, 0o644)

    print("[QR] sucesso")

    return caminho_destino


# =====================================================================
# FORMATOS
# =====================================================================

def _formatar_circular(img: Image.Image) -> Image.Image:

    mask = Image.new("L", img.size, 0)
    draw = ImageDraw.Draw(mask)

    draw.ellipse(
        (0, 0, img.size[0], img.size[1]),
        fill=255
    )

    img.putalpha(mask)

    return img


def _formatar_arredondado(img: Image.Image) -> Image.Image:

    radius = 40

    mask = Image.new("L", img.size, 255)
    draw = ImageDraw.Draw(mask)

    draw.rounded_rectangle(
        (0, 0, img.size[0], img.size[1]),
        radius=radius,
        fill=255
    )

    img.putalpha(mask)

    return img


# =====================================================================
# GERAR QR PARA USUÁRIO
# =====================================================================

def ensure_qr(ctx: dict, force=False):

    import re

    user_id = ctx.get("id")
    nome_aluno = (ctx.get("nome") or "").strip()
    site_estacio = (ctx.get("site_estacio") or "").strip()

    if not user_id:
        raise ValueError("ctx sem id")

    if not site_estacio:
        raise ValueError("site_estacio vazio")

    if not nome_aluno:
        nome_aluno = f"aluno_{user_id}"

    nome_arquivo = re.sub(r"[^a-zA-Z0-9]", "_", nome_aluno).lower()

    qr_dir = os.environ.get("QR_DISK_DIR", "static/qrs")
    os.makedirs(qr_dir, exist_ok=True)

    filename = f"{nome_arquivo}_{user_id}.png"
    path = os.path.join(qr_dir, filename)

    redirect_url = f"https://qr.suaformacaoaqui.com/r/{user_id}"

    # =========================
    # NÃO FORÇADO E QR EXISTE
    # =========================

    if os.path.exists(path) and not force:

        qr_url_prefix = os.environ.get(
            "QR_URL_PREFIX",
            "/aluno/static/qrs"
        )

        img_url = f"{qr_url_prefix}/{filename}"

        return img_url, redirect_url

    # =========================
    # REGISTRAR NA API
    # =========================

    try:

        api_url = "https://qr.suaformacaoaqui.com/api/qrcode/aluno"
        token = os.environ.get("QR_API_TOKEN", "qr_api_2026")

        resp = requests.post(
            api_url,
            headers={
                "Authorization": f"Bearer {token}"
            },
            json={
                "nome": f"Aluno {nome_aluno}",
                "registro": str(user_id),
                "codigo_consulta": str(user_id),
                "url_destino": site_estacio,
                "cor": "black"
            },
            timeout=5
        )

        print("QR API STATUS:", resp.status_code)
        print("QR API RESP:", resp.text)

    except Exception as e:
        print("ERRO API QR:", e)

    # =========================
    # GERAR / REGERAR QR
    # =========================

    gerar_qr_code(
        link=redirect_url,
        caminho_destino=path
    )

    qr_url_prefix = os.environ.get(
        "QR_URL_PREFIX",
        "/aluno/static/qrs"
    )

    img_url = f"{qr_url_prefix}/{filename}"

    return img_url, redirect_url