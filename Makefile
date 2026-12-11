# Bytecode goes to .data/pycache: Apple's Python otherwise writes it under ~/Library/Caches.
export PYTHONPYCACHEPREFIX := $(CURDIR)/.data/pycache
export PIP_CACHE_DIR := $(CURDIR)/.data/pip-cache

.PHONY: ci ci-fast test setup-whisper setup-ocr demo examples samples doctor
ci:
	ci/run.sh
ci-fast:
	ci/run.sh --fast
test:
	.venv/bin/python -m pytest -q -p no:cacheprovider
setup-whisper:
	ci/run.sh --fast >/dev/null || true
	.venv/bin/python -m pip install -q "openai-whisper>=20231117"
setup-ocr:
	ci/run.sh --fast >/dev/null || true
	.venv/bin/python -m pip install -q --only-binary=:all: "pyobjc-framework-Vision>=11.1"
doctor:
	bin/summarise --doctor
# One command, every sample: Ollama when it is running, the extractive engine otherwise.
demo:
	bin/summarise -o .data/demo samples/*.m4a samples/*.mp4 samples/*.pdf samples/*.html
	@echo "open .data/demo/*.html"
# Rebuild examples/ with the default model (see examples/README.md).
examples:
	scripts/make-examples.sh
samples:
	.venv/bin/python scripts/make-samples.py all
