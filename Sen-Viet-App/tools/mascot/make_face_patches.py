"""Sinh các mảnh ghép khuôn mặt cho chuyển động của cô Hương (chớp mắt, miệng nhép).

Sáu ảnh dáng đều sinh từ một mẫu đầu nên mắt, mũi, miệng nằm cùng toạ độ (ảnh 675x1097).
Mảnh mắt nhắm lấy từ dáng Chào; mảnh miệng lấy từ Chào (khép), Lắng nghe (mở nhỏ),
Đang nói (mở) và Vui mừng (cười rộng). Cạnh mảnh được làm mờ 5 px để hoà vào da.

Chạy:  python tools/mascot/make_face_patches.py   (cần Pillow)
Ghi vào android/app/src/main/res/drawable-nodpi/mascot_{blink_left,blink_right,mouth_*}.webp
và ghi ảnh xem thử vào thư mục tạm nếu đặt biến PREVIEW_DIR.
"""
import os
import sys

from PIL import Image, ImageChops, ImageFilter

RES = os.path.join(os.path.dirname(__file__), "..", "..", "android", "app", "src", "main", "res", "drawable-nodpi")
POSE_SIZE = (675, 1097)

# (trái, trên, phải, dưới) theo toạ độ ảnh dáng
EYE_LEFT = (195, 303, 305, 386)
EYE_RIGHT = (380, 303, 482, 386)
MOUTH = (288, 396, 388, 458)
FEATHER = 5


def load(name: str) -> Image.Image:
    im = Image.open(os.path.join(RES, f"mascot_{name}.webp")).convert("RGBA")
    assert im.size == POSE_SIZE, (name, im.size)
    return im


def feathered_patch(src: Image.Image, box: tuple[int, int, int, int]) -> Image.Image:
    """Cắt vùng `box` từ `src`, nhân alpha với mặt nạ mờ cạnh."""
    patch = src.crop(box)
    w, h = patch.size
    mask = Image.new("L", (w, h), 0)
    mask.paste(255, (FEATHER, FEATHER, w - FEATHER, h - FEATHER))
    mask = mask.filter(ImageFilter.GaussianBlur(FEATHER / 2))
    patch.putalpha(ImageChops.multiply(patch.getchannel("A"), mask))
    return patch


def save(patch: Image.Image, name: str) -> None:
    path = os.path.join(RES, f"mascot_{name}.webp")
    patch.save(path, "WEBP", quality=92, method=6, lossless=False)
    print(name, patch.size, os.path.getsize(path), "bytes")


def main() -> None:
    greet, listen, speak, happy = load("greet"), load("listen"), load("speak"), load("happy")
    save(feathered_patch(greet, EYE_LEFT), "blink_left")
    save(feathered_patch(greet, EYE_RIGHT), "blink_right")
    save(feathered_patch(greet, MOUTH), "mouth_closed")
    save(feathered_patch(listen, MOUTH), "mouth_small")
    save(feathered_patch(speak, MOUTH), "mouth_open")
    save(feathered_patch(happy, MOUTH), "mouth_wide")

    preview = os.environ.get("PREVIEW_DIR")
    if preview:
        os.makedirs(preview, exist_ok=True)
        bgcol = (200, 230, 215, 255)

        def flat(im: Image.Image) -> Image.Image:
            bg = Image.new("RGBA", im.size, bgcol)
            bg.alpha_composite(im)
            return bg

        def face(im: Image.Image) -> Image.Image:
            return flat(im).crop((150, 250, 560, 470)).convert("RGB")

        def blinked(name: str) -> Image.Image:
            im = load(name)
            for box, pname in ((EYE_LEFT, "blink_left"), (EYE_RIGHT, "blink_right")):
                p = Image.open(os.path.join(RES, f"mascot_{pname}.webp")).convert("RGBA")
                im.alpha_composite(p, (box[0], box[1]))
            return im

        def mouthed(level: str) -> Image.Image:
            im = load("speak")
            p = Image.open(os.path.join(RES, f"mascot_mouth_{level}.webp")).convert("RGBA")
            im.alpha_composite(p, (MOUTH[0], MOUTH[1]))
            return im

        tiles = [face(load(n)) for n in ("listen", "think", "speak", "sorry")]
        tiles += [face(blinked(n)) for n in ("listen", "think", "speak", "sorry")]
        w, h = tiles[0].size
        sheet = Image.new("RGB", (w * 4, h * 2))
        for i, t in enumerate(tiles):
            sheet.paste(t, ((i % 4) * w, (i // 4) * h))
        sheet.save(os.path.join(preview, "blink_sheet.png"))
        mt = [face(mouthed(l)) for l in ("closed", "small", "open", "wide")]
        sheet2 = Image.new("RGB", (w * 4, h))
        for i, t in enumerate(mt):
            sheet2.paste(t, (i * w, 0))
        sheet2.save(os.path.join(preview, "mouth_sheet.png"))
        print("preview ->", preview)


if __name__ == "__main__":
    main()
