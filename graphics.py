import pygame

THEMES = {
    "Chess.com": ((235, 236, 208), (115, 149, 82), (245, 246, 130)),
    "Классика": ((240, 217, 181), (181, 136, 99), (205, 210, 106)),
    "Океан": ((222, 227, 230), (120, 152, 175), (123, 183, 214)),
    "Графит": ((68, 72, 82), (44, 47, 54), (95, 175, 130))
}
THEME_NAMES = list(THEMES.keys())
_PIECE_CACHE = {}

class Button:
    def __init__(self, x, y, w, h, text, font, color=(50, 48, 45), active_color=(129, 182, 76)):
        self.rect = pygame.Rect(x, y, w, h)
        self.text = text
        self.font = font
        self.color = color
        self.active_color = active_color

    def draw(self, surf, is_active=False):
        hover = self.rect.collidepoint(pygame.mouse.get_pos())
        col = self.active_color if is_active else self.color
        if hover and not is_active:
            col = (min(col[0] + 15, 255), min(col[1] + 15, 255), min(col[2] + 15, 255))
        pygame.draw.rect(surf, col, self.rect, border_radius=8)
        if is_active or hover:
            pygame.draw.rect(surf, (175, 225, 115) if is_active else (95, 92, 88), self.rect, 1, border_radius=8)
        txt = self.font.render(self.text, True, (245, 245, 245))
        surf.blit(txt, (self.rect.centerx - txt.get_width() // 2, self.rect.centery - txt.get_height() // 2))

    def clicked(self, pos):
        return self.rect.collidepoint(pos)

def _curve(p0, p1, p2, steps=12):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        x = (1 - t)**2 * p0[0] + 2 * (1 - t) * t * p1[0] + t**2 * p2[0]
        y = (1 - t)**2 * p0[1] + 2 * (1 - t) * t * p1[1] + t**2 * p2[1]
        pts.append((x, y))
    return pts

def draw_piece_graphic(surface, piece_symbol, x, y, size):
    key = (piece_symbol, size)
    if key not in _PIECE_CACHE:
        scale = 3
        big = size * scale
        surf = pygame.Surface((big, big), pygame.SRCALPHA)
        is_white = piece_symbol.isupper()
        p_type = piece_symbol.lower()
        is_mini = size <= 36

        fill = (252, 250, 245) if is_white else (48, 46, 43)
        outline = (42, 40, 38) if is_white else (24, 23, 22)
        detail = (55, 52, 48) if is_white else (225, 223, 218)
        lw = 8 if is_mini else 5

        cx, cy = big // 2, big // 2
        s = big * 0.43

        if not is_mini:
            pygame.draw.ellipse(surf, (0, 0, 0, 48), (big * 0.17, big * 0.78, big * 0.66, big * 0.13))

        def poly(pts):
            pygame.draw.polygon(surf, fill, pts)
            pygame.draw.polygon(surf, outline, pts, lw)

        def oval(y_off, w_mult, h_mult=0.11):
            r = pygame.Rect(cx - s * w_mult, cy + s * y_off, s * w_mult * 2, int(s * h_mult))
            pygame.draw.ellipse(surf, fill, r)
            pygame.draw.ellipse(surf, outline, r, lw)

        # Плавное круглое основание (постамент)
        oval(0.64, 0.68, 0.20)
        oval(0.54, 0.58, 0.16)

        if p_type == 'p':  # Пешка (плавная юбка + круглая голова)
            pts = (
                _curve((cx - s*0.46, cy + s*0.56), (cx - s*0.24, cy + s*0.25), (cx - s*0.18, cy - s*0.08)) +
                _curve((cx + s*0.18, cy - s*0.08), (cx + s*0.24, cy + s*0.25), (cx + s*0.46, cy + s*0.56))
            )
            poly(pts)
            oval(-0.14, 0.34, 0.12)
            rad = int(s * 0.31)
            pygame.draw.circle(surf, fill, (cx, int(cy - s*0.37)), rad)
            pygame.draw.circle(surf, outline, (cx, int(cy - s*0.37)), rad, lw)

        elif p_type == 'r':  # Ладья (вогнутая башня)
            pts = (
                _curve((cx - s*0.46, cy + s*0.56), (cx - s*0.36, cy + s*0.15), (cx - s*0.32, cy - s*0.28)) +
                _curve((cx + s*0.32, cy - s*0.28), (cx + s*0.36, cy + s*0.15), (cx + s*0.46, cy + s*0.56))
            )
            poly(pts)
            oval(-0.34, 0.44, 0.11)
            poly([
                (cx - s*0.48, cy - s*0.32), (cx + s*0.48, cy - s*0.32),
                (cx + s*0.48, cy - s*0.66), (cx + s*0.26, cy - s*0.66),
                (cx + s*0.26, cy - s*0.48), (cx + s*0.10, cy - s*0.48),
                (cx + s*0.10, cy - s*0.66), (cx - s*0.10, cy - s*0.66),
                (cx - s*0.10, cy - s*0.48), (cx - s*0.26, cy - s*0.48),
                (cx - s*0.26, cy - s*0.66), (cx - s*0.48, cy - s*0.66)
            ])

        elif p_type == 'n':  # Конь (плавный изгиб шеи и морды)
            pts = (
                [(cx - s*0.46, cy + s*0.56)] +
                _curve((cx + s*0.46, cy + s*0.56), (cx + s*0.56, cy - s*0.15), (cx + s*0.26, cy - s*0.68)) +
                [(cx + s*0.10, cy - s*0.86), (cx + s*0.02, cy - s*0.68), (cx - s*0.16, cy - s*0.68)] +
                _curve((cx - s*0.16, cy - s*0.68), (cx - s*0.62, cy - s*0.44), (cx - s*0.52, cy - s*0.16)) +
                _curve((cx - s*0.52, cy - s*0.16), (cx - s*0.24, cy - s*0.24), (cx - s*0.12, cy - s*0.20)) +
                _curve((cx - s*0.12, cy - s*0.20), (cx - s*0.34, cy + s*0.15), (cx - s*0.46, cy + s*0.56))
            )
            poly(pts)
            if not is_mini:
                pygame.draw.lines(surf, detail, False, _curve((cx + s*0.24, cy - s*0.50), (cx + s*0.38, cy - s*0.10), (cx + s*0.30, cy + s*0.32)), 4)
                pygame.draw.circle(surf, detail, (int(cx - s*0.25), int(cy - s*0.44)), 5)

        elif p_type == 'b':  # Слон (каплевидная митра + плавная талия)
            pts = (
                _curve((cx - s*0.46, cy + s*0.56), (cx - s*0.26, cy + s*0.22), (cx - s*0.22, cy - s*0.06)) +
                _curve((cx + s*0.22, cy - s*0.06), (cx + s*0.26, cy + s*0.22), (cx + s*0.46, cy + s*0.56))
            )
            poly(pts)
            oval(-0.12, 0.36, 0.11)
            head = (
                _curve((cx - s*0.22, cy - s*0.08), (cx - s*0.42, cy - s*0.42), (cx, cy - s*0.76)) +
                _curve((cx, cy - s*0.76), (cx + s*0.42, cy - s*0.42), (cx + s*0.22, cy - s*0.08))
            )
            poly(head)
            if not is_mini:
                pygame.draw.line(surf, detail, (cx - s*0.08, cy - s*0.46), (cx + s*0.12, cy - s*0.26), 4)
            pygame.draw.circle(surf, fill, (cx, int(cy - s*0.83)), int(s*0.10))
            pygame.draw.circle(surf, outline, (cx, int(cy - s*0.83)), int(s*0.10), lw)

        elif p_type == 'q':  # Ферзь (грациозный силуэт + корона)
            pts = (
                _curve((cx - s*0.48, cy + s*0.56), (cx - s*0.28, cy + s*0.20), (cx - s*0.28, cy - s*0.06)) +
                _curve((cx + s*0.28, cy - s*0.06), (cx + s*0.28, cy + s*0.20), (cx + s*0.48, cy + s*0.56))
            )
            poly(pts)
            oval(-0.10, 0.38, 0.11)
            poly([
                (cx - s*0.30, cy - s*0.08), (cx + s*0.30, cy - s*0.08),
                (cx + s*0.56, cy - s*0.56), (cx + s*0.26, cy - s*0.28),
                (cx + s*0.15, cy - s*0.68), (cx, cy - s*0.30),
                (cx - s*0.15, cy - s*0.68), (cx - s*0.26, cy - s*0.28),
                (cx - s*0.56, cy - s*0.56)
            ])
            for px, py in [(cx - s*0.56, cy - s*0.60), (cx - s*0.15, cy - s*0.72), (cx + s*0.15, cy - s*0.72), (cx + s*0.56, cy - s*0.60)]:
                pygame.draw.circle(surf, fill, (int(px), int(py)), int(s*0.08))
                pygame.draw.circle(surf, outline, (int(px), int(py)), int(s*0.08), lw)

        elif p_type == 'k':  # Король (округлый кубок + крест)
            pts = (
                _curve((cx - s*0.50, cy + s*0.56), (cx - s*0.30, cy + s*0.20), (cx - s*0.30, cy - s*0.06)) +
                _curve((cx + s*0.30, cy - s*0.06), (cx + s*0.30, cy + s*0.20), (cx + s*0.50, cy + s*0.56))
            )
            poly(pts)
            oval(-0.10, 0.40, 0.11)
            crown = (
                _curve((cx - s*0.32, cy - s*0.08), (cx - s*0.52, cy - s*0.46), (cx, cy - s*0.58)) +
                _curve((cx, cy - s*0.58), (cx + s*0.52, cy - s*0.46), (cx + s*0.32, cy - s*0.08))
            )
            poly(crown)
            pygame.draw.line(surf, detail, (cx, cy - s*0.58), (cx, cy - s*0.90), lw + 1)
            pygame.draw.line(surf, detail, (cx - s*0.18, cy - s*0.76), (cx + s*0.18, cy - s*0.76), lw + 1)

        _PIECE_CACHE[key] = pygame.transform.smoothscale(surf, (size, size))

    surface.blit(_PIECE_CACHE[key], (x, y))
