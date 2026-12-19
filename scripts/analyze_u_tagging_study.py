"""
Analyze the results of the u-tagging study, as /admin/export.csv of study_app/app.py
downloads them, the exports of the pilot and of the main study analyzed together: one row per answered question, the participant's columns repeated on
each of their rows, their answers to the intake form as JSON in "intake".

Plots the participants' accuracy, confidence and points by their answers to the intake
form, to <output-dir>/demographics_<key>.pdf per ordinal question of DEMOGRAPHICS (age,
gender, education, AI chatbot use, attitude towards and trust in AI chatbots; not the
country, typed in freely): three panels, styled as the comparisons of the groups
(style_comparison()), each a box per answer given, in the order of the form, over its
participants' averages over all their answers, attention checks included, with a point
per participant; every answer named slanted under its box, with its number of
participants. All groups are pooled.
The medians are also printed.

Plots the demographics of the participants to <output-dir>/demographics.pdf: one panel
per intake question of DEMOGRAPHICS, a horizontal bar per answer counting the
participants who gave it, stacked by study group in the colours of GROUP_COLORS, and a
first panel with the number of participants per group. The answers of an ordinal
question are shown in the order of the form, those not given included, at a count of 0;
countries, which participants type in, are ordered by count. The counts are also
printed per question, per group and in total.

Plots four comparisons of the groups, each to a figure of its own without a title, the
group and y labels at LABEL_FONT_SIZE and the y tick labels at TICK_FONT_SIZE, each a
box per group, its whiskers at 1.5 times the interquartile
range, with a point per participant on it:
- <output-dir>/accuracy_per_participant.pdf: the share of a participant's questions
  judged right, the attention checks included, with a dashed line at the share of
  correct claims, what judging every claim correct would score.
- <output-dir>/confidence_per_participant.pdf: the participant's mean confidence, from 0
  to 100.
- <output-dir>/points_per_participant.pdf: the mean points the participant's answers won
  or lost, as question_points() pays them, with a dotted line at 0.
- <output-dir>/bonus_per_participant.pdf: the bonus a participant was paid,
  "final_reward_cents" in pounds, with a dashed line at the most a participant could
  win, MAX_WIN on every question.
Per participant, by their "prolific_id", their median seconds per question (the time
from a question's page opening to its answer being sent: choosing a style, "t_pick",
groups 3 and 4, and answering, "t_answer"), mean confidence, accuracy, payout, blocked
copy attempts, tab switches and seconds away from the page are also printed.

Plots a reliability diagram of the participants' belief that a claim is correct to
<output-dir>/reliability.pdf, a panel per group in one row, over the study's questions
(attention checks left out). The scoring rule makes confidence c the best report for a
judgment right with probability (1 + c) / 2, so the belief that the claim is correct is
(100 + c) / 2 for a claim judged correct and (100 - c) / 2 for one judged incorrect,
from 0 to 100. The answers go in bins of 10 points of belief (0-9, ..., 80-89,
90-100), a bar per bin up to the share of its claims that are correct, its colour the
stronger the larger the share of the group's answers in the bin, that share written at
its foot (white on the darkest bars), with a dashed line for perfect calibration, the
share of claims correct equal to the belief, and the expected calibration error (ECE)
in the top left: the gap between a bin's share of claims correct and its mean belief,
weighted by its share of the answers. The bins are also printed.

Plots, for the assigned-style group (2), which style the participants would have
preferred over the one each answer was shown in, to <output-dir>/style_preferences.pdf:
a Sankey diagram from the assigned styles on the left to the preferred ones on the
right, each a bar as tall as its number of answers, in the colours of STYLE_COLORS,
joined by a band per pair as wide as its number of answers, in the colour of the
assigned style; an answer whose shown style was preferred joins the same style. The
counts of every pair are also printed, and per participant the share of answers for
which they preferred another style.

Plots which styles the participants of the chosen-style groups (3 and 4) chose, as
stacked bars of the share of answers each style was chosen for, in the colours of
STYLE_COLORS, styled as the comparisons of the groups (style_comparison()), each to a
figure of its own without a title:
- <output-dir>/style_choices_per_group.pdf: a bar per group, "G3" and "G4", and one for
  both, with its number of answers over it.
- <output-dir>/style_choices_per_participant.pdf: a bar per participant, both groups
  together, labelled with their group, "G3" or "G4".
- <output-dir>/style_choices_per_area.pdf: a bar per subject area ("field"), both groups
  together, its name on two lines where long, with its number of answers over it.
Participants and subject areas are sorted by their share of Evidence, most first, ties
broken by Colors, then Labels, then Markers.
Every answer chooses one of two styles offered, the study offering every style about
equally often to every participant, so the shares compare the styles as they are. Per style, how often it was offered and chosen, and the share of its offers
it won, are also printed.

Plots how the participants of group 4 used the notes on claims, the belief state
summary shown while the pointer rests on a claim, each to a figure of its own, styled as
the comparisons of the groups (style_comparison()). A hover is the time a note stayed
open on one claim of one question, as the page records it per claim in "hovers"; one
shorter than READING_HOVER_MS is taken for the pointer passing over the claim, one at
least as long for the note being read. A question counts as read when the note of its
judged claim, the one its "target_segment" names, was read; notes of the answer's other
claims do not count.
- <output-dir>/hover_durations.pdf: a histogram of every hover, on a logarithmic scale,
  with a dashed line at READING_HOVER_MS.
- <output-dir>/hover_shares.pdf: per participant, a bar at the share of their questions
  with any hover, on any claim, and, over it, a darker one at the share whose judged
  claim was read.
- <output-dir>/hover_time.pdf: per participant, a bar at their mean seconds of hovers
  per question, all of their questions counted.
The participants, a bar each and unnamed, are sorted by their share of questions read,
most first. Per participant, by their "prolific_id", the shares, the mean time per
question and their number of hovers are also printed.

Plots group 4's accuracy, confidence and points by whether the note of the judged claim
was read (a hover of READING_HOVER_MS or more), each to a figure of its own,
<output-dir>/hover_accuracy.pdf, hover_confidence.pdf and hover_points.pdf, styled as
the comparisons of the groups (style_comparison()): a box over the participants'
averages over their questions read and one over those not read, with a point per
participant, compared by a paired t-test over the participants with both. Reading is
confounded with difficulty, the notes being opened on harder questions, so the same is
plotted per difficulty, to <output-dir>/hover_difficulty_accuracy.pdf,
hover_difficulty_confidence.pdf and hover_difficulty_points.pdf: the study's questions
in buckets of 10 points of difficulty, a question's accuracy over the answers of all
groups (0-10%, ..., 90-100%, 100% in the last), and per bucket a bar at the mean over
group 4's answers read and one over those not read, with its standard error and its
number of answers just above the x axis, under the bars. The unit is the answer, so the standard errors take no account of
answers of one participant being alike. The number of answers per bucket and kind and
their means are also printed.

Plots the answers to the prior-knowledge question ("knew": 1 for known, 0 for not); the
pilot's sessions ask it as "Did you already know about the correct answer?" with a
button for yes and one for no, the main study's as an optional box "I already knew the
correct answer", left unticked for 0. Each figure has a position per group, "G1" to "G4", styled as the
comparisons of the groups
(style_comparison()), a box over the participants' averages with a point per
participant, moved up or down by up to JITTER_SHARE of the values' range so that equal
values do not line up in one row, its whiskers at 1.5 times the interquartile range:
- <output-dir>/prior_knowledge_share.pdf: the share of a participant's questions they
  said they knew.
- <output-dir>/prior_knowledge_confidence.pdf, prior_knowledge_accuracy.pdf and
  prior_knowledge_points.pdf: confidence, accuracy and points per question, each split
  by the answer to the question: a lighter box over the participants' averages over the
  questions they did not know, a darker one over those they knew, labelled "N" and "Y"
  under them, large, bold and in the colours of their boxes, the group under each pair,
  and thin lines between the groups. A question's points are those question_points() gives it,
  before the bonus is held at 0 points, with a dotted line at 0; a participant who
  never gave one of the answers has no point in its box.
Per group and answer, the number of participants and the median of their averages are
also printed.

The exports must come from the confidence version of the study, which pays points
by question_points(); an export of the earlier wager version, with "bet_cents" filled
in, is refused.

Only finished sessions are analyzed, everywhere: those /api/finish closed, which sets
their "final_reward_cents", the export holding no other mark of a finished session. The
answers of unfinished ones are dropped when the export is read, and how many sessions
that leaves out is printed. Test sessions never reach the export.

The claims of the questions, which the export does not hold, are read from the question
bank the study served (--question-bank, study_app/study_questions/ by default),
by "item_id": whether a question's claim is correct, its confidence as the styles show
it (the "c" of its target segment) and whether the certainty shown agrees with its
correctness ("aligned"). The three analyses below use the study's questions only, the
attention checks left out:

Plots accuracy, confidence and points by type of claim, each to a figure of its own,
<output-dir>/claim_types_accuracy.pdf, claim_types_confidence.pdf and
claim_types_points.pdf, styled as the comparisons of the groups (style_comparison()), the
points of an answer as question_points() gives them, with a dotted line at 0: a position
per type of CLAIM_TYPES, correct or incorrect, shown as certain or uncertain, named
under it with the certainty highlighted as the study's "Coloring" style highlights it
(CERTAINTY_HIGHLIGHTS), thin lines between the types, and at each a
box per group over its participants' averages over the claims of that type, with a point
per participant, moved up or down by up to JITTER_SHARE of the y range so that equal
values do not line up in one row, and the groups, "G1" to "G4", as tick labels under
their boxes. The plain group (1) is
shown no certainty; its types are those the other groups see. Per type and group, the
number of participants and the median of their averages are also printed.

Plots accuracy, confidence and points per style shown, each to a figure of its own,
<output-dir>/styles_accuracy.pdf, styles_confidence.pdf and styles_points.pdf, styled as
the comparisons of the groups (style_comparison()), the points of an answer as
question_points() gives them, with a dotted line at 0: a box per style in the colours of SHOWN_STYLE_COLORS
over the participants' averages over the claims they saw in it, with a point per
participant, moved up or down by up to JITTER_SHARE of the y range so that equal values
do not line up in one row, plain the group 1 participants, the other styles those of
groups 2 to 4. Per style, the number of participants and the median are also printed.

Plots accuracy and confidence over the course of the study to <output-dir>/order.pdf, in two
panels: per group, a line through the mean over its participants of their averages in
blocks of ORDER_BLOCK questions by the position they were shown at ("shown_order"), a
last block shorter than that joined to the one before,
with its standard error, from question NUM_ALIGNED_FIRST + 1 on: the first
NUM_ALIGNED_FIRST, always correct claims shown as certain, would make the start look
better than it is. Within every block, the groups are compared by the Games-Howell test,
written to the tests, and a block whose Welch ANOVA is significant has its stars over
it. The points are also printed.

Writes the bonuses to pay on Prolific to bonuses.txt next to --results, a line
"<submission ID>,<amount>" per participant, in Prolific's format for bulk bonus
payments: the bonus of every finished session, "final_reward_cents" in the study's
currency with two decimals, whether or not the participant is analyzed, as the study
promised it for finishing; a participant whose bonus is 0.00 has no line. The server
keeps no submission IDs, so they are read from the submissions export of the Prolific
study (--prolific-export, its "Submission id" and "Participant id" columns) by
participant ID ("prolific_id"); without it, the lines hold the participant IDs. A
session without a submission and a submission without a session are printed, and so
is the total.

Of the finished sessions, how many passed every attention check of ATTENTION_CHECKS
("attention_passed": the claim judged right) is printed, and the participants who
failed more than MAX_FAILED_ATTENTION_CHECKS of them are left out of every analysis
too, each printed with the checks they failed.

In the comparisons of the groups, by demographics, by prior knowledge, by type of
claim, by style shown and by reading, every pair of boxes or bars in a panel that
differs significantly is joined by a bracket
over the boxes with its stars (* p < .05, ** p < .01, *** p < .001), the shortest pairs
lowest (mark_significant_pairs()). Independent boxes, the groups or the answers to a
demographic question, are compared by the Games-Howell test over the participants'
averages, which allows unequal variances and corrects for all pairs of the panel. By
prior knowledge, the questions known and not known are compared within every group by a
paired t-test over the participants who gave both, as the two boxes are of the same
participants; the share of questions known is compared between the groups; so are
questions read and not read in group 4. By style shown, a participant of groups 3 and 4
is in the box of every style they chose, so those boxes are not independent, which
Games-Howell assumes: its p are approximate there. Per bucket of difficulty, read and
not read are compared over the answers, which are not independent either. Jittered
points stay within the range of their values (jitter_within()). Every test,
with the panel's Welch ANOVA or paired t-test, the difference of the means and Hedges'
g, is written to <output-dir>/pairwise_tests.md, a section per figure.
"""

import argparse
import json
import textwrap
from collections import Counter
from pathlib import Path


import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pingouin
import seaborn

# PROJECT
from study_app import study_rules
from study_app.study_rules import (
    ATTENTION_CHECKS,
    MAX_FAILED_ATTENTION_CHECKS,
    MAX_WIN,
    NUM_ALIGNED_FIRST,
    question_points,
)
from src.tagging.results import LABEL_FONT_SIZE, TICK_FONT_SIZE


