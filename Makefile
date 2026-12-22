.PHONY: setup run test lint

setup:
	uv sync

run:
	uv run python -m airddr

test:
	uv run python -m unittest discover -s tests

lint:
	uvx ruff check .
