"""Builds dist/FuriganaLive/FuriganaLive.exe and checks that it can read. Run it through build.bat."""
import json
import os
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "build"


def make_icon():
    os.environ["QT_QPA_PLATFORM"] = "windows"
    from PySide6.QtWidgets import QApplication
    from furigana_overlay.overlay import make_icon as draw
    app = QApplication([])
    draw().pixmap(64, 64).save(str(WORK / "icon.png"))
    app.quit()
    Image.open(WORK / "icon.png").save(WORK / "icon.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])


def package():
    command = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--log-level", "ERROR",
               "--name", "FuriganaLive", "--icon", WORK / "icon.ico", "--paths", ROOT,
               "--distpath", ROOT / "dist", "--workpath", WORK, "--specpath", WORK]
    for name in ("rapidocr", "unidic_lite", "fugashi", "onnxruntime"):
        command += ["--collect-all", name]
    for name in ("tkinter", "torch", "sympy", "mpmath"):
        command += ["--exclude-module", name]
    subprocess.run([str(part) for part in [*command, ROOT / "furigana_overlay" / "__main__.py"]], check=True)


def check():
    """Let the finished exe read a picture."""
    picture, output = WORK / "check.png", WORK / "check.json"
    image = Image.new("RGB", (900, 120), "white")
    font = ImageFont.truetype("C:/Windows/Fonts/YuGothM.ttc", 36)
    ImageDraw.Draw(image).text((30, 35), "今日は日本語を勉強しました。", font=font, fill="black")
    image.save(picture)
    output.unlink(missing_ok=True)
    exe = ROOT / "dist" / "FuriganaLive" / "FuriganaLive.exe"
    subprocess.run([str(exe), "--self-test", str(picture), str(output)], check=True, timeout=60)
    result = json.loads(output.read_text("utf-8"))
    print("Check:", result)
    if ["今日", "きょう"] not in result["labels"] or ["勉強", "べんきょう"] not in result["labels"]:
        sys.exit("The exe was built but did not read the test picture correctly.")
    print(f"Done: {exe}")


if __name__ == "__main__":
    WORK.mkdir(exist_ok=True)
    make_icon()
    package()
    check()
