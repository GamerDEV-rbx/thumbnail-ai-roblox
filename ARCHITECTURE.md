# Thumbnail AI: arquitetura comum

Contrato entre as três partes do projeto. Quem mudar uma interface descrita aqui atualiza este arquivo na mesma tarefa.

## Objetivo

Aplicativo local (Windows, `.exe`) que gera, com um modelo que roda no próprio PC:

- **Thumbnails** de jogos Roblox em 1920x1080.
- **Ícones** de jogos Roblox em 512x512 ou 1024x1024.

O modelo é o **FLUX 3 Image Klein**, quantizado em `Q8_0` (GGUF). O estilo vem de um LoRA treinado com referências de jogos de sucesso, e as regras de CTR alto e baixo vêm de textos escritos pelo usuário.

## Barra de qualidade

É uma ferramenta pessoal para substituir a contratação de artistas. A referência é o nível dos jogos do topo do Roblox. O usuário quer CTR mínimo de 5 a 6% e mira em 15 a 17%. Nada genérico, nada com cara de protótipo, nada "porco".

Nenhum modelo garante CTR, porque o CTR também depende do jogo, do nome e do público. Por isso cada parte trabalha para maximizar o que comprovadamente sobe o CTR:

- **Referências:** só thumbnails de jogos que performam muito, com as regras do que elas fazem bem.
- **Modelo:** o prompt final aplica essas regras (sujeito grande e legível, uma ideia por imagem, contraste forte, leitura em tamanho pequeno).
- **Gerador:** facilita gerar variações para testar no Roblox, cujo teste de thumbnails mede o CTR real.

## PC alvo

| Item | Valor |
|---|---|
| GPU | RTX 4060 Laptop, 8 GB de VRAM |
| CPU | Core Ultra 7 155H |
| RAM | 32 GB |
| Disco C: | cerca de 27 GB livres (dez/2026) |
| Python | 3.11.9 |
| SO | Windows 11 |

## Dois aplicativos, um design

1. **Gerador** (`Application/`): uma conversa no estilo do Claude Code. O usuário escreve o prompt sobre o jogo, anexa imagens de referência, informa a place do Roblox (link ou ID), escolhe Ícone ou Thumbnail, o tamanho e a qualidade (Baixa, Média, Alta, Extra alta) e recebe as imagens.
2. **Estúdio de treino** (aplicativo secundário): alimenta o modelo. Tem duas telas:
   - **Referências:** soltar imagens e textos, marcar CTR alto ou baixo e navegar pela biblioteca.
   - **Treino:** montar o dataset, treinar o LoRA, acompanhar o log e escolher o LoRA ativo.

Os dois usam o mesmo sistema visual: minimalista, sem gradientes decorativos, sem estrelas ou brilhos, sem emoji e sem travessão longo (—) nos textos. As animações são discretas e rápidas. A única exceção pedida pelo usuário é o brilho animado (gradiente que corre de um lado ao outro) no texto de status, como "Working...". **A interface é em inglês** (v2, ver abaixo).

## Pastas

```
Desktop\Thumbnail\            (fica no OneDrive: só código, textos e imagens leves)
  ARCHITECTURE.md             este arquivo
  References\                 dono: agente de Referências
  Model\                      dono: agente de Modelo (treino + motor de geração)
  Application\                dono: agente de Aplicação (UI)
  Outputs\                    imagens geradas (criada pelo motor)

C:\Users\YOUR_USER\ThumbAI\       (fora do OneDrive: tudo que é pesado)
  venv\                       ambiente Python com torch CUDA
  models\                     pesos extras (text encoder, VAE, modelo base de treino)
  loras\                      LoRAs treinados
  cache\                      cache temporário
```

Arquivos de vários GB não entram na pasta do Desktop, porque o OneDrive os enviaria para a nuvem. Exceção atual: o próprio usuário colocou `Model\flux-3-image-klein-Q8_0.gguf` (6,09 GB) ali. Ninguém move esse arquivo sem pedir. O motor lê o caminho de `Model\engine\config.json`.

## Contrato 1: Referências (`References\`, lido pelo Modelo e pelo Estúdio)

