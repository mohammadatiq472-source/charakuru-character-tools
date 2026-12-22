"""Compose the 10-view Step 3 Final Full-Outfit Verification Board (5x2 grid)."""
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

WS = Path(os.environ.get("COUTURE_WS", ".")).resolve()
STEP3_DIR = WS / "step3_skirt_final"
VIEWS_DIR = STEP3_DIR / "tmp_views"
OUT_JPG = STEP3_DIR / "verification_10view_board.jpg"

FONT_CANDIDATES = [
    os.environ.get("BOARD_FONT", ""),
    r"C:\Windows\Fonts\msyh.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def load_font(size: int):
    for fp in FONT_CANDIDATES:
        if fp and Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size)
            except OSError:
                pass
    return ImageFont.load_default()
PANELS = [
    ("full_front", "全身·正面 0°（+3.5%头身比/飘逸裙/鲸尾）"),
    ("full_45", "全身·斜侧 45°（蓝鲸尾侧探与飘逸廓形）"),
    ("full_side90", "全身·正侧 90°（侧脸/脖颈/细高跟/鲸尾）"),
    ("full_back", "全身·背面 180°（大白结/波浪裙/蓝鲸尾）"),
    ("macro_wuwa_bust", "微距·8K→2K 鸣潮柔粉肤色与心形托胸金链"),
    ("macro_apron_whale", "微距·自然微风波浪裙摆与蓝鲸荷叶围裙"),
    ("macro_back_bow", "微距·后腰大白结、长发净空与蓝鲸尾根"),
    ("pose_walk", "动态·走步迈腿（8 链软弹飘逸裙 + 鲸尾）"),
    ("pose_wave", "动态·高抬挥手 + happy（肤色统一与腋下）"),
    ("pose_turn", "动态·转身回眸 + blink_smile（整装灵动感）"),
]


def main():
    f_title = load_font(26)
    f_sub = load_font(18)
    cw, ch = 460, 566
    pad_x, pad_y, top_h, lbl_h = 16, 16, 66, 34
    W = 5 * cw + 6 * pad_x
    H = top_h + 2 * (ch + lbl_h) + 3 * pad_y

    canvas = Image.new("RGB", (W, H), (242, 245, 250))
    draw = ImageDraw.Draw(canvas)
    draw.text(
        (pad_x, 18),
        "Couture Procedural VRM · 套装 1 终版验收（4 合 1 精修：飘逸波浪裙 + 渐变蓝鲸尾 + 8K→2K 柔粉肤色 + 头放 3.5%）",
        fill=(24, 34, 54),
        font=f_title,
    )

    for idx, (key, label) in enumerate(PANELS):
        r, c = divmod(idx, 5)
        x = pad_x + c * (cw + pad_x)
        y = top_h + r * (ch + lbl_h + pad_y)
        draw.text((x + 4, y + 6), label, fill=(40, 52, 74), font=f_sub)
        im = Image.open(VIEWS_DIR / f"{key}.png").convert("RGB").resize((cw, ch), Image.Resampling.LANCZOS)
        canvas.paste(im, (x, y + lbl_h))

    canvas.save(OUT_JPG, quality=93, optimize=True)
    print(f"Composed Step 3 final 10-view board: {OUT_JPG} ({OUT_JPG.stat().st_size:,} B)")


if __name__ == "__main__":
    main()
