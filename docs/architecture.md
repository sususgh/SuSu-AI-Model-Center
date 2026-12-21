# Architecture

## Core workflow

1. Discover providers and model entries.
2. Normalize metadata into the local model registry.
3. Let the user select a model, revision, quantization, and runtime profile.
4. Probe Windows hardware and eligible storage volumes.
5. Calculate download, staging, extraction, and runtime cache requirements.
6. Download from an official or authorized source with resume support.
7. Verify checksums/signatures when published.
8. Install or select a compatible inference runtime.
9. Write a deployment manifest and launch the model.
10. Expose local chat and API endpoints when supported by the runtime.

## Storage policy

- Default suggestion: D:\\SuSuAI\\Models.
- C:, D:, E:, and other mounted volumes are selectable.
- A drive is eligible only when mounted, writable, and large enough for peak deployment footprint plus a safety margin.
- Do not assume final model file size equals peak temporary space requirements.
- Keep application binaries and model weights independently configurable.

## Model catalog contract

Each concrete model build records its stable ID, provider, upstream URL, immutable revision, license, access requirements, artifact formats, quantization, approved download URLs, file sizes, checksums, supported runtimes, hardware requirements, and any custom-code requirements.

Unverified entries must remain pending verification and must not be presented as one-click deployable.

## Runtime adapters

Inference backends are adapters. A model can be discoverable while remaining unavailable for local deployment if no compatible backend or hardware profile exists.

## Security boundaries

Treat remote manifests and model repositories as untrusted data. Validate downloads, archive paths, checksums, and runtime arguments. Do not execute arbitrary repository scripts automatically. Store credentials using Windows Credential Manager or an equivalent secure secret store, never in the repository.
