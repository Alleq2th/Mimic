import math
import os
from PIL import Image, ImageDraw, ImageFont

WIDTH = 720
HEIGHT = 1280
FPS = 30

def get_font(size: int, bold: bool = False):
    font_paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
    ]
    for p in font_paths:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()

def draw_door_metaphor(draw: ImageDraw.ImageDraw, cx: int, cy: int, progress: float, color: tuple):
    door_w, door_h = 160, 240
    x0, y0 = cx - door_w // 2, cy - door_h // 2
    draw.rectangle([x0 - 8, y0 - 8, x0 + door_w + 8, y0 + door_h], outline=(50, 60, 80), width=4)
    # Opening swing
    swing = min(1.0, progress * 1.5)
    open_w = int(door_w * (1.0 - swing * 0.75))
    draw.rectangle([x0, y0, x0 + open_w, y0 + door_h], fill=(20, 26, 38), outline=color, width=3)
    # Handle
    handle_x = x0 + int(open_w * 0.8)
    draw.ellipse([handle_x - 6, cy - 6, handle_x + 6, cy + 6], fill=(255, 255, 255))
    if swing > 0.4:
        draw.text((cx, cy + 140), "PORT ACCESSED", font=get_font(24, True), fill=color, anchor="mm")

def draw_shield_metaphor(draw: ImageDraw.ImageDraw, cx: int, cy: int, progress: float, color: tuple):
    r = 90
    pts = [
        (cx - r, cy - 60),
        (cx + r, cy - 60),
        (cx + r, cy + 10),
        (cx, cy + r + 20),
        (cx - r, cy + 10)
    ]
    pulse = 1.0 + 0.08 * math.sin(progress * math.pi * 4)
    scaled_pts = [(cx + (px - cx) * pulse, cy + (py - cy) * pulse) for px, py in pts]
    draw.polygon(scaled_pts, outline=color, width=5, fill=(15, 30, 45))
    draw.text((cx, cy), "PROTECTED", font=get_font(26, True), fill=(255, 255, 255), anchor="mm")

