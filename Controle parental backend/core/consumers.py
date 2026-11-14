"""WebSocket consumer que faz ponte entre xterm.js (navegador) e o SSH
do PC do filho via tunel reverso.

Fluxo:
  Browser --[wss]--> Daphne --[paramiko SSH]--> localhost:PORTA_TUNEL --> PC

A autenticacao do WebSocket usa a sessao Django (cookie sessionid),
entao so admins logados no painel conseguem abrir o terminal."""

import asyncio
import json
import logging
import os

import paramiko
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async

logger = logging.getLogger("terminal")

SSH_KEY_PATH = "/root/.ssh/pc-access-key"
SSH_CONNECT_TIMEOUT = 10
RECV_SIZE = 4096


class TerminalConsumer(AsyncWebsocketConsumer):

    async def connect(self):
        self.ssh_client = None
        self.ssh_channel = None
        self._reader_task = None

        user = self.scope.get("user")
        if not user or not user.is_authenticated or not user.is_staff:
            await self.close(code=4403)
            return

        self.device_id = int(self.scope["url_route"]["kwargs"]["device_id"])

        tunnel_info = await self._get_tunnel_info(self.device_id, user)
        if tunnel_info is None:
            await self.close(code=4404)
            return

        self.tunnel_port = tunnel_info["port"]
        self.tunnel_user = tunnel_info["username"] or "Administrator"

        await self.accept()

        try:
            self.ssh_client = paramiko.SSHClient()
            self.ssh_client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

            key = await asyncio.to_thread(
                paramiko.Ed25519Key.from_private_key_file, SSH_KEY_PATH
            )

            await asyncio.to_thread(
                self.ssh_client.connect,
                "127.0.0.1",
                port=self.tunnel_port,
                username=self.tunnel_user,
                pkey=key,
                timeout=SSH_CONNECT_TIMEOUT,
                allow_agent=False,
                look_for_keys=False,
            )

            transport = self.ssh_client.get_transport()
            self.ssh_channel = await asyncio.to_thread(
                transport.open_session
            )
            await asyncio.to_thread(self.ssh_channel.get_pty, "xterm-256color", 120, 30)
            await asyncio.to_thread(self.ssh_channel.invoke_shell)

            self._reader_task = asyncio.create_task(self._read_ssh_loop())

        except Exception as exc:
            logger.warning("SSH connect failed device=%s: %s", self.device_id, exc)
            await self.send(text_data=json.dumps({
                "type": "error",
                "message": f"Falha na conexao SSH: {exc}",
            }))
            await self.close(code=4500)

    async def receive(self, text_data=None, bytes_data=None):
        if not self.ssh_channel:
            return

        if text_data:
            try:
                msg = json.loads(text_data)
            except (json.JSONDecodeError, TypeError):
                msg = {"type": "input", "data": text_data}

            if msg.get("type") == "resize":
                cols = int(msg.get("cols", 120))
                rows = int(msg.get("rows", 30))
                try:
                    await asyncio.to_thread(
                        self.ssh_channel.resize_pty, cols, rows
                    )
                except Exception:
                    pass
            elif msg.get("type") == "input":
                data = msg.get("data", "")
                try:
                    await asyncio.to_thread(self.ssh_channel.sendall, data.encode("utf-8"))
                except Exception:
                    await self.close()
            else:
                data = msg.get("data", text_data)
                try:
                    await asyncio.to_thread(
                        self.ssh_channel.sendall,
                        data.encode("utf-8") if isinstance(data, str) else data,
                    )
                except Exception:
                    await self.close()

    async def disconnect(self, code):
        if self._reader_task and not self._reader_task.done():
            self._reader_task.cancel()
            try:
                await self._reader_task
            except asyncio.CancelledError:
                pass

        if self.ssh_channel:
            try:
                self.ssh_channel.close()
            except Exception:
                pass

        if self.ssh_client:
            try:
                self.ssh_client.close()
            except Exception:
                pass

    async def _read_ssh_loop(self):
        loop = asyncio.get_event_loop()
        try:
            while True:
                data = await asyncio.to_thread(self._blocking_recv)
                if data is None:
                    await self.send(text_data=json.dumps({
                        "type": "disconnect",
                        "message": "Sessao SSH encerrada",
                    }))
                    await self.close()
                    return
                await self.send(text_data=json.dumps({
                    "type": "output",
                    "data": data.decode("utf-8", errors="replace"),
                }))
        except asyncio.CancelledError:
            return
        except Exception as exc:
            logger.debug("SSH read loop error: %s", exc)
            await self.close()

    def _blocking_recv(self):
        try:
            if self.ssh_channel.recv_ready():
                return self.ssh_channel.recv(RECV_SIZE)
            if self.ssh_channel.exit_status_ready():
                return None
            self.ssh_channel.settimeout(0.5)
            try:
                data = self.ssh_channel.recv(RECV_SIZE)
                return data if data else None
            except paramiko.buffered_pipe.PipeTimeout:
                return b""
            except OSError:
                return b""
        except Exception:
            return None

    @database_sync_to_async
    def _get_tunnel_info(self, device_id, user):
        from core.models import ChildDevice, TunnelAssignment

        try:
            device = ChildDevice.objects.get(pk=device_id)
        except ChildDevice.DoesNotExist:
            return None

        if not user.is_superuser:
            if not device.owner.panelviewer_set.filter(user=user).exists():
                if device.owner != user:
                    return None

        tunnel = TunnelAssignment.objects.filter(device=device).first()
        if not tunnel:
            return None

        return {
            "port": tunnel.port,
            "username": tunnel.username,
        }
