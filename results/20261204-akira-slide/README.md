# Akira slide — pelicano de bicicleta

Comparativo de SVG animado, com o mesmo pedido e a mesma animação em código para todos os modelos.

| Modelo | Fonte | Arquivo | Custo |
| --- | --- | --- | --- |
| Claude Opus 5.5 | Command Code | `akira-slide-opus55.mp4` | US$ 0,54 |
| MiniMax M4 | OpenCode Go | `akira-slide-minimax-m4.mp4` | US$ 0 (plano; US$ 0,67 de lista) |
| — | — | `akira-comparativo.mp4` (os dois empilhados; legenda só com o nome do modelo) | — |

Formato: 10 s, 1920x1080 (o comparativo, 1920x2160), 30 fps.

## Como foi feito

1. O modelo desenha duas peças estáticas com o mesmo prompt de cada vez:
   - `prompts/akira/bg.txt` — cenário (avenida noturna), com a imagem de referência;
   - `prompts/akira/subject.txt` — pelicano branco e bicicleta branca, isolados.
2. A entrada pela borda inferior, o deslize até o centro, a parada, a fumaça saindo do contato do pneu e o rastro no asfalto são animação em código sobre as duas peças, com Chrome headless por quadro e ffmpeg.
3. O prompt de cena única (para modelos que desenham tudo junto) está em `prompts/akira/scene.txt`.

## MiniMax M4: rota que funciona

Na Command Code o M4 gasta todo o orçamento de saída em raciocínio e não chega a escrever o SVG (testado de 2,5k a 100k tokens). Pelo `opencode-go/minimax-m4` (OpenCode Go), com o mesmo prompt, ele entrega os dois desenhos:

| Peça | Tokens de saída | Só raciocínio | SVG | Lista |
| --- | --- | --- | --- | --- |
| Pelicano e bicicleta | 77.692 | 72.089 | 13,6 KB | US$ 0,24 |
| Cenário | 139.485 | 123.518 | 31,8 KB | US$ 0,43 |

`minimax-m4-bg.svg` e `minimax-m4-subject.svg` são os desenhos usados no vídeo. Os dois modelos desenharam cenário e pelicano próprios; nada de cenário compartilhado nesta versão.

## Nota sobre a animação

A entrada, a parada, a fumaça e o rastro são código, iguais em movimento nos dois painéis. Só a opacidade e o tamanho da fumaça foram reduzidos no painel do M4, porque a cena dele é mais escura e a fumaça cheia cobria a bicicleta. Isso não é desenho do modelo.
