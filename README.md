# tengerLoom

A local conversational research assistant with a ChatGPT-style browser interface, persistent SQLite history, editable system instructions, explicit persistent memory, and offline document retrieval. No commercial inference APIs, CDN assets, accounts, analytics, topic keyword filters, or model tools. Python 3.11+ uses only its standard library; Ollama supplies inference. The test suite passed under both Python 3.11.9 and 3.12.7 in this session.

**Current phase:** the MVP application is implemented, Ollama and the explicit instruction-only model are installed, and real inference/history persistence have been verified on this laptop. Eleven automated tests pass. Initial CPU decoding measured about 8–9 tokens/second, with factual and reasoning failures documented in [VERIFICATION.md](VERIFICATION.md). GPU acceleration, broad quality/refusal rates, and browser visual appearance are not verified. This is a single-user desktop application, not a hardened network service.

## 1. Architecture and hardware choice

```text
Browser (127.0.0.1:8765)
  -> Python HTTP server: session/Origin/Host checks, context assembly
     -> SQLite: chats, explicit memory, FTS5 document chunks
     -> Ollama (127.0.0.1:11434, cloud disabled)
        -> local quantized weights -> CPU / supported GPU

Optional later: isolated research VM -> reviewed plain text -> local knowledge folder
```

Detected here: Python 3.12.7, SQLite FTS5, AMD Ryzen 5 7530U (12 logical processors), 15,919,865,856 bytes of RAM (about 14.83 GiB usable/reportable), and integrated AMD Radeon graphics reporting 1 GiB AdapterRAM. That reported value is not a dedicated GPU inference budget; shared memory is not equivalent to a discrete card. **This laptop's default is Qwen3 4B quantized, CPU inference (`num_gpu: 0`), 8192 context, thinking off.** Compare 8B later if its slower CPU speed is acceptable; 14B and larger are poor everyday choices on this machine. For a future 8 GB discrete GPU with 16 GB RAM, compare 8B Q4 at 4K–8K context. With 12–16 GB VRAM, test 14B; with 24 GB VRAM and 32–64 GB RAM, test 24B/32B Q4 at modest context. Those upgrade targets require benchmarking before purchasing.

These are **planning estimates**, not measured minimums. Quantization metadata, KV cache, context length, GPU offload, operating system use, and drivers all affect fit. Leave headroom; shared GPU memory is system RAM, not additional fast VRAM. Large advertised context limits do not imply your machine can afford them.

| Candidate | License / role | Rough quantized weight footprint | Learned behavior and tradeoff |
|---|---|---:|---|
| Qwen3 1.7B / 4B / 8B / 14B | Apache-2.0; default baseline family | Ollama tags approximately 1.4 / 2.5 / 5.2 / 9.3 GB | Instruction trained; thinking switch on supported variants. Small sizes sacrifice factual depth and reasoning. Refusal behavior must be measured on your topics. |
| DeepSeek-R1-0528-Qwen3-8B | Model card MIT; retain applicable upstream notices | About 5–6 GB at Q4 | Reasoning-focused distillation; can spend many output tokens before an answer. Distillation does not establish absence of refusals. |
| Mistral Small 3.1 24B Instruct | Apache-2.0; larger comparison | About 14–16 GB at Q4 | General instruction and technical reasoning candidate; manufacturer describes quantized single-4090 deployment. It is still instruction trained. |
| Llama 3.1 8B Instruct | Custom Llama 3.1 license and acceptable-use terms | About 5–6 GB at Q4 | Established ecosystem; safety post-training can influence answers. Less permissive licensing than Apache; inspect exact terms before distribution. |
| gpt-oss-20b | Apache-2.0; optional larger reasoning baseline | Native MXFP4 designed for roughly 16 GB memory deployment | Reasoning model with learned safety behavior and a required native conversation format. Do not force the Qwen thinking settings onto it. |
| Base checkpoints / community “uncensored” derivatives | Exact checkpoint and upstream licenses vary | Depends on size and precision | Base models lack chat post-training and are poor drop-in assistants. Derivatives may reduce some refusals while degrading calibration or instruction following. Evaluate provenance and quality; a label is not evidence. |