```
References\
  README.md          como adicionar referências próprias
  inbox\             o usuário solta imagens aqui; um .txt com o mesmo nome vira a nota da imagem
  rules\             textos .md ou .txt com o que fazer e o que evitar
    ctr_alto.md      o que faz uma thumbnail ou ícone performar bem
    ctr_baixo.md     o que derruba o CTR
    thumbnail.md     regras específicas de 1920x1080
    icon.md          regras específicas de ícone
    avoid_ai_look.md o que faz uma imagem parecer IA (prompt e revisão)
  library\
    thumbnails\<id>.png + <id>.json
    icons\<id>.png + <id>.json
    characters\<id>.png + <id>.json   renders de personagens Roblox (kind "character")
  knowledge\         roblox_terms.md, memes.md, avatars\ (renders e avatars.json)
  ai_defects\        análise de cada imagem de Thumbnail\ClearlyAI
  research\          notas e rankings da pesquisa (Rolimons e outros sites)
  index.jsonl        uma linha por imagem (gerado pelas ferramentas)
  tools\             scripts Python (ingestão, coleta, API do Roblox)
```

Cada linha do `index.jsonl` (e cada `<id>.json`) tem estes campos:

```json
{
  "id": "u1234567890-thumb-0",
  "kind": "thumbnail | icon | character",
  "path": "library/thumbnails/u1234567890-thumb-0.png",
  "width": 768, "height": 432,
  "source": "roblox-top | roblox-low | user | studio-render",
  "game": {"name": "...", "universe_id": 0, "place_id": 0, "genre": "..."},
  "metrics": {"playing": 0, "visits": 0, "rank": 0, "collected_at": "2026-12-18"},
  "tier": "alto | medio | baixo | user",
  "caption": "descrição curta do que a imagem mostra",
  "tags": ["personagem", "texto grande", "..."],
  "notes": "nota do usuário, se houver",
  "added": "2026-12-18T00:00:00Z"
}
```

