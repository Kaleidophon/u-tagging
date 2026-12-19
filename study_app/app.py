import argparse
import csv
import io
import ipaddress
import itertools
import json
import math
import os
import random
import re
import sqlite3
import time
import uuid
from flask import Flask, request, jsonify, Response
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from study_rules import (
    DEFAULT_QUESTION_BANK,
    MAX_FAILED_ATTENTION_CHECKS,
    NUM_ALIGNED_FIRST,
    NUM_QUESTIONS,
    STYLES,
    question_points,
)

# The NUM_ALIGNED_FIRST questions every participant starts with have a confidence of at
# least FIRST_MIN_CONFIDENCE, which every style shows as certain ("certain" or above as a
# label)
FIRST_MIN_CONFIDENCE = 0.75
# Share of the questions at the start and at the end of the study that never holds an
# attention check
ATTENTION_MARGIN = 0.1
# A participant who fails more attention checks than MAX_FAILED_ATTENTION_CHECKS, makes
# more blocked copy attempts than MAX_COPY_ATTEMPTS, or leaves the page more often than
# MAX_TAB_SWITCHES or for longer than MAX_AWAY_MS in total over the study, is sent to the
# end of the study at once (stop_reason()). The completion code they get, a key of
# static/completion_codes.js: "failed_checks" for the attention checks, "suspicious" for
# the copy attempts, the leaving, and confidence 100 on more than MAX_CERTAIN_SHARE of
# the answers
MAX_COPY_ATTEMPTS = 3
MAX_TAB_SWITCHES = 10
MAX_AWAY_MS = 60_000
MAX_CERTAIN_SHARE = 0.95
# The sessions group balancing counts: real ones not flagged or aborted, whose
# participants get the normal completion code or are still answering
BALANCED_SESSIONS = "is_test=0 and coalesce(flagged, 0)=0 and coalesce(aborted, 0)=0"

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the human evaluation study.")
    parser.add_argument(
        "--question-bank",
        "--question_bank",
        dest="question_bank",
        default=os.environ.get("QUESTION_BANK", DEFAULT_QUESTION_BANK),
        help=f"Folder containing question JSON files (default: {DEFAULT_QUESTION_BANK}).",
    )
    parser.add_argument("--database", help="Optional SQLite database file override.")
    args, _ = parser.parse_known_args()
    os.environ["QUESTION_BANK"] = args.question_bank
    if args.database:
        os.environ["STUDY_DB"] = args.database

BASE = os.path.dirname(os.path.abspath(__file__))
QUESTION_BANK = os.environ.get("QUESTION_BANK", DEFAULT_QUESTION_BANK)
QUESTION_BANK_DIR = (
    QUESTION_BANK if os.path.isabs(QUESTION_BANK) else os.path.join(BASE, QUESTION_BANK)
)
QUESTION_BANK_NAME = os.path.basename(os.path.normpath(QUESTION_BANK_DIR))
safe_bank_name = "".join(
    char if char.isalnum() or char in "-_" else "_" for char in QUESTION_BANK_NAME
)
DB = os.environ.get("STUDY_DB", os.path.join(BASE, f"study_{safe_bank_name}.db"))
if not os.path.isabs(DB):
    DB = os.path.join(BASE, DB)
ADMIN_KEY = os.environ.get("ADMIN_KEY", "change-me")
# The Prolific completion codes the end pages show, as static/completion_codes.js sets
# them; one left "" shows as "Code missing", so the participants it is for cannot
# complete their submission
with open(os.path.join(BASE, "static", "completion_codes.js")) as codes_file:
    completion_codes = dict(
        re.findall(r'^\s*(\w+)\s*:\s*"([^"]*)"', codes_file.read(), re.M)
    )
for name in ("completed", "failed_checks", "suspicious", "aborted"):
    if not completion_codes.get(name, "").strip():
        print(
            f"WARNING: the '{name}' completion code is missing in "
            'static/completion_codes.js; its end page shows "Code missing".'
        )


AGE_GROUPS = {"0-18", "19-25", "26-34", "35-44", "45-54", "55+"}
GENDERS = {"Female", "Male", "Non-binary", "Prefer not to say"}
EDUCATION_LEVELS = {"High school", "Bachelor", "Master", "PhD", "Other"}
# Five-point answers on how a participant regards AI chatbots and their answers
AI_ATTITUDES = {
    "Very negative",
    "Somewhat negative",
    "Neutral",
    "Somewhat positive",
    "Very positive",
}
AI_TRUST_LEVELS = {"Not at all", "Slightly", "Moderately", "Mostly", "Completely"}


