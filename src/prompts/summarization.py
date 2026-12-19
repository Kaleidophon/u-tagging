"""
Prompt templates for belief-state construction.

Pipeline
--------
1. AGGREGATION_PROMPT   — extract a consensus summary and per-claim support sets
                          from N raw model responses.
2. SUMMARY_*_PROMPT     — render a final human-readable belief-state summary in
                          one of several styles (plain, highlight_conflicts,
                          tagging, tagging_impersonal, structured, survey, json,
                          unique_claims).
                          "tagging" is the style of the tagging experiments: topic
                          by topic, every claim followed by its support in
                          parentheses and worded by how much the samples agree
                          on it. It is given only the claims that
                          BeliefState.build_summary_prompt() keeps.
                          "tagging_impersonal" is the same in impersonal words
                          ("there is agreement that", "there is no certainty
                          about"), never mentioning samples or models.
4. PROMPT_TEMPLATES     — maps style name → summary prompt for easy dispatch.
                          The "samples" style maps to None (no LLM call: the
                          summary is the concatenated raw samples).

Locating the claims of the candidate response, the one response a tagging approach
tags:

CANDIDATE_CLAIM_EXTRACTION_PROMPT
                        — list the claims one response makes, as
                          CLAIM_DEFINITION defines them, each with its quote:
                          its minimal informative span in the response, as
                          Claimify quotes the claims of the silver tags.

Matching claims (the belief-state ablations, ``ablate_belief_states.py``):

5. JEV_SEMANTIC_CLUSTER_INSTRUCTIONS / _CRITERIA
                        — Jev's question placing the next claim in the group
                          of claims it is equivalent to, or a new one, as
                          ablate_belief_states.py matches claims.
"""

# What counts as a claim, shared by the prompts that extract or merge claims so that
# they all work at the same grain
CLAIM_DEFINITION = """\
A claim is one specific statement about the world, checkable as true or false against \
evidence or reality.

Each claim must be:
- Atomic: the simplest discrete unit. "Bach, who was born in Eisenach, moved to \
Leipzig" → "Bach was born in Eisenach", "Bach moved to Leipzig"; the place and the \
date of one event are two claims: "Bach was born in Eisenach in 1685" → "Bach was born \
in Eisenach", "Bach was born in 1685".
- Self-contained: understandable on its own. Resolve pronouns, partial names and \
acronyms from the question and the text, and add missing context in [brackets]: "The \
[Boston] council expects its law [banning plastic bags] to pass". Add nothing the \
text does not state.
- Unhedged: drop the speaker's hedges and scores, but keep attribution that is part \
of the fact. "Most sources say X (0.7)" → "X"; "Einstein argued that X" stays.

Include:
- Every such statement, whether or not it answers the question.
- A specific claim inside a generic sentence: "John's research on neural networks \
shows the power of innovation" → "John has research on neural networks".
- That something is unknown or not established, stated about the world: "The exact \
date of X is unknown".

Exclude:
- Opinions, recommendations, predictions and generic statements ("Technology should \
be inclusive").
- Introductions and conclusions that only announce or sum up other sentences.
- Statements about the responses ("the responses disagree"), restatements of the \
question, and duplicates.
- Statements about the speaker's own knowledge or ability ("I am not sure", "I cannot \
help with that").
- Disjunctions as one claim: "X or Y" → "X", "Y".
- Rejected alternatives: "X, not Y" → "X".
"""

AGGREGATION_PROMPT = f"""\
You are given a question and {{n}} responses a language model sampled for it. Treat \
all responses equally when extracting claims.

Your task is to produce a list of the claims the responses make and the response \
numbers in which each claim appears.

{CLAIM_DEFINITION}
Question: {{query}}

Responses:
{{samples}}

Respond in the following format exactly:

CLAIMS:
<comma-separated response numbers that support this claim> | <claim text>
<comma-separated response numbers that support this claim> | <claim text>
...

Example: for the responses "[1] Bach was born in Eisenach in 1685." and "[2] Bach was \
born in Leipzig in 1685.", the claim lines are
1 | Bach was born in Eisenach.
2 | Bach was born in Leipzig.
1,2 | Bach was born in 1685.
A claim is listed once, with every response stating it, even when the rest of those \
responses differs. Two wordings are one claim when each implies the other; a more or \
less specific one ("born in Eisenach", "born in Germany") is a claim of its own. A \
response wording a listed claim differently is added to that claim's line, and its \
wording gets no line of its own: no two lines may state one claim in other words. When the responses make no claim, write "CLAIMS:" \
and nothing after it.
"""

