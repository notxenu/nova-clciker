from PIL import Image, ImageDraw, ImageFont

size = 256
image = Image.new("RGBA", (size, size), (10, 15, 13, 255))
draw = ImageDraw.Draw(image)
draw.rounded_rectangle((14, 14, 242, 242), radius=52, fill=(164, 255, 79, 255))
try:
    font = ImageFont.truetype("arialbd.ttf", 154)
except OSError:
    font = ImageFont.load_default()
box = draw.textbbox((0, 0), "N", font=font, stroke_width=0)
w, h = box[2] - box[0], box[3] - box[1]
draw.text(((size - w) / 2 - box[0], (size - h) / 2 - box[1] - 4), "N", font=font, fill=(12, 20, 8, 255))
image.save("nova_click.ico", format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (32, 32), (16, 16)])
print("Created nova_click.ico")