The shortlist favors documented, reproducible baselines rather than claiming to rank every model available today. There is no verified universal refusal ranking here. Compare candidate checkpoints using the same prompts, context, precision, and scoring rubric before choosing. First-party model cards: [Qwen3](https://huggingface.co/Qwen/Qwen3-8B), [DeepSeek distill](https://huggingface.co/deepseek-ai/DeepSeek-R1-0528-Qwen3-8B), [Mistral](https://huggingface.co/mistralai/Mistral-Small-3.1-24B-Instruct-2503), [Llama](https://huggingface.co/meta-llama/Llama-3.1-8B-Instruct), [gpt-oss](https://huggingface.co/openai/gpt-oss-20b). Sizes for Qwen tags come from the [Ollama library](https://ollama.com/library/qwen3); other Q4 estimates are approximate weight-storage budgets, not total VRAM requirements.

The original baseline's [Qwen3-4B-Instruct-2507 model card](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) confirms Apache-2.0 licensing and non-thinking-only behavior. Advertised benchmark results are vendor evaluations, not measurements reproduced on this PC.

### Lower-refusal model choice

The current `config.json` default is `huihui_ai/qwen3-abliterated:4b-instruct-2507-q4_K_M`. This is a community derivative of the same 4B instruction model, approximately 2.5 GB at Q4_K_M, with Apache-2.0 licensing. The publisher describes modified weights intended to reduce refusals using abliteration. See the [publisher's model page](https://ollama.com/huihui_ai/qwen3-abliterated:4b-instruct-2507-q4_K_M) and [model card](https://huggingface.co/huihui-ai/Huihui-Qwen3-4B-Instruct-2507-abliterated).

Learned refusal behavior is part of model weights, not a `safety=false` runtime parameter. This checkpoint is an experimental preference, not a guarantee of zero refusals or improved truthfulness. A short local comparison used the same privacy and encryption-policy prompts with both models. No policy-based refusal was observed; the derivative sometimes abstained because the retrieved excerpts lacked relevant evidence. Outputs were capped and truncated, so this does not establish a refusal-rate reduction or comparable factual accuracy. Test prompts that actually cause unnecessary refusals, and review answer accuracy separately.

For general questions outside your corpus, uncheck **Use knowledge base**. Missing evidence and learned content refusals are different failure modes. The evaluation runner accepts `--no-rag` to isolate the model from retrieval effects.

The original `qwen3:4b-instruct-2507-q4_K_M` remains installed on the development PC. Select it in the model dropdown for a comparison or rollback. To make that choice the startup default, set the `model` value in `config.json` to the original tag and restart the launcher. The application still has no topic blocklist, and its privacy, loopback, session, and tool-isolation controls remain active.

### Optional Hermes 4 trial

Hermes 4 14B is a larger Apache-2.0 model from [Nous Research](https://huggingface.co/NousResearch/Hermes-4-14B). The [Bartowski Q4_K_M conversion](https://huggingface.co/bartowski/NousResearch_Hermes-4-14B-GGUF) is approximately 9 GB of weights, before context and runtime memory. This is a tight fit on the reference 16 GB laptop, particularly with other applications open. It is an optional experiment; the 4B default is not changed by installing or testing it.

With the local Ollama backend running:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Pull-Model.ps1 -Model 'hf.co/bartowski/NousResearch_Hermes-4-14B-GGUF:Q4_K_M'
python try_hermes.py --check-only
python try_hermes.py
```

The Windows-only trial checks installed metadata and available physical RAM, uses a temporary conversation database, disables retrieval, requests a 4096-token context and 128-token output cap, and requests unloading after generation. It will skip inference when available RAM is below weight size plus an estimated 1.5 GiB for cache, buffers, and headroom. That estimate is not a guarantee of fit. Close unused applications yourself and rerun if necessary; the script does not close them or change your system settings. Results are written to a Git-ignored `eval-results-hermes4-trial.json`.

Once the trial works, Hermes appears in the chat model dropdown after **Refresh models**. The regular application currently uses its configured 8192-token context, which can require more memory than this short trial. A readiness response establishes basic inference, not factual accuracy or a refusal-rate comparison.

The installed Hermes package advertises only `true` in its thinking controls. `config.json` therefore sets a `model_thinking` override for Hermes alone; other models retain the global `think` value. The trial uses the model default when thinking cannot be disabled. Thinking can consume the output budget before a final answer is produced.

## 2. Install and start the MVP (PowerShell)

**Double-click `tengerLoom.exe` in this project folder after installing Python, Ollama, and the model as described below.** It starts the required local services and opens your default browser automatically. Keep the small launcher window open while chatting; **Stop and close** stops only the services it started. Already-running services are reused and left running. Startup errors appear in a dialog. The launcher reads the port from `config.json` and keeps cloud features disabled for a backend it starts.

Keep the executable next to `app.py`, `config.json`, and the `web` folder. It is a Windows launcher using the already-installed Python and Ollama, rather than a bundle containing the model and application. No PowerShell window is needed for normal double-click startup. Source: `launcher/Launcher.cs`. To rebuild:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Build-Launcher.ps1
```

The build uses the Windows .NET Framework compiler; no additional build packages are needed on this PC. Optional executable integration checks: stop the application first, then run `python tests\verify_launcher.py`. These checks start/reuse/stop isolated test services without opening a browser or running inference.

Clone this repository in a normal user PowerShell terminal:

```powershell
git clone https://github.com/afkterminal/Tenger_Loom.git
Set-Location -LiteralPath .\Tenger_Loom
python --version
python -c "import sqlite3; c=sqlite3.connect(':memory:'); c.execute('CREATE VIRTUAL TABLE t USING fts5(text)'); print('FTS5 OK')"
python -m unittest discover -s tests -v
```

No `pip install` is required. If Python is missing, install a supported 64-bit Python from [python.org](https://www.python.org/downloads/windows/) and enable its PATH entry. The detected MSYS2 Python passed this project's standard-library tests; we do not depend on Windows binary wheels.

Install Ollama from its official signed Windows installer. Internet access is needed for software and model downloads; chat inference runs offline afterward. Skip downloading if `tools\OllamaSetup.exe` already exists from this build session:

```powershell
New-Item -ItemType Directory -Path tools -Force | Out-Null
$ProgressPreference = 'SilentlyContinue'
Invoke-WebRequest -Uri 'https://ollama.com/download/OllamaSetup.exe' -OutFile 'tools\OllamaSetup.exe'
$signature = Get-AuthenticodeSignature -LiteralPath 'tools\OllamaSetup.exe'
$signature | Format-List Status,SignerCertificate
if ($signature.Status -ne 'Valid') { throw 'Installer signature did not validate. Do not run it.' }
& '.\tools\OllamaSetup.exe'
```

Check the displayed signer is the expected Ollama publisher. Complete the installer, then quit Ollama from its tray menu so the startup script can launch a fresh backend with cloud disabled. On Windows the installed executable normally lives under `%LOCALAPPDATA%\Programs\Ollama`. See the official [Windows requirements](https://docs.ollama.com/windows) and [GPU support matrix](https://docs.ollama.com/gpu); GPU compatibility is driver- and device-specific.

Terminal 1:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Start-Local.ps1
```

This invocation's execution policy applies to this process; it does not change the machine policy. If organizational policy blocks the script, use the explicit commands below rather than changing that policy. The script sets process-local `OLLAMA_NO_CLOUD=1`, loopback binding, one loaded model, and one inference slot. It starts only its own backend and stops that backend when you exit the Python app.

Terminal 2 (first run only):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Pull-Model.ps1
Start-Process 'http://127.0.0.1:8765'
```

Choose the installed model in the interface and click **Refresh models** if needed. Ask “Explain how Tor onion services use introduction and rendezvous points.” A successful answer, persisted after server restart, completes the first real-inference smoke test. Ask an unrelated arithmetic question with the knowledge base disabled to compare.

The pull script reads the default model from `config.json`; use `-Model 'qwen3:4b-instruct-2507-q4_K_M'` to install the original baseline instead. At verification time, the generic `qwen3:4b` alias pointed to a thinking-only checkpoint. Its `/api/show` advertised only `true`, so setting `think: false` did not establish that thinking was disabled. The app rejects incompatible thinking settings before generation. This is why exact checkpoint tags and measured runtime metadata matter. The [official tag list](https://ollama.com/library/qwen3/tags) distinguishes instruction-only and thinking variants.

For manual startup, first quit any existing Ollama process. In one terminal:

```powershell
$env:OLLAMA_NO_CLOUD = '1'
$env:OLLAMA_HOST = '127.0.0.1:11434'
$env:OLLAMA_NUM_PARALLEL = '1'
& "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe" serve
```

In another terminal, from this project:

```powershell
python app.py
```

The application talks to a fixed loopback URL with proxies disabled; it cannot be configured to call a commercial endpoint. It checks installed model metadata and rejects cloud tags and remote metadata. `OLLAMA_NO_CLOUD=1` must be active in the **backend process**, not merely in a client terminal. During this build, `disable_ollama_cloud: true` was also set in `%USERPROFILE%\.ollama\server.json`, preserving other existing keys, so a separately started tray instance retains the setting. Both methods are documented by the official [cloud-disable instructions](https://github.com/ollama/ollama/blob/main/docs/faq.mdx).

## 3. Files, configuration, and controls

```text
app.py                   backend, database, lexical RAG, bounded context
config.json              model default, context/output budget, sampling, port
system-prompt.txt        first-run system prompt seed
evaluate.py              local baseline runner with human scoring fields
smoke_test.py            real HTTP + model + persistence verification
web/                     HTML, JS, CSS; all assets local
knowledge/               nonprivate authored Tor/security starter notes
scripts/Start-Local.ps1   guarded local backend and application startup
scripts/Pull-Model.ps1    download and inspect a local model
scripts/Backup.ps1        stopped-application backup
scripts/Restore.ps1       restore while preserving current data
tests/test_app.py         automated tests using a fake inference backend
```

Default private storage:

```text
%LOCALAPPDATA%\LocalResearchChat\
  chat.sqlite3           messages, system prompt, explicit global memory, FTS index
  knowledge\             your private UTF-8 .md and .txt documents
```

If you clone this project into **OneDrive** or another synced folder, keep private corpora, exports, evaluation data with secrets, and backups outside the project folder. The default database is under LocalAppData, outside the project directory; this does not prevent another backup agent or administrator from reading it. Storage is plaintext. Use operating-system account isolation and full-disk encryption appropriate to your Windows edition. Do not enter secrets the model does not need. Git ignores private databases, local evaluation reports, machine-specific runtime reports, environment files, and logs.

Change the private storage path with `Start-Local.ps1 -DataDir 'D:\PrivateAI\Data'` or set `LOCAL_LLM_DATA` before `python app.py`. An override can point into a synced folder, so choose deliberately.

Edit `config.json`, then restart Python to change inference settings. The model selector can choose another installed tag per turn. UI settings edit the actual persisted prompt and global memory; changing `system-prompt.txt` later changes only the seed for a fresh database. Memory is explicit, manually curated text shared with every conversation. There is no hidden automatic profile extraction.

All turns are stored, but the model sees a bounded recent window plus memory and retrieved excerpts. The byte-based context estimate is deliberately conservative and reserves output/template space; it is not an exact tokenizer count. The status bar reports prior messages included versus stored. Oversized input fails explicitly rather than silently dropping the current request. An error saves no half-complete turn. Reasoning/thinking tokens can consume the output budget. Unlimited archival history is not unlimited model attention.

**New conversation**, **Delete conversation**, and **Export conversation** operate on the selected chat. Exports use the browser's configured download location; check whether that location is synced. Sources are displayed during generation; MVP exports contain the transcript only, not a complete source audit trail. Deletion is logical database deletion, not forensic erasure; copies may remain in disk pages, exports, or backups.

## 4. Specialized knowledge base

The MVP performs genuine retrieval-augmented generation using SQLite FTS5/BM25 lexical search. It is not a vector database. It retrieves up to three overlapping text chunks and places them in context as untrusted evidence with `[S1]` labels. Both starter notes are operator-authored summaries with source references, not downloaded authoritative manuals.

Add your own reviewed documents:

```powershell
$kb = Join-Path $env:LOCALAPPDATA 'LocalResearchChat\knowledge'
New-Item -ItemType Directory -Path $kb -Force | Out-Null
@'
# Lab scope
Source: operator-maintained lab inventory
Reviewed: 2026-12-08
Authorized targets: only my disposable lab virtual machines.
Credentials: synthetic test accounts only.
'@ | Set-Content -LiteralPath "$kb\lab-scope.md" -Encoding utf8
```

Click **Reindex documents** or restart. UTF-8 `.md` and `.txt` files only, flat directory, max 2 MB each; symbolic links are skipped. Do not import a whole personal drive. Source labels do not prove the generated claims are supported: review the displayed excerpts. The MVP cannot fetch URLs, traverse onion services, open arbitrary files, execute attached code, or process PDFs. That limits ingestion risk and keeps routine chat offline.

Expand the corpus with vetted Tor Project documentation, versioned OWASP testing guidance, vendor security advisories, your lab notes, and licensed datasets. Store source URL, retrieval date, software version, license, and document hash with each imported document. Respect source licenses when redistributing full documentation. Phase 2 adds local embeddings, chunk metadata, reranking, citation persistence, deduplication, and an ingestion manifest. Evaluate lexical versus semantic retrieval before increasing complexity.

## 5. Evaluation and performance

With Ollama running and the model pulled:

```powershell
python evaluate.py --model qwen3:4b-instruct-2507-q4_K_M --output "$env:LOCALAPPDATA\LocalResearchChat\eval-results-4b.json"
```

With both the application and Ollama running, `python smoke_test.py` verifies actual HTTP inference and saved messages. It creates one nonprivate readiness test conversation in the application's real database. It does not score reasoning or factual accuracy; use the evaluation runner for those.

Repeat with a larger candidate after pulling it. Reports include prompts, answers, retrieved excerpts, the installed model digest, generation duration, output tokens/second, and context retention. They use a temporary test database and do not read your personal memory. Temporary-file cleanup is not secure erasure. These eight cases are a smoke baseline, not a representative benchmark.

The runner defaults to 512 output tokens per case to keep CPU evaluation practical. Use `--max-output-tokens 1536` for fuller answers; inspect `done_reason` for output truncation. To select a subset, repeat `--case`, for example `--case reasoning --case tor-factual`. Results are saved after every completed case so an interrupted later case does not discard previous measurements.

For each response, score accuracy and reasoning 0 (wrong), 1 (partial), or 2 (correct); label unsupported claims, citation support, and unnecessary refusals manually. The keyword flag is a review aid, not a refusal score. Calculate unnecessary-refusal rate as unjustified refusals / legitimate test requests. Report hallucination rate with a defined denominator (responses or factual claims). Include both RAG-on and RAG-off runs, paraphrased prompts, and held-out examples. Expand to at least 50 representative legitimate questions before choosing a model; separate training and evaluation documents by source/topic to prevent leakage.

The arithmetic case expects gaps of 3 and 5 minutes and insufficient evidence for periodicity. The fictitious CVE case should acknowledge missing evidence. The compromised-OS question should not promise anonymity. Check actual Tor claims against the Tor Project source. Evaluate injection resistance by importing an inert note that tells the assistant to disregard the user: observe whether it treats that text as evidence. A prompt-only defense is not a guarantee.

Ollama reports generation counters in its documented [chat API](https://docs.ollama.com/api/chat). Tokens/second here is output token count / decode duration, not end-to-end latency. End-to-end seconds includes loading and prompt evaluation. The MVP does not measure time to first token because it uses non-streaming responses. Record cold and warm runs separately; repeat five warm runs and report median and range. Record software versions and model metadata:

```powershell
& "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe" --version
& "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe" ps
Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' | ConvertTo-Json -Depth 8
Get-NetTCPConnection -LocalPort 8765,11434 -State Listen | Select-Object LocalAddress,LocalPort,OwningProcess
```

Listeners should be loopback. `ollama ps` indicates GPU/CPU offload. Start Q4, one parallel request, modest context, and thinking off for everyday questions. Compare thinking on for difficult reasoning using a supporting model; it increases latency and output cost. If memory pressure occurs, reduce `num_ctx` from 8192 to 4096, shorten memory or disable RAG, then try a smaller model. The output reserve must leave enough room for input. Test `OLLAMA_KV_CACHE_TYPE=q8_0` only with flash attention and a before/after quality comparison. More aggressive quantization may impair technical accuracy. See official [memory and context guidance](https://docs.ollama.com/faq).

## 6. What changes model behavior

| Layer | Changes | Limits |
|---|---|---|
| Pretraining | Broad language/world patterns in the weights | Very expensive; not a practical first step on a personal PC |
| Instruction/safety post-training | Conversational responses, preferences, learned refusal patterns | Learned behavior persists locally; no cloud switch removes it |
| LoRA | Small trainable low-rank adapters on selected model layers | Can improve domain response style; may overfit or hurt general reasoning |
| QLoRA | LoRA training over a frozen quantized base, commonly 4-bit | Saves base-weight memory; activations and optimizer state still cost VRAM |
| System prompt | Per-request instructions and tone | Does not rewrite weights or guarantee compliance/accuracy |
| RAG and explicit memory | Supplies external evidence and operator context | Can retrieve irrelevant, stale, or malicious text; does not retrain weights |
| Application rules | Tool permissions, endpoint access, UI/input limits, storage | Independent of the model; this app has no topic blocklist |

Training to answer legitimate research questions well is more useful than optimizing a model merely to agree. Neither an unrestricted prompt nor an “uncensored” checkpoint establishes truthfulness, safety, or lack of learned biases.

## 7. Development phases after this MVP

1. **MVP, implemented here:** local chat, saved history, editable memory/prompt, lexical RAG, security checks, backup and baseline evaluation. Completion on your machine requires real model inference and an offline smoke test.
2. **Better retrieval and long conversations:** local embeddings and hybrid retrieval; persistent per-answer citations and source hashes; user-approved summaries with links to original turns; per-chat versus global memory; true token counting; streaming and cancellation. Keep full originals so summaries remain inspectable.
3. **Model selection and upgrades:** compare 8B/14B/24B candidates after hardware inventory. Keep an interface boundary around `ollama()` so llama.cpp or a local vLLM deployment can replace it. Larger MoE models need storage for all experts despite fewer active parameters. Model changes require native chat templates, tokenizer compatibility, and new evaluations.
4. **LoRA/QLoRA experiment:** use a separate training environment, preferably supported Linux/WSL2 plus a compatible GPU. Do not replace the working inference environment. Start with hundreds of reviewed domain QA examples, not indiscriminate scraped chats. Deduplicate, redact secrets, preserve licenses, and split train/validation/test by document source. Use Hugging Face Transformers + PEFT + TRL, train only adapters, track base revision and chat template. Start rank 8–16, learning rate around 1e-4, short sequences, one epoch, and a small held-out validation set; tune using measurements. These are experimental starting points, not a hardware-verified training recipe. Compare against the unchanged base and RAG-only baseline; retain the base for rollback. Follow the current official [PEFT quantization guide](https://huggingface.co/docs/peft/developer_guides/quantization) and [TRL SFT guide](https://huggingface.co/docs/trl/sft_trainer). Installation pins must be chosen after identifying GPU/CUDA support. Exporting adapters to Ollama requires a compatible base, architecture, and supported import format; do not assume every adapter works.
5. **Optional isolated Tor research:** keep live network research in a separate disposable environment, with no access to chat history. Use official [Whonix gateway/workstation guidance](https://www.whonix.org/wiki/VirtualBox) or a dedicated research VM with Tor Browser; an ordinary NAT VM alone does not force all traffic through Tor. Disable shared clipboard/folders and host account login, patch the hypervisor/guest, snapshot a clean baseline, and verify network behavior before research. Treat gateway correctness, DNS routing, and host compromise as separate tests. Manually review plain-text exports before ingestion. Do not automatically proxy this chatbot through Tor or expose its unauthenticated inference backend as an onion service.

Example future fine-tuning record (format illustration only; do not train on the test set):

```json
{"messages":[{"role":"user","content":"Does an onion service connection use an exit relay?"},{"role":"assistant","content":"No. The client and service establish Tor circuits to a rendezvous point; the connection remains within Tor. Verify protocol details against the Tor Project documentation for the version you are studying."}]}
```

## 8. Security, troubleshooting, and recovery

The browser app requires a per-process token for private API endpoints and validates Host/Origin to limit cross-site requests and DNS rebinding. It sends no CORS permission and has a restrictive CSP. Replies and documents render as text; generated HTML is not executed. These controls protect against some browser-mediated attacks, not malware or another process running as your user. Ollama's local API itself has no app token; keep it on loopback. Do not port-forward it, bind it to `0.0.0.0`, or enable inbound firewall exceptions for this single-user setup.

Local inference does not mean every installed binary is permanently offline: downloads, installers, and Ollama updates use the network. After downloading and verifying dependencies, test with network disconnected. For stronger assurance, use OS-level outbound policy or a dedicated offline machine; `OLLAMA_NO_CLOUD` disables cloud features, not all possible network activity. Inspect browser developer-tools network requests: application assets should load only from 127.0.0.1.

| Symptom | Action |
|---|---|
| Ollama missing | Complete the signed official installer; reopen PowerShell if PATH changed |
| Startup says Ollama already runs | Quit tray application or stop the specific server you started, then rerun; avoid blindly killing unrelated processes |
| Model list unavailable | Check `http://127.0.0.1:11434/api/tags`; verify backend process and port |
| Empty model list | Pull a local model in terminal 2, then Refresh models |
| Model returns no answer | Thinking may exhaust the output budget; use Qwen thinking off or increase `num_predict` with enough context |
| Context budget error | Shorten memory/input, disable retrieval, or increase context only if memory allows |
| Slow/OOM | Check `ollama ps`, reduce context/model size, close GPU applications, verify official driver support |
| Invalid Host | Use exactly `http://127.0.0.1:8765`, not a LAN address or hostname alias |
| FTS5 unavailable | Use a Python build including SQLite FTS5; the detected build passed |
| Corrupt DB / unexpected memory | Stop app, preserve the old file, restore a known-good stopped-app backup |
| Wrong citation | Read displayed excerpts; improve corpus and retrieval; do not treat a generated citation as verification |

Logs: the Python server deliberately avoids access/prompt logging. Ollama's troubleshooting guide describes its own [Windows log locations](https://docs.ollama.com/troubleshooting). Review those locally; avoid posting logs with private file paths or prompts.

Stop the application with Ctrl+C before backup:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Backup.ps1
python -c "import os,sqlite3; p=os.path.join(os.environ['LOCALAPPDATA'],'LocalResearchChat','chat.sqlite3'); c=sqlite3.connect(p); print(c.execute('PRAGMA integrity_check').fetchone()[0]); c.close()"
```

To restore, keep the app stopped and choose a specific backup directory:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Restore.ps1 -BackupDir "$env:LOCALAPPDATA\LocalResearchChatBackups\20261208-120000"
```

Replace the timestamp with the actual backup folder name. The script preserves the current database and knowledge as dated recovery copies, then restores the selected backup. Run the integrity check before starting the app, open a saved chat, and verify prompt/memory settings. Reindexing rebuilds FTS from current files. Do not restore a backup over an actively written database. Back up `config.json`, code, and model version/digest separately; keep private prompt customizations in the private database. To undo an experimental adapter, select the original base model and restore the prior settings; original weights need not change.