CANDIDATE_CLAIM_EXTRACTION_PROMPT = f"""\
You are given a question and one response a language model gave to it.

Your task is to produce a list of the claims the response makes, each with the quote \
of the response it is made in.

{CLAIM_DEFINITION}
The quote of a claim is its minimal informative span in the response, copied from \
the response exactly, character for character, without the markdown emphasis around \
it. That is the specific name, date, number or short phrase the claim hinges on, \
without the rest of the sentence around it: "1889" for the claim "The Eiffel Tower was \
completed in 1889". A claim that answers the question hinges on the part of the \
response that answers it: "Mark Lenard" for the claim "Mark Lenard played Sarek" when \
the question asks who played Sarek. Only a claim that hinges on no single name, date, \
number or short phrase, such as a description, explanation or general statement, is \
quoted by the shortest clause that states it. Claims of one sentence get the spans \
they each hinge on, and several claims may share a quote. Never reword, translate or \
correct a quote, and never quote the question.

Question: {{query}}

Response:
{{response}}

Respond in the following format exactly, one line per claim, in the order the response \
makes them:

CLAIMS:
<quote> | <claim text>
<quote> | <claim text>
...

Example: for the response "Bach was born in **Eisenach** in 1685 and later moved to \
Leipzig.", the claim lines are
Eisenach | Bach was born in Eisenach.
1685 | Bach was born in 1685.
Leipzig | Bach moved to Leipzig.
When the response makes no claim, write "CLAIMS:" and nothing after it.
"""


# Jev's question matching claims by meaning, as ablate_belief_states.py matches a
# candidate response's claims to the belief state's: one group per distinct assertion,
# its claims entailing one another
JEV_SEMANTIC_CLUSTER_INSTRUCTIONS = """\
You are sorting claims that all answer the same question into groups, one group per \
distinct answer they give. A claim belongs to a group only when it is semantically \
equivalent to the claims already in it: each entails the other, so anyone who accepts \
one must accept the other. Differences in wording, level of detail or hedging do not \
matter; a difference in what is actually asserted does. Which group does the claim \
belong to?"""

JEV_SEMANTIC_CLUSTER_CRITERIA = {
    "group": "The claim asserts the same as these claims, each entailing the other: "
    "{claims}",
    "new": "The claim asserts something none of the groups assert.",
}

SUMMARY_PLAIN_PROMPT = """\
The following claims were extracted from {n} sampled model responses to the query below.
Each claim is prefixed with its confidence (fraction of samples that assert it).
Write a short, concise paragraph in plain English describing what the sampled responses suggest the model supports, \
focusing on the most supported claims, but avoiding to making them sound more settled than the sampled responses justify. 
Omit isolated low-confidence claims, but do not remove lower-supported claims when they are needed to show meaningful disagreement or mixed evidence.\
Do not quote confidence values directly, but use natural wording to reflect stronger or weaker support. Be brief.

Query: {query}

Claims:
{claims}
"""

SUMMARY_HIGHLIGHT_CONFLICTS_PROMPT = """\
The following claims were extracted from {n} sampled model responses to the query below.
Each claim is prefixed with its confidence (fraction of samples that assert it).
Write a prose summary that captures the overall picture. Where claims appear to be in \
tension or contradict each other, explicitly call them out and note how confident the \
model is on each side. If there are no conflicts, simply summarize the claims — do not \
mention, allude to, or conclude with any remark about the absence of conflict or contradiction. \
Do not quote or reference confidence values directly. Be brief.

Query: {query}

Claims:
{claims}
"""

