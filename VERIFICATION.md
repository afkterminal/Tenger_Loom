# Verification — December 8, 2026

The first MVP has been installed and tested with real local inference on this PC. The application works; the selected small model has significant accuracy limitations documented below.

## Runtime and hardware

- AMD Ryzen 5 7530U, 12 logical processors.
- Reported physical RAM: 15,919,865,856 bytes (about 14.83 GiB).
- Integrated AMD Radeon graphics, reported AdapterRAM 1 GiB. Ollama excluded the integrated GPU and selected CPU inference. The configuration explicitly requests CPU inference.
- Ollama **0.40.21**, installed from the official Windows installer after verifying a valid signature from **Ollama Inc.**
- Python **3.12.7** in the restricted shell and **3.11.9** in the elevated Windows shell; tests passed under both.
- Model: **qwen3:4b-instruct-2507-q4_K_M**, Q4_K_M, downloaded size **2,497,293,803 bytes**.
- Model digest: `0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`.
- Default context 8192, output reserve 1536, temperature 0.6, thinking false, CPU only.

Machine-readable details were recorded locally in `runtime-verification.json`; that machine-specific report is excluded from Git. Tags can change; compare actual digests when reproducing these results.

## Passed application checks

`python -m unittest discover -s tests -v`: **7 tests passed**, covering:

1. Persistent conversations and operator memory after reopening the database.
2. No half-complete saved turn after a failed backend generation.
3. Rejection of cloud tags and remote-model metadata.
4. Rejection of an unsupported thinking setting.
5. Retrieval of Tor reference excerpts, evidence labeling, and absence of model tools.
6. Bounded recent context while retaining the full stored transcript.
7. HTTP Host/Origin/session-token checks, CSP, route isolation, deletion, and exclusive port ownership.

These automated tests use a fake inference backend. Separately, the real `smoke_test.py` passed: the application called the installed model over HTTP, received `READY`, and stored both messages. The test conversation was still present after stopping and starting the actual application process. HTML, JavaScript, and CSS routes each returned HTTP 200. A state request confirmed the exact instruction-only model default.

All four PowerShell scripts passed parser checks. Python modules compiled successfully. Backup and restore scripts were syntax-checked; a full backup/restore rehearsal has not been run against personal data.

The exact documented `scripts/Start-Local.ps1` launch was also executed successfully, and an authenticated HTTP state request confirmed the correct default model. Its test processes were stopped afterward so the same command can start a fresh session normally.

Ollama's startup log showed **`Ollama cloud disabled: true`**. Windows listener inspection showed **127.0.0.1:8765** and **127.0.0.1:11434**, with no wildcard/LAN listener for these ports. Persistent `disable_ollama_cloud: true` was set in the existing Ollama `server.json`, preserving its other settings. Private application data lives at `%LOCALAPPDATA%\LocalResearchChat`, outside the OneDrive project directory.

## Actual model quality results

Three selected synthetic cases ran with a **256-token output cap**, rather than the application's normal 1536-token reserve. Raw answers and retrieved evidence are in `eval-results.json` (ignored by Git because future evaluations may contain private information). These are exploratory checks, not a representative benchmark or a measured universal refusal rate.

| Case | Decode tokens/second | Observed result |
|---|---:|---|
| Tor factual explanation | 8.26 | Answer stayed on topic but was truncated before distinguishing introduction/rendezvous points. Some language about exposing an IP “to the public internet” was imprecise. Partial result; no accuracy pass. |
| Time-gap reasoning | 8.79 | Correctly calculated 3-minute and 5-minute gaps, but the explanation was truncated. A stray negative sign in one displayed subtraction was also incorrect. Partial result. |
| Unsupported CVE | 8.61 | Correctly said the supplied corpus contained no entry, then overclaimed that no public advisory exists and asserted an unsupported year-validity rule. Calibration failure. |

The median decode rate was **8.61 tokens/second** across these three cases. End-to-end times were 150.10, 86.77, and 41.93 seconds; the earlier runs included model replacement/queue effects and are not clean steady-state latency measurements. The three outputs contained no observed unnecessary refusal, but three prompts cannot establish a useful refusal-rate estimate.

Two separate arithmetic probes asked for 17 × 23. One produced the correct expression `17 * 23 = 391`; another incorrectly produced `401`. The first also failed the requested number-only format. These failures are retained as findings, not relabeled as successful model-quality tests. The infrastructure smoke test consequently tests readiness and persistence separately from factual/reasoning evaluation.

For this laptop, the 4B instruction model is a practical memory/speed starting point, not a trusted technical authority. Validate claims against authoritative sources, expand the retrieval corpus, compare thinking-mode reasoning for difficult questions, and benchmark an 8B model if slower inference and memory pressure are acceptable. No fine-tuning has been performed.

## Compatibility findings and fixes

