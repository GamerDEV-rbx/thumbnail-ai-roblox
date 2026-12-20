# Thumbnail AI: desenho do aplicativo (v2)

Este documento é o "desenho no papel" dos dois aplicativos (Gerador e Estúdio de treino). Ele descreve o que existe, por que existe e como se comporta. As regras visuais estão em `visual_guidelines.md`; o protótipo clicável está em `prototype/index.html`; as capturas da versão real estão em `screenshots/`.

**v2 (18/12/2026):** a interface passou para **inglês**; o Gerador conversa com o **cérebro** (`thumbbrain`) em vez de chamar o motor direto; entraram atividades com brilho animado, markdown, contexto de imagem, effort level, teste A/B, upload de `.rbxl`, busca e renomear conversas, "Save as", notificação do Windows e três famílias de fonte. Os documentos continuam em português.

## 1. Decisão de stack

| Camada | Escolha | Por quê |
|---|---|---|
| Janela | **pywebview 6** (WebView2 / Edge Chromium, já presente no Windows 11) | Janela nativa leve, sem empacotar um navegador inteiro. Diálogos nativos de "Salvar como" e "Escolher pasta". |
| Interface | **HTML + CSS + JavaScript puro** | Animações finas (FLIP, blur progressivo, brilho do status) são naturais em CSS. Sem framework, sem build de front-end. |
| Backend | **Python 3.11** (biblioteca padrão + Pillow) | Mesma linguagem do motor, do cérebro e do treino. Lê eventos JSON por linha sem ponte extra. |
| UI e backend | **Servidor HTTP local** em `127.0.0.1` (porta aleatória), `POST /api/<método>` e eventos ao vivo por **SSE** | A mesma interface roda na janela e em qualquer navegador (testes e protótipo). Token por execução, checagem de Host, arquivos só de pastas permitidas. |
| IA | **Processos separados** com o Python de `C:\Users\YOUR_USER\ThumbAI\venv`: `-m thumbbrain chat` (Gerador), `-m thumbtrain` (Estúdio) | O app não carrega torch nem CUDA. Se a IA travar ou faltar VRAM, a janela continua viva e o erro aparece legível. |
| Modo demo | **Cérebro e treino falsos** com os mesmos eventos (`thumbapp.mock_brain`, `thumbapp.mock_train`) | O app funciona antes da IA existir e testa o próprio caminho de subprocesso. Imagens de demo vão para `ThumbAI\app\demo-outputs`, nunca para `Outputs\`. |
| Modo "engine" | Sem cérebro mas com motor: o app chama `thumbengine` direto (contrato 2) | Gera imagens mesmo antes do cérebro ficar pronto, sem conversa. |
| Fontes | **Segoe UI Variable** (interface), **Sitka Text** (respostas), **Cascadia Mono** (status e código) | As três já vêm com o Windows 11: nada é baixado nem redistribuído. |
| Notificação | Toast do Windows pela API WinRT via PowerShell | Sem pacote extra. Só aparece quando a janela não está em foco. |
| Empacotamento | **PyInstaller onedir**, dois executáveis na mesma pasta: `ThumbnailAI.exe` e `ThumbnailAI-Studio.exe` | Onedir abre rápido. Saída em `C:\Users\YOUR_USER\ThumbAI\dist`, fora do OneDrive. |

Estado do app (configurações, conversas, anexos, logs, pedidos) fica em `C:\Users\YOUR_USER\ThumbAI\app\`.

## 2. Mapa dos aplicativos

```
Thumbnail AI
  Generator (janela principal)
    Barra lateral: marca, New chat, Search chats, histórico (renomear, apagar), status da IA, Training Studio, Settings
    Conversa: turnos = pedido do usuário + blocos do assistente (atividades e texto) + imagens
    Compositor: texto (markdown, listas), anexos (imagens e .rbxl), place, Thumbnail/Icon, tamanho,
                effort, quantidade, A/B, imagem em edição
    Visualizador: imagem cheia, leitura pequena, editar, salvar, copiar
    Settings: modo da IA, checagens, pesquisa na web, notificação, LoRA ativo, pastas
  Training Studio (segunda janela, mesmo backend)
    References: Library (paginada) | Add | Rules
    Training: 1 Dataset, 2 Train, 3 Active LoRA
