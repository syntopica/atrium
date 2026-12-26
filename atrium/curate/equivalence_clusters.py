"""Group claims that every member agrees is the same claim."""


def equivalence_clusters(equivalent: list[tuple[int, int]]) -> list[tuple[int, ...]]:
    """Return clusters in which every pair was judged equivalent.

    Not connected components. One mistaken edge in a component merges two
    unrelated clusters and the mistake is invisible afterwards, so a claim
    joins a cluster only when it was judged equivalent to every member already
    in it. The cost is a merge lost when adjudication is incomplete, which is
    recoverable, instead of a merge invented, which is not.

    Greedy over the given edge order, so the caller decides precedence by
    sorting its edges -- strongest similarity first keeps the safest pairs as
    cluster seeds.
    """
    edges = {(min(a, b), max(a, b)) for a, b in equivalent}
    clusters: list[set[int]] = []
    assigned: dict[int, set[int]] = {}
    for left, right in equivalent:
        if left == right or (left in assigned and right in assigned):
            continue
        if left not in assigned and right not in assigned:
            cluster = {left, right}
            clusters.append(cluster)
            assigned[left] = assigned[right] = cluster
            continue
        member, joining = (left, right) if left in assigned else (right, left)
        cluster = assigned[member]
        if all((min(joining, other), max(joining, other)) in edges for other in cluster):
            cluster.add(joining)
            assigned[joining] = cluster
    return [tuple(sorted(cluster)) for cluster in clusters]
