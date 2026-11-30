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

def draw_corner_brackets(draw: ImageDraw.ImageDraw, x0: int, y0: int, x1: int, y1: int, color: tuple, length: int = 28, width: int = 4):
    draw.line([x0, y0, x0 + length, y0], fill=color, width=width)
    draw.line([x0, y0, x0, y0 + length], fill=color, width=width)
    draw.line([x1, y0, x1 - length, y0], fill=color, width=width)
    draw.line([x1, y0, x1, y0 + length], fill=color, width=width)
    draw.line([x0, y1, x0 + length, y1], fill=color, width=width)
    draw.line([x0, y1, x0, y1 - length], fill=color, width=width)
    draw.line([x1, y1, x1 - length, y1], fill=color, width=width)
    draw.line([x1, y1, x1, y1 - length], fill=color, width=width)

def draw_network_metaphor(draw: ImageDraw.ImageDraw, progress: float, color: tuple):
    cw, ch = 140, 120
    # Client box
    draw.rounded_rectangle([120, 500, 120 + cw, 500 + ch], radius=14, fill=(18, 26, 42), outline=(0, 240, 255), width=3)
    draw.text((120 + cw//2, 545), "CLIENT", font=get_font(22, True), fill=(255, 255, 255), anchor="mm")
    draw.text((120 + cw//2, 580), "HOST", font=get_font(16, True), fill=(140, 180, 220), anchor="mm")
    
    # Server box
    draw.rounded_rectangle([WIDTH - 120 - cw, 500, WIDTH - 120, 500 + ch], radius=14, fill=(28, 24, 18), outline=(255, 184, 0), width=3)
    draw.text((WIDTH - 120 - cw//2, 545), "SERVER", font=get_font(22, True), fill=(255, 255, 255), anchor="mm")
    draw.text((WIDTH - 120 - cw//2, 580), "TARGET", font=get_font(16, True), fill=(255, 200, 100), anchor="mm")
    
    # Stream line
    lx0 = 120 + cw
    lx1 = WIDTH - 120 - cw
    draw.line([lx0, 560, lx1, 560], fill=(60, 80, 110), width=3)
    draw.text((WIDTH // 2, 530), "TCP / IP DATA STREAM", font=get_font(18, True), fill=(160, 190, 230), anchor="mm")
    
    # Animated packet dot
    pkt_x = int(lx0 + (lx1 - lx0) * ((progress * 3.5) % 1.0))
    draw.ellipse([pkt_x - 12, 560 - 12, pkt_x + 12, 560 + 12], fill=(0, 240, 255))
    draw.text((WIDTH // 2, 730), "DATA FLOWS VIA PACKETS", font=get_font(22, True), fill=color, anchor="mm")

def draw_door_ports_metaphor(draw: ImageDraw.ImageDraw, progress: float, color: tuple):
    ports = [
        (":22", "SSH", "DOOR", (0, 240, 255)),
        (":80", "HTTP", "DOOR", (0, 230, 130)),
        (":443", "HTTPS", "DOOR", (255, 184, 0)),
        (":3389", "RDP", "DOOR", (180, 80, 255))
    ]
    card_w = 115
    card_h = 160
    start_x = (WIDTH - (len(ports) * card_w + (len(ports)-1) * 16)) // 2
    active_idx = int(progress * 4) % 4
    for i, (port, proto, desc, col) in enumerate(ports):
        cx = start_x + i * (card_w + 16)
        cy = 460
        active = (i == active_idx)
        bg = (28, 36, 56) if active else (16, 22, 34)
        border_w = 4 if active else 2
        draw.rounded_rectangle([cx, cy, cx + card_w, cy + card_h], radius=12, fill=bg, outline=col, width=border_w)
        draw.text((cx + card_w//2, cy + 35), port, font=get_font(24, True), fill=(255, 255, 255), anchor="mm")
        draw.text((cx + card_w//2, cy + 80), proto, font=get_font(18, True), fill=col, anchor="mm")
        draw.text((cx + card_w//2, cy + 120), desc, font=get_font(16, True), fill=(140, 155, 180), anchor="mm")
    draw.text((WIDTH // 2, 720), "EVERY DEVICE HAS 65,535 PORTS", font=get_font(20, True), fill=(180, 200, 230), anchor="mm")

def draw_single_door_metaphor(draw: ImageDraw.ImageDraw, progress: float, color: tuple):
    dw, dh = 180, 260
    dx0, dy0 = WIDTH // 2 - dw//2, 420
    draw.rounded_rectangle([dx0, dy0, dx0 + dw, dy0 + dh], radius=16, fill=(14, 18, 28), outline=(60, 75, 105), width=3)
    swing = min(1.0, progress * 2.0)
    cur_w = int(dw * (1.0 - swing * 0.7))
    draw.rounded_rectangle([dx0, dy0, dx0 + cur_w, dy0 + dh], radius=12, fill=(24, 32, 48), outline=color, width=3)
    draw.ellipse([dx0 + int(cur_w * 0.8) - 8, dy0 + dh//2 - 8, dx0 + int(cur_w * 0.8) + 8, dy0 + dh//2 + 8], fill=(255, 184, 0))
    draw.text((WIDTH // 2, 740), "PORT 80 (WEB) & PORT 22 (SSH)", font=get_font(22, True), fill=color, anchor="mm")

def draw_shield_firewall_metaphor(draw: ImageDraw.ImageDraw, progress: float, color: tuple):
    r = 100
    cx, cy = WIDTH // 2, 540
    pts = [
        (cx - r, cy - 70),
        (cx + r, cy - 70),
        (cx + r, cy + 10),
        (cx, cy + r + 30),
        (cx - r, cy + 10)
    ]
    pulse = 1.0 + 0.05 * math.sin(progress * math.pi * 4)
    scaled_pts = [(cx + (px - cx) * pulse, cy + (py - cy) * pulse) for px, py in pts]
    draw.polygon(scaled_pts, outline=color, width=5, fill=(16, 28, 44))
    draw.text((cx, cy - 10), "FIREWALL", font=get_font(28, True), fill=(255, 255, 255), anchor="mm")
    draw.text((cx, cy + 30), "BLOCKED ATTACKS", font=get_font(18, True), fill=color, anchor="mm")
    
    # Deflected red attack packets
    t = (progress * 3) % 1.0
    ax = int(100 + (cx - 100 - 40) * t)
    draw.ellipse([ax - 8, cy - 8, ax + 8, cy + 8], fill=(255, 60, 80))
    draw.text((WIDTH // 2, 740), "FILTERING MALICIOUS TRAFFIC", font=get_font(22, True), fill=(255, 255, 255), anchor="mm")

def draw_myth_bust_metaphor(draw: ImageDraw.ImageDraw, progress: float, color: tuple):
    bw, bh = 440, 240
    bx0, by0 = WIDTH // 2 - bw//2, 440
    draw.rounded_rectangle([bx0, by0, bx0 + bw, by0 + bh], radius=20, fill=(38, 16, 20), outline=(255, 60, 80), width=4)
    draw.text((WIDTH // 2, by0 + 40), "GUESSING PASSWORDS", font=get_font(18, True), fill=(200, 180, 190), anchor="mm")
    draw.text((WIDTH // 2, by0 + 80), "TYPING BY HAND", font=get_font(26, True), fill=(255, 255, 255), anchor="mm")
    
    # Big Red X
    cx, cy = WIDTH // 2, by0 + 155
    x_size = 35
    draw.line([cx - x_size, cy - x_size, cx + x_size, cy + x_size], fill=(255, 60, 80), width=10)
    draw.line([cx + x_size, cy - x_size, cx - x_size, cy + x_size], fill=(255, 60, 80), width=10)
    draw.text((WIDTH // 2, 730), "HOLLYWOOD MYTH", font=get_font(24, True), fill=(255, 60, 80), anchor="mm")

def draw_scanner_target_metaphor(draw: ImageDraw.ImageDraw, progress: float, color: tuple):
    cx, cy = WIDTH // 2, 540
    r1, r2, r3 = 50, 100, 150
    draw.ellipse([cx - r1, cy - r1, cx + r1, cy + r1], outline=(50, 70, 95), width=2)
    draw.ellipse([cx - r2, cy - r2, cx + r2, cy + r2], outline=(60, 85, 120), width=2)
    draw.ellipse([cx - r3, cy - r3, cx + r3, cy + r3], outline=color, width=3)
    
    # Sweep line
    angle = progress * math.pi * 4
    ex = cx + int(r3 * math.cos(angle))
    ey = cy + int(r3 * math.sin(angle))
    draw.line([cx, cy, ex, ey], fill=color, width=3)
    
    # Found vulnerability blip
    draw.ellipse([cx + 60 - 8, cy - 50 - 8, cx + 60 + 8, cy - 50 + 8], fill=(255, 60, 80))
    draw.text((cx + 60, cy - 70), "PORT 80 [OPEN]", font=get_font(16, True), fill=(255, 60, 80), anchor="mm")
    draw.text((WIDTH // 2, 740), "AUTOMATED RECONNAISSANCE", font=get_font(22, True), fill=color, anchor="mm")

def render_frame(
    frame_idx: int,
    total_frames: int,
    current_scene: dict,
    scene_idx: int,
    total_scenes: int,
    scene_progress: float,
    global_progress: float,
    accent_rgb: tuple = (255, 184, 0)
) -> Image.Image:
    im = Image.new("RGB", (WIDTH, HEIGHT), (10, 14, 22))
    draw = ImageDraw.Draw(im)

    # 1. Subtle grid
    for y in range(0, HEIGHT, 60):
        draw.line([0, y, WIDTH, y], fill=(16, 20, 30), width=1)
    for x in range(0, WIDTH, 60):
        draw.line([x, 0, x, HEIGHT], fill=(16, 20, 30), width=1)

    # 2. Header
    series_badge = current_scene.get("badge", "ETHICAL HACKING FROM ZERO · DAY 1")
    draw.ellipse([80, 80, 92, 92], fill=(0, 230, 150))
    draw.text((110, 86), series_badge, font=get_font(20, True), fill=(180, 195, 220), anchor="lm")

    # 3. Main Title & Subtitle
    title = current_scene.get("title", "")
    subtitle = current_scene.get("subtitle", current_scene.get("keyphrase", ""))
    draw.text((WIDTH // 2, 175), title, font=get_font(40, True), fill=(255, 255, 255), anchor="mm")
    draw.text((WIDTH // 2, 225), subtitle, font=get_font(24, True), fill=accent_rgb, anchor="mm")

    # 4. Viewport with Corner Brackets
    vx0, vy0, vx1, vy1 = 80, 300, WIDTH - 80, 820
    draw_corner_brackets(draw, vx0, vy0, vx1, vy1, color=accent_rgb, length=30, width=4)

    meta = current_scene.get("metaphor", "network").lower()
    if "door" in meta or "port" in meta:
        if scene_idx % 2 == 0:
            draw_door_ports_metaphor(draw, scene_progress, accent_rgb)
        else:
            draw_single_door_metaphor(draw, scene_progress, accent_rgb)
    elif "shield" in meta or "firewall" in meta:
        draw_shield_firewall_metaphor(draw, scene_progress, accent_rgb)
    elif "myth" in meta or "wrong" in meta or "fake" in meta:
        draw_myth_bust_metaphor(draw, scene_progress, accent_rgb)
    elif "scan" in meta or "target" in meta or "radar" in meta:
        draw_scanner_target_metaphor(draw, scene_progress, accent_rgb)
    else:
        draw_network_metaphor(draw, scene_progress, accent_rgb)

    # 5. Bottom Progress Dock
    dock_x0, dock_y0, dock_x1, dock_y1 = 60, 960, WIDTH - 60, 1180
    draw.rounded_rectangle([dock_x0, dock_y0, dock_x1, dock_y1], radius=24, fill=(14, 18, 28), outline=(40, 50, 75), width=2)
    
    # Dock header
    draw.text((dock_x0 + 30, dock_y0 + 35), "CONCEPTS LEARNED", font=get_font(18, True), fill=(130, 145, 175), anchor="lm")
    completed_str = f"{scene_idx + 1} / {total_scenes}"
    draw.text((dock_x1 - 30, dock_y0 + 35), completed_str, font=get_font(22, True), fill=accent_rgb, anchor="rm")

    # Concept Buttons
    btn_gap = 10
    total_gaps = (total_scenes - 1) * btn_gap
    available_w = (dock_x1 - dock_x0) - 40 - total_gaps
    btn_w = max(70, min(120, available_w // total_scenes))
    btn_h = 85
    start_btn_x = dock_x0 + 20
    
    for i in range(total_scenes):
        bx = start_btn_x + i * (btn_w + btn_gap)
        by = dock_y0 + 65
        name_tag = f"STEP {i+1}"
        if "scenes_names" in current_scene and i < len(current_scene["scenes_names"]):
            name_tag = current_scene["scenes_names"][i]
        elif i == 0: name_tag = "IP"
        elif i == 1: name_tag = "PORT"
        elif i == 2: name_tag = "PACKET"
        elif i == 3: name_tag = "FIREWALL"
        elif i == 4: name_tag = "SCANNER"

        if i < scene_idx:
            # Completed
            draw.rounded_rectangle([bx, by, bx + btn_w, by + btn_h], radius=14, fill=(18, 26, 36), outline=(0, 230, 130), width=3)
            draw.text((bx + btn_w//2, by + btn_h//2), f"✓ {name_tag}", font=get_font(14, True), fill=(0, 230, 130), anchor="mm")
        elif i == scene_idx:
            # Active
            draw.rounded_rectangle([bx, by, bx + btn_w, by + btn_h], radius=14, fill=(28, 36, 52), outline=accent_rgb, width=4)
            draw.text((bx + btn_w//2, by + btn_h//2), name_tag, font=get_font(15, True), fill=accent_rgb, anchor="mm")
        else:
            # Inactive
            draw.rounded_rectangle([bx, by, bx + btn_w, by + btn_h], radius=14, fill=(18, 22, 34), outline=(35, 45, 65), width=2)
            draw.text((bx + btn_w//2, by + btn_h//2), name_tag, font=get_font(14, True), fill=(90, 105, 130), anchor="mm")

    # Global bottom line
    draw.line([0, HEIGHT - 8, int(WIDTH * global_progress), HEIGHT - 8], fill=accent_rgb, width=8)

    return im
