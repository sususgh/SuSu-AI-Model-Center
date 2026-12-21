# Windows developer quickstart

Requirements: Windows 10/11, Python 3.10+, and Git.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e .
susu-model-center
```

For a development checkout without installing the console script:

```powershell
$env:PYTHONPATH = "src"
python -m susu_model_center.main
```

The current milestone provides model search through the Hugging Face public API and resumable model snapshot downloads. It does not yet launch downloaded models. Runtime installation, peak-disk-space estimation, AMD/Intel GPU probing, installer packaging, and end-to-end Windows testing remain planned work.

For gated or private repositories, use a Hugging Face read token. The app masks the token in the UI; do not commit it or paste it into source files.
