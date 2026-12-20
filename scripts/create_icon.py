from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
destination = ROOT / "assets" / "jarvis.ico"
destination.parent.mkdir(parents=True, exist_ok=True)

image = Image.new("RGBA", (256, 256), "#09111f")
draw = ImageDraw.Draw(image)
draw.rounded_rectangle((12, 12, 244, 244), radius=54, fill="#102238", outline="#23b5a8", width=10)
try:
    font = ImageFont.truetype("segoeui.ttf", 172)
except OSError:
    font = ImageFont.load_default()
draw.text((69, 24), "J", font=font, fill="#73e0d1", stroke_width=2, stroke_fill="#0e786f")
image.save(destination, format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
