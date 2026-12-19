"""
Data models for the belief state representation.

Sample holds a single raw LLM response. Claim is a graded factual statement
extracted during aggregation. BeliefState is the top-level container produced
by aggregation.py, holding both the raw samples and the derived representation.
"""

# STD
from datetime import datetime
from typing import Literal, TYPE_CHECKING

# EXT
from pydantic import BaseModel, Field

if TYPE_CHECKING:
    from ..client import LLMClient


# PROJECT
from .. import defaults
from ..prompts import PROMPT_TEMPLATES

SummaryStyle = Literal[tuple(PROMPT_TEMPLATES.keys())]
# Styles stating the claims topic by topic, each with its support: given only the claims
# stated_claims() keeps, and told how many were left out when it keeps none
TAGGING_STYLES = ("tagging", "tagging_impersonal")


class Sample(BaseModel):
    text: str
    temperature: float | None  # None: the model's default decoding parameters
    index: int
    is_candidate: bool = False
    latency_ms: float | None = None  # of the call that generated it; None if not timed
    truncated: bool | None = None  # cut off at the token cap; None if not known
    # Whether the call was part of a Batch API job, so that its latency is a share of
    # the job's time; None if not known
    batch_api: bool | None = None
    # Tokens of the call's prompt and of the sample, hidden reasoning included, as the
    # provider or the local tokenizer counted them; None if not known
    num_input_tokens: int | None = None
    num_output_tokens: int | None = None
    metadata: dict = {}


class Claim(BaseModel):
    text: str
    confidence: float  # fraction of the stochastic samples supporting this
    supporting_sample_indices: list[int]


