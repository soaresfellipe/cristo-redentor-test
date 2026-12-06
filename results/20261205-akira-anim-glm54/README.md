# Akira Drift, animação com GLM 5.4 (Z.AI)

Prompt: `prompts/akira/animacao.txt` (o mesmo v2 rodado com o Opus 5.5).
Modelo: `glm-5.4` pelo Z.AI Coding Plan, endpoint `https://api.z.ai/api/coding/paas/v4/chat/completions`, com `thinking: {"type": "disabled"}`, que é o parâmetro do provedor (o GLM 5.4 não desliga o raciocínio, mas trata o campo como o nível mais baixo). 15.074 tokens de saída (6.243 de raciocínio), 163 s. SVG só com CSS, 27 keyframes, sem SMIL e sem script.

Sem esse parâmetro a mesma chamada gastou 96.000 tokens de saída (82.130 de raciocínio) e terminou por `length` sem fechar o SVG.

Resultado: vídeo de 12 s válido, muito abaixo do Opus 5.5. A cena A não lê como rosto de ave, a cena B vira um domo vermelho, e na cena C a bicicleta nasce pequena no meio do quadro (não entra grande por baixo), quase não inclina, e a fumaça sai como uma coluna de bolhas à esquerda em vez de plumas atrás do pneu.

Arquivos: `anim.svg`, `akira-drift-glm54.mp4` (1920x1080, 30 fps), `strip.png` (8 quadros) e `comparativo-opus-glm54.mp4` (Opus em cima, GLM embaixo, 1920x2160).
