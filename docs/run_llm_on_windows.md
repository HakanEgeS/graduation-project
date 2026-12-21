# Running the cycle-3 LLM experiment on Windows (local GPU)

Hardware used by the author: Ryzen 9 7900 (12 cores), 32 GB DDR4, NVIDIA RTX 4060 (8 GB).
The 7B model in Ollama's default 4-bit quantisation (~4.7 GB) fits entirely in the GPU memory.

1. Install **Ollama for Windows** from https://ollama.com/download and start it (tray icon).
2. In PowerShell: `ollama pull qwen2.5-coder:7b`
3. Python 3.10+ and Git must be installed. Get the repository (or `git pull` an existing clone):
   `git clone https://github.com/HakanEgeS/graduation-project` and `cd graduation-project`
4. `python -m pip install jsonschema`
5. Set-up check (1-2 minutes): `python scripts/run_llm_experiments.py --quick`
6. Full experiment (roughly 30-60 minutes; keep the PC awake):
   `python scripts/run_llm_experiments.py`
   If it stops, continue with the `--resume` command it prints.
7. The result is `evidence\llm-<date>.zip`. It contains every prompt, every raw model answer, the
   parameters, latencies, the environment (GPU, Ollama version, model digest) and SHA256SUMS.

The analysis (`python scripts/analyse_llm_results.py evidence/llm-<date>`) is run afterwards in the
Linux environment that also has Bandit, Semgrep and CodeQL, because the patch check re-scans patched files.

No code leaves the PC: the endpoint is `127.0.0.1` (localhost), and the privacy guard refuses any non-local endpoint
unless `--allow-hosted` is given for public/synthetic code.

## Cycle 4: prompt v3 with two models (one command, about 1–1.5 hours)

1. Update Ollama (tray icon → *Check for updates*, or reinstall). Prompt v3 uses structured outputs; the
   runner checks this first and stops with a message if the installed Ollama is too old.
2. Pull both models (the 14B model is ~9 GB and does not fit completely in 8 GB of GPU memory; Ollama
   splits it between GPU and CPU, which is slower but works with 32 GB RAM):
   `ollama pull qwen2.5-coder:7b` and `ollama pull qwen2.5-coder:14b`
3. Before `git pull`: move any local `evidence\llm-*` folders and zips that are now also in the
   repository out of the folder, otherwise the pull stops. Then `git pull`.
4. Set-up check (a few minutes): `python scripts/run_llm_experiments.py --prompt v3 --quick`
   (this writes an `evidence\llm-<date>-v3-quick` folder; it is not part of the results and need not be sent).
5. Full run: `python scripts/run_llm_experiments.py --prompt v3`
   Order: all 7B runs (dev, holdout2, holdout2 repeat, holdout, SecurityEval), then all 14B runs.
   If it stops, continue with the `--resume` command it prints.
6. Send `evidence\llm-<date>-v3.zip`.