def load_items():
    question_dir = QUESTION_BANK_DIR
    items = {}
    for filename in sorted(os.listdir(question_dir)):
        if not filename.endswith(".json"):
            continue
        path = os.path.join(question_dir, filename)
        try:
            with open(path, encoding="utf-8") as f:
                item = json.load(f)
        except json.JSONDecodeError as e:
            raise ValueError(f"{path}: invalid JSON ({e})") from e
        if not isinstance(item, dict):
            raise ValueError(f"{path}: expected a JSON object")
        item_id = item.get("id")
        if not isinstance(item_id, str) or not item_id.strip():
            raise ValueError(f"{path}: 'id' must be a non-empty string")
        if item_id in items:
            raise ValueError(f"{path}: duplicate question id {item_id!r}")
        if not isinstance(item.get("field"), str) or not item["field"].strip():
            raise ValueError(f"{path}: 'field' must be a non-empty string")
        if not isinstance(item.get("question"), str) or not item["question"].strip():
            raise ValueError(f"{path}: 'question' must be a non-empty string")
        target = item.get("target")
        if (
            not isinstance(target, dict)
            or not isinstance(target.get("text"), str)
            or not target["text"].strip()
        ):
            raise ValueError(f"{path}: 'target.text' must be a non-empty string")
        if not isinstance(target.get("correct"), bool):
            raise ValueError(f"{path}: 'target.correct' must be true or false")
        if "attention_check" in item and not isinstance(item["attention_check"], bool):
            raise ValueError(f"{path}: 'attention_check' must be true or false")
        if "aligned" in item and not isinstance(item["aligned"], bool):
            raise ValueError(f"{path}: 'aligned' must be true or false")
        # The belief state summary of group 4's notes, whose passages the claims point
        # into by "spans"
        summary = item.get("summary")
        if summary is not None and (
            not isinstance(summary, str) or not summary.strip()
        ):
            raise ValueError(f"{path}: 'summary' must be a non-empty string")
        segments = item.get("segments")
        if not isinstance(segments, list) or not segments:
            raise ValueError(f"{path}: 'segments' must be a non-empty array")
        # The segment of the claim asked about, marked in the answer on the question page
        target_segment = item.get("target_segment")
        if target_segment is not None and (
            isinstance(target_segment, bool)
            or not isinstance(target_segment, int)
            or not 0 <= target_segment < len(segments)
            or "c" not in segments[target_segment]
        ):
            raise ValueError(
                f"{path}: 'target_segment' must be the index of a claim segment"
            )
        for index, segment in enumerate(segments):
            prefix = f"{path}: segments[{index}]"
            if not isinstance(segment, dict):
                raise ValueError(f"{prefix} must be an object")
            # A segment without a confidence is text between claims, shown plain
            keys = ("t", "h", "s") if "c" in segment else ("t",)
            for key in keys:
                if not isinstance(segment.get(key), str) or not segment[key].strip():
                    raise ValueError(f"{prefix}.{key} must be a non-empty string")
            if "c" not in segment:
                continue
            confidence = segment.get("c")
            if (
                isinstance(confidence, bool)
                or not isinstance(confidence, (int, float))
                or not 0 <= confidence <= 1
            ):
                raise ValueError(f"{prefix}.c must be a number from 0 to 1")
            spans = segment.get("spans", [])
            if spans and summary is None:
                raise ValueError(f"{prefix}.spans needs the item's 'summary'")
            if not isinstance(spans, list) or not all(
                isinstance(span, list)
                and len(span) == 2
                and all(
                    isinstance(end, int) and not isinstance(end, bool) for end in span
                )
                and 0 <= span[0] < span[1] <= len(summary)
                for span in spans
            ):
                raise ValueError(
                    f"{prefix}.spans must be [start, end] pairs within the summary"
                )
        items[item_id] = item
    if not items:
        raise ValueError(f"No question JSON files found in {question_dir}")
    return items


ITEMS = load_items()
# The onboarding promises winnings of up to MAX_WIN per question over NUM_QUESTIONS questions,
# which only holds when every participant answers that many
if NUM_QUESTIONS != len(ITEMS):
    raise RuntimeError(
        f"static/config.js sets window.NUM_QUESTIONS = {NUM_QUESTIONS}, "
        f"but {QUESTION_BANK_DIR} holds {len(ITEMS)} questions"
    )

