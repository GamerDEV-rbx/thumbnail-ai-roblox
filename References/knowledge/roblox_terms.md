# Termos do Roblox (métricas, algoritmo e descoberta)

Para a IA reconhecer o vocabulário do usuário. Definições conferidas nas fontes de `../research/fontes.md` (dez/2026). Onde o Roblox não publica a fórmula, isso está dito.

## Métricas de aquisição (quem chega ao jogo)

| Termo | O que é | Onde aparece |
|---|---|---|
| **Impressions** (impressões) | Quantas vezes o ícone ou a thumbnail do jogo foi mostrado a alguém (Home, sorts, busca, anúncios). | Creator Dashboard (Acquisition, Home Recommendations) e Ads Manager |
| **CTR** (click-through rate) | Cliques divididos por impressões. Mostrado no **Ads Manager** para anúncios e sponsors. O painel da Home **não** mostra CTR; mostra qPTR. Benchmarks públicos são só relatos do DevForum (sponsor de 0,1% a 1%, anúncios até cerca de 3%). | Ads Manager |
| **Play-through rate (PTR)** | Taxa de pessoas que jogam depois de ver o jogo no "Recommended for You". É o sinal **mais importante** do algoritmo da Home, segundo a documentação de Discovery. | create.roblox.com/docs/discovery |
| **Qualified play-through rate (qPTR)** | Jogadas qualificadas (sessões que contam como jogo de verdade, não uma saída imediata) divididas pelas impressões da Home. Existe a versão por sessão e por usuário único. Métrica oficial da personalização de thumbnails. Em junho de 2026 o Roblox anunciou que está quebrando o qPTR em sinais mais finos (jogar depois de ver, qualidade da sessão e gasto, separados). | Creator Dashboard, tabela Thumbnail Performance |
| **First-play bounce rate** | Quantos saem rápido na primeira jogada. Sinal **negativo** do algoritmo. Thumbnail enganosa aumenta isso. | Documentação de Discovery |
| **Qualified play** | Uma jogada que passou do limite mínimo de engajamento (o Roblox não publica o limite exato). | Dashboard |

## Engajamento e retenção (quem fica)

| Termo | O que é |
|---|---|
| **Average playtime / Average session length** | Tempo médio por sessão (ou por jogada qualificada, na tabela de thumbnails: "Average Playtime, minutes per qualified play"). |
| **Playtime per user / Play days per user** | Tempo total e dias jogados por usuário; sinais do "Recommended for You" (calculados por usuário, não somados). |
| **D1 / D7 / D30 retention** | Fração dos jogadores novos de um dia que voltam 1, 7 ou 30 dias depois. Medida de quanto o jogo segura as pessoas. |
| **DAU / MAU** | Usuários ativos por dia / por mês. |
| **CCU** (concurrent users) | Jogadores simultâneos agora. É o número que o Rolimons e a página do jogo mostram; usamos como aproximação de popularidade (tier). |
| **Intentional co-play days** | Dias em que a pessoa voltou para jogar com amigos; sinal de recomendação. |
| **Visits** | Total de entradas desde sempre. Diz pouco sobre o momento atual. |
| **Favorites / Likes (aprovação)** | Favoritos e a razão likes / (likes + dislikes). Usamos aprovação mínima de 70% no tier alto. |

## Monetização

| Termo | O que é |
|---|---|
| **ARPDAU / ARPPU** | Receita média por usuário ativo no dia / por pagante. |
| **Spend days per user, Robux spent per user** | Sinais de monetização usados pelo "Recommended for You". |
| **Payer conversion** | Fração de jogadores que compram algo. |
| **Gamepass / Developer Product** | Compra única permanente / compra repetível (moedas, boosts). |

## Descoberta

| Termo | O que é |
|---|---|
| **Home / Recommended for You** | A página inicial; a principal fonte de jogadores novos. O algoritmo usa PTR, bounce, engajamento, retenção e gasto, **só de quem veio da Home**. |
| **Sorts** | As fileiras da Home e de Charts: Top Playing Now (por CCU), Top Trending, Up-and-Coming, Fun with Friends, Top Revisited etc. A coleta usa a API pública delas. |
| **Thumbnail personalization** | Com 2 a 5 thumbnails ativas, o Roblox mostra a mais relevante para cada grupo de usuários (multi-armed bandit, não A/B clássico) e mede qPTR por thumbnail. Ganho médio publicado: +8,5% (docs) e +12% (equipe, até +56%). Recomendação: esperar 7 dias entre mudanças e testar thumbnails **bem diferentes**. |
| **A/B test de thumbnail** | No Roblox, é feito pela personalização (acima) ou por anúncios com criativos diferentes no Ads Manager (onde há CTR). O modo A/B do app gera variações quase iguais, mudando 1 ou 2 detalhes, para subir nesse teste. |
| **Sponsor / Ads** | Anúncios pagos em Robux ou dinheiro; têm CTR e custo por clique. Jogadores vindos de anúncio não contam para os sinais da Home. |
| **Maturity / Content Maturity** | Classificação do jogo (Minimal, Mild, Moderate, Restricted); limita o que a thumbnail pode mostrar (sangue, armas apontadas etc.). |

## Gêneros (genre_l1 e genre_l2 da API)

Simulation (Tycoon, Incremental Simulator, Vehicle Sim, Physics Sim, Idle, Sandbox...), Obby & Platformer (Tower Obby, Runner...), Survival, Action, RPG, Roleplay & Avatar Sim, Shooter, Party & Casual, Sports & Racing, Strategy (Tower Defense), Adventure, Puzzle, Social, Entertainment.

## Gírias de desenvolvedor

| Termo | Significado |
|---|---|
| **Slop** | Jogo rápido de fazer que segue uma tendência ("Steal a ...", "Grow a ...", "+1 Speed", "Be a ...", "Build a ... Factory"). Foco deste projeto: os **bons** jogos desse tipo, recentes. |
| **Incremental / idle** | O número sobe sempre (dinheiro por segundo, "+1" por passo), com rebirths e ganhos offline. |
| **Rebirth** | Recomeçar do zero em troca de um multiplicador permanente. |
| **Tycoon** | Construir uma base/fábrica que gera dinheiro (droppers, esteiras, coletores). |
| **Brainrot** | Personagens meme absurdos (italian brainrot) que viraram itens colecionáveis em jogos como Steal a Brainrot. |
| **RNG** | Sorteio com raridades ("1 in 1,000,000"). |
| **Front page** | Estar nos sorts mais vistos da Home. |
