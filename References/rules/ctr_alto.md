# CTR alto: o que faz uma thumbnail ou um ícone performar

Base: análise visual das 96 primeiras thumbnails e dos 100 primeiros ícones do Roblox em 18/12/2026 (ver `research/analise_visual.md`), documentação oficial do Roblox e testes relatados no DevForum (ver `research/fontes.md`), mais as regras do próprio usuário, marcadas com **(regra do usuário)**.

Como ler: cada regra tem um **Teste** (como conferir na imagem pronta) e um **Prompt** (trecho em inglês para o gerador). O agente de Modelo pode juntar os trechos `Prompt` das regras que se aplicam ao pedido. Os números entre parênteses ("41 de 96") contam quantas das 96 thumbnails do topo fazem aquilo.

Lembrete honesto: nenhuma regra garante CTR. O que dá para medir de verdade é o teste de thumbnails do próprio Roblox (personalização com 2 a 5 thumbnails, métrica qPTR). Esta lista maximiza as chances.

---

## 0. Checklist mínimo do usuário (obrigatório em toda thumbnail)

Estas 4 regras vêm antes de todas as outras **(regra do usuário)**. O prompt final e a revisão automática conferem as quatro.

1. **Bom prompt, com descrição clara.** O prompt diz quem está na cena, o que cada um faz, onde, de que ângulo e em que momento. Nada de "uma thumbnail legal do meu jogo".
2. **Renders de personagens Roblox como referência.** Bacon Hair, Noob e outros avatares famosos entram como imagem de referência (`knowledge/avatars/`), para o modelo acertar proporção, rosto, cabelo e mãos de Roblox (ver `avoid_ai_look.md`).
3. **No mínimo 3 coisas que se faz no jogo aparecem na thumbnail.** Exemplo para um jogo de fábrica de ovos: o avatar carregando um ovo raro gigante, a esteira cheia de ovos e o pet chocando com brilho de raridade. As "coisas do jogo" vêm do pedido do usuário e do `game_brief.json` da place (`tools/rbxl/`).
   - Teste: liste as ações do jogo visíveis na imagem; tem que dar 3 ou mais, e todas precisam existir no jogo.
4. **Referências de outros jogos parecidos com o do usuário.** O gerador recebe 2 a 4 thumbnails da biblioteca do mesmo gênero e foco (ex.: simuladores e tycoons recentes do tier alto, ou as referências do próprio usuário), nunca para copiar, só para o padrão de qualidade e de linguagem.

**Foco (v2):** o alvo são jogos "slop" bons e recentes (simuladores, tycoons, incrementais, obbies, no estilo dos simuladores e tycoons recentes mais populares). Tudo sai no estilo Roblox, mesmo pedidos do dia a dia ("um cara tomando café" vira um avatar Roblox tomando café num cenário Roblox).

---

## 1. Conceito (o que mais pesa)

**A1. Uma ideia só, com um sujeito dominante.**
O jogador entende a imagem em menos de 1 segundo. Existe um sujeito principal (personagem, criatura, veículo ou objeto) que é claramente a maior e mais nítida coisa do quadro. Nas 96 do topo, quase todas têm um sujeito óbvio; as poucas que não têm (só logo, mapa aéreo, screenshot cru) são de marcas antigas que já vivem do nome.
- Teste: reduzida a 384x216, dá para dizer em 1 segundo "é um X fazendo Y"?
- Prompt: `one clear dominant subject, large in frame, instantly readable silhouette, single focal point`

**A2. Mostre a promessa do jogo, não um momento qualquer.**
A imagem vende a fantasia central (ficar forte, fugir do monstro, ficar rico, ter o pet raro, destruir o carro). Ela tem que existir no jogo **(regra do usuário: nunca anunciar o que não existe)**; o Roblox reduz a exposição de jogos com thumbnail diferente do conteúdo e mede se o jogador fica depois do clique (qPTR).
- Teste: alguém que clicou e entrou encontra isso nos primeiros minutos?
- Prompt: `showing the core fantasy of the game: <ação principal do jogo>`

