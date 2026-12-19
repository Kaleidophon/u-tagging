"""
LLM client abstraction for API providers and local HuggingFace models.

LLMClient is the abstract base class defining the common interface. AnthropicClient,
OpenAIClient, GeminiClient, HuggingFaceClient and VLLMClient are concrete
implementations. Use get_client() to instantiate a client by provider name.

complete() returns a CompletionResult containing the response text, the latency of
the call that produced it, whether the completion was cut off at its token cap, and
the tokens of its prompt and of the completion, hidden reasoning included. The
API clients leave retrying a failed request to their SDK, which they allow
defaults.shared.API_MAX_RETRIES retries; a request without a response after
defaults.shared.API_TIMEOUT_SECONDS counts as failed. GeminiClient also retries a request
whose connection drops, which its SDK does not. A request that still fails raises.

HuggingFaceClient loads the model once at init (model_identifier is required in
get_client() for this provider). The same model_identifier string can be used by a
finetuning script to load the same model via AutoModelForCausalLM.from_pretrained().
It overrides complete_batch() and sample_batch() so that a batch is one padded
generate() call on the GPU, rather than the base class's pool of concurrent
single-sequence calls.

VLLMClient serves the same local models through vLLM's offline engine instead of
transformers. get_client() returns it for the "huggingface" provider when asked for the
"vllm" local backend. Asked to tag a given response, it constrains its decoding with the
grammar build_grammar() writes for that response.

AnthropicClient, GeminiClient and OpenAIClient can send the conversations of
complete_batch() as jobs of their provider's Batch API, at half the price, when
constructed with use_batch_api=True. Constructed with reasoning=False, they ask their
model to reason as little as it can: not at all where the model can turn its reasoning
off, and at its lowest effort where it cannot. The local clients never let their model
think.

JevClient answers questions about a state through TypeSafe's decision API (System
One) rather than completing conversations, so it stands apart from LLMClient. decide()
returns a DecisionResult holding the SDK's SystemOneResponse and the request's latency;
decide_batch() fires one decide() call per state concurrently.
"""

# STD
from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
import threading
from dataclasses import dataclass, replace
import gc
from itertools import batched
import json
import time

# EXT
import anthropic
from google import genai
from google.genai import types as genai_types
import httpx
import openai
from openai.types.chat import ChatCompletion
import torch
from tqdm import tqdm
from transformers import (
    AutoConfig,
    AutoModelForCausalLM,
    AutoModelForImageTextToText,
    AutoTokenizer,
    LogitsProcessorList,
)
from transformers.models.auto.modeling_auto import MODEL_FOR_CAUSAL_LM_MAPPING_NAMES
from typesafe_sdk import Question, RetryPolicy, SystemOneResponse, TypeSafeClient

# PROJECT
from . import defaults
from .tagging.constrained_decoding import (
    ConstrainedAnnotationLogitsProcessor,
    build_grammar,
)
from .emissions import record_api_impacts, record_local_call


@dataclass
class CompletionResult:
    """One completion of a conversation."""

    text: str
    # Wall-clock milliseconds the call producing this completion took. An API client
    # times each request; a local client generates a whole batch in one call, whose
    # time every completion of the batch then carries.
    latency_ms: float | None = None
    # Whether the completion stopped because it reached its token cap, rather than
    # because the model ended it. None when the client did not say.
    truncated: bool | None = None
    # Whether the completion came from a job of the provider's Batch API, in which case
    # its latency is the job's time shared out over its requests, not that of a
    # single request
    batch_api: bool = False
    # Tokens of the request's prompt and of the completion, as the provider counted
    # them in its usage, or as the local model's tokenizer did. The output tokens
    # include those of the model's hidden reasoning, which the provider bills but
    # does not return. None when the client did not say.
    num_input_tokens: int | None = None
    num_output_tokens: int | None = None


# Markers opening and closing a local reasoning model's thinking. Qwen's and
# Ministral's are tokens of their own; Olmo writes "</think>" as text, after the
# "<think>" its chat template opens the reply with
REASONING_START_MARKERS = ("<think>", "[THINK]")
REASONING_END_MARKERS = ("</think>", "[/THINK]")


def decode_reply(tokenizer, token_ids: list[int]) -> str:
    """Decode a local model's generated tokens into its reply, its thinking left out.

    The thinking is what comes before the last end marker. Ministral's markers are
    special tokens, which decoding drops while keeping the thinking between them, so
    the reply is cut from the tokens before it is decoded; Olmo's end marker is text
    and is cut from the decoded text. A reply that opens its thinking and is cut off
    before closing it holds no answer and is decoded as empty.

    Parameters
    ----------
    tokenizer: transformers.PreTrainedTokenizerBase
        Tokenizer of the model that generated the tokens.
    token_ids: list[int]
        Generated tokens, without the prompt and without the padding after them.

    Returns
    -------
    str
        The reply, without its thinking.
    """
    # A marker the vocabulary lacks maps to the unknown token, or to None
    unknown_ids = {tokenizer.unk_token_id, None}
    start_ids = set(tokenizer.convert_tokens_to_ids(list(REASONING_START_MARKERS)))
    end_ids = set(tokenizer.convert_tokens_to_ids(list(REASONING_END_MARKERS)))
    ends = [
        index
        for index, token_id in enumerate(token_ids)
        if token_id in end_ids - unknown_ids
    ]
    if ends:
        token_ids = token_ids[ends[-1] + 1 :]
    elif (start_ids - unknown_ids) & set(token_ids):
        return ""
    text = tokenizer.decode(token_ids, skip_special_tokens=True)
    _, end, reply = text.rpartition("</think>")
    if end:
        return reply.lstrip()
    return text.lstrip() if ends else text


class LLMClient(ABC):
    """Common interface of the clients that complete conversations."""

    # Whether complete_batch() goes out as jobs of a Batch API, which a run sends in
    # blocks of defaults.shared.BATCH_API_BATCH_SIZE rather than --batch-size; set by the
    # clients that offer one
    use_batch_api = False

    @abstractmethod
    def complete(
        self,
        messages: list[dict],
        model_identifier: str,
        temperature: float | None,
        max_tokens: int,
        system: str | None = None,
    ) -> CompletionResult:
        """Complete one conversation.

        Parameters
        ----------
        messages: list[dict]
            One conversation, as role/content dicts.
        model_identifier: str
            Model to complete with.
        temperature: float | None
            Sampling temperature; None decodes with the model's default parameters.
        max_tokens: int
            Token cap on the completion.
        system: str | None
            System prompt, if any.

        Returns
        -------
        CompletionResult
            The completion.
        """

    def complete_batch(
        self,
        messages: list[list[dict]],
        model_identifier: str,
        temperature: float | None,
        max_tokens: int,
        system: str | None = None,
    ) -> list[CompletionResult]:
        """Fire one complete() call per conversation, in parallel threads.

        Overridden by clients that batch on their own: the API clients with their
        provider's Batch API, and the local clients on the GPU.

        Parameters
        ----------
        messages: list[list[dict]]
            One conversation per completion wanted.
        model_identifier: str
            Model to complete with.
        temperature: float | None
            Sampling temperature; None decodes with the model's default parameters.
        max_tokens: int
            Token cap per completion.
        system: str | None
            System prompt applied to every conversation.

        Returns
        -------
        list[CompletionResult]
            One completion per conversation, in the order given.
        """
        with ThreadPoolExecutor() as executor:
            return list(
                executor.map(
                    lambda conversation: self.complete(
                        messages=conversation,
                        model_identifier=model_identifier,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        system=system,
                    ),
                    messages,
                )
            )

    def sample_batch(
        self,
        messages: list[dict],
        n: int,
        model_identifier: str,
        temperature: float | None,
        max_tokens: int,
        system: str | None = None,
    ) -> list[CompletionResult]:
        """Return n independent completions of the SAME prompt (one conversation).

        Unlike complete_batch(), which takes a list of distinct conversations, this
        takes a single conversation and samples it n times, for temperature-driven
        sampling of one query. The default fires n parallel complete() calls; the
        local clients override it with one batched generation on the GPU.

        Parameters
        ----------
        messages: list[dict]
            The single conversation to sample repeatedly.
        n: int
            Completions to draw.
        model_identifier: str
            Model to sample from.
        temperature: float | None
            Sampling temperature; None decodes with the model's default parameters.
        max_tokens: int
            Token cap per completion.
        system: str | None
            System prompt, if any.

        Returns
        -------
        list[CompletionResult]
            n independent completions of the same prompt.
        """
        with ThreadPoolExecutor() as executor:
            return list(
                executor.map(
                    lambda _: self.complete(
                        messages=messages,
                        model_identifier=model_identifier,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        system=system,
                    ),
                    range(n),
                )
            )


