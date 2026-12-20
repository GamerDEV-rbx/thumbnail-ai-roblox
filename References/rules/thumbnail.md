# Regras específicas de thumbnail (1920x1080)

Vale junto com `ctr_alto.md`, `ctr_baixo.md` e `avoid_ai_look.md`. Aqui ficam as medidas do formato 16:9.

## 0. Checklist mínimo do usuário (sempre)

1. Prompt com descrição clara (quem, fazendo o quê, onde, ângulo, momento).
2. Renders de personagens Roblox (Bacon Hair, Noob...) como imagem de referência.
3. **No mínimo 3 coisas que se faz no jogo** visíveis na thumbnail.
4. Referências de outros jogos parecidos com o do usuário (mesmo gênero, foco slop recente).

Detalhes em `ctr_alto.md`, seção 0.

## 1. Tela

| Regra | Valor |
|---|---|
| Proporção | 16:9 exato. Outras proporções o Roblox estica (documentação oficial). |
| Tamanho final | 1920x1080. O motor gera no tamanho nativo que a VRAM aguenta e ajusta sem esticar. |
| Tamanho que o jogador vê | A API do Roblox serve no máximo 768x432; na Home a thumbnail aparece perto de 384x216. Detalhe menor que 1% da largura some. |
| Margem de segurança | Rostos, alvo, texto e logo a pelo menos 4% (cerca de 75 px) de cada borda. Só corpos, braços, armas e veículos podem ser cortados pela borda. |
| Faixa de baixo | Os 12% de baixo ficam sem nada essencial: em alguns lugares o Roblox cobre essa faixa com a contagem de jogadores. |
| Canto do logo | Um canto de cima (normalmente o direito) fica calmo e vazio para o logo **(regra do usuário)**. |
| Peso de arquivo | Até 3 MB para a personalização de thumbnails (documentação oficial). |

## 2. Tamanho dos elementos

| Elemento | Medida |
|---|---|
| Sujeito principal | 40% a 90% da altura do quadro. Cabeça e ombros podem ser cortados pela borda de cima ou do lado (isso faz o personagem parecer enorme). |
| Alvo ou elemento secundário | 10% a 25% da altura, no terço oposto ao sujeito. |
| Personagens no total | No máximo 4 com destaque; grupos maiores só como multidão desfocada ao fundo. |
| Objetos de apoio | No máximo 6 **(regra do usuário)**. |
| Texto (na pós) | No máximo 4 palavras; altura de pelo menos 8% da imagem; fonte pesada com contorno grosso. |

## 3. Enquadramentos que o topo usa (escolha um antes de gerar)

Contagem nas 96 primeiras thumbnails de 18/12/2026.

| Enquadramento | Quantas | Como é | Prompt |
|---|---|---|---|
| **Herói em ação com ameaça ou alvo** | o mais comum | Avatar grande num terço, ameaça ou alvo no outro, momento de pico | `Roblox avatar in the foreground left third mid-action, <ameaça/alvo> in the right third, dynamic diagonal, peak moment` |
| **Contraste de escala** | cerca de 14 | Criatura ou objeto gigante contra avatar pequeno | `huge <criatura> towering over a small Roblox avatar, low camera angle` |
| **Primeira pessoa ou por cima do ombro** | cerca de 10 | Mão, arma ou ferramenta entrando pelo canto de baixo, alvo no meio do quadro | `first-person view, blocky Roblox hands holding <item> entering from the bottom right, target in the center` |
| **Close de personagem ou criatura** | cerca de 9 | Rosto ou pet enorme, fundo simples | `extreme close-up of <personagem>, huge expressive eyes, simple background` |
| **Momento social / roleplay** | cerca de 11 | Grupo de 2 a 4 avatares numa situação do dia a dia, interior quente ou rua ensolarada | `group of stylish Roblox avatars in a relatable funny moment, warm cozy lighting` |
| **Veículo ou destruição** | cerca de 9 | Batida, capotagem, perseguição, peças voando | `vehicle crash at the moment of impact, debris flying, smoke` |
| **Terror com monstro** | cerca de 13 | Monstro atrás de avatar distraído, ou perseguição; uma fonte de luz | `huge monster looming behind an unaware Roblox avatar, single light source, dark` |
| **Gráfico (VS, antes e depois)** | 3 | Divisão diagonal ou vertical com duas metades de cores opostas | `split composition, left half <A> in cyan, right half <B> in red, diagonal divider` |
| **Progressão dividida (foco slop)** | cerca de 20 das 112 referências do usuário | "LVL 1" contra "LVL 999" / "DAY 1" contra "DAY 99": versão fraca e pequena à esquerda, versão enorme e brilhante à direita, seta vermelha curva entre elas | `split-screen progression, small plain level 1 version on the left, huge glowing upgraded version on the right, red curved arrow between them, diagonal divider` |
| **Ilustração 2D / anime** | cerca de 9 | Arte desenhada para jogos de anime, luta e cartoon | `2D anime key art illustration, bold lines, cel shading` |

