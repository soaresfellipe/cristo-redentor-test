# Comparativo Cristo Redentor

- Corrida: `20261203-232808`
- Inicio: 2026-12-04T02:28:09+00:00 - Fim: 2026-12-04T02:31:47+00:00
- Modo: real
- Modelos: lista `short` - Rodadas: 1
- Status: **ok**

## Chamadas

| Fonte | Modelo | Rodada | Status | Motivo parada | Tokens entrada | Tokens saida | Custo (USD) |
|---|---|---:|---|---|---:|---:|---:|
| OpenRouter | `anthropic/claude-sonnet-5.5` | 1 | ok | stop | 53 | 6818 | 0.068286 |
| OpenRouter | `openai/gpt-6.2-sol` | 1 | ok | stop | 33 | 2629 | 0.026356 |
| Command Code | `claude-sonnet-5-5` | 1 | ok | end_turn | 53 | 10734 | 0.107446 |
| Command Code | `gpt-6.2-sol` | 1 | ok | stop | 33 | 2306 | 0.023126 |

## Totais por fonte

| Fonte | Chamadas | Sucessos | Truncados | Erros | Custo (USD) |
|---|---:|---:|---:|---:|---:|
| OpenRouter | 2 | 2 | 0 | 0 | 0.094642 |
| Command Code | 2 | 2 | 0 | 0 | 0.130572 |
| **Total** | 4 | 4 | 0 | 0 | 0.225214 |

**Custo total: US$ 0.225214**
Gasto acumulado Command Code (inclui corridas anteriores): US$ 0.13 de um teto de US$ 30.00
Video: `video.mp4`
