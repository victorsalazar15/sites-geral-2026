"""Captura opcional de request/response completos, usada tanto pelo proxy
TLS (443) quanto pelo HTTP (80) quando uma regra tem capture_body ligado
(ver dns_engine/resolver.py). So entra em acao nesse caso especifico --
trafego sem essa flag nunca passa por aqui, continua indo pelo
relay_bidirectional transparente de sempre (proxy/relay.py), sem nenhuma
mudanca de comportamento.
"""
import asyncio
import logging

from db import database as db
from dns_engine.resolver import rule_store
from proxy.relay import relay_bidirectional

logger = logging.getLogger("proxy.capture")

# Limite por direcao (request/response). Da pra ver texto/JSON/HTML por
# inteiro na grande maioria dos casos, sem deixar o banco crescer sem
# controle com video/imagem/download grande -- o repasse pro cliente
# continua completo, so a copia guardada e que fica truncada.
MAX_CAPTURE_BYTES = 262144

# Quando a resposta nao tem Content-Length nem chunked (raro, mas existe --
# HTTP/1.0 ou servidor que so fecha a conexao no fim), da esse tanto de
# tempo pra capturar o que vier antes de desistir e liberar a conexao pro
# repasse transparente normal -- sem isso a captura ficaria esperando pra
# sempre por uma conexao keep-alive que nunca fecha sozinha.
_UNBOUNDED_BODY_TIMEOUT = 3.0


def _content_length(headers: bytes) -> int | None:
    for line in headers.split(b"\r\n")[1:]:
        if line.lower().startswith(b"content-length:"):
            try:
                return int(line.split(b":", 1)[1].strip())
            except ValueError:
                return None
    return None


def _is_chunked(headers: bytes) -> bool:
    for line in headers.split(b"\r\n")[1:]:
        if line.lower().startswith(b"transfer-encoding:") and b"chunked" in line.lower():
            return True
    return False


async def _relay_exact(reader: asyncio.StreamReader, writer: asyncio.StreamWriter, n: int, buffer: bytearray, max_bytes: int):
    """Repassa exatamente n bytes (corpo de tamanho conhecido via
    Content-Length), guardando uma copia limitada."""
    remaining = n
    while remaining > 0:
        chunk = await reader.read(min(65536, remaining))
        if not chunk:
            break
        writer.write(chunk)
        await writer.drain()
        remaining -= len(chunk)
        if len(buffer) < max_bytes:
            buffer.extend(chunk[: max_bytes - len(buffer)])


async def _relay_chunked(reader: asyncio.StreamReader, writer: asyncio.StreamWriter, buffer: bytearray, max_bytes: int):
    """Repassa um corpo chunked (RFC 7230 4.1) byte a byte igual chegou,
    guardando so os dados decodificados (sem os marcadores de tamanho)."""
    while True:
        size_line = await reader.readline()
        if not size_line:
            break
        writer.write(size_line)
        await writer.drain()
        try:
            size = int(size_line.split(b";", 1)[0].strip(), 16)
        except ValueError:
            break
        if size == 0:
            trailer = await reader.readuntil(b"\r\n\r\n")
            writer.write(trailer)
            await writer.drain()
            break
        chunk_data = await reader.readexactly(size + 2)  # +2 = \r\n final do chunk
        writer.write(chunk_data)
        await writer.drain()
        if len(buffer) < max_bytes:
            buffer.extend(chunk_data[:-2][: max_bytes - len(buffer)])


async def _read_exact_buffered(reader: asyncio.StreamReader, n: int) -> bytes:
    """Le exatamente n bytes SEM repassar ainda -- usado quando o corpo
    pode precisar ser alterado antes de mandar pro cliente (match&replace),
    entao nao da pra ir escrevendo enquanto le."""
    data = bytearray()
    remaining = n
    while remaining > 0:
        chunk = await reader.read(min(65536, remaining))
        if not chunk:
            break
        data.extend(chunk)
        remaining -= len(chunk)
    return bytes(data)


async def _read_chunked_buffered(reader: asyncio.StreamReader, max_bytes: int) -> bytes:
    """Le e decodifica um corpo chunked inteiro SEM repassar ainda (ver
    _read_exact_buffered) -- para de acumular alem de max_bytes*4 (corpo
    grande demais nao serve pra substituicao mesmo, so evita estourar
    memoria com algo gigante)."""
    body = bytearray()
    while True:
        size_line = await reader.readline()
        if not size_line:
            break
        try:
            size = int(size_line.split(b";", 1)[0].strip(), 16)
        except ValueError:
            break
        if size == 0:
            await reader.readuntil(b"\r\n\r\n")
            break
        chunk_data = await reader.readexactly(size + 2)
        if len(body) < max_bytes * 4:
            body.extend(chunk_data[:-2])
    return bytes(body)


