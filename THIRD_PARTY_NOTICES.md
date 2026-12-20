# Third-party notices

The project's own code is under the MIT License (see `LICENSE`). This file lists what else is involved and under which terms. It is a good-faith summary, not legal advice: always read the license text at the source.

## Code included in this repository

| Component | Where | License |
|---|---|---|
| `train_dreambooth_lora_flux3_klein.py` from [huggingface/diffusers](https://github.com/huggingface/diffusers) v0.43.0, Copyright 2025 The HuggingFace Inc. team | `Model/training/vendor/` | Apache License 2.0. The file is unmodified and keeps its original license header. |

## Libraries used at run time (not included, installed with pip)

| Library | License (check the project for the current terms) |
|---|---|
| PyTorch | BSD-style |
| diffusers, transformers | Apache-2.0 |
| bitsandbytes | MIT |
| gguf (llama.cpp `gguf-py`) | MIT |
| pywebview | BSD-3-Clause |
| Pillow | HPND |
| PyInstaller (only to build the `.exe`) | GPL-2.0-or-later with a bootloader exception |

## Model weights (not included, downloaded by the user)

This repository contains **no model weights**. You download them yourself and accept their licenses.

| Model | License |
|---|---|
| FLUX 3 Image Klein (GGUF builds by Unsloth, original by Black Forest Labs) | The Hugging Face model pages list a custom license ("flux-kommunity-license" / FLUX Community License). **Read it before using the model, especially for commercial use.** It applies to the weights and may apply to the images you generate. |
| Qwen3-VL-4B-Instruct (text encoder and local assistant, plus its `mmproj` vision file) | Apache-2.0 |

If you train a LoRA on top of FLUX, the result is a derivative of the base model and is subject to the same license.

## Roblox, game images and data

- This project is an independent tool. It is **not affiliated with, endorsed by or sponsored by Roblox Corporation**. "Roblox" and related names, logos, avatars and catalog items are trademarks or property of Roblox Corporation and their creators.
- The thumbnails, icons and avatar renders of other creators' games are **their authors' property**. This repository ships none of them. The collection tools download public images only to your own machine, for private local use. Respect the copyright of the creators and Roblox's Terms of Use.
- Data about games (player counts and similar) comes from public endpoints of Roblox and from rolimons.com. It is not redistributed here.
- Gemini, FLUX and other model names are trademarks of their owners.

## Fonts

The interface uses fonts that ship with Windows 11 (Segoe UI Variable, Sitka Text, Cascadia Mono). They are not bundled.
