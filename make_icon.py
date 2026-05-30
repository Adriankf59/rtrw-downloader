"""
Buat app.ico sederhana menggunakan Pillow.
Format ICO berisi 4 ukuran: 16x16, 32x32, 48x48, 256x256.
"""
from PIL import Image, ImageDraw, ImageFont
import os

SIZES = [16, 32, 48, 256]
OUT   = os.path.join(os.path.dirname(__file__), "app.ico")

def make_frame(size: int) -> Image.Image:
    img  = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Lingkaran latar biru navy
    pad = max(1, size // 16)
    draw.ellipse([pad, pad, size - pad, size - pad], fill=(26, 58, 92, 255))

    # Huruf "R" putih di tengah
    font_size = max(6, int(size * 0.55))
    try:
        font = ImageFont.truetype("arial.ttf", font_size)
    except OSError:
        font = ImageFont.load_default()

    text = "R"
    bbox = draw.textbbox((0, 0), text, font=font)
    tw   = bbox[2] - bbox[0]
    th   = bbox[3] - bbox[1]
    tx   = (size - tw) // 2 - bbox[0]
    ty   = (size - th) // 2 - bbox[1]
    draw.text((tx, ty), text, fill=(255, 255, 255, 255), font=font)

    return img


images = [make_frame(s) for s in SIZES]
images[0].save(OUT, format="ICO", sizes=[(s, s) for s in SIZES],
               append_images=images[1:])
print(f"Icon dibuat: {OUT}")