def _apply_replace(body: bytes, find_text: str, with_text: str) -> bytes:
    if not find_text:
        return body
    try:
        find_bytes = find_text.encode("utf-8")
        with_bytes = (with_text or "").encode("utf-8")
    except Exception:
        return body
    return body.replace(find_bytes, with_bytes)


def _headers_for_replaced_body(headers: bytes, new_len: int) -> bytes:
    """Reescreve os cabecalhos pra bater com um corpo que foi trocado --
    remove Transfer-Encoding: chunked (o corpo substituido sempre sai como
    bloco unico, com Content-Length certo) e ajusta/adiciona Content-Length."""
    lines = [l for l in headers.split(b"\r\n") if not l.lower().startswith(b"transfer-encoding:")]
    for i, line in enumerate(lines):
        if line.lower().startswith(b"content-length:"):
            lines[i] = b"Content-Length: " + str(new_len).encode()
            return b"\r\n".join(lines)
    lines.insert(1, b"Content-Length: " + str(new_len).encode())
    return b"\r\n".join(lines)


async def _relay_until_idle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter, buffer: bytearray, max_bytes: int, timeout: float):
    """Sem Content-Length nem chunked pra saber onde o corpo termina --
    repassa e captura o que chegar dentro do prazo, sem fechar a conexao
    (quem chama decide o que fazer com ela depois)."""
    try:
        while True:
            chunk = await asyncio.wait_for(reader.read(65536), timeout=timeout)
            if not chunk:
                break
            writer.write(chunk)
            await writer.drain()
            if len(buffer) < max_bytes:
                buffer.extend(chunk[: max_bytes - len(buffer)])
    except (asyncio.TimeoutError, ConnectionResetError, BrokenPipeError, asyncio.IncompleteReadError):
        pass


def _split_head_body(buf: bytes) -> tuple[bytes, bytes]:
    idx = buf.find(b"\r\n\r\n")
    if idx == -1:
        return buf, b""
    return buf[:idx], buf[idx + 4:]


def _parse_response_status(head: bytes) -> int | None:
    try:
        first_line = head.split(b"\r\n", 1)[0].decode("latin-1", errors="replace")
        return int(first_line.split(" ", 2)[1])
    except Exception:
        return None


def _decode_best_effort(data: bytes) -> str:
    # Melhor esforco: texto/JSON/HTML fica legivel; binario (imagem, video,
    # etc.) aparece com caracteres de substituicao em vez de travar a
    # captura -- aceitavel pra uma tela de depuracao, nao precisa ser
    # byte-perfeito.
    return data.decode("utf-8", errors="replace")


async def relay_and_capture(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    up_reader: asyncio.StreamReader,
    up_writer: asyncio.StreamWriter,
    head: bytes,
    domain: str,
    path: str,
    method: str,
    device_token: str | None,
    rule=None,
):
    """Repassa a PRIMEIRA requisicao/resposta dessa conexao e grava a
    captura assim que ela termina -- sem esperar a conexao fechar (conexao
    HTTP/1.1 keep-alive pode continuar aberta por muito tempo depois disso,
    reaproveitada pra outras paginas). Só depois de gravar, o resto da
    conexao (se continuar sendo usada) passa a ser um repasse transparente
    normal, sem captura -- e assim que um proxy de depuracao de verdade
    funciona: cada troca aparece na hora que acontece.

    Se a regra tiver replace_response_find preenchido (match&replace, tipo
    Burp Suite), o corpo da resposta e substituido em tempo real antes de
    chegar no aparelho -- so funciona pra corpo de tamanho conhecido
    (Content-Length ou chunked) e dentro do limite de captura, senao o
    corpo so e repassado/capturado normal, sem alteracao."""
    req_buf = bytearray(head)
    req_len = _content_length(head)
    if req_len:
        await _relay_exact(reader, up_writer, req_len, req_buf, MAX_CAPTURE_BYTES)
    elif _is_chunked(head):
        await _relay_chunked(reader, up_writer, req_buf, MAX_CAPTURE_BYTES)
    await up_writer.drain()

    resp_buf = bytearray()
    try:
        resp_head = await asyncio.wait_for(up_reader.readuntil(b"\r\n\r\n"), timeout=15.0)
    except (asyncio.TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError, ConnectionResetError):
        resp_head = b""

    find_text = getattr(rule, "replace_response_find", None) if rule else None

    if resp_head:
        resp_len = _content_length(resp_head)
        is_chunked = _is_chunked(resp_head)
        can_replace = find_text and (
            (resp_len is not None and resp_len <= MAX_CAPTURE_BYTES) or is_chunked
        )

        if can_replace:
            if resp_len is not None:
                body = await _read_exact_buffered(up_reader, resp_len)
            else:
                body = await _read_chunked_buffered(up_reader, MAX_CAPTURE_BYTES)
            new_body = _apply_replace(body, find_text, getattr(rule, "replace_response_with", "") or "")
            out_head = _headers_for_replaced_body(resp_head, len(new_body)) if new_body != body else resp_head
            writer.write(out_head)
            writer.write(new_body)
            await writer.drain()
            resp_buf.extend(out_head)
            resp_buf.extend(new_body[:MAX_CAPTURE_BYTES])
        else:
            writer.write(resp_head)
            await writer.drain()
            resp_buf.extend(resp_head)
            if resp_len:
                await _relay_exact(up_reader, writer, resp_len, resp_buf, MAX_CAPTURE_BYTES)
            elif is_chunked:
                await _relay_chunked(up_reader, writer, resp_buf, MAX_CAPTURE_BYTES)
            else:
                await _relay_until_idle(up_reader, writer, resp_buf, MAX_CAPTURE_BYTES, _UNBOUNDED_BODY_TIMEOUT)

    db.fire_and_forget(_persist(domain, path, method, device_token, bytes(req_buf), bytes(resp_buf)))

    # A partir daqui e so repasse transparente comum (sem captura), pro caso
    # de o cliente reaproveitar essa mesma conexao (keep-alive) -- se ele so
    # fechar, os pumps abaixo retornam quase na hora.
    await relay_bidirectional(reader, writer, up_reader, up_writer)


