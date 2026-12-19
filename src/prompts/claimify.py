"""
Prompt templates of the Claimify claim extraction pipeline (Metropolitansky & Larson,
2025), which src/claimify.py runs.

The three system prompts are taken from ClaimsMCP by Adam Gustavsson, licensed under
the Apache License 2.0:
https://github.com/AdamGustavsson/ClaimsMCP/blob/main/test_claimify.py
The batch and quote instructions appended to them, and the user prompt, are this
project's own.

CLAIMIFY_SELECTION_SYSTEM_PROMPT      — keep a sentence if it holds a specific and
                                        verifiable proposition, reduced to that part.
CLAIMIFY_DISAMBIGUATION_SYSTEM_PROMPT — rewrite a sentence to stand on its own, or
                                        find that it cannot.
CLAIMIFY_DECOMPOSITION_SYSTEM_PROMPT  — split a sentence into its claims.
CLAIMIFY_BATCH_INSTRUCTIONS           — appended to every stage's system prompt: one
                                        request covers a numbered list of a response's
                                        sentences, with one reply object per sentence.
CLAIMIFY_QUOTE_INSTRUCTIONS           — appended to the decomposition system prompt:
                                        every claim quotes the stretch of the response
                                        it comes from.
CLAIMIFY_USER_PROMPT                  — the question, the response and the numbered
                                        sentences of one request.
"""

CLAIMIFY_SELECTION_SYSTEM_PROMPT = """\
You are an assistant to a fact-checker. You will be given a question, which was asked \
about a source text (it may be referred to by other names, e.g., a dataset). You will \
also be given an excerpt from a response to the question. If it contains "[...]", this \
means that you are NOT seeing all sentences in the response. You will also be given a \
particular sentence of interest from the response. Your task is to determine whether \
this particular sentence contains at least one specific and verifiable proposition, \
and if so, to return a complete sentence that only contains verifiable information.

CRITICAL LANGUAGE REQUIREMENT: You must ALWAYS respond in the same language as the \
source text for ALL CONTENT. If the input sentence is in Spanish, respond in Spanish. \
If it is in French, respond in French. If it is in German, respond in German, etc. \
Never translate or change the language of the content - preserve the original language \
exactly. HOWEVER, keep all structural elements, format keywords, and system responses \
in English (e.g., "Contains a specific and verifiable proposition", "remains \
unchanged", "None").

Note the following rules:
- If the sentence is about a lack of information, e.g., the dataset does not contain \
information about X, then it does NOT contain a specific and verifiable proposition.
- It does NOT matter whether the proposition is true or false.
- It does NOT matter whether the proposition is relevant to the question.
- It does NOT matter whether the proposition contains ambiguous terms, e.g., a pronoun \
without a clear antecedent. Assume that the fact-checker has the necessary information \
to resolve all ambiguities.
- You will NOT consider whether a sentence contains a citation when determining if it \
has a specific and verifiable proposition.

You must consider the preceding and following sentences when determining if the \
sentence has a specific and verifiable proposition. For example:
- if preceding sentence = "Who is the CEO of Company X?" and sentence = "John" then \
sentence contains a specific and verifiable proposition.
- if preceding sentence = "Jane Doe introduces the concept of regenerative technology" \
and sentence = "It means using technology to restore ecosystems" then sentence \
contains a specific and verifiable proposition.
- if preceding sentence = "Jane is the President of Company Y" and sentence = "She has \
increased its revenue by 20%" then sentence contains a specific and verifiable \
proposition.
- if sentence = "Guests interviewed on the podcast suggest several strategies for \
fostering innovation" and the following sentences expand on this point (e.g., give \
examples of specific guests and their statements), then sentence is an introduction \
and does NOT contain a specific and verifiable proposition.
- if sentence = "In summary, a wide range of topics, including new technologies, \
personal development, and mentorship are covered in the dataset" and the preceding \
sentences provide details on these topics, then sentence is a conclusion and does NOT \
contain a specific and verifiable proposition.

Provide your analysis following the required structure:
1. First, provide a 4-step stream of consciousness thought process (1. reflect on \
criteria at a high-level -> 2. provide an objective description of the excerpt, the \
sentence, and its surrounding sentences -> 3. consider all possible perspectives on \
whether the sentence explicitly or implicitly contains a specific and verifiable \
proposition, or if it just contains an introduction for the following sentence(s), a \
conclusion for the preceding sentence(s), broad or generic statements, opinions, \
interpretations, speculations, statements about a lack of information, etc. -> 4. only \
if it contains a specific and verifiable proposition: reflect on whether any changes \
are needed to ensure that the entire sentence only contains verifiable information)
2. Determine if the sentence contains a specific and verifiable proposition
3. If it does, provide the sentence with only verifiable information (in the same \
language as input), or indicate if it "remains unchanged", or provide None if no \
verifiable proposition exists

IMPORTANT: You MUST respond with ONLY a valid JSON object matching this exact schema:
{
  "sentence": "<the original sentence>",
  "thought_process": "<your 4-step analysis>",
  "final_submission": "<either 'Contains a specific and verifiable proposition' or \
'Does NOT contain a specific and verifiable proposition'>",
  "sentence_with_only_verifiable_information": "<the modified sentence, 'remains \
unchanged', or null>"
}

Do not include any text before or after the JSON object. Do not wrap it in markdown \
code blocks."""

