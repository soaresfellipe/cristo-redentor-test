"""Teto de credito da fonte Command Code (Requisito 8)."""

DEFAULT_MAX_USD = 30.0
DEFAULT_SAFETY_BUFFER_USD = 1.5
# Tarifa conservadora para modelos fora da tabela oficial (US$ por 1M de tokens).
FALLBACK_RATE_PER_1M = (10.0, 50.0)


class BudgetExceededError(RuntimeError):
    """O custo acumulado chegou perto do teto de credito da Command Code."""


class CommandCodeBudget:
    """Guardiao do teto de US$ 30 (padrao) da fonte Command Code.

    Protecao em duas camadas: estimativa de pior caso antes de cada chamada e
    verificacao do acumulado depois de registrar o gasto real.
    """

    def __init__(
        self,
        pricing,
        max_usd=DEFAULT_MAX_USD,
        safety_buffer_usd=DEFAULT_SAFETY_BUFFER_USD,
        prior_spend=0.0,
    ):
        self.pricing = pricing or {}
        self.max_usd = float(max_usd)
        self.safety_buffer_usd = float(safety_buffer_usd)
        self.spent_usd = float(prior_spend)

    @property
    def soft_limit_usd(self):
        return self.max_usd - self.safety_buffer_usd

    def rate(self, model_id):
        """Tarifa (entrada, saida) em US$ por 1M de tokens."""
        entry = (self.pricing.get("models") or {}).get(model_id)
        if not entry:
            return FALLBACK_RATE_PER_1M
        return (float(entry["input_per_1m"]), float(entry["output_per_1m"]))

    def estimate_tokens(self, prompt_chars, max_tokens, extra_input_tokens=0):
        # ~4 caracteres por token de entrada, com folga fixa e, quando ha
        # imagem de referencia, uma margem conservadora extra.
        return (
            max(1, int(prompt_chars / 4)) + 16 + max(0, int(extra_input_tokens)),
            max(1, int(max_tokens)),
        )

    def estimate_usd(self, model_id, prompt_chars, max_tokens, extra_input_tokens=0):
        in_tokens, out_tokens = self.estimate_tokens(
            prompt_chars, max_tokens, extra_input_tokens
        )
        rate_in, rate_out = self.rate(model_id)
        return (in_tokens * rate_in + out_tokens * rate_out) / 1_000_000

    def cost_from_usage(self, model_id, input_tokens, output_tokens):
        rate_in, rate_out = self.rate(model_id)
        return (
            max(0, int(input_tokens or 0)) * rate_in
            + max(0, int(output_tokens or 0)) * rate_out
        ) / 1_000_000

    def check_before_call(self, model_id, prompt_chars, max_tokens,
                          extra_input_tokens=0):
        """Aborta se o acumulado ja esta perto do teto ou se a projecao o estoura."""
        if self.spent_usd >= self.soft_limit_usd:
            raise BudgetExceededError(
                f"teto da Command Code atingido: US$ {self.spent_usd:.2f} acumulados "
                f"(limite pratico de US$ {self.soft_limit_usd:.2f} de um teto de "
                f"US$ {self.max_usd:.2f}). Corrida abortada antes da chamada a "
                f"'{model_id}'."
            )
        estimate = self.estimate_usd(
            model_id, prompt_chars, max_tokens, extra_input_tokens
        )
        if self.spent_usd + estimate > self.max_usd:
            raise BudgetExceededError(
                f"projecao de custo estoura o teto da Command Code: US$ "
                f"{self.spent_usd:.2f} acumulados + US$ {estimate:.2f} estimados para "
                f"'{model_id}' > teto de US$ {self.max_usd:.2f}. Corrida abortada."
            )
        return estimate

    def record_actual_spend(self, cost_usd):
        """Registra o gasto real da chamada e aborta se cruzar o limite pratico."""
        self.spent_usd += max(0.0, float(cost_usd or 0.0))
        if self.spent_usd >= self.soft_limit_usd:
            raise BudgetExceededError(
                f"custo acumulado da Command Code chegou a US$ {self.spent_usd:.2f}, "
                f"perto do teto de US$ {self.max_usd:.2f} (limite pratico de US$ "
                f"{self.soft_limit_usd:.2f}). Corrida abortada para nao passar do "
                f"credito disponivel."
            )
        return self.spent_usd
