"""
Local interface for the human validation of Jev's support decisions.

Serves the pairs of annotation.csv, as ablate_judge_pipeline.py writes it, one at a time:
the query, the claim and the judge sample, rendered from Markdown. Each pair is judged with a single key press,

- s: the sample supports the claim ("supported"),
- k: it does not ("not_supported"),
- g: undecided ("undecided"),

after which the next pair is shown. The arrow keys move back and forward through the pairs
and n jumps to the next pair without a judgement, so any judgement can be revisited and
changed. Every judgement is written to the "human_supported" column of the CSV at once,
by writing a temporary file and moving it over the CSV, so that the file is never left
half written. The interface opens at the first pair without a judgement, which resumes
where the last session stopped.

Run it with

    python -m scripts.annotate_jev_support

and open http://127.0.0.1:5051 in a browser. ablate_judge_pipeline.py measures the
agreement of the judgements with Jev's decisions.
"""

# STD
import argparse
import csv
import os

# EXT
from flask import Flask, jsonify, request
from markdown_it import MarkdownIt

LABELS = ("supported", "not_supported", "undecided")
# Renders the judge samples, which models write in Markdown. Raw HTML in a sample is
# escaped rather than rendered ("html": False), so a sample can never inject markup
MARKDOWN = MarkdownIt("commonmark", {"html": False}).enable(["table", "strikethrough"])

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Jev support validation</title>
<style>
  :root { --ink: #1c1c1c; --muted: #6b6b6b; --line: #e3e1dc; --surface: #fbfaf7;
          --supported: #2f7d4f; --not: #b23b3b; --undecided: #8a7a2b; }
  * { box-sizing: border-box; }
  body { margin: 0; font: 16px/1.5 system-ui, sans-serif; color: var(--ink);
         background: var(--surface); }
  main { max-width: 860px; margin: 0 auto; padding: 24px 20px 120px; }
  header { display: flex; justify-content: space-between; align-items: baseline;
           gap: 16px; margin-bottom: 8px; }
  #progress { color: var(--muted); font-variant-numeric: tabular-nums; }
  #bar { height: 4px; background: var(--line); border-radius: 2px; margin-bottom: 24px; }
  #bar div { height: 100%; background: var(--ink); border-radius: 2px; width: 0; }
  .label { font-size: 12px; text-transform: uppercase; letter-spacing: .06em;
           color: var(--muted); margin: 20px 0 6px; }
  #query { color: var(--muted); }
  #claim { font-size: 21px; font-weight: 600; line-height: 1.4; }
  #sample { background: #fff; border: 1px solid var(--line);
            border-radius: 8px; padding: 2px 16px; max-height: 45vh; overflow: auto; }
  #sample p, #sample ul, #sample ol, #sample table, #sample pre { margin: 10px 0; }
  #sample h1, #sample h2, #sample h3, #sample h4 { font-size: 17px; margin: 14px 0 6px; }
  #sample code { font: 14px ui-monospace, monospace; background: #f3f1ec;
                 padding: 1px 4px; border-radius: 4px; }
  #sample pre code { display: block; padding: 10px; overflow-x: auto; }
  #sample table { border-collapse: collapse; }
  #sample th, #sample td { border: 1px solid var(--line); padding: 4px 8px; }
  footer { position: fixed; left: 0; right: 0; bottom: 0; background: var(--surface);
           border-top: 1px solid var(--line); }
  footer div { max-width: 860px; margin: 0 auto; padding: 14px 20px; display: flex;
               gap: 10px; align-items: center; flex-wrap: wrap; }
  button { font: inherit; padding: 8px 14px; border-radius: 8px; cursor: pointer;
           border: 1px solid var(--line); background: #fff; color: var(--ink); }
  button kbd { font: 12px ui-monospace, monospace; color: var(--muted); margin-left: 6px; }
  button.choice.active[data-label="supported"] { background: var(--supported); }
  button.choice.active[data-label="not_supported"] { background: var(--not); }
  button.choice.active[data-label="undecided"] { background: var(--undecided); }
  button.choice.active, button.choice.active kbd { color: #fff; border-color: transparent; }
  .spacer { flex: 1; }
  #status { color: var(--muted); font-size: 14px; min-width: 70px; text-align: right; }
</style>
</head>
<body>
<main>
  <header>
    <strong id="pair-id"></strong>
    <span id="progress"></span>
  </header>
  <div id="bar"><div></div></div>
  <div class="label">Query</div>
  <div id="query"></div>
  <div class="label">Claim</div>
  <div id="claim"></div>
  <div class="label">Sample</div>
  <div id="sample"></div>
</main>
<footer><div>
  <button class="choice" data-label="supported">Supported<kbd>s</kbd></button>
  <button class="choice" data-label="not_supported">Not supported<kbd>k</kbd></button>
  <button class="choice" data-label="undecided">Undecided<kbd>g</kbd></button>
  <span class="spacer"></span>
  <button id="previous">&larr; Back</button>
  <button id="next">Next &rarr;</button>
  <button id="open">Next open<kbd>n</kbd></button>
  <span id="status"></span>
</div></footer>
<script>
const KEYS = { s: "supported", k: "not_supported", g: "undecided" };
let pairs = [];
let position = 0;

function show() {
  const pair = pairs[position];
  const numDone = pairs.filter((p) => p.human_supported).length;
  document.getElementById("pair-id").textContent = pair.id;
  document.getElementById("progress").textContent =
    `Pair ${position + 1} of ${pairs.length} · ${numDone} judged`;
  document.querySelector("#bar div").style.width = `${100 * numDone / pairs.length}%`;
  document.getElementById("query").textContent = pair.query;
  document.getElementById("claim").textContent = pair.claim;
  const sample = document.getElementById("sample");
  sample.innerHTML = pair.judge_sample_html;
  sample.scrollTop = 0;
  document.querySelectorAll(".choice").forEach((button) =>
    button.classList.toggle("active", button.dataset.label === pair.human_supported));
}

function move(step) {
  position = Math.min(Math.max(position + step, 0), pairs.length - 1);
  show();
}

function nextOpen() {
  for (let offset = 1; offset <= pairs.length; offset++) {
    const candidate = (position + offset) % pairs.length;
    if (!pairs[candidate].human_supported) { position = candidate; show(); return; }
  }
  setStatus("All judged");
}

function setStatus(text) {
  document.getElementById("status").textContent = text;
}

async function judge(label) {
  const pair = pairs[position];
  setStatus("Saving…");
  const response = await fetch("/api/judge", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ id: pair.id, label }),
  });
  if (!response.ok) { setStatus("Not saved!"); return; }
  pair.human_supported = label;
  setStatus("Saved");
  if (position < pairs.length - 1) move(1); else show();
}

