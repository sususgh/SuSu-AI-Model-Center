# Windows build and first run

## Developer run

From PowerShell in the repository root:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\run-windows.ps1
```

The script creates a local virtual environment, installs the desktop application, and starts it.

## CI artifact

Every push or pull request to main runs tests and creates a portable PyInstaller build on a Windows runner. The artifact is a portable application folder, not yet a signed installer.

## Current functionality

- Desktop shell built with PySide6.
- System RAM/CPU summary and basic NVIDIA detection through nvidia-smi.
- Writable drive discovery with D: preferred when available.
- Hugging Face model search.
- Model repository ID selection.
- Download of a model snapshot using huggingface_hub.
- Metadata-based disk-space preflight with a safety margin.
- Optional masked token field for gated/private repositories.
- Basic start/stop controls for a user-provided llama-server executable and GGUF model file.

## Not yet implemented

- Automatic installation of llama.cpp or other inference runtimes.
- Automatic discovery and selection of a runnable GGUF artifact from downloaded snapshots.
- Complete AMD and Intel GPU detection/acceleration.
- Model-specific compatibility validation and accurate RAM/VRAM estimates.
- Multiple provider catalogs beyond Hugging Face.
- Signed MSI/EXE installer and automatic updates.

The current GGUF runtime control requires the user to provide llama-server.exe and a compatible .gguf file. Do not describe a model as ready to chat until runtime launch and a successful inference smoke test have been completed.