async def _persist(domain, path, method, device_token, req_bytes: bytes, resp_bytes: bytes):
    req_head, req_body = _split_head_body(req_bytes)
    resp_head, resp_body = _split_head_body(resp_bytes)
    ok = bool(resp_head)
    try:
        await db.save_captured_content(
            domain=domain,
            device_token=device_token,
            path=path,
            method=method,
            request_headers=_decode_best_effort(req_head),
            request_body=_decode_best_effort(req_body),
            request_truncated=len(req_bytes) >= MAX_CAPTURE_BYTES,
            response_status=_parse_response_status(resp_head) if resp_head else None,
            response_headers=_decode_best_effort(resp_head),
            response_body=_decode_best_effort(resp_body),
            response_truncated=len(resp_bytes) >= MAX_CAPTURE_BYTES,
            status="ok" if ok else "error",
            error_detail=None if ok else "sem resposta do servidor real (upstream fechou sem responder)",
        )
    except Exception:
        logger.exception("falha ao salvar captura de %s%s", domain, path or "")


_HTTP_REASONS = {
    200: "OK", 201: "Created", 204: "No Content", 301: "Moved Permanently",
    302: "Found", 304: "Not Modified", 400: "Bad Request", 401: "Unauthorized",
    403: "Forbidden", 404: "Not Found", 500: "Internal Server Error",
    502: "Bad Gateway", 503: "Service Unavailable",
}


async def serve_mock_response(writer: asyncio.StreamWriter, domain: str, path: str, method: str, device_token, rule):
    """Responde direto com o conteudo salvo, sem contatar o servidor de
    verdade -- tipo "Map Local" do Charles Proxy. Fica permanente ate a
    regra ser desligada, nao depende de nada estar acontecendo ao vivo."""
    status = getattr(rule, "mock_response_status", None) or 200
    body = (getattr(rule, "mock_response_body", "") or "").encode("utf-8")
    headers_text = getattr(rule, "mock_response_headers", "") or ""

    header_lines = [
        line for line in headers_text.split("\r\n")
        if line.strip() and not line.lower().startswith("content-length:")
    ]
    header_lines.append(f"Content-Length: {len(body)}")
    reason = _HTTP_REASONS.get(status, "OK")
    head_text = f"HTTP/1.1 {status} {reason}\r\n" + "\r\n".join(header_lines) + "\r\n\r\n"
    resp_bytes = head_text.encode("latin-1", errors="replace") + body

    try:
        writer.write(resp_bytes)
        await writer.drain()
    except (OSError, RuntimeError, ConnectionResetError, BrokenPipeError):
        pass
    finally:
        try:
            writer.close()
        except (OSError, RuntimeError):
            pass

    req_bytes = f"{method} {path} HTTP/1.1\r\nHost: {domain}\r\n\r\n".encode("latin-1", errors="replace")
    db.fire_and_forget(_persist(domain, path, method, device_token, req_bytes, resp_bytes))


def maybe_log_pinning_suspected(domain: str, device_token: str | None, error_detail: str):
    """Chamado quando a conexao TLS cai logo depois do handshake, antes de um
    request valido chegar -- sinal tipico de o app ter recusado o
    certificado de inspecao (certificate pinning). So loga alerta quando o
    dominio tem captura ligada, pra nao virar ruido em toda queda de conexao
    por motivo comum (rede instavel, cliente fechando idle, etc)."""
    decision = rule_store.decide_dns(domain, device_token=device_token)
    rule = decision.rule
    if not rule or not getattr(rule, "capture_body", False):
        return
    db.fire_and_forget(
        db.save_captured_content(
            domain=domain,
            device_token=device_token,
            status="pinning_suspected",
            error_detail=error_detail,
        )
    )
