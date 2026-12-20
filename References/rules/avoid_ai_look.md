# Evitar a cara de IA

Base: as 11 imagens de `Thumbnail\ClearlyAI\` (análise de cada uma em `References\ai_defects\`), as imagens com visual de IA do conjunto de contraste (`research/analise_visual.md`, seção 6) e as críticas do público às ferramentas de thumbnail por IA no DevForum (`research/fontes.md`). Uma das imagens da pasta mostra **3,25% de CTR**, abaixo da meta do usuário.

Uso duplo:
- **No prompt:** a linha `Prompt` vai no positivo e a `Negativo` no prompt negativo.
- **Na revisão:** cada regra tem um **Teste** para conferir a imagem gerada. Se falhar em qualquer teste das seções 1 e 2, a imagem é refeita ou corrigida antes de entregar.

---

## 1. Personagens (o erro mais frequente: 9 de 11 imagens)

**V1. Avatar com proporção de Roblox.**
Cabeça cilíndrica ou cúbica arredondada, tronco retangular, braços e pernas de bloco. Nada de cintura fina, ombros humanos, pescoço comprido ou tênis gigante e arredondado.
- Teste: o corpo se divide claramente em cabeça, tronco, 2 braços e 2 pernas de bloco?
- Prompt: `authentic Roblox avatar proportions, blocky R15 body, cylindrical head, rectangular torso, block arms and legs`
- Negativo: `human proportions, slim waist, realistic body, oversized sneakers`

**V2. Mãos de bloco, sem dedos.**
Mão de avatar Roblox é um bloco (ou uma mão simples arredondada). Dedos separados, "V" de vitória e mãos que se fundem com o objeto são a marca mais clara de IA.
- Teste: as mãos são blocos nítidos e cada mão segura o objeto de forma visível?
- Prompt: `simple blocky Roblox hands clearly gripping the object`
- Negativo: `fingers, extra fingers, melted hands, hands merging with objects`

**V3. Rosto de decalque do Roblox.**
Olhos e boca desenhados de forma simples sobre a cabeça (como o rosto padrão ou um rosto do catálogo). A emoção vem do formato dos olhos e da boca, não de rugas, sardas, linhas de riso, dentes modelados e sobrancelhas esculpidas.
- Teste: o rosto parece um decalque plano ou uma cara de desenho animado 3D?
- Prompt: `classic Roblox decal face, simple expressive eyes and mouth`
- Negativo: `wrinkles, freckles, laugh lines, sculpted eyebrows, detailed teeth, realistic face, Pixar face`

**V4. Cabelo e acessórios como malhas do Roblox.**
O Bacon Hair é uma malha de cabelo de poucos volumes (não fios); o Noob é careca e amarelo. Use os renders de `knowledge/avatars/` como referência visual.
- Teste: o cabelo é feito de poucos volumes lisos, como um acessório do catálogo?
- Prompt: `Roblox hair accessory mesh, smooth chunky hair shapes` (+ imagem de referência do avatar)
- Negativo: `realistic hair strands, flowing hair, anime spiky hair`

**V5. Roupa lisa.**
Camisa e calça do Roblox são texturas planas. A calça do Bacon Hair não tem purpurina; a camisa não tem dobras de tecido realistas.
- Negativo: `glitter texture, noisy fabric, realistic cloth folds`

**V6. Sem personagens de outras marcas.**
Personagens de anime, de filmes ou de outros jogos copiados (vistos nas imagens de IA) trazem risco de direitos autorais e de moderação.
- Negativo: `copyrighted characters, anime characters from other franchises`

## 2. Coerência da cena

**V7. Um único nível de realismo.**
Não misturar sushi fotorrealista com avatar de bloco, escamas realistas com pirâmide de plástico, lava de simulação com blocos de brinquedo, adesivo 2D com cena 3D.
- Teste: todos os objetos parecem do mesmo jogo e do mesmo render?
- Prompt: `consistent stylized Roblox 3D render, every object in the same low-detail toy style`
- Negativo: `photorealistic objects, mixed art styles, 2D sticker on 3D scene, photo background bokeh`

**V8. Blocos do Roblox, não LEGO.**
Os blocos do Roblox são lisos ou com a textura de pinos quadrados do Studio; pinos redondos de LEGO em tudo denunciam IA (e outra marca).
- Teste: há pinos redondos de LEGO nas peças ou no chão?
- Prompt: `smooth Roblox parts, Roblox studio baseplate texture`
- Negativo: `LEGO bricks, round studs, lego`

**V9. Uma direção de luz.**
Sombras e brilhos coerentes com uma fonte principal (o sol do alto à esquerda, ou a fonte de luz da cena). Nada de contorno brilhante em volta de tudo sem motivo.
- Teste: as sombras de contato existem e vão todas para o mesmo lado?
- Prompt: `single consistent light direction, soft contact shadows`
- Negativo: `inconsistent lighting, random glow outlines, glow everywhere`

**V10. Perspectiva e geometria corretas.**
Esteiras, trilhos, paredes e plataformas não derretem no chão nem mudam de perspectiva no meio. Objetos iguais (pepitas, moedas, blocos) têm o mesmo formato.
- Teste: siga cada linha reta da cena com o olho: ela continua reta?
- Negativo: `warped geometry, melting objects, broken perspective, smeared edges`

**V11. Efeitos com causa.**
Raio, fogo, brilho e partículas só onde a ação acontece (o impacto, a raridade, o poder). Comida brilhando com anel mágico e raios em todo canto são ruído.
- Teste: cada efeito aponta para a ação ou para o alvo?
- Negativo: `excessive effects, random lightning, sparkles everywhere, overprocessed glow`

**V12. Detalhe com sentido.**
Nada de símbolos aleatórios (radioativo numa picareta), peças sem função, fundos com blocos aleatórios e borrados, objetos copiados e colados.
- Negativo: `nonsense details, random symbols, repeated copy-pasted objects, blurry random background`

## 3. Conceito

**V13. Uma ideia que só aquele jogo tem.**
As imagens de IA da pasta mostram mashups sem sentido (cobra-caveira com fones numa pirâmide), cenas genéricas que servem para qualquer jogo (personagem + baú de tesouro) e dois painéis sem relação. O checklist do usuário exige **no mínimo 3 coisas que se faz no jogo** na thumbnail.
- Teste: dá para listar 3 ações do jogo que aparecem na imagem?

**V14. Personagem fazendo algo.**
Thumbnail sem avatar e sem ação (só objetos, só título) foi o padrão das imagens de "tycoon" com cara de IA.
- Teste: existe um avatar Roblox fazendo uma ação do jogo?

**V15. Estilo Roblox, não anúncio de jogo de celular.**
Pintura 2D brilhante estilo jogo de estratégia mobile denuncia IA genérica.
- Negativo: `mobile game ad style, clash of clans style, generic 2D game art`

## 4. Texto

**V16. O modelo não escreve texto.**
Texto gerado por IA sai torto, com letras grudadas ("RANKSSS"), números cortados e borrados, fontes diferentes na mesma imagem. Texto, números e logo entram na pós, em camada separada.
- Teste: há qualquer letra ou número gerado pelo modelo?
- Negativo: `text, letters, numbers, words, watermark, logo, garbled text`

**V17. Nada de logo do Roblox nem frase de clickbait.**
"YOU WON'T BELIEVE THIS!" e o logo oficial do Roblox no canto são marcas de thumbnail genérica (e o logo é marca de terceiro).

## 5. Acabamento

**V18. Sem brilho de plástico uniforme.**
Tudo com o mesmo brilho liso e saturado, sem textura nem variação, é o "visual de IA" mais citado. Use materiais do Roblox (plástico liso fosco, neon só onde brilha, madeira e metal simples) com luz suave e sombras de contato.
- Negativo: `plastic over-smooth shading, waxy, airbrushed, overly glossy`

**V19. Nitidez real.**
Bordas firmes no sujeito; nada de bordas "moles" ou borradas onde objetos se encontram.
- Negativo: `mushy edges, smeared details, soft blurry outlines`

---

## Checklist de revisão (rápido)

- [ ] Avatares com proporção, mãos, rosto, cabelo e roupa de Roblox (V1 a V5).
- [ ] Nenhum personagem de outra marca (V6).
- [ ] Um único nível de realismo; blocos de Roblox, não LEGO (V7, V8).
- [ ] Uma direção de luz; geometria e perspectiva corretas (V9, V10).
- [ ] Efeitos só na ação; nenhum detalhe sem sentido (V11, V12).
- [ ] 3 coisas do jogo na imagem; avatar fazendo algo (V13, V14).
- [ ] Nenhum texto gerado pelo modelo (V16).

## Bloco negativo padrão contra cara de IA

```
fingers, extra fingers, melted hands, human proportions, realistic face, wrinkles, freckles, sculpted eyebrows,
realistic hair strands, glitter texture, LEGO bricks, round studs, photorealistic objects, mixed art styles,
2D sticker on 3D scene, inconsistent lighting, glow everywhere, warped geometry, melting objects, nonsense details,
random symbols, mobile game ad style, garbled text, text, watermark, plastic over-smooth shading, mushy edges
```
