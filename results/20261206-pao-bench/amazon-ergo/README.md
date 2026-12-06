# Bondinho do Pão de Açúcar, animação com Amazon Ergo

Prompt: `prompts/pao-de-acucar.txt` (o mesmo do bench, sem alteração).
Modelo: Amazon Ergo pelo OpenRouter, rodado no Space [pao-de-acucar-bench](https://huggingface.co/spaces/fellipesoares/pao-de-acucar-bench), com o raciocínio no nível máximo que o modelo declara. O SVG chegou aqui sem metadados: tokens, custo e tempo dessa chamada não estão registrados neste diretório.

SVG só com CSS: 32 keyframes, três grupos de cena (`cena-a`, `cena-b`, `cena-c`), `viewBox` 1920x1080, sem `<script>` e sem SMIL. XML válido.

## O que o vídeo mostra

- **Cena A (0–1,5 s)**: close da roda de aço sobre o cabo, com o casco do bondinho cortando o canto inferior direito. Funciona como detalhe de metal, mas o quadro é quase todo preto e o encaixe do casco fica solto, sem ler como o mesmo veículo da cena C.
- **Cena B (1,5–3 s)**: plano médio do píer da Urca, com o bondinho saindo pequeno na diagonal. A montanha do fundo vira uma laje retangular com aresta reta.
- **Cena C (3–12 s)**: o bondinho atravessa o vão pela diagonal, crescendo até passar grande perto da câmera e parar por volta de 10 s. Dos 10 s aos 12 s ele está parado, só com o balanço residual. A câmera não mexe.

## O que não bate com o prompt

- **O bondinho é um bonde de rua.** Corpo vermelho, vigia branca, para-choque branco e quatro janelas com silhuetas de passageiros. O prompt pede casco prateado com faixa vermelha. No fim da cena C ele para em cima do telhado da estação do Pão de Açúcar, sobreposto ao prédio, o que lê como um bonde parado na laje.
- **O Pão de Açúcar perde a silhueta.** É um domo liso, mas o telhado escuro da estação é um trapézio que se confunde com a pedra, e as antenas viram dois mastros soltos no céu. Não aparece a pedra dupla clássica.
- **O Morro da Urca é um cone liso**, sem a mata escura pedida.
- **O Cristo Redentor existe no SVG, mas não se lê.** O cabo passa exatamente na altura dos braços dele e o corta ao meio; nos quadros vira uma silhueta pequena espetada no cabo.
- **As duas gaivotas** passam entre 4,3 s e 5,3 s, pretas em frente aos prédios, e leem como uma mancha no telhado.
- **A água** é uma faixa chata com linhas brancas onduladas soltas, que atravessam os pilares do píer em vez de refletir a cidade.

## Arquivos

- `anim.svg`: SVG original.
- `bondinho-ergo.mp4`: 12 s, 1920x1080, 30 fps, 360 quadros, H.264.
- `strip.png`: 8 quadros ao longo dos 12 s.
- `contato.png`: 12 quadros, um por segundo.

Renderizado com Chrome headless (animação pausada, `currentTime` por quadro) e ffmpeg, o mesmo caminho das outras animações deste repo.
