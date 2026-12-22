.PHONY: setup run test lint

setup:
	uv sync
	mkdir -p models
	curl -fL -o models/pose_landmarker_full.task https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/latest/pose_landmarker_full.task

run:
	uv run python -m airddr

test:
	uv run python -m unittest discover -s tests

lint:
	uvx ruff check .
