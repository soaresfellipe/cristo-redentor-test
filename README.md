# cristo-redentor-test

Comparativo **"Cristo Redentor"**: envia um prompt fixo em pt-BR (opcionalmente com uma **imagem de referencia**) para modelos da **Command Code** (padrao) e, opcionalmente, da **OpenRouter**, salva cada tentativa (SVG, PNG renderizado e metadados) e gera um **MP4 paisagem 1920x1080** que abre com o prompt (e a referencia, quando houver) na tela e passa pelas telas **lado a lado** com zoom lento, exibindo nome do modelo e fonte sob cada painel.

O modelo de comparacao (baseline) da corrida e o **`claude-opus-5-5`**, na fonte Command Code.

## Requisitos

- Python 3.10+ (somente biblioteca padrao, sem dependencias externas)
- `google-chrome` (renderizacao SVG -> PNG via headless)
- `ffmpeg` e `ffprobe` (montagem e validacao do video)

## Chaves de API

As chaves vem **exclusivamente do ambiente**. Nunca sao gravadas em codigo, metadados, logs, README ou mensagens de erro (mensagens de API sao sanitizadas antes de serem exibidas):

```bash
export COMMANDCODE_API_KEY="sua-chave-commandcode"
# Somente para corridas com OpenRouter (--source openrouter ou both):
export OPENROUTER_API_KEY="sua-chave-openrouter"
```

## Como rodar

```bash
# 1. Simulacao local, sem chamar nenhuma API (nao precisa de chaves):
python3 run.py --dry-run --models short --rounds 1

# 2. Corrida curta: so o Opus (baseline) na Command Code, com a imagem de referencia:
python3 run.py --models short --rounds 1 --reference references/cristo-referencia.jpg

# 3. Corrida cheia (21 modelos na Command Code, 3 rodadas):
python3 run.py --models full --rounds 3

# 4. Comparando tambem a OpenRouter (comportamento antigo, 2 fontes):
python3 run.py --models short --source both
```

Opcoes uteis:

| Opcao | Descricao |
|---|---|
| `--source commandcode\|openrouter\|both` | executa uma fonte ou as duas (padrao: `commandcode`) |
| `--models short\|full` | lista curta (so o baseline) ou completa (21 modelos) |
| `--rounds N` | rodadas por modelo (padrao: 1) |
| `--reference <caminho>` | imagem de referencia (jpg/png/webp/gif) enviada junto do prompt |
| `--video-layout side-by-side\|single` | layout do video (padrao: `side-by-side`) |
| `--dry-run` | nao chama nenhuma API; gera SVGs ilustrativos e roda todo o pipeline local |
| `--commandcode-max-usd 30` | teto de credito da Command Code (padrao: 30) |
| `--commandcode-prior-spend X` | gasto previo acumulado na Command Code em US$; o teto considera esse valor entre corridas separadas |

O prompt fixo esta em `prompts/cristo-redentor.txt` e as listas de modelos, com os IDs reais de cada fonte, estao em `models/`:

- `commandcode.short.json` / `commandcode.full.json` (com o endpoint correto por modelo: Claude em `/messages` no formato Anthropic Messages, demais em `/chat/completions` no formato OpenAI). O campo `baseline_model` e o `role: "baseline"` marcam o modelo de comparacao da corrida.
- `openrouter.short.json` / `openrouter.full.json` (suporte mantido para `--source openrouter|both`).

## Imagem de referencia

`references/cristo-referencia.jpg` e uma foto do Cristo Redentor usada como base de composicao no prompt:

- **Autor:** Wilfredo Rodriguez (Wikimedia Commons)
- **Licensa:** CC0 1.0 Universal (dominio publico; uso livre sem atribuicao obrigatoria — credito mantido aqui por cortesia)

Com `--reference <caminho>`:

- Na fonte Command Code com modelos Claude (`/messages`, formato Anthropic Messages), a imagem vai junto do prompt como **bloco de imagem base64** (`type: "image"`, `source.type: "base64"`).
- Nos demais formatos (`/chat/completions`, OpenAI) a imagem so e enviada quando o catalogo do provedor indica suporte a entrada de imagem; caso contrario o modelo recebe apenas o texto, como antes.
- Sem `--reference`, o comportamento e exatamente o anterior (so texto).
- O **caminho** e o **sha256** dos bytes da imagem ficam registrados no `metadata.json` de cada tentativa (`referencia_caminho`, `referencia_sha256`, `referencia_enviada`) e no resumo da corrida. O teto de credito da Command Code considera uma margem conservadora de tokens de entrada para a imagem.

## Onde ficam os resultados

Cada corrida cria um diretorio com data/hora em `results/<run_id>/`:

```
results/<run_id>/
├── summary.json            # custo por chamada, total por fonte, total geral, status
├── summary.md              # mesma coisa, legivel
├── video.mp4               # MP4 paisagem 1920x1080 final
└── attempts/
    └── <fonte>/<modelo>/round-NN/
        ├── result.svg          # SVG sanitizado (so quando o SVG e valido)
        ├── result.invalid.svg  # bloco <svg> bruto rejeitado pela sanitizacao
        ├── result.png          # renderizacao 1920x1080 (so quando o SVG renderiza)
        ├── resposta_texto.txt  # texto bruto devolvido pelo modelo
        ├── resposta_bruta.json # payload bruto da API
        └── metadata.json       # fonte, modelo, papel (baseline), prompt, rodada, data,
                                # referencia (caminho, sha256, enviada), tokens de
                                # entrada/saida, custo em US$, origem do custo, tempo,
                                # endpoint, motivo de parada (finish_reason/stop_reason),
                                # status, erro, resposta bruta e texto bruto
```