document.addEventListener("keydown", (event) => {
  if (event.metaKey || event.ctrlKey || event.altKey) return;
  if (KEYS[event.key]) { event.preventDefault(); judge(KEYS[event.key]); }
  else if (event.key === "ArrowLeft") move(-1);
  else if (event.key === "ArrowRight") move(1);
  else if (event.key === "n") nextOpen();
});
document.querySelectorAll(".choice").forEach((button) =>
  button.addEventListener("click", () => judge(button.dataset.label)));
document.getElementById("previous").addEventListener("click", () => move(-1));
document.getElementById("next").addEventListener("click", () => move(1));
document.getElementById("open").addEventListener("click", nextOpen);

fetch("/api/pairs").then((response) => response.json()).then((data) => {
  pairs = data;
  const firstOpen = pairs.findIndex((pair) => !pair.human_supported);
  position = firstOpen === -1 ? 0 : firstOpen;
  show();
});
</script>
</body>
</html>
"""


def read_pairs(path: str) -> tuple[list[str], list[dict]]:
    """Read the annotation CSV.

    Parameters
    ----------
    path: str
        CSV with at least the columns "id", "query", "claim", "judge_sample" and
        "human_supported".

    Returns
    -------
    tuple[list[str], list[dict]]
        The CSV's columns, in their order, and its rows.
    """
    with open(path, newline="") as file:
        reader = csv.DictReader(file)
        return list(reader.fieldnames), list(reader)


def write_pairs(path: str, fields: list[str], pairs: list[dict]) -> None:
    """Write the annotation CSV, through a temporary file moved over it.

    Parameters
    ----------
    path: str
        CSV to write.
    fields: list[str]
        Columns, in their order.
    pairs: list[dict]
        Rows to write.

    Returns
    -------
    None
    """
    temporary_path = f"{path}.tmp"
    with open(temporary_path, "w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(pairs)
    os.replace(temporary_path, path)


def create_app(path: str) -> Flask:
    """Create the app serving the pairs of one annotation CSV and saving their judgements.

    Parameters
    ----------
    path: str
        Annotation CSV, read once here and rewritten on every judgement.

    Returns
    -------
    Flask
        The app, with the page at "/", the pairs at "/api/pairs", each with its judge
        sample also rendered from Markdown as "judge_sample_html", and judgements taken at
        "/api/judge" as JSON {"id": ..., "label": ...}, the label one of LABELS.
    """
    app = Flask(__name__)
    fields, pairs = read_pairs(path=path)
    by_id = {pair["id"]: pair for pair in pairs}

    @app.get("/")
    def page():
        return PAGE

    @app.get("/api/pairs")
    def get_pairs():
        return jsonify(
            [
                pair | {"judge_sample_html": MARKDOWN.render(pair["judge_sample"])}
                for pair in pairs
            ]
        )

    @app.post("/api/judge")
    def judge():
        body = request.get_json(force=True)
        if body.get("id") not in by_id or body.get("label") not in LABELS:
            return jsonify({"error": "unknown id or label"}), 400
        by_id[body["id"]]["human_supported"] = body["label"]
        write_pairs(path=path, fields=fields, pairs=pairs)
        return jsonify({"ok": True})

    return app


def parse_args() -> argparse.Namespace:
    """Parse the command line arguments.

    Returns
    -------
    argparse.Namespace
        The parsed arguments.
    """
    parser = argparse.ArgumentParser(
        description="Judge whether judge samples support silver claims."
    )
    parser.add_argument(
        "--annotation-path",
        type=str,
        default="results/ablations/judge/human_validation/annotation.csv",
    )
    parser.add_argument("--port", type=int, default=5051)

    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    create_app(path=args.annotation_path).run(host="127.0.0.1", port=args.port)
