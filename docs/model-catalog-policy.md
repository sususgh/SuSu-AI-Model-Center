# Global Model Catalog Policy

The goal is broad global coverage, not an unsupported promise that every model can be downloaded or run.

## Catalog states

- discoverable: metadata found; not yet validated.
- verified_source: upstream source and license information checked.
- deployable: artifacts, runtime adapter, and deployment profile validated.
- gated: user authentication or provider approval is required.
- remote_only: available through an API but not validated for local execution.
- unsupported: no safe or compatible deployment path currently exists.

## Source priority

1. Official provider download or repository.
2. Provider-designated hosting organization.
3. Explicitly authorized mirrors.
4. Community mirrors only after provenance, integrity, and license review.

## Required safeguards

- Preserve upstream authorship and license terms.
- Never bypass access gates, regional restrictions, or authentication.
- Do not redistribute weights unless license and source terms permit it.
- Pin immutable revisions where possible.
- Record checksums and verify downloaded artifacts.
- Clearly label API-only models and models that require substantial hardware.
