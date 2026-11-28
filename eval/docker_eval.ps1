# Run an evaluation module in a throwaway container from the worker image.
#   .\eval\docker_eval.ps1 [-Gpu] <module> [args...]
# The container joins the compose network (Qdrant at http://qdrant:6333), reaches the host's Ollama
# through host.docker.internal, reuses the model cache volume, and mounts the repo at /src.
# Of .env, only the RAGAS judge's keys (GROQ_API_KEY and GROQ_API_KEY_1, _2, ...) are passed in, by name
# so their values never appear on the command line; the rest of .env (e.g. LANGSMITH_TRACING) stays out.
# Start the stack with `docker compose -p rag-demo up -d` first. Before -Gpu jobs free the GPU:
# `ollama stop qwen3:8b` and `docker compose -p rag-demo stop worker`.
# A plain (non-advanced) param block: with [Parameter] attributes PowerShell adds common parameters such
# as -OutVariable, and then a module flag like `--out` fails as an ambiguous abbreviation of them.
param([switch]$Gpu)
if ($args.Count -lt 1) { Write-Error "usage: .\eval\docker_eval.ps1 [-Gpu] <module> [args...]"; exit 2 }
$Module = $args[0]
$ModuleArgs = @($args | Select-Object -Skip 1)

$keyArgs = @()
if (Test-Path .env) {
    foreach ($line in Get-Content .env) {
        if ($line -match '^\s*(GROQ_API_KEY(?:_\d+)?)\s*=\s*(.*)$') {
            $name = $Matches[1]
            Set-Item -Path "env:$name" -Value $Matches[2].Trim().Trim('"').Trim("'")
            $keyArgs += @("-e", $name)
        }
    }
}

$dockerArgs = @("run", "--rm")
if ($Gpu) { $dockerArgs += @("--gpus", "all") }
$dockerArgs += @(
    "--network", "rag-demo_default",
    "--add-host", "host.docker.internal:host-gateway",
    "-e", "QDRANT_URL=http://qdrant:6333",
    "-e", "OLLAMA_HOST=http://host.docker.internal:11434",
    "-e", "FASTEMBED_CACHE_PATH=/root/.cache/huggingface/fastembed",
    "-e", "PYTHONUNBUFFERED=1"
) + $keyArgs + @(
    "-v", "rag-demo_hf_cache:/root/.cache/huggingface",
    "-v", "${PWD}:/src",
    "-w", "/src",
    "--entrypoint", "bash",
    "rag-demo-worker",
    "-c", "pip install -q -r eval/requirements.txt 2>/dev/null && python -m $Module $($ModuleArgs -join ' ')"
)
& docker @dockerArgs
exit $LASTEXITCODE