O CTR real dos jogos não é público. `tier` é uma aproximação pela popularidade, exceto quando o próprio usuário marca a imagem. Os textos de `rules\` definem o que é CTR alto e baixo.

Campos opcionais (adicionados pelo agente de Referências; quem lê deve tolerar a ausência deles):

- `source: "roblox-low"`: conjunto de contraste (jogos ativos que não decolaram), sempre com `tier: "baixo"`.
- `caption` é em inglês (vai para o modelo); `tags` são em português (filtro na tela).
- `caption_source`: `metadata` (só nome e gênero), `claude-visual-review` (descrita olhando a imagem), `user` ou `none`.
- `game.genre_l2`, `game.creator`, `game.url`.
- `metrics.favorites`, `metrics.up_votes`, `metrics.down_votes`, `metrics.like_ratio`, `metrics.sorts` (ex.: `"top-trending#12"`). Em referências do usuário sem jogo, `playing`, `visits` e `rank` são `null`.
- `exclude_from_training: true` + `exclude_reason`: a imagem fica na biblioteca, mas o `build-dataset` deve pular. Códigos: `old-game` (jogo criado antes de 2025-01-01, foco v2), `off-focus-genre` (jogo recente fora de simulador/tycoon/incremental/obby), `countdown-overlay` (ícone coberto por contador "24 HOURS"), `collage` e `aspect-ratio` (referências do usuário que não são uma thumbnail), `ai-negative`.
- `focus`: `recent-slop` | `recent-other` | `old` | `unknown` (regra em `References\tools\library.py`, `classify_focus`). `game.created` e `game.updated` (AAAA-MM-DD).
- `kind: "character"` (v2): renders de personagens Roblox (Bacon Hair menino e menina, Noob, Guest, Builderman, Robloxian 2.0) em 768x768, `source: "studio-render"`, `tier: "user"`, entram no treino. Campo extra `character`: `{slug, name, view (front | three-quarter | run | wave), rig, assets}`. Os mesmos arquivos ficam em `References\knowledge\avatars\characters\<slug>\<view>.png`, descritos em `avatars.json`, para o motor passar como imagem de referência.
- `cleanup`: o que foi feito ao limpar um print (bordas da página cortadas, recorte 16:9).
- `image_url`, `slot` (0 = primeira thumbnail do jogo), `sha256` (hash dos pixels, usado para recusar repetidas), `dhash` (imagens parecidas), `bytes`, `visual` (brilho, contraste, cores, detalhe; ver `References\tools\library.py`).

Análise de place: `References\tools\rbxl\` (`from rbxl import analyze_place`; `python -m rbxl arquivo.rbxl pasta_saida`) escreve `game_brief.json`, `place_extract.json` e `scripts\` na pasta pedida.

As funções que o Estúdio usa estão em `References\tools\`: `add_reference.py` (`list_inbox`, `add_image`, `ingest_inbox`, `update_record`, `remove_record`), `build_index.py` (`build_index`) e `roblox_api.py` (`get_game_info`, `download_file`, `download_game_images`). Todas devolvem dicionários.

Módulo compartilhado: `References\tools\roblox_api.py` busca os dados públicos de uma place ou universe (nome, descrição, gênero, ícone e thumbnails atuais). O Gerador usa esse módulo quando o usuário informa a place.

Campos que o agente de Modelo grava no índice (`thumbtrain caption-library`, via `References\tools\library.py`; quem lê deve tolerar a ausência):

- `caption_source: "qwen3vl-local"`: legenda detalhada em inglês escrita pelo Qwen3-VL-4B local; a anterior fica em `caption_previous`. Registros com legenda `user` ou `claude-visual-review` mantêm a legenda e ganham `caption_qwen`.
- `text_in_image`: o texto que aparece na imagem.
- `ai_look_suspect: "no" | "maybe" | "clear"` + `ai_look_reasons`: só sugestão. O modelo local não distingue bem imagens de IA, então nada é excluído automaticamente; a lista fica em `Model\training\reports\ai_look_suspects.json`.

## Contrato 2: Motor de geração (`Model\engine\`, chamado pelo Gerador)

Pacote Python `thumbengine`, executado com o Python de `C:\Users\YOUR_USER\ThumbAI\venv`.

Chamada por linha de comando:

```
python -m thumbengine generate --request pedido.json
```

O pedido em JSON:

```json
{
  "mode": "thumbnail | icon",
  "size": [1920, 1080],
  "quality": "low | medium | high | xhigh",
  "prompt": "texto do usuário",
  "game": {"name": "...", "description": "...", "genre": "...", "place_id": 0},
  "reference_images": ["C:/caminho/absoluto.png"],
  "lora": "nome-do-lora ou null",
  "seed": null,
  "count": 1
}
```

Tamanhos válidos: thumbnail `[1920, 1080]`; ícone `[512, 512]` ou `[1024, 1024]`. O motor gera na resolução nativa que o modelo e a VRAM aguentam e depois ajusta para o tamanho exato, sem esticar a imagem.

A saída é uma linha JSON por evento, no stdout:

```json
{"type": "status", "message": "Carregando modelo"}
{"type": "progress", "step": 3, "total": 8, "preview": "C:/.../preview.jpg ou null"}
{"type": "done", "images": ["C:/.../Outputs/....png"], "seed": 123, "prompt_used": "prompt final"}
{"type": "error", "message": "texto legível para o usuário"}
```

Os níveis de qualidade (passos, resolução nativa, upscale) ficam em `Model\engine\quality.json`. O Gerador só mostra os quatro nomes.

Detalhes do motor (agente de Modelo, 19/12/2026):

- Rodar com o Python do venv e a pasta `Model\engine` como diretório de trabalho (ou com ela no `PYTHONPATH`). O stdout traz só eventos JSON, em ASCII; logs vão para o stderr. Código de saída 0 depois de `done`, 1 depois de `error`.
- Outros comandos: `generate --request pedido.json --dry-run` (valida e mostra o prompt sem carregar o modelo; o `done` traz `"dry_run": true` e um `plan`), `doctor [--text]` (o que falta) e `serve` (um pedido JSON por linha no stdin, modelo carregado entre pedidos; um campo `id` no pedido volta em cada evento).
- `done` também traz `prompts` (um por imagem) e `seconds`. Com `count` maior que 1, as imagens usam `seed`, `seed+1`, ... e variações de composição diferentes.
- Campos opcionais do pedido (v2, usados pelo cérebro; o motor tolera a ausência):
  - `"edit_image": "C:/.../imagem.png"`: edita essa imagem em vez de criar outra (o prompt diz o que mudar).
  - `"reference_roles": ["content" | "avatar" | "place" | "style"]`: papel de cada item de `reference_images`, na mesma ordem. `style` usa só luz, cor e acabamento, sem copiar personagens, texto ou logo.
  - `"caption": "..."`: legenda final já escrita; o motor não monta outra.
  - `"things_to_show": ["...", "...", "..."]`: as coisas que se faz no jogo e que devem aparecer.
  - `"subject": "..."`: o sujeito principal, e `"variant_index": 0`: a variação de composição.
- Personagens: os principais são o Bacon Hair (menino) e a Bacon Girl (decisão do usuário), com o texto exato e a imagem `style_ref` de `References\knowledge\avatars\avatars.json` como referência `avatar`. Os outros (Noob, Guest...) só entram quando o prompt cita. Um jogador genérico vira o Bacon Hair. Configuração em `Model\engine\prompt_template.json`, seção `characters`.
- Pesos (19/12/2026), todos em `Model\` e lidos direto para a memória, sem cópias convertidas no disco: `flux-3-image-klein-Q8_0.gguf` (imagem), `Qwen3VL-4B-Instruct-F16.gguf` (codificador de texto, só a parte de texto), `diffusion_pytorch_model.safetensors` + `config.json` (VAE), `flux-3-image-klein-base-BF16.gguf` (treino). Caminhos em `Model\engine\config.json`.
- Limite de disco: `disk_cap_gb` em `Model\engine\config.json` (padrão 2 GB) para `Outputs\` mais o cache do cérebro. Ao passar do limite, o motor apaga do mais antigo para o mais novo: cache e prévias, depois imagens MOCK, depois imagens finais de `Outputs\` (PNG e .json juntos). Pastas em `disk_cap_protect` (hoje `Outputs\first_real` e `Outputs\round2`) e imagens salvas fora de `Outputs\` nunca são apagadas. O Gerador deve tratar `Outputs\` como área temporária e oferecer "Salvar como".

## Contrato 3: Treino (`Model\training\`, chamado pelo Estúdio)

```
python -m thumbtrain build-dataset --kinds thumbnail,icon,character --tiers alto,user
python -m thumbtrain train --profile local-8gb | cloud
python -m thumbtrain import-lora --file lora.safetensors --name nome --trigger rbxthumb
```

Rodar na pasta `Model\training`. `train` aceita `--dataset`, `--name`, `--steps` e `--dry-run`. O perfil `cloud` não treina no PC: monta um pacote (`C:\Users\YOUR_USER\ThumbAI\cloud\<nome>.zip`) para RunPod ou Colab, e o `done` traz `bundle`, `zip` e `instructions`. Renders de personagens (`kind: "character"`) entram no dataset em qualquer tier. Cada LoRA ganha um `<nome>.json` ao lado com o gatilho (`trigger`), que o motor coloca no começo do prompt.

O treino usa o mesmo formato de eventos JSON do motor (`status`, `progress`, `done`, `error`). O resultado é salvo em `C:\Users\YOUR_USER\ThumbAI\loras\<nome>.safetensors`.

## Regras para todos

- Arquivos de modelo com mais de 50 MB só são baixados depois que o usuário aprovar, com nome, origem e tamanho.
- Cada parte tem um `README.md` que descreve como ela funciona de verdade.
- Os textos da interface ficam em **inglês**, reunidos em um único arquivo de textos. A IA entende várias línguas (principalmente português e inglês) e responde na língua do usuário. Os README e docs continuam em português.

## v2 (18/12/2026): pedidos novos do usuário

Esta seção vale sobre qualquer trecho anterior que a contradiga.

### Foco das thumbnails

- **Jogos "slop" bons e recentes:** simuladores, tycoons, incrementais e jogos no estilo dos simuladores e tycoons recentes mais populares. Ficam de fora os jogos antigos e clássicos (Adopt Me, Brookhaven, Jailbreak, Bloxburg, Arsenal e parecidos). O corte por data de criação ou de lançamento fica documentado em `References\README.md`.
- **Só Roblox:** tudo sai no estilo Roblox. Mesmo um pedido do dia a dia ("um cara tomando café") vira uma cena com avatares e mundo Roblox.
- **Checklist mínimo de uma boa thumbnail** (do usuário, vale para o prompt final e para a revisão automática):
  1. Bom prompt, com descrição clara.
  2. Renders de personagens Roblox como referência (Bacon Hair, Noob e outros avatares famosos).
  3. **No mínimo 3 coisas que se faz no jogo** aparecem na thumbnail.
  4. Boas referências de **outros jogos parecidos** com o do usuário.

### Novas pastas de referência do usuário

- `OutsideImages\` (112 PNG): referências escolhidas pelo usuário. Entram na biblioteca com `source: "user"`, `tier: "user"`, e entram no treino.
- `ClearlyAI\` (11 PNG): imagens que claramente parecem feitas por IA. Nunca entram no treino como exemplo positivo. Cada uma é analisada (o que tem na imagem, o que deu errado, por que parece IA) e as conclusões viram `References\rules\avoid_ai_look.md` e `References\ai_defects\<arquivo>.md`. O prompt final e a revisão automática usam essas regras para evitar o visual de IA.

### Conhecimento de Roblox

`References\knowledge\` guarda o que a IA precisa reconhecer:

- `roblox_terms.md`: métricas e termos do algoritmo, como CTR, play-through rate, average playtime, D1/D7/D30 retention, session length, QPTR, CCU, sorts e thumbnail personalization.
- `memes.md`: memes e termos famosos de Roblox e da internet (Bacon Hair, Noob, OOF, "skibidi", etc.).
- `avatars\`: renders de personagens Roblox famosos para usar como referência.

### Análise da place (.rbxl)

O usuário pode enviar o `.rbxl` do Studio. `References\tools\rbxl\` lê o arquivo sem abrir o Studio e extrai a árvore de instâncias, os nomes de modelos e peças, os scripts (para entender o loop do jogo), os textos da UI e as cores. Quando possível, também busca imagens públicas de modelos e meshes pela API de thumbnails do Roblox. O resultado é um `game_brief.json`: nome, gênero, loop principal, as mecânicas que mais aparecem e os modelos e personagens principais. O cérebro (abaixo) usa esse arquivo para escolher as "3 coisas do jogo".

### Cérebro da IA (`Model\brain\`, pacote `thumbbrain`)

O app é mais que um gerador de imagem: é um assistente de thumbnails de Roblox. O cérebro:

- Conversa em várias línguas e entende memes e termos de Roblox.
- Pesquisa na internet quando precisa.
- Lê as referências e a place, e planeja a thumbnail.
- Chama o motor de imagem e revisa o resultado contra as regras de CTR e de "visual de IA".

Ele também guarda o **contexto da conversa** com cada imagem identificada. Assim, "muda a segunda imagem" ou clicar numa imagem faz a próxima geração editar aquela imagem, e não criar uma nova.

O modelo de linguagem padrão é **local**: um modelo de visão e linguagem pequeno, carregado em sequência com o FLUX, porque os dois não cabem juntos em 8 GB. O provedor fica plugável, com um modo opcional e desligado por padrão que usa a API do Claude com a chave do usuário.

Chamada por linha de comando:

```
python -m thumbbrain chat --request turno.json
```

A saída segue o mesmo formato de eventos JSON, com estes tipos novos:

- `{"type": "activity", "kind": "reading_references | searching_web | analyzing_place | planning | generating | reviewing", "message": "...", "images": ["caminhos opcionais de miniaturas"]}`
- `{"type": "message_delta", "text": "markdown"}` para o texto que chega aos poucos.
- `{"type": "generation", "event": {evento do motor}}` para repassar os eventos do motor.
- `{"type": "done", "message": "markdown completo", "images": [{"id": "img-...", "path": "...", "label": "A", "change": "o que mudou", "prompt_used": "...", "seed": 1, "mode": "thumbnail", "review": {...}, "mock": false}], "intent": "generate | edit | ab_test | question", "language": "pt", "provider": "local", "plan": {...}, "references": [{"path": "...", "role": "avatar"}]}`
- `{"type": "error", "message": "..."}`

O LLM local do cérebro hoje é só texto (o GGUF do usuário não tem a parte de visão): a revisão das imagens usa só as medidas objetivas. Rodar na pasta `Model\brain`. `--mock` (ou `"mock": true` no turno) roda sem nenhum modelo: planejamento por regras e imagens marcadas "MOCK", para ligar a interface antes dos pesos. `doctor [--text]` mostra os provedores disponíveis.

O turno em JSON (o Gerador guarda as imagens com o `id` que veio no `done` e devolve no `history`):

```json
{
  "id": "turn-1",
  "conversation_id": "c-1",
  "message": "texto do usuário",
  "history": [
    {"role": "user", "text": "...", "attachments": []},
    {"role": "assistant", "text": "...", "images": [{"id": "img-...", "path": "C:/...png", "seed": 1, "mode": "thumbnail", "label": "A", "prompt_used": "..."}]}
  ],
  "attachments": [{"kind": "image | rbxl", "path": "C:/..."}],
  "selected_image": "img-... ou null",
  "effort": "low | medium | high | xhigh",
  "mode": "thumbnail | icon",
  "size": [1920, 1080],
  "place": "link ou ID da place, ou null",
  "ab_test": false,
  "ab_count": 3,
  "lora": null,
  "provider": null,
  "allow_web": true,
  "generate": true,
  "mock": false,
  "language": null
}
```

`selected_image` ou frases como "muda a segunda imagem" fazem a geração editar aquela imagem. `effort` muda a qualidade da imagem e o quanto o cérebro planeja e revisa (`Model\brain\config.json`). `provider` troca o provedor só neste turno (`local`, `openai_compat`, `claude`, `mock`).

### Turno enviado pelo app (agente de Aplicação, 19/12/2026)

O app grava `ThumbAI\app\requests\<turno>.json` no formato de `thumbbrain.protocol.parse_turn` (`message`, `history`, `attachments`, `selected_image`, `effort`, `mode`, `size`, `ab_test`, `ab_count`, `lora`, `allow_web`, `place` como texto, `id`, `conversation_id`) e acrescenta campos que o cérebro pode ignorar: `version`, `count`, `seed`, `mock`, `place_info` (dados públicos da place), `context_image`, `settings`, `paths`. Anexos de personagem levam `role: "character"`, `character` (nome) e `prompt`. O app passa `--mock` quando faltam os pesos do motor listados em `Model\engine\config.json` (`text_encoder_dir`, `vae_dir`).

O app lê do stdout: `activity`, `message_delta`, `generation` (evento do motor em `event`), `done` (`images` como caminhos ou objetos `{id, path, label, change, seed, prompt_used}`) e `error`. Se o cérebro devolver mais imagens do que o pedido, o app mostra todas.

Personagens para o seletor do app e o filtro do Estúdio: linhas `kind: "character"` do `index.jsonl`, `References\knowledge\avatars\characters\*.json` (ou `characters.json`) e `References\knowledge\avatars\avatars.json`, com `name`, `file` ou `path`, `prompt` e `role`.

### Teste A/B

O usuário pede um teste A/B e a IA gera 2 a 4 thumbnails quase iguais, com mesma composição e mesma seed, mudando só 1 ou 2 detalhes. Cada variação diz o que mudou, para o usuário subir no teste de thumbnails do Roblox.

### Recursos do app (agente de Aplicação)

- Barra lateral com conversas salvas.
- Seleção de imagem como contexto para editar.
- Brilho animado no texto de status ("Working...", "Reading references...") mostrando o que a IA está fazendo, com miniaturas das referências que ela lê.
- Markdown no texto (listas com `-` etc.).
- Animação ao trocar o effort level (low, medium, high, extra high).
- Baixar ou "Salvar como" as imagens finais onde o usuário quiser.
- Notificação do Windows ao terminar.
- Hover em tudo.
- Variações de fonte como no Claude Code: sans para a UI, serif para as respostas e mono para status e código.
- Upload de `.rbxl` e de imagens no prompt.

### Personagens principais e limite de disco (19/12/2026, decisão do usuário)

- **Bacon Hair** (menino) e **Bacon Girl** são os personagens principais, marcados com `main_characters` em `References\knowledge\avatars\avatars.json`. Os outros personagens só entram quando o pedido cita o nome deles.
- O estilo de cada um vem das fotos do próprio usuário, em `characters\bacon-hair-boy\style_ref.png` e `characters\bacon-hair-girl\style_ref.png`:
  - Bacon Hair: render 3D limpo, corpo R15 arredondado e mãos em C.
  - Bacon Girl: animação cinematográfica do Roblox, com expressão forte.
- O motor usa `style_ref` como referência principal desses dois.
- Imagens geradas, previews e cache ficam abaixo de um teto configurável (padrão de 2 GB), com limpeza automática dos itens mais antigos. Imagens de teste são apagadas depois de cada teste.