class AnthropicClient(LLMClient):
    """Claude models served through Anthropic's Messages API."""

    def __init__(
        self,
        api_key: str | None = None,
        use_batch_api: bool = False,
        reasoning: bool = True,
    ):
        """Connect to Anthropic's API.

        Parameters
        ----------
        api_key: str | None
            Key for the provider. None falls back to the SDK's own environment lookup.
        use_batch_api: bool
            Whether complete_batch() submits its conversations as jobs of Anthropic's
            Message Batches API, at half the price and with a wait of minutes to
            hours, rather than as concurrent requests.
        reasoning: bool
            Whether a model thinks as it does by default, rather than not at all where
            defaults.shared.ANTHROPIC_THINKING_OFF says how to turn its thinking off, and at
            effort "low" where its thinking cannot be.
        """
        self._client = anthropic.Anthropic(
            api_key=api_key,
            max_retries=defaults.shared.API_MAX_RETRIES,
            timeout=defaults.shared.API_TIMEOUT_SECONDS,
        )
        self.use_batch_api = use_batch_api
        self.reasoning = reasoning

    def _request(
        self,
        messages: list[dict],
        model_identifier: str,
        temperature: float | None,
        max_tokens: int,
        system: str | None,
    ) -> dict:
        """Build the parameters of one Messages request.

        Parameters
        ----------
        messages: list[dict]
            One conversation, as role/content dicts.
        model_identifier: str
            Model to complete with.
        temperature: float | None
            Sampling temperature; None decodes with the model's default parameters.
        max_tokens: int
            Token cap on the completion. A model that thinks adaptively gets
            defaults.shared.ANTHROPIC_THINKING_TOKENS more, shared by thinking and reply.
        system: str | None
            System prompt, if any.

        Returns
        -------
        dict
            The request's parameters, as messages.create() and a request of a batch
            job take them.
        """
        request = {
            "model": model_identifier,
            "max_tokens": max_tokens,
            "messages": messages,
        }
        # A model that takes only its default temperature rejects any other, so it
        # decodes with its default parameters whatever temperature is asked for
        if temperature is not None and not model_identifier.startswith(
            defaults.shared.ANTHROPIC_DEFAULT_TEMPERATURE_MODELS
        ):
            request["temperature"] = temperature
        if (
            not self.reasoning
            and model_identifier in defaults.shared.ANTHROPIC_THINKING_OFF
        ):
            request["thinking"] = defaults.shared.ANTHROPIC_THINKING_OFF[
                model_identifier
            ]
            request["output_config"] = {
                "effort": defaults.shared.ANTHROPIC_EFFORT_LEVELS[model_identifier]
            }
        elif model_identifier in defaults.shared.ANTHROPIC_EFFORT_LEVELS:
            # Thinking counts against the token cap, which would otherwise leave the
            # reply less room than that of a model that does not think
            request["max_tokens"] = (
                max_tokens + defaults.shared.ANTHROPIC_THINKING_TOKENS
            )
            request["thinking"] = {"type": "adaptive"}
            request["output_config"] = {
                "effort": defaults.shared.ANTHROPIC_EFFORT_LEVELS[model_identifier]
                if self.reasoning
                else "low"
            }
        if system:
            # Mark the system prompt as a cache breakpoint. When the same system
            # prompt is reused across calls (e.g. every u-tagging call shares
            # U_TAGGING_SYSTEM_PROMPT), Anthropic serves it from the prompt cache,
            # cutting input-token cost and time-to-first-token. Ignored by the API
            # when the prefix is below the minimum cacheable length. The requests of
            # a batch job run concurrently and over a longer time, so they keep it
            # in the cache for an hour rather than five minutes.
            request["system"] = [
                {
                    "type": "text",
                    "text": system,
                    "cache_control": {"type": "ephemeral", "ttl": "1h"}
                    if self.use_batch_api
                    else {"type": "ephemeral"},
                }
            ]

        return request

    def _completion(
        self,
        response: anthropic.types.Message | None,
        model_identifier: str,
        latency_ms: float,
    ) -> CompletionResult:
        """Record the impact of one response and read it into a completion.

        Parameters
        ----------
        response: anthropic.types.Message | None
            Response to the request, or None for a request of a batch job that failed.
        model_identifier: str
            Model that served the request.
        latency_ms: float
            Milliseconds the request took.

        Returns
        -------
        CompletionResult
            The completion, empty for a failed request.
        """
        if response is None:
            return CompletionResult(text="", latency_ms=latency_ms)
        record_api_impacts(
            provider="anthropic", model_identifier=model_identifier, response=response
        )

        # A response can come back with no content blocks at all (a refusal, or a
        # turn ended before any text), which reads as an empty completion. Its output
        # tokens include those of its thinking; its prompt tokens are split into those
        # read from the cache, written to it and neither
        usage = response.usage
        return CompletionResult(
            text="".join(
                block.text for block in response.content if block.type == "text"
            ),
            latency_ms=latency_ms,
            truncated=response.stop_reason == "max_tokens",
            num_input_tokens=usage.input_tokens
            + (usage.cache_creation_input_tokens or 0)
            + (usage.cache_read_input_tokens or 0),
            num_output_tokens=usage.output_tokens,
        )

    def complete(
        self,
        messages,
        model_identifier,
        temperature,
        max_tokens,
        system=None,
    ) -> CompletionResult:
        """Complete one conversation through Anthropic's Messages API.

        Parameters
        ----------
        messages: list[dict]
            One conversation, as role/content dicts.
        model_identifier: str
            Model to complete with.
        temperature: float | None
            Sampling temperature; None decodes with the model's default parameters.
        max_tokens: int
            Token cap on the completion.
        system: str | None
            System prompt, if any.

        Returns
        -------
        CompletionResult
            The completion.
        """
        start = time.perf_counter()
        response = self._client.messages.create(
            **self._request(
                messages=messages,
                model_identifier=model_identifier,
                temperature=temperature,
                max_tokens=max_tokens,
                system=system,
            )
        )
        return self._completion(
            response=response,
            model_identifier=model_identifier,
            latency_ms=(time.perf_counter() - start) * 1000,
        )

    def complete_batch(
        self,
        messages,
        model_identifier,
        temperature,
        max_tokens,
        system=None,
    ) -> list[CompletionResult]:
        """Complete conversations as Message Batches jobs, or concurrently without them.

        The conversations go out as one job per defaults.shared.ANTHROPIC_BATCH_MAX_REQUESTS
        of them, each request named by its position, and the jobs are polled every
        defaults.shared.API_BATCH_POLL_SECONDS until they end. A job's results come in any
        order and are put back in the order given. Its requests are not timed one by
        one, so each completion carries an equal share of the time the jobs ran as its
        latency. A request that errored reads as an empty completion, unless the API
        refused it as invalid; that, and a job with a request that expired or was
        canceled before it ran, raises.

        Parameters
        ----------
        messages: list[list[dict]]
            One conversation per completion wanted.
        model_identifier: str
            Model to complete with.
        temperature: float | None
            Sampling temperature; None decodes with the model's default parameters.
        max_tokens: int
            Token cap per completion.
        system: str | None
            System prompt applied to every conversation.

        Returns
        -------
        list[CompletionResult]
            One completion per conversation, in the order given.
        """
        # Nothing to send makes no job
        if not self.use_batch_api or not messages:
            return super().complete_batch(
                messages=messages,
                model_identifier=model_identifier,
                temperature=temperature,
                max_tokens=max_tokens,
                system=system,
            )

        start = time.perf_counter()
        jobs = [
            self._client.messages.batches.create(
                requests=[
                    {
                        "custom_id": str(index),
                        "params": self._request(
                            messages=conversation,
                            model_identifier=model_identifier,
                            temperature=temperature,
                            max_tokens=max_tokens,
                            system=system,
                        ),
                    }
                    for index, conversation in chunk
                ]
            )
            for chunk in batched(
                enumerate(messages), defaults.shared.ANTHROPIC_BATCH_MAX_REQUESTS
            )
        ]

        # Every response that came back, by the position of its conversation
        responses = {}
        for job in jobs:
            while job.processing_status != "ended":
                time.sleep(defaults.shared.API_BATCH_POLL_SECONDS)
                job = self._client.messages.batches.retrieve(message_batch_id=job.id)
            # A job ends rather than fails, so one cut short shows in its counts
            if job.request_counts.expired or job.request_counts.canceled:
                raise RuntimeError(
                    f"Anthropic batch job {job.id} ended with "
                    f"{job.request_counts.expired} expired and "
                    f"{job.request_counts.canceled} canceled requests"
                )
            for result in self._client.messages.batches.results(
                message_batch_id=job.id
            ):
                if result.result.type == "succeeded":
                    responses[int(result.custom_id)] = result.result.message
                # A request the API refuses as invalid fails every time it is sent,
                # as complete() would, rather than read as an empty completion
                elif result.result.error.error.type == "invalid_request_error":
                    raise RuntimeError(
                        f"Anthropic batch job {job.id} has an invalid request: "
                        f"{result.result.error.error.message}"
                    )

        latency_ms = (time.perf_counter() - start) * 1000 / len(messages)
        return [
            replace(
                self._completion(
                    response=responses.get(index),
                    model_identifier=model_identifier,
                    latency_ms=latency_ms,
                ),
                batch_api=True,
            )
            for index in range(len(messages))
        ]


