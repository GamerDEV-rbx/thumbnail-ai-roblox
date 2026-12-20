# Referências

Esta pasta alimenta o modelo com:

1. **Imagens de referência** (`library\`): thumbnails e ícones de jogos que performam muito, as suas próprias referências e renders de personagens Roblox.
2. **Regras escritas** (`rules\`): o que faz uma thumbnail ou um ícone ter CTR alto ou baixo, e o que faz uma imagem parecer IA. O agente de Modelo lê esses textos para montar os prompts e revisar o resultado.
3. **Conhecimento de Roblox** (`knowledge\`): termos de métricas e do algoritmo, memes e os personagens famosos.
4. **Análise de place** (`tools\rbxl\`): lê o seu `.rbxl` e extrai o material para a IA saber o que acontece no jogo.

O contrato completo (pastas e campos) está em `..\ARCHITECTURE.md`, contrato 1.

> **Uso privado.** As imagens coletadas dos jogos do Roblox pertencem aos seus criadores. Elas estão aqui só para estudo e treino local, no seu PC. Não publique, não revenda e não use essas imagens (nem recortes delas) nas suas thumbnails. O objetivo é o modelo aprender o *padrão* de qualidade, não copiar a arte de ninguém.

## Foco (v2)

O alvo são **jogos "slop" bons e recentes**: simuladores, tycoons, incrementais e obbies no estilo dos simuladores e tycoons recentes mais populares. Jogos antigos e clássicos (Adopt Me, Brookhaven, Jailbreak e parecidos) ficam na biblioteca, mas **fora do treino**.

| Regra | Valor (em `tools\library.py`) |
|---|---|
| Jogo recente | criado em **2025-01-01 ou depois** (`FOCUS_CUTOFF`) |
| Gênero do foco | `Simulation` ou `Obby & Platformer`, ou subgênero Tycoon / Incremental Simulator / Idle / Clicker / Tower Obby / Runner, ou nome com padrão de slop ("Steal a", "Grow a", "+1", "Egg", "Factory", "Simulator"...) |
| Fora do treino | criado antes do corte: `exclude_reason: "old-game"`; recente de outro gênero: `"off-focus-genre"` |
| Para mudar | edite as constantes e rode `python retier.py` (nenhum arquivo é apagado) |

## Checklist mínimo de uma boa thumbnail (do usuário)

1. Prompt com descrição clara.
2. Renders de personagens Roblox (Bacon Hair, Noob...) como referência: `knowledge\avatars\characters\`.
3. **No mínimo 3 coisas que se faz no jogo** na thumbnail (vêm do pedido e da análise da place).
4. Referências de outros jogos parecidos com o seu (a biblioteca filtrada por gênero e foco).

Detalhes em `rules\ctr_alto.md`, seção 0.

## Como adicionar as suas próprias imagens

1. Solte as imagens em `inbox\` (PNG, JPG, WEBP ou BMP).
   - Quadrada (1:1) vira **ícone**; 16:9 vira **thumbnail**. Outras proporções pedem `--kind`.
   - Para uma nota, crie um `.txt` com o **mesmo nome**: `minha_thumb.png` + `minha_thumb.txt` (ex.: `CTR 8,2% no teste de dezembro`).
2. Rode, dentro de `References\tools\`:

   ```
   python add_reference.py --tier alto --tags "anime,boss"
   ```

   - `--tier alto` = performou bem; `--tier baixo` = performou mal (o modelo aprende o que evitar); sem `--tier` fica `user`.
   - `--clean` limpa prints de tela: tira a borda da página do Roblox, os cantos arredondados e corta em 16:9 exato.
   - `--game https://www.roblox.com/games/123/Nome` anexa os dados públicos do jogo.
   - `--caption "..."` escreve a descrição para o modelo (de preferência em inglês).
   - `--folder C:\pasta` importa uma pasta inteira **copiando** (os originais ficam onde estão).
   - `--list` mostra a inbox; `--dry-run` simula.
3. A imagem vai para `library\icons\` ou `library\thumbnails\` com um `.json` ao lado; o original da inbox vai para `inbox\_importados\`. Repetidas (mesmos pixels) são recusadas; parecidas recebem aviso.

Para mudar depois: `python add_reference.py --set <id> --tier alto --tags "x,y"`. Para tirar: `python add_reference.py --remove <id>` (vai para `library\_lixeira\`, nada é apagado).

## Como escrever as suas regras

Os arquivos de `rules\` são texto simples. Escreva cada regra numa linha própria, de forma **verificável** ("o personagem ocupa pelo menos 40% da altura"). Nos arquivos atuais, cada regra tem uma linha `Prompt:` (ou `Negativo:`) em inglês com o trecho que vai para o gerador. Se uma regra sua contradizer uma coletada, a sua vence: escreva `(regra do usuário)` no fim.

| Arquivo | Conteúdo |
|---|---|
| `ctr_alto.md` | o que faz performar (checklist do usuário, conceito, composição, cor, gramática por gênero, texto) |
| `ctr_baixo.md` | o que derruba o CTR (com o bloco de prompt negativo) |
| `thumbnail.md` | medidas de 1920x1080, enquadramentos, checklist |
| `icon.md` | medidas e fórmulas de ícone |
| `avoid_ai_look.md` | o que faz parecer IA (mãos, rosto, proporção, coerência, texto), para o prompt e para a revisão |

## O que foi coletado (18/12/2026)

- **900 jogos do topo** (por jogadores simultâneos, lista do Rolimons confirmada pela API do Roblox) e **100 jogos de contraste** (ativos, mas com 15 a 150 jogadores).
- Imagens: **1.451 thumbnails** (768x432, o maior tamanho da API), **1.000 ícones** (512x512), **18 renders de personagens** (768x768).
- **112 referências do usuário** (`Thumbnail\OutsideImages\`, copiadas e limpas; originais intactos).
- Tamanho total de `library\` + `knowledge\`: cerca de **1,04 GB**.
- **Conjunto de treino** padrão (tiers `alto` e `user`, sem exclusões): **593 imagens** (309 thumbnails e 157 ícones de 162 jogos slop recentes, 109 referências suas, 18 personagens).
- Descrições olhando a imagem (`caption_source: "claude-visual-review"`): os 96 primeiros jogos (thumbnail e ícone), as 112 referências suas e os 18 personagens. O resto tem descrição só com nome e gênero (`metadata`), para um passe de legenda futuro.

Rode `python collect_top.py` e depois `python retier.py --second-thumbs` para atualizar.

### Tiers (popularidade, **não** CTR)

| Tier | Regra |
|---|---|
| `alto` | Jogo do foco (slop recente): **2.000 ou mais** jogadores simultâneos e aprovação (likes / votos) de 70% ou mais. Outros jogos: **5.000 ou mais** jogadores e 70% de aprovação (no dia, cerca dos 300 primeiros do Roblox). |
| `medio` | Resto dos 900 do topo (todos com mais de cerca de 1.000 jogadores). |
| `baixo` | Conjunto de contraste: 15 a 150 jogadores, atualizado nos últimos 120 dias, criado nos últimos 2 anos. |
| `user` | As suas imagens e os renders de personagens. |

Por que jogadores simultâneos: é o número que mostra o que funciona **agora**. Mas o jogo, a atualização, o nome e os amigos também pesam; por isso as regras em `rules\` valem mais do que o tier. O conjunto de contraste mostrou isso: a maioria das thumbnails de jogos que não decolaram é tão bem feita quanto as do topo (ver `research\analise_visual.md`).

### Campos extras nos registros

Além do contrato: `caption_source`, `focus`, `game.created`/`updated`, `exclude_from_training` + `exclude_reason` (`old-game`, `off-focus-genre`, `countdown-overlay`, `collage`, `aspect-ratio`), `image_url`, `slot`, `sha256`, `dhash`, `bytes`, `visual` (brilho, contraste, cores, detalhe), `cleanup` (prints limpos) e `character` (nos renders). `caption` é em **inglês** (vai para o modelo); `tags` em português (filtro na tela).

## Personagens Roblox (`knowledge\avatars\`)

| Pasta | Personagem | Vistas |
|---|---|---|
| `characters\bacon-hair-boy\` | Bacon Hair menino (Pal Hair 63690008, camisa 144076358, calça 144076760, rosto Smile 144075659) | frente, 3/4, correndo, acenando |
| `characters\bacon-hair-girl\` | Bacon Hair menina (Auburn Messy Bun 81688919, camisa 144076436, Pink Jeans 144076512, Smile) | frente, 3/4, correndo, acenando |
| `characters\noob\` | Noob (cores clássicas, Smile) | frente, 3/4, correndo, acenando |
| `characters\guest\` | Guest (aproximação: boné oficial 607702162 e cores) | frente, 3/4 |
| `characters\builderman\` | Builderman (descrição pública da conta oficial 156) | frente, 3/4 |
| `characters\robloxian-2-0\` | Corpo padrão R15 (pacote oficial 311) | frente, 3/4 |

Montados no Roblox Studio num lugar novo e vazio (nenhum jogo seu foi aberto), com itens oficiais do catálogo, e capturados com fundo cinza claro. `avatars.json` tem, para cada um, descrição, prompt exato em inglês, IDs dos itens e arquivos. Também estão na biblioteca como `kind: "character"` (entram no treino). As peças soltas (cabelo, camisa, calça, corpos oficiais) vêm de `fetch_avatars.py`.

## Imagens com cara de IA (`ai_defects\`)

As 11 imagens de `Thumbnail\ClearlyAI\` foram analisadas uma a uma (o que mostram, o que deu errado, por que parecem IA, o que fazer no lugar). As conclusões estão em `rules\avoid_ai_look.md`. Essas imagens **nunca** entram no treino.

## Análise de place (`tools\rbxl\`)

```
python -m rbxl "C:\caminho\meujogo.rbxl" "C:\pasta\saida"
```

Lê `.rbxl`/`.rbxm` (binário, com LZ4 e ZSTD) e `.rbxlx`/`.rbxmx` (XML) **sem abrir o Studio e sem alterar o arquivo**. Escreve:

- `game_brief.json`: mecânicas com evidências (scripts, nomes, textos da UI), ações do jogador (botões e remotes), leaderstats, coleções de conteúdo (pets, ovos, carros...), telas e textos da UI, cores e materiais do mapa, meshes mais usados e os 25 scripts mais relevantes com trechos.
- `place_extract.json`: a árvore de serviços, todos os textos, nomes e scripts.
- `scripts\`: o código dos scripts do jogo (bibliotecas como Knit e ProfileStore ficam de fora).

O resumo do loop do jogo é feito pelo cérebro (`Model\brain`) a partir desse material. Testado em um place de exemplo (76.041 instâncias, 352 scripts, 0,3 s de leitura) e `my_game.rbxl`. Textos que começam com `@` (nomes de usuário) são ignorados.

## Ferramentas (`tools\`)

Python 3.11 com `requests` e `Pillow` (e `lz4` + `zstandard` para a análise de place). Todas podem ser importadas pelo app (funções que devolvem dicionários) e rodam pela linha de comando.

| Arquivo | O que faz |
|---|---|
| `roblox_api.py` | ID ou link da place para universe, nome, descrição, gênero, jogadores, visitas, favoritos, likes, ícone e thumbnails; ranking do Rolimons e listas da Home. Cerca de 4 pedidos por segundo, com novas tentativas e User-Agent genérico. |
| `library.py` | Caminhos, registros, hash de pixels, medidas visuais, limpeza de prints, regras de foco, `index.jsonl`. |
| `add_reference.py` | Importa inbox, arquivo ou pasta; edita e remove registros. |
| `build_index.py` | Reconstrói e valida o `index.jsonl` (`--check`, `--fix`). |
| `collect_top.py` | Coleta os jogos do topo e o conjunto de contraste. |
| `retier.py` | Aplica o foco v2 à biblioteca (datas, tiers, exclusões) e baixa a 2a thumbnail dos jogos do foco. |
| `fetch_avatars.py` | Baixa renders oficiais de peças e corpos de avatar. |
| `analyze_library.py` | `research\metricas_visuais.md`, `research\ranking.md` e as folhas de contato (thumbnails a 384x216, ícones a 150x150). |
| `rbxl\` | Leitor e analisador de places (acima). |

## Pesquisa (`research\`)

| Arquivo | Conteúdo |
|---|---|
| `fontes.md` | Fontes com link e o que cada uma prova. "VisiBees" = VizzBees (gerador de thumbnails por IA). |
| `analise_visual.md` | O que o topo faz, contagens, métricas e o que os jogos que não decolaram fazem de diferente. |
| `metricas_visuais.md` | Medianas de brilho, contraste, cor e detalhe por tier e gênero. |
| `ranking.md` | Os jogos coletados, por jogadores simultâneos. |
| `contact_sheets\` | Folhas de contato no tamanho real de exibição. |
| `data\` | Dados brutos (CSV do Rolimons, listas da Home, tabela dos jogos, cache). |
