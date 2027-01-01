# Vendored pure-Python dependencies (Android build only)

The APK runs CPython on the device through [Chaquopy](https://chaquo.com/chaquopy/),
which can only install packages that either ship no compiled code or have a
Chaquopy-built wheel. Three things the desktop build takes for granted do not fit
that constraint, so they are vendored here instead.

This directory is appended to `sys.path` by `android/pysrc/chesslens_server.py`,
so anything installable through Chaquopy's pip still wins over these copies.

| Package | Why vendored | Source |
|---|---|---|
| `yaml/` | PyYAML's pure-Python modules, so `explanation/prompts` can read `chat.yaml` without a C extension. | PyYAML 6.0.5 (`lib/yaml`), MIT licence — <https://pyyaml.org/> |
| `anthropic/` | The real SDK needs `jiter` and `pydantic-core` (Rust extension modules with no Android wheels). | Written for this repo; mirrors the SDK surface the server uses. |
| `openai/` | Same reason (`jiter`, `pydantic-core`). | Written for this repo; covers Chat Completions, Responses and model listing. |

The shims are deliberately thin: they hold no prompt or provider logic, only the
HTTP calls, response objects (`model_dump()` included, because the chat agent
echoes model output back to the API) and the exception names that the server's
`except` clauses reference (`APIError`, `AuthenticationError`, `RateLimitError`,
`APIStatusError`, `OverloadedError`).

Only the Android build uses them. On desktop, `requirements.txt` installs the
real SDKs and nothing here is on `sys.path`.