```

Rodar o Estúdio com o Gerador aberto só abre a segunda janela no mesmo processo: os dois dividem a fila única de GPU.

## 3. Gerador

### 3.1 Layout (1280 x 820, mínimo 960 x 640)

```
+-----------------+----------------------------------------------------------+
| [marca] Thumbnail AI    | Pet hatchery A/B test                   [place] Pet Hatchery |
| + New chat  Ctrl N      |                                                          |
| [ Search chats  Ctrl K] |  > Pet hatchery tycoon thumbnail, A/B test the background |
| Today                   |      * Bacon Hair hatching a giant egg                   |
|   Pet hatchery A/B  [/][x]|    [ref] [Pet Hatchery.rbxl]  thumbnail 1920x1080 high A/B 2 |
|   Drift ring icon       |                                                          |
|                         |  [.] Reading 6 references  [t][t][t][t]          4s Stop |  <- brilho
|                         |    (box)  Analyzing place Pet Hatchery.rbxl               |  <- feitas (mono)
|                         |    Here's the plan ... (serif, markdown)                 |
|                         |    (img)  Generating 2 images                            |
|                         |    [A Original        ] [B Warmer background]           |
| ( ) Demo mode           |  +----------------------------------------------------+  |
| Training Studio         |  | [Editing: Variant A] [ref] [Egg.rbxl]              |  |
| Settings                |  | What should change in this image?                  |  |
|                         |  | [clip] [Place] | Thumbnail|Icon 1920x1080 | ▂▄▆█ High  2 variants  A/B   [^] |
|                         |  +----------------------------------------------------+  |
|                         |        (Demo mode)  Active style (LoRA): top-style-v1     |
+-----------------+----------------------------------------------------------+
```

### 3.2 Turno do assistente (estilo Claude Code)

Um turno é uma lista ordenada de **blocos**, na ordem em que o cérebro emite:

| Bloco | Ao vivo | Depois |
|---|---|---|
| **Atividade** (`reading_references`, `searching_web`, `analyzing_place`, `planning`, `generating`, `reviewing`) | Uma linha com o texto exato do que a IA faz ("Reading 6 references", "Searching the web: trending simulator thumbnails"), com **brilho animado** (gradiente que corre da esquerda para a direita), miniaturas de 34 px das referências que ela lê entrando uma a uma, cronômetro e "Stop". | Vira uma linha discreta em mono com ícone do tipo (livro, globo, caixa, rota, imagem, olho) e miniaturas de 22 px. |
| **Texto** (`message_delta`) | Chega aos poucos e é renderizado como markdown em **serif** (Sitka), como as respostas do Claude. | Fica como está. |
| **Geração** (eventos `generation`) | Logo abaixo da atividade "Generating": linha mono com o passo ("step 9 of 20"), barra de 2 px e os quadros (16:9 ou 1:1). A prévia começa borrada e fica nítida. No A/B, cada quadro já mostra a letra. | Os quadros trocam para as imagens finais com crossfade escalonado. No A/B, cada imagem ganha o rótulo "A Original", "B Warmer background". |

Abaixo: "Done in 12s", seed (clique copia), "Prompt used" recolhível e as ações do turno: **More variations**, **Same seed**, **Save all** (escolhe a pasta), **Open folder**.

Ações por imagem (hover): **View**, **Edit this**, **Save as**, **Copy**, **Show in folder**.

### 3.3 Contexto de imagem ("edit this one")

- **Clique** numa imagem: ela ganha anel de destaque e o selo "Editing"; um chip "Editing / Variant A: Original" aparece no topo do compositor e o placeholder vira "What should change in this image?".
- Clique de novo, o "x" do chip ou Esc (com o campo vazio) tiram a seleção.
- O turno envia `selected_image` (id da imagem). O pedido do usuário mostra uma miniatura "Editing: ..." para o histórico ficar claro.
- **Duplo clique** ou "View" abre o visualizador.

### 3.4 Compositor

| Elemento | Comportamento |
|---|---|
| Campo | Enter envia, Shift+Enter quebra linha. Numa linha "- item" (ou "1. item"), Shift+Enter continua a lista; num item vazio, encerra. Qualquer língua: o cérebro responde na língua do usuário. |
| Anexos | Botão de clipe, Ctrl+U, arrastar para a janela ou colar. Imagens viram miniaturas de 52 px; `.rbxl`/`.rbxlx` viram um chip "Studio place · 293 KB". Barra de progresso de 2 px durante o upload (arquivos grandes vão em blocos para o disco). |
| **Personagens** | Botão "Characters" ou digitar `@` no campo: grade pesquisável com os renders de `References\knowledge\avatars` (Bacon Hair, Noob, Robloxian 2.0...). Setas e Enter escolhem; o personagem vira um anexo com borda azulada e vai ao cérebro como `{"kind": "image", "role": "character", "character": "...", "prompt": "..."}`. |
| Place | "Place" abre um campo para link ou ID; colar um link `roblox.com/games/...` também funciona. Chip com ícone e nome do jogo (dados públicos via `References\tools\roblox_api.py`, ou direto da API pública do Roblox). |
| Thumbnail / Icon | Segmentado com indicador deslizante (Ctrl+1 / Ctrl+2). Ícone: 512 ou 1024; thumbnail: 1920x1080 fixo. |
| **Effort** | Quatro barras de altura crescente + rótulo. Ao trocar (menu ou Ctrl+E), as barras enchem em sequência (45 ms entre elas, com um pulso) e o rótulo sai por cima enquanto o novo entra por baixo. Menu com descrição de cada nível. |
| Quantidade | 1, 2 ou 4 imagens; no A/B, 2, 3 ou 4 variações. |
| **A/B** | Alternável (Ctrl+Shift+A). Ligado: fundo argila suave, toast explicando, quantidade mínima 2. |
| Enviar | Seta; com o campo vazio e algo rodando vira "Stop" (Esc). |
| Linha abaixo | Pílula "Demo mode" (quando for o caso) e "Active style (LoRA): ...", que abre o menu de LoRA. |

### 3.5 Barra lateral

- **Search chats** (Ctrl+K): busca no título e no conteúdo das conversas; o trecho do título que bate fica marcado.
- Itens agrupados em Today, Yesterday, Previous 7 days, Older. Ponto pulsante quando algo está rodando.
- Hover mostra **renomear** (lápis) e **apagar** (lixeira). Duplo clique também renomeia. Apagar tem "Undo" no toast por 5 s; a conversa vai para a lixeira do app e as imagens continuam em disco.

### 3.6 Estados globais

| Estado | Tratamento |
|---|---|
| Vazio | "What's the game?", texto de apoio, compositor centralizado (desliza para baixo no primeiro envio), três pontos de partida de jogos "slop" recentes (pet hatchery, drift ring, simulator) e a regra: "At least 3 things you do in the game. One clear subject. Strong contrast. Readable small." |
| Cérebro pronto, pesos da imagem ausentes | Pílula "Local AI (mock images)" e faixa explicando: o app roda o `thumbbrain` real com `--mock`, que devolve imagens marcadas MOCK até os pesos (codificador de texto e VAE) serem baixados. |
| IA não instalada | Pílula "Demo mode" e faixa explicando; "See what's missing" abre os Settings com as checagens (Python, thumbbrain, thumbengine, arquivo do modelo). |
| Só o motor | O app gera direto com `thumbengine` (sem conversa). |
| Na fila | "Queued. Starts when the current one finishes." com "Cancel". |
| Erro | Ícone de alerta, mensagem legível (falta de VRAM traduzida), "Try again" e "Technical details". |
| Interrompido | "Stopped." e "Run again". |
| Janela sem foco | Ao terminar, toast do Windows: "Your thumbnails are ready", com a primeira imagem. |

### 3.7 Pedido do turno (o que o app grava e envia ao cérebro)

`ThumbAI\app\requests\<turno>.json`, no formato lido por `Model\brain\thumbbrain\protocol.py` (`parse_turn`), mais campos extras que o cérebro ignora:

```json
{
  "id": "turno", "conversation_id": "conversa",
  "message": "texto do usuário (qualquer língua, markdown)",
  "history": [
    {"role": "user", "text": "...", "images": [], "attachments": [{"kind": "image", "path": "C:/..."}]},
    {"role": "assistant", "text": "...", "images": [{"id": "abc-0", "path": "C:/...png", "label": "A", "change": "Original", "seed": 1, "prompt_used": "...", "mode": "thumbnail"}]}
  ],
  "attachments": [{"kind": "image | rbxl", "path": "C:/...", "name": "...", "id": "..."}],
  "selected_image": "abc-0",
  "effort": "low | medium | high | xhigh", "mode": "thumbnail | icon", "size": [1920, 1080],
  "count": 2, "seed": null, "ab_test": true, "ab_count": 2,
  "lora": "nome ou null", "allow_web": true, "place": "123456 (texto: ID ou link)",
  "version": 2, "place_info": {"name": "...", "genre": "...", "icon_url": "..."},
  "context_image": {"id": "abc-0", "path": "C:/...png"}, "settings": {}, "paths": {"outputs": "...", "references": "..."}
}
```

Eventos lidos do stdout: `activity`, `message_delta`, `generation` (com o evento do motor em `event`), `done` (`images` como caminhos ou objetos `{id, path, label, change, seed, prompt_used}`) e `error`. Se o cérebro terminar sem `done` mas o motor tiver entregue imagens, o app usa essas imagens. Uma geração por vez; o treino local usa a mesma fila.

## 4. Estúdio de treino

- **References / Library:** filtros Kind (All, Thumbnails, Icons, Characters; personagens são só leitura) e Tier (High, Mid, Low, Yours), busca ("/"), grade paginada de 96 em 96 ("Show 96 more"), esqueletos e fade nas miniaturas (cache JPEG gerado pelo app). Painel de detalhes: imagem, jogo, métricas, origem (Top of Roblox, Contrast set, Added by you), aviso de "Excluded from training", tier editável e nota com salvamento automático (grava no `<id>.json` e no `index.jsonl`).
- **References / Add:** soltar imagens; tipo detectado pela proporção; tier (High, Low, Yours) e nota. Ao adicionar, a imagem e a nota `.txt` vão para `References\inbox\` e o app roda `References\tools\add_reference.py --file <img> --kind <k> --tier <t> --note <n> --json` para cada imagem.
- **References / Rules:** arquivos de `References\rules` com nomes amigáveis (inclui `avoid_ai_look.md`), editor mono, Ctrl+S, ponto de "não salvo".
- **Training:** 1 Dataset (kinds e tiers, contagem sem as imagens excluídas), 2 Train (Local 8 GB ou Cloud, progresso, tempo restante, log ao vivo com "Follow"), 3 Active LoRA.

## 5. Componentes

| Componente | Notas |
|---|---|
| Botão | primário, secundário, fantasma, ícone. Hover 120 ms, pressão escala 0,98, foco com anel de 2 px. |
| Segmentado | indicador desliza (200 ms). |
| Menu / popover | escala 0,97 para 1 com fade; setas e Esc. |
| Linha de atividade | ao vivo: brilho + miniaturas + cronômetro + Stop; feita: mono com ícone do tipo. |
| Texto do assistente | markdown seguro (tudo escapado antes): parágrafos, listas, negrito, itálico, código, citações, títulos, links que abrem no navegador do sistema. |
| Controle de effort | barras + rótulo com troca vertical. |
| Chip | imagem, arquivo `.rbxl` (com progresso), place, imagem em edição (argila suave). |
| Quadro de imagem | proporção fixa, prévia borrada, rótulo A/B, anel de seleção, barra de ações no hover. |
| Interruptor | botão deslizante para Settings. |
| Toast | embaixo no centro, com ação opcional ("Undo", "Show"). |

## 6. Tokens (resumo; detalhes em `visual_guidelines.md`)

| Grupo | Valores |
|---|---|
| Superfícies | `#1A1917`, `#201F1C`, `#272522`, `#302E2A` |
| Texto | `#ECEAE4`, `#B5B2A9`, `#8A867D`, `#605D56` |
| Destaque | `#D97757` (argila); brilho do status de `#C46A4D` a `#F6D2C2` |
| Fontes | sans Segoe UI Variable; serif Sitka Text; mono Cascadia Mono |
| Movimento | 120 / 200 / 320 / 600 ms; saída `cubic-bezier(.2,.8,.2,1)`, ênfase `cubic-bezier(.16,1,.3,1)`; brilho em 1,9 s por volta |