class OpenAIClient(LLMClient):
    """OpenAI models served through the Chat Completions API."""

    def __init__(
        self,
        api_key: str | None = None,
        use_batch_api: bool = False,
        reasoning: bool = True,
    ):
        """Connect to OpenAI's API.

        Parameters
        ----------
        api_key: str | None
            Key for the provider. None falls back to the SDK's own environment lookup.
        use_batch_api: bool
            Whether complete_batch() submits its conversations as jobs of OpenAI's
            Batch API, at half the price and with a wait of minutes to hours, rather
            than as concurrent requests.
        reasoning: bool
            Whether a model reasons at its default effort, rather than at the lowest
            defaults.shared.OPENAI_REASONING_OFF_EFFORTS gives its family.
        """
        self._client = openai.OpenAI(
            api_key=api_key,
            max_retries=defaults.shared.API_MAX_RETRIES,
            timeout=defaults.shared.API_TIMEOUT_SECONDS,
        )
        self.use_batch_api = use_batch_api
        self.reasoning = reasoning

    def _request(
        self,
        messages: list[dict],
        model_identifier: str,
        temperature: float | None,
        system: str | None,
    ) -> dict:
        """Build the body of one Chat Completions request, which carries no token cap.

        Parameters
        ----------
        messages: list[dict]
            One conversation, as role/content dicts.
        model_identifier: str
            Model to complete with.
        temperature: float | None
            Sampling temperature; None decodes with the model's default parameters.
        system: str | None
            System prompt, if any.

        Returns
        -------
        dict
            The request's body, as chat.completions.create() and a line of a batch
            job's input file take it.
        """
        if system:
            messages = [{"role": "system", "content": system}] + messages
        request = {"model": model_identifier, "messages": messages}
        if temperature is not None:
            request["temperature"] = temperature
        families = [
            prefix
            for prefix in defaults.shared.OPENAI_REASONING_OFF_EFFORTS
            if model_identifier.startswith(prefix)
        ]
        if not self.reasoning and families:
            request["reasoning_effort"] = defaults.shared.OPENAI_REASONING_OFF_EFFORTS[
                max(families, key=len)
            ]

        return request

    def _completion(
        self,
        response: ChatCompletion | None,
        model_identifier: str,
        latency_ms: float,
    ) -> CompletionResult:
        """Record the impact of one response and read it into a completion.

        Parameters
        ----------
        response: ChatCompletion | None
            Response to the request, or None for a request of a batch job that failed.
        model_identifier: str
            Model that served the request.
        latency_ms: float
            Milliseconds the request took.

        Returns
        -------
        CompletionResult
            The completion, empty for a failed request.
        """
        if response is None:
            return CompletionResult(text="", latency_ms=latency_ms)
        record_api_impacts(
            provider="openai", model_identifier=model_identifier, response=response
        )

        # The completion tokens include the reasoning tokens
        return CompletionResult(
            text=response.choices[0].message.content,
            latency_ms=latency_ms,
            truncated=response.choices[0].finish_reason == "length",
            num_input_tokens=response.usage.prompt_tokens if response.usage else None,
            num_output_tokens=(
                response.usage.completion_tokens if response.usage else None
            ),
        )

    def complete(
        self,
        messages,
        model_identifier,
        temperature,
        max_tokens,
        system=None,
    ) -> CompletionResult:
        """Complete one conversation through OpenAI's Chat Completions API.

        Parameters
        ----------
        messages: list[dict]
            One conversation, as role/content dicts.
        model_identifier: str
            Model to complete with.
        temperature: float | None
            Sampling temperature; None decodes with the model's default parameters.
        max_tokens: int
            Unused: the request carries no token cap.
        system: str | None
            System prompt, if any.

        Returns
        -------
        CompletionResult
            The completion.
        """
        start = time.perf_counter()
        response = self._client.chat.completions.create(
            **self._request(
                messages=messages,
                model_identifier=model_identifier,
                temperature=temperature,
                system=system,
            )
        )
        return self._completion(
            response=response,
            model_identifier=model_identifier,
            latency_ms=(time.perf_counter() - start) * 1000,
        )

    def complete_batch(
        self,
        messages,
        model_identifier,
        temperature,
        max_tokens,
        system=None,
    ) -> list[CompletionResult]:
        """Complete conversations as Batch API jobs, or concurrently without them.

        The conversations go out as one job per defaults.shared.OPENAI_BATCH_MAX_REQUESTS of
        them, each uploaded as a JSONL file of requests named by their position, and
        the jobs are polled every defaults.shared.API_BATCH_POLL_SECONDS until they end. A
        job's results come in any order and are put back in the order given. Its
        requests are not timed one by one, so each completion carries an equal share
        of the time the jobs ran as its latency. A request that failed reads as an
        empty completion; a job that does not complete raises.

        Parameters
        ----------
        messages: list[list[dict]]
            One conversation per completion wanted.
        model_identifier: str
            Model to complete with.
        temperature: float | None
            Sampling temperature; None decodes with the model's default parameters.
        max_tokens: int
            Unused: the requests carry no token cap.
        system: str | None
            System prompt applied to every conversation.

        Returns
        -------
        list[CompletionResult]
            One completion per conversation, in the order given.
        """
        # Nothing to send makes no job
        if not self.use_batch_api or not messages:
            return super().complete_batch(
                messages=messages,
                model_identifier=model_identifier,
                temperature=temperature,
                max_tokens=max_tokens,
                system=system,
            )

        start = time.perf_counter()
        jobs = []
        for chunk in batched(
            enumerate(messages), defaults.shared.OPENAI_BATCH_MAX_REQUESTS
        ):
            requests = "\n".join(
                json.dumps(
                    {
                        "custom_id": str(index),
                        "method": "POST",
                        "url": "/v1/chat/completions",
                        "body": self._request(
                            messages=conversation,
                            model_identifier=model_identifier,
                            temperature=temperature,
                            system=system,
                        ),
                    }
                )
                for index, conversation in chunk
            )
            input_file = self._client.files.create(
                file=("requests.jsonl", requests.encode()), purpose="batch"
            )
            jobs.append(
                self._client.batches.create(
                    input_file_id=input_file.id,
                    endpoint="/v1/chat/completions",
                    completion_window="24h",
                )
            )

        # Every response that came back, by the position of its conversation
        responses = {}
        for job in jobs:
            while job.status not in ("completed", "failed", "expired", "cancelled"):
                time.sleep(defaults.shared.API_BATCH_POLL_SECONDS)
                job = self._client.batches.retrieve(batch_id=job.id)
            if job.status != "completed":
                raise RuntimeError(
                    f"OpenAI batch job {job.id} ended as {job.status}: {job.errors}"
                )
            # A job whose every request failed has no output file
            if job.output_file_id is None:
                continue
            for line in self._client.files.content(
                file_id=job.output_file_id
            ).text.splitlines():
                result = json.loads(line)
                if result["error"] is None and result["response"]["status_code"] == 200:
                    responses[int(result["custom_id"])] = ChatCompletion.model_validate(
                        result["response"]["body"]
                    )

        latency_ms = (time.perf_counter() - start) * 1000 / len(messages)
        return [
            replace(
                self._completion(
                    response=responses.get(index),
                    model_identifier=model_identifier,
                    latency_ms=latency_ms,
                ),
                batch_api=True,
            )
            for index in range(len(messages))
        ]


