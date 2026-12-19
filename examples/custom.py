"""Two ways to register a planner. Uses only an installed routelab package."""
from collections import deque
from pathlib import Path
from routelab import Alert, Grid, Plan, benchmark, repair


def short_notice(event: Alert) -> Plan:
    """Select a bounded patch if the alert arrives within two moves."""
    return repair(event, local=event.lead <= 2)


def breadth_first(event: Alert) -> Plan:
    """Independent shortest-route planner. Count nodes dequeued, including the goal."""
    w, cells = event.width, event.walls
    queue, parent = deque([event.start]), {event.start: None}
    pops = 0
    while queue:
        u = queue.popleft()
        pops += 1
        if u == event.goal:
            path = []
            while u is not None:
                path.append(u)
                u = parent[u]
            return Plan(tuple(reversed(path)), pops)
        y, x = divmod(u, w)
        for v, valid in ((u-1, x > 0), (u+1, x+1 < w), (u-w, y > 0), (u+w, u+w < len(cells))):
            if valid and not cells[v] and v not in parent:
                parent[v] = u
                queue.append(v)
    return Plan((), pops)


if __name__ == "__main__":
    grid = Grid.load(Path(__file__).with_name("aisle.txt"))
    rows = benchmark(grid, leads=(1, 4), policies=("global", "hybrid"),
                     custom={"short_notice": short_notice, "bfs": breadth_first})
    print("lead  policy         pops   steps   extra")
    for row in rows:
        print(f"{row.lead:4}  {row.policy:13} {row.nodes:5} {str(row.steps):>7} {str(row.extra):>7}")
        if row.policy == "bfs" and row.extra not in (0, None):
            raise AssertionError("BFS and A* distances differ")
