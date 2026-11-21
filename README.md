Not an empty repo anymore
## Development

- `uv sync` installs the toolchain; `make check` runs ruff, pyright (strict) and pytest.
- `make hooks` once per clone wires `.githooks/pre-commit` (runs `make check`).
- CLI: `uv run leatherwork check|render|schema` (see `--help`).