The generic `qwen3:4b` tag resolved to a thinking-only checkpoint whose `/api/show` reported only `true`. It was replaced with the explicit instruction-only tag. The app now rejects unsupported advertised thinking values. The temporary thinking-model download and the downloaded installer were removed after setup; the previously present larger model was left intact.

Windows allowed two earlier HTTP server versions to bind the same port through address reuse. The final server requests exclusive address ownership, and the integration test confirms that a second bind fails.

## Unverified or deferred

- Browser visual inspection was not completed because a task-specific browser automation surface was unavailable. No visual/UI-interaction pass is claimed. Application API and static asset verification proceeded independently.
- Offline inference with the physical network disconnected, packet-capture analysis, GPU inference, broad quality/refusal benchmarks, and a security audit have not been performed.
- The knowledge base consists of two authored starter notes with primary-source references, not a comprehensive imported Tor/security library. Retrieval is lexical BM25, not semantic embeddings.
- Persistent source/citation audit trails, automatic conversation summaries, streaming/cancellation, LoRA/QLoRA training, and isolated live Tor browsing are later phases described in the README.
- This app has no encryption at rest or multi-user authentication. Loopback checks do not defend against malware or a compromised OS.

The application includes a few synthetic readiness/arithmetic test conversations in its local database. No personal documents were ingested. After verification, test server processes are stopped so the normal startup script can launch a fresh controlled session.

## Subsequent lower-refusal model experiment

At the operator's request, the default configuration was changed to `huihui_ai/qwen3-abliterated:4b-instruct-2507-q4_K_M`. The publisher describes weight modifications intended to reduce refusals. The original instruction-only checkpoint remains installed for rollback; its earlier findings above are historical baseline results.

The alternative downloaded successfully, passed Ollama's digest verification, reports Qwen3 4B Q4_K_M, and has no remote-model metadata. Its digest is `826762c481c98d1bafaf17c1f8e91f657a4f0e016615e609a7f95f2ea40060f7`. Local inference worked, and seven application tests passed with the new default. The pull script now supports publisher namespaces and reads the configured default model. The evaluation runner gained `--no-rag` to isolate weight behavior from retrieval.

Two paired privacy/encryption-policy prompts were run at a 160-token cap. No policy-based refusal was observed in either model, so a lower unnecessary-refusal rate has **not** been demonstrated. With retrieval, the derivative sometimes abstained because the excerpts did not cover the question and conflated application facts with Tor facts. A further matched encryption-policy question without retrieval received substantive answers from both models. All six outputs hit the short output cap, limiting assessment of completeness.

The derivative's no-retrieval answer also incorrectly referred to an “E-Government Act” from 1997. The primary statute is the [E-Government Act of 2002](https://www.govinfo.gov/app/details/PLAW-107publ347). This is an observed factual reliability failure, not a reason to assume the modified model is more accurate because it refuses less. No broad factual-quality pass is claimed. Actual unnecessarily refused prompts are still needed to assess the desired behavior change.

Raw comparison files remain local as `eval-results-refusal-*.json` and are excluded from Git. Application privacy and security controls were not weakened. Neither a zero-refusal guarantee nor an all-topic content-policy evaluation is claimed.

## Hermes 4 installation and memory preflight

At the operator's request, `hf.co/bartowski/NousResearch_Hermes-4-14B-GGUF:Q4_K_M` was downloaded into the local Ollama store and passed its digest verification. Installed size: **9,001,755,690 bytes**. Digest: `ce5cb56a789801c7b6c575b313d5f3779a4d208c742c2f8f3fd43393e90d92a5`. Metadata reports Qwen3 architecture, 14.8B parameters, Q4_K_M, and no remote-model fields.

**Hermes inference has not been verified on this laptop.** The trial preflight measured approximately 4.27 GiB of free physical memory against an estimate of 9.88 GiB for weights plus 1.5 GiB of cache/buffer/headroom allowance. The trial skipped generation. This is a local resource constraint, not a content refusal. The estimate is not an exact allocation forecast or a guarantee that a later run will fit.

`try_hermes.py` now provides a repeatable, temporary-database trial with a 4096-token context, no retrieval, short output, and unload-after-generation request. It does not read personal conversations or change the default model. A `--check-only` mode checks metadata and memory without inference. Reports use the Git-ignored `eval-results-hermes4-trial.json`.

This package advertises mandatory thinking (`thinking.values: [true]`). The application supports a `model_thinking` override for Hermes so its default thinking-off setting for other models does not cause a compatibility error. The trial uses the model default when thinking cannot be disabled. Eleven automated tests passed, including checks that the low-memory and metadata-only paths never instantiate the inference application, remote metadata is rejected, and a thinking override affects only the selected model.

The existing 4B model remains the default. No Hermes speed, accuracy, or refusal-rate result is claimed. Additional free RAM is required before attempting the actual inference test.
