# cristo-redentor-test

Comparativo **"Cristo Redentor"**: envia um prompt fixo em pt-BR para modelos de duas fontes — **OpenRouter** e **Command Code** — salva cada tentativa (SVG, PNG renderizado e metadados) e gera um **MP4 paisagem 1920x1080** que abre com o prompt na tela e passa por cada resultado com zoom lento, exibindo nome do modelo e fonte.

## Requisitos

- Python 3.10+ (somente biblioteca padrao, sem dependencias externas)
- `google-chrome` (renderizacao SVG -> PNG via headless)
- `ffmpeg` e `ffprobe` (montagem e validacao do video)

## Chaves de API

As chaves vem **exclusivamente do ambiente**. Nunca sao gravadas em codigo, metadados, logs, README ou mensagens de erro (mensagens de API sao sanitizadas antes de serem exibidas):

```bash
export OPENROUTER_API_KEY="sua-chave-openrouter"
export COMMANDCODE_API_KEY="sua-chave-commandcode"
```

## Como rodar

```bash
# 1. Simulacao local, sem chamar nenhuma API (nao precisa de chaves):
python3 run.py --dry-run --models short --rounds 1

# 2. Corrida curta (2 modelos por fonte, 1 rodada):
python3 run.py --models short --rounds 1

# 3. Corrida cheia (21 modelos por fonte, 3 rodadas):
python3 run.py --models full --rounds 3
```

Opcoes uteis:

| Opcao | Descricao |
|---|---|
| `--source both\|openrouter\|commandcode` | executa uma fonte ou as duas (padrao: `both`) |
| `--models short\|full` | lista curta (2 modelos por fonte) ou completa (21 por fonte) |
| `--rounds N` | rodadas por modelo (padrao: 1) |
| `--dry-run` | nao chama nenhuma API; gera SVGs ilustrativos e roda todo o pipeline local |
| `--commandcode-max-usd 30` | teto de credito da Command Code (padrao: 30) |
| `--commandcode-prior-spend X` | gasto previo acumulado na Command Code em US$; o teto considera esse valor entre corridas separadas |

O prompt fixo esta em `prompts/cristo-redentor.txt` (Requisito 1) e as listas de modelos, com os IDs reais de cada fonte, estao em `models/` (Requisito 2):

- `openrouter.short.json` / `openrouter.full.json`
- `commandcode.short.json` / `commandcode.full.json` (com o endpoint correto por modelo: Claude em `/messages` no formato Anthropic Messages, demais em `/chat/completions` no formato OpenAI)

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
        └── metadata.json       # fonte, modelo, prompt, rodada, data, tokens de
                                # entrada/saida, custo em US$, origem do custo, tempo,
                                # endpoint, motivo de parada (finish_reason/stop_reason),
                                # status, erro, resposta bruta e texto bruto
```

Nenhuma resposta de modelo se perde: mesmo quando o SVG e invalido (ou o render
falha), a tentativa fica marcada como `erro` com o motivo em `metadata.json`, e o
texto e o payload brutos da API sao guardados no proprio metadata e em
`resposta_texto.txt` / `resposta_bruta.json`. O bloco `<svg>` rejeitado e salvo
como `result.invalid.svg`; o PNG so e gerado quando o SVG sanitizado e valido e
renderiza.

## Truncagem por limite de tokens

O teto de saida por chamada (`MAX_TOKENS = 32000` em `cristo_bench/providers.py`)
e alto o suficiente para comportar um SVG completo dos modelos. O motivo de
parada de cada chamada (`finish_reason` no formato OpenAI, `stop_reason` no
formato Anthropic) e registrado em `metadata.json` como `motivo_parada`. Quando
a parada e por limite de tokens (`length` / `max_tokens`) e o SVG nao fica
utilizavel, a tentativa fica com status `truncado` e o motivo claro em `erro`
(campo `truncada: true`), em vez de um generico "SVG invalido"; os tokens e o
custo da chamada sao registrados normalmente nesse caso, e a resposta bruta
segue salva.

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

A suite cobre: sanitizacao, teto de credito, roteamento de endpoints das duas fontes (sem rede real), motivo de parada e marcacao de truncagem, renderizacao real com Chrome, video real com ffmpeg validado por ffprobe e a corrida ponta a ponta em `--dry-run`.
