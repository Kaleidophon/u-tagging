"""
Default experiment configuration values, one submodule per project.

They are the argparse defaults of the scripts, and the settings of src/ they share.
Override any value at the CLI without changing these files. Code reads a value by its
submodule, as defaults.u_tagging.NUM_JUDGE_SAMPLES, so every call site shows which
project the value belongs to:

shared                Models and providers, the clients and their batch APIs, sampling,
                      Jev, and where results go; used by the experiments and by src/.
u_tagging             The u-tagging experiments.
u_tagging_study       The u-tagging study's data.
"""

# PROJECT
from . import shared, u_tagging, u_tagging_study

__all__ = ["shared", "u_tagging", "u_tagging_study"]
