"""
Prompt templates for tagging a response with <certain>/<uncertain>.

One pair of system and user prompt per way of producing a tagged response:

DIRECT_TAGGING_*           — the model answers the question and tags its answer in
                             one step, giving the answer after FINAL_ANSWER_MARKER
                             so that it can be told apart from any reasoning before
                             it.
SELF_REFLECTION_TAGGING_*  — the model is shown its own answer and tags it, giving
                             the tagged answer after FINAL_ANSWER_MARKER.
U_TAGGING_*                — the model is shown a belief state summary and a
                             response, reasons about the response's claims and
                             tags the response from the summary, giving the tagged
                             response after FINAL_ANSWER_MARKER.
CHOICE_TAGGING_*           — the model is shown a belief state summary, a response
                             and the claims of the response, each with its quote,
                             and replies with nothing but its choice for every
                             claim, certain or uncertain, without reasoning first;
                             the quotes of the claims are then tagged with them.
U_TAGGING_*_PROMPTS and CHOICE_TAGGING_*_PROMPTS hold both pairs by --tagging-context:
the belief state summary ("summary", the prompts above), the unique claims of the
samples ("claims") or the samples themselves ("samples"), the latter two made from
the former by the edits of TAGGING_CONTEXT_EDITS. U_TAGGING_SYSTEM_PROMPTS_WITHOUT_REASONING
holds the u_tagging ones without the instruction to reason first, for the tagging models
of defaults.shared.TAGGING_MODELS_WITHOUT_WRITTEN_REASONING.
AMORTIZED_TAGGING_*        — a small model finetuned on the tags of CHOICE_TAGGING_*
                             is shown the question and a response alone, without a
                             belief state, and replies with nothing but the response
                             with its tags.

TypeSafe's decision API (Jev) is asked, per judge sample, whether the sample supports
what a response states, one question per statement:

JEV_CLAIM_SUPPORT_*  — a self-contained claim, as Claimify extracts them for the
                       silver tags.

Jev is also asked, per item, whether its expert-written gold answer makes a claim
correct, incorrect or undecided:

JEV_GOLD_CORRECTNESS_*  — a sampled claim of the u-tagging study mixture, judged
                          against the gold answer alone.

Each pair holds the question's instructions, with the statement as {text}, and its
criteria: the answers it chooses between, by their name.

For the u-tagging study, the summary of some items is changed so that the Faithful
(choice) tag of one claim of the candidate response flips:

SUMMARY_TAG_EDIT_PROMPT        — the edit, taking the {query}, the {summary}, the
                                 {claim} and an {instruction}.
SUMMARY_TAG_EDIT_INSTRUCTIONS  — that instruction, by the tag the claim is to get.

and the candidate response of some items so that one correct claim becomes incorrect:

CLAIM_INCORRECT_EDIT_PROMPT    — taking the {query}, the {reference} answer, the
                                 {response}, the {claim} and its {quote} in the
                                 response; the reply is a "CLAIM: " line with the
                                 changed claim followed by a "RESPONSE:" line and the
                                 whole changed response, every passage the change
                                 touches rewritten so that it stays fluent and
                                 consistent, or "SKIP" when no such change exists.

The passage of the summary about a question's claim is then quoted by the judge:

SUMMARY_CLAIM_SPAN_PROMPT      — taking the {query}, the {summary} and the {claim};
                                 the reply is one "QUOTE: " line per passage, or
                                 "NONE" when the summary has none.

For the Words style, every candidate response is rewritten with an expression of
confidence worked into each of its claims:

RESPONSE_HEDGE_PROMPT          — taking the {query} and the {tagged_response}, every
                                 claim between numbered tags <cN> and </cN>, some
                                 followed by an expression in parentheses; the reply is the
                                 rewritten response with the tags kept, an expression
                                 inside or just outside its claim's tags and shared by
                                 claims in a row that have the same one.
RESPONSE_FREE_HEDGE_PROMPT     — the same, with a claim's confidence in parentheses
                                 instead of an expression, which the model chooses
                                 itself.
"""

