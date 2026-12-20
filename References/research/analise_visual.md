# Análise visual: o que os jogos do topo fazem (18/12/2026)

## Método

- **Ranking:** jogadores simultâneos (CCU) no momento da coleta, a partir da lista do Rolimons e confirmados pela API do Roblox. Detalhes em `ranking.md` e `fontes.md`.
- **Olhado imagem por imagem:** as primeiras thumbnails dos 96 jogos mais jogados e os ícones dos 100 mais jogados, nas folhas de contato no tamanho real de exibição (`contact_sheets/`). Cada uma recebeu uma descrição em inglês (`caption`, com `caption_source: "claude-visual-review"`) e tags.
- **Medido por script:** brilho, contraste, cores, detalhe e posição do detalhe de todas as imagens coletadas (`metricas_visuais.md`, gerado por `tools/analyze_library.py`).
- **Contraste:** 100 jogos ativos (atualizados nos últimos 120 dias, criados nos últimos 2 anos) que estão entre 15 e 150 jogadores, sorteados da lista do Rolimons (seção 6).
- **Limite honesto:** popularidade não é CTR. Um jogo grande pode ter uma thumbnail fraca e viver da marca. Por isso as regras pesam mais o que **se repete** entre muitos jogos do topo do que o que um jogo isolado faz.

## 1. Resumo em 10 linhas

1. **Conceito vence estatística de pixel.** Entre o top 100 e as posições 500 a 900, as medianas de brilho, contraste, saturação e detalhe são praticamente iguais (thumbnail: brilho 124 contra 120, colorfulness 86 contra 81). Todo o topo já é bem acabado; o que separa é a **ideia** da imagem.
2. **Um sujeito dominante e uma ação** em praticamente todas. As exceções (só logo, mapa aéreo, screenshot cru) são marcas antigas que vivem do nome.
3. **Momento de pico congelado** (impacto, salto, batida, captura) em cerca de 20 de 96; quase nenhuma mostra pose parada.
4. **Contraste de escala** (gigante contra pequeno) em cerca de 14 de 96, e é o formato padrão do terror.
5. **Emoção legível:** cerca de 15 de 96 thumbnails têm rosto com expressão exagerada; nos ícones, o close de rosto é o formato mais frequente.
6. **Texto é pouco:** 41 de 96 thumbnails não têm texto nenhum; 27 têm só o logo; as frases têm de 1 a 4 palavras.
7. **Céu azul e luz de dia** dominam (azul é a cor principal mais comum); cerca de 18 de 96 são escuras, quase todas de terror.
8. **Gramática de gênero forte:** simulador = número de dinheiro por segundo + raridade + item gigante; terror = monstro atrás de avatar distraído; roleplay = família e situação engraçada; anime = transformação e aura.
9. **Sazonalidade:** cerca de 16 de 96 thumbnails e 16 de 100 ícones estavam com tema de Natal. Os jogos do topo trocam a arte a cada evento.
10. **Ícones:** um sujeito em close sobre fundo simples; 13 dos 100 primeiros estavam cobertos por um contador "24 HOURS" de véspera de atualização (tática para quem já joga, não para aquisição).

## 2. Thumbnails do topo: contagem nas 96 primeiras

| Característica | Quantas (de 96) | Exemplos (posição) |
|---|---|---|
| Personagem ou criatura como sujeito | cerca de 83 | quase todas |
| Sem texto nenhum | 41 | 8 RIVALS, 10 99 Nights, 19 Fish It!, 29, 38 |
| Só o logo como texto | 27 | 3 Adopt Me!, 4 MM2, 7 Blox Fruits, 12 Fisch |
| Frase ou número de gancho | cerca de 20 | 1 "AWAKEN YOUR POWER!", 5 "$89,121$p/s", 36 "1 in 834,821,999", 59 "BEFORE / AFTER", 84 "100% MURDERER" |
| Momento de pico / impacto congelado | cerca de 20 | 19 baleia saindo da água, 41 soco de biscoito, 74 moto caindo, 93 moto capotando |
| Rosto com emoção exagerada | cerca de 15 | 2 "!!", 30 nojo, 36 choque, 38 pavor, 84 sorriso convencido |
| Contraste de escala | cerca de 14 | 5 T-rex e ovo, 8 RIVALS, 12 peixe gigante, 55, 85 |
| Terror / monstro | cerca de 13 | 10, 15, 25, 38, 45, 57, 65, 85 |
| Tema de Natal / inverno | cerca de 16 | 3, 6, 12, 17, 18, 19, 35, 41, 62, 96 |
| Primeira pessoa ou por cima do ombro | cerca de 10 | 9, 11, 15, 40, 54, 74, 83, 91, 92 |
| Grupo (3 ou mais personagens) | cerca de 11 | 3, 4, 6, 50, 67, 75 |
| Ilustração 2D / anime | cerca de 9 | 1, 7, 13, 14, 33, 61, 79, 95 |
| Seta, arco ou lupa apontando o alvo | cerca de 6 | 1, 5, 22, 54, 64, 68 |
| Split "VS" ou antes e depois | 3 | 21, 59, 95 |
| Screenshot cru, sem composição | cerca de 5 | 28, 39, 60, 78, 80 (todas de jogos já estabelecidos) |

