# Thumbnail AI: diretrizes visuais

Regras do sistema visual do Gerador e do Estúdio de treino. Valem para qualquer tela nova.
**v2:** interface em inglês; uma única exceção de gradiente (o brilho do status); três famílias de fonte com papéis fixos.

## 1. Princípios

1. **Calmo por padrão, vivo quando algo acontece.** A tela parada é quase monocromática. A cor de destaque e o movimento aparecem quando o app está trabalhando ou quando o usuário age.
2. **Cada elemento tem um motivo.** Nada de cartões decorativos, ícones enfeitando títulos, sombras para parecer "premium" ou textos de preenchimento.
3. **A imagem é a protagonista.** A interface usa tons neutros para não competir com a thumbnail gerada.
4. **Hierarquia pelo tipo, não pela caixa.** Tamanho, peso e cor do texto organizam a tela antes de bordas e fundos.
5. **Rápido de verdade.** Todo clique responde visualmente em até 1 quadro; nenhuma animação passa de 0,6 s.

## 2. Proibido

- **Gradientes decorativos** (fundos, botões, bordas, esqueletos, barras). Superfícies são cores sólidas. **Única exceção, pedida pelo usuário:** o brilho que corre pelo texto de status da IA ("Reading references", "Working"), classe `.shimmer`. Não usar em nenhum outro lugar.
- **Estrelas, brilhos, faíscas, glitter** ou "varinha mágica", em ícones, indicadores de carregamento ou ilustrações. O indicador de atividade é um quadrado que pulsa, não um glifo de estrela.
- **Emoji** em qualquer texto.
- **Travessão longo** (U+2014) em qualquer texto da interface. Use ponto, dois-pontos, vírgula ou parênteses.
- Sombras grandes e difusas, vidro fosco (blur de fundo) e neon.
- Animações com mola, quique, rotação contínua decorativa ou mais de 0,6 s.
- Maiúsculas em frases inteiras (só siglas: CTR, ID, VRAM).
- Ilustrações genéricas de "estado vazio".

## 3. Cor

Tema escuro quente e neutro.

| Token | Valor | Uso |
|---|---|---|
| `--bg` | `#1A1917` | fundo da janela |
| `--surface-1` | `#201F1C` | barra lateral, compositor |
| `--surface-2` | `#272522` | cartões, campos, quadros de imagem |
| `--surface-3` | `#302E2A` | hover de superfícies, menus |
| `--border-subtle` | `#2E2C28` | divisões discretas |
| `--border` | `#3A3833` | bordas de campos e cartões |
| `--border-strong` | `#4A4740` | hover de bordas, foco sem cor |
| `--text-1` | `#ECEAE4` | texto principal, títulos |
| `--text-2` | `#B5B2A9` | texto de apoio |
| `--text-3` | `#8A867D` | metadados, rótulos |
| `--text-4` | `#605D56` | desativado, placeholders |
| `--accent` | `#D97757` | ação principal, progresso, foco, seleção |
| `--accent-hover` | `#E38B6D` | hover da ação principal |
| `--accent-soft` | `rgba(217,119,87,.14)` | fundo de item selecionado |
| `--accent-ink` | `#1A1917` | texto sobre o destaque |
| `--ok` | `#8DBF8B` | pronto, salvo |
| `--warn` | `#D9A956` | demo, atenção |
| `--danger` | `#E0796A` | erro |
| `--shimmer-base` / `--shimmer-peak` | `#C46A4D` / `#F6D2C2` | só o brilho do status da IA |
| `--info` | `#8FA9C9` | informação neutra |

Regras:

- O destaque ocupa no máximo uns 5% da tela parada. Um único botão primário por área.
- Cores semânticas aparecem em pontos, ícones e texto, nunca em grandes áreas.
- Níveis de referência: Alto `--ok`, Médio `--info`, Baixo `--danger`, Seu `--text-2` (neutro: o destaque fica reservado para ações, e argila ao lado do vermelho de Baixo não se distingue).
- Contraste mínimo 4,5:1 para texto de corpo (`--text-2` sobre `--bg` passa; `--text-3` só para metadados de 12 a 13 px).

## 4. Tipografia

Três famílias, cada uma com um papel (como no Claude Code). Todas vêm com o Windows 11; nada é baixado.

- **Sans: Segoe UI Variable** (Text e Display): toda a interface, o pedido do usuário, botões, títulos.
- **Serif: Sitka Text**: só as respostas do assistente (16,5 px, linha 1,62, cor `#E4E1DA`).
- **Mono: Cascadia Mono**: atividades concluídas, passos, seed, metadados, log, código, editor de regras.

| Papel | Fonte | Tamanho / linha / peso |
|---|---|---|
| Display (estado vazio) | Segoe UI Variable Display | 40 / 48 / 600, tracking -0,02em |
| Título de tela | Segoe UI Variable Display | 28 / 36 / 600, tracking -0,015em |
| Título de seção | Segoe UI Variable Text | 20 / 28 / 600 |
| Destaque | Segoe UI Variable Text | 16 / 24 / 500 |
| Corpo | Segoe UI Variable Text | 14 / 22 / 400 |
| Apoio | Segoe UI Variable Text | 13 / 20 / 400 |
| Rótulo, metadado | Segoe UI Variable Text | 12 / 16 / 500 |
| Resposta do assistente | Sitka Text | 16,5 / 1,62 / 400 (negrito 650) |
| Status ao vivo | Segoe UI Variable | 14,5 / 500, com `.shimmer` |
| Mono (atividades feitas, log, seed, passos) | Cascadia Mono, Consolas | 12 a 13 / 1,6 |

