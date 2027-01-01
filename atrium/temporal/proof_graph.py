"""Render only the grounded witnesses reachable from one requested label."""

from atrium.temporal.passage import Passage


def proof_graph(
    keys: dict[str, Passage], label: str, witnesses: dict[Passage, frozenset[Passage]]
) -> dict[str, list[str]] | None:
    """Share repeated dependencies and omit identifiers, excerpts and unused alternatives."""
    if label not in keys or keys[label] not in witnesses:
        return None
    names = {key: name for name, key in keys.items()}
    graph: dict[str, list[str]] = {}
    pending = [label]
    while pending:
        name = pending.pop()
        if name not in graph:
            graph[name] = sorted(names[source] for source in witnesses[keys[name]])
            pending.extend(graph[name])
    return graph
