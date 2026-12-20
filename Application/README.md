# Application: Gerador e Estúdio de treino

Aplicativo de janela (Windows) do Thumbnail AI. A interface é em inglês; este documento é em português. Desenho completo em `design/DESIGN.md`, regras visuais em `design/visual_guidelines.md`, protótipo em `design/prototype/index.html` e capturas em `design/screenshots/`.

## Como rodar

```
C:\Users\YOUR_USER\ThumbAI\appvenv\Scripts\python.exe app.py            # Generator
C:\Users\YOUR_USER\ThumbAI\appvenv\Scripts\python.exe studio.py         # Training Studio
... app.py --demo          força o modo demo nesta execução
... app.py --browser       abre no navegador padrão em vez da janela
... app.py --server-only   só o servidor local (imprime a URL em JSON; usado nos testes)
```

O ambiente `C:\Users\YOUR_USER\ThumbAI\appvenv` tem `pywebview` e `Pillow` (ver `requirements.txt`). A IA roda em outro ambiente, `C:\Users\YOUR_USER\ThumbAI\venv`. Se o app já estiver aberto, rodar de novo só abre a janela pedida no mesmo processo (Gerador e Estúdio dividem a fila de GPU).

Protótipo sem Python: abra `design/prototype/index.html` (gere de novo com `python design/build_prototype.py` depois de mudar a interface). `?app=studio` abre o Estúdio; o botão "Prototype" troca os cenários.

Empacotar (opcional, fase final): `powershell -ExecutionPolicy Bypass -File packaging\build.ps1` gera `C:\Users\YOUR_USER\ThumbAI\dist\ThumbnailAI\ThumbnailAI.exe` e `ThumbnailAI-Studio.exe`.

## Como funciona

```
janela pywebview (WebView2)  ->  http://127.0.0.1:<porta aleatória>/index.html?t=<token>
        ui/ (HTML, CSS, JS)  <->  thumbapp/server.py   POST /api/<método>, SSE /api/events, /f/<arquivo>
                                      |
                                      +-- generator.py  -> python -m thumbbrain chat --request turno.json   (Gerador)
                                      +-- training.py   -> python -m thumbtrain build-dataset | train          (Estúdio)
                                      +-- references.py -> References\ (index.jsonl, library, rules, inbox, tools\add_reference.py)
                                      +-- roblox.py     -> References\tools\roblox_api.get_game_info, ou a API pública do Roblox
```

| Arquivo | Papel |
|---|---|
| `thumbapp/engine.py` | Descobre o Python da IA e os pacotes `thumbbrain`, `thumbengine`, `thumbtrain` (só contam com `__main__.py`), o arquivo do modelo (via `Model\engine\config.json`) e decide o modo: `real` (cérebro), `engine` (só o motor, sem conversa) ou `demo`. Recheca a cada 8 s e avisa a interface quando muda. |
| `thumbapp/generator.py` | Turnos: grava `ThumbAI\app\requests\<turno>.json` no formato de `thumbbrain.protocol.parse_turn`, roda o cérebro e transforma os eventos (`activity`, `message_delta`, `generation`, `done`, `error`) em blocos ordenados e eventos SSE. Toast do Windows ao terminar com a janela sem foco. |
| `thumbapp/mock_brain.py`, `mock_train.py`, `mock_engine.py` | Modo demo com os mesmos CLIs e eventos. Respondem em português ou inglês conforme a mensagem. `#error` na mensagem simula falta de VRAM. Nada vai para `Outputs\` nem para `ThumbAI\loras`. |
| `thumbapp/sessions.py` | Conversas (`ThumbAI\app\sessions\`), lixeira, busca, anexos (imagens e `.rbxl` gravados em blocos). |
| `thumbapp/references.py` | Library (index.jsonl + `<id>.json`), edição de tier e nota nos dois arquivos, inbox, regras. |
| `thumbapp/server.py` | Servidor local: token por execução, checagem de Host, só serve imagens de pastas permitidas. |
| `thumbapp/window.py` | Janelas nativas, barra de título escura, diálogos "Save as" e "Choose folder". |
| `thumbapp/notify.py` | Toast via WinRT/PowerShell. `packaging/register_notifications.ps1` (opcional) faz o toast mostrar "Thumbnail AI". |
| `ui/strings.en.json` | Todos os textos da interface. |
| `ui/js/core.js` | Transporte, markdown, ícones, menus, toasts, animações. |
| `ui/js/gerador.js`, `ui/js/studio.js` | As duas telas. `ui/js/mock.js` é o backend simulado do protótipo. |

## O que está ligado de verdade

| Parte | Estado |
|---|---|
| Cérebro `thumbbrain` | **Ligado.** O app roda `python -m thumbbrain chat --request <turno>.json` (cwd `Model\brain`, PYTHONPATH com `Model\brain` e `Model\engine`). Enquanto faltarem os pesos do motor (codificador de texto e VAE de `Model\engine\config.json`), passa `--mock`: conversa, atividades, A/B e edição reais do cérebro, imagens MOCK dele (gravadas em `Outputs\mock`). Quando os pesos existirem, o `--mock` sai sozinho. O mock do próprio app (`thumbapp.mock_brain`) só entra sem venv ou sem cérebro, ou com `--demo`. |
| Motor `thumbengine` | Usado direto (modo `engine`) se o cérebro não existir; eventos repassados pelo cérebro em `generation`. |
| Treino `thumbtrain` | `build-dataset` e `train` pelo contrato 3; LoRAs lidos de `ThumbAI\loras`. |
| References | Library, tier, nota, regras e inbox reais. Imagens novas: `add_reference.py --file ... --kind ... --tier ... --note ... --json`. |
| Personagens | `references.characters()`: linhas `kind: "character"` do index, `knowledge\avatars\characters\*.json` e `knowledge\avatars\avatars.json`. Filtro próprio na Library e seletor no compositor (botão ou `@`). |
| Place | `roblox_api.get_game_info` (precisa de `requests` no Python do app; sem ele, o app usa a API pública do Roblox direto). |

## Dados e pastas

- `C:\Users\YOUR_USER\ThumbAI\app\`: `settings.json`, `sessions\`, `attachments\`, `requests\`, `logs\`, `demo-outputs\`, `webview\`.
- Variáveis para testes: `THUMBAI_APPDATA`, `THUMBAI_REFERENCES`, `THUMBAI_PROJECT`, `THUMBAI_HOME`, `THUMBAI_OUTPUTS`.

## Testes

`python tests/smoke_test.py` sobe o servidor em modo demo numa pasta temporária (não escreve em References nem em Outputs) e confere 42 pontos: conversa completa com atividades, texto em partes, A/B, imagem selecionada, `.rbxl`, busca, personagens, cancelamento, erro, segurança da API e as telas do Estúdio.
