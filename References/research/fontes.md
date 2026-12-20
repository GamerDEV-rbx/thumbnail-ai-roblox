# Fontes da pesquisa (coletadas em 18/12/2026)

Cada fonte tem o link, o que ela diz de concreto e o quanto dá para confiar nela.
Regra deste projeto: **o CTR real dos jogos não é público.** Nenhum número de CTR aqui foi inventado; os que aparecem vêm das fontes citadas, com o contexto (anúncio, sponsor, Home).

## 1. Sites citados pelo usuário

### "Holy Mons" / "Rolimãos" = Rolimons
- Site: https://www.rolimons.com/games
- API pública (não documentada) usada na coleta: https://api.rolimons.com/games/v1/gamelist
  - Formato: `{"game_count": N, "games": {"<place_id>": [nome, jogadores_agora, url_do_icone]}}`.
  - Em 18/12/2026: 8.249 jogos rastreados; 1.081 com 1.000 ou mais jogadores simultâneos.
- Apresentação do Rolimons Game Analytics no DevForum: https://devforum.roblox.com/t/rolimons-game-analytics-free-statistics-for-roblox-games/491663
- Confiança: alta para jogadores simultâneos (é o mesmo número que o Roblox mostra). Não tem CTR.

### "VisiBees" = muito provavelmente **VizzBees**
- Post oficial no DevForum: https://devforum.roblox.com/t/vizzbees-high-ctr-thumbnails-using-ai/4631505
- Site: https://vizzbees.com/ (devolveu HTTP 429 nas duas tentativas de leitura; as informações abaixo vêm do post)
- O que é: um **gerador de thumbnails (16:9) e ícones (512x512) de Roblox por IA**, pago por créditos (grátis 3 créditos; US$ 9,99, 19,99 e 79,99 por mês). Ou seja, é um concorrente direto do que este projeto faz, não um site de análise.
- O nome tem "High CTR", mas o post **não mostra nenhum dado de CTR**, não diz que modelo usa e não diz que analisa jogos de sucesso. Nenhuma resposta no tópico relatou CTR obtido com a ferramenta.
- Críticas no tópico: preço alto do plano maior e defeitos típicos de IA que um artista humano evita. Isso vira regra aqui: o resultado não pode ter cara de IA (mãos, texto, rostos e logos deformados).
- Ferramentas parecidas, para comparar: RoVisuals (https://devforum.roblox.com/t/rovisuals-high-ctr-thumbnails-game-icons-more-using-ai/4346638), ForgeGUI (https://devforum.roblox.com/t/forgegui-high-ctr-roblox-game-icon-gfxs-thumbnails-more-using-ai/4599957), RBLX/ai (https://devforum.roblox.com/t/rblxai-elevate-your-game-with-ai-generated-icons-and-thumbnails/2974290).
- Confiança da identificação: alta pelo som do nome e pelo assunto (thumbnails de Roblox). Se o usuário pensava num site que **analisa** jogos, os equivalentes reais são Rolimons, RoMonitor Stats e Rotrends (abaixo).

### Sites de análise equivalentes
- RoMonitor Stats (estatísticas por jogo, extensão do Chrome): https://romonitorstats.com
- Rotrends (tendências da plataforma, gêneros, palavras-chave): https://devforum.roblox.com/t/rotrends-%E2%80%93-research-whats-trending-on-roblox/3471292
- Nenhum dos três publica CTR. Todos medem popularidade (jogadores, visitas, favoritos).

## 2. Documentação oficial do Roblox

| Fonte | O que diz de concreto |
|---|---|
| Thumbnails: https://create.roblox.com/docs/production/promotion/thumbnails | 16:9, ideal 1920x1080; até 10 imagens/vídeos por jogo; personalização precisa de 2 a 5 thumbnails ativas; métrica é o **qPTR** (jogadas qualificadas / impressões na Home); média de **+8,5% de qPTR** nos testes, alguns jogos **+50%**; não pôr nada essencial na borda de baixo (a contagem de jogadores cobre); cor e tema dizem o tom (cores vivas para comédia, paleta escura para terror). |
| Thumbnails promocionais: https://create.roblox.com/docs/production/promotion/promotional-thumbnails | Texto "com moderação", só para descrever a jogabilidade; proibido anúncio e promessa ("50% off", "Free UGC!"); evitar imagem ambígua; até 3 MB para a personalização. |
| Ícones: https://create.roblox.com/docs/production/publishing/experience-icons | Quadrado, mínimo 512x512; o ícone é reduzido para **cerca de 150x150** em vários lugares, então tem que ser testado pequeno; cores vivas para fantasia, cores apagadas para clima sombrio, contraste forte para terror; nada ambíguo. |
| Discovery: https://create.roblox.com/docs/discovery | O sinal mais importante do "Recomendado para você" é a **taxa de jogar depois de ver (play-through rate)**; sair rápido na primeira jogada é sinal negativo; thumbnail ou metadados muito diferentes do jogo **reduzem a exposição**; sem thumbnail própria o jogo não recebe impressões na Home. A página não cita CTR. |
| 5 dicas da equipe do Roblox: https://devforum.roblox.com/t/5-tips-from-roblox-staff-to-get-the-most-out-of-thumbnail-personalization/3471689 | Mais de 8.000 jogos usam a personalização; ganho médio de **+12% relativo no qPTR**, até **+56%**; esperar 7 dias entre mudanças; manter até 5 thumbnails ativas; **não testar thumbnails parecidas demais** (variar jogabilidade, personagens, cenários, motivação do jogador); nada de clickbait. |
| qPTR e benchmarks: https://devforum.roblox.com/t/analytics-recommendations-qualified-play-through-rate-and-similar-experiences-benchmarks/3075185 | Define qPTR por sessão (jogadas qualificadas / impressões na Home) e por usuário único. |
| Newsroom, junho de 2026: https://about.roblox.com/newsroom/2026/06/optimizing-discovery-great-games-reach-millions-players-roblox | O Roblox está quebrando o qPTR em sinais mais finos (jogar depois de ver, qualidade da sessão e gasto, medidos separados). |

**Conclusão importante:** o painel do Roblox para a Home mostra impressões, jogadas qualificadas e qPTR, **não CTR**. CTR aparece no Ads Manager (anúncios e sponsors). Para o algoritmo, uma thumbnail que gera clique mas não gera jogo bom piora a exposição.

## 3. Dados da comunidade (anedóticos, sem controle)

| Fonte | Dado |
|---|---|
| https://devforum.roblox.com/t/home-thumbnail-impressions-jumped-70x-after-changing-thumbnails-qualified-play-through-rate-fell-to-003/4935276 | Trocar 4 de 5 thumbnails fez as impressões na Home subirem cerca de 70 vezes, mas o qPTR caiu de 1,4% para 0,03%. As mesmas imagens fazem **cerca de 3% de CTR em anúncios**. Lição: impressão e clique não bastam, a imagem precisa trazer o público certo. |
| https://devforum.roblox.com/t/opinion-on-my-two-thumbnails-one-gets-a-much-higher-ctr/1016272 | Ícone desenhado à mão, colorido e simples: **cerca de 0,3% de CTR**; ícone GFX genérico, luz apagada, detalhe concentrado num ponto só: **cerca de 0,1%**, em mais de 5 anúncios. Lição: genérico perde para algo que se destaca, mesmo mais simples. |
| https://devforum.roblox.com/t/how-can-i-achieve-good-ctr/2176767 | Anúncios de 0,16% a 0,48%, sponsor 0,165%. O autor nota que a **contagem de jogadores** exibida pesa no clique (prova social), e o desenvolvedor não controla isso. |
| https://devforum.roblox.com/t/creating-a-proper-roblox-icon-a-guide-based-on-my-preliminary-research/1774810 | Ícone de cores quentes e pouco contraste sumiu no fundo claro da página: **0,007% de CTR**. Recomenda cores complementares e contraste com o fundo da página. Cita 1% como "ok" e 1,5 a 2% como "bom" (sem fonte). |
| https://devforum.roblox.com/t/whats-a-good-ctr-for-sponsorshelp-needed/1803879 e https://devforum.roblox.com/t/what-is-a-good-ctr-score-in-roblox/1725447 | Sponsors: média citada de 0,3 a 0,4%; anúncios: 1,2 a 1,6% de média e 2% como bom. Tudo opinião de usuários. |

**Sobre a meta de 6% a 17% de CTR:** não encontrei nenhuma fonte pública que mostre valores assim como comuns. O maior número documentado nas fontes acima é cerca de 3% em anúncios. Isso não quer dizer que a meta é impossível (CTR na Home, no detalhe do jogo e em anúncio são medidas diferentes, e o usuário pode estar vendo outra métrica), mas quer dizer que **ninguém aqui pode prometer um número**. O que a ferramenta faz é aplicar tudo o que as fontes e os jogos do topo mostram e gerar variações diferentes para o teste de thumbnails do próprio Roblox medir.

## 4. Artigos sem dados (lidos e descartados como prova)

- https://rowatcher.com/news/roblox-thumbnail-a-b-testing-what-the-data-actually-shows : apesar do título, não traz nenhum teste real; os números (12% contra 8% de CTR etc.) são hipotéticos. A única ideia útil: a thumbnail deve bater com os primeiros minutos do jogo.
- https://rowatcher.com/news/your-roblox-game-icon-is-losing-you-players-before-they-click : afirma que rostos com emoção forte vencem rostos neutros e que trocar o ícone muda o CTR em 30 a 50%, sem citar fonte. Usado só como hipótese, conferida contra os ícones reais do topo (ver `analise_visual.md`).

## 5. Endpoints públicos usados na coleta (sem login, sem dados pessoais)

| Endpoint | Uso |
|---|---|
| `https://api.rolimons.com/games/v1/gamelist` | Ranking por jogadores simultâneos (fonte principal do ranking) |
| `https://apis.roblox.com/explore-api/v1/get-sorts?sessionId=<uuid aleatório>` | Listas da Home para visitante: Top Playing Now, Top Trending, Up-and-Coming, Fun with Friends, Top Revisited |
| `https://apis.roblox.com/universes/v1/places/{placeId}/universe` | Place para universe (limite de cerca de 1 pedido por segundo) |
| `https://games.roblox.com/v1/games?universeIds=` | Nome, descrição, gênero (genre_l1 e genre_l2), jogadores, visitas, favoritos (lotes de 50) |
| `https://games.roblox.com/v1/games/votes?universeIds=` | Likes e dislikes |
| `https://thumbnails.roblox.com/v1/games/icons?size=512x512&format=Png` | Ícone no maior tamanho (512x512) |
| `https://thumbnails.roblox.com/v1/games/multiget/thumbnails?size=768x432&format=Png` | Thumbnails no maior tamanho que a API oferece (768x432) |
