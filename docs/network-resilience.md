# Network Resilience and Optional Acceleration

## Product requirement

SuSu AI Model Center must remain a single desktop application. Model discovery, downloads, runtime installation, local inference, and LAN access are managed by the same application. Users must not need a second bridge utility or a command prompt to start a deployed model.

Network interference can include DNS poisoning, incorrect DNS answers, TLS/HTTPS connection interference, connection resets, blocked domains, and unstable routes. The application must report these conditions accurately rather than treating every failure as a bad model or silently weakening transport security.

## Operating modes

### 1. Offline-first local use

- Keep the desktop UI, deployment manager, installed model registry, inference runtime, and LAN API available without internet access.
- Once model weights and runtime binaries are present and verified, inference must work offline.
- Provide an import-from-disk workflow for legally obtained model files and offline runtime bundles.
- Cache catalog metadata and deployment manifests locally; show when cached information was last refreshed.
- Do not require a cloud account or remote license check for local inference unless a specific model/backend license requires it.

### 2. Resilient online downloads

- Use provider-specific source adapters rather than hard-coding one download host throughout the application.
- Support resumable downloads, bounded retries with backoff, per-host timeouts, and clear progress/error reporting.
- Verify provider checksums or signed metadata when available. If no upstream digest/signature exists, calculate and record a local SHA-256 but explicitly label it as locally calculated, not independently authenticated.
- Validate HTTPS certificates normally. Never disable TLS verification, accept arbitrary certificates, or silently downgrade to plaintext HTTP.
- Permit user-configured system proxy, HTTP CONNECT, and SOCKS5 settings. Do not silently install certificates or change system DNS/proxy settings.
- DNS-over-HTTPS or DNS-over-TLS may be offered as an optional resolver setting only where supported by the user's network. It is not a guaranteed fix: the resolver endpoint itself may be unreachable or interfered with.
- Offer alternative official/authorized source endpoints only when the provider documents them or their provenance and integrity can be validated. Do not label an unverified third-party mirror as official.

### 3. Optional network acceleration module

The accelerator is an optional module inside the main application, not a separate required product.

Initial scope:
- Detect and display current proxy configuration without changing it.
- Let the user explicitly configure an existing HTTP(S) or SOCKS5 proxy.
- Apply proxy settings per download/provider where supported, without changing unrelated Windows traffic.
- Provide connection diagnostics for DNS resolution, TCP reachability, TLS handshake, HTTP response, throughput, and checksum result.
- Allow per-source routing and a direct-connection fallback only when the user enables it.
- Explain that speed depends on the user's network, proxy provider, destination, and applicable law.

Future scope:
- Provider-authorized regional mirrors and CDN endpoints.
- Download scheduling, parallel chunking where the host supports safe range requests, and bandwidth limits.
- Optional user-supplied offline package import/export.

The accelerator must not promise to bypass a firewall, censorship system, provider access control, regional restriction, or model license. It must not include hard-coded third-party proxy credentials or secretly route user traffic.

## Safe download state machine

1. Resolve the configured official/authorized host.
2. Establish TCP and TLS with normal certificate validation.
3. Request metadata and confirm the expected artifact identity and size.
4. Resume only when the server supports byte ranges and the partial file matches the same artifact/revision.
5. Download to a temporary file; enforce size limits.
6. Verify trusted upstream digest/signature when available.
7. Atomically move the verified artifact into the model store and write a provenance manifest.
8. On failure, preserve safe partial data where possible and show a diagnosis plus user-controlled next steps.

Never execute downloaded scripts or model repository code as part of a download retry.

## LAN access is separate from internet access

The local OpenAI-compatible API and phone-to-PC connection should work on the same reachable LAN without a public cloud relay. The application should show the LAN address, require an access token or short-lived pairing token, and ask before creating a Windows Firewall rule. It must not expose the model API to the public internet by default. Wi-Fi client isolation, guest networks, VPN routing, and different subnets may prevent phone-to-PC connectivity even when both devices have internet access.

## Current implementation boundary

The current prototype's model catalog and automatic llama.cpp runtime installer use online endpoints. The runtime installer currently downloads the Windows x64 CPU release from the official llama.cpp GitHub Releases API. The first network foundation is implemented: validated per-app proxy settings, an HTTPS DNS/TLS/HTTP diagnostic worker in the desktop UI, and a reusable resumable HTTPS artifact downloader with ETag/Last-Modified checks and optional SHA-256 verification. These primitives are not yet wired into every Hugging Face model/catalog/runtime download path. The full offline bundle workflow, provider-authorized mirrors, and advanced integrated accelerator remain future work. Existing local inference remains possible after the required model and runtime files have been downloaded.

## Acceptance tests

- With internet disconnected, an already installed model can start and answer local requests.
- A download interrupted mid-transfer can resume safely when the server supports ranges.
- A wrong checksum, changed artifact revision, invalid TLS certificate, or unsafe archive path is rejected.
- Proxy settings are opt-in, visible, and scoped to supported download operations.
- DNS failure, TLS failure, HTTP denial, and checksum mismatch produce distinct diagnostic messages.
- LAN API access requires explicit enablement and authentication; no public bind or firewall change occurs silently.
