# Windows build and first run

## Developer run

From PowerShell in the repository root:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\run-windows.ps1
```

The script creates a local virtual environment, installs the desktop application, and starts it.

## CI artifact

Every push or pull request to main runs tests and builds a Windows installer using PyInstaller and Inno Setup. The workflow uploads `SuSu-AI-Model-Center-Setup.exe` as a GitHub Actions artifact (30-day retention). The installer is not code-signed yet; Windows SmartScreen may show an unknown-publisher warning.

## Current functionality

- Desktop shell built with PySide6.
- System RAM/CPU summary and basic NVIDIA detection through nvidia-smi.
- Writable drive discovery with D: preferred when available.
- Hugging Face model search.
- Model repository ID selection.
- Download of a model snapshot using huggingface_hub.
- Metadata-based disk-space preflight with a safety margin.
- Optional masked token field for gated/private repositories.
- One-click installation of the official latest llama.cpp Windows x64 CPU release into the selected model drive, with archive path-traversal protection, optional GitHub-published SHA-256 verification, and a local runtime manifest.\n- Basic start/stop controls for the installed llama-server executable and a GGUF model file.

## Not yet implemented

- Automatic installation of llama.cpp or other inference runtimes.
- Automatic discovery and selection of a runnable GGUF artifact from downloaded snapshots.
- Complete AMD and Intel GPU detection/acceleration.
- Model-specific compatibility validation and accurate RAM/VRAM estimates.
- Multiple provider catalogs beyond Hugging Face.
- Code signing and automatic in-app updates.

The current automatic runtime installer installs the official Windows x64 CPU build only. GPU-accelerated builds are not selected automatically yet. The user must still select a compatible GGUF model file. Do not describe a model as ready to chat until runtime launch, health polling, and a successful inference smoke test have been completed.
