# The u-tagging study app

The Flask app the human evaluation study of u-tagging ran on. Run it from this directory with `uv run python app.py`.

## Managing study questions

Question content is kept separately from the app, in a question bank: the study's is `study_questions/` (see below). Add one UTF-8 JSON file per question, for example `study_questions/s051.json`. Each file is loaded automatically when the Flask app starts. The app includes every question in the bank for each participant and shuffles their order; there is no separate question-count setting to update.

Use this shape for each file:

```json
{
  "id": "q004",
  "field": "Biology",
  "question": "Write the question shown to the participant.",
  "target": {
    "text": "The claim the participant will judge",
    "correct": true
  },
  "segments": [
    {
      "t": "Plain-text version of this answer segment.",
      "h": "Hedged version of this answer segment.",
      "c": 0.92,
      "s": "Belief summary shown on hover in group 4."
    }
  ]
}
```

- Give every question a unique `id`; use a filename ending in `.json`.
- `target.correct` is the ground-truth answer and must be `true` or `false`. It is used to score answers and is not sent to the participant's browser.
- Add one `segments` entry for each claim in the answer. The `t` text is used for plain text and as the base for color, label, and numerical renderings. `h` supplies the hedging rendering, `c` is the model confidence from `0` to `1`, and `s` is the group 4 belief summary.
- An optional `"attention_check": true` marks an easy verification question; the study's are `a001`–`a003` in `attention_checks/`. They are mixed into every participant's randomized sequence, from the middle on. The app records whether each attention-check answer was both correct and marked as already known.

The app validates files at startup and reports the filename and invalid field when a question is malformed. Restart Flask after adding or editing question files so it reloads the bank.

The number shown to a participant is determined by the number of valid question files in the bank. Question order is randomized for each participant. Trial exports include both `question_order` (the stable order in the question bank) and `shown_order` (the position in which the participant saw it).

For groups 3 and 4, the two style cards are rendered using a different question from the same field when one is available, otherwise another question in the bank. The participant then sees the current question in their selected style. Add more questions in the same field to provide more related preview examples.

Group 2 randomly assigns one of the four uncertainty tag styles to each question, balancing assignments across non-test group 2 participants. After each answer and correctness/reward feedback, participants are reminded which style they saw and report whether they would have preferred a different style and, if so, which of the other three. The CSV export includes `preferred_different` and `preferred_style` for each trial; when `preferred_different` is false, `preferred_style` is the style they saw.

The participant flow shows study overview and consent first, demographic questions second, and task onboarding third. The same consent text is available in [`consent.txt`](./consent.txt) for the study materials. Participants must answer every demographic question (age group, gender, country of residence, education, and AI-chatbot use). Onboarding instructions are tailored by group: groups 3 and 4 compare and select a style before each answer, while group 2 sees answers annotated in one of the four styles and reports style preference afterward. Correctness and points outcome feedback appears as a popup over the submitted question. The final cumulative reward is stored in `participants.reward` and `participants.final_reward_cents` and included in trial exports.

## Question banks

Every bank uses a database of its own, `study_<folder>.db`, and the bank name is stored with each participant and included in the trial CSV export. `--question-bank` selects another bank, and `--database` an explicit database path.

## Question page

The parts of a question are shown one at a time: the confidence slider once the claim is judged correct or wrong, whether the participant already knew the answer once the slider is touched, and Continue once that is answered. With the debug toggle on, all parts show at once.

## Converting the u-tagging study data

`scripts/create_u_tagging_study_data.py` (run from the repository root as `python -m scripts.create_u_tagging_study_data`) writes the study's questions, one claim per item, with Faithful (choice) tags and Jev's correctness labels. Convert its output directory into the `study_questions/` bank, together with the attention checks of `attention_checks/`:

```sh
uv run python convert_jsonl.py --study-data ../results/study/questions
uv run python app.py
```

`study_questions/` is the app's default bank (`DEFAULT_QUESTION_BANK` in `study_rules.py`), with its own database `study_study_questions.db`. Each question carries `aligned`, whether its claim's uncertainty agrees with its correctness (certain and correct, or uncertain and incorrect). The app never sends it to the browser, but uses it to order the questions: every participant gets their own shuffled order, which starts with `NUM_ALIGNED_FIRST` (4) aligned questions; the attention checks keep their places from the middle on.

Each question is the candidate response split at its tagged claims. A claim segment has its tag as `c` (`0.9` certain, `0.4` uncertain: placeholders for the styles, not calibrated confidences), a `(likely)`/`(possibly)` hedge as `h`, and `spans`: the `[start, end]` character offsets of the passages of the item's `summary` that the judge quoted for the claim. Text between claims is a plain segment with only `t`. `target_segment` is the index of the segment holding the question's claim: on the question page that claim is underlined in violet in the answer (a text underline, which no uncertainty style uses), and the span as it reads in the answer follows the judgment question in parentheses, as “(Original span: …)”. For banks whose target claim is drawn per participant, the app sets `target_segment` itself. `target.correct` is Jev's label of the question's claim against the expert answer. Where each question came from (record, tag, label, agreement, whether its summary was edited) is kept in `study_questions/.study_sources.jsonl`, which the app does not read.

In group 4, hovering over a claim of an item with a `summary` shows the summary in the note, with the claim's passages marked and everything else greyed out; a claim without passages shows its `s` ("The summary does not discuss this claim.") above the greyed-out summary. Items without a `summary`, such as the onboarding examples, keep their plain `s` note.

## Previewing a specific group locally

Normal participants continue to receive a balanced random assignment. To preview a group locally without adding the test session to assignment counts or the CSV export, start the local server with the test override explicitly enabled:

```sh
ALLOW_TEST_GROUP_OVERRIDE=1 uv run python app.py
```

Open the local study with `?test_group=3` or `?test_group=4`, for example `http://127.0.0.1:5000/?test_group=3`. Groups 1 and 2 can be previewed the same way. The test page displays a `TEST PREVIEW` label; test participants are saved so the trial flow works, but are ignored by real participant balancing and excluded from `/admin/export.csv`.

Do not enable `ALLOW_TEST_GROUP_OVERRIDE` on a public/deployed study server. The override is also restricted to requests from the local machine.

## Viewing and exporting the responses

The responses are at `/admin/view` and `/admin/export.csv`, for example `http://127.0.0.1:5000/admin/export.csv?key=<key>`, where the key is the `ADMIN_KEY` environment variable (`change-me` when unset; set your own on a public server).
