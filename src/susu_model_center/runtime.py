from __future__ import annotations

import subprocess
from pathlib import Path


class LlamaCppRuntime:
    """Minimal process wrapper for a user-provided llama-server executable."""

    def __init__(self, executable: Path) -> None:
        self.executable = executable
        self.process: subprocess.Popen | None = None

    def start(
        self,
        model_file: Path,
        host: str = "127.0.0.1",
        port: int = 8080,
        context_size: int = 4096,
        extra_args: list[str] | None = None,
    ) -> None:
        if not self.executable.is_file():
            raise FileNotFoundError(f"llama-server executable not found: {self.executable}")
        if not model_file.is_file():
            raise FileNotFoundError(f"GGUF model file not found: {model_file}")
        if self.process and self.process.poll() is None:
            raise RuntimeError("A local model server is already running.")
        command = [
            str(self.executable),
            "--model", str(model_file),
            "--host", host,
            "--port", str(port),
            "--ctx-size", str(context_size),
        ]
        command.extend(extra_args or [])
        self.process = subprocess.Popen(
            command,
            cwd=str(self.executable.parent),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def stop(self) -> None:
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)
        self.process = None

    @property
    def is_running(self) -> bool:
        return bool(self.process and self.process.poll() is None)
