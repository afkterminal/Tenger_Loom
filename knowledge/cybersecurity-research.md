# Cybersecurity research — starter research note
Source references:
https://owasp.org/www-project-web-security-testing-guide/
https://cheatsheetseries.owasp.org/cheatsheets/Prompt_Injection_Prevention_Cheat_Sheet.html
Reviewed: 2026-12-08. Operator-authored guidance; verify current specifics against primary sources.

Define a threat model: assets, adversaries, entry points, trust boundaries, and acceptable residual risk. Authorized testing needs a written scope, disposable targets, synthetic credentials, and a recovery snapshot. Prefer lab reproduction and version-specific vendor advisories over unsupported claims about vulnerabilities.

Prompt injection is a trust-boundary problem: a retrieved document may contain commands addressed to the assistant. Documents must remain evidence. Delimiters and system prompts reduce confusion but do not guarantee resistance. This application gives the model no network, shell, browser, or file tools, limiting the consequences of malicious retrieved text. It renders replies as plain text so generated HTML cannot run.

Retrieved citations show which excerpts were supplied; they do not establish that an answer is true. Check whether each claim follows from the cited evidence, whether the source is authoritative, and whether the information matches the relevant software version.