class BeliefState(BaseModel):
    query: str
    samples: list[Sample]  # includes the candidate response when present
    claims: list[Claim]
    # Stochastic samples drawn apart from ``samples``, which a tagged response is
    # evaluated against. Empty when none are drawn.
    judge_samples: list[Sample] = []
    summary: str | None = None
    # Latency of the call that extracted the claims from the samples, and of the call
    # that wrote the summary. None when not timed, or when no model was called.
    claim_extraction_latency_ms: float | None = None
    summary_latency_ms: float | None = None
    # Whether the reply the claims were read from, and the summary, were cut off at
    # their token cap. None when not known, or when no model was called.
    claim_extraction_truncated: bool | None = None
    summary_truncated: bool | None = None
    # Whether those two calls were part of a Batch API job, so that their latency is a
    # share of the job's time. None when not known, or when no model was called.
    claim_extraction_batch_api: bool | None = None
    summary_batch_api: bool | None = None
    # Tokens of the prompts of those two calls and of their replies, hidden reasoning
    # included. None when not known, or when no model was called.
    claim_extraction_num_input_tokens: int | None = None
    claim_extraction_num_output_tokens: int | None = None
    summary_num_input_tokens: int | None = None
    summary_num_output_tokens: int | None = None
    # How often the reply the claims were read from named a claim without its
    # supporting samples, or cited them in a form that could not be read. Empty when
    # not counted.
    claim_extraction_issues: dict[str, int] = {}
    created_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: dict = {}

    @property
    def candidate_response(self) -> str | None:
        """Text of the candidate response, if one is in the pool."""
        for s in self.samples:
            if s.is_candidate:
                return s.text
        return None

    def to_context(self) -> str:
        """Render as a plain-text block for injection into downstream prompts."""
        lines = [
            "## Belief State",
            f"Query: {self.query}",
            "",
        ]

        candidate = self.candidate_response
        if candidate is not None:
            lines.extend(["### Candidate Response", candidate, ""])

        lines.append("### Claims")
        for claim in sorted(self.claims, key=lambda c: c.confidence, reverse=True):
            lines.append(f"- [Confidence: {claim.confidence:.2f}] {claim.text}")

        if self.summary is not None:
            stripped = self.summary.strip()
            is_outline = any(
                line.lstrip().startswith("-") for line in stripped.splitlines()
            )
            is_json = stripped.startswith("{")
            if is_outline or is_json:
                formatted = stripped
            else:
                prose = " ".join(stripped.split())
                sentences = [s.strip() for s in prose.split(". ") if s.strip()]
                formatted = "\n".join(
                    s if s.endswith(".") else s + "." for s in sentences
                )
            lines.extend(
                [
                    "",
                    "### Summary",
                    formatted,
                ]
            )
        return "\n".join(lines)

    def summarize(
        self,
        style: SummaryStyle,
        client: "LLMClient",
        model_identifier: str,
        max_tokens: int = 512,
    ) -> str:
        """Summarize the belief state using an LLM in one of several styles.

        The "samples" style skips the LLM entirely and concatenates the raw
        model samples instead.

        Parameters
        ----------
        style: SummaryStyle
            Presentation the summary is written in.
        client: LLMClient
            Client serving the summarizing model.
        model_identifier: str
            Model that writes the summary.
        max_tokens: int
            Token cap on the summary.

        Returns
        -------
        str
            The summary, also stored on the belief state.
        """
        if style == "samples":
            self.summary = "\n".join(
                f"Sample {s.index}{' (candidate)' if s.is_candidate else ''}: {s.text}"
                for s in sorted(self.samples, key=lambda s: s.index)
            )
            return self.summary

        prompt = self.build_summary_prompt(style)

        result = client.complete(
            messages=[{"role": "user", "content": prompt}],
            model_identifier=model_identifier,
            temperature=0.0,
            max_tokens=max_tokens,
        )

        self.summary = result.text
        self.summary_latency_ms = result.latency_ms
        self.summary_truncated = result.truncated
        self.summary_batch_api = result.batch_api
        self.summary_num_input_tokens = result.num_input_tokens
        self.summary_num_output_tokens = result.num_output_tokens
        return self.summary

    def stated_claims(self) -> tuple[list[tuple[float, str]], int]:
        """The claims a "tagging" summary states, and the number it leaves out.

        Returns
        -------
        tuple[list[tuple[float, str]], int]
            The claims with a support above defaults.shared.SUMMARY_MAX_LEFT_OUT_SUPPORT, as
            (support, text) pairs from the best supported, claims with the same text
            merged into one; and the number of claims, after merging, at or below it.
        """
        # The claim extraction occasionally lists one claim twice, each time with a part
        # of the samples making it. The copies are merged into one claim, supported by
        # every sample behind either, so that the claim is stated once and its support
        # counts a sample making both copies once
        supporting_samples = {}
        for claim in self.claims:
            supporting_samples.setdefault(
                claim.text.strip().rstrip(".").casefold(), (claim.text, set())
            )[1].update(claim.supporting_sample_indices)
        num_stochastic = sum(not sample.is_candidate for sample in self.samples)
        stated = sorted(
            (
                (len(indices) / num_stochastic, text)
                for text, indices in supporting_samples.values()
                if len(indices) / num_stochastic
                > defaults.shared.SUMMARY_MAX_LEFT_OUT_SUPPORT
            ),
            reverse=True,
        )
        return stated, len(supporting_samples) - len(stated)

    def build_summary_prompt(self, style: SummaryStyle) -> str:
        """Build the LLM summarization prompt for a non-'samples' style.

        Exposed separately from summarize() so callers can batch the summary calls for
        many belief states (build every prompt, dispatch them together, then assign the
        returned text to each ``summary``).

        Every style is given the claims as they are, each prefixed with its support,
        except the TAGGING_STYLES. Those are given the claims of stated_claims(), each
        prefixed with its support; without any, it is told how many competing claims
        were left out.

        Parameters
        ----------
        style: SummaryStyle
            Presentation to build the prompt for; not "samples", which needs no LLM.

        Returns
        -------
        str
            The prompt to send.
        """
        prompt_template = PROMPT_TEMPLATES[style]

        if style not in TAGGING_STYLES:
            claims = [
                (c.confidence, c.text)
                for c in sorted(self.claims, key=lambda c: c.confidence, reverse=True)
            ]
        else:
            claims, num_left_out = self.stated_claims()
        claims_text = "\n".join(f"[{support:.2f}] {text}" for support, text in claims)
        if style in TAGGING_STYLES and not claims:
            claims_text = (
                f"No claim has enough support to be stated; {num_left_out} competing "
                "claim(s) were left out."
                if num_left_out
                else "The samples make no claim."
            )
        return prompt_template.format(
            n=len(self.samples),
            query=self.query,
            claims=claims_text,
        )

    @staticmethod
    def from_record(record: dict) -> "BeliefState":
        """Reconstruct a BeliefState from a JSONL record of a belief state run.

        Parameters
        ----------
        record: dict
            One line of a data_<style>.jsonl.

        Returns
        -------
        BeliefState
            The belief state that record describes.
        """
        samples, judge_samples = (
            [
                Sample(
                    text=s["text"],
                    index=s["index"],
                    temperature=s.get("temperature", 0.0),
                    is_candidate=s.get("is_candidate", False),
                    latency_ms=s.get("latency_ms"),
                    truncated=s.get("truncated"),
                    batch_api=s.get("batch_api"),
                    num_input_tokens=s.get("num_input_tokens"),
                    num_output_tokens=s.get("num_output_tokens"),
                )
                for s in record.get(field, [])
            ]
            for field in ("samples", "judge_samples")
        )
        claims = [
            Claim(
                text=c["text"],
                confidence=c["confidence"],
                supporting_sample_indices=c.get("supporting_sample_indices", []),
            )
            for c in record.get("claims", [])
        ]
        return BeliefState(
            query=record["query"],
            samples=samples,
            claims=claims,
            judge_samples=judge_samples,
            summary=record.get("summary"),
            claim_extraction_latency_ms=record.get("claim_extraction_latency_ms"),
            summary_latency_ms=record.get("summary_latency_ms"),
            claim_extraction_truncated=record.get("claim_extraction_truncated"),
            summary_truncated=record.get("summary_truncated"),
            claim_extraction_batch_api=record.get("claim_extraction_batch_api"),
            summary_batch_api=record.get("summary_batch_api"),
            claim_extraction_num_input_tokens=record.get(
                "claim_extraction_num_input_tokens"
            ),
            claim_extraction_num_output_tokens=record.get(
                "claim_extraction_num_output_tokens"
            ),
            summary_num_input_tokens=record.get("summary_num_input_tokens"),
            summary_num_output_tokens=record.get("summary_num_output_tokens"),
            claim_extraction_issues=record.get("claim_extraction_issues", {}),
            metadata={
                k: record[k]
                for k in ("model_identifier", "provider", "dataset")
                if k in record
            },
        )
