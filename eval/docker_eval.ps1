# Run an evaluation module in a throwaway container from the worker image.
#   .\eval\docker_eval.ps1 [-Gpu] <module> [args...]
# The container joins the compose network (Qdrant at http://qdrant:6333), reaches the host's Ollama
# through host.docker.internal, reuses the model cache volume, and mounts the repo at /src and the
# judge pack folder ($env:USERPROFILE\acqpod-judge) at /judge.
# Start the stack with `docker compose -p rag-demo up -d` first. Before -Gpu jobs free the GPU:
# `ollama stop qwen3:8b` and `docker compose -p rag-demo stop worker`.
param(
    [switch]$Gpu,
    [Parameter(Mandatory = $true, Position = 0)][string]$Module,
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$ModuleArgs
)

$judge = Join-Path $env:USERPROFILE "acqpod-judge"
if (-not (Test-Path $judge)) { New-Item -ItemType Directory -Path $judge | Out-Null }

$dockerArgs = @("run", "--rm")
if ($Gpu) { $dockerArgs += @("--gpus", "all") }
$dockerArgs += @(
    "--network", "rag-demo_default",
    "--add-host", "host.docker.internal:host-gateway",
    "-e", "QDRANT_URL=http://qdrant:6333",
    "-e", "OLLAMA_HOST=http://host.docker.internal:11434",
    "-e", "FASTEMBED_CACHE_PATH=/root/.cache/huggingface/fastembed",
    "-e", "PYTHONUNBUFFERED=1",
    "-v", "rag-demo_hf_cache:/root/.cache/huggingface",
    "-v", "${PWD}:/src",
    "-v", "${judge}:/judge",
    "-w", "/src",
    "--entrypoint", "bash",
    "rag-demo-worker",
    "-c", "pip install -q -r eval/requirements.txt 2>/dev/null && python -m $Module $($ModuleArgs -join ' ')"
)
& docker @dockerArgs
exit $LASTEXITCODE
