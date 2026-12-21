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

The current milestone provides Hugging Face model search, model snapshot downloads, disk-space preflight, and a basic llama.cpp server launcher for user-supplied GGUF files. Automatic runtime installation, model-specific compatibility validation, AMD/Intel GPU probing, a signed installer, and end-to-end Windows validation remain planned work.

For gated or private repositories, use a Hugging Face read token. The app masks the token in the UI; do not commit it or paste it into source files.