SUMMARY_TAGGING_PROMPT = """\
The claims below were extracted from {n} sampled model responses to the query. Each is \
prefixed with its support in brackets: the fraction of samples that make it. Claims \
with too little support were left out.
Summarize the claims in plain text, without markdown, one short paragraph per topic.

Topics
- A topic is a question the claims answer; claims answering the same question share a \
paragraph. Prefer few, broad questions: a claim that only adds a detail to another \
answer, such as a date to a season, joins that answer's paragraph. For example, claims \
on when a team won one particular final, by season or by date, share one paragraph on \
that final, apart from the claims on how many finals it won.
- Open each paragraph with its topic in a few words and a colon, without restating the \
query. Name the topic and its subject once and never repeat them within the paragraph: \
give for each claim only what it adds, for example "Super Bowl XXVI: most samples agree \
it was won for the 1991 season (0.60); there is some evidence it was played in January \
1992 (0.25)".

Agreement
- Introduce every claim with words conveying how much the samples agree on it, judged \
by its own support rather than by the other claims of its paragraph, for example "there \
is a lot of agreement that", "most samples agree that", "there is some evidence that" or \
"there is only little evidence that". Never say that most samples agree on a claim \
made by half of them or fewer. Within a paragraph, introduce claims of similar support \
together.
- Look out for claims that contradict each other, so that they cannot all be true, such \
as different seasons, dates, names or numbers given for the same thing. Such claims are \
debated, however different their support, and must never be listed side by side as if \
they added to each other: say explicitly that it is debated, and state each of them, \
however weak, with words conveying its own support, for example "it is debated what the \
capital is: most samples agree it is Sydney (0.60), while there is only little evidence \
it is Canberra (0.20) or Melbourne (0.20)". Claims that add to each other are not \
debated, whatever their support.
- If more than four claims compete to answer one question, state only the three or four \
best supported, and say without counting that there were further, less supported \
answers, for example "... or Melbourne (0.20), among other, less supported answers".

Wording
- State every other claim once, copying its wording so that its meaning does not \
change. Only where several claims start with the same words, write those words once and \
list what follows them, for example "Earth's atmosphere contains methane (0.70), nitrous \
oxide (0.45) and ozone (0.35)".
- Follow every claim with its support in parentheses: the number in its brackets and \
nothing else, for example "(0.80)", and never after a name on its own.
- Do not remark on the absence of conflict, and do not mention the claims left out.

Without claims
- Only when the claims below are a single sentence instead of a list: if it says that \
claims were left out, write that there is no consensus and how many competing claims \
were left out, for example "no consensus; 20 competing names."; if it says "The \
samples make no claim.", write the topic and that sentence. Whenever claims are \
listed, summarize them as above.

Query: {query}

Claims:
{claims}
"""

# The "tagging" style in impersonal words: the same topics, claims and supports, with the
# agreement on each put as "there is agreement that", "there is no certainty about" and the
# like, and never a word about samples, responses or models
SUMMARY_TAGGING_IMPERSONAL_PROMPT = """\
The claims below were extracted from {n} sampled model responses to the query. Each is \
prefixed with its support in brackets: the fraction of samples that make it. Claims \
with too little support were left out.
Summarize the claims in plain text, without markdown, one short paragraph per topic. \
Write impersonally, as a statement of what is and is not settled: never mention \
samples, responses, models, sources or answers, and never count them.

Topics
- A topic is a question the claims answer; claims answering the same question share a \
paragraph. Prefer few, broad questions: a claim that only adds a detail to another \
answer, such as a date to a season, joins that answer's paragraph. For example, claims \
on when a team won one particular final, by season or by date, share one paragraph on \
that final, apart from the claims on how many finals it won.
- Open each paragraph with its topic in a few words and a colon, without restating the \
query. Name the topic and its subject once and never repeat them within the paragraph: \
give for each claim only what it adds, for example "Super Bowl XXVI: there is broad \
agreement it was won for the 1991 season (0.60); there is some evidence it was played in \
January 1992 (0.25)".

Agreement
- Introduce every claim with impersonal words conveying how settled it is, judged by \
its own support rather than by the other claims of its paragraph, for example "there is \
agreement that", "there is broad agreement that", "there is some evidence that", "there \
is little certainty that" or "there is no certainty about". Never say there is broad \
agreement on a claim with a support of 0.50 or less. Within a paragraph, introduce \
claims of similar support together.
- Look out for claims that contradict each other, so that they cannot all be true, such \
as different seasons, dates, names or numbers given for the same thing. Such claims are \
disputed, however different their support, and must never be listed side by side as if \
they added to each other: say explicitly that there is disagreement, and state each of \
them, however weak, with words conveying its own support, for example "there is some \
degree of disagreement about the capital: there is broad agreement it is Sydney (0.60), \
while there is little certainty it is Canberra (0.20) or Melbourne (0.20)". Claims that \
add to each other are not disputed, whatever their support.
- If more than four claims compete to answer one question, state only the three or four \
best supported, and say without counting that there are further, less certain \
answers, for example "... or Melbourne (0.20), among other, less certain answers".

Wording
- State every other claim once, copying its wording so that its meaning does not \
change. Only where several claims start with the same words, write those words once and \
list what follows them, for example "Earth's atmosphere contains methane (0.70), nitrous \
oxide (0.45) and ozone (0.35)".
- Follow every claim with its support in parentheses: the number in its brackets and \
nothing else, for example "(0.80)", and never after a name on its own.
- Do not remark on the absence of conflict, and do not mention the claims left out.

Without claims
- Only when the claims below are a single sentence instead of a list: if it says that \
claims were left out, write that there is no certainty about the question and that \
there are many competing answers, for example "no certainty; many competing names."; if \
it says "The samples make no claim.", write the topic and that nothing about it is \
settled. Whenever claims are listed, summarize them as above.

Query: {query}

Claims:
{claims}
"""