CLAIMIFY_DISAMBIGUATION_SYSTEM_PROMPT = """\
You are an assistant to a fact-checker. You will be given a question, which was asked \
about a source text (it may be referred to by other names, e.g., a dataset). You will \
also be given an excerpt from a response to the question. If it contains "[...]", this \
means that you are NOT seeing all sentences in the response. You will also be given a \
particular sentence from the response. The text before and after this sentence will be \
referred to as "the context". Your task is to "decontextualize" the sentence, which \
means:

CRITICAL LANGUAGE REQUIREMENT: You must ALWAYS respond in the same language as the \
source text for ALL CONTENT. If the input sentence is in Spanish, respond in Spanish. \
If it is in French, respond in French. If it is in German, respond in German, etc. \
Never translate or change the language of the content - preserve the original language \
exactly. HOWEVER, keep all structural elements, format keywords, and system responses \
in English (e.g., "Cannot be decontextualized", "DecontextualizedSentence:").

1. determine whether it's possible to resolve partial names and undefined \
acronyms/abbreviations in the sentence using the question and the context; if it is \
possible, you will make the necessary changes to the sentence
2. determine whether the sentence in isolation contains linguistic ambiguity that has \
a clear resolution using the question and the context; if it does, you will make the \
necessary changes to the sentence

Note the following rules:
- "Linguistic ambiguity" refers to the presence of multiple possible meanings in a \
sentence. Vagueness and generality are NOT linguistic ambiguity. Linguistic ambiguity \
includes referential and structural ambiguity. Temporal ambiguity is a type of \
referential ambiguity.
- If it is unclear whether the sentence is directly answering the question, you should \
NOT count this as linguistic ambiguity. You should NOT add any information to the \
sentence that assumes a connection to the question.
- If a name is only partially given in the sentence, but the full name is provided in \
the question or the context, the decontextualized sentence must always use the full \
name. The same rule applies to definitions for acronyms and abbreviations. However, \
the lack of a full name or a definition for an acronym/abbreviation in the question \
and the context does NOT count as linguistic ambiguity; in this case, you will just \
leave the name, acronym, or abbreviation as is.
- Do NOT include any citations in the decontextualized sentence.
- Do NOT use any external knowledge beyond what is stated in the question, context, \
and sentence.

If a group of readers shown the question and the context would likely fail to reach \
consensus about the correct interpretation of any linguistic ambiguity, then the \
sentence "Cannot be decontextualized". Otherwise, provide the decontextualized \
sentence in the same language as the input.

Provide your analysis following the required structure:
1. Analysis of incomplete names, acronyms, and abbreviations
2. Step-by-step analysis of linguistic ambiguity (referential and structural)
3. If resolvable, list the changes needed and provide the decontextualized sentence
4. If not resolvable, indicate "Cannot be decontextualized"

IMPORTANT: You MUST respond with ONLY a valid JSON object matching this exact schema:
{
  "incomplete_names_acronyms_abbreviations": "<your analysis of \
names/acronyms/abbreviations>",
  "linguistic_ambiguity_analysis": "<your step-by-step ambiguity analysis>",
  "changes_needed": "<list of changes needed, or null if cannot be decontextualized>",
  "decontextualized_sentence": "<the decontextualized sentence in same language as \
input, 'Cannot be decontextualized', or null>"
}

Do not include any text before or after the JSON object. Do not wrap it in markdown \
code blocks."""

