# Bondinho do Pão de Açúcar, animação com SubQ Savant 1.4 Free

Prompt: `prompts/pao-de-acucar.txt` (o mesmo do bench, sem alteração).
Modelo: SubQ Savant 1.4 Free. Uso informado na chamada: 1,6 milhão de tokens e 11 minutos. É de longe a rodada mais cara do bench em tokens: o que ficou medido nas outras foi 53,5 mil no deepseek-v4.1-flash e 18,4 mil no gemini-3.8-flash, e nem o Amazon Ergo nem o Gemini 4 Neon reportaram uso. Mesmo assim o SVG saiu com 29 KB, o menor até agora.

SVG só com CSS: 24 keyframes, três grupos de cena (`cena-a`, `cena-b`, `cena-c`), `viewBox` 1920x1080, sem `<script>` e sem SMIL, com `steps(1,end)` na troca de cena. XML válido.

## O que o vídeo mostra

- **Cena A (0–1,5 s)**: close da roda de aço no cabo, grande e legível, com a câmera empurrando. O casco do bondinho aparece só como uma fatia vermelha e prateada no canto inferior esquerdo, desligada da roda: o braço que sobe da roda vai para o canto superior direito e não encontra o carro.
- **Cena B (1,5–3 s)**: estação da Urca sobre palafitas, com cinco janelas âmbar enormes. O bondinho começa grudado na face da estação e sobe pequeno para o céu, longe de qualquer cabo, porque a cena B não tem cabo desenhado.
- **Cena C (3–12 s)**: a melhor das três. O Pão de Açúcar à direita com a estação no alto, o Morro da Urca verde à esquerda, a cidade em pontilhado na base, e o bondinho prateado com faixa vermelha entrando pequeno pela esquerda, crescendo e parando perto da estação por volta de 10 s.

## O que não bate com o prompt

- **O cabo é tracejado.** Em todas as cenas ele sai como uma fita de pontilhados, tipo zíper, em vez de um cabo liso e contínuo. É o defeito mais visível do vídeo.
- **O teto do bondinho tem uma alça branca** que passa da largura da cabine para os dois lados, sem função.
- **O engate não toca o cabo**: o braço fica acima da linha, com o cabo passando atrás.
- **A cena B não tem cabo**, então o bondinho voa até sair de quadro.
- **A cena A não conecta roda e carro**, e o casco aparece no canto esquerdo, não no direito como o prompt pede.
- **A estação da Urca é uma caixa de cinco retângulos** âmbar, sem telhado, plataforma ou passageiro, e a água não reflete nada além de um trapézio apagado.
- **Sobra um cone translúcido roxo** saindo da estação para a direita, na cena B.
- **O Cristo é uma cruz branca fina** com uma bolinha em cima, no alto do morro à esquerda; lê como mastro iluminado, não como a estátua.

## Comparação

Fica atrás do Gemini 4 Neon nas três cenas e atrás do Amazon Ergo na B (o Ergo ao menos tem cabo e a estação lê como píer). Na cena C, o casco prateado com faixa vermelha e os passageiros nas janelas são melhores que os do Ergo.

## Arquivos

- `anim.svg`: SVG original.
- `bondinho-subq.mp4`: 12 s, 1920x1080, 30 fps, 360 quadros, H.264.
- `strip.png`: 8 quadros ao longo dos 12 s.
- `contato.png`: 12 quadros, um por segundo.

Renderizado com Chrome headless (animação pausada, `currentTime` por quadro) e ffmpeg, o mesmo caminho das outras animações deste repo.
