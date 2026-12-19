# U-tagging

Code, results and study data of [U-tagging: Estimating & Communicating Claim-Level
Uncertainty in Language Models via Markup](https://arxiv.org/abs/2612.20219).

U-tagging is a framework in which claim-based reliability information is marked in a language model's response as `<certain>` or `<uncertain>`, deciding from a *belief state*: a summary of what the model says across stochastic samples of its answer. This repository runs the tagging experiments, their ablations and the amortized taggers, and builds and analyzes the human study.

The only models which are trained are the amortization models, and can be found on the [Hugging Face Hub](https://huggingface.co/collections/kaleidophon/u-tagging-models).

An interactive version of the human user study can be found [here](https://dennisulmer.eu/demos/u-tagging-study/).

## Setup

1. Install [uv](https://docs.astral.sh/uv/), then the environment:

   ```bash
   uv sync                  # everything but vLLM
   uv sync --extra vllm     # with vLLM, for the local models on a Linux GPU machine
   ```

2. Fill in `secret.py` with the keys of the providers you use. Only the keys a run
   needs are read: `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` and `GEMINI_API_KEY` for the
   models, `TYPESAFE_API_KEY` for the Jev judge, `HF_TOKEN` for gated models and
   pushing the amortized students, the `WANDB_*` names for logging their training, and
   `EMISSIONS_COUNTRY_ISO_CODE` for the emissions of local runs. 

## Re-creating the experiments

`reproduce.sh` runs the experiments stage by stage:

```bash
./reproduce.sh                 # list the stages
./reproduce.sh present         # tables and figures from the results in this repository
./reproduce.sh main context    # several stages, in that order
./reproduce.sh all             # everything
```

| Stage | What it runs |
|---|---|
| `main` | u-tagging, u_choice and the baselines (direct, self-reflection, sample n-gram) for Claude Haiku 5.5, GPT-5.4-mini, Qwen3.5-9B and Ministral-3-8B on SimpleQA, AmbigQA, LongFact and ELI5 |
| `context` | the tagging context ablation: tagging from the samples or the unique claims instead of the summary |
| `amortization` | the amortized Qwen3.5-9B students, one per dataset and one trained on all four |
| `ablations` | the belief-state ablations and the judge pipeline ablations |
| `latency` | the single-request latency of every step |
| `study` | the study's data and the analysis of its responses |
| `present` | the paper's tables and figures |

### Tables and figures of the paper

Each row names the stages whose results the table or figure needs, and the stage that
writes it last. `present` prints the tables as LaTeX, each headed by a comment naming
it, and writes each to `results/main_results/tables/`.

| In the paper | Stages | Written to |
|---|---|---|
| Table 1: main results | `main`, `amortization` → `present` | `results/main_results/tables/main.tex` |
| Table 2: amortization hyperparameters | `amortization` | the settings in `src/defaults/u_tagging.py` |
| Table 3: tagging context ablation | `main`, `context` → `present` | `results/main_results/tables/context_ablation.tex` |
| Table 4: agreement with Jev's support decisions | `ablations`, the annotation (`scripts/annotate_jev_support.py`), `ablations` again | `results/ablations/judge/human_validation/agreement.tex` |
| Table 5: amortization per dataset and jointly | `main`, `amortization` → `present` | `results/main_results/tables/amortization.tex` |
| Table 6: main results on every item | `main`, `amortization` → `present` | `results/main_results/tables/main_every_item.tex` |
| Table 7: attention checks | `study` | the checks in `study_app/study_rules.py` |
| Figures 3 and 9: cost against appropriateness and F1 | `main`, `amortization`, `latency` → `present` | `results/main_results/figures/cost_vs_{appropriateness,f1}.pdf` |
| Figure 8: tag usage | `main`, `amortization` → `present` | `results/main_results/figures/tag_usage.pdf` |
| Figure 6: belief-state summaries | `main` → `ablations` | `results/ablations/belief_states/belief_{new_claims,summary_coverage}.pdf` |
| Figure 7: judge pipeline | `main` → `ablations` | `results/ablations/judge/judge_{claim_coverage,support_mse}.pdf` |
| Figure 4: study results by group | `study` | `results/study/responses/figures/{accuracy,confidence,points,bonus}_per_participant.pdf` |
| Figure 5: rendering style preferences | `study` | `style_preferences.pdf`, `style_choices_per_group.pdf` |
| Figure 11: demographics | `study` | `demographics.pdf` |
| Figure 12: results by gender | `study` | `demographics_gender.pdf` |
| Figure 13: results by claim type | `study` | `claim_types_{accuracy,confidence,points}.pdf` |
| Figure 14: prior knowledge | `study` | `prior_knowledge_{share,accuracy,confidence,points}.pdf` |
| Figure 15: style choices by subject area | `study` | `style_choices_per_area.pdf` |
| Figure 16: results by rendering style | `study` | `styles_{accuracy,confidence,points}.pdf` |
| Figure 17: reliability diagrams | `study` | `reliability.pdf` |
| Figure 18: interactivity in G4 | `study` | `hover_shares.pdf`, `hover_points.pdf`, `hover_difficulty_points.pdf` |

The study figures are all in `results/study/responses/figures/`. Figures 1 and 2
(the method's overview) and Figure 10 (screenshots of the study app) are not generated
by code.

Every step caches its outputs under `results/`, so with the results shipped here a
stage calls no model. Run from scratch, the stages send paid API requests
(through the providers' Batch APIs) and need a GPU with vLLM for the local models.
The trained students are on the Hugging Face Hub:
[kaleidophon/u-tagging-models](https://huggingface.co/collections/kaleidophon/u-tagging-models).

## Layout

| Path | Contents |
|---|---|
| `scripts/` | the experiments (`run_tagging_experiments.py`), their ablations, latency estimates, the results tables and figures (`present_tagging_results.py`), the study's data and analysis, and the interface for validating the Jev judge's support decisions (`annotate_jev_support.py`) |
| `src/` | the clients, sampling, belief states, Claimify, the prompts, the tags and their evaluation, and the defaults of every script (`src/defaults/`) |
| `configs/` | the study's mixture config |
| `study_app/` | the study app (Flask) and its question bank |

## Results

`results/` holds everything the experiments produced:

```
results/
├── items/<dataset>/<model>/<split>/    everything generated per item, for the test, train and validation splits
│   ├── samples.jsonl                   stochastic samples of the target model
│   ├── judge_samples.jsonl             the judge's samples, which the silver tags are measured against (test only)
│   ├── belief_states.jsonl             unique claims and belief state summaries
│   ├── candidate_claims.jsonl          claims of the candidate response
│   ├── silver_tags.jsonl               silver tags of the candidate response (test only)
│   ├── baselines/                      direct and self-reflection responses
│   ├── tagged/                         tagged responses of every u-tagging approach
│   └── scored/                         item-level results of every approach
├── main_results/
│   ├── tables/                         the LaTeX tables: main, main_every_item, amortization, context_ablation
│   ├── figures/                        cost_vs_f1, cost_vs_appropriateness, tag_usage
│   ├── examples/<dataset>_<model>.md   tagged example responses of every approach
│   ├── bootstrap_cache/<dataset>/      the bootstrap scores behind each table
│   └── rewritten_items.jsonl           items left out because an approach rewrote their candidate response
├── ablations/
│   ├── belief_states/                  the belief-state ablations
│   └── judge/                          the judge pipeline ablations, and in human_validation/ the
│                                       human validation of the Jev judge's support decisions
├── latency/                            the latency measurements and fits
└── study/
    ├── questions/                      the study's items, belief states and questions
    ├── cache/                          the cached draws and judge verdicts they were built from
    └── responses/                      the study's responses, and their figures in figures/
```

A run with a temperature or number of samples other than the defaults (1 and 20) gets
its own split directory, `<split>_temperature_<t>_num_samples_<n>`, and its tables,
figures and examples carry the same suffix.

The study's responses were anonymized: participants are numbered `P001`, `P002`, …
in place of their Prolific IDs; all participants consented to the publication and
sharing of their answers.

## Citation

```bibtex
@misc{ulmer2026utaggingestimatingcommunicating,
      title={U-tagging: Estimating & Communicating Claim-Level Uncertainty in Language Models via Markup},
      author={Dennis Ulmer and Rochelle Choenni and Ivan Titov},
      year={2026},
      eprint={2612.20219},
      archivePrefix={arXiv},
      primaryClass={cs.AI},
      url={https://arxiv.org/abs/2612.20219},
}
```