- Números que mudam (passos, tempo, contagens) usam `font-variant-numeric: tabular-nums` para não tremer.
- Fontes do sistema: nada é baixado, tudo renderiza nítido no Windows.

## 5. Espaço e forma

- Grade base de 4 px. Valores: 4, 8, 12, 16, 20, 24, 32, 40, 56, 80.
- Respiro generoso: 24 px entre blocos de um turno, 40 px entre turnos, 32 px de margem nas telas do Estúdio.
- Raios: 6 controles pequenos, 8 botões, 10 cartões, 14 compositor e quadros de imagem, 999 pílulas.
- Bordas de 1 px. Sombras só em camadas flutuantes (menus, toasts, lightbox): `0 8px 24px rgba(0,0,0,.35)`, sem cor.
- Alvos de clique com no mínimo 32 px de altura (28 px em barras densas).

## 6. Movimento

| Token | Valor | Uso |
|---|---|---|
| `--dur-1` | 120 ms | hover, pressão, cor |
| `--dur-2` | 200 ms | mudanças de estado, segmentado, menus |
| `--dur-3` | 320 ms | mensagens entrando, painéis, lightbox |
| `--dur-4` | 600 ms | troca da prévia e nitidez final |
| `--ease-out` | `cubic-bezier(.2,.8,.2,1)` | padrão |
| `--ease-emph` | `cubic-bezier(.16,1,.3,1)` | entradas importantes (mensagens, painéis) |
| `--ease-in` | `cubic-bezier(.4,0,1,1)` | saídas (sempre mais curtas que a entrada, 140 ms) |

Padrões:

- **Entrada de mensagem:** sobe 8 px e aparece (320 ms, ênfase).
- **Texto de status (exceção pedida):** um gradiente argila com uma faixa clara corre da direita para a esquerda pelo texto (`background-clip: text`), 1,9 s por volta, linear. As miniaturas das referências que a IA lê entram uma a uma ao lado (70 ms entre elas, 380 ms, sobem 6 px). Quando a atividade termina, a linha vira mono discreta.
- **Effort:** as quatro barras enchem em sequência (45 ms entre elas) com um pulso de escala (420 ms); o rótulo antigo sai por cima e o novo entra por baixo (260 ms).
- **Seleção de imagem:** anel de 2 px na cor de destaque e selo "Editing" que sobe 4 px (200 ms).
- **Prévia:** começa com blur de 18 px e escala 1,02; perde o blur conforme os passos avançam; a imagem final entra com crossfade de 600 ms.
- **Pressão:** escala 0,98 em 120 ms.
- **Esqueleto:** pulso de opacidade entre 0,5 e 1 (1,4 s), sem faixa de brilho.
- **Escalonamento:** listas e grades entram com 30 a 60 ms entre itens, no máximo 8 itens escalonados.
- `prefers-reduced-motion`: troca movimento por fade de 120 ms e desliga o brilho do status.

## 7. Ícones

- Traço de 1,5 px, cantos arredondados, grade de 16 e 20 px, `currentColor`.
- Conjunto próprio em SVG embutido: mais, clipe, imagem, link, seta para cima, quadrado de parar, seta para baixo, pasta, copiar, refazer, embaralhar (variações), ampliar, fechar, ajustes (controles deslizantes), barra lateral, check, alerta, lixeira, camadas, nuvem, chip (GPU), arquivo, busca.
- Ícone sempre acompanha um rótulo, exceto em barras de ação com tooltip.

## 8. Marca

- Símbolo: retângulo 16:9 em contorno com um quadrado sólido no canto inferior esquerdo (a thumbnail e o ícone). O quadrado usa `--accent`.
- Nome: "Thumbnail AI" em 14 px, peso 600. O Estúdio mostra "Estúdio de treino" como subtítulo.

## 9. Texto

- **Inglês** na interface (v2), frases curtas, sem jargão técnico quando houver alternativa ("Local AI" e não "backend"). A IA entende e responde em português e inglês. Documentos continuam em português.
- Botões começam com verbo. Estados descrevem o que acontece e o que fazer.
- Erros: o que aconteceu, por quê (se souber) e a próxima ação. Sem culpar o usuário, sem exclamação.
- Todos os textos em `Application\ui\strings.en.json`.

## 10. Checklist antes de entregar uma tela

- [ ] Sem gradiente (fora o `.shimmer` do status), estrela, glitter, emoji ou travessão longo.
- [ ] Cada cor de destaque tem um motivo.
- [ ] Estados vazio, carregando, erro e pronto desenhados.
- [ ] Animações até 0,6 s, com `prefers-reduced-motion`.
- [ ] Textos vêm do arquivo de textos.
- [ ] Funciona a 960 x 640 sem cortar nada.