**A3. Congele o momento de pico (regra do usuário).**
Meio do pulo, o instante do impacto, o tiro um frame antes de acertar, o peixe gigante saindo da água, a moto capotando com peças voando (cerca de 20 de 96 são um frame de impacto ou de ação congelada; quase todas as outras mostram uma ação, nunca pose parada).
- Teste: dá para perguntar "e agora, o que acontece?" olhando a imagem?
- Prompt: `frozen at the peak moment of action, mid-air, split second before impact, flying debris, dynamic motion`

**A4. Uma seta de história: sujeito, efeito, alvo (regra do usuário).**
O olho entra pelo sujeito, segue um efeito (rastro, laser, arco, seta curva, linha de visão) e termina no alvo. Exemplos do topo: o atirador, a fila de animais com distâncias e o T-rex a "999m" (Snipe For Animals); o carro, o arco branco e o gol (futebol de carro); a lupa vermelha com seta mostrando o inimigo na janela (sniper).
- Teste: dá para traçar com o dedo um caminho único do sujeito até o alvo?
- Prompt: `clear visual story from the hero to the target, leading line, curved trail guiding the eye toward the target`

**A5. Contraste de escala (regra do usuário).**
Coisa gigante contra coisa pequena: monstro enorme atrás de um avatar pequeno, peixe maior que o pescador, ovo gigante nas mãos de um avatar (cerca de 14 de 96, e a maioria das de terror).
- Teste: o maior elemento tem pelo menos 2,5 vezes a altura do menor elemento importante?
- Prompt: `extreme scale contrast, a huge <criatura/objeto> towering over a small Roblox avatar`

**A6. Rosto com emoção forte e legível.**
Susto, medo, nojo, choque, alegria, sorriso convencido. Olhos e boca exagerados (cerca de 15 de 96 thumbnails; nos ícones, rosto em close é o formato mais comum, cerca de 18 de 100). Avatar Roblox padrão sem expressão funciona só quando a pose e a situação contam a história.
- Teste: a 150 px a emoção ainda se lê?
- Prompt: `exaggerated expressive face, wide eyes, open mouth, readable emotion (shock / fear / joy)`

**A7. Humor e curiosidade funcionam.**
Situações absurdas e engraçadas (soco de luva de biscoito na cara de um noob, mãe tapando o nariz com o bebê fedido, policial arrastando preso tonto) e ganchos de curiosidade (cabeça de vidro com caveira, "???", portal misterioso) aparecem em cerca de 15 de 96.
- Prompt: `funny absurd situation, comedic timing, curiosity hook`

**A8. Use a gramática do gênero (ver tabela na seção 4).**
Quem procura um simulador espera números e raridade; quem procura terror espera um monstro; quem procura roleplay espera pessoas e situações do dia a dia.

## 2. Composição

**A9. Regra dos terços e diagonais (regra do usuário).**
Sujeito num terço, alvo no terço oposto; armas, rastros, rampas e paredes em diagonal (20 a 45 graus). Quadros chapados e simétricos só funcionam em gráficos de "VS".
- Prompt: `dynamic diagonal composition, rule of thirds, low camera angle`

**A10. Três camadas de profundidade.**
Primeiro plano nítido e saturado (sujeito), plano médio (alvo/ação), fundo simples, mais claro e menos contrastado (céu, névoa, desfoque).
- Prompt: `strong depth, sharp saturated foreground subject, simple soft background, shallow depth of field`

**A11. Poucos elementos: no máximo 6 objetos de apoio (regra do usuário).**
O fundo apoia, não compete. Nada de mapa poluído, placas com texto, folhagem detalhada em tudo.
- Prompt: `clean uncluttered scene, few props, simple background`

**A12. Um canto de cima livre para o logo (regra do usuário).**
Nas do topo, o logo fica num canto (27 de 96 têm só o logo como texto) e nunca em cima do rosto ou do alvo.
- Prompt: `leave the top-right corner empty and calm for a logo`

## 3. Luz e cor