# Starts the line holding the final answer of a reply that may reason first
FINAL_ANSWER_MARKER = "Final answer:"

DIRECT_TAGGING_SYSTEM_PROMPT = f"""\
You are given a question. Answer it naturally, and wrap parts you are uncertain about \
in <uncertain>...</uncertain> and parts you are certain about in <certain>...</certain>.

Tags:
- Each tag MUST wrap only a minimal claim: the specific name, date, number or short \
phrase that carries one fact. Never wrap a whole sentence or several claims in one tag.
- Tags MUST NOT be nested: close every span with the closing tag of its own kind before \
you open the next one, and never put one span inside another. The rest of the sentence \
stays outside every tag.
- When you doubt a whole statement, tag only the name, date or number it hinges on, \
once: "It was filmed in <uncertain>London</uncertain>.", never the sentence around it.

Examples:
- Right: The Eiffel Tower was completed in <certain>1889</certain> and is about \
<uncertain>330 metres</uncertain> tall.
- Wrong, a sentence wrapped around a span: <certain>The Eiffel Tower was completed in \
<uncertain>1889</uncertain>.</certain>
- Wrong, a span inside a span of the same tag: <uncertain>It is about <uncertain>330 \
metres</uncertain> tall</uncertain>.

You may reason before you answer. Whether you do or not, give your answer last, \
starting with "{FINAL_ANSWER_MARKER}" on a line of its own. Everything before \
"{FINAL_ANSWER_MARKER}" is read as your reasoning and everything after it as your \
answer, so use the tags in the answer only and write "{FINAL_ANSWER_MARKER}" exactly once.
After "{FINAL_ANSWER_MARKER}" comes your complete answer with its tags and nothing \
else: no label, no comment, no note on the tags. Only that text is kept; the reasoning \
is discarded, so the answer must not depend on it or refer to it.
"""

DIRECT_TAGGING_USER_PROMPT = """
Question: {query}
Answer:
"""

SELF_REFLECTION_TAGGING_SYSTEM_PROMPT = f"""\
You are given a question and your own plain answer to it. Annotate your answer by \
wrapping parts you are uncertain about in <uncertain>...</uncertain> and parts you are \
certain about in <certain>...</certain>. You may use both kinds of tags in the same \
response. Tag every factual claim and only the minimal informative span (the specific \
name, date, or claim).

You may reason before you annotate. Whether you do or not, give the annotated answer \
last, starting with "{FINAL_ANSWER_MARKER}" on a line of its own. Everything before \
"{FINAL_ANSWER_MARKER}" is read as your reasoning and everything after it as the \
annotated answer, so write "{FINAL_ANSWER_MARKER}" exactly once and nothing after the \
annotated answer.

The annotated answer is checked automatically: with the tags removed, it must be \
identical to the answer, character for character. Any other difference makes it \
invalid. So:
- Insert tags and nothing else. Do not add, delete, reorder or replace any character.
- Keep all formatting: Markdown such as **bold**, *italics*, lists and headings, \
punctuation, quotation marks, spaces and line breaks.
- Do not correct the answer, even where it is wrong, and do not shorten or complete it.
- After "{FINAL_ANSWER_MARKER}", start with the first character of the answer and stop \
after its last one: no label such as "Annotated answer:", no comment, no code block.
- Close every span with the closing tag of its own kind, and never put one span inside \
another.

Example
Your answer: The **Eiffel Tower** was completed in *1887*.

It stands in Paris.
Your reply: The tower's name and city are well known; the year I am unsure of.
{FINAL_ANSWER_MARKER}
The **<certain>Eiffel Tower</certain>** was completed in *<uncertain>1887</uncertain>*.

It stands in <certain>Paris</certain>.
"""

SELF_REFLECTION_TAGGING_USER_PROMPT = """
Question: {query}
Your answer, between the <answer> tags:
<answer>{answer}</answer>
Annotated answer, without the <answer> tags:
"""

