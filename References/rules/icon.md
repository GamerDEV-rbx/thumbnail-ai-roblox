# Regras específicas de ícone (512x512 ou 1024x1024)

Vale junto com `ctr_alto.md` e `ctr_baixo.md`. O ícone é a primeira coisa que o jogador vê na Home, em busca e em sponsors, quase sempre **pequeno**.

## 1. Tela

| Regra | Valor |
|---|---|
| Proporção | Quadrado exato (o Roblox pede no mínimo 512x512). |
| Tamanho que o jogador vê | Cerca de 150x150 em vários lugares (documentação oficial); às vezes menor. Detalhe com menos de 4% da largura some. |
| Área segura | O sujeito e o rosto ficam dentro dos 80% centrais. Os cantos podem ser arredondados ou cortados pela interface. |
| Fundo da página | O ícone aparece em página clara e em página escura: ele precisa de uma borda de contraste com os dois (fundo saturado ou escuro, sujeito claro, ou contorno). |

## 2. Conteúdo

**I1. Um sujeito, em close, ocupando de 50% a 80% da altura.**
O formato mais comum nos 100 primeiros ícones é um rosto ou um personagem em close (cerca de 18 rostos em close, e a maioria dos outros também com um sujeito único grande): o pet de biscoito com olhos enormes (Adopt Me), o alce-monstro com olhos brancos em fundo preto (99 Nights), a cabeça de noob com venda (Jujutsu Shenanigans), o alienígena espiando por cima da cerca (Road to Area 51).
- Prompt: `square game icon, extreme close-up of <personagem>, face filling most of the frame, centered`

**I2. Olhos e expressão exagerados.**
Olhos grandes e brilhantes nos fofos; olhos brancos ou vermelhos brilhando nos de terror e de luta; boca aberta, sorriso enorme, grito.
- Prompt: `huge expressive eyes, exaggerated emotion, readable at small size`

**I3. Fundo simples e de cor forte.**
Cor lisa ou gradiente simples que contrasta com o sujeito: preto para terror, azul céu para casual, vermelho para ação, ciano brilhante para raridade. Nada de cena ampla com muitos elementos.
- Prompt: `simple solid <cor> background, strong contrast with the subject`

**I4. Mesmo personagem e mesma paleta da thumbnail.**
O ícone e a thumbnail são a mesma marca (vários do topo usam o mesmo personagem nos dois). Quem viu o ícone reconhece a thumbnail.

**I5. Ícone não é thumbnail encolhida (regra do usuário).**
Ao adaptar uma cena 16:9 para quadrado: recriar a composição no quadrado, sujeito exatamente no centro, sem esticar, completando o fundo de forma coerente com o original.

## 3. Texto no ícone

- A maioria não tem texto além do logo. Logo pequeno na parte de baixo (até 25% da altura), quando a marca já é conhecida.
- Jogo novo: o logo a 150 px quase não se lê, então o desenho precisa funcionar sozinho.
- Os contadores "24 HOURS" com ampulheta (13 dos 100 primeiros ícones) são uma tática de véspera de atualização para quem já conhece o jogo. São colocados por cima na pós e removidos depois. O modelo **não** gera isso; esses ícones estão marcados `exclude_from_training` na biblioteca.
- O modelo gera o ícone **sem texto**; texto, logo e contador entram na pós.
- Prompt: `no text, no letters, no logo`

## 4. Fórmulas por gênero (vistas no topo)

| Gênero | Fórmula | Prompt |
|---|---|---|
| Pet / fofo | Rosto do pet em close, olhos enormes e brilhantes, fundo pastel ou céu | `adorable pet face close-up, huge glossy eyes, soft pastel background` |
| Terror | Rosto do monstro em close, olhos brancos ou vermelhos, fundo preto | `creepy monster face close-up, glowing white eyes, pitch black background` |
| Luta / anime | Personagem com aura de energia e olhos brilhando | `character with glowing eyes and energy aura, dark background, dramatic rim light` |
| Simulador | Avatar pequeno com item ou criatura gigante e raridade brilhando | `small Roblox avatar next to a giant glowing rare creature, saturated colors` |
| Veículos | O carro de frente ou em 3/4 sobre fundo liso de cor forte | `supercar three-quarter view on a solid red background, studio lighting` |
| Roleplay | Avatar estiloso sorrindo, às vezes com bebê ou família | `stylish smiling Roblox avatar close-up, warm soft light` |
| Tiro / duelo | Arma icônica ou duelo "VS" em diagonal, cores opostas | `two weapons on a diagonal split, cyan versus red` |

## 5. Checklist

- [ ] Quadrado, 512x512 ou 1024x1024, nítido.
- [ ] A 150x150 o sujeito e a emoção se leem; a 64x64 a silhueta ainda é reconhecível.
- [ ] Um sujeito só, centralizado, de 50% a 80% da altura.
- [ ] Fundo simples com contraste forte; funciona em página clara e escura.
- [ ] Sem texto gerado pelo modelo.
- [ ] Combina com a thumbnail (mesmo personagem ou paleta).
- [ ] Sem defeitos de IA e sem conteúdo proibido (ver `ctr_baixo.md`).