# The questions per subject area, with the share of correct claims and of claims whose
# tag agrees with their correctness, from the sources convert_jsonl.py writes next to the
# question bank; attention checks have no source and are not counted
SOURCES_PATH = os.path.join(QUESTION_BANK_DIR, ".study_sources.jsonl")
if os.path.exists(SOURCES_PATH):
    with open(SOURCES_PATH, encoding="utf-8") as sources_file:
        sources = [
            source for source in map(json.loads, sources_file) if source["id"] in ITEMS
        ]
    print(f"Study questions in {QUESTION_BANK_NAME} (attention checks left out):")
    for topic, topic_sources in itertools.chain(
        (
            (topic, [source for source in sources if source["topic"] == topic])
            for topic in sorted({source["topic"] for source in sources})
        ),
        [("All", sources)],
    ):
        num_topic = max(len(topic_sources), 1)
        print(
            f"  {topic:<28} {len(topic_sources):>3} question(s), "
            f"{sum(source['label'] == 'correct' for source in topic_sources) / num_topic:6.1%} correct, "
            f"{sum(source['agreement'] == 'agree' for source in topic_sources) / num_topic:6.1%} aligned"
        )
else:
    print(f"No {SOURCES_PATH}: subject areas, correctness and alignment not shown.")

app = Flask(__name__, static_folder="static", static_url_path="")
CORS(app)


# Errors of the API as JSON, which the page shows, instead of an HTML error page; the
# traceback still goes to the server's error log
@app.errorhandler(Exception)
def api_error(error):
    if isinstance(error, HTTPException):
        if not request.path.startswith("/api/"):
            return error
        return jsonify(error=f"{error.code} {error.name}"), error.code
    app.logger.exception("Unhandled error on %s", request.path)
    return jsonify(error=f"server error ({type(error).__name__}: {error})"), 500


def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


with db() as c:
    c.executescript("""
    create table if not exists participants(pid text primary key, prolific_id text, grp int,
      plan text, intake text, started real, finished real, reward real, is_test int not null default 0,
      question_bank text not null default 'questions',
      synthetic_correctness int not null default 0);
    create table if not exists trials(pid text, idx int, item_id text, field text, n_words int,
      style text, pair text, chosen text, answer int, correct int, knew int, confidence int,
      bet_cents int, default_style text, hovers text, t_pick real, t_answer real,
      primary key(pid, idx));""")
    if "is_test" not in {
        r["name"] for r in c.execute("pragma table_info(participants)")
    }:
        c.execute("alter table participants add column is_test int not null default 0")
    if "question_bank" not in {
        r["name"] for r in c.execute("pragma table_info(participants)")
    }:
        c.execute(
            "alter table participants add column question_bank text not null default 'questions'"
        )
    if "synthetic_correctness" not in {
        r["name"] for r in c.execute("pragma table_info(participants)")
    }:
        c.execute(
            "alter table participants add column synthetic_correctness int not null default 0"
        )
    if "final_reward_cents" not in {
        r["name"] for r in c.execute("pragma table_info(participants)")
    }:
        c.execute("alter table participants add column final_reward_cents int")
    if "comments" not in {
        r["name"] for r in c.execute("pragma table_info(participants)")
    }:
        c.execute("alter table participants add column comments text")
    if "looked_up" not in {
        r["name"] for r in c.execute("pragma table_info(participants)")
    }:
        c.execute("alter table participants add column looked_up int")
    if "flagged" not in {
        r["name"] for r in c.execute("pragma table_info(participants)")
    }:
        c.execute("alter table participants add column flagged int")
    if "aborted" not in {
        r["name"] for r in c.execute("pragma table_info(participants)")
    }:
        c.execute("alter table participants add column aborted int")
    for name in ("attention_checks", "attention_checks_passed"):
        if name not in {
            r["name"] for r in c.execute("pragma table_info(participants)")
        }:
            c.execute(f"alter table participants add column {name} int")
    if "bet_cents" not in {r["name"] for r in c.execute("pragma table_info(trials)")}:
        c.execute("alter table trials add column bet_cents int")
    if "default_style" not in {
        r["name"] for r in c.execute("pragma table_info(trials)")
    }:
        c.execute("alter table trials add column default_style text")
    if "preferred_style" not in {
        r["name"] for r in c.execute("pragma table_info(trials)")
    }:
        c.execute("alter table trials add column preferred_style text")
    if "preferred_different" not in {
        r["name"] for r in c.execute("pragma table_info(trials)")
    }:
        c.execute("alter table trials add column preferred_different int")
    for name, definition in (
        ("question_order", "int"),
        ("shown_order", "int"),
        ("attention_check", "int not null default 0"),
        ("attention_passed", "int"),
        ("copy_attempts", "int"),
        ("tab_switches", "int"),
        ("away_ms", "int"),
    ):
        if name not in {r["name"] for r in c.execute("pragma table_info(trials)")}:
            c.execute(f"alter table trials add column {name} {definition}")