class GeminiClient(LLMClient):
    """Gemini models served through Google's Gen AI API."""

    def __init__(
        self,
        api_key: str | None = None,
        use_batch_api: bool = False,
        reasoning: bool = True,
    ):
        """Connect to Google's Gen AI API.

        Parameters
        ----------
        api_key: str | None
            Key for the provider. None falls back to the SDK's own environment lookup.
        use_batch_api: bool
            Whether complete_batch() submits its conversations as one job of Gemini's
            Batch API, at half the price and with a wait of minutes to hours, rather
            than as concurrent requests.
        reasoning: bool
            Whether a model thinks at its default level, or at that of
            defaults.shared.GEMINI_THINKING_LEVELS, rather than at the lowest level
            defaults.shared.GEMINI_THINKING_OFF_LEVELS gives its family.
        """
        self._client = genai.Client(
            api_key=api_key,
            http_options=genai_types.HttpOptions(
                # In milliseconds
                timeout=defaults.shared.API_TIMEOUT_SECONDS * 1000,
                # The first request counts as an attempt
                retry_options=genai_types.HttpRetryOptions(
                    attempts=defaults.shared.API_MAX_RETRIES + 1
                ),
            ),
        )
        self.use_batch_api = use_batch_api
        self.reasoning = reasoning

    def _request(
        self,
        messages: list[dict],
        model_identifier: str,
        temperature: float | None,
        max_tokens: int,
        system: str | None,
    ) -> dict:
        """Build the contents and config of one request.

        Parameters
        ----------
        messages: list[dict]
            One conversation, as role/content dicts.
        model_identifier: str
            Model to complete with.
        temperature: float | None
            Sampling temperature; None decodes with the model's default parameters.
        max_tokens: int
            Token cap on the completion.
        system: str | None
            System prompt, if any.

        Returns
        -------
        dict
            The request's "contents" and "config", as generate_content() and an
            inlined request of a batch job take them.
        """
        thinking_levels = (
            [
                level
                for prefix, level in defaults.shared.GEMINI_THINKING_OFF_LEVELS.items()
                if model_identifier.startswith(prefix)
            ]
            if not self.reasoning
            else []
        ) or (
            [defaults.shared.GEMINI_THINKING_LEVELS[model_identifier]]
            if model_identifier in defaults.shared.GEMINI_THINKING_LEVELS
            else []
        )
        return {
            # Gemini calls the assistant's turns "model"
            "contents": [
                genai_types.Content(
                    role="model" if message["role"] == "assistant" else "user",
                    parts=[genai_types.Part(text=message["content"])],
                )
                for message in messages
            ],
            "config": genai_types.GenerateContentConfig(
                system_instruction=system,
                temperature=temperature,
                max_output_tokens=max_tokens,
                thinking_config=(
                    genai_types.ThinkingConfig(thinking_level=thinking_levels[0])
                    if thinking_levels
                    else None
                ),
            ),
        }

    def _send(self, request, **kwargs):
        """Make one SDK call, asking again while its connection drops.

        The SDK retries a timeout or a failed connect, but not a connection that drops
        midway, such as a broken pipe while a batch job is uploaded. Such a call is
        retried up to defaults.shared.API_MAX_RETRIES times, waiting twice as long before
        each, up to a minute.

        Parameters
        ----------
        request: Callable
            SDK method to call.
        **kwargs
            Keyword arguments of the call.

        Returns
        -------
        object
            What the SDK method returns.
        """
        for attempt in range(defaults.shared.API_MAX_RETRIES + 1):
            try:
                return request(**kwargs)
            except httpx.TransportError:
                if attempt == defaults.shared.API_MAX_RETRIES:
                    raise
                time.sleep(min(2**attempt, 60))

    def _completion(
        self,
        response: genai_types.GenerateContentResponse | None,
        model_identifier: str,
        latency_ms: float,
    ) -> CompletionResult:
        """Record the impact of one response and read it into a completion.

        Parameters
        ----------
        response: genai_types.GenerateContentResponse | None
            Response to the request, or None for a request of a batch job that failed.
        model_identifier: str
            Model that served the request.
        latency_ms: float
            Milliseconds the request took.

        Returns
        -------
        CompletionResult
            The completion, empty for a failed request.
        """
        if response is None:
            return CompletionResult(text="", latency_ms=latency_ms)
        record_api_impacts(
            provider="gemini",
            model_identifier=model_identifier,
            response=response,
            latency_ms=latency_ms,
        )

        # A response can come back without a candidate (a blocked prompt) or with one
        # that holds no text (a blocked or cut-off turn), which reads as an empty
        # completion. Its candidate tokens leave out those of its thinking, which are
        # counted apart and added to them
        usage = response.usage_metadata
        return CompletionResult(
            text=response.text or "",
            latency_ms=latency_ms,
            truncated=bool(response.candidates)
            and response.candidates[0].finish_reason
            == genai_types.FinishReason.MAX_TOKENS,
            num_input_tokens=usage.prompt_token_count if usage else None,
            num_output_tokens=(
                (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)
                if usage
                else None
            ),
        )

    def complete(
        self,
        messages,
        model_identifier,
        temperature,
        max_tokens,
        system=None,
    ) -> CompletionResult:
        """Complete one conversation through Gemini's generate_content().

        Parameters
        ----------
        messages: list[dict]
            One conversation, as role/content dicts.
        model_identifier: str
            Model to complete with.
        temperature: float | None
            Sampling temperature; None decodes with the model's default parameters.
        max_tokens: int
            Token cap on the completion.
        system: str | None
            System prompt, if any.

        Returns
        -------
        CompletionResult
            The completion.
        """
        start = time.perf_counter()
        response = self._send(
            request=self._client.models.generate_content,
            model=model_identifier,
            **self._request(
                messages=messages,
                model_identifier=model_identifier,
                temperature=temperature,
                max_tokens=max_tokens,
                system=system,
            ),
        )
        return self._completion(
            response=response,
            model_identifier=model_identifier,
            latency_ms=(time.perf_counter() - start) * 1000,
        )

    def complete_batch(
        self,
        messages,
        model_identifier,
        temperature,
        max_tokens,
        system=None,
    ) -> list[CompletionResult]:
        """Complete conversations as one Batch API job, or concurrently without it.

        A job is polled every defaults.shared.API_BATCH_POLL_SECONDS until it ends. Its
        requests are not timed one by one, so each completion carries an equal share
        of the time the job ran as its latency. A request of the job that failed reads
        as an empty completion; a job that fails as a whole raises.

        Parameters
        ----------
        messages: list[list[dict]]
            One conversation per completion wanted.
        model_identifier: str
            Model to complete with.
        temperature: float | None
            Sampling temperature; None decodes with the model's default parameters.
        max_tokens: int
            Token cap per completion.
        system: str | None
            System prompt applied to every conversation.

        Returns
        -------
        list[CompletionResult]
            One completion per conversation, in the order given.
        """
        # Nothing to send makes no job
        if not self.use_batch_api or not messages:
            return super().complete_batch(
                messages=messages,
                model_identifier=model_identifier,
                temperature=temperature,
                max_tokens=max_tokens,
                system=system,
            )

        start = time.perf_counter()
        job = self._send(
            request=self._client.batches.create,
            model=model_identifier,
            src=[
                genai_types.InlinedRequest(
                    **self._request(
                        messages=conversation,
                        model_identifier=model_identifier,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        system=system,
                    )
                )
                for conversation in messages
            ],
        )
        while job.state not in (
            genai_types.JobState.JOB_STATE_SUCCEEDED,
            genai_types.JobState.JOB_STATE_FAILED,
            genai_types.JobState.JOB_STATE_CANCELLED,
            genai_types.JobState.JOB_STATE_EXPIRED,
        ):
            time.sleep(defaults.shared.API_BATCH_POLL_SECONDS)
            job = self._send(request=self._client.batches.get, name=job.name)
        if job.state != genai_types.JobState.JOB_STATE_SUCCEEDED:
            raise RuntimeError(
                f"Gemini batch job {job.name} ended as {job.state}: {job.error}"
            )

        latency_ms = (time.perf_counter() - start) * 1000 / len(messages)
        return [
            replace(
                self._completion(
                    response=inlined.response if inlined.error is None else None,
                    model_identifier=model_identifier,
                    latency_ms=latency_ms,
                ),
                batch_api=True,
            )
            for inlined in job.dest.inlined_responses
        ]


