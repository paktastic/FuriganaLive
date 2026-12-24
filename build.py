"""Builds dist/FuriganaLive/FuriganaLive.exe, checks that it can read, and zips it. Run it through build.bat."""
import importlib.metadata
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from furigana_overlay import __version__

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "build"
APP = ROOT / "dist" / "FuriganaLive"

# Only used to build, so not part of the app.
BUILD_ONLY = {"altgraph", "pefile", "pywin32-ctypes", "pyinstaller-hooks-contrib", "setuptools", "sympy", "mpmath"}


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
    for name in ("tkinter", "torch", "sympy", "mpmath", "setuptools"):
        command += ["--exclude-module", name]
    subprocess.run([str(part) for part in [*command, ROOT / "furigana_overlay" / "__main__.py"]], check=True)


def trim():
    """Remove parts the app never uses: OpenCV's video decoder and Qt's software 3D renderer."""
    for pattern in ("opencv_videoio_ffmpeg*.dll", "opengl32sw.dll"):
        for file in (APP / "_internal").rglob(pattern):
            file.unlink()


def add_notices():
    """Put our license and those of everything bundled next to the exe."""
    target = APP / "licenses"
    target.mkdir()
    shutil.copy(ROOT / "LICENSE", APP / "LICENSE.txt")
    for file in (ROOT / "licenses").iterdir():
        shutil.copy(file, target)
    shutil.copy(Path(sys.base_prefix) / "LICENSE.txt", target / "Python.txt")

    rows = []
    for package in sorted(importlib.metadata.distributions(), key=lambda d: d.metadata["Name"].lower()):
        info, name = package.metadata, package.metadata["Name"]
        if name.lower() in BUILD_ONLY:
            continue
        kinds = [c.split("::")[-1].strip() for c in info.get_all("Classifier", []) if c.startswith("License")]
        kind = info.get("License-Expression") or ", ".join(kinds) or (info.get("License") or "see its file").splitlines()[0]
        texts = [f for f in package.files or [] if f.suffix not in (".py", ".pyc")
                 and any(word in f.name.lower() for word in ("licen", "copying", "notice"))]
        if not texts:
            sys.exit(f"No license text found for {name}")
        for number, text in enumerate(texts, 1):
            suffix = f"-{number}" if len(texts) > 1 else ""
            shutil.copy(text.locate(), target / f"{name}{suffix}.txt")
        rows.append(f"{name} {package.version}: {kind}")
    (APP / "THIRD_PARTY_NOTICES.txt").write_text(NOTICES + "\n".join(rows) + "\n", "utf-8")


def make_zip():
    target = ROOT / "dist" / f"FuriganaLive-{__version__}-windows.zip"
    target.unlink(missing_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for file in sorted(APP.rglob("*")):
            if file.is_file():
                archive.write(file, file.relative_to(APP.parent))
    print(f"Zip: {target} ({target.stat().st_size / 1e6:.0f} MB)")


NOTICES = """\
Furigana Live includes the software below. Each part belongs to its authors and is used under its own license.
The full texts are in the "licenses" folder.

Qt and PySide6 (windows and drawing)
  Used under the GNU LGPL version 3, see LGPL-3.0.txt and GPL-3.0.txt. The source code is at
  https://download.qt.io/official_releases/QtForPython/ and https://download.qt.io/official_releases/qt/
  Qt is included as separate DLL files in _internal\\PySide6, which you may replace with your own build.
PP-OCRv6 models (text recognition)
  Copyright Baidu / the PaddleOCR authors, Apache License 2.0. Distributed with RapidOCR.
UniDic (dictionary)
  Copyright (c) 2011-2017, The UniDic Consortium. Used under the BSD License, see the unidic-lite files.
MeCab (word splitting)
  Used under the BSD License, see the fugashi files.
DirectML and the Visual C++ runtime
  Copyright Microsoft Corporation, distributed under Microsoft's own license terms.
Python
  Python Software Foundation License, see Python.txt.

All packages:

"""


def check():
    """Let the finished exe read a picture."""
    picture, output = WORK / "check.png", WORK / "check.json"
    image = Image.new("RGB", (900, 120), "white")
    font = ImageFont.truetype("C:/Windows/Fonts/YuGothM.ttc", 36)
    ImageDraw.Draw(image).text((30, 35), "今日は日本語を勉強しました。", font=font, fill="black")
    image.save(picture)
    output.unlink(missing_ok=True)
    exe = APP / "FuriganaLive.exe"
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
    trim()
    add_notices()
    check()
    make_zip()
