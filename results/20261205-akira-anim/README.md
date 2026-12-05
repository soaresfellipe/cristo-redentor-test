# Akira Drift: animação completa em um SVG

Prompt: `prompts/akira/animacao.txt`. Uma chamada, texto puro, sem imagem de referência.
Modelo: Opus 5.5 (Command Code), 70.513 tokens de saída (46.379 de raciocínio), 688 s.

- `anim.svg`: SVG animado de 12 s, só CSS @keyframes (41), sem SMIL e sem script.
- `akira-drift-anim.mp4`: captura a 30 fps (Chrome + `getAnimations()` para buscar cada instante), 1920x1080.
- `strip.png`: 8 quadros amostrados ao longo da linha do tempo.

Linha do tempo pedida: close do rosto (0-1,5 s), plano por trás (1,5-3 s), tomada única com a bicicleta entrando por baixo, deslizando e parando com fumaça e faíscas (3-12 s).

Lacunas: a bicicleta entra pela direita-baixo, não pelo centro-baixo; a inclinação lembra empinada; a fumaça final é achatada.