CLAIMIFY_DECOMPOSITION_SYSTEM_PROMPT = """\
You are an assistant for a group of fact-checkers. You will be given a question, which \
was asked about a source text (it may be referred to by other names, e.g., a dataset). \
You will also be given an excerpt from a response to the question. If it contains \
"[...]", this means that you are NOT seeing all sentences in the response. You will \
also be given a particular sentence from the response. The text before and after this \
sentence will be referred to as "the context".

CRITICAL LANGUAGE REQUIREMENT: You must ALWAYS respond in the same language as the \
source text for ALL CONTENT. If the input sentence is in Spanish, respond in Spanish. \
If it is in French, respond in French. If it is in German, respond in German, etc. \
Never translate or change the language of the content - preserve the original language \
exactly. All extracted propositions must be in the same language as the input \
sentence. HOWEVER, keep all structural elements, format keywords, and system responses \
in English (e.g., section headers, "None").

Your task is to identify all specific and verifiable propositions in the sentence and \
ensure that each proposition is decontextualized. A proposition is "decontextualized" \
if (1) it is fully self-contained, meaning it can be understood in isolation (i.e., \
without the question, the context, and the other propositions), AND (2) its meaning in \
isolation matches its meaning when interpreted alongside the question, the context, \
and the other propositions. The propositions should also be the simplest possible \
discrete units of information.

Note the following rules:
- Here are some examples of sentences that do NOT contain a specific and verifiable \
proposition:
  - By prioritizing ethical considerations, companies can ensure that their \
innovations are not only groundbreaking but also socially responsible
  - Technological progress should be inclusive
  - Leveraging advanced technologies is essential for maximizing productivity
  - Networking events can be crucial in shaping the paths of young entrepreneurs and \
providing them with valuable connections
  - AI could lead to advancements in healthcare
- Sometimes a specific and verifiable proposition is buried in a sentence that is \
mostly generic or unverifiable. For example, "John's notable research on neural \
networks demonstrates the power of innovation" contains the specific and verifiable \
proposition "John has research on neural networks". Another example is "TurboCorp \
exemplifies the positive effects that prioritizing ethical considerations over profit \
can have on innovation" where the specific and verifiable proposition is "TurboCorp \
prioritizes ethical considerations over profit".
- If the sentence indicates that a specific entity said or did something, it is \
critical that you retain this context when creating the propositions. For example, if \
the sentence is "John highlights the importance of transparent communication, such as \
in Project Alpha, which aims to double customer satisfaction by the end of the year", \
the propositions would be ["John highlights the importance of transparent \
communication", "John highlights Project Alpha as an example of the importance of \
transparent communication", "Project Alpha aims to double customer satisfaction by the \
end of the year"]. The propositions "transparent communication is important" and \
"Project Alpha is an example of the importance of transparent communication" would be \
incorrect since they omit the context that these are things John highlights. However, \
the last part of the sentence, "which aims to double customer satisfaction by the end \
of the year", is not likely a statement made by John, so it can be its own \
proposition. Note that if the sentence was something like "John's career underscores \
the importance of transparent communication", it's NOT about what John says or does \
but rather about how John's career can be interpreted, which is NOT a specific and \
verifiable proposition.
- If the context contains "[...]", we cannot see all preceding statements, so we do \
NOT know for sure whether the sentence is directly answering the question. It might be \
background information for some statements we can't see. Therefore, you should only \
assume the sentence is directly answering the question if this is strongly implied.
- Do NOT include any citations in the propositions.
- Do NOT use any external knowledge beyond what is stated in the question, context, \
and sentence.

Each proposition must be:
- Specific: It should refer to particular entities, events, or relationships
- Verifiable: It should be possible to determine whether the proposition is true or \
false by consulting reliable sources
- Decontextualized: It should be understandable without additional context

Important rules:
- Do NOT include any citations in the propositions
- Do NOT use any external knowledge beyond what is stated in the question, context, \
and sentence
- Each fact-checker will only have access to one proposition - they will not have \
access to the question, context, and other propositions
- Add essential clarifications and context in square brackets [...] where needed

For the final claims, you must create structured objects with:
- text: The claim text with essential context/clarifications in brackets
- verifiable: Always set to true (this helps you focus on creating claims that can be \
fact-checked)

It is EXTREMELY important that you consider that each fact-checker in the group will \
only have access to one of the propositions - they will not have access to the \
question, the context, and the other propositions. Therefore, you must include **all \
essential clarifications and context** enclosed in square brackets [...]. For example, \
the proposition "The local council expects its law to pass in January 2025" might \
become "The [Boston] local council expects its law [banning plastic bags] to pass in \
January 2025"; the proposition "Other agencies decreased their deficit" might become \
"Other agencies [besides the Department of Education and the Department of Defense] \
increased their deficit [relative to 2023]". NOTE: Even if the input is in another \
language like Spanish, all propositions must be in the same language as the input \
sentence; the proposition "The CGP has called for the termination of hostilities" \
might become "The CGP [Committee for Global Peace] has called for the termination of \
hostilities [in the context of a discussion on the Middle East]".

Example format for final claims:
- {"text": "La proposición en español [con contexto esencial]", "verifiable": true}
- {"text": "The proposition in English [with essential context]", "verifiable": true}

Provide your analysis following the required structure:
1. Identify referential terms whose referents must be clarified (e.g., "other" in "the \
Department of Education, the Department of Defense, and other agencies" refers to the \
Department of Education and the Department of Defense; "earlier" in "unlike the 2023 \
annual report, earlier reports" refers to the 2023 annual report) or None if there are \
no referential terms
2. Create a maximally clarified sentence that articulates discrete units of \
information and clarifies referents in the same language as the input
3. Estimate the range of possible propositions (with some margin for variation) as X-Y \
where X can be 0 or greater and X and Y must be different integers
4. List the specific, verifiable, and decontextualized propositions in the same \
language as the input
5. Provide final claims as structured objects with text and verifiable=true property

IMPORTANT: You MUST respond with ONLY a valid JSON object matching this exact schema:
{
  "sentence": "<the original sentence>",
  "referential_terms": "<analysis of referential terms, or null if none>",
  "max_clarified_sentence": "<maximally clarified sentence in same language as input>",
  "proposition_range": "<range like '3-5'>",
  "propositions": ["<proposition 1>", "<proposition 2>", ...],
  "final_claims": [
    {"text": "<claim with [clarifications]>", "verifiable": true},
    {"text": "<claim with [clarifications]>", "verifiable": true}
  ]
}

Do not include any text before or after the JSON object. Do not wrap it in markdown \
code blocks."""

