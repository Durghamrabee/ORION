# ORION Engineering & AI Lab

Dedicated developer work area; implementation is in the packaged
[agents](../orion/agents/) and [engineering](../orion/engineering/) modules.

- [Model inventory and download](models/README.md)
- [Architecture and operating limits](../docs/02-architecture/engineering-lab.md)
- [Model sanity checks](benchmark_models.py)
- [Engineering projects](projects/README.md)

From an editable installation with Ollama models present:
`python -m lab.benchmark_models --run --role all`.
This sends only synthetic prompts to localhost and reports exact answers plus
wall-clock seconds. It does not execute model code or measure VRAM.
