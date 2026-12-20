# Model: motor de imagem, cérebro e treino

Esta pasta tem três pacotes Python, todos rodados com o Python do venv `C:\Users\YOUR_USER\ThumbAI\venv`:

| Pacote | Pasta | O que faz |
|---|---|---|
| `thumbengine` | `engine\` | Gera thumbnails (1920x1080) e ícones (512 ou 1024) com o FLUX 3 Image Klein Q8_0 (GGUF). |
| `thumbbrain` | `brain\` | O "cérebro": conversa, entende Roblox, lê referências e a place, pesquisa, planeja, chama o motor, revisa. |
| `thumbtrain` | `training\` | Monta o dataset a partir de `References\` e treina o LoRA (local ou na nuvem). |

O arquivo `flux-3-image-klein-Q8_0.gguf` (6,09 GB) fica aqui, onde o usuário colocou. Marque-o no OneDrive como "Sempre manter neste dispositivo", senão o OneDrive pode liberar o espaço dele.

## Estado atual (19/12/2026)

- **Gera imagens de verdade nesta máquina.** Primeiras imagens reais em `Thumbnail\Outputs\first_real\`: uma thumbnail 1920x1080 (qualidade Média, 176 s no total) e um ícone 1024 (183 s). Pico de VRAM medido pelo `nvidia-smi`: 7,6 GB.
- venv: `C:\Users\YOUR_USER\ThumbAI\venv`, 4,1 GB (torch 2.16 CUDA 13.2, diffusers 0.43.0, transformers 5.27.1, ver `scripts\requirements.txt`).

## Arquivos de pesos (já estão nesta pasta)

O usuário baixou os pesos em GGUF. Nada é convertido para o disco (o C: está quase cheio): os arquivos são lidos direto para a memória RAM (32 GB).

| Arquivo em `Model\` | Tamanho | Para quê | Como é lido |
|---|---|---|---|
| `flux-3-image-klein-Q8_0.gguf` | 6,09 GB | modelo de imagem (destilado, 16 passos) | diffusers, GGUF direto |
| `Qwen3VL-4B-Instruct-F16.gguf` | 8,05 GB | codificador de texto do FLUX e LLM local do cérebro | `thumbengine\gguf_qwen.py`: tensores renomeados para o formato do Hugging Face, em bf16 na RAM |
| `diffusion_pytorch_model.safetensors` + `config.json` | 0,34 GB | VAE | diffusers, a própria pasta `Model\` é a pasta do VAE |
| `flux-3-image-klein-base-BF16.gguf` | 11,08 GB | modelo base para treinar LoRA | `thumbtrain\gguf_base.py`, em bf16 na RAM e 4 bits na GPU |
| `mmproj-Qwen3VL-4B-Instruct-F16.gguf` | 0,84 GB | parte de visão do Qwen3-VL (o cérebro e as legendas de treino veem as imagens) | `gguf_qwen.load_vl_model`: torre de visão montada na memória junto com o modelo de texto |

Configuração e tokenizer do Qwen3-VL ficam em `C:\Users\YOUR_USER\ThumbAI\models\qwen3-vl-4b-instruct` (arquivos pequenos). Marque os arquivos grandes como "Sempre manter neste dispositivo" no OneDrive.

**Visão (19/12/2026):** com o mmproj, o Qwen3-VL-4B descreve as imagens corretamente (testado em 3 imagens da biblioteca). Ocupa cerca de 3,5 GB de VRAM e leva uns 35 s para carregar.

O texto foi validado (responde "Paris" para a capital da França, e a versão usada como codificador dá exatamente as mesmas camadas que a versão de conversa).

`scripts\download_weights.py` continua disponível para a outra opção (safetensors oficiais), mas não é necessário agora.

## Limite de disco para imagens

Regra do usuário: as imagens geradas não podem encher o disco. `engine\config.json` tem `disk_cap_gb` (padrão 2). Depois de cada geração, se `Outputs\` mais o cache do cérebro passarem do limite, o motor apaga do mais antigo para o mais novo, nesta ordem: cache e prévias, imagens MOCK, imagens finais de `Outputs\` (PNG e .json juntos). Nunca apaga: as pastas em `disk_cap_protect` (hoje `first_real`), imagens salvas em outro lugar com "Salvar como", pesos, datasets e LoRAs.

## Personagens

Decisão do usuário: os personagens **principais** são o **Bacon Hair** (menino) e a **Bacon Girl**, no estilo das fotos de referência dele (`style_ref` em `References\knowledge\avatars\avatars.json`). Noob, Guest, Builderman e os outros só entram quando o pedido cita. Se a cena pede um jogador e não cita ninguém, entra o Bacon Hair. O texto exato e a imagem `style_ref` de cada um vão para o modelo (seção `characters` do `engine\prompt_template.json`). Gírias reconhecidas: "bacon", "menina bacon", "bacon girl", "noob" e outras.

## Motor (`engine\`, contrato 2)

Rode na pasta `Model\engine`:

```
C:\Users\YOUR_USER\ThumbAI\venv\Scripts\python.exe -m thumbengine generate --request pedido.json
C:\Users\YOUR_USER\ThumbAI\venv\Scripts\python.exe -m thumbengine generate --request pedido.json --dry-run
C:\Users\YOUR_USER\ThumbAI\venv\Scripts\python.exe -m thumbengine doctor --text
C:\Users\YOUR_USER\ThumbAI\venv\Scripts\python.exe -m thumbengine serve
```

- `generate`: eventos JSON por linha no stdout (status, progress, done, error), imagens em `Thumbnail\Outputs\` com um `.json` ao lado (prompt usado, seed, referências).
- `--dry-run`: valida o pedido e mostra o prompt final, sem carregar nada.
- `doctor`: o que falta (arquivos, pacotes) e quanta VRAM está livre.
- `serve`: um pedido JSON por linha no stdin, com o modelo carregado entre pedidos (mais rápido para conversas).
- Exemplos de pedido em `engine\examples\`.

**Como funciona:** diffusers 0.43 (pipeline modular do FLUX 3), carregando o GGUF Q8_0 direto. Escolhi o diffusers porque carrega este GGUF (o card da Unsloth indica), tem edição com várias imagens de referência, LoRA e o mesmo código do treino. Alternativa testada só no papel: stable-diffusion.cpp também suporta o FLUX 3 Klein.

Ordem de cada pedido, liberando a GPU entre as etapas:

1. Legenda: o FLUX 3 quer uma descrição completa da cena. O motor monta essa descrição com as regras de CTR (`prompt_template.json` + `References\rules\*.md`), ou o Qwen3-VL em 4 bits escreve (lê português e olha as referências). Se o escritor falhar, vale o modelo fixo.
2. Codificador de texto em bf16, passando pela GPU em pedaços (não cabe inteiro em 8 GB).
3. Modelo de imagem: inteiro na GPU quando cabe, em blocos quando não cabe (decidido pela VRAM livre).
4. VAE decodifica (em ladrilhos nas imagens grandes) e o motor ajusta para o tamanho exato: escala para cobrir e corta o excesso, nunca estica.

Qualidades (`quality.json`): Baixa 1024x576 8 passos; Média 1360x768 12 passos; Alta 1536x864 16 passos; Extra alta 1920x1088 16 passos (ícones em 768 ou 1024). Tempos medidos de ponta a ponta (com o escritor de legenda): Média cerca de 3 min 30 s, Alta 3 min 45 s, Extra alta 3 min 50 s, ícone 1024 cerca de 3 min; pico de VRAM entre 7,6 e 7,9 GB (com o contexto CUDA). O tempo é dominado por carregar os modelos (cerca de 2 min); `serve` evita recarregar.

Ícones: saem sem moldura (o Roblox aplica a própria máscara). Se o modelo ainda desenhar um cartão de cantos arredondados, o motor corta a moldura sozinho. Edições usam a instrução fixa "In the first image: ... everything else stays the same" (o escritor de legenda não reescreve a cena). Referências: Klein aceita até 10, o motor usa 1 a 4 conforme a qualidade, reduzidas para caber na VRAM.

Campos opcionais do pedido (v2, usados pelo cérebro): `edit_image` (editar uma imagem gerada), `reference_roles` (`content`, `avatar`, `place`, `style`), `caption` (legenda pronta), `things_to_show` (as 3 coisas do jogo), `subject`, `variant_index`.

**Personagens:** ver a seção Personagens acima. O motor usa o texto exato do personagem e a imagem `style_ref` (ou o render) dele como referência `avatar`.

**Regras:** o motor relê `References\rules\` a cada pedido. Dos arquivos, ele tira os trechos `Prompt:` das regras listadas em `prompt_template.json` (`rule_snippets`: A1, A2, A21 de CTR alto; V1, V2, V3, V7, V9 de `avoid_ai_look.md`) e o escritor de legenda lê os textos inteiros. Tudo editável sem mexer no código.

## Cérebro (`brain\`, v2)

Rode na pasta `Model\brain`:

```
C:\Users\YOUR_USER\ThumbAI\venv\Scripts\python.exe -m thumbbrain chat --request turno.json
C:\Users\YOUR_USER\ThumbAI\venv\Scripts\python.exe -m thumbbrain chat --request turno.json --mock
C:\Users\YOUR_USER\ThumbAI\venv\Scripts\python.exe -m thumbbrain doctor --text
```

Eventos: `activity` (reading_references, searching_web, analyzing_place, planning, generating, reviewing, com miniaturas), `message_delta` (markdown aos poucos), `generation` (eventos do motor repassados), `done` (texto final e imagens com id, rótulo, o que mudou e a revisão) e `error`. Formato do turno em `ARCHITECTURE.md` e exemplos em `brain\examples\`.

O que ele faz em cada turno:

- Detecta a língua (português, inglês, espanhol) e responde nela.
- Decide o pedido: gerar, editar (clique numa imagem ou "muda a segunda"), teste A/B ou só pergunta (ex.: "o que é D7 retention?").
- Lê as regras e o glossário de Roblox, a place (link ou ID, pelo `roblox_api.py`), o `.rbxl` (quando o analisador do agente de Referências existir; hoje só há o leitor) e escolhe referências de jogos parecidos.
- Usa um personagem famoso como referência; sem nenhum citado, usa o Bacon Hair como jogador genérico (`default_character`).
- Pesquisa na internet sem chave: DuckDuckGo, depois DevForum do Roblox, depois Wikipedia. Se o DuckDuckGo pedir verificação anti-robô, o cérebro não contorna: espera 30 minutos e usa as outras fontes.
- Planeja (assunto, as 3 coisas do jogo, cena), escreve a legenda, chama o motor, revisa em 384x216 (ou 150 px no ícone) e refaz se precisar.
- Teste A/B: gera a versão A e edita a mesma imagem (mesma seed) mudando um detalhe por vez (fundo quente, rosto em choque, item brilhando, sujeito maior).

Effort: Baixo usa regras (sem LLM) e qualidade baixa; Médio planeja com o LLM; Alto e Extra alto também revisam com o LLM de visão e refazem; Extra alto gera 2 candidatas e mostra a melhor.

Provedores do LLM (`brain\config.json`):

- `local` (padrão): o mesmo `Qwen3VL-4B-Instruct-F16.gguf` do codificador de texto, em 4 bits na GPU (cerca de 2,6 GB), só texto. Carregado antes e descarregado depois do FLUX (cerca de 30 s para carregar). Opcional: Qwen3.5-4B em safetensors, com visão.
- `openai_compat`: Ollama, LM Studio ou llama-server que você instalar (ex.: Qwen3.5-9B Q4).
- `claude`: API do Claude, **desligada por padrão** (`claude.enabled`). Usa `ANTHROPIC_API_KEY` ou o login do comando `ant auth login`; os pedidos vão para a Anthropic e são cobrados na sua conta. Modelo padrão `claude-opus-5-5`, pesquisa web nativa e fallback automático do lado do servidor quando um pedido é recusado.
- `mock`: sem modelo nenhum; regras e imagens marcadas "MOCK". Serve para ligar a interface antes de baixar os pesos.

## Treino (`training\`, contrato 3)

Rode na pasta `Model\training`:

```
...python.exe -m thumbtrain build-dataset --kinds thumbnail,icon,character --tiers alto,user
...python.exe -m thumbtrain train --profile cloud
...python.exe -m thumbtrain train --profile local-8gb --dry-run
...python.exe -m thumbtrain import-lora --file C:\...\meu-lora.safetensors --name meu-lora --trigger rbxthumb
```

- `build-dataset`: lê `References\index.jsonl` e grava em `C:\Users\YOUR_USER\ThumbAI\datasets\<nome>` cada imagem com a legenda em `.txt` e um `metadata.jsonl`. Entram: os tipos e tiers pedidos, as referências do usuário (`source: user`, como OutsideImages) e os renders de personagens. Ficam de fora: `exclude_from_training`, o conjunto de CTR baixo, imagens de IA ruim e repetidas. Cada legenda começa com o gatilho `rbxthumb`.
- Treinador: o script oficial do diffusers 0.43.0 (`training\vendor\`, sem alterações) sobre o FLUX 3 Image Klein **Base**. O LoRA vai para `C:\Users\YOUR_USER\ThumbAI\loras\<nome>.safetensors` com um `.json` do lado (gatilho), e o motor aplica no Klein destilado.

**Nuvem (recomendado):** `train --profile cloud` monta `C:\Users\YOUR_USER\ThumbAI\cloud\<nome>.zip` com o dataset, o script e o `LEIA-ME.txt` passo a passo (RunPod ou Colab, GPU de 24 GB ou mais, cerca de 1 a 2 horas para 2500 passos a 1024 px). Depois `import-lora` traz o resultado. Alternativa: o ai-toolkit (ostris) também treina o FLUX 3 Image Klein e tem template oficial no RunPod.

**Local 8 GB:** o transformer base vem do GGUF BF16 e é quantizado em 4 bits (QLoRA, nf4); o codificador de texto vem do GGUF do Qwen e passa pela GPU em pedaços só no começo; latentes em cache; até 512 px; rank 16; até 120 imagens. Medido nesta máquina com um passo sintético em 384x672: 2,9 GB de pesos na GPU, pico de 4,3 GB, cerca de 2,3 s por micro-passo. Cabe em 8 GB. Estimativa: umas 4 horas para 1500 passos (acumulação 4). `thumbtrain` monta `C:\Users\YOUR_USER\ThumbAI\models\flux-3-image-klein-base-gguf\` só com configurações e hardlinks (não ocupa espaço extra).

## O que foi verificado e o que não foi

Verificado nesta máquina (19/12/2026):

- Geração real de ponta a ponta: thumbnail 1920x1080 em qualidade Média (escritor de legenda 77 s, codificador de texto 27 s, modelo de imagem 16 s para carregar, 12 passos em 1360x768 em blocos a cerca de 3,5 s por passo, final 176 s) e ícone 1024 (183 s). Pico de VRAM de 7,6 GB.
- O GGUF F16 do Qwen3-VL (só texto) carrega para a memória sem conversão no disco. Previsão de próxima palavra correta, e a versão de codificador e a de conversa dão as mesmas camadas (diferença 0).
- O cérebro com o LLM local só de texto respondeu uma pergunta real em português ("o que é D7 retention?").
- O GGUF base BF16 carrega, quantiza em 4 bits, recebe o LoRA e roda 2 passos de treino sintéticos com 4,3 GB de pico.
- Bug do diffusers contornado: ele informava o tipo do modelo GGUF como uint8 e o FLUX 3 quebrava no primeiro passo.
- Referências: o VAE precisa estar na GPU para codificar as referências (corrigido).
- `--dry-run`, `doctor`, `build-dataset` (com renders de personagem), pacote da nuvem, limite de disco e os cinco tipos de turno do cérebro em modo mock.

Não verificado:

- CTR real (nenhum modelo garante; meça com o teste de thumbnails do Roblox).
- Qualidades Alta e Extra alta, várias imagens por pedido, teste A/B e edição com o modelo real (só em modo mock).
- Um treino completo de LoRA (local ou na nuvem) e LoRA aplicado na geração.
- Revisão visual do cérebro numa geração real (o código está pronto e a visão foi validada em descrições), modo API do Claude e servidor `openai_compat`.
- Detectar imagens com cara de IA: o Qwen3-VL-4B não consegue (deu notas iguais para as imagens de ClearlyAI e para as referências boas do usuário). O passe de legendas só marca suspeitas e nunca exclui sozinho.
- Analisador de `.rbxl` (ainda não existe no References).
