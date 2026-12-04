"""Testes dos clientes OpenRouter e Command Code (Requisitos 3 e 7)."""

import io
import json
import unittest
import urllib.error
from unittest import mock

from cristo_bench import providers
from cristo_bench.providers import (
    CommandCodeProvider,
    DryRunProvider,
    OpenRouterProvider,
    ProviderError,
)
from cristo_bench.sanitizer import extract_svg


class FakeResponse:
    def __init__(self, payload, status=200):
        self._body = json.dumps(payload).encode("utf-8")
        self.status = status

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def http_error(status, payload):
    body = io.BytesIO(json.dumps(payload).encode("utf-8"))
    return urllib.error.HTTPError("http://test", status, "err", {}, body)


OPENROUTER_OK = {
    "choices": [{"message": {"content": "<svg xmlns='http://www.w3.org/2000/svg'><rect/></svg>"}}],
    "usage": {"prompt_tokens": 25, "completion_tokens": 300, "cost": 0.0123},
}

OPENROUTER_TRUNCATED = {
    "choices": [{
        "message": {"content": "<svg xmlns='http://www.w3.org/2000/svg'><rect fill='#f"},
        "finish_reason": "length",
    }],
    "usage": {"prompt_tokens": 25, "completion_tokens": 32000, "cost": 0.02},
}

ANTHROPIC_OK = {
    "content": [
        {"type": "text", "text": "<svg xmlns='http://www.w3.org/2000/svg'>"},
        {"type": "text", "text": "<rect/></svg>"},
    ],
    "usage": {"input_tokens": 11, "output_tokens": 22},
}

ANTHROPIC_TRUNCATED = {
    "content": [{"type": "text", "text": "<svg xmlns='http://www.w3.org/2000/svg'><rect"}],
    "stop_reason": "max_tokens",
    "usage": {"input_tokens": 11, "output_tokens": 32000},
}


