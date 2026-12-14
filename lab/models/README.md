# Model inventory — initial candidates

- Semantic library: [bge-m3](https://ollama.com/library/bge-m3)
- General: [qwen3.5:4b](https://ollama.com/library/qwen3.5:4b)
- Coding: [qwen2.5-coder:7b](https://ollama.com/library/qwen2.5-coder:7b)
- Engineering: [deepseek-r1:8b](https://ollama.com/library/deepseek-r1:8b)

Models are external downloads, never committed to Git or shipped in the installer.
Install Ollama on the owner PC. From PowerShell in the checkout, run
`./lab/models/pull.ps1 -Role general` (or coding, engineering, memory, all).
The script asks for confirmation before downloading. The runtime requests a 4096
token context, bounded generation and keep_alive=0; this requests unloading
after each answer, not a guarantee of exclusive GPU use. Real speed, RAM/VRAM,
Arabic and coding quality remain unmeasured on the owner PC.
