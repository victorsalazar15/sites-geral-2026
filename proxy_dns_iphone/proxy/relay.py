"""Utilitario compartilhado: repassa bytes nos dois sentidos entre duas conexoes,
usado quando a decisao final e 'allow' e o proxy vira um simples encaminhador
transparente entre o cliente e o servidor real."""
import asyncio
import socket


def make_v6only_listen_socket(host: str, port: int, backlog: int = 200) -> socket.socket:
    """Cria um socket IPv6 escutando SO em IPv6 (sem aceitar IPv4 mapeado) --
    necessario pra poder ter um listener IPv4 (0.0.0.0) e outro IPv6 (::) na
    MESMA porta ao mesmo tempo, sem conflito. E assim que o proxy consegue
    identificar o dispositivo pelo IPv6 dedicado dele (ver
    dns_engine/device_addressing.py) e ainda aceitar conexao IPv4 generica
    como fallback."""
    sock = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
    sock.bind((host, port, 0, 0))
    sock.listen(backlog)
    sock.setblocking(False)
    return sock


async def _pump(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
    try:
        while True:
            chunk = await reader.read(65536)
            if not chunk:
                break
            writer.write(chunk)
            await writer.drain()
    except (ConnectionResetError, BrokenPipeError, asyncio.IncompleteReadError):
        pass
    finally:
        try:
            writer.write_eof()
        except (OSError, RuntimeError):
            pass


async def relay_bidirectional(
    reader_a: asyncio.StreamReader,
    writer_a: asyncio.StreamWriter,
    reader_b: asyncio.StreamReader,
    writer_b: asyncio.StreamWriter,
):
    await asyncio.gather(
        _pump(reader_a, writer_b),
        _pump(reader_b, writer_a),
        return_exceptions=True,
    )
    for w in (writer_a, writer_b):
        try:
            w.close()
        except (OSError, RuntimeError):
            pass
