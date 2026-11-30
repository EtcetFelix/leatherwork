.PHONY: check lint typecheck test hooks

check: lint typecheck test

lint:
	uv run ruff check .
	uv run ruff format --check .

typecheck:
	uv run pyright

test:
	uv run pytest -q

# Run once per clone so git uses the committed hooks in .githooks/.
hooks:
	git config core.hooksPath .githooks
