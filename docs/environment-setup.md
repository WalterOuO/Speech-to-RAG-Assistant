# Python Environment Setup (Windows 11 with Smart App Control)

## Local Python environment

- Base interpreter: uv-managed CPython 3.11 at
  `C:\Users\User\AppData\Roaming\uv\python\cpython-3.11.18-windows-x86_64-none\python.exe`.
  It is marked externally managed (PEP 668), so packages should not be pip-installed into it directly.
- Project venv: `.venv` created with `--system-site-packages`, so it reuses the packages already
  installed in the base interpreter and only adds new ones (e.g. `langchain-qdrant`, `qdrant-client`, `fastembed`):

```powershell
& "C:\Users\User\AppData\Roaming\uv\python\cpython-3.11.18-windows-x86_64-none\python.exe" -m venv --system-site-packages .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Verified on 2026-11-27: `.venv\Scripts\python.exe` runs under Smart App Control.

## Smart App Control warnings

Smart App Control (SAC) blocks unsigned native extension files (`.pyd`) from PyPI wheels, regardless of
whether pip, uv, or conda installed them. Running the test suite shows a Windows security popup because
`pandas\_libs\ops.cp311-win_amd64.pyd` is blocked; pandas is only an optional import of scikit-learn
(pulled in via sentence-transformers), so the tests still pass.

To see exactly which files SAC blocked:

```powershell
Get-WinEvent -FilterHashtable @{LogName='Microsoft-Windows-CodeIntegrity/Operational'; Id=3077} -MaxEvents 20 |
  Select-Object TimeCreated, Message
```

## Commands

### Unit tests (no Qdrant server, models or GPU needed)
```powershell
.venv\Scripts\python.exe -m pytest tests/
```

### Running the backend locally (outside Docker)
The app needs a Qdrant server (`QDRANT_URL`, default `http://localhost:6333`):
```powershell
docker run -d --name qdrant -p 6333:6333 -v qdrant_data:/qdrant/storage qdrant/qdrant:v1.15.1
```

### Full stack
```powershell
docker compose up -d --build
```
