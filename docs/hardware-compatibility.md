# Hardware compatibility and model tiers

SuSu AI Model Center must distinguish **download/storage capacity** from **inference/runtime capability**. A model is not marked runnable merely because its files fit on disk.

## Preflight rules

Before downloading a model, the current prototype checks:

- CPU core count (at least 2 cores are recommended).
- Total and currently available system RAM.
- Model repository artifact size when the source provides complete file metadata.
- Free space on the selected destination drive.

The current conservative heuristic estimates runtime memory as:

`model artifact bytes × 1.25 + 0.5 GiB`

It limits the usable-memory budget to the lower of currently available RAM and 65% of total RAM, and reserves 20% plus 2 GiB for disk use. These are screening estimates, not guarantees. Context length, architecture, backend, GPU offload, OS overhead, and model format can change actual requirements.

If model file sizes cannot be verified, deployment is blocked rather than guessed.

## Example: 2-core CPU, 2 GB RAM, 60 GB disk

This is an entry-level PC profile.

- Recommend only very small, quantized models, generally around 0.5B parameters or below, and only when the measured available RAM passes the preflight.
- Use a short context window and expect slow CPU inference.
- A 60 GB disk does not make a large model runnable. Disk space only answers whether files can be stored.
- Models around 1B, 7B, or larger must not be presented as compatible by default on this profile. The exact decision is based on artifact size and available RAM, not parameter count alone.

## Upgrade guidance

Large models have independent storage and memory requirements:

- Upgrade the disk only when free capacity is below the model download plus cache/safety reserve.
- Upgrade RAM when the estimated runtime memory exceeds the safe available-memory budget.
- If both checks fail, **both disk capacity and RAM must be upgraded**. Upgrading only one does not remove the other bottleneck.
- CPU/GPU capability is a separate performance constraint. More RAM and disk do not turn a low-core CPU into a fast inference system.

The application should show the reason for every blocked model and suggest a smaller quantized alternative when possible.
