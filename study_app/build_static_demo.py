"""
Build a static demo of the study, which any web host serves without a Python server.

The demo is the study page of static/ as it is, with demo_api.js answering its /api/
requests in the browser instead of app.py, from the question bank written into
demo_items.js. It opens in debug mode and records nothing: it is for clicking through the
study, not for running it. The page's files go to --output, by default demo/, which can
be uploaded as it is; index.html is the page.

Run it with

    python build_static_demo.py

and open demo/index.html through a web server, for example python -m http.server in
demo/, since a page opened from a file:// address cannot load all its scripts.
"""

# STD
import argparse
import json
import os
import shutil

BASE = os.path.dirname(os.path.abspath(__file__))
# Files of static/ the page loads
STATIC_FILES = (
    "index.html",
    "style.css",
    "config.js",
    "completion_codes.js",
    "countries.js",
    "study.js",
)


def build_demo(question_bank: str, output: str) -> None:
    """Write the static demo: the page, its scripts, the questions and the stand-in API.

    Parameters
    ----------
    question_bank: str
        Folder of question JSON files, as app.py reads them; the questions are taken in
        the order of their file names, as app.py takes them.
    output: str
        Folder the demo is written to. It is created if missing, and files of earlier
        builds are overwritten.

    Returns
    -------
    None
    """
    items = {}
    for filename in sorted(os.listdir(question_bank)):
        if filename.endswith(".json"):
            with open(os.path.join(question_bank, filename), encoding="utf-8") as file:
                item = json.load(file)
            items[item["id"]] = item

    os.makedirs(output, exist_ok=True)
    for filename in STATIC_FILES:
        shutil.copyfile(
            os.path.join(BASE, "static", filename), os.path.join(output, filename)
        )
    shutil.copyfile(
        os.path.join(BASE, "demo_api.js"), os.path.join(output, "demo_api.js")
    )
    with open(os.path.join(output, "demo_items.js"), "w", encoding="utf-8") as file:
        file.write(f"window.DEMO_ITEMS={json.dumps(items, ensure_ascii=False)};\n")

    # The questions and the stand-in API load before the study's own script
    index_path = os.path.join(output, "index.html")
    with open(index_path, encoding="utf-8") as file:
        page = file.read()
    study_script = '<script src="study.js"></script>'
    if study_script not in page:
        raise ValueError(f"static/index.html has no {study_script}")
    page = page.replace(
        study_script,
        '<script src="demo_items.js"></script>\n'
        '<script src="demo_api.js"></script>\n' + study_script,
    )
    with open(index_path, "w", encoding="utf-8") as file:
        file.write(page)

    print(f"Wrote the demo with {len(items)} question(s) to '{output}'.")


def parse_args() -> argparse.Namespace:
    """Parse the command line arguments.

    Returns
    -------
    argparse.Namespace
        The parsed arguments.
    """
    parser = argparse.ArgumentParser(description="Build a static demo of the study.")
    parser.add_argument(
        "--question-bank", type=str, default=os.path.join(BASE, "study_questions")
    )
    parser.add_argument("--output", type=str, default=os.path.join(BASE, "demo"))

    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    build_demo(question_bank=args.question_bank, output=args.output)
