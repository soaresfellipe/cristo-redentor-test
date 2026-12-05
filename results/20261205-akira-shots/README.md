# Akira Drift em 6 quadros

Prompt: `prompts/akira/shots.txt` (uma chamada, texto puro, sem imagem de referência).
Modelo: Opus 5.5 (Command Code), 41.936 tokens de saída (24.392 de raciocínio), US$ ~0,9, 396 s.

- `shots.svg`: grade 3x2 com grupos `shot-1` a `shot-6`.
- `grid.png`: render da grade.
- `akira-drift-shots.mp4`: 6 cortes (1,5/1,5/2/1,5/1,5/2,5 s) com zoom de câmera em ffmpeg, 1080x1080, 10,5 s.

Lacunas observadas: o quadro 1 virou rosto semi-humano; o quadro 2 mostra a bicicleta de trás, sem a cabeça virando; o quadro 6 usa faixas brancas que leem como pista, não como fumaça.