class LazyClient(LLMClient):
    """A client built only when it is first asked for a completion.

    Stands in for a local client, whose construction loads a checkpoint onto the GPU:
    a run whose every completion comes from a cache never pays for loading it. Every
    call goes to the client ``build`` returns, built once, on the first call; any other
    attribute is read off that client too. It never uses a Batch API, which no local
    provider offers.
    """

    def __init__(self, build: Callable[[], LLMClient]):
        """Hold on to the way the client is built, without building it.

        Parameters
        ----------
        build: Callable[[], LLMClient]
            Builds the client, called on the first completion asked for.
        """
        self._build = build
        self._client = None
        self._lock = threading.Lock()

    @property
    def client(self) -> LLMClient:
        """The client, built on first access.

        Returns
        -------
        LLMClient
            The client every call goes to.
        """
        # Calls from several threads build it once
        with self._lock:
            if self._client is None:
                self._client = self._build()
        return self._client

    def __getattr__(self, name: str):
        """Read an attribute this wrapper does not have off the client, building it.

        Parameters
        ----------
        name: str
            Attribute asked for.

        Returns
        -------
        Any
            The client's attribute.
        """
        # Attributes of the wrapper itself are looked up before this is called; the
        # ones set in __init__ are excluded so that a half-built wrapper fails plainly
        if name in ("_build", "_client", "_lock"):
            raise AttributeError(name)
        return getattr(self.client, name)

    def release(self) -> None:
        """Unload the client's model, if it was built, to be built again when next asked.

        Returns
        -------
        None
            The GPU memory the model held is free once this returns.
        """
        with self._lock:
            if self._client is not None:
                self._client.release()
                self._client = None

    def complete(
        self, messages, model_identifier, temperature, max_tokens, system=None
    ):
        """Complete one conversation with the client, building it first if need be.

        Parameters
        ----------
        messages: list[dict]
            One conversation, as role/content dicts.
        model_identifier: str
            Model to complete with.
        temperature: float | None
            Sampling temperature; None decodes with the model's default parameters.
        max_tokens: int
            Token cap on the completion.
        system: str | None
            System prompt, if any.

        Returns
        -------
        CompletionResult
            The completion.
        """
        return self.client.complete(
            messages=messages,
            model_identifier=model_identifier,
            temperature=temperature,
            max_tokens=max_tokens,
            system=system,
        )

    def complete_batch(
        self,
        messages,
        model_identifier,
        temperature,
        max_tokens,
        system=None,
        **kwargs,
    ):
        """Complete conversations with the client, building it first if need be.

        Parameters
        ----------
        messages: list[list[dict]]
            One conversation per completion wanted.
        model_identifier: str
            Model to complete with.
        temperature: float | None
            Sampling temperature; None decodes with the model's default parameters.
        max_tokens: int
            Token cap per completion.
        system: str | None
            System prompt applied to every conversation.
        **kwargs
            Further arguments of the client's own, such as a local client's
            ``constrain_to``.

        Returns
        -------
        list[CompletionResult]
            One completion per conversation, in the order given.
        """
        return self.client.complete_batch(
            messages=messages,
            model_identifier=model_identifier,
            temperature=temperature,
            max_tokens=max_tokens,
            system=system,
            **kwargs,
        )

    def sample_batch(
        self, messages, n, model_identifier, temperature, max_tokens, system=None
    ):
        """Draw n completions of one conversation with the client, building it first.

        Parameters
        ----------
        messages: list[dict]
            The single conversation to sample repeatedly.
        n: int
            Completions to draw.
        model_identifier: str
            Model to sample from.
        temperature: float | None
            Sampling temperature; None decodes with the model's default parameters.
        max_tokens: int
            Token cap per completion.
        system: str | None
            System prompt, if any.

        Returns
        -------
        list[CompletionResult]
            n independent completions of the same prompt.
        """
        return self.client.sample_batch(
            messages=messages,
            n=n,
            model_identifier=model_identifier,
            temperature=temperature,
            max_tokens=max_tokens,
            system=system,
        )


