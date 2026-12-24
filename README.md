# Furigana Live

Shows furigana over any kanji on your screen, live: web pages, images, games, videos, manga.
Everything runs on your PC. No screenshots leave it.

## Download and start

You need Windows 10 (version 2004 or later) or Windows 11, 64-bit.

1. Download `FuriganaLive-...-windows.zip` from the
   [Releases page](https://github.com/paktastic/FuriganaLive/releases).
2. Right-click the zip and choose **Extract All**. The app does not run from inside the zip.
3. Open `FuriganaLive.exe`.

Windows may show "Windows protected your PC", because the app is not signed by a registered publisher. If you downloaded
it from the page above, choose **More info**, then **Run anyway**.

The settings open the first time. After that the app starts as a ふ button on the taskbar: click it for the settings, or
right-click it and choose "Close window" to exit. Closing the settings window also exits; use Minimize to keep the app
running. Turn on "Show in the Start menu" in the settings to find it like any other app.

The exe needs the `_internal` folder beside it, so move the whole folder, not just the exe. After moving it, turn the
Start menu and "Start with Windows" boxes off and on again. To uninstall, turn those two off, then delete the folder and
`%USERPROFILE%\.furigana-overlay`.
| Shortcut | Does |
| --- | --- |
| Ctrl+Alt+F | Show or hide the furigana |
| Ctrl+Alt+R | Drag a box around the part to read (faster, less clutter) |
| Ctrl+Alt+A | Read the whole monitor the mouse is on |
| Ctrl+Alt+Q | Quit |

The shortcuts can be changed in the settings. Clicks go straight through the overlay.

## Good to know

- Games must run in **borderless** or windowed mode. Exclusive fullscreen hides every overlay.
- The furigana is hidden from screen capture so that the app does not read itself. It will not appear in screenshots,
  recordings or screen shares either.
- Names and rare words can get a wrong reading. Add corrections to `OVERRIDES` in `furigana_overlay/readings.py`,
  then build again.
- Icons can look like kanji: a speaker is read as 小, a grid as 田. The "Icon filter" setting skips kanji that stand
  alone. Turn it off if you need furigana on single-kanji labels such as 駅.
- Katakana that look like kanji (ニ and 二, カ and 力, ロ and 口) are told apart by the letters around them. Very short
  words such as カニ can still be mistaken.
- A word split over two lines is read as two words.
- If reading is slow, choose the other graphics card under "Run on".
- Settings and the error log are in `%USERPROFILE%\.furigana-overlay`.

## Working on the code

- `start.bat` runs the app from the source. It sets up Python on the first run and needs
  [uv](https://docs.astral.sh/uv/) and an internet connection for that.
- `build.bat` builds `dist\FuriganaLive\FuriganaLive.exe`, checks that it can read a test picture, and zips it.
- Tests: `%USERPROFILE%\.furigana-overlay\venv\Scripts\python.exe -X utf8 -m unittest`

| File in `furigana_overlay` | Does |
| --- | --- |
| `__main__.py` | Connects everything; tray icon |
| `worker.py` | Captures the screen and reads it when it changes |
| `pipeline.py` | Finds the text with RapidOCR (PP-OCRv6) |
| `readings.py` | Gets the readings with MeCab and the UniDic dictionary |
| `overlay.py` | Draws the furigana, the region picker and the icon |
| `settings.py`, `settings_window.py` | Saved settings and their window |
| `hotkeys.py` | System-wide shortcuts |

## License

The code is under the [MIT License](LICENSE). The download also contains other people's software, such as Qt (LGPL), the
PP-OCRv6 models (Apache 2.0) and the UniDic dictionary (BSD). Their licenses are in `THIRD_PARTY_NOTICES.txt` and the
`licenses` folder of the download.
