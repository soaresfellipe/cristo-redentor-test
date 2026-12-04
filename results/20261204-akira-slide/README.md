# Akira slide — pelicano de bicicleta

Comparativo de SVG animado, com o mesmo pedido e a mesma animação em código para todos os modelos.

| Modelo | Fonte | Arquivo | Custo |
| --- | --- | --- | --- |
| Claude Opus 5.5 | Command Code | `akira-slide-opus55.mp4` | US$ 0,54 |
| MiniMax M4 | Command Code | `akira-slide-minimax-m4.mp4` | US$ 3,00 |
| — | — | `akira-comparativo.mp4` (os dois empilhados, com rótulo) | — |

Formato: 10 s, 1920x1080 (o comparativo, 1920x2160), 30 fps.

## Como foi feito

1. O modelo desenha duas peças estáticas com o mesmo prompt de cada vez:
   - `prompts/akira/bg.txt` — cenário (avenida noturna), com a imagem de referência;
   - `prompts/akira/subject.txt` — pelicano branco e bicicleta branca, isolados.
2. A entrada pela borda inferior, o deslize até o centro, a parada, a fumaça saindo do contato do pneu e o rastro no asfalto são animação em código sobre as duas peças, com Chrome headless por quadro e ffmpeg.
3. O prompt de cena única (para modelos que desenham tudo junto) está em `prompts/akira/scene.txt`.

## Ressalva do MiniMax M4

O M4 gasta todo o orçamento de saída em raciocínio antes de escrever: o pelicano saiu com 53,5k tokens de pensamento e 6,5k de SVG, dentro de um teto de 100k. O cenário, com o mesmo teto de 100k, não saiu (100k só de raciocínio). Por isso o vídeo do M4 usa o mesmo cenário do Opus e só o pelicano e a bicicleta são desenho do M4 (`minimax-m4-subject.svg`).

Custo total do M4, incluindo as tentativas que não produziram SVG: cerca de US$ 12.
