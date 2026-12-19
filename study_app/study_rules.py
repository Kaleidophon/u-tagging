"""
The rules of the u-tagging study: what an answer wins or loses, the attention checks
and when a participant fails them, the styles answers are shown in, and the questions a
participant starts with.

app.py serves and pays the study by them, convert_jsonl.py copies the attention checks
into a question bank, and scripts/analyze_u_tagging_study.py analyses the
answers by them, so all three hold the same rules. Nothing here needs Flask.
"""

# STD
import os
import re

BASE = os.path.dirname(os.path.abspath(__file__))

# The page's settings, as static/config.js sets them: the most a question can win, in
# pounds, at confidence 100, and the questions per participant. Read from the page's
# own file, so that what the page promises and what the server pays out can never
# disagree. A point is a thousandth of a pound of bonus.
with open(os.path.join(BASE, "static", "config.js")) as config_file:
    CONFIG_SETTINGS = dict(
        re.findall(r"window\.(\w+)\s*=\s*([0-9.]+)", config_file.read())
    )
for setting in ("MAX_WIN", "NUM_QUESTIONS"):
    if setting not in CONFIG_SETTINGS:
        raise RuntimeError(f"static/config.js must set window.{setting} = <number>;")
MAX_WIN = float(CONFIG_SETTINGS["MAX_WIN"])
NUM_QUESTIONS = int(CONFIG_SETTINGS["NUM_QUESTIONS"])

# The question bank used unless --question-bank or QUESTION_BANK names another, relative
# to this directory: the u-tagging study's questions, as convert_jsonl.py --study-data
# writes them
DEFAULT_QUESTION_BANK = "study_questions"
# How many questions every participant starts with whose claim is correct and shown as
# certain, from the questions marked "aligned"
NUM_ALIGNED_FIRST = 2
# The attention checks, by question id, with what their claim is and how it is shown
ATTENTION_CHECKS = {
    "a001": "Seasons (correct claim, shown as certain)",
    "a002": "Heart (wrong claim, shown as certain)",
    "a003": "Bicycle (correct claim, shown as uncertain)",
}
# A participant who fails more attention checks than this is sent to the end of the
# study at once, and left out of every analysis
MAX_FAILED_ATTENTION_CHECKS = 1
# The styles an answer's uncertainty is shown in, by their name in the export, in the
# order the app cycles through them
STYLES = ("numbers", "labels", "hedges", "colour")


def question_points(confidence, correct):
    """Points an answer wins or loses, as the page's questionPoints() shows them.

    With c = confidence / 100, a right judgment wins s * (c - c^2 / 2) points and a wrong
    one loses s * (c + c^2 / 2), where s = 2000 * MAX_WIN makes confidence 100 win
    MAX_WIN * 1000 points. Works on single answers and, elementwise, on columns of them.

    Parameters
    ----------
    confidence: int | pd.Series
        The confidence given, from 0 to 100.
    correct: bool | pd.Series
        Whether the judgment was right, as a bool or as 0 or 1.

    Returns
    -------
    float | pd.Series
        The points won (positive) or lost (negative), unrounded.
    """
    c = confidence / 100
    scale = 2000 * MAX_WIN

    return correct * scale * (c - c * c / 2) - (1 - correct) * scale * (c + c * c / 2)
