# Bench do Pão de Açúcar: animações do bondinho

Rodadas do Space [pao-de-acucar-bench](https://huggingface.co/spaces/fellipesoares/pao-de-acucar-bench): o mesmo prompt (`prompts/pao-de-acucar.txt`) para cada modelo do OpenRouter, que devolve um SVG animado de 12 s do bondinho cruzando o vão entre o Morro da Urca e o Pão de Açúcar.

Uma pasta por modelo, com o SVG, o MP4 renderizado, a tira de 8 quadros e o contato de 12:

- `amazon-ergo/`: Amazon Ergo.
- `gemini-4-neon/`: Gemini 4 Neon.
- `subq-savant-1-4-free/`: SubQ Savant 1.4 Free (1,6 milhão de tokens, 11 min).
- `opus-5-5-max/`: Opus 5.5 com raciocínio no máximo (US$ 11,35, 1 h 8 min).

Comparativos empilhados, 1920x2160, 12 s, com só o nome de cada modelo no canto:

- `comparativo-ergo-gemini.mp4`: Amazon Ergo em cima, Gemini 4 Neon embaixo.
- `comparativo-gemini-subq.mp4`: Gemini 4 Neon em cima, SubQ Savant 1.4 Free embaixo.
