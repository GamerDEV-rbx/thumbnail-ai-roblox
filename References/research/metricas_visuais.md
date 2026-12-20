# Métricas visuais da biblioteca

Gerado por `tools/analyze_library.py`. Medianas por tipo e tier. Medidas feitas sem modelo de visão,
em uma cópia reduzida de cada imagem (160 px de largura).

| Medida | O que é |
|---|---|
| luma | brilho médio, 0 a 255 |
| contraste | desvio padrão do brilho |
| claros / escuros | % de pixels com brilho > 200 / < 50 |
| colorido | colorfulness de Hasler-Süsstrunk (acima de 80 é muito colorido) |
| saturados | fração de pixels com saturação >= 0,35 |
| quente / frio | fração dos pixels saturados em vermelho-amarelo / verde-ciano-azul-roxo |
| detalhe | densidade de bordas (quanto maior, mais poluída) |
| centro | detalhe no terço central dividido pelo detalhe da imagem toda |

| Tipo | Tier | n | luma | contraste | claros % | escuros % | colorido | saturados | quente | frio | detalhe | centro | cor principal mais comum |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| icon | alto | 290 | 117.2 | 62.15 | 13.4 | 18.35 | 89.35 | 0.52 | 0.46 | 0.41 | 30.5 | 1.1 | azul (130), vermelho (64), laranja (47), verde (13) |
| icon | baixo | 100 | 125.65 | 61.15 | 14.1 | 11.8 | 101.9 | 0.55 | 0.42 | 0.31 | 33.6 | 1.04 | azul (31), laranja (18), vermelho (15), verde (9) |
| icon | medio | 610 | 120.6 | 61.65 | 13.5 | 16.7 | 88.85 | 0.5 | 0.51 | 0.33 | 30.6 | 1.09 | azul (223), laranja (140), vermelho (134), verde (33) |
| thumbnail | alto | 555 | 118.5 | 53.9 | 9.5 | 14.3 | 81.9 | 0.52 | 0.45 | 0.36 | 33.7 | 1.11 | azul (220), laranja (127), vermelho (92), verde (36) |
| thumbnail | baixo | 100 | 130.55 | 53.75 | 13.35 | 7.25 | 95.0 | 0.57 | 0.48 | 0.26 | 35.5 | 1.08 | azul (27), laranja (22), vermelho (18), verde (12) |
| thumbnail | medio | 610 | 120.8 | 54.85 | 9.2 | 12.1 | 82.95 | 0.51 | 0.42 | 0.33 | 33.95 | 1.09 | azul (231), laranja (149), vermelho (99), verde (38) |

## thumbnail: por gênero (tiers alto e medio, gêneros com 8 ou mais imagens)

| Gênero | n | luma | colorido | contraste | detalhe | quente | cores principais |
|---|---|---|---|---|---|---|---|
| Simulation | 337 | 130.7 | 93.7 | 54.4 | 37.6 | 0.39 | azul (144), laranja (74), vermelho (46) |
| Survival | 175 | 90.7 | 65.0 | 50.8 | 28.1 | 0.65 | laranja (54), vermelho (47), azul (43) |
| Action | 141 | 120.5 | 77.9 | 56.7 | 31.9 | 0.47 | azul (52), vermelho (28), laranja (27) |
| Roleplay & Avatar Sim | 108 | 127.05 | 73.5 | 53.75 | 34.0 | 0.53 | azul (43), laranja (38), vermelho (14) |
| Obby & Platformer | 70 | 130.6 | 106.45 | 48.85 | 29.8 | 0.29 | azul (36), ciano (11), laranja (9) |
| Shooter | 62 | 101.0 | 55.5 | 52.25 | 29.0 | 0.48 | azul (26), laranja (18), vermelho (11) |
| Party & Casual | 56 | 128.8 | 98.25 | 57.65 | 39.45 | 0.46 | azul (22), laranja (13), vermelho (10) |
| RPG | 55 | 98.4 | 76.1 | 60.6 | 39.8 | 0.35 | azul (23), vermelho (12), laranja (7) |
| Adventure | 43 | 106.0 | 62.0 | 51.3 | 26.7 | 0.58 | laranja (12), azul (11), vermelho (8) |
| Sports & Racing | 42 | 108.9 | 89.15 | 56.55 | 36.05 | 0.25 | azul (22), verde (7), laranja (6) |
| Strategy | 34 | 111.55 | 83.05 | 56.85 | 40.65 | 0.32 | azul (15), laranja (9), vermelho (3) |
| Social | 13 | 124.3 | 64.8 | 47.3 | 33.2 | 0.38 | laranja (3), verde (3), azul (3) |
| Entertainment | 10 | 125.9 | 89.25 | 60.2 | 34.1 | 0.5 | laranja (4), azul (3), verde (1) |
| Puzzle | 10 | 154.3 | 65.75 | 57.85 | 32.55 | 0.25 | azul (3), amarelo (2), verde (1) |

## icon: por gênero (tiers alto e medio, gêneros com 8 ou mais imagens)

| Gênero | n | luma | colorido | contraste | detalhe | quente | cores principais |
|---|---|---|---|---|---|---|---|
| Simulation | 260 | 126.55 | 97.4 | 61.1 | 33.6 | 0.43 | azul (129), laranja (52), vermelho (35) |
| Survival | 133 | 91.9 | 74.7 | 60.2 | 25.9 | 0.71 | vermelho (43), azul (36), laranja (30) |
| Action | 109 | 118.2 | 90.6 | 64.3 | 29.8 | 0.49 | azul (44), laranja (24), vermelho (22) |
| Roleplay & Avatar Sim | 80 | 119.5 | 78.25 | 61.0 | 30.2 | 0.65 | azul (27), vermelho (24), laranja (21) |
| Obby & Platformer | 61 | 132.2 | 127.1 | 58.1 | 27.9 | 0.4 | azul (23), vermelho (12), ciano (9) |
| Party & Casual | 49 | 131.5 | 105.3 | 65.1 | 35.5 | 0.59 | azul (16), vermelho (16), laranja (13) |
| Shooter | 44 | 91.95 | 60.3 | 61.2 | 25.4 | 0.56 | azul (16), vermelho (14), laranja (8) |
| RPG | 39 | 108.7 | 76.9 | 63.4 | 34.0 | 0.59 | azul (11), laranja (10), vermelho (9) |
| Sports & Racing | 32 | 113.8 | 94.65 | 64.2 | 30.4 | 0.28 | azul (18), laranja (4), verde (4) |
| Adventure | 31 | 123.6 | 71.3 | 62.4 | 26.5 | 0.47 | azul (11), laranja (7), vermelho (4) |
| Strategy | 29 | 107.0 | 87.6 | 64.4 | 33.6 | 0.41 | azul (13), vermelho (6), laranja (4) |
| Social | 11 | 130.5 | 73.0 | 61.0 | 27.7 | 0.78 | vermelho (6), laranja (2), azul (2) |
| Entertainment | 8 | 125.8 | 85.7 | 74.3 | 29.35 | 0.38 | vermelho (3), azul (2), verde (2) |
| Puzzle | 8 | 144.3 | 63.15 | 55.4 | 28.1 | 0.22 | azul (3), laranja (2), verde (1) |