## 4. Câmera e luz

- Lente: grande angular (20 a 28 mm) para primeira pessoa e ação; 35 a 50 mm para close de herói; ângulo baixo para deixar o sujeito imponente.
- Inclinação: horizonte reto ou 3 a 8 graus de inclinação para ação.
- Luz padrão (jogos que não são de terror): sol quente do alto à esquerda, céu azul saturado preenchendo as sombras, contorno de luz no sujeito, vinheta leve (10% a 20%).
- Exposição: brilho médio de 120 ou mais (de 0 a 255) e pretos de verdade só em detalhes (armas, roupas, interface). A mediana medida nas thumbnails do topo é cerca de 118 a 124; as de terror puxam a média para baixo.
- Terror: escuro, uma única fonte de luz quente ou fria batendo no rosto do monstro ou do avatar, névoa.
- Profundidade: três camadas (sujeito nítido, ação no meio, fundo suave e mais claro). Linhas do cenário (corredor, estrada, rampa) apontam para o alvo.

## 5. Várias thumbnails para o mesmo jogo

O Roblox mostra até 10 imagens por jogo e personaliza a Home com 2 a 5 ativas. Para o teste servir:

1. Gere 3 a 5 conceitos **diferentes**: mude o momento, o personagem, o cenário ou a motivação (competir, colecionar, socializar, sobreviver). Variações da mesma cena não ensinam nada (dica da equipe do Roblox).
2. Mantenha a identidade do jogo igual em todas (mesmo estilo de personagem, mesma paleta base, mesmo logo).
3. A primeira thumbnail é a que aparece primeiro na página do jogo; ponha nela o conceito mais forte.

## 6. Checklist antes de entregar

- [ ] Checklist mínimo do usuário: prompt claro, render de avatar Roblox de referência, 3 coisas do jogo visíveis, referências de jogos parecidos.
- [ ] Passa no checklist de `avoid_ai_look.md` (mãos, rosto, proporção, coerência, sem texto gerado).
- [ ] 1920x1080, sem esticar, sem bordas pretas.
- [ ] Um sujeito dominante; a 384x216 dá para dizer o que acontece em 1 segundo.
- [ ] Momento de pico congelado; seta de história do sujeito até o alvo.
- [ ] Contraste de escala ou rosto com emoção forte.
- [ ] Sujeito quente contra fundo frio; fundo simples.
- [ ] No máximo 6 objetos de apoio e 4 personagens com destaque.
- [ ] Margens de 4% respeitadas; faixa de baixo livre; um canto de cima livre para o logo.
- [ ] Sem texto gerado pelo modelo (texto e logo entram na pós).
- [ ] Sem defeitos de IA (mãos, dedos, rostos, membros extras, letras falsas).
- [ ] Mostra algo que existe no jogo.
