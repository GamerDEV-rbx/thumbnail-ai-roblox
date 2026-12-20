# Thumbnail AI for Roblox

A local, Windows desktop app that makes **Roblox game thumbnails (1920x1080) and icons (512 or 1024 square)** with an image model running on your own GPU. It is built around an assistant that knows Roblox: metrics (CTR, qPTR, D1/D7 retention), memes, avatars, and the visual language of today's simulator and tycoon games.

> **Status: early.** The whole pipeline runs end to end on an 8 GB laptop GPU, but the image quality of the base model alone is **not production grade yet** (AI tells in hair, hands, small text and props). A LoRA training pipeline is included, but **no trained LoRA is shipped**. Treat it as a work in progress, not a finished product.

## What it does

- **Generator app** (chat style, minimalist UI): write a prompt, attach reference images, give a place link or a Studio `.rbxl`, choose Thumbnail or Icon, size and quality (Low, Medium, High, Extra high). Saved chats, click an image to edit it, A/B variants that change one detail, Save as, Windows notification when done.
- **Assistant ("brain")**: understands Portuguese and English, searches the web, reads references and your place file, plans the shot, calls the image engine, then reviews the result against the rules below.
- **Rules from research**: `References/rules/` holds what makes thumbnails and icons perform (`ctr_alto.md`, `ctr_baixo.md`, `thumbnail.md`, `icon.md`), a checklist of AI-look defects to avoid (`avoid_ai_look.md`), and Roblox terms and memes (`References/knowledge/`).
- **Place analysis**: `References/tools/rbxl/` reads `.rbxl` and `.rbxlx` files without Roblox Studio and extracts the game's mechanics, models, UI text and palette.
- **Training Studio**: add references and notes, build a captioned dataset, train a LoRA locally (8 GB) or in the cloud.

## What is NOT in this repository

| Missing | Why |
|---|---|
| Model weights (`*.gguf`, `*.safetensors`) | Large, and under their own licenses. You download them yourself. |
| Collected thumbnails, icons and avatar renders | They belong to their creators and to Roblox. The collection tools fetch them to your machine only. |
| Scraped game data (Rolimons and Roblox API dumps) | Not redistributable. Re-run the tools. |
| A trained LoRA, generated images, the built `.exe` | Not produced in this repo yet. |

## Requirements

- Windows 11, Python 3.11
- NVIDIA GPU with 8 GB of VRAM or more (developed on an RTX 4060 Laptop; about 3.5 minutes per image, about 2 of them loading the model). Keep a laptop plugged in: on battery the GPU throttles and everything gets about 2.5 times slower.
- 32 GB of RAM recommended (the GGUF weights are read into memory, not converted on disk)
- Disk: about 4 GB for the AI environment plus 6 to 25 GB of weights, depending on what you download

## Setup

All paths in configs and scripts are placeholders (`C:\Users\YOUR_USER\ThumbAI\...`). Search for `YOUR_USER` and set them to your own folders. The main files are `Model/engine/config.json`, `Model/brain/config.json` and `Model/training/profiles.json`.

1. Create the AI environment and install the packages in [`Model/scripts/requirements.txt`](Model/scripts/requirements.txt) (PyTorch with CUDA first, as written there).
2. Create the app environment: `pip install -r Application/requirements.txt`.
3. Download the weights and put them where `Model/engine/config.json` points. The exact files, sizes, licenses and layout are in [`Model/README.md`](Model/README.md) (Portuguese). Check `python -m thumbengine doctor` from `Model/engine`.
4. Run the app from `Application/`: `python app.py` (generator) or `python studio.py` (training studio). `--demo` runs with placeholder images and no GPU.
5. Optional: build the `.exe` with `Application/packaging/build.ps1`.

## Layout

```
Application/   desktop app (Python + pywebview, HTML/CSS/JS front end), design docs, packaging
Model/
  engine/      thumbengine: image generation (FLUX via diffusers, GGUF)
  brain/       thumbbrain: the Roblox-aware assistant, web search, review
  training/    thumbtrain: dataset builder, captioning, LoRA training (local and cloud)
References/
  rules/       CTR rules and the avoid-AI-look checklist
  knowledge/   Roblox terms, memes, avatar notes
  research/    analysis of top games (sources and findings)
  ai_defects/  notes on what makes an image read as AI-made
  tools/       collection, ingestion and .rbxl analysis tools
ARCHITECTURE.md   the contract between the three parts
```

## Documentation language

The code and the app UI are in English. Most design and research documents (`ARCHITECTURE.md`, the READMEs inside each folder, `References/`) are in Brazilian Portuguese.

## Honest limits

- No model can guarantee a click-through rate. The real number comes from Roblox's own thumbnail test, which is why the app can generate A/B variants.
- Small text, hands, hair and repeated props are where the base model still fails. The review step catches the worst cases, not all.
- The assistant's local vision review could not reliably tell AI-made images from real ones in tests.

## License

MIT, see [LICENSE](LICENSE). Third-party code, libraries and **model licenses (including the FLUX Community License)** are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Not affiliated with Roblox Corporation.
