# SuSu AI Model Center

**A unified Windows platform for discovering, downloading, deploying, and managing AI models.**

SuSu AI Model Center brings model discovery and local deployment into one desktop application. Users can browse supported model families, choose a model and build, select a storage drive, and deploy it through a guided one-click workflow.

## Product goals

- One desktop application for a broad, continuously expanding catalog of AI models from providers and research communities worldwide.
- One-click model download, verification, environment setup, deployment, and launch.
- User-selected model and model variant; when no model is selected, DeepSeek is the default choice.
- Windows 10 and Windows 11 support.
- Choose any suitable storage location. Prefer **D:\\SuSuAI\\Models** by default; allow C:, D:, E:, and other mounted drives.
- Inspect available disk space, permissions, memory, CPU, GPU, and VRAM before deployment; distinguish download capacity from safe inference capability.
- Apply a conservative hardware gate: refuse deployments when disk space or estimated runtime memory is insufficient, and recommend smaller quantized models for constrained PCs.
- Manage multiple installed models: launch, stop, switch, update, relocate, and uninstall.
- Offer a local API compatible with common OpenAI-style clients where the selected inference backend supports it.
- Support offline inference after model files and runtime components have been downloaded.

## Important scope and distribution model

The catalog aims to cover as many publicly discoverable and legally accessible models as practical. No single application can guarantee access to every model worldwide: some models are gated, region-restricted, private, proprietary, or subject to provider-specific terms.

The repository stores **catalog metadata, source definitions, deployment profiles, application code, and documentation**. Large model weights are downloaded on demand from their official or authorized sources; they are not all committed to this Git repository. Each model entry must preserve its source, version/revision, license, access requirements, and checksum information when available. The application must not bypass access controls or redistribute weights without permission.

## Network resilience and offline-first operation

The product is designed to keep local inference independent from internet availability. After a model and its runtime are downloaded and verified, users should be able to launch and use that model offline. Downloads must tolerate unstable connections through resumable transfers, bounded retries, provenance tracking, and integrity checks. TLS verification must remain enabled; the application must never silently weaken HTTPS security. An optional proxy/acceleration module will live inside this same desktop application and use only user-configured proxies or provider-authorized endpoints. It is not a separate required bridge and does not promise to bypass network controls. See [Network Resilience and Optional Acceleration](docs/network-resilience.md).

## Initial architecture

- `desktop/` — Windows desktop user interface.
- `model-registry/` — normalized model catalog and schema.
- `sources/` — provider and repository adapters.
- `downloader/` — resumable downloads, integrity checks, and safe extraction.
- `deployment/` — runtime selection and deployment orchestration.
- `hardware/` — Windows hardware and storage capability detection.
- `storage/` — model paths, drive selection, relocation, and cleanup.
- `inference/` — local inference backend integrations.
- `api/` — local API service.
- `docs/` — architecture, security, and contributor documentation.
- `tests/` — automated tests.

## Storage behavior

1. Prefer D: when it exists, is writable, and has enough free space.
2. If D: is unavailable or insufficient, evaluate other suitable drives.
3. C: is supported, but should not be the default when space is constrained.
4. Always show the required space estimate and the selected destination before starting.
5. Never silently fill a drive or begin a deployment when the available space is insufficient.

The user can override the suggested destination and choose any eligible drive.

## Default model behavior

If the user skips model selection, offer a compatible DeepSeek model build. The application must check the actual hardware and show model size, memory/VRAM estimates, expected disk usage, and performance caveats before download. “Can download” must not be presented as “can run smoothly.”

## Development status

This repository is at the project initialization stage. Features are not considered implemented until code, tests, and Windows validation are present.

## Contributing

Contributions should include provenance and license information for model metadata and integrations. Do not commit credentials, access tokens, private model weights, or user data. Use environment variables or the operating system's secure credential store for secrets.

## Security

Treat model manifests, remote metadata, archives, and model-provided content as untrusted input. Validate URLs, checksums, archive paths, file sizes, and runtime arguments. Never execute downloaded scripts or model repository code without an explicit, reviewed installation step.

## License

The project's software license and each model's own license are separate matters. Model weights and third-party components remain subject to their respective licenses and terms.

## Current implementation status

The first Windows desktop prototype is under active development. The current code includes:

- PySide6 desktop shell.
- Live model search against the Hugging Face model API.
- DeepSeek-R1 as the default repository when the user does not choose another model.
- D: preferred for model storage, with other writable drives selectable.
- Model artifact-size preflight and free-space validation before downloading.
- Snapshot downloads through Hugging Face Hub, with model manifests written after successful downloads.
- Installed-model inventory with refresh, open-folder, and guarded uninstall actions; only registered model directories directly inside the selected model root can be removed.
- Basic llama.cpp process controls for a user-provided `llama-server.exe` and GGUF file.
- A Windows CI workflow intended to run tests and produce a portable build artifact.

This is an early prototype, not yet the complete global model platform. The installed-model manager currently inventories only models downloaded and registered by this prototype; it does not yet import arbitrary pre-existing model folders or manage model updates/relocation. The current live catalog integration is Hugging Face; additional official provider catalogs and source adapters are planned. A first conservative CPU/RAM/disk preflight is now implemented using model artifact size, available memory, total RAM, CPU core count, and free disk space. Its estimates are heuristic and do not yet account for every backend, context length, GPU offload, or model architecture; hardware-specific validation remains necessary. Runtime support currently includes an automatically installed Windows x64 CPU llama.cpp build and GGUF files. CUDA/Vulkan/ROCm/SYCL runtime auto-selection, automatic Visual C++ prerequisite repair, runtime health checks, and inference smoke tests are not yet implemented. Automatic runtime installation, model-specific hardware compatibility checks, complete AMD/Intel acceleration support, and a signed installer are not yet implemented.

## Run the Windows prototype

See [README-DEV.md](README-DEV.md), [Windows build instructions](docs/windows-build.md), and the [hardware compatibility guide](docs/hardware-compatibility.md).
