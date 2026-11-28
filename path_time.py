# -*- coding: utf-8 -*-
"""用一个 A* 在城市灰盒里算"从出生点沿可行走廊"到 A / B 的最短可行路径长度，
再按 walk / run 速度换算跑图时间。障碍判定与游戏一致（顶面高于可跨越高度即阻挡，行走不跳）。"""
import os
import math
import heapq

HERE = os.path.dirname(os.path.abspath(__file__))
ns = {"__file__": os.path.join(HERE, "generator.py"), "__name__": "generator"}
with open(os.path.join(HERE, "generator.py"), encoding="utf-8") as f:
    exec(compile(f.read(), "generator.py", "exec"), ns)
boxes = ns["boxes"]

GROUND = next(b for b in boxes if b["name"] == "Ground")
HALF = GROUND["sx"] / 2.0
BOUND = HALF - 4.0
STEP_H = 0.9     # 可跨越高度（与网页 P.step 一致）
HEAD_H = 1.75    # 身高
R = 0.4          # 玩家半径

CELL = 1.0
N = int(2 * BOUND / CELL) + 1
X0 = Z0 = -BOUND


def to_i(v):
    return int(round((v - X0) / CELL))


grid = bytearray(N * N)  # 1 = 阻挡


def mark(x0, z0, x1, z1):
    i0, i1 = max(0, to_i(math.ceil(x0))), min(N - 1, to_i(math.floor(x1)))
    j0, j1 = max(0, to_i(math.ceil(z0))), min(N - 1, to_i(math.floor(z1)))
    for j in range(j0, j1 + 1):
        base = j * N
        for i in range(i0, i1 + 1):
            grid[base + i] = 1


for b in boxes:
    if b["y1"] <= STEP_H:      # 可踩上（pad / 5s 点 / 地面）
        continue
    if b["y0"] >= HEAD_H:      # 在头顶之上（屋顶）
        continue
    x0 = b["cx"] - b["sx"] / 2 - R
    x1 = b["cx"] + b["sx"] / 2 + R
    z0 = b["cz"] - b["sz"] / 2 - R
    z1 = b["cz"] + b["sz"] / 2 + R
    mark(x0, z0, x1, z1)


def walkable(i, j):
    return 0 <= i < N and 0 <= j < N and grid[j * N + i] == 0


def nearest_walkable(x, z):
    ci, cj = to_i(x), to_i(z)
    for rad in range(0, 40):
        for dj in range(-rad, rad + 1):
            for di in range(-rad, rad + 1):
                if max(abs(di), abs(dj)) != rad:
                    continue
                i, j = ci + di, cj + dj
                if walkable(i, j):
                    return i, j
    return None


SQ2 = math.sqrt(2)
NB = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1),
      (1, 1, SQ2), (1, -1, SQ2), (-1, 1, SQ2), (-1, -1, SQ2)]


def astar(start, goal):
    n = N
    INF = float("inf")
    g = [INF] * (n * n)
    prev = [-1] * (n * n)
    si, sj = start
    gi, gj = goal
    g[sj * n + si] = 0.0
    pq = [(0.0, si, sj)]
    while pq:
        _, i, j = heapq.heappop(pq)
        if i == gi and j == gj:
            break
        cg = g[j * n + i]
        for di, dj, w in NB:
            ni, nj = i + di, j + dj
            if not walkable(ni, nj):
                continue
            ng = cg + w
            k = nj * n + ni
            if ng < g[k]:
                g[k] = ng
                prev[k] = j * n + i
                h = SQ2 * min(abs(ni - gi), abs(nj - gj)) + abs(abs(ni - gi) - abs(nj - gj))
                heapq.heappush(pq, (ng + h, ni, nj))
    if g[gj * n + gi] == INF:
        return None
    return g[gj * n + gi] * CELL


spawn_pad = next(b for b in boxes if b["name"] == "Spawn_Pad")
SPAWN = (spawn_pad["cx"], spawn_pad["cz"] + spawn_pad["sz"] / 3)
A = next(b for b in boxes if b["name"] == "ExtractA_Pad")
B = next(b for b in boxes if b["name"] == "ExtractB_Pad")

start = nearest_walkable(*SPAWN)
goalA = nearest_walkable(A["cx"], A["cz"])
goalB = nearest_walkable(B["cx"], B["cz"])

print("grid: %d x %d (cell %.1fm), blocked cells = %d" % (N, N, CELL, sum(grid)))
print("GROUND diameter = %.0f m" % (HALF * 2))
print("SPAWN = (%.1f, %.1f)" % SPAWN)

for name, goal, ex in [("A", goalA, (A["cx"], A["cz"])), ("B", goalB, (B["cx"], B["cz"]))]:
    straight = math.hypot(ex[0] - SPAWN[0], ex[1] - SPAWN[1])
    path = astar(start, goal)
    if path is None:
        print("%s: NO PATH" % name)
        continue
    print("---- %s 撤离点 ----" % name)
    print("  直线距离   : %.1f m" % straight)
    print("  可行走廊长 : %.1f m  (绕行系数 %.2fx)" % (path, path / straight))
    print("  步行 @5.0  : %.1f s  = %.2f 分钟" % (path / 5.0, path / 5.0 / 60))
    print("  疾跑 @9.0  : %.1f s  = %.2f 分钟" % (path / 9.0, path / 9.0 / 60))
