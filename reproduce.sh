#!/usr/bin/env bash
# Re-create the u-tagging experiments, stage by stage.
#
#   ./reproduce.sh <stage> [<stage> ...]     run the stages given, in that order
#   ./reproduce.sh all                       run every stage, in the order below
#   ./reproduce.sh                           list the stages
#
# Stages, in the order they depend on each other:
#   main           u-tagging, u_choice and the baselines (direct, self-reflection,
#                  sample n-gram) for every target model, on the test splits
#   context        the tagging context ablation: u-tagging and u_choice deciding from the
#                  samples and from the unique claims instead of the summary
#   amortization   the amortized students (Qwen3.5-9B): one per dataset and one trained
#                  on all datasets at once, for every target model
#   ablations      the belief-state ablations (claim coverage, summary coverage) and the
#                  judge pipeline ablations, with the Jev support annotation export
#   latency        the single-request latency of every step
#   study          the u-tagging study's data, and the analysis of the study's
#                  (anonymized) responses
#   present        the tables and figures of the paper
#
# Every step caches what it generates under results/. With the results this
# repository ships, a stage finds its outputs cached and calls no model; a stage run
# from scratch (an empty results/) sends paid API requests and, for the local
# models, needs a GPU with vLLM (uv sync --extra vllm). The API stages go through the
# providers' Batch APIs.
#
# API keys: secret.py (see README.md).

set -euo pipefail
cd "$(dirname "$0")"

RUN="uv run python -m"
# Target models, as "<provider> <model identifier>"; each tags its own responses
API_MODELS=("anthropic claude-haiku-5-5" "openai gpt-5.4-mini")
LOCAL_MODELS=("huggingface Qwen/Qwen3.5-9B" "huggingface mistralai/Ministral-3-8B-Reasoning-2512")
DATASETS=(simpleqa ambig_qa longfact eli5)
AMORTIZED_STUDENT="Qwen/Qwen3.5-9B"
# Items per test split, and samples per item
NUM_ITEMS=250
NUM_SAMPLES=20

# The flags of a target model tagging its own responses; local models run on vLLM
model_flags() {
    local provider=$1 model=$2
    local flags="--target-provider $provider --target-model-identifier $model"
    flags+=" --tagging-provider $provider --tagging-model-identifier $model"
    flags+=" --num-items $NUM_ITEMS --num-samples $NUM_SAMPLES --use-batch-api"
    [[ $provider == huggingface ]] && flags+=" --local-backend vllm"
    echo "$flags"
}

stage_main() {
    for entry in "${API_MODELS[@]}" "${LOCAL_MODELS[@]}"; do
        # shellcheck disable=SC2046
        $RUN scripts.run_tagging_experiments $(model_flags $entry)
    done
}

stage_context() {
    for entry in "${API_MODELS[@]}" "${LOCAL_MODELS[@]}"; do
        for context in samples claims; do
            # shellcheck disable=SC2046
            $RUN scripts.run_tagging_experiments $(model_flags $entry) \
                --methods u_tagging u_choice --tagging-context "$context"
        done
    done
}

stage_amortization() {
    for entry in "${API_MODELS[@]}" "${LOCAL_MODELS[@]}"; do
        # One student per dataset, trained on its train split
        for dataset in "${DATASETS[@]}"; do
            # shellcheck disable=SC2046
            $RUN scripts.run_tagging_experiments $(model_flags $entry) \
                --methods amortized --amortized-model-identifier "$AMORTIZED_STUDENT" \
                --train-datasets "$dataset" --test-datasets "$dataset" \
                --num-train-items 500 --num-validation-items 50 \
                --sft-balance-tags --sft-num-steps 400
        done
        # One student trained on the train splits of all datasets at once
        # shellcheck disable=SC2046
        $RUN scripts.run_tagging_experiments $(model_flags $entry) \
            --methods amortized --amortized-model-identifier "$AMORTIZED_STUDENT" \
            --train-datasets "${DATASETS[@]}" --test-datasets "${DATASETS[@]}" \
            --num-train-items 125 --num-validation-items 13 \
            --sft-balance-tags --sft-num-steps 200
    done
}

stage_ablations() {
    $RUN scripts.ablate_belief_states --match-claims --measure-summaries --use-batch-api
    $RUN scripts.ablate_judge_pipeline
}

stage_latency() {
    $RUN scripts.estimate_tagging_latencies --api-only
    $RUN scripts.estimate_tagging_latencies --record-api-steps
    $RUN scripts.estimate_tagging_latencies --local-backend vllm
}

stage_study() {
    $RUN scripts.create_u_tagging_study_data \
        --config configs/u_tagging_study_mixture.yaml \
        --providers openai --model-identifiers gpt-5.4-mini-2026-03-17 \
        --summary-style tagging_impersonal --use-batch-api
    $RUN scripts.analyze_u_tagging_study
}

stage_present() {
    $RUN scripts.present_tagging_results
}

STAGES=(main context amortization ablations latency study present)

if [[ $# -eq 0 ]]; then
    sed -n '2,/^$/p' "$0" | sed 's/^# \{0,1\}//'
    exit 0
fi
[[ $1 == all ]] && set -- "${STAGES[@]}"
for stage in "$@"; do
    if ! declare -F "stage_$stage" >/dev/null; then
        echo "Unknown stage: $stage (one of: ${STAGES[*]}, all)" >&2
        exit 1
    fi
    echo "=== $stage"
    "stage_$stage"
done