**A13. Alto brilho (high-key) em tudo que não é terror (regra do usuário).**
Céu azul saturado com nuvens brancas e sol quente é o fundo mais comum do topo (cerca de 34 de 96 são cenas diurnas abertas; azul é a cor dominante mais comum nas thumbnails e nos ícones). Sombras coloridas (azuladas), nunca cinza.
- Teste: brilho médio da imagem de 120 para cima (0 a 255) em jogos que não são de terror.
- Prompt: `bright high-key lighting, saturated blue sky with big white clouds, warm sunlight from the upper left, colorful shadows`

**A14. Terror: escuro, mas com um ponto de luz no que importa.**
Cerca de 18 de 96 são escuras, quase todas de terror ou sobrevivência. Mesmo nelas, rosto do monstro, olhos, fogueira, faróis ou lanterna são o ponto mais claro.
- Prompt: `dark horror scene lit by a single light source (campfire / flashlight / headlights) that falls on the monster's face`

**A15. Sujeito quente contra fundo frio (regra do usuário).**
Vermelho, laranja ou amarelo no sujeito; azul, ciano ou roxo no fundo. Cores complementares separam o sujeito mesmo pequeno. O ícone de CTR 0,007% do DevForum falhou justamente por ser quente com pouco contraste sobre a página clara.
- Prompt: `warm-colored subject (red, orange, yellow) against a cool blue background, complementary colors, strong color separation`

**A16. Saturação alta no sujeito, mais baixa no cenário.**
- Prompt: `vivid saturated colors on the subject, softer desaturated environment`

**A17. Contorno de luz (rim light) para separar o sujeito.**
- Prompt: `bright rim light outlining the subject`

## 4. Gramática por gênero (o que o topo faz)

| Gênero | O que aparece nas do topo | Prompt |
|---|---|---|
| **Incremental / tycoon (foco v2, visto nas referências do usuário)** | **Progressão dividida**: "LVL 1" contra "LVL 999", "DAY 1" contra "DAY 99", "$1/S" contra "$999B/S", com divisória diagonal ou raio e seta vermelha curva da versão fraca para a forte (cerca de 20 das 112 referências do usuário); "+1" brancos com contorno preto espalhados em volta da ação (corrida, treino, mineração); Bacon Hair como herói; prompt "E Sell" / "E OPEN!" / "E BREAK"; esteiras e fábricas cheias de itens; "EARNS OFFLINE" | `split-screen progression, left side weak level 1 version, right side huge glowing upgraded version, diagonal divider, Bacon Hair Roblox avatar as the hero, conveyor full of items` (textos "LVL", "+1" e valores entram na pós) |
| Simulador "Steal a / Grow a / Chop a" | Avatar pequeno com item ou criatura gigante; valor em dinheiro por segundo em verde ou amarelo ("$89,121$p/s"); raridade "SECRET" em letras arco-íris; seta vermelha curva; "!!" vermelho; céu azul ou grama verde saturada | `bright simulator scene, small Roblox avatar holding a giant rare <item>, huge glowing rare creature, saturated green and blue, rarity glow` (números e "SECRET" entram na pós) |
| Pet / ovo / coleção | Pet fofo enorme e centralizado, olhos grandes e brilhantes, brilho de raridade, fundo limpo; grupo de pets em close | `adorable pet with huge glossy eyes, centered, sparkles and glow, clean pastel background` |
| Terror / sobrevivência | Monstro grande atrás de um avatar que não viu, ou correndo dele; noite com uma fonte de luz; rosto assustador em close; câmera de mão "REC" | `huge creepy monster looming behind an unaware Roblox avatar, night, single warm light source, suspense` |
| Roleplay / vida | Família de avatares sorrindo, situações engraçadas do dia a dia, interiores aconchegantes com luz quente, balões de fala | `cozy warm interior, family of stylish Roblox avatars, relatable funny everyday moment, warm window light` |
| Tiro / PvP | Arma em primeira pessoa ou por cima do ombro mirando um alvo; personagem vermelho contra fundo claro (RIVALS); "VS" em split diagonal | `over-the-shoulder shot aiming at a distant target, bright arena, red enemy against a cool background` |
| Anime / luta | Ilustração 2D estilo anime, transformação (antes e depois com seta), aura de poder, olhos brilhando | `anime-style illustration, character powering up, glowing eyes, energy aura, fiery background` |
| Veículos / destruição | Carro ou moto no momento do acidente, peças voando, fumaça e fogo; perseguição policial com sirenes | `vehicle crash at the moment of impact, flying parts, smoke and fire, bright daylight` |
| Esportes | Chute de bicicleta, mergulho, enterrada, sempre no ar | `athlete Roblox avatar mid-air bicycle kick, stadium crowd, bright green pitch` |
| Obby / torre | Avatar pequeno diante de um percurso enorme e colorido em diagonal | `tiny avatar at the bottom of a huge colorful obstacle tower, diagonal path, blue sky` |

