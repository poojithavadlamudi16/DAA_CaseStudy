"""Inertia, ported to Python/Pygame from Simon Tatham's inertia.c."""
import random
from collections import deque
import pygame

W, H, TILE, BAR = 10, 8, 64, 60
BLANK, GEM, MINE, STOP, WALL = "bgmsw"
# 8 directions, clockwise from up (same numbering as the C code)
DIRS = [(0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)]


def at(grid, x, y):
    return grid[y][x] if 0 <= x < W and 0 <= y < H else WALL


def slide(grid, pos, d):
    """Return (squares visited, died). An empty list means a wall blocks the move."""
    (x, y), (dx, dy), path = pos, DIRS[d], []
    while at(grid, x + dx, y + dy) != WALL:
        x, y = x + dx, y + dy
        path.append((x, y))
        if grid[y][x] == MINE:
            return path, True
        if grid[y][x] == STOP:
            break
    return path, False


def moves(grid, pos):
    for d in range(8):
        path, died = slide(grid, pos, d)
        if path and not died:
            yield d, path


def loop_positions(grid, start):
    """Resting squares you can reach from start AND get back from."""
    edges, todo = {}, [start]
    while todo:
        p = todo.pop()
        if p not in edges:
            edges[p] = [path[-1] for _, path in moves(grid, p)]
            todo += edges[p]
    good, changed = {start}, True
    while changed:
        changed = False
        for p, nxt in edges.items():
            if p not in good and good.intersection(nxt):
                good.add(p)
                changed = True
    return good


def new_level():
    n = W * H // 5
    while True:
        cells = [WALL] * n + [STOP] * n + [MINE] * n + ["S"]
        cells += [BLANK] * (W * H - len(cells))
        random.shuffle(cells)
        i = cells.index("S")
        start = (i % W, i // W)
        cells[i] = STOP
        grid = [cells[r * W:(r + 1) * W] for r in range(H)]
        loop = loop_positions(grid, start)
        spots = set()
        for p in loop:
            for _, path in moves(grid, p):
                if path[-1] in loop:
                    spots.update(path)
        spots = [(x, y) for x, y in spots if grid[y][x] == BLANK]
        if len(spots) >= n:
            for x, y in random.sample(spots, n):
                grid[y][x] = GEM
            return grid, start


def hint(grid, pos, start):
    """Shortest route to the next gem that never leaves the safe loop."""
    safe = loop_positions(grid, start)
    queue, seen = deque([(pos, [])]), {pos}
    while queue:
        p, route = queue.popleft()
        for d, path in moves(grid, p):
            end = path[-1]
            if end not in safe:
                continue
            if any(grid[y][x] == GEM for x, y in path):
                return (route + [d])[0]
            if end not in seen:
                seen.add(end)
                queue.append((end, route + [d]))
    return None


class Game:
    def __init__(self):
        self.deaths = 0
        self.new()

    def new(self):
        self.grid, self.start = new_level()
        self.first = [row[:] for row in self.grid]
        self.reset()

    def reset(self):
        self.grid = [row[:] for row in self.first]
        self.pos, self.dead, self.count = self.start, False, 0
        self.history, self.anim, self.tip = [], [], None

    def gems(self):
        return sum(row.count(GEM) for row in self.grid)

    def move(self, d):
        if self.dead or self.anim or not self.gems():
            return
        path, died = slide(self.grid, self.pos, d)
        if not path:
            return
        self.history.append(([r[:] for r in self.grid], self.pos))
        self.anim = path
        self.pos, self.dead, self.tip = path[-1], died, None
        self.count += 1
        self.deaths += died

    def undo(self):
        if self.history:
            self.grid, self.pos = self.history.pop()
            self.dead, self.anim, self.tip = False, [], None
            self.count -= 1


def centre(x, y):
    return x * TILE + TILE // 2, y * TILE + TILE // 2


def draw(screen, font, g, ball):
    screen.fill((30, 34, 46))
    for y in range(H):
        for x in range(W):
            r, c, t = pygame.Rect(x * TILE, y * TILE, TILE - 2, TILE - 2), centre(x, y), g.grid[y][x]
            pygame.draw.rect(screen, (120, 126, 145) if t == WALL else (52, 58, 76), r, border_radius=8)
            if t == STOP:
                pygame.draw.circle(screen, (170, 180, 200), c, TILE // 3, 4)
            elif t == GEM:
                k = TILE // 3
                pygame.draw.polygon(screen, (60, 220, 200), [(c[0], c[1] - k), (c[0] + k, c[1]), (c[0], c[1] + k), (c[0] - k, c[1])])
            elif t == MINE:
                for dx, dy in DIRS:
                    pygame.draw.line(screen, (240, 90, 90), c, (c[0] + dx * 18, c[1] + dy * 18), 4)
                pygame.draw.circle(screen, (240, 90, 90), c, 12)
    pygame.draw.circle(screen, (255, 80, 40) if g.dead else (255, 205, 60), ball, TILE // 3)
    if g.tip is not None:
        dx, dy = DIRS[g.tip]
        pygame.draw.line(screen, (255, 255, 255), ball, (ball[0] + dx * TILE * .7, ball[1] + dy * TILE * .7), 5)
    status = "BOOM! Press U to undo" if g.dead else "YOU WIN! Press N" if not g.gems() else f"Gems: {g.gems()}"
    screen.blit(font.render(f"{status}   Moves: {g.count}   Deaths: {g.deaths}", True, (240, 240, 240)), (10, H * TILE + 6))
    screen.blit(font.render("N new  R restart  U undo  H hint", True, (150, 160, 180)), (10, H * TILE + 32))


def main():
    pygame.init()
    screen = pygame.display.set_mode((W * TILE, H * TILE + BAR))
    pygame.display.set_caption("Inertia")
    font, clock, g = pygame.font.Font(None, 30), pygame.time.Clock(), Game()
    ball = centre(*g.pos)
    # number pad / number row, plus arrow keys
    keys = {pygame.K_UP: 0, pygame.K_RIGHT: 2, pygame.K_DOWN: 4, pygame.K_LEFT: 6}
    for d, n in enumerate("89632147"):
        keys[getattr(pygame, "K_" + n)] = keys[getattr(pygame, "K_KP" + n)] = d
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                return pygame.quit()
            if e.type == pygame.KEYDOWN:
                if e.key in keys:
                    g.move(keys[e.key])
                elif e.key == pygame.K_u:
                    g.undo()
                    ball = centre(*g.pos)
                elif e.key in (pygame.K_r, pygame.K_n):
                    g.new() if e.key == pygame.K_n else g.reset()
                    ball = centre(*g.pos)
                elif e.key == pygame.K_h and not (g.dead or g.anim):
                    g.tip = hint(g.grid, g.pos, g.start)
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                # click in the direction you want to go
                v = pygame.Vector2(e.pos) - ball
                if v.length() > TILE / 3:
                    g.move(max(range(8), key=lambda d: v.dot(pygame.Vector2(DIRS[d]).normalize())))
        if g.anim:
            target = pygame.Vector2(centre(*g.anim[0]))
            ball = pygame.Vector2(ball).move_towards(target, 16)
            if ball == target:
                x, y = g.anim.pop(0)
                if g.grid[y][x] == GEM:
                    g.grid[y][x] = BLANK
        draw(screen, font, g, ball)
        pygame.display.flip()
        clock.tick(60)


if __name__ == "__main__":
    main()
