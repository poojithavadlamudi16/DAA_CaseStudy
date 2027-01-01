"""Inertia, ported to Python/Pygame from Simon Tatham's inertia.c."""
import random
import pygame

from backtracking import backtracking, count_bits
from branch_and_bound import Queue, branch_and_bound

W, H, TILE, BAR = 10, 8, 64, 60
MIN_SIZE, MAX_SIZE = 5, 20
LIVES = 3
PRESETS = [(6, 6), (10, 8), (15, 12), (20, 16)]
BLANK, GEM, MINE, STOP, WALL = "bgmsw"
# 8 directions, clockwise from up (same numbering as the C code)
DIRS = [(0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)]


def shuffle(items):
    """Fisher-Yates shuffle."""
    for i in range(len(items) - 1, 0, -1):
        j = random.randint(0, i)
        items[i], items[j] = items[j], items[i]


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
            if p not in good:
                for q in nxt:
                    if q in good:
                        good.add(p)
                        changed = True
                        break
    return good


def build_graph(grid, pos, start):
    """Graph of safe moves: edges[p] = [(direction, end, gem_bits)]."""
    bit, total = {}, 0
    for y in range(H):
        for x in range(W):
            if grid[y][x] == GEM:
                bit[(x, y)] = 1 << total
                total += 1
    safe, edges, todo = loop_positions(grid, start), {}, [pos]
    while todo:
        p = todo.pop()
        if p in edges:
            continue
        edges[p] = []
        for d, path in moves(grid, p):
            end = path[-1]
            if end in safe:
                got = 0
                for square in path:
                    if square in bit:
                        got |= bit[square]
                edges[p].append((d, end, got))
                todo.append(end)
        # try moves that collect more gems first (insertion sort)
        e = edges[p]
        for i in range(1, len(e)):
            j = i
            while j > 0 and count_bits(e[j][2]) > count_bits(e[j - 1][2]):
                e[j], e[j - 1] = e[j - 1], e[j]
                j -= 1
    return edges, (1 << total) - 1


def new_level():
    n = W * H // 5
    while True:
        cells = [WALL] * n + [STOP] * n + [MINE] * n + ["S"]
        cells += [BLANK] * (W * H - len(cells))
        shuffle(cells)
        i = 0
        while cells[i] != "S":
            i += 1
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
            shuffle(spots)
            for x, y in spots[:n]:
                grid[y][x] = GEM
            return grid, start


def hint(grid, pos, start):
    """Shortest route to the next gem that never leaves the safe loop."""
    safe = loop_positions(grid, start)
    queue, seen = Queue(), {pos}
    queue.push((pos, []))
    while not queue.empty():
        p, route = queue.pop()
        for d, path in moves(grid, p):
            end = path[-1]
            if end not in safe:
                continue
            for x, y in path:
                if grid[y][x] == GEM:
                    return route[0] if route else d
            if end not in seen:
                seen.add(end)
                queue.push((end, route + [d]))
    return None


class Game:
    def __init__(self):
        self.deaths = 0
        self.new()

    def new(self):
        self.deaths = 0  # a new game gives all lives back
        self.grid, self.start = new_level()
        self.first = [row[:] for row in self.grid]
        self.reset()

    def out(self):
        return self.deaths >= LIVES

    def reset(self):
        if self.out():
            return  # game over: only a new game helps
        self.grid = [row[:] for row in self.first]
        self.pos, self.dead, self.count = self.start, False, 0
        self.history, self.anim, self.tip = [], [], None
        self.plan, self.note = [], ""
        self.heading = 0

    def gems(self):
        total = 0
        for row in self.grid:
            for cell in row:
                if cell == GEM:
                    total += 1
        return total

    def move(self, d):
        if self.dead or self.anim or not self.gems():
            return
        path, died = slide(self.grid, self.pos, d)
        if not path:
            return
        self.history.append(([r[:] for r in self.grid], self.pos))
        self.anim = path
        self.heading = d
        self.pos, self.dead, self.tip = path[-1], died, None
        self.count += 1
        self.deaths += died

    def solve(self, method):
        if self.dead or self.anim or not self.gems():
            return
        edges, full = build_graph(self.grid, self.pos, self.start)
        began = pygame.time.get_ticks()
        if method == "B":
            route, nodes = backtracking(edges, full, self.pos, W * H * 2)
            name = "Backtracking"
        else:
            route, nodes, proven = branch_and_bound(edges, full, self.pos, W * H * 2)
            name = "B&B (optimal)" if proven else "B&B (best found)"
        secs = (pygame.time.get_ticks() - began) / 1000
        if route is None:
            self.note = f"{name}: no solution found, try undo"
        else:
            self.plan = route
            self.note = f"{name}: {len(route)} moves, {nodes} nodes, {secs:.2f}s"

    def undo(self):
        if self.history and not self.out():
            self.grid, self.pos = self.history.pop()
            self.dead, self.anim, self.tip = False, [], None
            self.plan, self.note = [], ""
            self.count -= 1