class HuggingFaceClient(LLMClient):
    """Local model loaded from the HuggingFace hub via transformers."""

    def __init__(self, model_identifier: str, device: str = "auto"):
        """Load the model and its tokenizer.

        Parameters
        ----------
        model_identifier: str
            HuggingFace identifier of the model to load.
        device: str
            Torch device to place it on.
        """
        self._model_identifier = model_identifier
        self._tokenizer = AutoTokenizer.from_pretrained(model_identifier)
        # Decoder-only generation requires left padding: with right padding the pad
        # tokens sit between the prompt and the first generated token, so short
        # prompts in a batch continue from padding instead of from their own text.
        self._tokenizer.padding_side = "left"
        if self._tokenizer.pad_token_id is None:
            self._tokenizer.pad_token = self._tokenizer.eos_token
        # A vision-language model such as Ministral 3 has no causal LM class of its
        # own, and generates text through its image-text-to-text class
        model_class = (
            AutoModelForCausalLM
            if AutoConfig.from_pretrained(model_identifier).model_type
            in MODEL_FOR_CAUSAL_LM_MAPPING_NAMES
            else AutoModelForImageTextToText
        )
        self._model = model_class.from_pretrained(
            model_identifier,
            torch_dtype="auto",
            device_map=device,
            attn_implementation="sdpa",
        )
        self._model.eval()

    def release(self) -> None:
        """Unload the model from the GPU.

        Returns
        -------
        None
            The client cannot complete anything afterwards.
        """
        del self._model
        gc.collect()
        torch.cuda.empty_cache()

    def _check_model_identifier(self, model_identifier: str, caller: str) -> None:
        """Raise unless the model asked for is the one this client has loaded.

        Parameters
        ----------
        model_identifier: str
            Identifier the caller asked for, which must match the loaded model.
        caller: str
            Name of the calling method, quoted in the error.

        Returns
        -------
        None
        """
        if model_identifier != self._model_identifier:
            raise ValueError(
                f"HuggingFaceClient has '{self._model_identifier}' loaded, "
                f"but {caller} was called with '{model_identifier}'."
            )

    def _generate(
        self,
        tokenized_batch,
        temperature,
        max_tokens,
        logits_processor=None,
    ):
        """Run one batched generate() pass over an already-tokenized batch.

        Parameters
        ----------
        tokenized_batch: dict
            Left-padded input ids and attention mask.
        temperature: float | None
            Sampling temperature; 0 switches to greedy decoding. None leaves every
            decoding parameter to the model's own generation config.
        max_tokens: int
            New tokens to generate.
        logits_processor: LogitsProcessorList | None
            Processors constraining what may be generated, if any.

        Returns
        -------
        transformers.utils.ModelOutput
            The raw generate() output.
        """
        generate_kwargs = dict(
            max_new_tokens=max_tokens,
            pad_token_id=self._tokenizer.pad_token_id,
            return_dict_in_generate=True,
            logits_processor=logits_processor,
        )
        if temperature is not None:
            generate_kwargs["do_sample"] = temperature > 0
            if temperature > 0:
                generate_kwargs["temperature"] = temperature

        record_local_call()
        with torch.no_grad():
            return self._model.generate(**tokenized_batch, **generate_kwargs)

    def _decode_generations(
        self,
        output,
        prompt_len: int,
        num_prompt_tokens: list[int],
        batch_size: int,
        max_tokens: int,
        start: float,
    ) -> list[CompletionResult]:
        """Decode one CompletionResult per row of a batched generate() output.

        Prompts are left-padded, so every row's generated span starts at the same
        offset; each row is then trimmed at its first EOS to drop the padding that
        follows a sequence that finished early. A row is truncated when it is as long
        as the token cap allows and ends on a token it generated, rather than on an
        end-of-sequence token or the padding that follows one.

        Parameters
        ----------
        output: transformers.utils.ModelOutput
            Raw generate() output to decode.
        prompt_len: int
            Length of the padded prompt, where each row's generated span begins.
        num_prompt_tokens: list[int]
            Per row, the tokens of its prompt without the padding.
        batch_size: int
            Rows in the output.
        max_tokens: int
            Token cap the rows were generated under.
        start: float
            time.perf_counter() reading taken before the batch was tokenized. Every
            row carries the time from then until the batch is decoded as its latency.

        Returns
        -------
        list[CompletionResult]
            One result per row, in row order.
        """
        eos_id = self._tokenizer.eos_token_id
        # The model may end a sequence on tokens other than the tokenizer's EOS
        model_eos_ids = self._model.generation_config.eos_token_id
        end_ids = {eos_id, self._tokenizer.pad_token_id} | set(
            model_eos_ids if isinstance(model_eos_ids, list) else [model_eos_ids]
        )
        results = []
        for i in range(batch_size):
            generated_ids = output.sequences[i][prompt_len:]
            truncated = (
                len(generated_ids) == max_tokens
                and generated_ids[-1].item() not in end_ids
            )

            eos_positions = (generated_ids == eos_id).nonzero(as_tuple=True)[0]
            num_tokens = (
                eos_positions[0].item()
                if eos_positions.numel() > 0
                else len(generated_ids)
            )
            generated_ids = generated_ids[:num_tokens]

            results.append(
                CompletionResult(
                    text=decode_reply(
                        tokenizer=self._tokenizer, token_ids=generated_ids.tolist()
                    ),
                    truncated=truncated,
                    num_input_tokens=num_prompt_tokens[i],
                    num_output_tokens=num_tokens,
                )
            )

        latency_ms = (time.perf_counter() - start) * 1000
        for result in results:
            result.latency_ms = latency_ms

        return results

    def _tokenize(self, conversations: list[list[dict]], system: str | None):
        """Tokenize a list of conversations into one left-padded batch.

        Parameters
        ----------
        conversations: list[list[dict]]
            Conversations to tokenize together.
        system: str | None
            System prompt prepended to each.

        Returns
        -------
        dict
            Left-padded input ids and attention mask on the client's device.
        """
        prefix = [{"role": "system", "content": system}] if system else []
        return self._tokenizer.apply_chat_template(
            [prefix + conversation for conversation in conversations],
            add_generation_prompt=True,
            return_tensors="pt",
            return_dict=True,
            padding=True,
            # Reasoning models such as Qwen3.5 otherwise spend the whole token cap
            # thinking; templates without this variable ignore it
            enable_thinking=False,
        ).to(self._model.device)

    def complete(
        self,
        messages,
        model_identifier,
        temperature,
        max_tokens,
        system=None,
    ) -> CompletionResult:
        """Complete one conversation through one generate() call on the loaded model.

        Parameters
        ----------
        messages: list[dict]
            One conversation, as role/content dicts.
        model_identifier: str
            Model to complete with.
        temperature: float | None
            Sampling temperature; None decodes with the model's default parameters.
        max_tokens: int
            Token cap on the completion.
        system: str | None
            System prompt, if any.

        Returns
        -------
        CompletionResult
            The completion.
        """
        self._check_model_identifier(
            model_identifier=model_identifier,
            caller="complete()",
        )
        return self.complete_batch(
            messages=[messages],
            model_identifier=model_identifier,
            temperature=temperature,
            max_tokens=max_tokens,
            system=system,
        )[0]

    def complete_batch(
        self,
        messages: list[list[dict]],
        model_identifier: str,
        temperature: float | None,
        max_tokens: int,
        system: str | None = None,
        constrain_to: list[str] | None = None,
    ) -> list[CompletionResult]:
        """Complete several distinct conversations in one padded forward pass.

        Overrides the ThreadPoolExecutor default, which would fire one generate() call
        per conversation against the same local model — dozens of concurrent batch-1
        decodes, each holding its own KV cache, contending for one GPU. Here the whole
        batch is a single generate() call instead.

        With ``constrain_to``, each completion may only reproduce its given response
        with <certain>/<uncertain> tags inserted, via
        ConstrainedAnnotationLogitsProcessor.

        Parameters
        ----------
        messages: list[list[dict]]
            One conversation per completion wanted.
        model_identifier: str
            Model to complete with.
        temperature: float | None
            Sampling temperature; None decodes with the model's default parameters.
        max_tokens: int
            Token cap per completion.
        system: str | None
            System prompt applied to every conversation.
        constrain_to: list[str] | None
            One response per conversation that its completion must reproduce, adding
            only tags; None generates freely.

        Returns
        -------
        list[CompletionResult]
            One completion per conversation, in the order given.
        """
        self._check_model_identifier(
            model_identifier=model_identifier,
            caller="complete_batch()",
        )

        start = time.perf_counter()
        tokenized_batch = self._tokenize(conversations=messages, system=system)
        prompt_len = tokenized_batch["input_ids"].shape[-1]
        output = self._generate(
            tokenized_batch=tokenized_batch,
            temperature=temperature,
            max_tokens=max_tokens,
            logits_processor=(
                LogitsProcessorList(
                    [
                        ConstrainedAnnotationLogitsProcessor(
                            answers=constrain_to,
                            tokenizer=self._tokenizer,
                            eos_token_id=self._tokenizer.eos_token_id,
                            prompt_length=prompt_len,
                        )
                    ]
                )
                if constrain_to is not None
                else None
            ),
        )
        return self._decode_generations(
            output=output,
            prompt_len=prompt_len,
            num_prompt_tokens=tokenized_batch["attention_mask"].sum(dim=-1).tolist(),
            batch_size=len(messages),
            max_tokens=max_tokens,
            start=start,
        )

    def sample_batch(
        self,
        messages: list[dict],
        n: int,
        model_identifier: str,
        temperature: float | None,
        max_tokens: int,
        system: str | None = None,
    ) -> list[CompletionResult]:
        """Sample the same prompt n times in a single batched forward pass on the GPU.

        Parameters
        ----------
        messages: list[dict]
            The single conversation to sample repeatedly.
        n: int
            Completions to draw.
        model_identifier: str
            Model to sample from.
        temperature: float | None
            Sampling temperature; None decodes with the model's default parameters.
        max_tokens: int
            Token cap per completion.
        system: str | None
            System prompt, if any.

        Returns
        -------
        list[CompletionResult]
            n independent completions of the same prompt.
        """
        self._check_model_identifier(
            model_identifier=model_identifier,
            caller="sample_batch()",
        )

        start = time.perf_counter()
        tokenized_batch = self._tokenize(conversations=[messages] * n, system=system)
        prompt_len = tokenized_batch["input_ids"].shape[-1]
        output = self._generate(
            tokenized_batch=tokenized_batch,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        return self._decode_generations(
            output=output,
            prompt_len=prompt_len,
            num_prompt_tokens=tokenized_batch["attention_mask"].sum(dim=-1).tolist(),
            batch_size=n,
            max_tokens=max_tokens,
            start=start,
        )


class VLLMClient(LLMClient):
    """Local model loaded from the HuggingFace hub and served by vLLM's offline engine.

    A drop-in alternative to HuggingFaceClient for generation. vLLM schedules the
    requests of a call itself (continuous batching, no padding), so a batch can be far
    larger than what fits into one padded transformers forward pass.
    """

    def __init__(self, model_identifier: str):
        """Load the model into a vLLM engine.

        Parameters
        ----------
        model_identifier: str
            HuggingFace identifier of the model to load.
        """
        # Heavy dependency that only installs on Linux with a CUDA GPU, so a run on
        # another backend or machine should neither need nor load it
        import vllm

        self._vllm = vllm
        self._model_identifier = model_identifier
        # The tokenizer and chat template of the HuggingFace repository, as the
        # transformers engine uses them, rather than the format of Mistral's own
        # tokenizer that vLLM would otherwise pick for a Mistral model. Image input is
        # off: the runs give text alone, and vLLM loads Ministral 3 as a vision model
        # whose image inputs only Mistral's tokenizer can size, which it would
        # otherwise do as it starts
        self._llm = vllm.LLM(
            model=model_identifier,
            tokenizer_mode="hf",
            limit_mm_per_prompt={"image": 0},
        )

    def release(self) -> None:
        """Shut the engine down, which ends the process holding the model on the GPU.

        Returns
        -------
        None
            The client cannot complete anything afterwards.
        """
        self._llm.llm_engine.engine_core.shutdown()
        del self._llm
        gc.collect()
        torch.cuda.empty_cache()

    def _chat(
        self,
        conversations: list[list[dict]],
        model_identifier: str,
        temperature: float | None,
        max_tokens: int,
        system: str | None,
        num_samples: int,
        grammars: list[str | None] | None,
    ) -> list[list[CompletionResult]]:
        """Generate ``num_samples`` completions per conversation in one engine call.

        Parameters
        ----------
        conversations: list[list[dict]]
            Conversations to complete, as role/content dicts.
        model_identifier: str
            Identifier the caller asked for, which must match the loaded model.
        temperature: float | None
            Sampling temperature; 0 decodes greedily. None takes every sampling
            parameter from the model's own generation config.
        max_tokens: int
            Token cap per completion.
        system: str | None
            System prompt prepended to each conversation.
        num_samples: int
            Completions to draw per conversation.
        grammars: list[str | None] | None
            Per conversation, the EBNF grammar its completions have to follow, or None
            for a conversation completed freely. None constrains no conversation.

        Returns
        -------
        list[list[CompletionResult]]
            For each conversation, in the order given, its ``num_samples`` completions.
        """
        if model_identifier != self._model_identifier:
            raise ValueError(
                f"VLLMClient has '{self._model_identifier}' loaded, "
                f"but was called with '{model_identifier}'."
            )

        prefix = [{"role": "system", "content": system}] if system else []
        # One set of sampling parameters per conversation, as each has a grammar of
        # its own
        sampling_params = []
        for grammar in grammars or [None] * len(conversations):
            params = (
                self._llm.get_default_sampling_params()
                if temperature is None
                else self._vllm.SamplingParams(temperature=temperature)
            )
            params.n = num_samples
            params.max_tokens = max_tokens
            if grammar is not None:
                params.structured_outputs = (
                    self._vllm.sampling_params.StructuredOutputsParams(grammar=grammar)
                )
            sampling_params.append(params)
        record_local_call()
        start = time.perf_counter()
        request_outputs = self._llm.chat(
            messages=[prefix + conversation for conversation in conversations],
            sampling_params=sampling_params,
            use_tqdm=False,
            # Reasoning models such as Qwen3.5 otherwise spend the whole token cap
            # thinking; templates without this variable ignore it
            chat_template_kwargs={"enable_thinking": False},
        )
        latency_ms = (time.perf_counter() - start) * 1000

        results = []
        for request_output in request_outputs:
            results.append(
                [
                    CompletionResult(
                        text=decode_reply(
                            tokenizer=self._llm.get_tokenizer(),
                            token_ids=list(output.token_ids),
                        ),
                        latency_ms=latency_ms,
                        truncated=output.finish_reason == "length",
                        num_input_tokens=len(request_output.prompt_token_ids),
                        num_output_tokens=len(output.token_ids),
                    )
                    for output in request_output.outputs
                ]
            )
        return results

    def complete(
        self,
        messages,
        model_identifier,
        temperature,
        max_tokens,
        system=None,
    ) -> CompletionResult:
        """Complete one conversation through vLLM's offline engine.

        Parameters
        ----------
        messages: list[dict]
            One conversation, as role/content dicts.
        model_identifier: str
            Model to complete with, which must be the loaded one.
        temperature: float | None
            Sampling temperature; None decodes with the model's default parameters.
        max_tokens: int
            Token cap on the completion.
        system: str | None
            System prompt, if any.

        Returns
        -------
        CompletionResult
            The completion.
        """
        return self._chat(
            conversations=[messages],
            model_identifier=model_identifier,
            temperature=temperature,
            max_tokens=max_tokens,
            system=system,
            num_samples=1,
            grammars=None,
        )[0][0]

    def complete_batch(
        self,
        messages: list[list[dict]],
        model_identifier: str,
        temperature: float | None,
        max_tokens: int,
        system: str | None = None,
        constrain_to: list[str] | None = None,
    ) -> list[CompletionResult]:
        """Complete a list of distinct conversations in one engine call.

        Parameters
        ----------
        messages: list[list[dict]]
            One conversation per completion wanted.
        model_identifier: str
            Model to complete with, which must be the loaded one.
        temperature: float | None
            Sampling temperature; None decodes with the model's default parameters.
        max_tokens: int
            Token cap per completion.
        system: str | None
            System prompt shared by every conversation.
        constrain_to: list[str] | None
            One response per conversation that its completion may only reproduce with
            <certain>/<uncertain> tags inserted, enforced by the grammar build_grammar()
            writes for it. A response without any text is completed freely.

        Returns
        -------
        list[CompletionResult]
            One completion per conversation, in the order given.
        """
        return [
            completions[0]
            for completions in self._chat(
                conversations=messages,
                model_identifier=model_identifier,
                temperature=temperature,
                max_tokens=max_tokens,
                system=system,
                num_samples=1,
                grammars=(
                    [
                        (
                            build_grammar(text=response, tags=["certain", "uncertain"])
                            if response.strip()
                            else None
                        )
                        for response in constrain_to
                    ]
                    if constrain_to is not None
                    else None
                ),
            )
        ]

    def sample_batch(
        self,
        messages: list[dict],
        n: int,
        model_identifier: str,
        temperature: float | None,
        max_tokens: int,
        system: str | None = None,
    ) -> list[CompletionResult]:
        """Return n independent completions of the same conversation.

        The prompt is submitted once and vLLM draws all n completions from it.

        Parameters
        ----------
        messages: list[dict]
            The single conversation to sample repeatedly.
        n: int
            Completions to draw.
        model_identifier: str
            Model to sample from, which must be the loaded one.
        temperature: float | None
            Sampling temperature; None decodes with the model's default parameters.
        max_tokens: int
            Token cap per completion.
        system: str | None
            System prompt, if any.

        Returns
        -------
        list[CompletionResult]
            The n completions.
        """
        return self._chat(
            conversations=[messages],
            model_identifier=model_identifier,
            temperature=temperature,
            max_tokens=max_tokens,
            system=system,
            num_samples=n,
            grammars=None,
        )[0]


@dataclass
class DecisionResult:
    """One decision of TypeSafe's decision API about a state."""

    response: SystemOneResponse
    # Wall-clock milliseconds the request producing this decision took
    latency_ms: float | None = None


class JevClient:
    """Jev models served through TypeSafe's decision API (System One)."""

    def __init__(self, api_key: str | None = None):
        """Connect to TypeSafe's decision API.

        Parameters
        ----------
        api_key: str | None
            Key for the provider. None falls back to the SDK's own environment lookup
            of TYPESAFE_API_KEY.
        """
        self._client = TypeSafeClient(
            api_key=api_key,
            retry=RetryPolicy(max_retries=defaults.shared.API_MAX_RETRIES),
            timeout=defaults.shared.API_TIMEOUT_SECONDS,
        )

    def decide(
        self,
        state: str | dict | list,
        questions: Mapping[str, Question],
        model_identifier: str,
    ) -> DecisionResult:
        """Answer named questions about one state.

        Parameters
        ----------
        state: str | dict | list
            Text, JSON object or array the questions are about.
        questions: Mapping[str, Question]
            Questions keyed by the name their answer comes back under, e.g. Choice,
            Score or Noul objects.
        model_identifier: str
            Model to answer with, e.g. "jev-latest".

        Returns
        -------
        DecisionResult
            The answers, keyed by question name.
        """
        start = time.perf_counter()
        response = self._client.system_one(
            state=state, questions=questions, model=model_identifier
        )
        return DecisionResult(
            response=response, latency_ms=(time.perf_counter() - start) * 1000
        )

    def decide_batch(
        self,
        states: list[str | dict | list],
        questions: Mapping[str, Question] | list[Mapping[str, Question]],
        model_identifier: str,
    ) -> list[DecisionResult]:
        """Answer questions about several states, in parallel via ThreadPoolExecutor,
        as the API takes one state per request.

        Parameters
        ----------
        states: list[str | dict | list]
            States to answer the questions about, one request each.
        questions: Mapping[str, Question] | list[Mapping[str, Question]]
            Questions keyed by answer name: one mapping asked about every state, or a
            list of them, one per state and aligned with ``states``.
        model_identifier: str
            Model to answer with, e.g. "jev-latest".

        Returns
        -------
        list[DecisionResult]
            One result per state, in the order given.
        """
        questions_per_state = (
            questions if isinstance(questions, list) else [questions] * len(states)
        )
        with ThreadPoolExecutor() as executor:
            return list(
                executor.map(
                    lambda state, state_questions: self.decide(
                        state=state,
                        questions=state_questions,
                        model_identifier=model_identifier,
                    ),
                    states,
                    questions_per_state,
                )
            )


def get_client(
    provider: str,
    api_key: str | None = None,
    model_identifier: str | None = None,
    local_backend: str = "transformers",
    use_batch_api: bool = False,
    reasoning: bool = True,
) -> LLMClient:
    """Build the client of a provider.

    Parameters
    ----------
    provider: str
        "anthropic", "openai", "gemini" or "huggingface".
    api_key: str | None
        Key for a commercial provider.
    model_identifier: str | None
        Model to load, required by the local provider.
    local_backend: str
        Engine that runs a model of the local provider: "transformers" or "vllm".
    use_batch_api: bool
        Whether an Anthropic, OpenAI or Gemini client sends complete_batch() through
        its provider's Batch API; the local providers ignore it.
    reasoning: bool
        Whether an Anthropic, OpenAI or Gemini model reasons as it does by default,
        rather than as little as it can; the local providers never let it think.

    Returns
    -------
    LLMClient
        Client for that provider.
    """
    match provider:
        case "anthropic":
            return AnthropicClient(
                api_key=api_key, use_batch_api=use_batch_api, reasoning=reasoning
            )
        case "openai":
            return OpenAIClient(
                api_key=api_key, use_batch_api=use_batch_api, reasoning=reasoning
            )
        case "gemini":
            return GeminiClient(
                api_key=api_key, use_batch_api=use_batch_api, reasoning=reasoning
            )
        case "huggingface":
            if model_identifier is None:
                raise ValueError(
                    "model_identifier is required for the 'huggingface' provider."
                )
            match local_backend:
                case "transformers":
                    return HuggingFaceClient(model_identifier=model_identifier)
                case "vllm":
                    return VLLMClient(model_identifier=model_identifier)
                case _:
                    raise ValueError(
                        f"Unknown local backend: '{local_backend}'. "
                        "Choose 'transformers' or 'vllm'."
                    )
        case _:
            raise ValueError(
                f"Unknown provider: '{provider}'. Choose 'anthropic', 'openai', 'gemini', "
                "or 'huggingface'."
            )


def sample_in_batches(
    client: LLMClient,
    messages_list: list[list[dict]],
    model_identifier: str,
    temperature: float | None,
    max_tokens: int,
    batch_size: int,
    desc: str | None = None,
    progress: tqdm | None = None,
    system: str | None = None,
):
    """Run complete_batch over ``messages_list`` in chunks of ``batch_size``.

    Each chunk is one batched call: for API clients the chunk's requests run
    concurrently; for the local HuggingFace client the chunk is one padded GPU forward
    pass. A client using a Batch API gets chunks of defaults.shared.BATCH_API_BATCH_SIZE
    instead, whose jobs all go out at once and are waited for together. Results are
    returned in the same order as the input.

    Pass ``desc`` for a self-contained progress bar, or ``progress`` to advance a bar
    that spans several calls (one generation per unit).

    Parameters
    ----------
    client: LLMClient
        Client serving the model.
    messages_list: list[list[dict]]
        Conversations to complete.
    model_identifier: str
        Model to complete with.
    temperature: float | None
        Sampling temperature; None decodes with the model's default parameters.
    max_tokens: int
        Token cap per completion.
    batch_size: int
        Conversations per call, unless the client uses a Batch API.
    desc: str | None
        Label for this call's own progress bar.
    progress: tqdm | None
        Bar spanning several calls, advanced one unit per generation.
    system: str | None
        System prompt applied to every conversation.

    Returns
    -------
    list[CompletionResult]
        One completion per conversation, in the order given.
    """
    if client.use_batch_api:
        chunks = [
            list(chunk)
            for chunk in batched(messages_list, defaults.shared.BATCH_API_BATCH_SIZE)
        ]
        results = []
        with ThreadPoolExecutor(max_workers=max(len(chunks), 1)) as executor:
            futures = [
                executor.submit(
                    client.complete_batch,
                    messages=chunk,
                    model_identifier=model_identifier,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    system=system,
                )
                for chunk in chunks
            ]
            pending = zip(chunks, futures)
            if progress is None:
                pending = tqdm(pending, total=len(chunks), desc=desc)
            for chunk, future in pending:
                results.extend(future.result())
                if progress is not None:
                    progress.update(len(chunk))
        return results

    results = []
    num_chunks = (len(messages_list) + batch_size - 1) // batch_size
    chunks = batched(messages_list, batch_size)
    if progress is None:
        chunks = tqdm(chunks, total=num_chunks, desc=desc)

    for chunk in chunks:
        result = client.complete_batch(
            messages=list(chunk),
            model_identifier=model_identifier,
            temperature=temperature,
            max_tokens=max_tokens,
            system=system,
        )
        results.extend(result)

        if progress is not None:
            progress.update(len(chunk))
    return results