class TestOpenRouter(unittest.TestCase):
    def test_chat_parses_usage_and_api_cost(self):
        with mock.patch.object(providers, "_urlopen", return_value=FakeResponse(OPENROUTER_OK)) as fake:
            provider = OpenRouterProvider(api_key="sk-or-test")
            out = provider.chat("anthropic/claude-sonnet-5.5", "prompt fixo")
        self.assertEqual(out["cost_usd"], 0.0123)
        self.assertEqual(out["cost_origin"], "api")
        self.assertEqual(out["input_tokens"], 25)
        self.assertEqual(out["output_tokens"], 300)
        self.assertEqual(out["endpoint"], "/chat/completions")
        req = fake.call_args[0][0]
        self.assertEqual(req.full_url, "https://openrouter.ai/api/v1/chat/completions")
        payload = json.loads(req.data)
        self.assertEqual(payload["usage"], {"include": True})
        self.assertEqual(req.get_header("Authorization"), "Bearer sk-or-test")

    def test_estimate_cost_from_catalog_pricing(self):
        provider = OpenRouterProvider(api_key="x")
        provider._catalog = {
            "m": {"pricing": {"prompt": "0.000002", "completion": "0.00001"}}
        }
        estimate = provider.estimate_cost("m", 1000, 2000)
        self.assertAlmostEqual(estimate, 0.022)

    def test_max_tokens_gives_room_for_full_svg(self):
        # O teto antigo (8000) truncava o SVG no meio de um atributo.
        self.assertGreater(providers.MAX_TOKENS, 8000)
        with mock.patch.object(
            providers, "_urlopen", return_value=FakeResponse(OPENROUTER_OK)
        ) as fake:
            provider = OpenRouterProvider(api_key="sk-or-test")
            provider.chat("m", "prompt fixo")
        payload = json.loads(fake.call_args[0][0].data)
        self.assertEqual(payload["max_tokens"], providers.MAX_TOKENS)

    def test_chat_reports_finish_reason(self):
        with mock.patch.object(
            providers, "_urlopen", return_value=FakeResponse(OPENROUTER_OK)
        ):
            out = OpenRouterProvider(api_key="k").chat("m", "p")
        self.assertIsNone(out["finish_reason"])

        with mock.patch.object(
            providers, "_urlopen", return_value=FakeResponse(OPENROUTER_TRUNCATED)
        ):
            out = OpenRouterProvider(api_key="k").chat("m", "p")
        self.assertEqual(out["finish_reason"], "length")
        self.assertIn(out["finish_reason"], providers.TRUNCATION_REASONS)
        # Tokens e custo vem mesmo com a resposta truncada.
        self.assertEqual(out["output_tokens"], 32000)
        self.assertEqual(out["cost_usd"], 0.02)

    def test_missing_key_raises_without_network(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            with mock.patch.object(
                providers, "_urlopen", side_effect=AssertionError("nao deveria chamar rede")
            ):
                provider = OpenRouterProvider(api_key=None)
                with self.assertRaises(ProviderError):
                    provider.chat("m", "oi")


class TestCommandCode(unittest.TestCase):
    def test_claude_routes_to_messages(self):
        with mock.patch.object(providers, "_urlopen", return_value=FakeResponse(ANTHROPIC_OK)) as fake:
            provider = CommandCodeProvider(
                api_key="cc-key", catalog_endpoints={"claude-sonnet-5-5": ["/messages"]}
            )
            out = provider.chat("claude-sonnet-5-5", "oi", endpoint="/messages")
        self.assertEqual(out["text"], "<svg xmlns='http://www.w3.org/2000/svg'><rect/></svg>")
        self.assertEqual(out["endpoint"], "/messages")
        self.assertEqual(out["input_tokens"], 11)
        self.assertEqual(out["output_tokens"], 22)
        req = fake.call_args[0][0]
        self.assertTrue(req.full_url.endswith("/provider/v1/messages"))
        self.assertEqual(req.get_header("Anthropic-version"), providers.ANTHROPIC_VERSION)
        payload = json.loads(req.data)
        self.assertIn("max_tokens", payload)
        self.assertEqual(payload["messages"][0]["content"], "oi")

    def test_gpt_routes_to_chat_completions(self):
        payload_ok = {
            "choices": [{"message": {"content": "texto"}}],
            "usage": {"prompt_tokens": 5, "completion_tokens": 7},
        }
        with mock.patch.object(providers, "_urlopen", return_value=FakeResponse(payload_ok)) as fake:
            provider = CommandCodeProvider(
                api_key="cc-key", catalog_endpoints={"gpt-6.2-sol": ["/chat/completions", "/responses"]}
            )
            out = provider.chat("gpt-6.2-sol", "oi")
        self.assertEqual(out["endpoint"], "/chat/completions")
        self.assertEqual(out["text"], "texto")
        req = fake.call_args[0][0]
        self.assertTrue(req.full_url.endswith("/provider/v1/chat/completions"))

    def test_fallback_to_messages_on_400(self):
        responses = iter([
            http_error(400, {"error": {"message": "Claude models must use /messages", "type": "invalid_request_error"}}),
            FakeResponse(ANTHROPIC_OK),
        ])
        with mock.patch.object(
            providers, "_urlopen", side_effect=lambda req, timeout=None: next(responses)
        ):
            provider = CommandCodeProvider(
                api_key="cc-key", catalog_endpoints={"claude-x": ["/chat/completions"]}
            )
            out = provider.chat("claude-x", "oi")
        self.assertEqual(out["endpoint"], "/messages")

    def test_resolve_endpoint_heuristics_without_catalog(self):
        provider = CommandCodeProvider(api_key="k")
        self.assertEqual(provider.resolve_endpoint("claude-opus-5-5"), "/messages")
        self.assertEqual(provider.resolve_endpoint("gpt-6.2-sol"), "/chat/completions")

    def test_claude_reports_anthropic_stop_reason(self):
        with mock.patch.object(
            providers, "_urlopen", return_value=FakeResponse(ANTHROPIC_TRUNCATED)
        ) as fake:
            provider = CommandCodeProvider(
                api_key="cc-key", catalog_endpoints={"claude-sonnet-5-5": ["/messages"]}
            )
            out = provider.chat("claude-sonnet-5-5", "oi", endpoint="/messages")
        self.assertEqual(out["finish_reason"], "max_tokens")
        self.assertIn(out["finish_reason"], providers.TRUNCATION_REASONS)
        # Tokens capturados mesmo com a parada por limite de tokens.
        self.assertEqual(out["input_tokens"], 11)
        self.assertEqual(out["output_tokens"], 32000)
        payload = json.loads(fake.call_args[0][0].data)
        self.assertEqual(payload["max_tokens"], providers.MAX_TOKENS)

    def test_gpt_reports_openai_finish_reason(self):
        payload_ok = {
            "choices": [{
                "message": {"content": "texto"},
                "finish_reason": "stop",
            }],
            "usage": {"prompt_tokens": 5, "completion_tokens": 7},
        }
        with mock.patch.object(
            providers, "_urlopen", return_value=FakeResponse(payload_ok)
        ):
            provider = CommandCodeProvider(
                api_key="cc-key", catalog_endpoints={"gpt-6.2-sol": ["/chat/completions"]}
            )
            out = provider.chat("gpt-6.2-sol", "oi")
        self.assertEqual(out["finish_reason"], "stop")
        self.assertNotIn(out["finish_reason"], providers.TRUNCATION_REASONS)

    def test_missing_key_raises_without_network(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            with mock.patch.object(
                providers, "_urlopen", side_effect=AssertionError("nao deveria chamar rede")
            ):
                provider = CommandCodeProvider(api_key=None)
                with self.assertRaises(ProviderError):
                    provider.chat("claude-sonnet-5-5", "oi")

    def test_error_message_never_leaks_api_key(self):
        with mock.patch.object(
            providers, "_urlopen",
            side_effect=http_error(401, {"error": {"message": "bad key sk-cc-secret-123"}}),
        ):
            provider = CommandCodeProvider(
                api_key="sk-cc-secret-123",
                catalog_endpoints={"gpt-x": ["/chat/completions"]},
            )
            with self.assertRaises(ProviderError) as ctx:
                provider.chat("gpt-x", "oi")
        self.assertNotIn("sk-cc-secret-123", str(ctx.exception))


REFERENCE = {
    "path": "/tmp/referencia.jpg",
    "resolved_path": "/tmp/referencia.jpg",
    "sha256": "abc123",
    "media_type": "image/jpeg",
    "data_b64": "aGVsbG8=",
    "size_bytes": 5,
}


class TestReferenceImage(unittest.TestCase):
    """Envio da imagem de referencia (opcional) em cada formato de API."""

    def test_anthropic_messages_sends_base64_image_block(self):
        with mock.patch.object(
            providers, "_urlopen", return_value=FakeResponse(ANTHROPIC_OK)
        ) as fake:
            provider = CommandCodeProvider(
                api_key="cc-key",
                catalog_endpoints={"claude-sonnet-5-5": ["/messages"]},
            )
            out = provider.chat(
                "claude-sonnet-5-5", "prompt fixo", endpoint="/messages",
                reference=REFERENCE,
            )
        payload = json.loads(fake.call_args[0][0].data)
        content = payload["messages"][0]["content"]
        self.assertIsInstance(content, list)
        self.assertEqual(content[0]["type"], "image")
        self.assertEqual(
            content[0]["source"],
            {"type": "base64", "media_type": "image/jpeg", "data": "aGVsbG8="},
        )
        self.assertEqual(content[1], {"type": "text", "text": "prompt fixo"})
        self.assertTrue(out["reference_sent"])

    def test_anthropic_messages_without_reference_keeps_plain_string(self):
        with mock.patch.object(
            providers, "_urlopen", return_value=FakeResponse(ANTHROPIC_OK)
        ) as fake:
            provider = CommandCodeProvider(
                api_key="cc-key",
                catalog_endpoints={"claude-sonnet-5-5": ["/messages"]},
            )
            out = provider.chat("claude-sonnet-5-5", "prompt fixo", endpoint="/messages")
        payload = json.loads(fake.call_args[0][0].data)
        self.assertEqual(payload["messages"][0]["content"], "prompt fixo")
        self.assertFalse(out["reference_sent"])

    def test_openrouter_sends_image_url_when_catalog_supports(self):
        with mock.patch.object(
            providers, "_urlopen", return_value=FakeResponse(OPENROUTER_OK)
        ) as fake:
            provider = OpenRouterProvider(api_key="sk-or-test")
            provider._catalog = {
                "m": {"architecture": {"input_modalities": ["text", "image"]}}
            }
            out = provider.chat("m", "prompt fixo", reference=REFERENCE)
        payload = json.loads(fake.call_args[0][0].data)
        content = payload["messages"][0]["content"]
        self.assertIsInstance(content, list)
        self.assertEqual(content[0], {"type": "text", "text": "prompt fixo"})
        self.assertEqual(
            content[1]["image_url"]["url"], "data:image/jpeg;base64,aGVsbG8="
        )
        self.assertTrue(out["reference_sent"])

    def test_openrouter_skips_image_without_catalog_support(self):
        with mock.patch.object(
            providers, "_urlopen", return_value=FakeResponse(OPENROUTER_OK)
        ) as fake:
            provider = OpenRouterProvider(api_key="sk-or-test")
            provider._catalog = {"m": {}}
            out = provider.chat("m", "prompt fixo", reference=REFERENCE)
        payload = json.loads(fake.call_args[0][0].data)
        self.assertEqual(payload["messages"][0]["content"], "prompt fixo")
        self.assertFalse(out["reference_sent"])

    def test_commandcode_chat_completions_sends_image_only_when_supported(self):
        with mock.patch.object(
            providers, "_urlopen", return_value=FakeResponse(OPENROUTER_OK)
        ) as fake:
            provider = CommandCodeProvider(
                api_key="cc-key", catalog_endpoints={"gpt-x": ["/chat/completions"]}
            )
            out = provider.chat("gpt-x", "prompt fixo", reference=REFERENCE)
        payload = json.loads(fake.call_args[0][0].data)
        # Sem informacao de suporte no catalogo: nao envia (conservador).
        self.assertEqual(payload["messages"][0]["content"], "prompt fixo")
        self.assertFalse(out["reference_sent"])

        with mock.patch.object(
            providers, "_urlopen", return_value=FakeResponse(OPENROUTER_OK)
        ) as fake:
            provider._image_support["gpt-x"] = True
            out = provider.chat("gpt-x", "prompt fixo", reference=REFERENCE)
        payload = json.loads(fake.call_args[0][0].data)
        content = payload["messages"][0]["content"]
        self.assertEqual(
            content[1]["image_url"]["url"], "data:image/jpeg;base64,aGVsbG8="
        )
        self.assertTrue(out["reference_sent"])


class TestDryRunProvider(unittest.TestCase):
    def test_dry_run_returns_sanitizable_svg_without_network(self):
        with mock.patch.object(
            providers, "_urlopen", side_effect=AssertionError("dry-run nao pode chamar rede")
        ):
            provider = DryRunProvider("commandcode", "Command Code")
            out = provider.chat("claude-sonnet-5-5", "prompt fixo", round_no=2)
        svg = extract_svg(out["text"])
        self.assertIn("<svg", svg)
        self.assertEqual(out["cost_usd"], 0.0)
        self.assertEqual(out["cost_origin"], "dry-run")
        self.assertFalse(out["reference_sent"])

        with mock.patch.object(
            providers, "_urlopen", side_effect=AssertionError("dry-run nao pode chamar rede")
        ):
            out = provider.chat("claude-sonnet-5-5", "prompt fixo", round_no=2,
                                reference=REFERENCE)
        self.assertTrue(out["reference_sent"])

    def test_dry_run_varies_by_round(self):
        provider = DryRunProvider("openrouter", "OpenRouter")
        first = provider.chat("m", "p", round_no=1)["text"]
        second = provider.chat("m", "p", round_no=2)["text"]
        self.assertNotEqual(first, second)


if __name__ == "__main__":
    unittest.main()