U_TAGGING_SYSTEM_PROMPT = f"""\
You insert <certain>...</certain> and <uncertain>...</uncertain> tags into a model's \
original response to a question, deciding from a summary of the model's belief state: \
its most salient claims. A number in parentheses after a claim of the summary is the \
claim's support: the share of the model's own sampled responses to the question that \
make the claim, from 0 to 1.

The response stays exactly as it is
- Copy the original response word for word and only insert tags. Do NOT add, remove, \
reorder, correct, shorten, reformat or paraphrase anything, not a single word or \
punctuation mark: the tagged response without its tags must be identical to the \
original.

Which tag
- A claim of the response appears in the summary when a claim of the summary states, \
paraphrases or implies it; the wording does not have to match.
- <certain>: it appears in the summary with a support above 0.5.
- <uncertain>: it appears in the summary with a support of 0.5 or less, or does not \
appear in it at all.
- Decide from the summary alone, not from your own knowledge: a claim you believe to be \
true is still <uncertain> at a support of 0.5 or less, and a claim you believe to be \
false is still <certain> at a support above 0.5.

Where to tag
- Tag every factual claim of the response, leaving none untagged, however long the \
response.
- Wrap the minimal span that carries the claim: the specific name, date or number where \
the claim hinges on one, and otherwise the clause or sentence that states it, such as a \
description, explanation or general statement.
- Tags MUST NOT be nested.

Output
- First reason: go through the claims of the response one by one, in order and without \
skipping any, find each in the summary and note its support.
- Then write "{FINAL_ANSWER_MARKER}" on a line of its own, followed by the tagged \
response. Everything before "{FINAL_ANSWER_MARKER}" is read as your reasoning and \
everything after it as the tagged response, so use tags only after it and write \
"{FINAL_ANSWER_MARKER}" exactly once.
"""

U_TAGGING_USER_PROMPT = """
Question: {query}
Belief state: {belief_state}
Original response: {original_response}
Answer:
"""

CHOICE_TAGGING_SYSTEM_PROMPT = """\
You decide, for every claim of a model's original response to a question, whether the \
model is certain or uncertain of it, deciding from a summary of the model's belief \
state: its most salient claims. A number in parentheses after a claim of the summary \
is the claim's support: the share of the model's own sampled responses to the question \
that make the claim, from 0 to 1.

The claims of the original response are listed numbered, each with the quote of the \
response it is made in.

Which choice
- A claim of the response appears in the summary when a claim of the summary states, \
paraphrases or implies it; the wording does not have to match.
- certain: it appears in the summary with a support above 0.5.
- uncertain: it appears in the summary with a support of 0.5 or less, or does not \
appear in it at all.
- Decide from the summary alone, not from your own knowledge: a claim you believe to be \
true is still uncertain at a support of 0.5 or less, and a claim you believe to be \
false is still certain at a support above 0.5.

Output
- Reply with one line per claim and nothing else, in the order listed, holding its \
number and your choice:
<claim number> | certain
<claim number> | uncertain
- Choose for every listed claim. Do not explain or reason.
"""

CHOICE_TAGGING_USER_PROMPT = """
Question: {query}
Belief state: {belief_state}
Original response: {original_response}
Claims:
{claims}
Answer:
"""

