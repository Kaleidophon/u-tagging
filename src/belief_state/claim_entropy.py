"""
Clustering claims with Jev, one claim at a time (cluster_incrementally()): the claims of
each list are placed, in order, in a group of claims they match or in a group of their
own, Jev choosing through TypeSafe's decision API. ablate_belief_states.py matches the
claims of belief states this way, with JEV_SEMANTIC_CLUSTER_*.

The clustering is inherently sequential per list, so it is batched the other way round:
at step i, every list that still has an i-th claim contributes one request, and those go
out as a single batch.
"""

# STD

# EXT
from tqdm import tqdm
from typesafe_sdk import Choice

# PROJECT
from ..client import JevClient


def cluster_incrementally(
    claim_lists: list[list[str]],
    queries: list[str],
    instructions: str,
    criteria: dict[str, str],
    jev_client: JevClient,
    model_identifier: str,
    desc: str,
    initial_clusters: list[list[list[str]]] | None = None,
    leave: bool = True,
) -> list[list[list[str]]]:
    """Sort each list of claims into groups, one claim at a time, with Jev.

    A list's claims are placed among its initial groups, if it has any; otherwise its
    first claim opens its first group. Every claim placed among groups is put to Jev
    as one choice question: its state holds the query and the claim, and its criteria
    are one per group built so far, holding that group's claims, and one for a new
    group. Jev always names one of them. Lists are advanced in lockstep, so the i-th
    claim of every list is placed in one batch of requests.

    Parameters
    ----------
    claim_lists: list[list[str]]
        One list of claims to group per unit of work.
    queries: list[str]
        The question each list of claims answers, aligned with claim_lists.
    instructions: str
        Instructions of the choice question.
    criteria: dict[str, str]
        The criterion of joining a group under "group", taking that group's claims as
        {claims}, and the criterion of opening a new one under "new".
    jev_client: JevClient
        Client of TypeSafe's decision API.
    model_identifier: str
        Jev model doing the clustering.
    desc: str
        Label for the progress bar.
    initial_clusters: list[list[list[str]]] | None
        Per list, the groups its claims are placed among, in order, which keep their
        claims first and their positions; new groups come after them. None starts
        every list without groups.
    leave: bool
        Whether the progress bar stays on screen once done.

    Returns
    -------
    list[list[list[str]]]
        Per input list, its groups, each holding the claims that landed in it.
    """
    clusters_per_list = [
        [list(cluster) for cluster in clusters]
        for clusters in (initial_clusters or [[] for _ in claim_lists])
    ]
    longest = max((len(claims) for claims in claim_lists), default=0)

    with tqdm(
        # The first claim of a list without groups opens one without a request
        total=sum(
            len(claims) - (1 if claims and not clusters else 0)
            for claims, clusters in zip(claim_lists, clusters_per_list)
        ),
        desc=desc,
        unit="claim",
        leave=leave,
    ) as progress:
        # To make this more efficient, we basically consider all unprocessed claims across all summaries -
        # Otherwise you would have to finish all claims in a summary one by one
        for index in range(longest):
            unfinished = []
            for position, claims in enumerate(claim_lists):
                if len(claims) <= index:
                    continue
                if clusters_per_list[position]:
                    unfinished.append(position)
                else:
                    clusters_per_list[position].append([claims[index]])
            if not unfinished:
                continue
            # One criterion per group so far, named by its position, and one for a
            # group of its own
            results = jev_client.decide_batch(
                states=[
                    {
                        "query": queries[position],
                        "claim": claim_lists[position][index],
                    }
                    for position in unfinished
                ],
                questions=[
                    {
                        "group": Choice(
                            instructions=instructions,
                            criteria={
                                **{
                                    f"group_{number}": criteria["group"].format(
                                        claims=" | ".join(cluster)
                                    )
                                    for number, cluster in enumerate(
                                        clusters_per_list[position]
                                    )
                                },
                                "new": criteria["new"],
                            },
                        )
                    }
                    for position in unfinished
                ],
                model_identifier=model_identifier,
            )

            for position, result in zip(unfinished, results):
                choice = result.response.choices["group"].choice
                current_to_cluster = claim_lists[position][index]
                # Create new cluster
                if choice == "new":
                    clusters_per_list[position].append([current_to_cluster])
                # Add to existing cluster
                else:
                    clusters_per_list[position][
                        int(choice.removeprefix("group_"))
                    ].append(current_to_cluster)
            progress.update(len(unfinished))

    return clusters_per_list
