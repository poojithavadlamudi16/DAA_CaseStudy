"""Branch and bound solver (depth-first)."""
import time

from backtracking import backtracking, count_bits


class Queue:
    """First in, first out, using two stacks."""
    def __init__(self):
        self.inbox, self.outbox = [], []

    def push(self, item):
        self.inbox.append(item)

    def pop(self):
        if not self.outbox:
            while self.inbox:
                self.outbox.append(self.inbox.pop())
        return self.outbox.pop()

    def empty(self):
        return not self.inbox and not self.outbox


def gem_distances(edges, p, full):
    """Fewest moves from p to collect each gem (BFS)."""
    dist, found, seen, queue = {}, 0, {p}, Queue()
    queue.push((p, 0))
    while not queue.empty() and found != full:
        u, n = queue.pop()
        for _, v, got in edges[u]:
            new = got & ~found
            while new:
                low = new & -new
                dist[low] = n + 1
                new ^= low
            found |= got
            if v not in seen:
                seen.add(v)
                queue.push((v, n + 1))
    return dist


def branch_and_bound(edges, full, pos, depth_limit, node_limit=300000):
    """Find the fewest moves. Cut a branch if moves + lower bound >= best."""
    dist = {p: gem_distances(edges, p, full) for p in edges}
    most = 1  # most gems any single move can collect
    for p in edges:
        for _, _, got in edges[p]:
            if count_bits(got) > most:
                most = count_bits(got)

    def bound(p, left):
        low = (count_bits(left) + most - 1) // most
        while left:
            gem = left & -left
            if dist[p][gem] > low:
                low = dist[p][gem]
            left ^= gem
        return low

    # first upper bound comes from backtracking
    best, _ = backtracking(edges, full, pos, depth_limit)
    best_len = len(best) if best is not None else depth_limit
    route, seen, nodes = [], {}, 0
    stopped, deadline = False, time.time() + 5

    def solve(p, left):
        nonlocal best, best_len, nodes, stopped
        if nodes >= node_limit or time.time() >= deadline:
            stopped = True
            return
        nodes += 1
        depth = len(route)
        if left == 0:
            if depth < best_len:
                best, best_len = route[:], depth
            return
        if depth + bound(p, left) >= best_len:
            return                       # bound: cannot beat the best
        if seen.get((p, left), best_len) <= depth:
            return
        seen[(p, left)] = depth
        for d, end, got in edges[p]:     # branch
            route.append(d)
            solve(end, left & ~got)
            route.pop()

    solve(pos, full)
    return best, nodes, not stopped