Nenhuma resposta de modelo se perde: mesmo quando o SVG e invalido (ou o render falha), a tentativa fica marcada como `erro` com o motivo em `metadata.json`, e o texto e o payload brutos da API sao guardados no proprio metadata e em `resposta_texto.txt` / `resposta_bruta.json`. O bloco `<svg>` rejeitado e salvo como `result.invalid.svg`; o PNG so e gerado quando o SVG sanitizado e valido e renderiza.

## Bench do Pão de Açúcar (bondinho)

Corrida separada, no Space [pao-de-acucar-bench](https://huggingface.co/spaces/fellipesoares/pao-de-acucar-bench): o mesmo prompt (`prompts/pao-de-acucar.txt`) para cada modelo do OpenRouter, com o resultado sendo um SVG animado de 12 s do bondinho cruzando o vão entre o Morro da Urca e o Pão de Açúcar. Roda inteiro no navegador, com o raciocínio sempre no nível máximo que cada modelo declara, e não grava nada no servidor. As animações renderizadas ficam em `results/20261206-pao-bench/<modelo>/`, cada uma com o SVG, o MP4 em 1920x1080 e a tira de quadros.

## Video lado a lado

Por padrao (`--video-layout side-by-side`) o MP4 1920x1080 e montado assim:

- **Abertura:** cartao com o titulo, o prompt fixo e, quando ha `--reference`, a imagem de referencia exibida ao lado do prompt com a legenda "Imagem de referencia".
- **Telas seguintes:** dois paineis lado a lado (910x760 cada, sobre fundo escuro), com **zoom lento sincronizado** nos dois:
  - com **2 ou mais** resultados, os resultados sao pareados dois a dois (`resultado A | resultado B`);
  - com **1** resultado (ou sobrando um impar), o painel direito mostra a **referencia** (`resultado | Imagem de referencia`);
  - sem referencia e com um numero impar de resultados, a tela impar fica em painel unico (sem metade vazia).
- **Rotulos:** sob cada painel, o nome do modelo e a fonte ("Command Code" / "OpenRouter"); no painel da referencia, "Imagem de referencia".

`--video-layout single` mantem o layout anterior: um resultado por tela, em tela cheia.

## Truncagem por limite de tokens

O teto de saida por chamada (`MAX_TOKENS = 32000` em `cristo_bench/providers.py`) e alto o suficiente para comportar um SVG completo dos modelos. O motivo de parada de cada chamada (`finish_reason` no formato OpenAI, `stop_reason` no formato Anthropic) e registrado em `metadata.json` como `motivo_parada`. Quando a parada e por limite de tokens (`length` / `max_tokens`) e o SVG nao fica utilizavel, a tentativa fica com status `truncado` e o motivo claro em `erro` (campo `truncada: true`), em vez de um generico "SVG invalido"; os tokens e o custo da chamada sao registrados normalmente nesse caso, e a resposta bruta segue salva.

`results/` esta no `.gitignore`: os artefatos das corridas ficam so na sua maquina.

## Teto de credito (Command Code)

O guardiao `cristo_bench/budget.py` usa a tabela `models/pricing_commandcode.json` (tarifas de pico, conservadoras) com fallback de US$ 10/50 por 1M de tokens para modelos fora da tabela. A corrida **aborta com erro claro** quando:

- o acumulado (incluindo `--commandcode-prior-spend`) chega a US$ 28,50 (teto de 30 menos buffer de seguranca de 1,50); ou
- a projecao de pior caso da proxima chamada estoura o teto.

O resumo (`summary.json` / `summary.md`) traz custo por chamada, total por fonte e gasto acumulado da Command Code.

## Sanitizacao

Todo SVG passa por `cristo_bench/sanitizer.py` antes de salvar e renderizar: remove cercas de codigo, texto/lixo antes e depois, extrai o maior bloco `<svg>...</svg>` mesmo dentro de HTML, remove `<script>`/`<iframe>`/`<foreignObject>` e atributos `on*`, neutraliza URLs `javascript:` e referencias externas, normaliza namespaces, sintetiza `viewBox` quando falta e valida o XML.

Se o XML nao validar, ha um reparo conservador que **nao inventa conteudo**: remove caracteres de controle, escapa `<` soltos no texto, corta lixo depois do fechamento da raiz e fecha tags que ficaram abertas em respostas truncadas. Se ainda assim o SVG nao validar, o bloco bruto e salvo como `result.invalid.svg` e a tentativa fica marcada como erro com o motivo. Quando a resposta foi cortada por limite de tokens, a tentativa e marcada como `truncado` com o motivo claro, em vez de um generico "SVG invalido".

## Testes

```bash
python3 -m unittest discover -s tests -v
```

A suite cobre: sanitizacao, teto de credito, roteamento de endpoints das duas fontes (sem rede real), motivo de parada e marcacao de truncagem, envio da imagem de referencia (`/messages` em base64, `/chat/completions` so com suporte), metadata com caminho e sha256 da referencia, planejamento e renderizacao real do layout lado a lado (1 e 2 tentativas, com e sem referencia), layout `single` anterior, renderizacao real com Chrome, video real com ffmpeg validado por ffprobe e a corrida ponta a ponta em `--dry-run` (com e sem `--reference`).