## 7. Textos

Todos em `Application\ui\strings.en.json` (inglês), lidos pela interface e pelo backend. Frases curtas, verbo no começo dos botões, sem travessão longo, sem emoji, sem exclamação em erros.

## 8. Atalhos

| Atalho | Ação |
|---|---|
| Enter / Shift+Enter | Enviar / nova linha (continua listas) |
| Esc | Parar; fechar visualizador, menu ou painel; tirar a imagem em edição |
| Ctrl+N / Ctrl+K / Ctrl+B | Nova conversa / buscar conversas / barra lateral |
| Ctrl+U / Ctrl+L | Anexar / focar o campo |
| Ctrl+1 / Ctrl+2 | Thumbnail / Icon |
| Ctrl+E | Trocar o effort |
| Ctrl+Shift+A | Ligar ou desligar o A/B |
| Ctrl+Shift+V | Mais variações do último resultado |
| Ctrl+, / Ctrl+/ | Settings / lista de atalhos |
| / e Ctrl+S | Buscar na Library / salvar regra (Estúdio) |

## 9. Empacotamento

- `Application\packaging\ThumbnailAI.spec`: duas `Analysis` (`app.py`, `studio.py`), dois `EXE`, um `COLLECT` onedir; a pasta `ui\` entra como dados.
- `Application\packaging\build.ps1`: usa `C:\Users\YOUR_USER\ThumbAI\appvenv`, gera o `.ico`, roda o PyInstaller com saída em `C:\Users\YOUR_USER\ThumbAI\dist\ThumbnailAI` e grava `app_paths.json` com a raiz do projeto ao lado do `.exe`.
- `Application\packaging\register_notifications.ps1` (opcional, o usuário roda): registra o AppUserModelID `ThumbnailAI` em `HKCU` para o toast sair com o nome do app em vez de "Windows PowerShell".
- O `.exe` não inclui a IA: chama o venv de `C:\Users\YOUR_USER\ThumbAI\venv`. Sem ele, abre em modo demo.