def draw_server_metaphor(draw: ImageDraw.ImageDraw, cx: int, cy: int, progress: float, color: tuple):
    w, h = 260, 50
    for i in range(3):
        sy = cy - 80 + i * 70
        draw.rectangle([cx - w//2, sy, cx + w//2, sy + h], fill=(20, 24, 35), outline=(70, 80, 110), width=3)
        # Status light
        light_color = (0, 255, 150) if (progress * 10 + i) % 2 > 0.8 else color
        draw.ellipse([cx - w//2 + 20, sy + h//2 - 6, cx - w//2 + 32, sy + h//2 + 6], fill=light_color)
        draw.line([cx - 40, sy + h//2, cx + w//2 - 20, sy + h//2], fill=(50, 60, 85), width=2)

def draw_terminal_metaphor(draw: ImageDraw.ImageDraw, cx: int, cy: int, progress: float, color: tuple):
    tw, th = 340, 180
    draw.rectangle([cx - tw//2, cy - th//2, cx + tw//2, cy + th//2], fill=(12, 16, 24), outline=color, width=3)
    # Title bar
    draw.rectangle([cx - tw//2, cy - th//2, cx + tw//2, cy - th//2 + 32], fill=(25, 32, 45))
    draw.ellipse([cx - tw//2 + 15, cy - th//2 + 11, cx - tw//2 + 25, cy - th//2 + 21], fill=(255, 80, 80))
    draw.ellipse([cx - tw//2 + 35, cy - th//2 + 11, cx - tw//2 + 45, cy - th//2 + 21], fill=(255, 200, 80))
    draw.ellipse([cx - tw//2 + 55, cy - th//2 + 11, cx - tw//2 + 65, cy - th//2 + 21], fill=(80, 220, 120))
    # Terminal text
    lines = ["$ init system --zero", "  > loading modules...", "  > status: ACTIVE"]
    show_count = int(progress * 4)
    for i, line in enumerate(lines[:show_count]):
        draw.text((cx - tw//2 + 20, cy - th//2 + 50 + i * 32), line, font=get_font(20, True), fill=(180, 230, 255))

def draw_target_metaphor(draw: ImageDraw.ImageDraw, cx: int, cy: int, progress: float, color: tuple):
    r1, r2, r3 = 40, 80, 120
    draw.ellipse([cx - r1, cy - r1, cx + r1, cy + r1], outline=color, width=2)
    draw.ellipse([cx - r2, cy - r2, cx + r2, cy + r2], outline=(60, 70, 95), width=2)
    draw.ellipse([cx - r3, cy - r3, cx + r3, cy + r3], outline=color, width=3)
    # Radar sweep
    angle = progress * math.pi * 4
    ex = cx + int(r3 * math.cos(angle))
    ey = cy + int(r3 * math.sin(angle))
    draw.line([cx, cy, ex, ey], fill=color, width=3)
    draw.text((cx, cy + r3 + 30), "RECON ACTIVE", font=get_font(22, True), fill=(255, 255, 255), anchor="mm")

def render_frame(
    frame_idx: int,
    total_frames: int,
    current_scene: dict,
    scene_idx: int,
    total_scenes: int,
    scene_progress: float,
    global_progress: float,
    accent_rgb: tuple = (0, 240, 255)
) -> Image.Image:
    """Renders a single 720x1280 vertical video frame."""
    im = Image.new("RGB", (WIDTH, HEIGHT), (10, 12, 18))
    draw = ImageDraw.Draw(im)

    # 1. Subtle background grid
    for y in range(0, HEIGHT, 80):
        draw.line([0, y, WIDTH, y], fill=(18, 22, 32), width=1)
    for x in range(0, WIDTH, 80):
        draw.line([x, 0, x, HEIGHT], fill=(18, 22, 32), width=1)

    # 2. Header badge
    badge_text = current_scene.get("badge", "MIMIC STUDIO").upper()
    draw.rounded_rectangle([60, 90, 60 + len(badge_text)*16 + 40, 140], radius=10, fill=(20, 28, 42), outline=accent_rgb, width=2)
    draw.text((80, 115), badge_text, font=get_font(20, True), fill=accent_rgb, anchor="lm")

    # 3. Main Scene Title
    title = current_scene.get("title", "")
    draw.text((WIDTH // 2, 220), title, font=get_font(38, True), fill=(255, 255, 255), anchor="mm")

    # 4. Central Visual Metaphor
    cx, cy = WIDTH // 2, 540
    meta = current_scene.get("metaphor", "terminal")
    if meta == "door":
        draw_door_metaphor(draw, cx, cy, scene_progress, accent_rgb)
    elif meta == "shield":
        draw_shield_metaphor(draw, cx, cy, scene_progress, accent_rgb)
    elif meta == "server":
        draw_server_metaphor(draw, cx, cy, scene_progress, accent_rgb)
    elif meta == "target":
        draw_target_metaphor(draw, cx, cy, scene_progress, accent_rgb)
    else:
        draw_terminal_metaphor(draw, cx, cy, scene_progress, accent_rgb)

    # 5. Keyphrase Callout Card
    keyphrase = current_scene.get("keyphrase", "")
    if keyphrase:
        card_w = 480
        draw.rounded_rectangle([WIDTH//2 - card_w//2, 790, WIDTH//2 + card_w//2, 860], radius=14, fill=(18, 24, 38), outline=accent_rgb, width=2)
        draw.text((WIDTH // 2, 825), keyphrase, font=get_font(26, True), fill=(255, 255, 255), anchor="mm")

    # 6. Bottom Progress Dock
    dock_y = 1140
    dock_w = 600
    draw.rounded_rectangle([WIDTH//2 - dock_w//2, dock_y - 25, WIDTH//2 + dock_w//2, dock_y + 45], radius=16, fill=(16, 20, 30), outline=(50, 60, 80), width=2)

    # Concept step dots
    spacing = dock_w // (total_scenes + 1)
    for i in range(total_scenes):
        dot_x = WIDTH//2 - dock_w//2 + spacing * (i + 1)
        if i < scene_idx:
            draw.ellipse([dot_x - 10, dock_y - 10, dot_x + 10, dock_y + 10], fill=accent_rgb)
        elif i == scene_idx:
            # Active pulse
            p_r = 12 + int(3 * math.sin(scene_progress * math.pi * 3))
            draw.ellipse([dot_x - p_r, dock_y - p_r, dot_x + p_r, dock_y + p_r], fill=(255, 255, 255), outline=accent_rgb, width=3)
        else:
            draw.ellipse([dot_x - 8, dock_y - 8, dot_x + 8, dock_y + 8], fill=(45, 55, 75))

    # Global timeline line at bottom
    draw.line([0, HEIGHT - 8, int(WIDTH * global_progress), HEIGHT - 8], fill=accent_rgb, width=8)

    return im