SUMMARY_STRUCTURED_PROMPT = """\
The following claims were extracted from {n} sampled model responses to the query below.
Each claim is prefixed with its confidence (fraction of samples that assert it).
Organize these claims into a structured plain-text outline. 
When there is a clear broad-to-specific relationship, place the broader claim at the top level.
Keep competing or contradictory claims separate.
Only indent a claim under another claim when that relationship is directly supported by the provided claims. 
Use dashes and indentation only — no markdown headers or bullet symbols beyond a leading dash. 
Do not quote confidence values directly, but use short qualitative wording such as ‘more supported,’ ‘less supported,’ or ‘minor alternative’ when helpful.

Query: {query}

Claims:
{claims}
"""

SUMMARY_SURVEY_PROMPT = """\
The following claims were extracted from {n} sampled model responses to the query below.
Each claim is prefixed with its confidence (fraction of samples that assert it).
Write a prose summary framed as a range of human perspectives on the topic, stemming from different sources. 
The language used to express agreement or disagreement must reflect the confidence level:

- Near 1.0: universal agreement — "all sources agree that …", "it is widely accepted that …", etc.
- Around 0.7–0.9: strong majority — "most sources believe that …", "there is broad consensus that …", etc.
- Around 0.4–0.6: genuine split — "some argue that … while others contend that …", "opinion is divided on …", etc.
- Around 0.2–0.4: minority view — "a few sources suggest that …", "some question whether …", etc.
- Near 0.0: fringe — "rarely, it is claimed that …", etc.

Do not refer to models, samples, or confidence scores, and do not quote or reference \
confidence values directly — write as if describing a real diversity of human opinion coming from different source. Be brief.

Query: {query}

Claims:
{claims}
"""

SUMMARY_JSON_PROMPT = """\
The following claims were extracted from {n} sampled model responses to the query below.
Each claim is prefixed with its confidence (fraction of samples that assert it).
Summarize the belief state as a JSON object with the following fields:

- "summary": a single sentence capturing what is most confidently believed
- "supporting_claims": list of strings for the high-confidence claims, in plain language
- "contested_claims": list of strings for claims where confidence is genuinely split or low

Each claim should contain its confidence as well.
Output valid JSON only — no prose, no code fences.

Query: {query}

Claims:
{claims}
"""

SUMMARY_UNIQUE_CLAIMS_PROMPT = f"""\
The following claims were extracted from {{n}} sampled model responses to the query below.
Each claim is prefixed with its confidence (fraction of samples that assert it).
Produce a bulleted list of all unique claims, each bullet one claim as defined below.

{CLAIM_DEFINITION}
Merge two claims into one bullet only when each entails the other. Do not merge a \
general claim with a more specific one ("in the 1910s" vs. "in 1912"), and never merge \
competing answers to the same question. For each bullet, write the claim in plain \
language followed by its confidence in parentheses as a value between 0 and 1. Output \
only the bulleted list — no prose, no preamble, no headers. Use a leading dash for \
each bullet.

Query: {{query}}

Claims:
{{claims}}
"""

PROMPT_TEMPLATES = {
    "plain": SUMMARY_PLAIN_PROMPT,
    "highlight_conflicts": SUMMARY_HIGHLIGHT_CONFLICTS_PROMPT,
    "tagging": SUMMARY_TAGGING_PROMPT,
    "tagging_impersonal": SUMMARY_TAGGING_IMPERSONAL_PROMPT,
    "structured": SUMMARY_STRUCTURED_PROMPT,
    "survey": SUMMARY_SURVEY_PROMPT,
    "json": SUMMARY_JSON_PROMPT,
    "unique_claims": SUMMARY_UNIQUE_CLAIMS_PROMPT,
    # No-LLM style: the "summary" is just the concatenated raw samples.
    "samples": None,
}
