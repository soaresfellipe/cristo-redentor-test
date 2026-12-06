# Bondinho do Pão de Açúcar, animação com Gemini 4 Neon

Prompt: `prompts/pao-de-acucar.txt` (o mesmo do bench, sem alteração).
Modelo: Gemini 4 Neon pelo OpenRouter, rodado no Space [pao-de-acucar-bench](https://huggingface.co/spaces/fellipesoares/pao-de-acucar-bench), com o raciocínio no nível máximo que o modelo declara. O SVG chegou aqui sem metadados: tokens, custo e tempo dessa chamada não estão registrados neste diretório.

SVG só com CSS: 45 keyframes, três grupos de cena (`cena-a`, `cena-b`, `cena-c`), `viewBox` 1920x1080, sem `<script>` e sem SMIL. As animações usam a forma curta `animation: nome 12s ...` e `steps(1,end)` para a troca de cena. XML válido.

## O que o vídeo mostra

- **Cena A (0–1,5 s)**: close do engate no cabo, com o casco prateado do bondinho cortando o canto inferior direito e a faísca piscando no contato. É a cena mais fiel ao prompt: casco prateado com faixa vermelha, cabos grossos, parafusos.
- **Cena B (1,5–3 s)**: plano da estação da Urca com o bondinho saindo e se afastando na diagonal, água escura com reflexo. As janelas âmbar e o teto da estação aparecem.
- **Cena C (3–12 s)**: tomada contínua com o Pão de Açúcar à direita, a cidade em luzes na base, o cabo cruzando o quadro e o bondinho entrando pequeno pela esquerda, crescendo até passar grande e parar por volta de 10 s perto da estação. Dos 10 s aos 12 s ele só balança.
- Escalas conferidas: a câmera em A empurra, o bondinho cresce de verdade em C e o movimento continua até o fim.

## O que não bate com o prompt

- **O Pão de Açúcar tem estrias verticais** e um perfil assimétrico; lê como penhasco, não como o domo liso de granito pedido.
- **O farol virou um cone branco translúcido** na frente do bondinho, que atravessa a pedra à direita em vez de ser um feixe curto no escuro.
- **Fios soltos no engate**: perto do braço que corre no cabo sobram linhas finas que parecem antenas, e o cabo ganha uma linha duplicada em volta do bondinho.
- **A cidade é um muro de prédios iguais** de ponta a ponta do horizonte, sem a diferenciação de Botafogo, Flamengo e aterro.
- **O Cristo Redentor** aparece como uma cruz pequena no morro à esquerda; longe do Corcovado pedido, mas legível como cruz.

## Comparação com o Amazon Ergo

O Gemini 4 Neon é melhor nas três cenas: a cena A é reconhecível como engate de bondinho, a B tem estação e reflexo, e na C o bondinho prateado com faixa vermelha é o do prompt, não um bonde de rua. O relevo, porém, é mais acidentado que o pedido, e sobra o cone de luz e os fios soltos.

## Arquivos

- `anim.svg`: SVG original.
- `bondinho-gemini.mp4`: 12 s, 1920x1080, 30 fps, 360 quadros, H.264.
- `strip.png`: 8 quadros ao longo dos 12 s.
- `contato.png`: 12 quadros, um por segundo.

Renderizado com Chrome headless (animação pausada, `currentTime` por quadro) e ffmpeg, o mesmo caminho das outras animações deste repo.
