#!/usr/bin/env python3
"""
Remove carimbo azul e logo/texto Estacio dos diplomas.
Lê PDF do stdin, escreve PDF limpo no stdout.
"""
import sys
import re
from io import BytesIO
from pypdf import PdfReader, PdfWriter


def is_blue_stamp(obj):
    """Verifica se o XObject é uma imagem de carimbo azul circular."""
    try:
        w = int(obj.get('/Width', 0))
        h = int(obj.get('/Height', 0))
        if w < 200 or abs(w - h) > max(w, h) * 0.25:
            return False
        cs = str(obj.get('/ColorSpace', ''))
        if 'RGB' not in cs and 'ICCBased' not in cs:
            return False
        data = obj.get_data()
        step = max(3, len(data) // 300)
        blue_pixels = 0
        colored_pixels = 0
        for i in range(0, len(data) - 2, step):
            r = data[i] if isinstance(data[i], int) else ord(data[i])
            g = data[i+1] if isinstance(data[i+1], int) else ord(data[i+1])
            b = data[i+2] if isinstance(data[i+2], int) else ord(data[i+2])
            # Ignorar pixels pretos (fundo transparente) e brancos
            if r < 10 and g < 10 and b < 10:
                continue
            if r > 240 and g > 240 and b > 240:
                continue
            colored_pixels += 1
            if b > r + 20 and b > g + 20 and b > 60:
                blue_pixels += 1
        return colored_pixels > 20 and blue_pixels / colored_pixels > 0.30
    except Exception:
        return False


def is_estacio_logo(obj):
    """Verifica se o XObject é o logo Estácio (imagem colorida wide ~4:1)."""
    try:
        w = int(obj.get('/Width', 0))
        h = int(obj.get('/Height', 0))
        if h == 0:
            return False
        ratio = w / h
        if ratio < 2.5 or ratio > 6.0 or w < 400:
            return False
        cs = str(obj.get('/ColorSpace', ''))
        if 'RGB' not in cs and 'ICCBased' not in cs:
            return False
        data = obj.get_data()
        # Logo Estácio tem tons de teal/ciano
        mid = len(data) // 2
        step = max(3, len(data) // 150)
        teal_pixels = 0
        total = 0
        for i in range(0, min(150, len(data) // step)):
            idx = mid + i * step
            if idx + 2 >= len(data):
                break
            r = data[idx] if isinstance(data[idx], int) else ord(data[idx])
            g = data[idx+1] if isinstance(data[idx+1], int) else ord(data[idx+1])
            b = data[idx+2] if isinstance(data[idx+2], int) else ord(data[idx+2])
            total += 1
            if b > r and g > r and b > 80 and g > 80:
                teal_pixels += 1
        return total > 0 and teal_pixels / total > 0.05
    except Exception:
        return False


def remove_xobjects_from_stream(streams, keys_to_remove):
    """Remove os comandos Do dos XObjects especificados nos streams."""
    removed = []
    for key in keys_to_remove:
        key_name = key.lstrip('/')
        pattern = r'q\n(?:[^\n]+\n){1,6}?/' + re.escape(key_name) + r' Do\nQ\n'
        for s in streams:
            raw = s.get_data()
            text = raw.decode('latin-1')
            cleaned = re.sub(pattern, '', text)
            if cleaned != text:
                s.set_data(cleaned.encode('latin-1'))
                removed.append(key)
    return removed


def get_streams(page):
    content = page.get('/Contents')
    if content is None:
        return []
    if hasattr(content, '__iter__') and not hasattr(content, 'get_data'):
        return list(content)
    return [content]


def clean_diploma_pdf(pdf_bytes):
    reader = PdfReader(BytesIO(pdf_bytes))
    writer = PdfWriter()

    for page in reader.pages:
        res = page.get('/Resources')
        xobj = res.get('/XObject') if res else None
        streams = get_streams(page)

        if xobj and streams:
            stamps = [k for k in xobj.keys()
                      if xobj[k].get('/Subtype') == '/Image' and is_blue_stamp(xobj[k])]
            logos = [k for k in xobj.keys()
                     if xobj[k].get('/Subtype') == '/Image' and is_estacio_logo(xobj[k])]
            to_remove = list(set(stamps + logos))
            if to_remove:
                remove_xobjects_from_stream(streams, to_remove)

        writer.add_page(page)

    output = BytesIO()
    writer.write(output)
    return output.getvalue()


if __name__ == '__main__':
    input_bytes = sys.stdin.buffer.read()
    output_bytes = clean_diploma_pdf(input_bytes)
    sys.stdout.buffer.write(output_bytes)
