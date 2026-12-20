# CTR baixo: o que derruba uma thumbnail ou um ícone

Base: os 100 jogos de contraste (ativos, mas com 15 a 150 jogadores), as poucas thumbnails fracas que sobrevivem no topo só pela marca, a documentação do Roblox e os testes do DevForum (ver `research/analise_visual.md` e `research/fontes.md`). Regras do usuário marcadas com **(regra do usuário)**. Para o visual de IA em detalhe, ver também `avoid_ai_look.md`.

Cada regra tem um **Teste** (como achar o erro na imagem pronta) e um **Negativo** (trecho em inglês para o prompt negativo ou para a revisão automática).

---

**B1. Cara de imagem feita por IA.**
O erro mais visível no conjunto de contraste: render "realista" genérico, pele e plástico lisos demais, luz bonita mas sem fonte, detalhes sem sentido, personagens que não são avatares Roblox, mãos e armas derretidas, letras falsas. Também foi a principal crítica do público às ferramentas de thumbnail por IA no DevForum.
- Teste: algum detalhe não faz sentido quando você olha de perto? O personagem parece Roblox?
- Negativo: `photorealistic humans, realistic skin, plastic over-smooth shading, melted hands, extra fingers, warped weapons, garbled text, fake letters, nonsense details, inconsistent lighting, AI-generated look`

**B2. Nenhum sujeito domina.**
Vários elementos do mesmo tamanho, personagem pequeno numa paisagem grande, foco espalhado.
- Teste: a 384x216 você não consegue dizer em 1 segundo o que é o assunto.
- Negativo: `tiny subject, cluttered composition, many equal-sized elements, no focal point, wide empty landscape`

**B3. Screenshot cru do jogo.**
Luz chapada do Studio, câmera na altura do jogador, interface do jogo (barra de itens, cronômetro, botões) na imagem, cores apagadas. No topo só aparece em marcas antigas que vivem do nome.
- Negativo: `raw gameplay screenshot, flat default lighting, game UI, hotbar, HUD, timer, low saturation`

**B4. Texto demais.**
Listas de recursos ("RECORD SONGS / GAIN FANS / EARN MONEY"), frases longas, nome do jogo com subtítulo e número de versão, tabela de interface. No topo, as frases têm de 1 a 4 palavras e quase metade não tem texto.
- Teste: mais de 4 palavras além do logo, ou alguma letra menor que 8% da altura da imagem.
- Negativo: `paragraphs of text, feature lists, small text, subtitles, interface tables`

**B5. Sujeito ambíguo ou fora do Roblox.**
Foto real de objeto em fundo branco, mapa abstrato, arte que não diz que jogo é. A documentação do Roblox pede para evitar imagens ambíguas.
- Negativo: `real-life photo, stock photo, abstract image, unrelated object, non-Roblox art style`

**B6. Paisagem apagada ou escura sem ponto de luz.**
Névoa cinza, pôr do sol lavado, cena escura em que nada se destaca (fora do terror, e mesmo no terror sem foco de luz).
- Negativo: `washed out, hazy, desaturated grey, muddy colors, dark without a focal light`

**B7. Genérico: igual a todos os outros.**
Repetir a fórmula do momento (Bacon Hair + "SECRET" + "$/s" + rastro de arco-íris) sem nada específico do jogo. O conjunto de contraste está cheio de imagens bem feitas assim. No DevForum, um ícone GFX genérico teve cerca de 0,1% de CTR contra cerca de 0,3% de um desenho simples mas diferente.
- Teste: tampe o logo. Dá para saber qual é o jogo e o que ele tem de único?
- Negativo: `generic template thumbnail, nothing specific to the game`

**B8. Promessa falsa ou clickbait (regra do usuário: nunca anunciar o que não existe).**
O Roblox reduz a exposição de jogos com thumbnail diferente do jogo e mede se o jogador fica depois de entrar (qPTR). No DevForum, uma troca de thumbnails fez as impressões subirem cerca de 70 vezes e o qPTR cair de 1,4% para 0,03%.
- Teste: cada coisa mostrada existe no jogo hoje?

**B9. Conteúdo que o Roblox proíbe ou restringe.**
Para público amplo: sangue, ferimentos, personagem desfigurado e horrível, arma de fogo apontada para quem olha ou para outro personagem, mira de arma de fogo, vaso sanitário e excrementos, jogos de azar em uso, armas perto de escolas e hospitais. Textos de anúncio e promessa: "50% off", "Free UGC!", "CLAIM FREE". Jogos com classificação de maturidade mais alta têm mais liberdade, mas a regra de promessa vale para todos.
- Negativo: `blood, gore, open wounds, gun pointed at the viewer, gun crosshair, toilet, gambling, slot machine, "free UGC" text`

**B10. Cópia de outro jogo ou de marca.**
Logo, personagem ou layout de outro jogo copiado um para um, ou marcas reais (YouTube, apps). Referência inspira, não é clonada **(regra do usuário: nada de "copy cat")**.
- Negativo: `other games' logos, real brand logos, copyrighted characters`

**B11. Formato e qualidade técnica errados.**
Proporção diferente de 16:9 (o Roblox estica), baixa resolução, borrão, compressão visível, bordas pretas.
- Negativo: `blurry, low resolution, jpeg artifacts, stretched, letterbox bars`

**B12. Ícone que é a thumbnail encolhida.**
Cena larga, vários personagens e texto pequeno num quadrado de 150 px. Ver `icon.md`.
- Negativo (ícone): `wide scene, many characters, small text, busy background`

**B13. Faixa de baixo ocupada.**
Texto ou rosto na faixa de baixo da thumbnail, onde o Roblox mostra a contagem de jogadores em alguns lugares.

---

## Bloco de prompt negativo padrão

```
photorealistic humans, realistic skin, plastic over-smooth shading, melted hands, extra fingers, warped weapons,
garbled text, fake letters, any text, watermark, logo, nonsense details, inconsistent lighting, tiny subject,
cluttered composition, no focal point, raw gameplay screenshot, game UI, hotbar, washed out, muddy colors,
blurry, low resolution, jpeg artifacts, blood, gore, gun pointed at the viewer, crosshair
```