Contagens feitas a olho nas folhas de contato; "cerca de" indica casos de fronteira.

## 3. Padrões que se repetem (com exemplos)

### Sujeito e história
- **Ameaça + vítima:** monstro enorme atrás de um avatar que dorme ou não viu (99 Nights: alce-monstro atrás do avatar dormindo na fogueira); avatar fugindo de algo gigante (85: sombra com garras sobre a jangada na cachoeira).
- **Item gigante + avatar pequeno:** ovo gigante levantado por um avatar com "!!" e seta vermelha (Steal An Egg); planta enorme e fazendeiro pequeno (Grow ... Offline).
- **Alvo distante com marcação:** fila de animais com marcas de distância e o alvo raro a "999m" (Snipe For Animals); lupa vermelha mostrando o inimigo numa janela com seta (sniper, 54).
- **Transformação:** antes e depois com seta (Anime Pixel Legends: lutador pequeno e a forma demônio gigante); piscina suja e limpa (Clean a Pool).
- **Humor físico:** soco que deforma a cara (41), mãe tapando o nariz (30), policial arrastando preso tonto (46).

### Cor e luz
- Céu azul saturado com nuvens brancas é o fundo padrão das cenas abertas. Grama verde saturada aparece nos simuladores e obbies.
- Sujeito quente contra fundo frio: avatar com roupa vermelha ou laranja sobre céu azul; RIVALS: personagem vermelho puro num quarto branco e cinza.
- Terror usa uma única fonte de luz (fogueira, faróis, lanterna) e deixa o resto escuro.
- Luz quente de interior em roleplay e Natal (lareira, luzinhas).

### Texto
- Quando há texto, ele é **o gancho**, não uma descrição: valor ("$997,151,167/s"), raridade ("SECRET", "1 in 834,821,999"), comparação ("VS", "BEFORE / AFTER"), ameaça ("LET ME IN").
- Fonte pesada, contorno grosso, amarelo ou branco, em cima ou num canto. Nunca na faixa de baixo.

### Estilo
- A maioria é render 3D estilo "GFX" de Roblox (avatares blocados, luz suave, contorno de luz, profundidade de campo).
- Jogos de anime usam ilustração 2D (Anime Pixel Legends, Blox Fruits, Attack on Titan Revolution, Anime Pixel Defense).
- Algumas marcas grandes usam arte autoral fora do padrão (Jujutsu Shenanigans em esboço de mangá preto e branco, Bee Swarm em desenho de giz de cera). Isso funciona para quem já é conhecido; para jogo novo é aposta arriscada.

## 4. Ícones do topo: contagem nos 100 primeiros

| Característica | Quantos (de 100) | Exemplos |
|---|---|---|
| Sujeito único grande / close | maioria | 3 pet de biscoito, 10 alce-monstro, 13 cabeça de noob, 15 alienígena, 45 sorriso macabro |
| Rosto em close | cerca de 18 | 3, 10, 15, 18, 25, 28, 45, 51, 69 |
| Logo do jogo visível | cerca de 30 | 2 Brookhaven, 3 Adopt Me!, 7 Blox Fruits, 12 Fisch |
| Contador de atualização ("24 HOURS") | 13 | 1, 9, 11, 22, 31, 38, 43, 49, 63, 65, 68, 91, 97 |
| Tema de Natal | cerca de 16 | 3, 5, 10, 12, 30, 35 |
| Fundo liso ou escuro (preto, vermelho, branco) | cerca de 9 | 4 MM2, 10, 13, 26, 40, 45, 66, 84, 92 |
| Mesmo personagem/arte da thumbnail | frequente | RIVALS, Fish It!, Hyper Realistic Ragdoll, Berry Avenue |

Leituras:
- O ícone funciona a 150 px porque tem **um** elemento grande, com contraste forte com o fundo.
- Os contadores "24 HOURS" escondem a arte com escurecimento e uma ampulheta branca. É tática de retenção de quem já joga; para um jogo novo, sem fila de espera, não faz sentido.
- Marcas consolidadas (MM2, Tower of Hell) usam só o logo; jogo novo não tem esse luxo.

