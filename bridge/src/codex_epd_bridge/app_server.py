from __future__ import annotations

import asyncio
import contextlib
import json
import logging
from pathlib import Path
from typing import Any

LOGGER = logging.getLogger(__name__)


class CodexAppServerError(RuntimeError):
    """Raised when the local Codex app-server cannot satisfy a request."""


class CodexAppServer:
    def __init__(self, executable: str = "codex") -> None:
        self._executable = executable
        self._process: asyncio.subprocess.Process | None = None
        self._stderr_task: asyncio.Task[None] | None = None
        self._request_id = 0

    async def __aenter__(self) -> "CodexAppServer":
        await self.start()
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.close()

    async def start(self) -> None:
        if self._process and self._process.returncode is None:
            return

        executable = str(Path(self._executable).expanduser()) if "/" in self._executable else self._executable
        try:
            self._process = await asyncio.create_subprocess_exec(
                executable,
                "app-server",
                "--listen",
                "stdio://",
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except FileNotFoundError as error:
            raise CodexAppServerError(
                f"Codex CLI not found at {self._executable!r}; install it or pass --codex."
            ) from error

        self._stderr_task = asyncio.create_task(self._drain_stderr())
        try:
            await self._request(
                "initialize",
                {
                    "clientInfo": {
                        "name": "codex-epd-bridge",
                        "version": "0.1.0",
                    },
                    "capabilities": {"experimentalApi": True},
                },
            )
            await self._notify("initialized")
        except Exception:
            await self.close()
            raise

    async def close(self) -> None:
        process = self._process
        self._process = None
        if process is not None:
            if process.stdin:
                process.stdin.close()
                with contextlib.suppress(BrokenPipeError, ConnectionResetError):
                    await process.stdin.wait_closed()
            if process.returncode is None:
                with contextlib.suppress(ProcessLookupError):
                    process.terminate()
                try:
                    await asyncio.wait_for(process.wait(), timeout=3)
                except asyncio.TimeoutError:
                    with contextlib.suppress(ProcessLookupError):
                        process.kill()
                    await process.wait()

        if self._stderr_task:
            self._stderr_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._stderr_task
            self._stderr_task = None

    async def read_rate_limits(self) -> dict[str, Any]:
        try:
            return await self._request("account/rateLimits/read", None)
        except (BrokenPipeError, CodexAppServerError):
            LOGGER.warning("Codex app-server stopped; restarting it once")
            await self.close()
            await self.start()
            return await self._request("account/rateLimits/read", None)

    async def _request(self, method: str, params: object) -> dict[str, Any]:
        process = self._require_process()
        self._request_id += 1
        request_id = self._request_id
        await self._write({"id": request_id, "method": method, "params": params})

        assert process.stdout is not None
        while True:
            line = await process.stdout.readline()
            if not line:
                return_code = await process.wait()
                raise CodexAppServerError(f"Codex app-server exited with status {return_code}")
            try:
                message = json.loads(line)
            except json.JSONDecodeError:
                LOGGER.debug("Ignoring non-JSON app-server output: %r", line)
                continue
            if message.get("id") != request_id:
                continue
            if "error" in message:
                raise CodexAppServerError(f"{method} failed: {message['error']}")
            result = message.get("result")
            if not isinstance(result, dict):
                raise CodexAppServerError(f"{method} returned an invalid result")
            return result

    async def _notify(self, method: str, params: object | None = None) -> None:
        message: dict[str, object] = {"method": method}
        if params is not None:
            message["params"] = params
        await self._write(message)

    async def _write(self, message: dict[str, object]) -> None:
        process = self._require_process()
        assert process.stdin is not None
        process.stdin.write(json.dumps(message, separators=(",", ":")).encode() + b"\n")
        await process.stdin.drain()

    def _require_process(self) -> asyncio.subprocess.Process:
        if self._process is None or self._process.returncode is not None:
            raise CodexAppServerError("Codex app-server is not running")
        return self._process

    async def _drain_stderr(self) -> None:
        process = self._process
        if not process or not process.stderr:
            return
        while line := await process.stderr.readline():
            LOGGER.debug("codex app-server: %s", line.decode(errors="replace").rstrip())
