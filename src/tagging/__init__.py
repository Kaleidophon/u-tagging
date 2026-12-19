"""
Tagging responses with <certain>/<uncertain> and evaluating the tags, the u-tagging
experiments' part of src/.

tags                  Reading and writing the tags of a response.
constrained_decoding  The grammar that keeps a local model's tagged response to its text.
silver                The silver tags every approach's tags are evaluated against.
evaluation            The metrics of the tags: usage, faithfulness and appropriateness.
results               How the experiments name their results files, datasets, models and
                      approaches, and the font sizes of their figures.

Nothing is imported here, so that src/client.py can import constrained_decoding without
importing the rest, which itself imports the clients.
"""
