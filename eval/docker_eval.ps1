# Run an evaluation module in a throwaway container from the worker image.
#   .\eval\docker_eval.ps1 [-Gpu] <module> [args...]
# The container joins the compose network (Qdrant at http://qdrant:6333), reaches the host's Ollama
# through host.docker.internal, reuses the model cache volume, and mounts the repo at /src.
# Of .env, only GROQ_API_KEY (the RAGAS judge's key) is passed in, by name so its value never appears
# on the command line; the rest of .env (e.g. LANGSMITH_TRACING) stays out of the container.
# Start the stack with `docker compose -p rag-demo up -d` first. Before -Gpu jobs free the GPU:
# `ollama stop qwen3:8b` and `docker compose -p rag-demo stop worker`.
param(
    [switch]$Gpu,
    [Parameter(Mandatory = $true, Position = 0)][string]$Module,
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$ModuleArgs
)

if (Test-Path .env) {
    $line = Get-Content .env | Where-Object { $_ -match '^\s*GROQ_API_KEY\s*=' } | Select-Object -Last 1
    if ($line) { $env:GROQ_API_KEY = ($line -replace '^\s*GROQ_API_KEY\s*=\s*', '').Trim().Trim('"').Trim("'") }
}

$dockerArgs = @("run", "--rm")
if ($Gpu) { $dockerArgs += @("--gpus", "all") }
$dockerArgs += @(
    "--network", "rag-demo_default",
    "--add-host", "host.docker.internal:host-gateway",
    "-e", "QDRANT_URL=http://qdrant:6333",
    "-e", "OLLAMA_HOST=http://host.docker.internal:11434",
    "-e", "FASTEMBED_CACHE_PATH=/root/.cache/huggingface/fastembed",
    "-e", "PYTHONUNBUFFERED=1",
    "-e", "GROQ_API_KEY",
    "-v", "rag-demo_hf_cache:/root/.cache/huggingface",
    "-v", "${PWD}:/src",
    "-w", "/src",
    "--entrypoint", "bash",
    "rag-demo-worker",
    "-c", "pip install -q -r eval/requirements.txt 2>/dev/null && python -m $Module $($ModuleArgs -join ' ')"
)
& docker @dockerArgs
exit $LASTEXITCODE