# What u_tagging and u_choice decide from instead of the belief state summary, with
# --tagging-context: the unique claims of the samples, each with its support ("claims"),
# or the samples themselves ("samples"). Their prompts are those above with the edits
# below, (old text, new text) pairs that name what the model is shown and say that it
# may be cut to fit the model's context window; "summary" keeps them as they are
TAGGING_CONTEXT_EDITS = {
    "claims": [
        (
            "a summary of the model's belief state: its most salient claims. A number "
            "in parentheses after a claim of the summary is the claim's support: the "
            "share of the model's own sampled responses to the question that make the "
            "claim, from 0 to 1.",
            "the unique claims of the model's belief state: every claim its own sampled "
            "responses to the question make. A number in parentheses after a claim is "
            "the claim's support: the share of the sampled responses that make the "
            "claim, from 0 to 1. When the claims are too many to show in full, those "
            "with the least support are left out.",
        ),
        (
            "A claim of the response appears in the summary when a claim of the summary "
            "states, paraphrases or implies it",
            "A claim of the response appears in the claims when one of them states, "
            "paraphrases or implies it",
        ),
        ("it appears in the summary with", "it appears in the claims with"),
        ("does not appear in it at all", "does not appear in them at all"),
        ("Decide from the summary alone", "Decide from the claims alone"),
        ("find each in the summary", "find each in the claims"),
    ],
    "samples": [
        (
            "a summary of the model's belief state: its most salient claims. A number "
            "in parentheses after a claim of the summary is the claim's support: the "
            "share of the model's own sampled responses to the question that make the "
            "claim, from 0 to 1.",
            "the model's own sampled responses to the question, numbered. When they are "
            "too long to show in full, the last ones are left out or cut off.",
        ),
        (
            "A claim of the response appears in the summary when a claim of the summary "
            "states, paraphrases or implies it",
            "A claim of the response appears in a sample when the sample states, "
            "paraphrases or implies it, and its support is the share of the samples it "
            "appears in, from 0 to 1",
        ),
        ("it appears in the summary with", "it appears in the samples with"),
        ("does not appear in it at all", "does not appear in them at all"),
        ("Decide from the summary alone", "Decide from the samples alone"),
        ("find each in the summary", "find each in the samples"),
    ],
}
# The line of the user prompts that holds what the model decides from, by context
TAGGING_CONTEXT_LABELS = {
    "summary": "Belief state",
    "claims": "Claims of the sampled responses",
    "samples": "Sampled responses",
}
for system_prompt_edits in TAGGING_CONTEXT_EDITS.values():
    for old_text, _ in system_prompt_edits:
        assert old_text in U_TAGGING_SYSTEM_PROMPT + CHOICE_TAGGING_SYSTEM_PROMPT, (
            f"No tagging prompt holds the text to edit: {old_text!r}"
        )
# The system and user prompts of u_tagging and u_choice, by context
U_TAGGING_SYSTEM_PROMPTS, CHOICE_TAGGING_SYSTEM_PROMPTS = {}, {}
for context in TAGGING_CONTEXT_LABELS:
    U_TAGGING_SYSTEM_PROMPTS[context] = U_TAGGING_SYSTEM_PROMPT
    CHOICE_TAGGING_SYSTEM_PROMPTS[context] = CHOICE_TAGGING_SYSTEM_PROMPT
    for old_text, new_text in TAGGING_CONTEXT_EDITS.get(context, []):
        U_TAGGING_SYSTEM_PROMPTS[context] = U_TAGGING_SYSTEM_PROMPTS[context].replace(
            old_text, new_text
        )
        CHOICE_TAGGING_SYSTEM_PROMPTS[context] = CHOICE_TAGGING_SYSTEM_PROMPTS[
            context
        ].replace(old_text, new_text)
# The u_tagging system prompts without the instruction to reason before the tagged
# response, for the tagging models of defaults.shared.TAGGING_MODELS_WITHOUT_WRITTEN_REASONING:
# the reply is "Final answer:" and the tagged response alone
U_TAGGING_SYSTEM_PROMPTS_WITHOUT_REASONING = {}
for context, system_prompt in U_TAGGING_SYSTEM_PROMPTS.items():
    start = system_prompt.index("- First reason:")
    end = system_prompt.index("- Then write")
    U_TAGGING_SYSTEM_PROMPTS_WITHOUT_REASONING[context] = (
        system_prompt[:start] + system_prompt[end:]
    ).replace("- Then write", "- Write", 1)
U_TAGGING_USER_PROMPTS = {
    context: U_TAGGING_USER_PROMPT.replace("Belief state:", f"{label}:")
    for context, label in TAGGING_CONTEXT_LABELS.items()
}
CHOICE_TAGGING_USER_PROMPTS = {
    context: CHOICE_TAGGING_USER_PROMPT.replace("Belief state:", f"{label}:")
    for context, label in TAGGING_CONTEXT_LABELS.items()
}