def public(item, target_claim_index=None):  # never send the ground truth to the browser
    d = dict(item)
    target_text = item["target"]["text"]
    if target_claim_index is not None:
        target_text = item["segments"][target_claim_index]["t"]
        # The claim drawn for this participant is the one marked in the answer
        d["target_segment"] = target_claim_index
    d["target"] = {"text": target_text}
    d.pop("attention_check", None)
    d.pop("aligned", None)
    d.pop("random_target_claim", None)
    d.pop("synthetic_correctness", None)
    return d


def balanced_group2_styles(c, count, include_existing=True):
    usage = {style: 0 for style in STYLES}
    if include_existing:
        for row in c.execute(
            f"select plan from participants where grp=2 and {BALANCED_SESSIONS}"
        ):
            for step in json.loads(row["plan"]):
                if step.get("style") in usage:
                    usage[step["style"]] += 1
    result = []
    used_in_cycle = set()
    for _ in range(count):
        available = [style for style in STYLES if style not in used_in_cycle]
        if not available:
            used_in_cycle.clear()
            available = STYLES
        least_used = min(usage[style] for style in available)
        style = random.choice([name for name in available if usage[name] == least_used])
        result.append(style)
        usage[style] += 1
        used_in_cycle.add(style)
    return result


@app.get("/")
def index():
    return app.send_static_file("index.html")


def session_reply(c, pid, grp, is_test, plan):
    """The page's view of a session: its group, plan and items, and how far it got.

    Parameters
    ----------
    c: sqlite3.Connection | None
        Connection to read the session's answers so far from, or None for a session that
        has just started and has none.
    pid: str
        The session's id.
    grp: int
        The session's group.
    is_test: int
        Whether the session is a test session.
    plan: list[dict]
        The session's plan, one step per question, with the target claims drawn for it.

    Returns
    -------
    flask.Response
        JSON with "pid", "group", "is_test", the "plan" without the target claims, the
        "items" it shows, "idx", the index of the next question to answer,
        "winnings_points" so far, and "stopped", why the study has ended for it
        (stop_reason()), or None.
    """
    rows = (
        c.execute(
            "select correct, confidence, attention_check, attention_passed, "
            "copy_attempts, tab_switches, away_ms from trials where pid=? order by idx",
            (pid,),
        ).fetchall()
        if c is not None
        else []
    )
    item_ids = {step["item_id"] for step in plan}
    item_ids.update(
        step["preview_item_id"] for step in plan if "preview_item_id" in step
    )
    target_claim_indices = {
        step["item_id"]: step.get("target_claim_index") for step in plan
    }
    client_plan = [
        {key: value for key, value in step.items() if key != "target_claim_index"}
        for step in plan
    ]
    return jsonify(
        pid=pid,
        group=grp,
        is_test=bool(is_test),
        plan=client_plan,
        items={
            item_id: public(ITEMS[item_id], target_claim_indices.get(item_id))
            for item_id in item_ids
        },
        idx=len(rows),
        winnings_points=winnings_points(rows=rows),
        stopped=stop_reason(rows=rows),
    )


def stop_reason(rows):
    """Why a session's answers end the study early, if they do.

    Parameters
    ----------
    rows: list[sqlite3.Row]
        The session's answers, each with its "attention_check", "attention_passed",
        "copy_attempts", "tab_switches" and "away_ms".

    Returns
    -------
    str | None
        "failed_checks" when more than MAX_FAILED_ATTENTION_CHECKS attention checks were
        failed, else "copying" when more than MAX_COPY_ATTEMPTS copy attempts were
        blocked over all answers, else "away" when the page was left more than
        MAX_TAB_SWITCHES times or for more than MAX_AWAY_MS in total, else None.
    """
    failed = sum(bool(r["attention_check"]) and not r["attention_passed"] for r in rows)
    if failed > MAX_FAILED_ATTENTION_CHECKS:
        return "failed_checks"
    if sum(r["copy_attempts"] or 0 for r in rows) > MAX_COPY_ATTEMPTS:
        return "copying"
    if (
        sum(r["tab_switches"] or 0 for r in rows) > MAX_TAB_SWITCHES
        or sum(r["away_ms"] or 0 for r in rows) > MAX_AWAY_MS
    ):
        return "away"
    return None


