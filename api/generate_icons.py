"""Generate PWA icons for Golf Swing Analyzer"""
import os
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    print("Pillow not installed. Run: pip install Pillow")
    exit(1)

def create_icon(size, output_path):
    """Create a simple golf-themed icon."""
    # Create image with dark background
    img = Image.new('RGBA', (size, size), (15, 15, 26, 255))
    draw = ImageDraw.Draw(img)

    # Draw a circle (golf ball representation)
    padding = size // 6
    circle_bbox = [padding, padding, size - padding, size - padding]
    draw.ellipse(circle_bbox, fill=(0, 212, 170, 255))

    # Draw a simple "G" in the center
    try:
        # Try to use a system font
        font_size = size // 2
        font = ImageFont.truetype("arial.ttf", font_size)
    except:
        # Fallback to default
        font = ImageFont.load_default()

    text = "G"
    # Get text bounding box
    bbox = draw.textbbox((0, 0), text, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]

    x = (size - text_width) // 2
    y = (size - text_height) // 2 - bbox[1]

    draw.text((x, y), text, fill=(0, 0, 0, 255), font=font)

    # Save
    img.save(output_path, 'PNG')
    print(f"Created: {output_path}")

if __name__ == "__main__":
    static_dir = Path(__file__).parent / "static"
    static_dir.mkdir(exist_ok=True)

    create_icon(192, static_dir / "icon-192.png")
    create_icon(512, static_dir / "icon-512.png")

    print("Icons generated successfully!")
