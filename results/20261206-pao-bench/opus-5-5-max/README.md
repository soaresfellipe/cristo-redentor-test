# Bondinho do Pão de Açúcar, animação com Opus 5.5 (max)

Prompt: `prompts/pao-de-acucar.txt` (o mesmo do bench, sem alteração).
Modelo: Opus 5.5 com raciocínio no máximo. Uso informado na chamada: US$ 11,35 e 1 h 8 min, a rodada mais cara do bench em dinheiro. O SVG saiu com 109 KB, o maior até agora, contra 29 a 62 KB dos outros.

SVG só com CSS: 54 keyframes, três grupos de cena (`cena-a`, `cena-b`, `cena-c`), `viewBox` 1920x1080, sem `<script>` e sem SMIL, com animação na forma curta (`animation: nome 12s ...`). XML válido.

## O que o vídeo mostra

- **Cena A (0–1,5 s)**: close de duas rodas de aço do engate, com parafusos, braço grosso e o teto prateado do bondinho entrando pelo canto inferior direito. A câmera empurra de verdade (diferença média de 22/255 entre o começo e o fim da cena), a maior das quatro rodadas.
- **Cena B (1,5–3 s)**: estação da Urca com quatro janelas âmbar, o bondinho saindo com o farol aceso, a pedra ao fundo e a água embaixo. Tem um feixe de luz translúcido grande cortando o quadro na diagonal.
- **Cena C (3–12 s)**: a mais rica do bench. Pão de Açúcar à direita, com estrias verticais e a estação no alto; Morro da Urca verde à esquerda, com as luzes do morro; cidade com reflexos verticais na água; Cristo no Corcovado ao fundo; lua com halo. O bondinho entra pequeno pela esquerda, cresce e passa grande perto da câmera por volta de 8 s, e para na estação. Dos 10 s aos 12 s fica parado.

## O que não bate com o prompt

- **O cabo é uma faixa com hachuras**, grossa e listrada na diagonal, em vez de um cabo fino. Na cena A as rodas ficam apoiadas sobre essa faixa, sem tocá-la.
- **A espuma virou pedras brancas**: elipses brancas soltas na base da pedra, lidas como calhau, não como espuma.
- **A pedra tem um degrau no topo direito**, onde o telhado da estação entra no desenho, e o perfil deixa de ser o domo liso pedido.
- **A estação do alto é uma caixa retangular** com telhado reto e uma fileira de cinco janelas, sem plataforma nem o telhado curvo pedido.
- **A cidade é um bloco só**: os prédios formam uma muralha contínua de ponta a ponta, e os reflexos na água são colunas pontilhadas regulares.
- **O cabo segue reto**, sem afundar sob o peso do bondinho como o prompt pede.
- **A cena B muda pouco**: diferença média de 5/255 entre 1,5 s e 3 s (a cena A marca 22), e o que se mexe é o feixe de luz e o bondinho saindo devagar.

## Comparação

É a melhor das quatro rodadas em detalhe e em fidelidade do casco: prateado com faixa vermelha, quatro janelas âmbar com passageiros, engate de duas rodas apoiado no cabo, farol e lanternas. Perde para o Gemini 4 Neon só no cabo (o do Gemini é liso) e empata na pedra. O Amazon Ergo e o SubQ Savant ficam bem atrás.

## Arquivos

- `anim.svg`: SVG original.
- `bondinho-opus.mp4`: 12 s, 1920x1080, 30 fps, 360 quadros, H.264.
- `strip.png`: 8 quadros ao longo dos 12 s.
- `contato.png`: 12 quadros, um por segundo.

Renderizado com Chrome headless (animação pausada, `currentTime` por quadro) e ffmpeg, o mesmo caminho das outras animações deste repo.