def latest_session(c, prolific_id):
    """The latest session, not a test one, of a Prolific participant.

    Parameters
    ----------
    c: sqlite3.Connection
        Connection to the study database.
    prolific_id: str | None
        The participant's PROLIFIC_PID, or None when the page had none.

    Returns
    -------
    sqlite3.Row | None
        The session's "pid", "grp", "plan", "is_test" and "finished", or None when the
        participant has none or no id was given.
    """
    if not prolific_id:
        return None
    return c.execute(
        "select pid, grp, plan, is_test, finished from participants "
        "where prolific_id=? and is_test=0 order by started desc limit 1",
        (prolific_id,),
    ).fetchone()


@app.post("/api/resume")
def resume():
    """A Prolific participant's unfinished session, to continue it after a reload."""
    j = request.json if isinstance(request.json, dict) else {}
    with db() as c:
        session = latest_session(c=c, prolific_id=j.get("prolific_id"))
        if session is None:
            return jsonify(found=False)
        # A finished session, aborted ones included, cannot be taken up again: the page
        # shows it is over, with its completion code
        if session["finished"] is not None:
            outcome = c.execute(
                "select flagged, aborted from participants where pid=?",
                (session["pid"],),
            ).fetchone()
            answered = c.execute(
                "select attention_check, attention_passed, copy_attempts, tab_switches, "
                "away_ms from trials "
                "where pid=?",
                (session["pid"],),
            ).fetchall()
            code = (
                "aborted"
                if outcome["aborted"]
                else "failed_checks"
                if stop_reason(rows=answered) == "failed_checks"
                else "suspicious"
                if outcome["flagged"]
                else "completed"
            )
            return jsonify(found=True, finished=True, code=code)
        return session_reply(
            c=c,
            pid=session["pid"],
            grp=session["grp"],
            is_test=session["is_test"],
            plan=json.loads(session["plan"]),
        )