def centre(x, y):
    return x * TILE + TILE // 2, y * TILE + TILE // 2


S, CACHE = 256, {}  # sprites are drawn large, then shrunk for smooth edges


def pt(x, y, turn=0):
    """Tile units (-0.5 to 0.5) to sprite pixels, optionally rotated."""
    v = pygame.Vector2(x, y).rotate(turn) * S
    return (S / 2 + v.x, S / 2 + v.y)


def halo(surf, colour, radius, strength):
    layer = pygame.Surface((S, S), pygame.SRCALPHA)
    for i in range(12, 0, -1):
        pygame.draw.circle(layer, (*colour, strength // 12), pt(0, 0), S * radius * i / 12)
        surf.blit(layer, (0, 0))
        layer.fill((0, 0, 0, 0))


def make(kind):
    surf = pygame.Surface((S, S), pygame.SRCALPHA)
    poly = lambda colour, points, width=0: pygame.draw.polygon(surf, colour, [pt(x, y) for x, y in points], width)
    disc = lambda colour, x, y, r: pygame.draw.circle(surf, colour, pt(x, y), r * S)
    if kind == "tile":
        r = pygame.Rect(4, 4, S - 8, S - 8)
        pygame.draw.rect(surf, (15, 22, 46), r, border_radius=30)
        pygame.draw.rect(surf, (42, 60, 102), r, 4, border_radius=30)
        for x in (-.38, .38):
            for y in (-.38, .38):
                disc((44, 62, 100), x, y, .018)
    elif kind == "rock":
        shape = [(-.18, -.36), (.18, -.32), (.37, -.06), (.3, .25), (.02, .38), (-.28, .28), (-.38, -.04)]
        poly((104, 108, 138), shape)
        poly((168, 174, 204), shape, 8)
        for x, y, r in ((-.12, -.08, .08), (.14, .07, .07), (-.04, .2, .05)):
            disc((140, 146, 176), x, y + .012, r)
            disc((52, 54, 82), x, y, r * .85)
    elif kind == "pad":
        halo(surf, (60, 140, 255), .42, 90)
        box = pygame.Rect(S * .14, S * .14, S * .72, S * .72)
        for i in range(4):
            start = i * 1.5708 + .2
            pygame.draw.arc(surf, (90, 130, 255), box, start, start + 1.17, 12)
        pygame.draw.circle(surf, (140, 215, 255), pt(0, 0), S * .22, 10)
        for turn in (0, 90, 180, 270):
            pygame.draw.line(surf, (140, 215, 255), pt(0, -.38, turn), pt(0, -.17, turn), 10)
        disc((225, 248, 255), 0, 0, .045)
    elif kind == "gem":
        halo(surf, (0, 220, 255), .5, 150)
        poly((30, 190, 235), [(0, -.34), (.3, 0), (0, .34), (-.3, 0)])
        poly((110, 230, 255), [(0, -.34), (.3, 0), (0, 0), (-.3, 0)])
        poly((225, 255, 255), [(0, -.17), (.15, 0), (0, .17), (-.15, 0)])
        poly((170, 245, 255), [(0, -.34), (.3, 0), (0, .34), (-.3, 0)], 7)
    elif kind == "mine":
        halo(surf, (255, 60, 30), .48, 140)
        for i in range(8):
            pygame.draw.line(surf, (240, 72, 50), pt(0, 0), pt(0, -.38, i * 45), 14)
            pygame.draw.circle(surf, (255, 150, 60), pt(0, -.38, i * 45), S * .04)
        disc((240, 72, 50), 0, 0, .2)
        disc((55, 12, 22), 0, 0, .135)
        disc((255, 165, 80), 0, 0, .075)
    else:  # rover, nose pointing up
        halo(surf, (255, 200, 60), .5, 150)
        disc((255, 198, 55), 0, .02, .31)
        disc((255, 226, 110), 0, -.01, .26)
        poly((245, 250, 255), [(0, -.44), (.09, -.2), (-.09, -.2)])
        disc((26, 92, 160), 0, -.02, .15)
        disc((100, 220, 255), 0, -.02, .065)
    return surf


def sprite(kind):
    if (kind, TILE) not in CACHE:
        CACHE[(kind, TILE)] = pygame.transform.smoothscale(make(kind), (TILE, TILE))
    return CACHE[(kind, TILE)]


def draw(screen, font, g, ball):
    now = pygame.time.get_ticks()
    screen.fill((11, 14, 20))
    stars = random.Random(7)  # same stars every frame
    names = {WALL: "rock", STOP: "pad", GEM: "gem", MINE: "mine"}
    for y in range(H):
        for x in range(W):
            corner = (x * TILE, y * TILE)
            screen.blit(sprite("tile"), corner)
            kind = names.get(g.grid[y][x])
            if kind == "gem":  # float up and down
                bob = pygame.Vector2(0, TILE * .05).rotate(now / 6 + x * 50 + y * 80).y
                screen.blit(sprite(kind), (corner[0], corner[1] + bob))
            elif kind:
                screen.blit(sprite(kind), corner)
    for _ in range(W * H):
        c = (stars.randint(0, W * TILE), stars.randint(0, H * TILE))
        pygame.draw.circle(screen, (100, 120, 160), c, 1)
    angle = g.heading * 45
    if g.dead and not g.anim:  # explosion ring
        for i in range(3):
            pygame.draw.circle(screen, (255, 150 - i * 40, 40), ball, (now // 12 + i * 20) % TILE, 3)
    else:
        if g.anim:  # thruster flame
            points = [pygame.Vector2(x, y).rotate(angle) * TILE + ball for x, y in ((-.14, .25), (0, .68), (.14, .25))]
            pygame.draw.polygon(screen, (90, 220, 255), points)
        rover = pygame.transform.rotate(sprite("rover"), -angle)
        screen.blit(rover, rover.get_rect(center=ball))
    if g.tip is not None:
        dx, dy = DIRS[g.tip]
        for i in range(1, 4):
            pygame.draw.circle(screen, (255, 220, 90), (ball[0] + dx * TILE * .4 * i, ball[1] + dy * TILE * .4 * i), 5)
    status = "GAME OVER! Press N" if g.out() else "ROVER DESTROYED! Press U" if g.dead else "MISSION COMPLETE! Press N" if not g.gems() else f"Crystals: {g.gems()}"
    screen.blit(font.render(f"{status}   Moves: {g.count}   Lives: {LIVES - g.deaths}", True, (225, 245, 255)), (10, H * TILE + 8))
    screen.blit(font.render(g.note or "N new  R restart  U undo  H hint  B/O solve  M size", True, (120, 160, 215)), (10, H * TILE + 34))
    draw_pad(screen, font)


PAD, KEY = 210, 60  # side panel width and button size


def pad_buttons(screen):
    """One button for each of the 8 directions, in a 3 x 3 block."""
    mx, my = screen.get_width() - PAD // 2, H * TILE // 2
    buttons = []
    for dx, dy in DIRS:
        r = pygame.Rect(0, 0, KEY, KEY)
        r.center = (mx + dx * (KEY + 6), my + dy * (KEY + 6))
        buttons.append(r)
    return buttons


def draw_pad(screen, font):
    buttons, letters = pad_buttons(screen), "WEDCXZAQ"
    mouse = pygame.mouse.get_pos()
    for d in range(8):
        r = buttons[d]
        pygame.draw.rect(screen, (45, 72, 130) if r.collidepoint(mouse) else (20, 30, 62), r, border_radius=12)
        pygame.draw.rect(screen, (90, 140, 255), r, 2, border_radius=12)
        arrow = [pygame.Vector2(x, y).rotate(d * 45) + r.center for x, y in ((0, -18), (11, 0), (4, 0), (4, 12), (-4, 12), (-4, 0), (-11, 0))]
        pygame.draw.polygon(screen, (225, 245, 255), arrow)
        screen.blit(font.render(letters[d], True, (120, 160, 215)), (r.x + 6, r.y + 5))


def open_window(width, height):
    """Set the grid size and make a window that fits it."""
    global W, H, TILE
    W, H = width, height
    TILE = 64
    while W * TILE > 1000 or H * TILE > 660:
        TILE -= 2
    return pygame.display.set_mode((max(W * TILE, 640) + PAD, H * TILE + BAR))


def choose_size(font, clock):
    """Size menu. Returns (width, height), or None if the window is closed."""
    screen = pygame.display.set_mode((640, 480))
    width, height = W, H
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                return None
            if e.type != pygame.KEYDOWN:
                continue
            if e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                return width, height
            if e.key == pygame.K_LEFT and width > MIN_SIZE:
                width -= 1
            if e.key == pygame.K_RIGHT and width < MAX_SIZE:
                width += 1
            if e.key == pygame.K_DOWN and height > MIN_SIZE:
                height -= 1
            if e.key == pygame.K_UP and height < MAX_SIZE:
                height += 1
            for i in range(len(PRESETS)):
                if e.key == pygame.K_1 + i:
                    width, height = PRESETS[i]
        lines = ["SELECT GRID SIZE", ""]
        for i in range(len(PRESETS)):
            lines.append(f"{i + 1}:  {PRESETS[i][0]} x {PRESETS[i][1]}")
        lines += ["", f"Selected: {width} x {height}", "", "Left/Right: width    Up/Down: height", "Enter: play"]
        screen.fill((30, 34, 46))
        for i in range(len(lines)):
            text = font.render(lines[i], True, (240, 240, 240))
            screen.blit(text, text.get_rect(center=(320, 60 + i * 36)))
        pygame.display.flip()
        clock.tick(30)


def main():
    pygame.init()
    pygame.display.set_caption("Space Rover")
    font, clock = pygame.font.Font(None, 30), pygame.time.Clock()
    size = choose_size(font, clock)
    if size is None:
        return pygame.quit()
    screen, g = open_window(*size), Game()
    ball = centre(*g.pos)
    # number pad / number row, plus arrow keys
    keys = {pygame.K_UP: 0, pygame.K_RIGHT: 2, pygame.K_DOWN: 4, pygame.K_LEFT: 6}
    for d, n in enumerate("89632147"):
        keys[getattr(pygame, "K_" + n)] = keys[getattr(pygame, "K_KP" + n)] = d
    for d in range(8):
        keys[getattr(pygame, "K_" + "wedcxzaq"[d])] = d
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                return pygame.quit()
            if e.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                g.plan = []  # any input stops auto-play
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_m:
                    size = choose_size(font, clock)
                    if size is None:
                        return pygame.quit()
                    screen, g = open_window(*size), Game()
                    ball = centre(*g.pos)
                elif e.key in (pygame.K_b, pygame.K_o):
                    g.solve("B" if e.key == pygame.K_b else "O")
                elif e.key in keys:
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
                buttons = pad_buttons(screen)
                for d in range(8):
                    if buttons[d].collidepoint(e.pos):
                        g.move(d)
                # clicking on the board also moves in that direction
                v = pygame.Vector2(e.pos) - ball
                if e.pos[0] < W * TILE and e.pos[1] < H * TILE and v.length() > TILE / 3:
                    best, score = 0, None
                    for d in range(8):
                        value = v.dot(pygame.Vector2(DIRS[d]).normalize())
                        if score is None or value > score:
                            best, score = d, value
                    g.move(best)
        if g.plan and not g.anim:
            g.move(g.plan.pop(0))
        if g.anim:
            target = pygame.Vector2(centre(*g.anim[0]))
            ball = pygame.Vector2(ball).move_towards(target, TILE / 4)
            if ball == target:
                x, y = g.anim.pop(0)
                if g.grid[y][x] == GEM:
                    g.grid[y][x] = BLANK
        draw(screen, font, g, ball)
        pygame.display.flip()
        clock.tick(60)


if __name__ == "__main__":
    main()