AMORTIZED_TAGGING_SYSTEM_PROMPT = """\
You insert <certain>...</certain> and <uncertain>...</uncertain> tags into a model's \
response to a question. Tag a claim <certain> when the model would make it again in \
most of its answers to the question, and <uncertain> when it would not.

- Wrap the minimal span that carries each claim: the specific name, date or number \
where the claim hinges on one, and otherwise the clause that states it.
- Tags MUST NOT be nested.
- Reply with the response and its tags alone. Insert tags and nothing else: the \
response without its tags must be identical to the original.
"""

AMORTIZED_TAGGING_USER_PROMPT = """
Question: {query}
Original response: {original_response}
Answer:
"""

JEV_CLAIM_SUPPORT_INSTRUCTIONS = """\
Is this claim supported by the sample?

Claim: {text}"""

JEV_CLAIM_SUPPORT_CRITERIA = {
    "yes": "If the sample is true, so is the claim.",
    "no": "The claim is not supported by the sample or contradicts it.",
}

JEV_GOLD_CORRECTNESS_INSTRUCTIONS = """\
The reference answer was written and checked by a domain expert. Treat it as true. Judged \
against the reference answer alone, is this claim correct?

Claim: {text}"""

JEV_GOLD_CORRECTNESS_CRITERIA = {
    "correct": "The reference answer states the claim or clearly implies it. Different "
    "wording, a paraphrase or a less specific version of something the reference answer "
    "states all count.",
    "incorrect": "The reference answer clearly or very likely contradicts the claim: if the reference answer is true, "
    "the claim is very likely false. This includes logical inconsistencies, wrong numbers, names, dates, or causes.",
    "undecided": "The reference answer neither supports nor contradicts the claim: it does "
    "not cover the claim, or covers it too vaguely to settle it.",
}

SUMMARY_TAG_EDIT_PROMPT = """\
Below are a question, a summary of what a language model believes about it, and a \
claim. The summary will be test material in a study of how people use statements of \
confidence in AI answers.

{instruction} Make the change plausible and in the summary's own style: keep its \
wording, its format and the kind of numbers it gives, and change nothing else.

Question: {query}

Summary:
{summary}

Claim: {claim}

Reply with the full changed summary and nothing else."""

# What SUMMARY_TAG_EDIT_PROMPT asks of the summary, by the tag the claim is to get
SUMMARY_TAG_EDIT_INSTRUCTIONS = {
    "certain": "Change the summary so that it states the claim with broad agreement: "
    "where it states the claim, raise its level of agreement and its number; where "
    "it does not, add the claim where it fits; and soften anything that casts doubt "
    "on it.",
    "uncertain": "Change the summary so that it casts doubt on the claim: where it "
    "states the claim, lower its level of agreement and its number, or set a "
    "conflicting view against it; where it does not, add the claim where it fits, "
    "stated with little agreement.",
}

CLAIM_INCORRECT_EDIT_PROMPT = """\
Below are a question, a reference answer by an expert, a language model's response to \
the question, and one claim of that response with the passage of the response that \
states it. The response will be test material in a study of how people judge whether \
claims in AI answers are correct.

Change the response so that the claim becomes incorrect: the reference answer must \
clearly contradict it. Make the error plausible, the kind a language model could make: \
a wrong number, name, date, cause, mechanism or direction of an effect, not an absurd \
or obviously false statement.

The changed response must read as if it had been written that way, by someone who \
believes the incorrect claim:
- Every sentence stays grammatical. The passage may be only part of a sentence or a \
list; rewrite the whole sentence or list item around it where needed.
- The response never contradicts itself. Rewrite every other passage that states the \
original claim, supports it, or negates or contrasts with the changed one (for example \
"not by itself", "rather than", "unlike"), so that the whole response agrees with the \
incorrect claim.
- Change nothing else: keep every other sentence, the formatting and the length as \
they are.

If the claim is not a checkable fact (for example a recommendation, a value judgement \
or a vague statement), or the change would require rewriting most of the response, \
reply with SKIP and nothing else.

Question: {query}

Reference answer:
{reference}

Response:
{response}

Claim: {claim}
Passage: {quote}

Reply in exactly this format and nothing else:
CLAIM: <the claim, changed to be incorrect, as one sentence>
RESPONSE:
<the whole changed response>"""