@app.post("/api/start")
def start():
    j = request.json
    intake = j.get("intake") if isinstance(j, dict) else None
    if not isinstance(intake, dict):
        return jsonify(
            error="intake must include the consent and demographic answers"
        ), 400
    if (
        intake.get("consent_publication") is not True
        or intake.get("consent_sharing") is not True
    ):
        return jsonify(error="both consent statements must be accepted"), 400
    if intake.get("age_group") not in AGE_GROUPS:
        return jsonify(error="age_group must be a valid age range"), 400
    if intake.get("gender") not in GENDERS:
        return jsonify(error="gender is required"), 400
    if not isinstance(intake.get("country"), str) or not intake["country"].strip():
        return jsonify(error="country of residence is required"), 400
    if intake.get("edu") not in EDUCATION_LEVELS:
        return jsonify(error="education level is required"), 400
    if intake.get("ai") not in {
        "Never",
        "Less than monthly",
        "Monthly",
        "Weekly",
        "Daily",
    }:
        return jsonify(error="AI chatbot usage frequency is required"), 400
    if intake.get("ai_attitude") not in AI_ATTITUDES:
        return jsonify(error="general attitude towards AI chatbots is required"), 400
    if intake.get("ai_trust") not in AI_TRUST_LEVELS:
        return jsonify(error="general trust in AI chatbot answers is required"), 400
    test_group = j.get("test_group")
    # A participant who reloaded during the onboarding continues the session they have,
    # rather than starting a second one; one who finished cannot start again
    if test_group is None:
        with db() as c:
            session = latest_session(c=c, prolific_id=j.get("prolific_id"))
            if session is not None and session["finished"] is not None:
                return jsonify(error="you have already completed this study"), 409
            if session is not None:
                return session_reply(
                    c=c,
                    pid=session["pid"],
                    grp=session["grp"],
                    is_test=session["is_test"],
                    plan=json.loads(session["plan"]),
                )
    is_test = 0
    if test_group is not None:
        try:
            is_loopback = ipaddress.ip_address(request.remote_addr or "").is_loopback
        except ValueError:
            is_loopback = False
        if os.environ.get("ALLOW_TEST_GROUP_OVERRIDE") != "1" or not is_loopback:
            return jsonify(
                error="Group preview is disabled; enable it only on a local test server"
            ), 403
        if str(test_group) not in {"1", "2", "3", "4"}:
            return jsonify(error="test_group must be 1, 2, 3, or 4"), 400
        grp = int(test_group)
        is_test = 1
    with db() as c:
        c.execute("begin immediate")
        if not is_test:
            counts = {g: 0 for g in (1, 2, 3, 4)}
            for r in c.execute(
                f"select grp, count(*) n from participants where {BALANCED_SESSIONS} "
                "group by grp"
            ):
                counts[r["grp"]] = r["n"]
            low = min(counts.values())
            grp = random.choice(
                [g for g in counts if counts[g] == low]
            )  # balanced random assignment
        question_order = {
            item_id: order for order, item_id in enumerate(ITEMS, start=1)
        }
        attention_ids = [
            item_id for item_id, item in ITEMS.items() if item.get("attention_check")
        ]
        ids = [item_id for item_id in ITEMS if item_id not in attention_ids]
        random.shuffle(ids)
        # Every participant starts with NUM_ALIGNED_FIRST questions whose claim is
        # correct and shown as certain, the rest following in their shuffled order
        first = [
            item_id
            for item_id in ids
            if ITEMS[item_id].get("aligned")
            and ITEMS[item_id]["target"]["correct"]
            and "target_segment" in ITEMS[item_id]
            and ITEMS[item_id]["segments"][ITEMS[item_id]["target_segment"]]["c"]
            >= FIRST_MIN_CONFIDENCE
        ][:NUM_ALIGNED_FIRST]
        ids = first + [item_id for item_id in ids if item_id not in first]
        # The attention checks, in random order, at distinct random positions, none of
        # them in the first or last ATTENTION_MARGIN of the questions
        total_questions = len(ITEMS)
        margin = math.ceil(ATTENTION_MARGIN * total_questions)
        random.shuffle(attention_ids)
        attention_positions = sorted(
            random.sample(range(margin, total_questions - margin), len(attention_ids))
        )
        # Inserted in increasing order, each check lands at exactly its position
        for item_id, position in zip(attention_ids, attention_positions):
            ids.insert(position, item_id)
        pairs = list(itertools.combinations(STYLES, 2))
        group2_styles = (
            balanced_group2_styles(c, len(ids), include_existing=not is_test)
            if grp == 2
            else []
        )
        random.shuffle(group2_styles)
        plan = []
        for k, iid in enumerate(ids):
            p = {
                "item_id": iid,
                "style": None,
                "pair": None,
                "question_order": question_order[iid],
                "shown_order": k + 1,
            }
            if ITEMS[iid].get("random_target_claim") or ITEMS[iid].get(
                "synthetic_correctness"
            ):
                p["target_claim_index"] = random.randrange(len(ITEMS[iid]["segments"]))
            if grp == 2:
                p["style"] = group2_styles[k]
            if grp >= 3:
                # Never an attention check, which would show before its turn
                others = [
                    candidate
                    for candidate in ids
                    if candidate != iid and candidate not in attention_ids
                ]
                examples = [
                    candidate
                    for candidate in others
                    if ITEMS[candidate].get("field") == ITEMS[iid].get("field")
                ] or others
                p["preview_item_id"] = random.choice(examples or [iid])
                p["pair"] = random.sample(pairs[k % 6], 2)
            plan.append(p)
        pid = uuid.uuid4().hex[:12]
        c.execute(
            """insert into participants
          (pid, prolific_id, grp, plan, intake, started, finished, reward, is_test,
           question_bank, synthetic_correctness)
          values(?,?,?,?,?,?,?,?,?,?,?)""",
            (
                pid,
                j.get("prolific_id"),
                grp,
                json.dumps(plan),
                json.dumps(j.get("intake")),
                time.time(),
                None,
                None,
                is_test,
                QUESTION_BANK_NAME,
                int(any(item.get("synthetic_correctness") for item in ITEMS.values())),
            ),
        )
    return session_reply(c=None, pid=pid, grp=grp, is_test=is_test, plan=plan)