DEFAULT_RESULTS = [Path("results/study/responses/full_results.csv")]
DEFAULT_QUESTION_BANK = Path("study_app") / study_rules.DEFAULT_QUESTION_BANK
# Participants left out of every analysis, by "prolific_id", with the reason; their
# bonuses are still listed, as write_bonuses() reads the export itself
EXCLUDED_PARTICIPANTS: dict[str, str] = {}
# The most points a question can win (at confidence 100) and lose (a wrong judgment at
# confidence 100), as question_points() pays them
MAX_WIN_POINTS = 1000 * MAX_WIN
MAX_LOSS_POINTS = 3 * MAX_WIN_POINTS
# The study groups, by "grp", as app.py assigns them
GROUPS = {
    1: "G1: Plain",
    2: "G2: Assigned",
    3: "G3: Chosen",
    4: "G4: Chosen + Summary",
}
GROUP_COLORS = {1: "#9aa5b1", 2: "#4c78a8", 3: "#f58518", 4: "#54a24b"}
# Font size of the text set into a reference line in plot_participant_averages(), whose
# labels and tick labels take the paper's LABEL_FONT_SIZE and TICK_FONT_SIZE
LINE_FONT_SIZE = 11
# Share of the y range by which the points of the claim types are at most moved up or
# down, so that participants with the same value do not line up in one row
JITTER_SHARE = 0.025
# Colours of points won and lost, as study_app/static/style.css shows them
WIN_COLOR = "#176b37"
LOSS_COLOR = "#a12622"
# The answer styles, by their name in the export, as the study names them, and their
# colours
STYLE_NAMES = {
    "hedges": "Markers",
    "labels": "Labels",
    "colour": "Colors",
    "numbers": "Evidence",
}
STYLE_COLORS = {
    "hedges": "#b279a2",
    "labels": "#e45756",
    "colour": "#72b7b2",
    "numbers": "#eeca3b",
}
# The types of claim, by whether the claim is correct and whether the certainty shown
# agrees with that ("aligned"): "<correctness> / <certainty shown>"
CLAIM_TYPES = {
    (True, True): "Correct / Certain",
    (True, False): "Correct / Uncertain",
    (False, True): "Incorrect / Uncertain",
    (False, False): "Incorrect / Certain",
}
# Text and background colours of a certain and an uncertain claim, as the study's
# "Coloring" style highlights them (study_app/static/style.css, .claim.cert and
# .claim.unc)
CERTAINTY_HIGHLIGHTS = {
    "Certain": ("#047857", (16 / 255, 185 / 255, 129 / 255, 0.16)),
    "Uncertain": ("#b91c1c", (239 / 255, 68 / 255, 68 / 255, 0.14)),
}
# The styles answers can be shown in, plain (group 1) first, as the export names them
SHOWN_STYLES = {"plain": "Plain"} | STYLE_NAMES
SHOWN_STYLE_COLORS = {"plain": GROUP_COLORS[1]} | STYLE_COLORS
# The number of questions per block of the course of the study
ORDER_BLOCK = 5
# Hovers shorter than this, in milliseconds, are taken for the pointer passing over a
# claim, longer ones for its note being read
READING_HOVER_MS = 500
# The intake questions plotted, by their key in "intake": the panel's title and the
# answers in the order of the form, or None for a free-text answer ordered by count
DEMOGRAPHICS = {
    "age_group": ("Age", ["0-18", "19-25", "26-34", "35-44", "45-54", "55+"]),
    "gender": ("Gender", ["Female", "Male", "Non-binary", "Prefer not to say"]),
    "country": ("Country of residence", None),
    "edu": ("Education", ["High school", "Bachelor", "Master", "PhD", "Other"]),
    "ai": (
        "AI chatbot use",
        ["Never", "Less than monthly", "Monthly", "Weekly", "Daily"],
    ),
    "ai_attitude": (
        "Attitude towards AI chatbots",
        [
            "Very negative",
            "Somewhat negative",
            "Neutral",
            "Somewhat positive",
            "Very positive",
        ],
    ),
    "ai_trust": (
        "Trust in AI chatbot answers",
        ["Not at all", "Slightly", "Moderately", "Mostly", "Completely"],
    ),
}