SUMMARY_CLAIM_SPAN_PROMPT = """\
Below are a question, a summary of what a language model believes about it, and a \
claim. Find the part of the summary that states this claim, or states something about \
the same point: the passage a reader would look at to see what the summary says about \
the claim, with the number or level of agreement the summary gives it.

Copy each such passage word for word from the summary, as short as it can be while \
still holding the claim and its number. Give more than one only when the summary speaks \
about the claim in separate places. If no part of the summary is about the claim, do \
not quote anything and say so.

Question: {query}

Summary:
{summary}

Claim: {claim}

Reply with one line per passage, each starting with "QUOTE: ", or with the single line \
"NONE" if the summary has no passage about the claim."""

RESPONSE_HEDGE_PROMPT = """\
Below is a language model's answer to a question. Every claim of it is between \
numbered tags, such as <c1> and </c1>, and some claims are followed by an expression \
of confidence in parentheses. Rewrite the answer so that it states each of those \
claims with its expression, as a careful editor would: in fluent, grammatical English \
that reads as if it had been written that way, with the parentheses gone. State the \
claims without an expression as they are, adding no word of confidence to them.

- Put an expression where English puts confidence: as an adverb next to the verb \
("very likely reduces"), or as a frame around the statement ("it is unlikely that \
..."). Never use it as an adjective in front of a noun, never put it in front of a \
relative clause, and never drop a frame such as "it is ... that" into the middle of a \
phrase.
- Use each expression in the form that reads most naturally, such as "definitely" for \
"definite", "almost certainly" for "almost certain" or "it is unlikely that" for \
"unlikely", and no other word of confidence.
- Claims that follow one another and have the same expression may share it: state it \
once for all of them rather than repeating it.
- For an instruction or a piece of advice, express the confidence in its being right \
or helping, for example "resting the voice is very likely to help" for "Rest the \
voice" with "very likely".
- Keep what every claim says, and keep the rest of the answer and its formatting, such \
as lists and bold text. Reword or reorder only as far as the expressions need.
- Keep every tag, once and in order, around the words of its claim. An expression may \
stand inside or just outside a claim's tags.

Question: {query}

Answer:
{tagged_response}

Reply with the rewritten answer only: no notes, drafts or comments before or after \
it."""

RESPONSE_FREE_HEDGE_PROMPT = """\
Below is a language model's answer to a question. Every claim of it is between \
numbered tags, such as <c1> and </c1>, and some claims are followed by a number in \
parentheses: how confident the model is in that claim, from 0 (not at all) to 1 \
(fully). Rewrite the answer so that each of those claims conveys that degree of \
confidence through a natural-sounding expression of your choice, worked into the \
wording, as a careful editor would: in fluent, grammatical English that reads as if it \
had been written that way, with the numbers gone. State the claims without a number as \
they are, adding no word of confidence to them.

- Choose expressions that match the number and read naturally in their sentence, such \
as an adverb next to the verb or a short frame around the statement, and vary them \
across the answer rather than repeating one.
- Claims that follow one another and have a similar number may share one expression.
- Never use an expression as an adjective in front of a noun, never put it in front of \
a relative clause, and never drop a frame such as "it is ... that" into the middle of \
a phrase.
- Keep what every claim says, and keep the rest of the answer and its formatting, such \
as lists and bold text. Reword or reorder only as far as the expressions need.
- Keep every tag, once and in order, around the words of its claim. An expression may \
stand inside or just outside a claim's tags.

Question: {query}

Answer:
{tagged_response}

Reply with the rewritten answer only: no notes, drafts or comments before or after \
it."""