@app.post("/api/trial")
def trial():
    j = request.json
    confidence = j.get("confidence")
    if (
        isinstance(confidence, bool)
        or not isinstance(confidence, int)
        or not 0 <= confidence <= 100
    ):
        return jsonify(error="confidence must be an integer from 0 to 100"), 400
    with db() as c:
        p = c.execute(
            "select plan, finished from participants where pid=?", (j["pid"],)
        ).fetchone()
        if not p:
            return jsonify(error="unknown pid"), 404
        if p["finished"] is not None:
            return jsonify(error="the study has ended for this session"), 409
        plan = json.loads(p["plan"])
        answered = c.execute(
            "select attention_check, attention_passed, copy_attempts, tab_switches, "
            "away_ms from trials "
            "where pid=?",
            (j["pid"],),
        ).fetchall()
        if stop_reason(rows=answered) is not None:
            return jsonify(error="the study has ended for this session"), 409
        step = plan[j["idx"]]
        participant = c.execute(
            "select grp from participants where pid=?", (j["pid"],)
        ).fetchone()
        grp = participant["grp"]
        chosen = j.get("chosen")
        if grp >= 3:
            if chosen not in step["pair"]:
                return jsonify(
                    error="chosen style must be one of the presented styles"
                ), 400
            # A trial carries no default style; one sent anyway is checked and kept
            default_style = j.get("default_style")
            if default_style is not None and default_style not in step["pair"]:
                return jsonify(
                    error="default_style must be one of the presented styles"
                ), 400
            style = chosen
        else:
            style = step["style"] or "plain"
            chosen = None
            default_style = None
        item = ITEMS[step["item_id"]]
        correct = int(bool(j["answer"]) == item["target"]["correct"])
        attention_check = int(bool(item.get("attention_check")))
        # An attention check is passed by judging its claim right
        attention_passed = correct if attention_check else None
        c.execute(
            """insert or replace into trials
          (pid, idx, item_id, field, n_words, style, pair, chosen, answer, correct, knew,
           confidence, default_style, hovers, t_pick, t_answer,
           question_order, shown_order, attention_check, attention_passed, copy_attempts,
           tab_switches, away_ms)
          values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                j["pid"],
                j["idx"],
                step["item_id"],
                item.get("field"),
                sum(len(s["t"].split()) for s in item["segments"]),
                style,
                json.dumps(step["pair"]),
                chosen,
                int(j["answer"]),
                correct,
                int(j["knew"]),
                confidence,
                default_style,
                json.dumps(j.get("hovers", [])),
                j.get("t_pick"),
                j.get("t_answer"),
                step["question_order"],
                step["shown_order"],
                attention_check,
                attention_passed,
                int(j.get("copy_attempts") or 0),
                int(j.get("tab_switches") or 0),
                int(j.get("away_ms") or 0),
            ),
        )
        answered = c.execute(
            "select attention_check, attention_passed, copy_attempts, tab_switches, "
            "away_ms from trials "
            "where pid=?",
            (j["pid"],),
        ).fetchall()
    return jsonify(
        ok=True,
        correct=bool(correct),
        amount_points=question_points(confidence=confidence, correct=correct),
        # Too many attention checks failed, copy attempts or time away: the page goes to
        # the end
        stop=stop_reason(rows=answered) is not None,
    )


@app.post("/api/preference")
def preference():
    j = request.json
    preferred_different = j.get("preferred_different")
    preferred_style = j.get("preferred_style")
    if not isinstance(preferred_different, bool):
        return jsonify(error="preferred_different must be true or false"), 400
    if preferred_style not in STYLES:
        return jsonify(error="preferred_style must be a valid rendering style"), 400
    with db() as c:
        row = c.execute(
            """select p.grp, t.style from participants p join trials t using(pid)
                           where p.pid=? and t.idx=?""",
            (j.get("pid"), j.get("idx")),
        ).fetchone()
        if not row:
            return jsonify(error="unknown trial"), 404
        if row["grp"] != 2:
            return jsonify(error="style preference is only collected for group 2"), 400
        if preferred_different and preferred_style == row["style"]:
            return jsonify(error="choose a style different from the one shown"), 400
        if not preferred_different and preferred_style != row["style"]:
            return jsonify(error="preferred_style must match the style shown"), 400
        c.execute(
            """update trials set preferred_different=?, preferred_style=?
                     where pid=? and idx=?""",
            (int(preferred_different), preferred_style, j["pid"], j["idx"]),
        )
    return jsonify(ok=True)


def winnings_points(rows):
    """The winnings of a participant's answers so far, as the page shows them.

    Parameters
    ----------
    rows: list[sqlite3.Row]
        The participant's trials in the order answered, each with "correct" and
        "confidence".

    Returns
    -------
    float
        The winnings in points, answer by answer, never dropping below 0: a wrong answer
        loses at most what was won so far.
    """
    points = 0.0
    for r in rows:
        points = max(
            0.0,
            points
            + question_points(confidence=r["confidence"], correct=bool(r["correct"])),
        )
    return points


@app.post("/api/abort")
def abort():
    """End a session whose participant pressed "Abort study" before the first question:
    it is finished and aborted, so it cannot be taken up again and group balancing
    leaves it out."""
    j = request.json if isinstance(request.json, dict) else {}
    with db() as c:
        c.execute(
            "update participants set finished=?, aborted=1 "
            "where pid=? and finished is null",
            (time.time(), j.get("pid")),
        )
    return jsonify(ok=True)


@app.post("/api/finish")
def finish():
    pid = request.json["pid"]
    with db() as c:
        finished = c.execute(
            "select finished from participants where pid=?", (pid,)
        ).fetchone()
        # Finished once: the end page of a reload is the already-finished one
        if finished is None or finished["finished"] is not None:
            return jsonify(error="the study has ended for this session"), 409
        rows = c.execute(
            "select correct, confidence, attention_check, attention_passed, "
            "copy_attempts, tab_switches, away_ms from trials where pid=? order by idx",
            (pid,),
        ).fetchall()
        points = winnings_points(rows=rows)
        # A point is a thousandth of a pound, and the bonus is paid in whole pence, which
        # the final_reward_cents column holds
        reward_cents = round(points / 10)
        reward = reward_cents / 100
        attention_checks = sum(r["attention_check"] for r in rows)
        attention_checks_passed = sum(bool(r["attention_passed"]) for r in rows)
        stopped = stop_reason(rows=rows)
        # Confidence 100 on nearly every answer, attention checks included
        certain_share = sum(r["confidence"] == 100 for r in rows) / max(len(rows), 1)
        code = (
            "failed_checks"
            if stopped == "failed_checks"
            else "suspicious"
            if stopped in ("copying", "away") or certain_share > MAX_CERTAIN_SHARE
            else "completed"
        )
        flagged = code != "completed"
        c.execute(
            "update participants set finished=?, reward=?, final_reward_cents=?, "
            "attention_checks=?, attention_checks_passed=?, flagged=? where pid=?",
            (
                time.time(),
                reward,
                reward_cents,
                attention_checks,
                attention_checks_passed,
                int(flagged),
                pid,
            ),
        )
    return jsonify(
        reward=reward,
        final_reward_cents=reward_cents,
        points=points,
        n=len(rows),
        stopped=stopped,
        code=code,
    )


# Free-text comments a participant leaves on the final page, once the study is finished,
# and whether they ticked that they looked up answers or used an AI tool ("looked_up",
# empty when never sent); a later submission replaces an earlier one
MAX_COMMENT_CHARACTERS = 5000


@app.post("/api/comment")
def comment():
    j = request.json if isinstance(request.json, dict) else {}
    text = j.get("comments")
    if not isinstance(text, str):
        return jsonify(error="comments must be text"), 400
    looked_up = j.get("looked_up", False)
    if not isinstance(looked_up, bool):
        return jsonify(error="looked_up must be true or false"), 400
    text = text.strip()[:MAX_COMMENT_CHARACTERS]
    with db() as c:
        updated = c.execute(
            "update participants set comments=?, looked_up=? "
            "where pid=? and finished is not null",
            (text, int(looked_up), j.get("pid")),
        ).rowcount
    if not updated:
        return jsonify(
            error="comments can only be left once the study is finished"
        ), 400
    return jsonify(ok=True)


@app.get("/admin/export.csv")
def export():
    if request.args.get("key") != ADMIN_KEY:
        return "forbidden", 403
    with db() as c:
        rows = c.execute("""select p.prolific_id, p.grp, p.question_bank, p.synthetic_correctness,
                            p.intake, p.reward,
                            p.final_reward_cents, p.attention_checks,
                            p.attention_checks_passed, p.flagged, p.aborted, p.comments,
                            p.looked_up,
                            t.* from trials t
                            join participants p using(pid) where p.is_test=0
                            order by t.pid, t.question_order""").fetchall()
    out = io.StringIO()
    if rows:
        w = csv.writer(out)
        w.writerow(rows[0].keys())
        w.writerows([tuple(r) for r in rows])
    return Response(out.getvalue(), mimetype="text/csv")


@app.get("/admin/view")
def view():
    if request.args.get("key") != ADMIN_KEY:
        return "forbidden", 403
    from html import escape

    with db() as c:
        rows = c.execute("""select p.grp, p.question_bank, p.synthetic_correctness, p.reward,
                            p.final_reward_cents, t.* from trials t
                            join participants p using(pid) order by t.pid, t.question_order""").fetchall()
    if not rows:
        return "no data yet"
    head = "".join(f"<th>{escape(k)}</th>" for k in rows[0].keys())
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(str(v))}</td>" for v in r) + "</tr>"
        for r in rows
    )
    return (
        f"<style>table{{border-collapse:collapse;font:13px sans-serif}}"
        f"td,th{{border:1px solid #ccc;padding:2px 6px}}</style><table><tr>{head}</tr>{body}</table>"
    )


if __name__ == "__main__":
    app.run(debug=True)