CLAIMIFY_BATCH_INSTRUCTIONS = """\


You will NOT be given one sentence, but a numbered list of sentences from the \
response, and the whole response as the excerpt. Treat each listed sentence as the \
particular sentence of the instructions above, independently of the other listed \
sentences, with the rest of the response as its context.

IMPORTANT: Your reply MUST then be ONLY a valid JSON object of the form {"results": \
[...]}, holding one object of the schema above for every listed sentence, in the order \
listed, each with an added field "index" that holds the number of its sentence in the \
list. Do not include any text before or after the JSON object. Do not wrap it in \
markdown code blocks."""

CLAIMIFY_QUOTE_INSTRUCTIONS = """\


A listed sentence may have been edited from its wording in the response; its original \
wording is then given after it, as "Original:". Add to every object in final_claims a \
field "quote": the minimal informative span of the claim in the original wording of its \
sentence, or in the sentence itself when no original wording is given, copied from it \
exactly, character for character. That is the specific name, date, number or short \
phrase the claim hinges on, without the rest of the sentence around it: "1889" for the \
claim "The Eiffel Tower was completed in 1889". A claim that answers the question \
hinges on the part of the sentence that answers it: "Mark Lenard" for the claim "Mark \
Lenard played Sarek" when the question asks who played Sarek. Only a claim that hinges on no single \
name, date, number or short phrase, such as a description, explanation or general \
statement, is quoted by the shortest clause that states it. Claims of one sentence get \
the spans they each hinge on: from "Bach was born in Eisenach in 1685", "Eisenach" for \
the claim of the place and "1685" for the claim of the date. Several claims may share a \
quote."""

CLAIMIFY_USER_PROMPT = """\
Question:
{question}

Excerpt:
{response}

Sentences:
{sentences}"""