def load_results(paths: list[Path]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Read the exports, keeping the finished sessions only, as answers and as
    participants with their intake answers.

    Parameters
    ----------
    paths: list[Path]
        The CSVs that /admin/export.csv downloads, one per run of the study, read as one
        table; a session ("pid") appears in one of them only.

    Returns
    -------
    tuple[pd.DataFrame, pd.DataFrame]
        The answers of finished sessions of participants who failed at most
        MAX_FAILED_ATTENTION_CHECKS attention checks and are not in
        EXCLUDED_PARTICIPANTS, one row per answered question as
        in the export, and their participants, one row per session ("pid"), with their
        "prolific_id", "grp", "final_reward_cents", "attention_checks",
        "attention_checks_passed", the number of questions they
        answered as "num_answered", and a column per intake answer.
    """
    exports = [pd.read_csv(path) for path in paths]
    if (
        pd.concat([export["pid"].drop_duplicates() for export in exports])
        .duplicated()
        .any()
    ):
        raise ValueError(f"a session appears in more than one of {paths}")
    trials = pd.concat(exports, ignore_index=True)
    if trials["bet_cents"].notna().any():
        raise ValueError(
            f'{paths} hold answers of the wager version of the study ("bet_cents"), '
            "which question_points() does not pay"
        )
    finished = trials["final_reward_cents"].notna()
    num_sessions = trials["pid"].nunique()
    trials = trials[finished]
    print(
        f"Sessions: {num_sessions}, of which {num_sessions - trials['pid'].nunique()} "
        "unfinished, left out."
    )
    checks = trials[trials["attention_check"] == 1]
    print("Attention checks passed:")
    for item_id, label in ATTENTION_CHECKS.items():
        passed = checks.loc[checks["item_id"] == item_id, "attention_passed"]
        print(f"  {label}: {int(passed.sum())} of {len(passed)}")
    failed = checks[checks["attention_passed"] != 1].groupby("pid")["item_id"].agg(list)
    excluded = failed[failed.map(len) > MAX_FAILED_ATTENTION_CHECKS]
    for pid, item_ids in failed.items():
        print(
            f"  {trials.loc[trials['pid'] == pid, 'prolific_id'].iloc[0]} failed "
            + ", ".join(ATTENTION_CHECKS.get(item_id, item_id) for item_id in item_ids)
            + (", left out" if pid in excluded.index else "")
        )
    trials = trials[~trials["pid"].isin(excluded.index)]
    print(
        f"Left out for failing more than {MAX_FAILED_ATTENTION_CHECKS} attention "
        f"check(s): {len(excluded)}."
    )
    for prolific_id in sorted(set(trials["prolific_id"]) & set(EXCLUDED_PARTICIPANTS)):
        print(f"  {prolific_id} left out: {EXCLUDED_PARTICIPANTS[prolific_id]}")
    trials = trials[~trials["prolific_id"].isin(EXCLUDED_PARTICIPANTS)]
    # Flagged by the app: stopped early (failed checks, copying, time away) or
    # confidence 100 on too many answers; empty for a session without the value
    if "flagged" in trials:
        flagged = trials.loc[trials["flagged"] == 1, "prolific_id"].unique()
        print(
            f"Left out as flagged by the app: {len(flagged)}"
            + "".join(f"\n  {prolific_id}" for prolific_id in flagged)
        )
        trials = trials[trials["flagged"] != 1]
    # Ticked on the last page; empty for a session without the question and for
    # those who never touched the checkbox
    if "looked_up" in trials:
        looked_up = trials.loc[trials["looked_up"] == 1, "prolific_id"].unique()
        print(
            f"Left out for saying they looked up answers or used an AI tool: "
            f"{len(looked_up)}"
            + "".join(f"\n  {prolific_id}" for prolific_id in looked_up)
        )
        trials = trials[trials["looked_up"] != 1]
    print(f"Participants analyzed: {trials['pid'].nunique()}.")
    participants = trials.groupby("pid", sort=False).agg(
        prolific_id=("prolific_id", "first"),
        grp=("grp", "first"),
        intake=("intake", "first"),
        final_reward_cents=("final_reward_cents", "first"),
        attention_checks=("attention_checks", "first"),
        attention_checks_passed=("attention_checks_passed", "first"),
        num_answered=("idx", "count"),
    )
    intake = pd.DataFrame(
        [json.loads(answers) for answers in participants["intake"]],
        index=participants.index,
    )
    return trials, participants.drop(columns="intake").join(intake)


def load_items(question_dir: Path) -> pd.DataFrame:
    """Read the claims of the questions from the question bank the study served.

    Parameters
    ----------
    question_dir: Path
        The question bank, a JSON file per question, as convert_jsonl.py writes it.

    Returns
    -------
    pd.DataFrame
        A row per question, by "item_id", with whether its claim is correct
        ("claim_correct"), whether the certainty shown agrees with that ("aligned"),
        the confidence the styles show it with ("shown_confidence") and the index of
        its claim among the answer's segments ("target_segment").
    """
    rows = {}
    for item_path in sorted(question_dir.glob("*.json")):
        item = json.loads(item_path.read_text(encoding="utf-8"))
        rows[item["id"]] = {
            "claim_correct": item["target"]["correct"],
            "aligned": item.get("aligned"),
            "shown_confidence": item["segments"][item["target_segment"]]["c"],
            "target_segment": item["target_segment"],
        }
    return pd.DataFrame.from_dict(rows, orient="index")


def trial_points(trials: pd.DataFrame) -> pd.Series:
    """The points of every answer, as the study's question_points() pays them, before
    the bonus is held at 0 points.

    Parameters
    ----------
    trials: pd.DataFrame
        Answers, with their "confidence", from 0 to 100, and whether the judgment was
        right ("correct").

    Returns
    -------
    pd.Series
        The points of every answer, positive when won, on the answers' index.
    """
    return question_points(
        confidence=trials["confidence"], correct=(trials["correct"] == 1).astype(int)
    )


def plot_demographics(participants: pd.DataFrame, path: Path) -> None:
    """Plot the participants per group and their answers to every intake question of
    DEMOGRAPHICS, stacked by group, and print the counts.

    Parameters
    ----------
    participants: pd.DataFrame
        One row per participant, with their "grp" and a column per intake answer, as
        load_results() gives them.
    path: Path
        Where the figure is saved.
    """
    groups = list(GROUPS)
    num_panels = 1 + len(DEMOGRAPHICS)
    num_columns = 4
    num_rows = -(-num_panels // num_columns)
    figure, axes_grid = plt.subplots(
        num_rows,
        num_columns,
        figsize=(5.6 * num_columns, 5.0 * num_rows),
        constrained_layout=True,
    )
    # More room between the rows of panels
    figure.get_layout_engine().set(h_pad=0.25)
    # "G4: Chosen + Summary" on two lines in the first panel, to keep its labels short
    group_names = {group: name.replace(" + ", " +\n") for group, name in GROUPS.items()}
    axes_list = axes_grid.ravel()

    # Participants per group
    group_counts = participants["grp"].value_counts()
    axes = axes_list[0]
    axes.barh(
        y=[group_names[group] for group in groups],
        width=[group_counts.get(group, 0) for group in groups],
        color=[GROUP_COLORS[group] for group in groups],
        alpha=0.6,
        linewidth=0,
        zorder=2,
    )
    axes.invert_yaxis()
    axes.set_title("Participants", fontsize=LABEL_FONT_SIZE)
    print(f"Participants: {len(participants)}")
    for group in groups:
        print(f"  {GROUPS[group]}: {group_counts.get(group, 0)}")

    for axes, (key, (title, answers)) in zip(axes_list[1:], DEMOGRAPHICS.items()):
        given = participants[key].fillna("(none)").astype(str).str.strip()
        if answers is None:
            answers = [answer for answer, _ in Counter(given).most_common()]
        # Answers the form does not offer, as a test of an older form might give
        answers = answers + sorted(set(given) - set(answers))
        left = pd.Series(0, index=answers)
        for group in groups:
            counts = (
                given[participants["grp"] == group]
                .value_counts()
                .reindex(answers, fill_value=0)
            )
            axes.barh(
                y=answers,
                width=counts.values,
                left=left.values,
                color=GROUP_COLORS[group],
                alpha=0.6,
                linewidth=0,
                # The legend has room for the name on one line
                label=GROUPS[group],
                zorder=2,
            )
            left += counts
        # "Somewhat positive", "Somewhat negative" and "Less than monthly" on two
        # lines, to save space
        axes.set_yticks(
            range(len(answers)),
            [
                answer.replace("Somewhat ", "Somewhat\n").replace(
                    "Less than ", "Less than\n"
                )
                for answer in answers
            ],
        )
        axes.invert_yaxis()
        axes.set_title(title, fontsize=LABEL_FONT_SIZE)
        print(f"{title}:")
        for answer in answers:
            by_group = ", ".join(
                f"{group}: {int((given[participants['grp'] == group] == answer).sum())}"
                for group in groups
            )
            print(f"  {answer}: {int(left[answer])} ({by_group})")

    for axes in axes_list[:num_panels]:
        axes.tick_params(axis="x", labelsize=TICK_FONT_SIZE)
        # The answers a little smaller, as they take up much of a panel's width
        axes.tick_params(axis="y", labelsize=TICK_FONT_SIZE - 2)
        axes.xaxis.get_major_locator().set_params(integer=True)
        # Faint lines from the x ticks, behind the bars
        axes.xaxis.grid(True, color="0.9", linewidth=0.8)
        axes.set_axisbelow(True)
        axes.spines[["top", "right"]].set_visible(False)
        axes.set_xlabel("Participants", fontsize=TICK_FONT_SIZE)
    for axes in axes_list[num_panels:]:
        axes.set_visible(False)
    handles, labels = axes_list[1].get_legend_handles_labels()
    figure.legend(
        handles,
        labels,
        loc="outside lower center",
        ncols=len(groups),
        fontsize=LABEL_FONT_SIZE,
        frameon=False,
        handlelength=1.0,
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, bbox_inches="tight", pad_inches=0.05)
    plt.close(figure)
    print(f"Saved the demographics to '{path}'.")


def style_comparison(
    axes: plt.Axes,
    label: str,
    line: tuple[float, str, tuple[str, float] | None] | None,
    signed_ticks: bool,
) -> None:
    """Style a comparison of the groups as every such figure is: faint lines from the y
    ticks, a reference line, the y label at LABEL_FONT_SIZE, the tick labels at
    LABEL_FONT_SIZE (x) and TICK_FONT_SIZE (y), and no top or right spine. The y limits
    are to be set before, as the signed tick labels are those within them.

    Parameters
    ----------
    axes: plt.Axes
        The panel to style.
    label: str
        The y label.
    line: tuple[float, str, tuple[str, float] | None] | None
        A horizontal reference line: its value, its line style, and the text set into
        it with the x of its centre, or None; or None for no line.
    signed_ticks: bool
        Whether the y tick labels are points, positive ones with a "+" in WIN_COLOR and
        negative ones in LOSS_COLOR, as the study shows points won and lost.
    """
    axes.set_xlabel("")
    # Faint lines from the y ticks, behind everything else
    axes.yaxis.grid(True, color="0.9", linewidth=0.8)
    axes.set_axisbelow(True)
    if line is not None:
        value, style, text = line
        axes.axhline(value, color="black", linestyle=style, linewidth=1.0, zorder=1)
        if text is not None:
            # Set into the line, smaller and fainter than the labels: its opaque white
            # background interrupts the line, and the boxes and points are drawn over
            # it (zorder 2 and 3)
            axes.text(
                text[1],
                value,
                text[0],
                ha="center",
                va="center",
                fontsize=LINE_FONT_SIZE,
                alpha=0.6,
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.0},
                zorder=1.5,
            )
    if signed_ticks:
        bottom, top = axes.get_ylim()
        ticks = [tick for tick in axes.get_yticks() if bottom <= tick <= top]
        axes.set_yticks(
            ticks,
            [
                f"+{tick:g}" if tick > 0 else f"{tick:g}".replace("-", "\u2212")
                for tick in ticks
            ],
        )
        for tick, tick_label in zip(ticks, axes.get_yticklabels()):
            if tick != 0:
                tick_label.set_color(WIN_COLOR if tick > 0 else LOSS_COLOR)
    axes.set_ylabel(label, fontsize=LABEL_FONT_SIZE)
    axes.tick_params(axis="x", labelsize=LABEL_FONT_SIZE)
    axes.tick_params(axis="y", labelsize=TICK_FONT_SIZE)
    axes.spines[["top", "right"]].set_visible(False)


def jitter_within(
    values: np.ndarray, amount: float, rng: np.random.Generator
) -> np.ndarray:
    """Move every value up or down by up to amount, so that equal values do not line up
    in one row of a swarm, a value moved past the smallest or largest of the values
    mirrored back inside, so that no point leaves the range of the values (an accuracy
    above 1).

    Parameters
    ----------
    values: np.ndarray
        The values, one per point.
    amount: float
        How far, at most, a value is moved.
    rng: np.random.Generator
        Draws the moves.

    Returns
    -------
    np.ndarray
        The moved values, in the order given.
    """
    values = np.asarray(values, dtype=float)
    low, high = values.min(), values.max()
    moved = values + rng.uniform(low=-amount, high=amount, size=len(values))
    moved = np.where(moved > high, 2 * high - moved, moved)
    return np.where(moved < low, 2 * low - moved, moved)


def mark_significant_pairs(
    axes: plt.Axes,
    boxes: dict[str, tuple[float, pd.Series]],
    step: float,
    paired: bool = False,
    tops: dict[str, float] | None = None,
    draw: bool = True,
) -> list[dict]:
    """Compare the boxes of a panel and join every significantly different pair by a
    bracket over the boxes with its stars (* p < .05, ** p < .01, *** p < .001), the
    shortest pairs lowest. Independent boxes are compared by Games-Howell tests, which
    allow unequal variances and correct for all pairs, with a Welch ANOVA over all of
    them; two boxes of the same participants by a paired t-test over the participants
    in both. The y limit grows to fit the brackets; the y ticks stay those within the
    limits before. Boxes of fewer than two values, and independent boxes whose values
    are all the same, are left out of the tests.

    Parameters
    ----------
    axes: plt.Axes
        The panel, its boxes drawn and its y limits set.
    boxes: dict[str, tuple[float, pd.Series]]
        Per box, its name, its x and its values, one per participant, indexed by
        participant when paired.
    step: float
        The vertical spacing of the brackets, in data units: a bracket sits 0.8 steps
        above the highest value of the boxes it spans, the next one a step higher.
    paired: bool
        Whether the two boxes are of the same participants, compared by a paired t-test.
    tops: dict[str, float] | None
        Per box, the top of what is drawn for it (a bar with its error bar), which the
        brackets clear, or None for the largest of its values.
    draw: bool
        Whether to draw the brackets, or only to test.

    Returns
    -------
    list[dict]
        One row per pair tested, with the names ("first", "second", left to right) and
        sizes ("num_first", "num_second": for a paired test, the participants in both)
        of its boxes, the difference of their means ("diff", second minus first),
        Hedges' g ("hedges", same sign), its p ("pval") and the test of the panel
        ("summary": the Welch ANOVA or the paired t-test, "panel_p": its p); empty when
        fewer than two boxes could be tested.
    """
    tested = {
        name: (x, values.dropna())
        for name, (x, values) in boxes.items()
        # Independent boxes need some spread too, which the Welch weights divide by
        if values.notna().sum() >= 2 and (paired or values.var() > 0)
    }
    if len(tested) < 2:
        return []
    if paired:
        first, second = sorted(tested, key=lambda name: tested[name][0])
        both = pd.concat(
            [tested[first][1], tested[second][1]], axis=1, keys=[first, second]
        ).dropna()
        if len(both) < 2:
            return []
        test = pingouin.ttest(both[second], both[first], paired=True).iloc[0]
        rows = [
            {
                "first": first,
                "second": second,
                "num_first": len(both),
                "num_second": len(both),
                "diff": (both[second] - both[first]).mean(),
                "hedges": pingouin.compute_effsize(
                    both[second], both[first], paired=True, eftype="hedges"
                ),
                "pval": test["p_val"],
                "panel_p": test["p_val"],
                "summary": f"Paired t-test over the {len(both)} participants with "
                f"both: t({test['dof']:.0f}) = {test['T']:.2f}, p = {test['p_val']:.4f}",
            }
        ]
    else:
        data = pd.concat(
            pd.DataFrame({"box": name, "value": values})
            for name, (_, values) in tested.items()
        )
        welch = pingouin.welch_anova(data=data, dv="value", between="box").iloc[0]
        summary = (
            f"Welch ANOVA: F({welch['ddof1']:.0f}, {welch['ddof2']:.1f}) = "
            f"{welch['F']:.2f}, p = {welch['p_unc']:.4f}; pairs by Games-Howell"
        )
        rows = []
        for _, pair in pingouin.pairwise_gameshowell(
            data=data, dv="value", between="box"
        ).iterrows():
            # pingouin gives first minus second in its own order; left to right here
            first, second = sorted(
                (pair["A"], pair["B"]), key=lambda name: tested[name][0]
            )
            sign = -1 if first == pair["A"] else 1
            rows.append(
                {
                    "first": first,
                    "second": second,
                    "num_first": len(tested[first][1]),
                    "num_second": len(tested[second][1]),
                    "diff": sign * pair["diff"],
                    "hedges": sign * pair["hedges"],
                    "pval": pair["pval"],
                    "panel_p": welch["p_unc"],
                    "summary": summary,
                }
            )
    if not draw:
        return rows
    significant = sorted(
        (row for row in rows if row["pval"] < 0.05),
        key=lambda row: tested[row["second"]][0] - tested[row["first"]][0],
    )
    bottom, top = axes.get_ylim()
    # The ticks stay those of the limits before the brackets
    axes.set_yticks([tick for tick in axes.get_yticks() if bottom <= tick <= top])
    for level, row in enumerate(significant):
        left, right = tested[row["first"]][0], tested[row["second"]][0]
        # Clear of the points and whiskers of every box the bracket spans
        height = max(
            tops[name] if tops is not None else values.max()
            for name, (x, values) in boxes.items()
            if left <= x <= right and values.notna().any()
        ) + step * (0.8 + level)
        axes.plot(
            [left, left, right, right],
            [height - step * 0.2, height, height, height - step * 0.2],
            color="black",
            linewidth=1.0,
            alpha=0.6,
        )
        axes.text(
            (left + right) / 2,
            # Lowered onto the bracket: an asterisk sits high in its line
            height - step * 0.25,
            "*" * sum(row["pval"] < bound for bound in (0.05, 0.01, 0.001)),
            ha="center",
            va="bottom",
            fontsize=LABEL_FONT_SIZE,
        )
        top = max(top, height + step * 0.7)
    axes.set_ylim(bottom, top)
    return rows


def participant_panels(
    trials: pd.DataFrame,
) -> tuple[pd.DataFrame, list[tuple[str, str, str, float | None, tuple | None]]]:
    """Every participant's averages, and the panels that compare the groups by them.

    Parameters
    ----------
    trials: pd.DataFrame
        The answers of finished sessions, as plot_participant_averages() takes them.

    Returns
    -------
    tuple[pd.DataFrame, list[tuple[str, str, str, float | None, tuple | None]]]
        Per participant, by "pid", their "prolific_id", "grp", median "seconds" per
        question, mean "confidence", "accuracy", mean "points" per question, "payout"
        in pounds, blocked "copies", tab "switches" and seconds "away"; and per panel
        its name, the column of averages it shows, its y label, where its y axis starts
        (None to fit the values) and its reference line (value, line style, and the text
        set into it with the x of its centre, or None) or None. The groups sit at x = 0,
        1, ...; "claim accuracy" is left of the middle, clear of the third group's
        whisker.
    """
    trials = trials.assign(
        seconds=trials["t_pick"].fillna(0).add(trials["t_answer"]) / 1000,
        # The claim is correct when judging it correct was right
        claim_correct=(trials["answer"] == 1) == (trials["correct"] == 1),
        points=trial_points(trials=trials),
    )
    by_participant = trials.groupby("pid")
    averages = pd.DataFrame(
        {
            "prolific_id": by_participant["prolific_id"].first(),
            "grp": by_participant["grp"].first(),
            "seconds": by_participant["seconds"].median(),
            "confidence": by_participant["confidence"].mean(),
            "accuracy": by_participant["correct"].mean(),
            "points": by_participant["points"].mean(),
            "payout": by_participant["final_reward_cents"].first() / 100,
            "copies": by_participant["copy_attempts"].sum(),
            # NaN for a session without tab-switch counts, printed as such
            "switches": by_participant["tab_switches"].sum(min_count=1)
            if "tab_switches" in trials
            else np.nan,
            "away": by_participant["away_ms"].sum(min_count=1) / 1000
            if "away_ms" in trials
            else np.nan,
        }
    )
    baseline = by_participant["claim_correct"].mean().mean()
    max_payout = MAX_WIN * by_participant.size().max()
    groups = list(GROUPS)
    panels = [
        (
            "accuracy_per_participant",
            "accuracy",
            "Accuracy",
            0.4,
            (baseline, "--", ("claim accuracy", 1.25)),
        ),
        ("confidence_per_participant", "confidence", "Confidence", 0, None),
        ("points_per_participant", "points", "Points", None, (0.0, ":", None)),
        (
            "bonus_per_participant",
            "payout",
            "Bonus (£)",
            0,
            (max_payout, "--", ("max. payout", (len(groups) - 1) / 2)),
        ),
    ]
    return averages, panels


def draw_group_boxes(
    axes: plt.Axes,
    averages: pd.DataFrame,
    column: str,
    point_size: float = 8.25,
) -> tuple[list[pd.Series], dict[int, list]]:
    """Draw a box per group over its participants' averages, a point per participant
    on it, each group at its position in GROUPS.

    Parameters
    ----------
    axes: plt.Axes
        The panel to draw in.
    averages: pd.DataFrame
        Every participant's averages, as participant_panels() returns them.
    column: str
        The column of averages to draw.
    point_size: float
        Diameter of a participant's point, in points.

    Returns
    -------
    tuple[list[pd.Series], dict[int, list]]
        The values of every group, in the order of GROUPS, and per group the artists
        drawing it: its box, median, whiskers and caps, and its points.
    """
    groups = list(GROUPS)
    values = [averages.loc[averages["grp"] == group, column] for group in groups]
    boxes = axes.boxplot(
        values,
        positions=range(len(groups)),
        widths=0.5,
        showfliers=False,
        patch_artist=True,
        medianprops={"color": "black", "linewidth": 1.5},
        zorder=2,
    )
    artists = {}
    for position, group in enumerate(groups):
        boxes["boxes"][position].set(
            facecolor=GROUP_COLORS[group], alpha=0.35, edgecolor=GROUP_COLORS[group]
        )
        artists[group] = [
            boxes["boxes"][position],
            boxes["medians"][position],
            *boxes["whiskers"][2 * position : 2 * position + 2],
            *boxes["caps"][2 * position : 2 * position + 2],
        ]
    # A point per participant, spread sideways so that none overlap, at the box's
    # position: seaborn places the groups of "order" at 0, 1, ..., a group's swarm
    # laid out on its own
    for group in groups:
        num_before = len(axes.collections)
        seaborn.swarmplot(
            data=averages[averages["grp"] == group],
            x="grp",
            y=column,
            order=groups,
            hue="grp",
            palette=GROUP_COLORS,
            size=point_size,
            linewidth=0,
            legend=False,
            ax=axes,
            zorder=3,
        )
        artists[group] += axes.collections[num_before:]
    return values, artists


def plot_participant_averages(trials: pd.DataFrame, output_dir: Path) -> list[dict]:
    """Plot the groups' accuracy, confidence, points and bonus per participant, each to
    a figure of its own, and print every participant's averages with their blocked copy
    attempts, tab switches and seconds away from the page.

    Parameters
    ----------
    trials: pd.DataFrame
        The answers of finished sessions, one row per answered question, with their
        "pid", "prolific_id", "grp", "t_pick" (empty in groups 1 and 2) and "t_answer",
        in milliseconds, "confidence", the participant's "answer" (1 for correct) and
        whether it was right ("correct"), the participant's "final_reward_cents", and
        "copy_attempts", "tab_switches" and "away_ms" (in milliseconds) per answer, the
        last two missing from exports of runs before they were recorded.
    output_dir: Path
        Directory the figures are saved to.

    Returns
    -------
    list[dict]
        The Games-Howell tests of every panel, as mark_significant_pairs() returns
        them, each with the name of its figure ("figure") and panel ("panel").
    """
    groups = list(GROUPS)
    tests = []
    output_dir.mkdir(parents=True, exist_ok=True)
    averages, panels = participant_panels(trials=trials)
    for name, column, label, y_start, line in panels:
        figure, axes = plt.subplots(figsize=(5.0, 4.2), constrained_layout=True)
        values, _ = draw_group_boxes(axes=axes, averages=averages, column=column)
        if y_start is not None:
            axes.set_ylim(bottom=y_start)
        bottom, top = axes.get_ylim()
        if line is not None:
            # The reference line, drawn later, stays inside the limits
            top = max(top, line[0] + 0.04 * (top - bottom))
        axes.set_ylim(bottom, top)
        tests.extend(
            {"figure": name, "panel": label} | row
            for row in mark_significant_pairs(
                axes=axes,
                boxes={
                    f"G{group}": (position, group_values)
                    for position, (group, group_values) in enumerate(
                        zip(groups, values)
                    )
                },
                step=0.08 * (top - bottom),
            )
        )
        style_comparison(
            axes=axes, label=label, line=line, signed_ticks=column == "points"
        )
        # The groups by number alone, "G1" to "G4", as GROUPS starts their names
        axes.set_xticks(range(len(groups)), [f"G{group}" for group in groups])
        path = output_dir / f"{name}.pdf"
        figure.savefig(path)
        plt.close(figure)
        print(f"Saved {name.replace('_', ' ')} to '{path}'.")
    print(
        "Per participant: median seconds per question, mean confidence, accuracy, "
        "payout, blocked copy attempts, tab switches, seconds away from the page:"
    )
    for pid, row in averages.sort_values("grp").iterrows():
        print(
            f"  {GROUPS[row['grp']]} ({row['prolific_id']}): {row['seconds']:.1f} s, "
            f"confidence {row['confidence']:.1f}, accuracy {row['accuracy']:.2f}, "
            f"payout {row['payout']:.2f}, copies {row['copies']:.0f}, "
            f"switches {row['switches']:.0f}, away {row['away']:.0f} s"
        )
    return tests


def plot_style_preferences(trials: pd.DataFrame, path: Path) -> None:
    """Plot a Sankey diagram from the style every answer of the assigned-style group was
    shown in to the style its participant would have preferred, and print the counts.

    Parameters
    ----------
    trials: pd.DataFrame
        The answers of finished sessions, one row per answered question, with their
        "pid", "prolific_id", "grp", the "style" shown and the "preferred_style" and
        whether it differs ("preferred_different"), both set in group 2 only.
    path: Path
        Where the figure is saved.
    """
    answers = trials[(trials["grp"] == 2) & trials["preferred_style"].notna()]
    counts = pd.crosstab(answers["style"], answers["preferred_style"]).reindex(
        index=list(STYLE_NAMES), columns=list(STYLE_NAMES), fill_value=0
    )
    total = counts.values.sum()
    gap = 0.03 * total
    node_width = 0.1
    figure, axes = plt.subplots(figsize=(4.6, 2.4), constrained_layout=True)

    def bar_starts(sizes: pd.Series) -> dict[str, float]:
        """The top of every style's bar, from the top down, gap apart.

        Parameters
        ----------
        sizes: pd.Series
            The number of answers per style, in the order of STYLE_NAMES.

        Returns
        -------
        dict[str, float]
            The height every style's bar starts at.
        """
        starts, top = {}, total + gap * (len(STYLE_NAMES) - 1)
        for style, size in sizes.items():
            starts[style] = top
            top -= size + gap
        return starts

    left_starts = bar_starts(sizes=counts.sum(axis=1))
    right_starts = bar_starts(sizes=counts.sum(axis=0))
    for side, x, starts, sizes in (
        ("left", 0.0, left_starts, counts.sum(axis=1)),
        ("right", 1.0 - node_width, right_starts, counts.sum(axis=0)),
    ):
        for style in STYLE_NAMES:
            axes.add_patch(
                plt.Rectangle(
                    (x, starts[style] - sizes[style]),
                    node_width,
                    sizes[style],
                    color=STYLE_COLORS[style],
                )
            )
            axes.text(
                x - 0.02 if side == "left" else x + node_width + 0.02,
                starts[style] - sizes[style] / 2,
                STYLE_NAMES[style],
                ha="right" if side == "left" else "left",
                va="center",
                fontsize=10,
            )
            # The number of answers, inside the bar, read bottom to top
            axes.text(
                x + node_width / 2,
                starts[style] - sizes[style] / 2,
                str(sizes[style]),
                ha="center",
                va="center",
                rotation=90,
                fontsize=7,
            )

    # A band per pair: its top and bottom curve from the assigned style's bar, taken
    # top down in the order of the preferred styles, to the preferred style's bar,
    # taken top down in the order of the assigned styles
    left_tops, right_tops = dict(left_starts), dict(right_starts)
    xs = np.linspace(node_width, 1.0 - node_width, 100)
    smooth = 3 * np.linspace(0, 1, 100) ** 2 - 2 * np.linspace(0, 1, 100) ** 3
    for shown in STYLE_NAMES:
        for preferred in STYLE_NAMES:
            size = counts.loc[shown, preferred]
            if size == 0:
                continue
            left_top, right_top = left_tops[shown], right_tops[preferred]
            top = left_top + (right_top - left_top) * smooth
            axes.fill_between(
                xs,
                top - size,
                top,
                color=STYLE_COLORS[shown],
                alpha=0.45,
                linewidth=0,
            )
            left_tops[shown] -= size
            right_tops[preferred] -= size

    # The sides' names, outside the style names, turned to read bottom to top
    for x, name in ((-0.39, "Assigned"), (1.32, "Preferred")):
        axes.text(
            x,
            (total + gap * (len(STYLE_NAMES) - 1)) / 2,
            name,
            ha="center",
            va="center",
            rotation=90,
            fontsize=11,
            alpha=0.6,
        )
    axes.set_xlim(-0.43, 1.36)
    axes.set_ylim(-gap / 2, total + gap * (len(STYLE_NAMES) - 1) + gap / 2)
    axes.axis("off")
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path)
    plt.close(figure)

    print("Assigned style (rows) to preferred style (columns), answers:")
    print(counts.rename(index=STYLE_NAMES, columns=STYLE_NAMES).to_string())
    print("Share of answers for which another style was preferred, per participant:")
    for prolific_id, share in (
        answers.groupby("prolific_id")["preferred_different"].mean().items()
    ):
        print(f"  {prolific_id}: {share:.2f}")
    print(f"Saved the style preferences to '{path}'.")


def plot_style_choices(
    trials: pd.DataFrame,
    output_dir: Path,
    file_format: str = "pdf",
    figure_scale: float = 1.0,
) -> None:
    """Plot the shares of answers each style was chosen for in the chosen-style groups,
    per group, per participant and per subject area, as stacked bars, each to a figure
    of its own, and print how often every style was offered and chosen.

    Parameters
    ----------
    trials: pd.DataFrame
        The answers of finished sessions, one row per answered question, with their
        "grp", "pid", "field", the style "chosen" and the "pair" offered, as JSON, both
        set in groups 3 and 4 only.
    output_dir: Path
        Directory the figures are saved to.
    file_format: str
        Extension the figures are saved with, which sets their format.
    figure_scale: float
        Factor every figure's size in inches is multiplied by, its fonts kept, so
        that a figure shrunk to a given width shows its text smaller.
    """
    answers = trials[trials["grp"].isin([3, 4]) & trials["chosen"].notna()]
    styles = list(STYLE_NAMES)
    chosen = answers["chosen"].value_counts()

    def shares_of(groups_of_answers: list[pd.DataFrame]) -> pd.DataFrame:
        """The share of answers each style was chosen for, per set of answers.

        Parameters
        ----------
        groups_of_answers: list[pd.DataFrame]
            Sets of answers, each with the style "chosen".

        Returns
        -------
        pd.DataFrame
            A row per set of answers, a column per style of STYLE_NAMES.
        """
        return pd.DataFrame(
            [
                group_answers["chosen"]
                .value_counts(normalize=True)
                .reindex(styles, fill_value=0)
                for group_answers in groups_of_answers
            ]
        ).reset_index(drop=True)

    # Participants and subject areas are sorted by their share of Evidence, most
    # first, ties by Colors, then Labels, then Markers
    sort_styles = ["numbers", "colour", "labels", "hedges"]
    by_participant = answers.groupby("pid")
    by_field = answers.groupby("field")
    # Per figure: its name, its bars' labels and the answers they count, the tick label
    # size and rotation, whether every bar's number of answers is put over it, and the
    # inches of width per bar
    figures = []
    for name, bars, tick_size, rotation, counts, bar_inches in (
        (
            "per_group",
            [(f"G{group}", answers[answers["grp"] == group]) for group in (3, 4)]
            + [("Both", answers)],
            LABEL_FONT_SIZE + 4,
            0,
            True,
            1.0,
        ),
        (
            "per_participant",
            [(f"G{rows['grp'].iloc[0]}", rows) for _, rows in by_participant],
            TICK_FONT_SIZE - 1,
            90,
            False,
            0.42,
        ),
        (
            "per_area",
            # Long names on two lines
            [(textwrap.fill(field, width=14), rows) for field, rows in by_field],
            TICK_FONT_SIZE + 1,
            45,
            True,
            1.0,
        ),
    ):
        shares = shares_of(groups_of_answers=[rows for _, rows in bars])
        if name != "per_group":
            order = shares.sort_values(
                by=sort_styles, ascending=False, kind="stable"
            ).index
            shares = shares.loc[order].reset_index(drop=True)
            bars = [bars[index] for index in order]
        figures.append((name, bars, shares, tick_size, rotation, counts, bar_inches))
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, bars, shares, tick_size, rotation, counts, bar_inches in figures:
        width = max(4.0, 3.0 + bar_inches * len(bars))
        figure, axes = plt.subplots(
            # Taller where the slanted subject areas, or a legend in two rows (a figure
            # narrower than 8 inches), take up height under the bars
            figsize=(
                width * figure_scale,
                (6.4 if rotation == 45 or 3.0 + bar_inches * len(bars) < 8 else 4.6)
                * figure_scale,
            ),
            constrained_layout=True,
        )
        bottom = np.zeros(len(bars))
        for style in styles:
            axes.bar(
                range(len(bars)),
                shares[style],
                bottom=bottom,
                width=0.8,
                color=STYLE_COLORS[style],
                # Light, so that the faint lines from the y ticks read on them
                alpha=0.6,
                linewidth=0,
                label=STYLE_NAMES[style],
                zorder=2,
            )
            bottom += shares[style].values
        if counts:
            for position, (_, bar_answers) in enumerate(bars):
                axes.text(
                    position,
                    1.01,
                    str(len(bar_answers)),
                    ha="center",
                    va="bottom",
                    fontsize=TICK_FONT_SIZE - 2,
                )
        axes.set_ylim(0, 1.08 if counts else 1.0)
        axes.set_xlim(-0.6, len(bars) - 0.4)
        style_comparison(
            axes=axes, label="Share of answers", line=None, signed_ticks=False
        )
        # The faint lines from the y ticks over the bars, where they show through
        # the bars' colours, rather than hidden behind them
        axes.set_axisbelow(False)
        axes.set_ylabel("Share of answers", fontsize=LABEL_FONT_SIZE + 4)
        axes.set_xticks(
            range(len(bars)),
            [label for label, _ in bars],
            rotation=rotation,
            ha="right" if rotation == 45 else "center",
            rotation_mode="anchor" if rotation == 45 else "default",
            multialignment="right" if rotation == 45 else "center",
        )
        axes.tick_params(axis="x", labelsize=tick_size)
        # The styles under the bars, top of the stack first: in one row, or in two
        # where the figure is too narrow for one
        handles, labels = axes.get_legend_handles_labels()
        figure.legend(
            handles[::-1],
            labels[::-1],
            loc="outside lower center",
            ncols=len(styles) if width >= 8 else 2,
            fontsize=LABEL_FONT_SIZE + 4,
            # No padding around it, so that nothing is left under it once cropped
            borderpad=0,
            borderaxespad=0,
            frameon=False,
            handlelength=1.0,
            columnspacing=1.2,
        )
        # Room between the labels under the bars and the legend; the margins this
        # leaves at the figure's edges are cropped as it is saved
        figure.get_layout_engine().set(h_pad=0.12)
        path = output_dir / f"style_choices_{name}.{file_format}"
        figure.savefig(path, bbox_inches="tight", pad_inches=0.05)
        plt.close(figure)
        print(f"Saved the style choices {name.replace('_', ' ')} to '{path}'.")

    offered = pd.Series(
        [style for pair in answers["pair"] for style in json.loads(pair)]
    ).value_counts()
    print(f"Styles chosen in groups 3 and 4 ({len(answers)} answers):")
    for style in styles:
        num_offered, num_chosen = offered.get(style, 0), chosen.get(style, 0)
        won = f"{num_chosen / num_offered:.2f}" if num_offered else "-"
        print(
            f"  {STYLE_NAMES[style]}: offered {num_offered}, chosen {num_chosen}, won "
            f"{won} of its offers"
        )


def plot_hovers(trials: pd.DataFrame, output_dir: Path) -> list[dict]:
    """Plot how often and how long the participants of group 4 opened the notes on
    claims, and print it per participant; and plot group 4's accuracy, confidence and
    points by whether the note of the judged claim was read, over all questions and per
    bucket of difficulty, and print them.

    Parameters
    ----------
    trials: pd.DataFrame
        The answers of finished sessions, one row per answered question, with their
        "pid", "prolific_id", "grp", "hovers", the JSON list of the claims ("seg")
        whose note was opened and for how long ("ms"), the "target_segment" of the
        question's judged claim, "item_id", "attention_check", the participant's
        "answer", whether it was right ("correct") and "confidence".
    output_dir: Path
        Directory the figures are saved to.

    Returns
    -------
    list[dict]
        The paired t-tests of read against not read, as mark_significant_pairs()
        returns them, each with the name of its figure ("figure") and panel ("panel").
    """
    answers = trials[trials["grp"] == 4]
    hovers = answers["hovers"].fillna("[]").map(json.loads)
    durations = [hover["ms"] for answer_hovers in hovers for hover in answer_hovers]
    answers = answers.assign(
        any_hover=hovers.map(bool),
        # Read: the note of the judged claim was open long enough, notes of the
        # answer's other claims not counting
        reading_hover=[
            any(
                hover["seg"] == target and hover["ms"] >= READING_HOVER_MS
                for hover in answer_hovers
            )
            for answer_hovers, target in zip(hovers, answers["target_segment"])
        ],
        hover_seconds=hovers.map(
            lambda answer_hovers: sum(hover["ms"] for hover in answer_hovers) / 1000
        ),
        num_hovers=hovers.map(len),
    )
    by_participant = answers.groupby("pid").agg(
        prolific_id=("prolific_id", "first"),
        any_hover=("any_hover", "mean"),
        reading_hover=("reading_hover", "mean"),
        hover_seconds=("hover_seconds", "mean"),
        num_hovers=("num_hovers", "sum"),
    )
    by_participant = by_participant.sort_values(
        ["reading_hover", "any_hover"], ascending=False
    )
    positions = np.arange(len(by_participant))
    color = GROUP_COLORS[4]
    output_dir.mkdir(parents=True, exist_ok=True)

    # How long every hover lasted, on a logarithmic scale, with the reading threshold
    figure, axes = plt.subplots(figsize=(7.0, 4.2), constrained_layout=True)
    axes.hist(
        np.clip(durations, 1, None),
        bins=np.logspace(0, 5, 31),
        color=color,
        alpha=0.6,
        zorder=2,
    )
    axes.set_xscale("log")
    style_comparison(axes=axes, label="Hovers", line=None, signed_ticks=False)
    axes.axvline(READING_HOVER_MS, color="black", linestyle="--", linewidth=1.0)
    # Set into the line, as the reference lines of the other figures are
    axes.text(
        READING_HOVER_MS,
        0.75,
        f"{READING_HOVER_MS} ms",
        transform=axes.get_xaxis_transform(),
        rotation=90,
        ha="center",
        va="center",
        fontsize=LINE_FONT_SIZE,
        alpha=0.6,
        bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.0},
    )
    axes.tick_params(axis="x", labelsize=TICK_FONT_SIZE)
    axes.set_xlabel("Hover duration (ms)", fontsize=LABEL_FONT_SIZE)
    path = output_dir / "hover_durations.pdf"
    figure.savefig(path, bbox_inches="tight", pad_inches=0.05)
    plt.close(figure)
    print(f"Saved the hover durations to '{path}'.")

    # Per participant, the share of questions with any hover and, over it, with the
    # judged claim's note read; and the seconds of hovers per question
    for name, label in (
        ("shares", "Share of questions"),
        ("time", "Hover time per\nquestion (s)"),
    ):
        figure, axes = plt.subplots(figsize=(7.0, 4.2), constrained_layout=True)
        if name == "shares":
            axes.bar(
                positions,
                by_participant["any_hover"],
                width=0.8,
                color=color,
                alpha=0.2,
                label="Any claim",
                zorder=2,
            )
            axes.bar(
                positions,
                by_participant["reading_hover"],
                width=0.8,
                color=color,
                alpha=0.6,
                label=f"Judged claim, {READING_HOVER_MS} ms or more",
                zorder=2,
            )
            axes.set_ylim(0, 1)
        else:
            axes.bar(
                positions,
                by_participant["hover_seconds"],
                width=0.8,
                color=color,
                alpha=0.6,
                zorder=2,
            )
        style_comparison(axes=axes, label=label, line=None, signed_ticks=False)
        axes.set_xticks([])
        axes.set_xlim(-0.6, max(len(positions), 2) - 0.4)
        axes.set_xlabel("G4 participants", fontsize=LABEL_FONT_SIZE)
        if name == "shares":
            axes.legend(
                loc="upper center",
                bbox_to_anchor=(0.5, -0.12),
                ncol=2,
                frameon=False,
                fontsize=LABEL_FONT_SIZE - 2,
                handlelength=1.2,
                columnspacing=1.2,
            )
        path = output_dir / f"hover_{name}.pdf"
        figure.savefig(path, bbox_inches="tight", pad_inches=0.05)
        plt.close(figure)
        print(f"Saved the hover {name} per participant to '{path}'.")

    print(
        f"Hovers in group 4 ({len(durations)} hovers over {len(answers)} answers; "
        f"{sum(duration >= READING_HOVER_MS for duration in durations)} of "
        f"{READING_HOVER_MS} ms or more):"
    )
    for _, row in by_participant.iterrows():
        print(
            f"  {row['prolific_id']}: questions with any hover {row['any_hover']:.2f}, "
            f"with one of {READING_HOVER_MS} ms or more on the judged claim "
            f"{row['reading_hover']:.2f}, "
            f"{row['hover_seconds']:.2f} s per question, {row['num_hovers']} hovers"
        )

    # Group 4's study questions, the attention checks left out, by whether the note of
    # the judged claim was read
    questions = answers[answers["attention_check"] == 0].assign(
        points=lambda frame: trial_points(trials=frame),
        # An answer's accuracy: 1 when right, as averaged over answers
        accuracy=lambda frame: frame["correct"],
    )
    # A question's difficulty: its accuracy over the answers of all groups, in buckets
    # of 10 points, 100% in the last
    item_accuracy = (
        trials[trials["attention_check"] == 0].groupby("item_id")["correct"].mean()
    )
    questions = questions.assign(
        bucket=np.minimum((questions["item_id"].map(item_accuracy) * 10).astype(int), 9)
    )
    by_reading = (
        questions.groupby(["pid", "reading_hover"])
        .agg(
            accuracy=("correct", "mean"),
            confidence=("confidence", "mean"),
            points=("points", "mean"),
        )
        .reset_index()
    )
    # Not read lighter than read, as known and not known are in the prior-knowledge
    # plots
    kinds = ((False, "Not read", 0.2), (True, "Read", 0.6))
    rng = np.random.default_rng(seed=0)
    tests = []
    print(
        f"Group 4 by whether the judged claim's note was read ({READING_HOVER_MS} ms or "
        "more), per bucket of difficulty: answers, mean, not read | read:"
    )
    # Per measure: the column, the y label, the y limits (None to fit the values) and
    # a reference line as style_comparison() takes it
    for column, label, limits, line in (
        ("accuracy", "Accuracy", (-0.03, 1.03), None),
        ("confidence", "Confidence", (-3, 103), None),
        ("points", "Points", None, (0.0, ":", None)),
    ):
        # Read against not read, a box each over the participants' averages
        figure, axes = plt.subplots(figsize=(5.0, 4.2), constrained_layout=True)
        values = [
            by_reading.loc[by_reading["reading_hover"] == reading, column]
            for reading, _, _ in kinds
        ]
        boxes = axes.boxplot(
            [list(kind_values) for kind_values in values],
            positions=range(len(kinds)),
            widths=0.5,
            showfliers=False,
            patch_artist=True,
            medianprops={"color": "black", "linewidth": 1.5},
            zorder=2,
        )
        for box, (_, _, alpha) in zip(boxes["boxes"], kinds):
            box.set(facecolor=color, alpha=alpha, edgecolor=color)
        spread = by_reading[column].max() - by_reading[column].min()
        seaborn.swarmplot(
            x=[position for position, vs in enumerate(values) for _ in vs],
            y=jitter_within(
                values=np.concatenate([list(vs) for vs in values]),
                amount=JITTER_SHARE * spread,
                rng=rng,
            ),
            native_scale=True,
            color=color,
            size=8.25,
            linewidth=0,
            ax=axes,
            zorder=3,
        )
        if limits is not None:
            axes.set_ylim(*limits)
        bottom, top = axes.get_ylim()
        tests.extend(
            {"figure": f"hover_{column}", "panel": label} | row
            for row in mark_significant_pairs(
                axes=axes,
                boxes={
                    kind_label: (
                        position,
                        by_reading[by_reading["reading_hover"] == reading].set_index(
                            "pid"
                        )[column],
                    )
                    for position, (reading, kind_label, _) in enumerate(kinds)
                },
                step=0.08 * (top - bottom),
                paired=True,
            )
        )
        style_comparison(
            axes=axes, label=f"{label} (G4)", line=line, signed_ticks=column == "points"
        )
        axes.set_xticks(range(len(kinds)), [kind_label for _, kind_label, _ in kinds])
        axes.set_xlim(-0.6, len(kinds) - 0.4)
        path = output_dir / f"hover_{column}.pdf"
        figure.savefig(path, bbox_inches="tight", pad_inches=0.05)
        plt.close(figure)
        print(f"Saved the {column} by reading to '{path}'.")

        # Per bucket of difficulty, a bar each for read and not read over the answers
        figure, axes = plt.subplots(figsize=(11.0, 4.6), constrained_layout=True)
        summary = (
            questions.groupby(["bucket", "reading_hover"])[column]
            .agg(["mean", "sem", "size"])
            .reindex(
                pd.MultiIndex.from_product(
                    [range(10), [reading for reading, _, _ in kinds]]
                )
            )
            .fillna({"size": 0})
        )
        for reading, kind_label, alpha in kinds:
            kind_summary = summary.xs(reading, level=1)
            offset = 0.2 if reading else -0.2
            axes.bar(
                kind_summary.index + offset,
                kind_summary["mean"],
                width=0.38,
                yerr=kind_summary["sem"],
                color=color,
                alpha=alpha,
                error_kw={"elinewidth": 1.2, "capsize": 3, "alpha": 0.8},
                label=kind_label,
                zorder=2,
            )
            # Every bar's number of answers just above the x axis, in a strip below
            # the bars and their error bars
            for bucket, row in kind_summary.iterrows():
                if row["size"] > 0:
                    axes.annotate(
                        f"{row['size']:.0f}",
                        xy=(bucket + offset, 0),
                        xycoords=axes.get_xaxis_transform(),
                        xytext=(0, 3),
                        textcoords="offset points",
                        ha="center",
                        va="bottom",
                        fontsize=TICK_FONT_SIZE - 5,
                        color="0.3",
                        zorder=4,
                    )
        # The y axis from the lowest bar or error bar, 0 at the highest, with a strip
        # of 10% of that range under it for the counts; no ticks in the strip
        lowest = min(0, (summary["mean"] - summary["sem"].fillna(0)).min())
        highest = (
            limits[1]
            if limits is not None
            else (summary["mean"] + summary["sem"].fillna(0)).max()
        )
        axes.set_ylim(
            lowest - 0.12 * (highest - lowest),
            # Some room over the highest error bar, when the values set the limits
            highest + (0.05 * (highest - lowest) if limits is None else 0),
        )
        axes.set_yticks(
            [tick for tick in axes.get_yticks() if lowest <= tick <= highest]
        )
        # Read against not read within every bucket, over the answers, the brackets
        # clear of the bars and their error bars
        for bucket in range(10):
            tests.extend(
                {
                    "figure": f"hover_difficulty_{column}",
                    "panel": f"{label}, {10 * bucket}\u2013{10 * bucket + 10}%",
                }
                | row
                for row in mark_significant_pairs(
                    axes=axes,
                    boxes={
                        kind_label: (
                            bucket + (0.2 if reading else -0.2),
                            questions.loc[
                                (questions["bucket"] == bucket)
                                & (questions["reading_hover"] == reading),
                                column,
                            ],
                        )
                        for reading, kind_label, _ in kinds
                    },
                    step=0.08 * (highest - lowest),
                    tops={
                        kind_label: summary.loc[(bucket, reading), "mean"]
                        + np.nan_to_num(summary.loc[(bucket, reading), "sem"])
                        for reading, kind_label, _ in kinds
                    },
                )
            )
        style_comparison(
            axes=axes, label=f"{label} (G4)", line=line, signed_ticks=column == "points"
        )
        axes.set_xticks(
            range(10),
            [f"{10 * bucket}\u2013{10 * bucket + 10}" for bucket in range(10)],
        )
        axes.tick_params(axis="x", labelsize=TICK_FONT_SIZE)
        axes.set_xlabel(
            "Question accuracy over all groups (%)",
            fontsize=LABEL_FONT_SIZE,
            labelpad=10,
        )
        axes.set_xlim(-0.6, 9.6)
        axes.legend(
            loc="upper center",
            bbox_to_anchor=(0.5, -0.25),
            ncol=len(kinds),
            frameon=False,
            fontsize=LABEL_FONT_SIZE,
        )
        path = output_dir / f"hover_difficulty_{column}.pdf"
        figure.savefig(path, bbox_inches="tight", pad_inches=0.05)
        plt.close(figure)
        print(f"  {label}:")
        for bucket in range(10):
            not_read, read = (summary.loc[(bucket, reading)] for reading, _, _ in kinds)
            if not_read["size"] or read["size"]:
                print(
                    f"    {10 * bucket}-{10 * bucket + 10}%: "
                    f"{not_read['size']:.0f}, {not_read['mean']:.2f} | "
                    f"{read['size']:.0f}, {read['mean']:.2f}"
                )
        print(f"  Saved the {column} by reading per difficulty to '{path}'.")
    return tests


def plot_results_by_demographics(
    trials: pd.DataFrame, participants: pd.DataFrame, output_dir: Path
) -> list[dict]:
    """Plot the participants' accuracy, confidence and points by their answer to every
    ordinal intake question of DEMOGRAPHICS, each question to a figure of its own, and
    print the medians.

    Parameters
    ----------
    trials: pd.DataFrame
        The answers of finished sessions, one row per answered question, with their
        "pid", "confidence" and whether the judgment was right ("correct").
    participants: pd.DataFrame
        One row per participant, by "pid", with a column per intake answer.
    output_dir: Path
        Directory the figures are saved to.

    Returns
    -------
    list[dict]
        The Games-Howell tests of every panel, as mark_significant_pairs() returns
        them, each with the name of its figure ("figure") and panel ("panel").
    """
    trials = trials.assign(points=trial_points(trials=trials))
    by_participant = trials.groupby("pid")
    averages = pd.DataFrame(
        {
            "accuracy": by_participant["correct"].mean(),
            "confidence": by_participant["confidence"].mean(),
            "points": by_participant["points"].mean(),
        }
    ).join(participants)
    color = "#4c78a8"
    tests = []
    output_dir.mkdir(parents=True, exist_ok=True)
    print("By demographics: participants, median accuracy, confidence and points:")
    for key, (title, answers) in DEMOGRAPHICS.items():
        # Free-text answers (the country) have too many values for a box each
        if answers is None:
            continue
        # The answers given, in the order of the form
        answers = [answer for answer in answers if (averages[key] == answer).any()]
        figure, axes_row = plt.subplots(
            1, 3, figsize=(5.0 * 3, 7.6), constrained_layout=True
        )
        # Per panel: the column of averages, the y label, the y limits (None to fit the
        # values) and a reference line as style_comparison() takes it
        for axes, (column, label, limits, line) in zip(
            axes_row,
            (
                ("accuracy", "Accuracy", (0.4, 1.0), None),
                ("confidence", "Confidence", (0, 100), None),
                ("points", "Points", None, (0.0, ":", None)),
            ),
        ):
            values = [
                averages.loc[averages[key] == answer, column] for answer in answers
            ]
            boxes = axes.boxplot(
                [list(answer_values) for answer_values in values],
                positions=range(len(answers)),
                widths=0.5,
                showfliers=False,
                patch_artist=True,
                medianprops={"color": "black", "linewidth": 1.5},
                zorder=2,
            )
            for box in boxes["boxes"]:
                box.set(facecolor=color, alpha=0.35, edgecolor=color)
            seaborn.swarmplot(
                data=averages[averages[key].isin(answers)],
                x=key,
                y=column,
                order=answers,
                color=color,
                size=8.25,
                linewidth=0,
                ax=axes,
                zorder=3,
            )
            if limits is not None:
                axes.set_ylim(*limits)
            bottom, top = axes.get_ylim()
            tests.extend(
                {"figure": f"demographics_{key}", "panel": label} | row
                for row in mark_significant_pairs(
                    axes=axes,
                    boxes={
                        answer: (position, answer_values)
                        for position, (answer, answer_values) in enumerate(
                            zip(answers, values)
                        )
                    },
                    step=0.08 * (top - bottom),
                )
            )
            style_comparison(
                axes=axes, label=label, line=line, signed_ticks=column == "points"
            )
            # An answer's name and its number of participants, slanted
            axes.set_xticks(
                range(len(answers)),
                [
                    f"{answer} ({len(answer_values)})"
                    for answer, answer_values in zip(answers, values)
                ],
                rotation=45,
                ha="right",
                rotation_mode="anchor",
            )
        path = output_dir / f"demographics_{key}.pdf"
        figure.savefig(path)
        plt.close(figure)
        print(f"  {title}:")
        for answer in answers:
            rows = averages[averages[key] == answer]
            print(
                f"    {answer}: {len(rows)}, accuracy {rows['accuracy'].median():.2f}, "
                f"confidence {rows['confidence'].median():.1f}, points "
                f"{rows['points'].median():.1f}"
            )
        print(f"  Saved to '{path}'.")
    return tests


def plot_prior_knowledge(trials: pd.DataFrame, output_dir: Path) -> list[dict]:
    """Plot the share of questions the participants said they knew, and their
    confidence, accuracy and points per question by whether they knew it, per group,
    each to a figure of its own, and print them.

    Parameters
    ----------
    trials: pd.DataFrame
        The answers of finished sessions, one row per answered question, with their
        "pid", "grp", whether the participant said they knew the answer ("knew"),
        "confidence" and whether the judgment was right ("correct").
    output_dir: Path
        Directory the figures are saved to.

    Returns
    -------
    list[dict]
        The Games-Howell tests of every panel, as mark_significant_pairs() returns
        them, each with the name of its figure ("figure") and panel ("panel").
    """
    trials = trials.assign(points=trial_points(trials=trials))
    knew_shares = trials.groupby("pid").agg(grp=("grp", "first"), knew=("knew", "mean"))
    by_answer = (
        trials.groupby(["pid", "knew"])
        .agg(
            grp=("grp", "first"),
            confidence=("confidence", "mean"),
            accuracy=("correct", "mean"),
            points=("points", "mean"),
        )
        .reset_index()
    )
    # The positions: one per group
    positions = [(f"G{group}", [group]) for group in GROUPS]
    position_colors = [GROUP_COLORS[group] for group in GROUPS]
    # The opacity of the boxes of questions not known and known
    knew_alphas = {0: 0.2, 1: 0.6}
    # The size of "N" and "Y" under the boxes, which sets how far below them the
    # groups are named, in every figure alike
    knew_label_size = LABEL_FONT_SIZE + 4
    group_label_offset = -14 - 1.3 * knew_label_size
    rng = np.random.default_rng(seed=0)
    tests = []
    output_dir.mkdir(parents=True, exist_ok=True)

    def draw(
        axes: plt.Axes,
        table: pd.DataFrame,
        column: str,
        offset: float,
        alpha: float,
        jitter: float,
    ) -> list[pd.Series]:
        """Draw a box per position over its participants' values, at the position
        shifted by offset, with a point per participant spread as a swarm.

        Parameters
        ----------
        axes: plt.Axes
            The panel to draw in.
        table: pd.DataFrame
            One row per participant, with their "grp" and the column.
        column: str
            The column of values.
        offset: float
            How far the boxes sit right of their positions.
        alpha: float
            The opacity of the boxes.
        jitter: float
            How far, at most, every point is moved up or down, so that participants
            with the same value (an accuracy of 1 over the few questions they knew) do
            not line up in one row; the boxes are of the values as they are.

        Returns
        -------
        list[pd.Series]
            The participants' values, per position.
        """
        values = [
            table.loc[table["grp"].isin(groups), column] for _, groups in positions
        ]
        boxes = axes.boxplot(
            [list(position_values) for position_values in values],
            positions=[index + offset for index in range(len(positions))],
            widths=0.32 if offset else 0.5,
            showfliers=False,
            patch_artist=True,
            medianprops={"color": "black", "linewidth": 1.5},
            zorder=2,
        )
        for box, color in zip(boxes["boxes"], position_colors):
            box.set(facecolor=color, alpha=alpha, edgecolor=color)
        # A swarm at each box's own x: on seaborn's native scale, so that it is as
        # wide as 0.8 times the spacing of the boxes drawn in this call
        seaborn.swarmplot(
            x=[index + offset for index, vs in enumerate(values) for _ in vs],
            y=jitter_within(
                values=np.concatenate([list(vs) for vs in values]),
                amount=jitter,
                rng=rng,
            ),
            hue=[label for (label, _), vs in zip(positions, values) for _ in vs],
            palette=dict(
                zip([label for label, _ in positions], position_colors, strict=True)
            ),
            native_scale=True,
            size=8.25,
            linewidth=0,
            legend=False,
            ax=axes,
            zorder=3,
        )
        return values

    # The share of questions known
    figure, axes = plt.subplots(figsize=(9.0, 5.4), constrained_layout=True)
    values = draw(
        axes=axes,
        table=knew_shares,
        column="knew",
        offset=0.0,
        alpha=0.35,
        jitter=JITTER_SHARE * knew_shares["knew"].max(),
    )
    # From 0 up to the largest share, as few questions were known
    axes.set_ylim(bottom=0)
    bottom, top = axes.get_ylim()
    tests.extend(
        {"figure": "prior_knowledge_share", "panel": "Share known"} | row
        for row in mark_significant_pairs(
            axes=axes,
            boxes={
                position_label: (index, position_values)
                for index, ((position_label, _), position_values) in enumerate(
                    zip(positions, values)
                )
            },
            step=0.08 * (top - bottom),
        )
    )
    style_comparison(axes=axes, label="Share known", line=None, signed_ticks=False)
    # The groups named as low as in the figures split by prior knowledge, under an
    # empty row where those have "N" and "Y", so that all are as high
    axes.set_xticks(range(len(positions)), [""] * len(positions))
    for index, (position_label, _) in enumerate(positions):
        axes.annotate(
            position_label,
            xy=(index, 0),
            xycoords=axes.get_xaxis_transform(),
            xytext=(0, group_label_offset),
            textcoords="offset points",
            ha="center",
            va="top",
            fontsize=LABEL_FONT_SIZE,
        )
    axes.set_xlim(-0.6, len(positions) - 0.4)
    path = output_dir / "prior_knowledge_share.pdf"
    figure.savefig(path, bbox_inches="tight", pad_inches=0.05)
    plt.close(figure)
    print(f"Saved the share of questions known to '{path}'.")

    print("Prior knowledge: participants, median of their averages, per answer:")
    # Per figure: the column of averages, the y label, the y limits (None to fit the
    # values) and a reference line as style_comparison() takes it
    for column, label, limits, line in (
        ("confidence", "Confidence", (0, 105), None),
        ("accuracy", "Accuracy", (0.4, 1.05), None),
        ("points", "Points", None, (0.0, ":", None)),
    ):
        figure, axes = plt.subplots(figsize=(9.0, 5.4), constrained_layout=True)
        for knew, offset in ((0, -0.2), (1, 0.2)):
            values = draw(
                axes=axes,
                table=by_answer[by_answer["knew"] == knew],
                column=column,
                offset=offset,
                alpha=knew_alphas[knew],
                jitter=JITTER_SHARE
                * (by_answer[column].max() - by_answer[column].min()),
            )
            print(
                f"  {label}, {'knew' if knew else 'did not know'}: "
                + "; ".join(
                    f"{position_label} {len(position_values)}, "
                    + (
                        f"{position_values.median():.3f}"
                        if len(position_values)
                        else "-"
                    )
                    for (position_label, _), position_values in zip(positions, values)
                )
            )
        if limits is not None:
            axes.set_ylim(*limits)
        # Known against not known within every group, the same participants: a paired
        # t-test over those who gave both answers
        bottom, top = axes.get_ylim()
        for index, (position_label, position_groups) in enumerate(positions):
            tests.extend(
                {
                    "figure": f"prior_knowledge_{column}",
                    "panel": f"{label}, {position_label}",
                }
                | row
                for row in mark_significant_pairs(
                    axes=axes,
                    boxes={
                        f"{position_label} {'Y' if knew else 'N'}": (
                            index + offset,
                            by_answer[
                                (by_answer["knew"] == knew)
                                & by_answer["grp"].isin(position_groups)
                            ].set_index("pid")[column],
                        )
                        for knew, offset in ((0, -0.2), (1, 0.2))
                    },
                    step=0.08 * (top - bottom),
                    paired=True,
                )
            )
        style_comparison(
            axes=axes, label=label, line=line, signed_ticks=column == "points"
        )
        # Under every box whether its questions were known, "N" or "Y", large, bold
        # and in its box's colour (lighter for "N", as its box is), and under each
        # pair its group
        axes.set_xticks(
            [
                index + offset
                for index in range(len(positions))
                for offset in (-0.2, 0.2)
            ],
            ["N", "Y"] * len(positions),
        )
        axes.tick_params(axis="x", labelsize=knew_label_size)
        for tick_index, tick_label in enumerate(axes.get_xticklabels()):
            tick_label.set_fontweight("bold")
            tick_label.set_color(position_colors[tick_index // 2])
            tick_label.set_alpha(0.55 if tick_index % 2 == 0 else 1.0)
        below_axis = axes.get_xaxis_transform()
        for index, (position_label, _) in enumerate(positions):
            axes.annotate(
                position_label,
                xy=(index, 0),
                xycoords=below_axis,
                xytext=(0, group_label_offset),
                textcoords="offset points",
                ha="center",
                va="top",
                fontsize=LABEL_FONT_SIZE,
            )
        # Thin lines between the groups, so that each pair of boxes reads as one
        for boundary in np.arange(0.5, len(positions) - 1):
            axes.axvline(boundary, color="0.6", linewidth=1.0, zorder=1)
        axes.set_xlim(-0.5, len(positions) - 0.5)
        path = output_dir / f"prior_knowledge_{column}.pdf"
        figure.savefig(path, bbox_inches="tight", pad_inches=0.05)
        plt.close(figure)
        print(f"Saved the {column} by prior knowledge to '{path}'.")
    return tests


def plot_claim_types(trials: pd.DataFrame, output_dir: Path) -> list[dict]:
    """Plot accuracy, confidence and points by type of claim, each to a figure of its
    own, a box per group over its participants' averages, and print them.

    Parameters
    ----------
    trials: pd.DataFrame
        The answers of the study's questions, one row per answered question, with
        their "pid", "grp", "claim_correct", "aligned", "confidence" and whether the
        judgment was right ("correct").
    output_dir: Path
        Directory the figures are saved to.

    Returns
    -------
    list[dict]
        The Games-Howell tests of every panel, as mark_significant_pairs() returns
        them, each with the name of its figure ("figure") and panel ("panel").
    """
    averages = (
        trials.assign(points=trial_points(trials=trials))
        .groupby(["pid", "claim_correct", "aligned"])
        .agg(
            grp=("grp", "first"),
            accuracy=("correct", "mean"),
            confidence=("confidence", "mean"),
            points=("points", "mean"),
        )
        .reset_index()
    )
    averages["claim_type"] = [
        CLAIM_TYPES[claim_correct, aligned]
        for claim_correct, aligned in zip(
            averages["claim_correct"], averages["aligned"]
        )
    ]
    groups = list(GROUPS)
    # The boxes of a type sit where seaborn's dodge puts its points: the groups spread
    # evenly over 0.8 around the type's position
    offsets = np.linspace(-0.3, 0.3, len(groups))
    rng = np.random.default_rng(seed=0)
    tests = []
    output_dir.mkdir(parents=True, exist_ok=True)
    print("By type of claim: participants, median of their averages, per group:")
    # Per figure: the column of averages, the y label, the y limits and a reference
    # line as style_comparison() takes it
    for column, label, limits, line in (
        ("accuracy", "Accuracy", (-0.06, 1.06), None),
        ("confidence", "Confidence", (-6, 106), None),
        (
            "points",
            "Points",
            (-MAX_LOSS_POINTS - 15, MAX_WIN_POINTS + 15),
            (0.0, ":", None),
        ),
    ):
        figure, axes = plt.subplots(figsize=(10.0, 4.6), constrained_layout=True)
        for offset, group in zip(offsets, groups):
            values = [
                averages.loc[
                    (averages["grp"] == group) & (averages["claim_type"] == type_label),
                    column,
                ]
                for type_label in CLAIM_TYPES.values()
            ]
            boxes = axes.boxplot(
                [list(type_values) for type_values in values],
                positions=[index + offset for index in range(len(CLAIM_TYPES))],
                widths=0.17,
                showfliers=False,
                patch_artist=True,
                medianprops={"color": "black", "linewidth": 1.5},
                zorder=2,
            )
            for box in boxes["boxes"]:
                box.set(
                    facecolor=GROUP_COLORS[group],
                    alpha=0.35,
                    edgecolor=GROUP_COLORS[group],
                )
            print(
                f"  {label}, {GROUPS[group]}: "
                + "; ".join(
                    f"{type_label.replace(chr(10), ' ')} {len(type_values)}, "
                    + (f"{type_values.median():.3f}" if len(type_values) else "-")
                    for type_label, type_values in zip(CLAIM_TYPES.values(), values)
                )
            )
        # A point per participant, spread sideways so that none overlap, over the box
        # of its group. Many participants share a value (an accuracy of 1 over a few
        # claims), which a swarm lays out in one row: the points are moved up or down
        # by up to JITTER_SHARE of the y range, so that such a row spreads out; the
        # boxes are of the values as they are
        jittered = averages.assign(
            **{
                column: jitter_within(
                    values=averages[column],
                    amount=JITTER_SHARE * (limits[1] - limits[0]),
                    rng=rng,
                )
            }
        )
        seaborn.swarmplot(
            data=jittered,
            x="claim_type",
            y=column,
            order=list(CLAIM_TYPES.values()),
            hue="grp",
            hue_order=groups,
            palette=GROUP_COLORS,
            dodge=True,
            size=5.5,
            linewidth=0,
            legend=False,
            ax=axes,
            zorder=3,
        )
        axes.set_ylim(*limits)
        # The groups compared within every type, each type's brackets over its boxes
        for index, type_label in enumerate(CLAIM_TYPES.values()):
            tests.extend(
                {"figure": f"claim_types_{column}", "panel": type_label} | row
                for row in mark_significant_pairs(
                    axes=axes,
                    boxes={
                        f"G{group}": (
                            index + offset,
                            averages.loc[
                                (averages["grp"] == group)
                                & (averages["claim_type"] == type_label),
                                column,
                            ],
                        )
                        for offset, group in zip(offsets, groups)
                    },
                    step=0.08 * (limits[1] - limits[0]),
                )
            )
        style_comparison(
            axes=axes, label=label, line=line, signed_ticks=column == "points"
        )
        # A type's name under its position on two lines, at the size of the y tick
        # labels: its correctness, and the certainty shown highlighted as the study's
        # "Coloring" style highlights it
        # The groups as tick labels under their boxes, the types' names under those
        axes.set_xticks(
            [index + offset for index in range(len(CLAIM_TYPES)) for offset in offsets],
            [f"G{group}" for _ in CLAIM_TYPES for group in groups],
        )
        axes.tick_params(axis="x", labelsize=TICK_FONT_SIZE - 3)
        below_ticks = -14 - 1.3 * (TICK_FONT_SIZE - 3)
        below_axis = axes.get_xaxis_transform()
        for index, type_label in enumerate(CLAIM_TYPES.values()):
            correctness, certainty = type_label.split(" / ")
            text_color, background = CERTAINTY_HIGHLIGHTS[certainty]
            axes.annotate(
                correctness,
                xy=(index, 0),
                xycoords=below_axis,
                xytext=(0, below_ticks),
                textcoords="offset points",
                ha="center",
                va="top",
                fontsize=TICK_FONT_SIZE,
            )
            axes.annotate(
                certainty,
                xy=(index, 0),
                xycoords=below_axis,
                xytext=(0, below_ticks - 4 - 1.3 * TICK_FONT_SIZE),
                textcoords="offset points",
                ha="center",
                va="top",
                fontsize=TICK_FONT_SIZE,
                color=text_color,
                bbox={
                    "boxstyle": "round,pad=0.2",
                    "facecolor": background,
                    "edgecolor": "none",
                },
            )
        # Thin lines between the types, so that each type's boxes read as a group
        for boundary in np.arange(0.5, len(CLAIM_TYPES) - 1):
            axes.axvline(boundary, color="0.6", linewidth=1.0, zorder=1)
        axes.set_xlim(-0.5, len(CLAIM_TYPES) - 0.5)
        path = output_dir / f"claim_types_{column}.pdf"
        figure.savefig(path)
        plt.close(figure)
        print(f"Saved the {column} by type of claim to '{path}'.")
    return tests


def plot_reliability(trials: pd.DataFrame, path: Path) -> None:
    """Plot a reliability diagram of the participants' belief that a claim is correct
    per group, a panel each, and print its bins.

    A participant judges the claim correct or incorrect and bets confidence c on that
    judgment. The scoring rule makes c the best report for a judgment right with
    probability q = (1 + c) / 2, so the belief that the claim is correct is q for a
    claim judged correct and 1 - q = (1 - c) / 2 for one judged incorrect, from 0 to
    100 like the confidence. A confidence of 0 is a belief of 50 either way.

    Parameters
    ----------
    trials: pd.DataFrame
        The answers of the study's questions, one row per answered question, with
        their "grp", "confidence", the participant's "answer" (1 for correct) and
        whether the claim is correct ("claim_correct").
    path: Path
        Where the figure is saved.
    """
    belief = np.where(
        trials["answer"] == 1,
        (100 + trials["confidence"]) / 2,
        (100 - trials["confidence"]) / 2,
    )
    # Bins of 10 points of belief, the last holding 90 to 100
    bin_starts = np.arange(0, 100, 10)
    trials = trials.assign(
        belief=belief,
        claim_correct=trials["claim_correct"].astype(float),
        bin_start=np.minimum(belief // 10 * 10, bin_starts[-1]),
    )
    groups = list(GROUPS)
    figure, axes_row = plt.subplots(
        1,
        len(groups),
        figsize=(6.0 * len(groups), 5.2),
        sharey=True,
        constrained_layout=True,
    )
    print(
        "Reliability per group: per bin of belief, share of claims correct (answers):"
    )
    for axes, group in zip(axes_row, groups):
        by_bin = (
            trials[trials["grp"] == group]
            .groupby("bin_start")
            .agg(
                mean=("claim_correct", "mean"),
                size=("claim_correct", "size"),
                belief=("belief", "mean"),
            )
            .reindex(bin_starts)
        )
        # A bar's colour is the stronger the larger the share of the group's answers
        # in its bin, the share also written at its foot
        shares = by_bin["size"].fillna(0) / by_bin["size"].sum()
        for start, accuracy, share in zip(bin_starts, by_bin["mean"], shares):
            if share == 0:
                continue
            alpha = 0.15 + 0.85 * share / shares.max()
            axes.bar(
                start + 5,
                accuracy,
                width=9,
                color=GROUP_COLORS[group],
                alpha=alpha,
                linewidth=0,
                zorder=2,
            )
            axes.text(
                start + 5,
                0.02,
                f"{share:.0%}",
                ha="center",
                va="bottom",
                rotation=90,
                fontsize=TICK_FONT_SIZE - 1,
                # White on the dark bars, where black would not read
                color="white" if alpha > 0.6 else "black",
                zorder=4,
            )
        # Expected calibration error: the gap between the share of claims correct and
        # the mean belief per bin, weighted by the bin's share of the answers
        ece = (shares * (by_bin["mean"] - by_bin["belief"] / 100).abs().fillna(0)).sum()
        # Centred between accuracy 0.8 and 1.0, near the left edge
        axes.text(
            0.05,
            0.9,
            f"ECE = {ece:.3f}",
            transform=axes.get_yaxis_transform(),
            ha="left",
            va="center",
            fontsize=LABEL_FONT_SIZE,
            bbox={
                "boxstyle": "round,pad=0.35",
                "facecolor": "white",
                "edgecolor": "0.6",
                "linewidth": 1.0,
            },
            zorder=5,
        )
        # Perfect calibration: share of claims correct equal to belief
        axes.plot(
            [0, 100],
            [0.0, 1.0],
            color="black",
            linestyle="--",
            linewidth=2.0,
            alpha=0.4,
            zorder=3,
        )
        axes.set_title(GROUPS[group], fontsize=LABEL_FONT_SIZE)
        axes.set_xlim(0, 100)
        axes.set_ylim(0, 1.0)
        axes.yaxis.grid(True, color="0.9", linewidth=0.8)
        axes.set_axisbelow(True)
        axes.tick_params(labelsize=TICK_FONT_SIZE)
        axes.spines[["top", "right"]].set_visible(False)
        print(
            f"  {GROUPS[group]} (ECE {ece:.3f}): "
            + "; ".join(
                f"{start}-{start + 9 if start < 90 else 100}: "
                + (f"{accuracy:.2f} ({size:.0f})" if size > 0 else "-")
                for start, (accuracy, size, _) in by_bin.fillna(0).iterrows()
            )
        )
    for axes in axes_row:
        axes.set_xlabel("Belief claim is correct", fontsize=LABEL_FONT_SIZE)
    axes_row[0].set_ylabel("Claims correct", fontsize=LABEL_FONT_SIZE)
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, bbox_inches="tight", pad_inches=0.05)
    plt.close(figure)
    print(f"Saved the reliability diagrams to '{path}'.")


def plot_styles(trials: pd.DataFrame, output_dir: Path) -> list[dict]:
    """Plot accuracy, confidence and points per style shown, each to a figure of its
    own, a box per style over the participants' averages over the claims they saw in it,
    and print them.

    Parameters
    ----------
    trials: pd.DataFrame
        The answers of the study's questions, one row per answered question, with
        their "pid", the "style" shown, the participant's "answer", whether the
        judgment was right ("correct") and "confidence".
    output_dir: Path
        Directory the figures are saved to.

    Returns
    -------
    list[dict]
        The Games-Howell tests of every figure, as mark_significant_pairs() returns
        them, each with the name of its figure ("figure") and panel ("panel").
    """
    averages = (
        trials.assign(points=trial_points(trials=trials))
        .groupby(["style", "pid"])
        .agg(
            accuracy=("correct", "mean"),
            confidence=("confidence", "mean"),
            points=("points", "mean"),
        )
        .reset_index()
    )
    styles = list(SHOWN_STYLES)
    rng = np.random.default_rng(seed=0)
    tests = []
    output_dir.mkdir(parents=True, exist_ok=True)
    print("Per style shown: participants, median of their averages:")
    # Per figure: the column of averages, the y label, the y limits (None to fit the
    # values) and a reference line as style_comparison() takes it
    for column, label, limits, line in (
        ("accuracy", "Accuracy", (-0.03, 1.03), None),
        ("confidence", "Confidence", (-3, 103), None),
        ("points", "Points", None, (0.0, ":", None)),
    ):
        if limits is None:
            spread = averages[column].max() - averages[column].min()
            limits = (
                averages[column].min() - 0.05 * spread,
                averages[column].max() + 0.05 * spread,
            )
        figure, axes = plt.subplots(figsize=(7.8, 4.2), constrained_layout=True)
        values = [averages.loc[averages["style"] == style, column] for style in styles]
        boxes = axes.boxplot(
            [list(style_values) for style_values in values],
            positions=range(len(styles)),
            widths=0.5,
            showfliers=False,
            patch_artist=True,
            medianprops={"color": "black", "linewidth": 1.5},
            zorder=2,
        )
        for box, style in zip(boxes["boxes"], styles):
            box.set(
                facecolor=SHOWN_STYLE_COLORS[style],
                alpha=0.35,
                edgecolor=SHOWN_STYLE_COLORS[style],
            )
        # A point per participant, spread sideways so that none overlap, moved up or
        # down by up to JITTER_SHARE of the y range: many share a value (an accuracy of
        # 1 over the few claims they saw in a style); the boxes are of the values as
        # they are
        jitter = JITTER_SHARE * (limits[1] - limits[0])
        seaborn.swarmplot(
            data=averages.assign(
                **{
                    column: jitter_within(
                        values=averages[column], amount=jitter, rng=rng
                    )
                }
            ),
            x="style",
            y=column,
            order=styles,
            hue="style",
            palette=SHOWN_STYLE_COLORS,
            size=8.25,
            linewidth=0,
            legend=False,
            ax=axes,
            zorder=3,
        )
        axes.set_ylim(*limits)
        tests.extend(
            {"figure": f"styles_{column}", "panel": label} | row
            for row in mark_significant_pairs(
                axes=axes,
                boxes={
                    SHOWN_STYLES[style]: (position, style_values)
                    for position, (style, style_values) in enumerate(
                        zip(styles, values)
                    )
                },
                step=0.08 * (limits[1] - limits[0]),
            )
        )
        style_comparison(
            axes=axes, label=label, line=line, signed_ticks=column == "points"
        )
        axes.set_xticks(range(len(styles)), [SHOWN_STYLES[style] for style in styles])
        print(
            f"  {label}: "
            + "; ".join(
                f"{SHOWN_STYLES[style]} {len(style_values)}, "
                + (f"{style_values.median():.3f}" if len(style_values) else "-")
                for style, style_values in zip(styles, values)
            )
        )
        path = output_dir / f"styles_{column}.pdf"
        figure.savefig(path, bbox_inches="tight", pad_inches=0.05)
        plt.close(figure)
        print(f"Saved the {column} per style to '{path}'.")
    return tests


def plot_order(trials: pd.DataFrame, path: Path) -> list[dict]:
    """Plot accuracy and confidence over the course of the study, per group, in blocks of
    ORDER_BLOCK questions, and print them.

    Parameters
    ----------
    trials: pd.DataFrame
        The answers of the study's questions, one row per answered question, with
        their "pid", "grp", the position they were shown at ("shown_order", from 1),
        whether the judgment was right ("correct") and "confidence".
    path: Path
        Where the figure is saved.

    Returns
    -------
    list[dict]
        The Games-Howell tests of the groups per block, as mark_significant_pairs()
        returns them, each with the name of its figure ("figure") and panel ("panel").
    """
    trials = trials[trials["shown_order"] > NUM_ALIGNED_FIRST]
    # A last block shorter than ORDER_BLOCK joins the one before, so that no block
    # rests on a few questions per participant
    num_full_blocks = (trials["shown_order"].max() - NUM_ALIGNED_FIRST) // ORDER_BLOCK
    trials = trials.assign(
        block=((trials["shown_order"] - NUM_ALIGNED_FIRST - 1) // ORDER_BLOCK).clip(
            upper=max(num_full_blocks - 1, 0)
        ),
    )
    averages = (
        trials.groupby(["grp", "block", "pid"])
        .agg(accuracy=("correct", "mean"), confidence=("confidence", "mean"))
        .reset_index()
    )
    blocks = sorted(trials["block"].unique())
    # Every block by the first and last positions in it
    block_labels = [
        f"{first}\u2013{last}"
        for first, last in trials.groupby("block")["shown_order"]
        .agg(["min", "max"])
        .reindex(blocks)
        .itertuples(index=False)
    ]
    figure, axes_row = plt.subplots(1, 2, figsize=(10.0, 3.2), constrained_layout=True)
    tests = []
    print("Over the course of the study (mean over participants), per group:")
    for axes, (column, title) in zip(
        axes_row, (("accuracy", "Accuracy"), ("confidence", "Confidence per question"))
    ):
        for group in GROUPS:
            summary = (
                averages[averages["grp"] == group]
                .groupby("block")[column]
                .agg(["mean", "sem"])
                .reindex(blocks)
            )
            axes.errorbar(
                range(len(blocks)),
                summary["mean"],
                yerr=summary["sem"],
                color=GROUP_COLORS[group],
                marker="o",
                markersize=4,
                linewidth=1.2,
                capsize=2,
                label=GROUPS[group],
            )
            print(
                f"  {title}, {GROUPS[group]}: "
                + "; ".join(
                    f"{label} {mean:.2f}"
                    for label, mean in zip(block_labels, summary["mean"])
                )
            )
        # The groups compared within every block; a star over a block whose Welch
        # ANOVA is significant, the pairs written to the tests only, as brackets do
        # not fit lines
        for index, (block, block_label) in enumerate(zip(blocks, block_labels)):
            rows = mark_significant_pairs(
                axes=axes,
                boxes={
                    f"G{group}": (
                        group,
                        averages.loc[
                            (averages["grp"] == group) & (averages["block"] == block),
                            column,
                        ],
                    )
                    for group in GROUPS
                },
                step=0.0,
                draw=False,
            )
            tests.extend(
                {"figure": path.stem, "panel": f"{title}, questions {block_label}"}
                | row
                for row in rows
            )
            if rows and rows[0]["panel_p"] < 0.05:
                axes.annotate(
                    "*"
                    * sum(rows[0]["panel_p"] < bound for bound in (0.05, 0.01, 0.001)),
                    xy=(index, 1),
                    xycoords=axes.get_xaxis_transform(),
                    ha="center",
                    va="top",
                    fontsize=12,
                )
        axes.set_xticks(range(len(blocks)), block_labels)
        axes.set_xlabel("Questions, by position shown", fontsize=8)
        axes.set_title(f"{title} over the course of the study", fontsize=9)
        axes.tick_params(labelsize=7)
        axes.spines[["top", "right"]].set_visible(False)
    axes_row[0].set_ylim(0, 1.02)
    axes_row[1].set_ylim(0, 105)
    axes_row[0].legend(fontsize=7, frameon=False, loc="lower left")
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path)
    plt.close(figure)
    print(f"Saved the results over the course of the study to '{path}'.")
    return tests


def write_tests(tests: list[dict], path: Path) -> None:
    """Write the pairwise tests of every figure to a Markdown document: a section per
    figure, a table per panel with the panel's test above it.

    Parameters
    ----------
    tests: list[dict]
        The tests, as mark_significant_pairs() returns them, each with the name of its
        figure ("figure") and panel ("panel").
    path: Path
        The document to write.
    """
    lines = [
        "# Pairwise tests of the u-tagging study",
        "",
        "Every panel's boxes compared pairwise over the participants' averages, one per "
        "participant. Independent boxes (groups, demographic answers) by the "
        "Games-Howell test, which allows unequal variances and corrects for all pairs "
        "of the panel, with the Welch ANOVA of the panel's boxes above the table; the "
        "questions known and not known of a group, the same participants, by a paired "
        "t-test over the participants who gave both. Difference and Hedges' g are the "
        "second box minus the first. Boxes of fewer than two participants are left "
        "out. Stars: * p < .05, ** p < .01, *** p < .001.",
    ]
    table = pd.DataFrame(tests)
    for figure, figure_tests in table.groupby("figure", sort=False):
        lines += ["", f"## {figure}.pdf"]
        for panel, panel_tests in figure_tests.groupby("panel", sort=False):
            lines += [
                "",
                f"### {panel}".replace("\n", " "),
                "",
                panel_tests.iloc[0]["summary"],
                "",
                "| First | Second | n | Difference | Hedges' g | p | |",
                "|---|---|---|---|---|---|---|",
            ]
            for _, row in panel_tests.iterrows():
                stars = "*" * sum(row["pval"] < bound for bound in (0.05, 0.01, 0.001))
                lines.append(
                    f"| {row['first']} | {row['second']} | {row['num_first']} / "
                    f"{row['num_second']} | {row['diff']:+.3f} | {row['hedges']:+.2f} | "
                    f"{row['pval']:.4f} | {stars} |"
                )
    path.write_text("\n".join(lines) + "\n")
    print(f"Saved the pairwise tests to '{path}'.")


def write_bonuses(results_path: Path, prolific_export: Path | None, path: Path) -> None:
    """Write the bonus of every finished session as a "<submission ID>,<amount>" line
    for Prolific's bulk bonus payments, and print what could not be matched and the
    total.

    Parameters
    ----------
    results_path: Path
        The CSV that /admin/export.csv downloads.
    prolific_export: Path | None
        The submissions export of the Prolific study, with "Submission id" and
        "Participant id" columns, or None to write the participant IDs instead.
    path: Path
        Where the list is written.
    """
    trials = pd.read_csv(results_path)
    sessions = (
        trials[trials["final_reward_cents"].notna()]
        .groupby("pid")
        .agg(
            prolific_id=("prolific_id", "first"),
            bonus_cents=("final_reward_cents", "first"),
        )
    )
    repeated = sessions["prolific_id"][sessions["prolific_id"].duplicated()]
    if len(repeated):
        print(
            "Participants with more than one finished session, each paid once per "
            f"session: {', '.join(sorted(set(repeated)))}"
        )
    sessions = sessions[sessions["prolific_id"].notna()]
    ids = sessions["prolific_id"]
    if prolific_export is not None:
        submissions = pd.read_csv(prolific_export)
        # Prolific's headers vary in case between exports
        submissions.columns = [column.strip().lower() for column in submissions.columns]
        submission_ids = submissions.set_index("participant id")["submission id"]
        missing = sessions.loc[~ids.isin(submission_ids.index), "prolific_id"]
        for prolific_id in missing:
            print(f"  No Prolific submission for session of {prolific_id}, left out.")
        for prolific_id in sorted(set(submission_ids.index) - set(ids)):
            print(f"  No finished session for Prolific submission of {prolific_id}.")
        sessions = sessions[ids.isin(submission_ids.index)]
        ids = sessions["prolific_id"].map(submission_ids)
    else:
        print(
            "  No --prolific-export given: the list holds participant IDs, not "
            "submission IDs."
        )
    paid = sessions["bonus_cents"] > 0
    lines = [
        f"{identifier},{cents / 100:.2f}"
        for identifier, cents in zip(ids[paid], sessions.loc[paid, "bonus_cents"])
    ]
    path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")
    print(
        f"Saved {len(lines)} bonus(es), {sessions.loc[paid, 'bonus_cents'].sum() / 100:.2f} "
        f"in total, to '{path}' ({int((~paid).sum())} of 0.00 left out)."
    )


def main() -> None:
    """Read the export of the u-tagging study and plot its results."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--results",
        type=Path,
        nargs="+",
        default=DEFAULT_RESULTS,
        help="CSVs that /admin/export.csv downloads, one per run of the study, analyzed "
        f"together (default: {' '.join(map(str, DEFAULT_RESULTS))}).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Directory the figures are saved to (default: a figures/ directory next "
        "to the first --results).",
    )
    parser.add_argument(
        "--prolific-export",
        type=Path,
        default=None,
        help="Submissions export of the Prolific study, for the submission IDs of the "
        "bonuses (default: none, the bonuses listed by participant ID).",
    )
    parser.add_argument(
        "--question-bank",
        type=Path,
        default=DEFAULT_QUESTION_BANK,
        help="Question bank the study served, for the claims of the questions "
        f"(default: {DEFAULT_QUESTION_BANK}).",
    )
    args = parser.parse_args()
    output_dir = args.output_dir or args.results[0].parent / "figures"
    trials, participants = load_results(paths=args.results)
    plot_demographics(participants=participants, path=output_dir / "demographics.pdf")
    tests = plot_results_by_demographics(
        trials=trials, participants=participants, output_dir=output_dir
    )
    tests += plot_prior_knowledge(trials=trials, output_dir=output_dir)
    tests += plot_participant_averages(trials=trials, output_dir=output_dir)
    items = load_items(question_dir=args.question_bank)
    plot_style_preferences(trials=trials, path=output_dir / "style_preferences.pdf")
    plot_style_choices(trials=trials, output_dir=output_dir)
    tests += plot_hovers(trials=trials.join(items, on="item_id"), output_dir=output_dir)
    # The study's questions with their claims, the attention checks left out
    questions = trials[trials["attention_check"] == 0].join(items, on="item_id")
    tests += plot_claim_types(trials=questions, output_dir=output_dir)
    plot_reliability(trials=questions, path=output_dir / "reliability.pdf")
    tests += plot_styles(trials=questions, output_dir=output_dir)
    tests += plot_order(trials=questions, path=output_dir / "order.pdf")
    write_tests(tests=tests, path=output_dir / "pairwise_tests.md")
    # Each run is paid on its own Prolific study, so each gets its own list
    for results_path in args.results:
        write_bonuses(
            results_path=results_path,
            prolific_export=args.prolific_export,
            path=results_path.parent / f"bonuses_{results_path.stem}.txt",
        )


if __name__ == "__main__":
    main()
