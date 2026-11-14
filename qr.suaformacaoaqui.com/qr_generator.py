from __future__ import annotations

import os
import hashlib
from datetime import datetime
from urllib.parse import urlencode

import qrcode
from db import conectar

# ================= CONFIG =================

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

STATIC_DIR = os.path.join(BASE_DIR, "static")

QR_DIR = os.environ.get("QR_DISK_DIR") or os.path.join(STATIC_DIR, "qrs")

QR_URL_PREFIX = os.environ.get("QR_URL_PREFIX") or "/aluno/static/qrs"

os.makedirs(QR_DIR, exist_ok=True)

# ================= HELPERS =================


def _safe(v):
    return "" if v is None else str(v).strip()


def _build_target_url(ctx: dict) -> str:
    """
    Constrói a URL final do QR
    usando dados do ctx
    """

    base = _safe(ctx.get("site_estacio"))

    codigo = (
        _safe(ctx.get("codigo_consulta"))
        or _safe(ctx.get("codigo_consulta_inativo"))
    )

    if not base or not codigo:
        return ""

    if "?" in base:
        return f"{base}{codigo}"

    return f"{base}?codigo_consulta={codigo}"


def _qr_filename(target_url: str, user_id: int | None) -> str:
    """
    Gera nome único baseado na URL
    """

    sha = hashlib.sha1(target_url.encode()).hexdigest()[:16]

    if user_id:
        return f"qr_{user_id}_{sha}.png"

    return f"qr_{sha}.png"


def _generate_qr_png(target_url: str, path: str):

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_Q,
        box_size=10,
        border=4,
    )

    qr.add_data(target_url)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")

    img.save(path)


# ================= DATABASE =================


def _load_qr_db(user_id: int):

    try:
        conn = conectar()
        cur = conn.cursor(dictionary=True)

        cur.execute(
            """
            SELECT qr_png, qr_png_mime
            FROM users
            WHERE id=%s
            """,
            (user_id,),
        )

        row = cur.fetchone()

        cur.close()
        conn.close()

        return row

    except Exception:
        return None


def _save_qr_db(user_id: int, png_bytes: bytes):

    try:

        conn = conectar()
        cur = conn.cursor()

        cur.execute(
            """
            UPDATE users
            SET qr_png=%s,
                qr_png_mime='image/png',
                qr_png_updated_at=%s
            WHERE id=%s
            """,
            (png_bytes, datetime.utcnow(), user_id),
        )

        conn.commit()
        cur.close()
        conn.close()

    except Exception as e:
        print(f"[QR][db][erro] {e}", flush=True)


# ================= MAIN =================


def ensure_qr(ctx: dict):
    """
    Garante que o QR existe
    e retorna:

        (img_url, target_url)
    """

    user_id = ctx.get("id")

    target_url = _build_target_url(ctx)

    if not target_url:
        return None, None

    fname = _qr_filename(target_url, user_id)

    disk_path = os.path.join(QR_DIR, fname)

    img_url = f"{QR_URL_PREFIX}/{fname}"

    # ================= DISK CACHE =================

    if os.path.isfile(disk_path) and os.path.getsize(disk_path) > 0:
        return img_url, target_url

    # ================= DB CACHE =================

    if user_id:

        row = _load_qr_db(user_id)

        if row and row.get("qr_png"):

            try:

                with open(disk_path, "wb") as f:
                    f.write(row["qr_png"])

                return img_url, target_url

            except Exception:
                pass

    # ================= GENERATE =================

    try:

        _generate_qr_png(target_url, disk_path)

        with open(disk_path, "rb") as f:
            png_bytes = f.read()

        if user_id:
            _save_qr_db(user_id, png_bytes)

        return img_url, target_url

    except Exception as e:

        print(f"[QR][generate][erro] {e}", flush=True)

        return None, None