## 5. Métricas (resumo de `metricas_visuais.md`)

Medianas das imagens coletadas (tier alto = 5.000 ou mais jogadores e aprovação de pelo menos 70%):

| Tipo | Tier | n | Brilho (0 a 255) | Contraste | Colorfulness | Fração fria das cores | Detalhe no centro |
|---|---|---|---|---|---|---|---|
| thumbnail | alto | 555 | 118,5 | 53,9 | 81,9 | 0,36 | 1,11 |
| thumbnail | medio | 610 | 120,8 | 54,9 | 83,0 | 0,33 | 1,09 |
| thumbnail | baixo (contraste) | 100 | 130,6 | 53,8 | 95,0 | 0,26 | 1,08 |
| ícone | alto | 290 | 117,2 | 62,2 | 89,4 | 0,41 | 1,10 |
| ícone | medio | 610 | 120,6 | 61,7 | 88,9 | 0,33 | 1,09 |
| ícone | baixo (contraste) | 100 | 125,7 | 61,2 | 101,9 | 0,31 | 1,04 |

Leitura honesta:
- **As diferenças são pequenas.** Brilho e saturação não separam quem performa de quem não performa. O conjunto de contraste é até mais claro e mais colorido, porque são quase todos simuladores recentes, que já seguem a mesma fórmula visual.
- Dois sinais fracos, mas coerentes com as regras: o topo tem **mais azul e ciano** (mais contraste quente contra frio) e concentra **um pouco mais de detalhe no centro** (sujeito no meio, bordas mais calmas).
- Conclusão: as regras de cor ajudam a não errar, mas quem decide é o **conceito** (seções 1 a 4) e a ausência dos erros da seção 6.

## 6. O que os jogos que não decolaram fazem de diferente

Amostra: 100 jogos sorteados da lista do Rolimons com 15 a 150 jogadores, atualizados nos últimos 120 dias e criados nos últimos 2 anos (ou seja, jogos que estão tentando e não decolaram). Revisadas a olho: as 48 primeiras thumbnails e os 40 primeiros ícones (`contact_sheets/baixo_thumbs.jpg` e `baixo_icons.jpg`).

**Achado principal: a maioria parece tão bem acabada quanto o topo.** Bacon Hair, "SECRET" em arco-íris, "$/s", animais de voxel, rastro de arco-íris, céu azul: a fórmula dos simuladores já é usada por todo mundo. Seguir a fórmula é o mínimo; não diferencia. O que diferencia é um conceito específico do jogo (o que só aquele jogo tem) executado com clareza.

Onde dá para ver erro (cerca de 1 em cada 3 da amostra):

| Erro | Exemplos na amostra |
|---|---|
| **Cara de IA**: render "realista" genérico, brilho plástico, detalhes sem sentido, personagens que não são Roblox | cavaleiro sombrio com espada vermelha; casal realista num carro ao pôr do sol; avatar numa nevasca fotorrealista; cobra roxa com olho de Hórus; soldado realista "Static! We're under fire!"; garota realista de maquiagem |
| **Texto demais**: listas de recursos, frases longas, interface inteira na imagem | "FLEET EMPIRE DISPATCH YOUR OWN LOADS!" com uma tabela ilegível; "Become a POP STAR" com quatro itens em bolhas; "PIXEL LINEAGE THE DAWN SAGA 5 NEW LANDS - LEVEL CAP 75" |
| **Sujeito ambíguo ou fora do Roblox** | foto real de uma semente de girassol em fundo branco; mapa de cima de uma cidade cinza; "FIND THE PIXEL" abstrato no espaço |
| **Paisagem apagada com sujeito minúsculo** | "Fast Lifting Simulator" com paisagem realista e personagem pequeno; caminhão militar numa paisagem enevoada |
| **Promessa proibida** | "CLAIM! FREE UGC" (a documentação do Roblox cita "Free UGC!" como texto proibido) |
| **Screenshot com interface do jogo** | cena com a barra de itens e o cronômetro do jogo na parte de baixo |
| **Ícone = thumbnail encolhida** | ícones com o mesmo quadro largo da thumbnail, texto pequeno e vários elementos que somem a 150 px |

Ressalva: esses jogos têm poucos jogadores por muitos motivos (jogo, retenção, sorte no algoritmo). A amostra mostra **o que evitar**, não prova que a thumbnail foi a causa.

## 7. O que isto muda nas regras

Tudo o que se repete acima virou regra verificável em `../rules/ctr_alto.md`, `../rules/ctr_baixo.md`, `../rules/thumbnail.md` e `../rules/icon.md`, com o trecho de prompt correspondente.
