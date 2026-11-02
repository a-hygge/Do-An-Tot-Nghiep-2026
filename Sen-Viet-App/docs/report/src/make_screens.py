"""Ghép ảnh chụp màn hình app và ảnh nhân vật thành các hình có chú thích cho báo cáo."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

SHOTS = Path(sys.argv[1])
RES = Path(sys.argv[2])
OUT = Path(sys.argv[3])
OUT.mkdir(parents=True, exist_ok=True)
FONT = "C:/Windows/Fonts/arial.ttf"
FONT_B = "C:/Windows/Fonts/arialbd.ttf"
TEXT = (36, 68, 59)
MUTED = (126, 158, 147)
STATUS_BAR = 100  # px phía trên là thanh trạng thái của máy (có biểu tượng thông báo cá nhân)


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_B if bold else FONT, size)


def load_shot(name: str, crop_bottom: int | None = None, blur_email: bool = False) -> Image.Image:
    img = Image.open(SHOTS / f"{name}.png").convert("RGB")
    if blur_email:  # email thật của tài khoản: làm mờ trước khi cắt
        box = (260, 660, 820, 735)
        region = img.crop(box).filter(ImageFilter.GaussianBlur(14))
        img.paste(region, box)
    bottom = crop_bottom if crop_bottom else img.height
    return img.crop((0, STATUS_BAR, img.width, bottom))


def phone(img: Image.Image, width: int) -> Image.Image:
    """Thu nhỏ ảnh theo bề rộng, bo góc và kẻ viền mảnh."""
    h = round(img.height * width / img.width)
    img = img.resize((width, h), Image.LANCZOS)
    radius = max(12, width // 22)
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, img.width - 1, img.height - 1), radius=radius, fill=255)
    out = Image.new("RGBA", (img.width + 6, img.height + 6), (0, 0, 0, 0))
    border = Image.new("RGBA", out.size, (0, 0, 0, 0))
    ImageDraw.Draw(border).rounded_rectangle((0, 0, out.width - 1, out.height - 1), radius=radius + 3, fill=(168, 213, 198, 255))
    out = Image.alpha_composite(out, border)
    out.paste(img, (3, 3), mask)
    return out


def sheet(items: list[tuple[Image.Image, str]], name: str, phone_w: int, gap: int = 40, caption_h: int = 80) -> None:
    phones = [phone(im, phone_w) for im, _ in items]
    height = max(p.height for p in phones)
    width = len(phones) * phone_w + (len(phones) + 1) * gap + len(phones) * 6
    canvas = Image.new("RGB", (width, height + caption_h + gap), (255, 255, 255))
    draw = ImageDraw.Draw(canvas)
    x = gap
    for (_, caption), p in zip(items, phones):
        canvas.paste(p, (x, 10), p)
        lines = caption.split("\n")
        y = height + 28
        for i, line in enumerate(lines):
            f = font(30, bold=(i == 0))
            w = draw.textlength(line, font=f)
            draw.text((x + (p.width - w) / 2, y), line, font=f, fill=TEXT if i == 0 else MUTED)
            y += 38
        x += p.width + gap
    canvas.save(OUT / f"{name}.png")


def poses() -> None:
    names = [("listen", "Lắng nghe"), ("think", "Suy nghĩ"), ("speak", "Đang nói"), ("greet", "Chào"), ("happy", "Vui mừng"), ("sorry", "Ngại ngùng")]
    cell_w, cell_h = 330, 520
    canvas = Image.new("RGB", (cell_w * 6, cell_h + 70), (248, 251, 248))
    draw = ImageDraw.Draw(canvas)
    for i, (key, label) in enumerate(names):
        im = Image.open(RES / f"mascot_{key}.webp").convert("RGBA")
        scale = min((cell_w - 30) / im.width, (cell_h - 20) / im.height)
        im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
        x = i * cell_w + (cell_w - im.width) // 2
        canvas.paste(im, (x, 10), im)
        w = draw.textlength(label, font=font(30, True))
        draw.text((i * cell_w + (cell_w - w) / 2, cell_h + 15), label, font=font(30, True), fill=TEXT)
    canvas.save(OUT / "fig_poses.png")


if __name__ == "__main__":
    # màn Trò chuyện qua bốn trạng thái
    sheet(
        [
            (load_shot("raw_seq_1"), "Chào\nvừa kết nối"),
            (load_shot("raw_seq_2"), "Suy nghĩ\nđang tra cứu kiến thức"),
            (load_shot("raw_seq_4"), "Đang nói\ntranscript và sóng âm"),
            (load_shot("raw_seq_11"), "Lắng nghe\nsẵn sàng lượt tiếp theo"),
        ],
        "fig_screens_voice", phone_w=420,
    )
    # đăng nhập, đăng ký, hoàn thiện hồ sơ
    sheet(
        [
            (load_shot("raw_login", crop_bottom=2330), "Đăng nhập\nemail hoặc Google"),
            (load_shot("raw_register", crop_bottom=2330), "Đăng ký\nchọn năm sinh, giới tính"),
            (load_shot("raw_complete", crop_bottom=2330), "Làm quen nhé\nhồ sơ bắt buộc một lần"),
        ],
        "fig_screens_auth", phone_w=440,
    )
    # lịch sử và chi tiết (trích phần đầu danh sách)
    sheet(
        [
            (load_shot("raw_history"), "Lịch sử\nnhóm theo ngày"),
            (load_shot("raw_detail"), "Chi tiết cuộc trò chuyện\nlời bạn và lời bot"),
        ],
        "fig_screens_history", phone_w=480,
    )
    # tài khoản và sửa hồ sơ
    sheet(
        [
            (load_shot("raw_account", blur_email=True), "Tài khoản\nhồ sơ, giới thiệu, đăng xuất"),
            (load_shot("raw_profile_dialog"), "Sửa cách xưng hô\nbánh xe năm sinh, giới tính"),
        ],
        "fig_screens_account", phone_w=440,
    )
    poses()
    print("screens ok")
