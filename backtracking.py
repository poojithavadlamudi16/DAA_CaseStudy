"""Backtracking solver for the gem puzzle."""


def count_bits(mask):
    n = 0
    while mask:
        mask &= mask - 1
        n += 1
    return n


def backtracking(edges, full, pos, depth_limit):
    """Depth-first search: choose a move, recurse, undo it if it fails."""
    route, seen, nodes = [], {}, 0

    def solve(p, left):
        nonlocal nodes
        nodes += 1
        if left == 0:
            return True
        depth = len(route)
        # prune: too deep, or same state already tried at least as early
        if depth >= depth_limit or seen.get((p, left), depth_limit) <= depth:
            return False
        seen[(p, left)] = depth
        for d, end, got in edges[p]:
            route.append(d)              # choose
            if solve(end, left & ~got):  # explore
                return True
            route.pop()                  # backtrack
        return False

    found = solve(pos, full)
    return (route if found else None), nodes
