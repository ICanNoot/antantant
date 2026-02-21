"""A* pathfinding through dug-out cells."""

import heapq
from .constants import PATHFIND_MAX_NODES


def heuristic(a, b):
    """Manhattan distance."""
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def find_path(world, start, goal, max_nodes=None):
    """A* from start (x,y) to goal (x,y) through passable cells.

    Returns a list of (x, y) positions from start to goal (inclusive),
    or None if no path found.
    """
    if max_nodes is None:
        max_nodes = PATHFIND_MAX_NODES

    sx, sy = start
    gx, gy = goal

    if not world.in_bounds(sx, sy) or not world.in_bounds(gx, gy):
        return None
    if not world.is_passable(gx, gy):
        return None

    open_set = []
    heapq.heappush(open_set, (0, sx, sy))
    came_from = {}
    g_score = {(sx, sy): 0}
    visited = 0

    while open_set:
        _, cx, cy = heapq.heappop(open_set)
        visited += 1
        if visited > max_nodes:
            return None  # give up

        if (cx, cy) == (gx, gy):
            # reconstruct
            path = [(gx, gy)]
            pos = (gx, gy)
            while pos in came_from:
                pos = came_from[pos]
                path.append(pos)
            path.reverse()
            return path

        for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nx, ny = cx + dx, cy + dy
            if not world.is_passable(nx, ny):
                continue
            new_g = g_score[(cx, cy)] + 1
            if new_g < g_score.get((nx, ny), float('inf')):
                g_score[(nx, ny)] = new_g
                f = new_g + heuristic((nx, ny), (gx, gy))
                came_from[(nx, ny)] = (cx, cy)
                heapq.heappush(open_set, (f, nx, ny))

    return None


def find_nearest_passable(world, x, y, radius=10):
    """Find the nearest passable cell within radius using BFS."""
    from collections import deque
    if world.is_passable(x, y):
        return (x, y)
    visited = set()
    queue = deque([(x, y, 0)])
    visited.add((x, y))
    while queue:
        cx, cy, d = queue.popleft()
        if d > radius:
            break
        if world.is_passable(cx, cy):
            return (cx, cy)
        for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nx, ny = cx + dx, cy + dy
            if (nx, ny) not in visited and world.in_bounds(nx, ny):
                visited.add((nx, ny))
                queue.append((nx, ny, d + 1))
    return None