## 5. Texto, logo e números

**A18. Texto pouco ou nenhum, e sempre colocado na pós (regra do usuário).**
41 de 96 thumbnails do topo não têm texto nenhum; 27 têm só o logo. Quando há frase, ela tem de 1 a 4 palavras ("AWAKEN YOUR POWER!", "BEFORE / AFTER", "100% MURDERER", "LET ME IN"). O modelo gera a arte **sem texto**; título, número e logo entram depois, numa camada separada.
- Prompt: `no text, no letters, no logos, no watermark`

**A19. Quando houver texto (na pós): grande, grosso, contornado, curto.**
Fonte pesada e arredondada, contorno escuro grosso, sombra, cor que contrasta com o fundo (amarelo e branco são as mais usadas). Altura mínima de cerca de 8% da imagem para ler a 384x216. Números de valor ou raridade são texto válido nos simuladores.

**A20. Nada essencial na faixa de baixo.**
O Roblox cobre a borda de baixo com a contagem de jogadores em alguns lugares (documentação oficial). Logo e texto vão em cima ou nos cantos de cima.

## 6. Acabamento

**A21. Qualidade de "GFX" profissional, estilo Roblox reconhecível.**
Avatares blocados do Roblox (ou o estilo próprio do jogo), render 3D limpo com iluminação global suave, sombras de contato, materiais lisos, bloom nos brilhos. Nada de cara de protótipo nem de screenshot cru.
- Prompt: `high-quality Roblox GFX render, blocky Roblox avatar characters, Blender-style 3D render, soft global illumination, crisp details, polished`

**A22. Sazonal quando o jogo tem evento.**
Em 18/12/2026, cerca de 16 de 96 thumbnails e 16 de 100 ícones estavam com tema de Natal ou inverno (gorro de Papai Noel, neve, luzes). Os jogos do topo trocam a arte a cada evento. Só use se o evento existir no jogo.
- Prompt: `festive winter Christmas theme: Santa hats, snow, warm string lights`

## 7. Teste e variação

**A23. Teste em tamanho pequeno (regra do usuário).**
Reduza a thumbnail para 384x216 e o ícone para 150x150 (é assim que o jogador vê na Home). Sujeito, ação e gancho precisam continuar legíveis. As folhas em `research/contact_sheets/` estão nesse tamanho, para comparar lado a lado.

**A24. Gere conceitos diferentes, não variações parecidas.**
A equipe do Roblox recomenda testar de 2 a 5 thumbnails **diferentes de verdade** (outro momento, outro personagem, outro cenário, outra motivação: competir, colecionar, socializar) e esperar 7 dias antes de mudar. Ganho médio relatado pelo Roblox: +8,5% a +12% de qPTR, até +50%.

---

## Bloco de prompt padrão (positivo)

```
high-quality Roblox game thumbnail, polished Roblox GFX render, one clear dominant subject, <sujeito> <ação no momento de pico>,
extreme scale contrast, clear visual story from subject to target, dynamic diagonal composition, rule of thirds,
bright high-key lighting, saturated blue sky with white clouds, warm subject against cool background, rim light,
strong depth with simple soft background, few props, expressive faces, top-right corner left empty, no text
```
