#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🩵 Cute handmade Linux — 完全 根こそぎ解析ツール Ver.4.0.3 (完全 Python ・ 完全 GTK 版)
💖 ODAME × Claude 共同制作 (odame と Claude の 共同作品) 💖

ISO・ディスク・圧縮ファイル・.deb を 読み取り専用で 調べ、くわしい ログ (.log と .html) を 残します。
ファイルマネージャーから直接起動する場合は、ファイルの実行権限を有効にしてください。
ダイアログの初期表示場所は起動時のカレントディレクトリです。

起動:  python3 完全根こそぎログ_V4.0.3.py   (または 実行権限を 付けて ダブルクリック)

安全設計:
- 物理ディスク全体を展開先として自動マウントしません。
- 保存先はユーザーが選択したフォルダです。
- sudo は必要なマウント処理などにだけ使います。
- 展開先に既存ファイルがある場合は上書きせず、新しい名前を選びます。
- 展開したファイルは、実行したユーザーの所有物にします（rootのままにしません）。
- シンボリックリンクはリンクとして記録し、リンク先をハッシュしません。

🆕 Ver.4.0.3: GitHub に 出す 形 (コメントの 名前を「ご本人」に・動きは 同じ)
🆕 Ver.4.0.2 で 変わった こと
- 🔤 文字の 設定も 1 枚の 窓に: 大きさ (数字)・字体 (えらぶ 欄) を その場で 決めて「決定」で メニューに 戻るよ
  (前は 決定 しても 文字の 設定の 一覧に 戻されて メニューに 行けなかった)

🆕 Ver.4.0.1 で 変わった こと
- 📁 保存先の 設定を 1 枚の 窓に: 🧹 ログ以外を 消す・🌐 html は レ点で その場で 切りかえ。決定 で 覚えて メニューに 戻るよ
  (前は 1 行 えらんで 決定 → 切りかえて また 同じ 画面 だった)

🆕 Ver.4.0 で 変わった こと
- 完全 Python: 前の bash の 入り口 (root の 確認・GTK の 部品の 自動インストール) も Python に したよ
- 完全 GTK: ダイアログは ぜんぶ この ファイルの 中の GTK で 出すよ (別の ダイアログ係 も zenity も 使わない)
- 解析中は「作業ダイアログ」1 つ: 今の 作業を 大きく はっきり・ゲージ (%)・⏹️ 止める
  途中の あいさつ と「待っててね」は 出さないよ
- 👀 ようすの 窓 (流れる 文) は メニューで 出す / 出さない を えらべるよ (はじめは 出さない)
- 🎨 色は cute-USB-write と 同じ 10 色の パステル (前の 色の 設定も そのまま 読めるよ)
- 📐 窓の 大きさは ノートパソコン (1366×768) が 基準。画面の 使える 広さの 92% より 大きく ならないよ
- 🖱️ Nemo には Python の まま 入れるよ (前の nekosogi.sh は 入れ直す 時に 片付けるよ)
"""

import os
import sys
import json
import stat
import shutil
import hashlib
import tempfile
import subprocess
import pwd
import grp
import platform
import threading
import signal      # ⏹️ [Ver.3.4] 停止ボタン (道具を 止める)
import time
import atexit
import re          # 🐛 7z/RAR/CAB の 一覧を 読む所で 使っているのに 読みこんでいなかった
import struct      # 🔬 MBR / GPT / ISO の 中身を バイトから 読むため
import uuid        # 🔬 GPT の GUID を 読むため
import heapq       # 📊 大きい ファイル TOP などを 速く 集めるため
import zlib        # 🔬 GPT の CRC (こわれていないか) を 確かめるため
import html as htmlmod   # 🌐 HTML 版 レポートを 作るため
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime


# ==============================================================================
# 🚪 はじめの 準備 [Ver.4.0] (前の bash の 入り口の 仕事を Python で)
#    ① root (sudo) で 起動されたら お知らせして 終わる (画面は ふつうの ユーザーで 出すため)
#    ② GTK (python3-gi) が 使える python を さがす。この python で 使えない 時は 使える python で 起動し直す
#    ③ どの python にも 無い 時は 道具を 入れる (pkexec か sudo・入れたら 起動し直す)
# ==============================================================================
NEKOSOGI_SELF = os.path.realpath(sys.argv[0] if sys.argv and sys.argv[0] else __file__)
os.environ["NEKOSOGI_SELF"] = NEKOSOGI_SELF      # Nemo に 入れる 時に 自分を コピーする ため


def _has_gtk(py):
    """その python で GTK が 読めるか"""
    try:
        return subprocess.run([py, "-c", "import gi; gi.require_version('Gtk', '3.0'); from gi.repository import Gtk"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _gtk_python():
    """GTK が 使える python を さがす (いまの python → /usr/bin/python3 → python3.x)"""
    try:
        import gi                           # noqa: F401
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk       # noqa: F401
        return sys.executable
    except (ImportError, ValueError):
        pass
    cands = ["/usr/bin/python3"] + [f"/usr/bin/python3.{n}" for n in range(14, 7, -1)]
    for c in cands:
        if os.path.exists(c) and os.path.realpath(c) != os.path.realpath(sys.executable) and _has_gtk(c):
            return c
    return None


def _bootstrap():
    if os.geteuid() == 0:
        msg = "最初から sudo / root で 起動しないでね。ふつうの ユーザーで 起動してね ♡"
        print(f"\033[38;2;255;95;120m  ❤️  ✗ {msg}\033[0m", file=sys.stderr)
        py = _gtk_python()
        if py and (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
            subprocess.run([py, "-c",
                            "import gi; gi.require_version('Gtk', '3.0'); from gi.repository import Gtk\n"
                            "d = Gtk.MessageDialog(message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.OK,"
                            f" title='根こそぎ解析ツール', text={msg!r})\nd.run()"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        sys.exit(1)
    py = _gtk_python()
    if py == sys.executable:
        return
    if py and not os.environ.get("NEKOSOGI_REEXEC"):
        os.environ["NEKOSOGI_REEXEC"] = "1"         # 起動し直しは 1 回 だけ (ぐるぐる しない ように)
        os.execv(py, [py, NEKOSOGI_SELF, *sys.argv[1:]])
    # ③ GTK が どこにも 無い → 道具を 入れる
    print("\033[38;2;255;140;190m  🌸 GTK の 部品 (python3-gi gir1.2-gtk-3.0) を 入れるよ\033[0m", flush=True)
    pkgs = "python3-gi gir1.2-gtk-3.0"
    sh = f"apt-get update -q && DEBIAN_FRONTEND=noninteractive apt-get install -y -q --no-install-recommends {pkgs}"
    if not shutil.which("apt-get"):
        print("  ❤️  ✗ apt-get が 無いので 入れられないよ。python3-gi と gtk3 を 入れてね", file=sys.stderr)
        sys.exit(1)
    if sys.stdin.isatty():
        rc = subprocess.run(["sudo", "sh", "-c", sh]).returncode
    elif shutil.which("pkexec"):
        rc = subprocess.run(["pkexec", "sh", "-c", sh]).returncode
    else:
        rc = 1
    if rc != 0 or os.environ.get("NEKOSOGI_REEXEC") == "2":
        print("  ❤️  ✗ GTK の 部品を 入れられなかったよ (sudo apt install python3-gi gir1.2-gtk-3.0)", file=sys.stderr)
        sys.exit(1)
    os.environ["NEKOSOGI_REEXEC"] = "2"
    py = "/usr/bin/python3" if os.path.exists("/usr/bin/python3") else sys.executable
    os.execv(py, [py, NEKOSOGI_SELF, *sys.argv[1:]])


_bootstrap()




# ==============================================================================
# 🌸 バージョンと 共同制作の 表示
# ==============================================================================
VERSION = "Ver.4.0.3"
CREDIT = "💖 ODAME × Claude 共同制作 💖"

# 🗂️ ログフォルダーに残すログの数。新しい順にこの数だけ残し、古いものは自動で消す。0 で自動削除しない。
#    (今回 作った ログは 数に 関係なく 必ず 残すよ)
LOG_KEEP_COUNT = 5

# 🧹 このツールが 作った 一時フォルダ (終わる時に まとめて お掃除するよ)
TEMP_DIRS = []

# 📝 今回の 実行で 作った ログ (古いログの 整理で 消さないように 覚えておく)
CURRENT_RUN_LOGS = set()

# 📁 ログフォルダーの名前 (ISO・ディスク・圧縮ファイル・debパッケージ ぜんぶの ログを ここに 入れるよ)
LOG_DIR_NAME = "根こそぎ解析/ログ"     # 表示用 (本当の 場所は 保存先の 設定で 決まるよ)


# ╭──────────────────────────────────────────────╮
# │       🩵 パステルカラーのターミナル表示 🩵    │
# ╰──────────────────────────────────────────────╯

class C:
    PINK     = "\033[38;2;255;140;190m"
    PEACH    = "\033[38;2;255;190;150m"
    YELLOW   = "\033[38;2;255;210;90m"
    MINT     = "\033[38;2;110;215;160m"
    BABYBLUE = "\033[38;2;110;180;255m"
    LAVENDER = "\033[38;2;175;145;255m"
    WHITE    = "\033[38;2;245;248;255m"
    GRAY     = "\033[38;2;185;195;210m"
    RED      = "\033[38;2;255;95;120m"
    RESET    = "\033[0m"


# ==============================================================================
# 🪟 画面の 部品 [Ver.4.0] ぜんぶ この ファイルの 中の GTK (別の ダイアログ係も zenity も 使わない)
#    ・画面 (GTK) は 専用の 流れ (GTK スレッド) で 動くよ。解析は いつもの 流れで 動いて、
#      画面に「この 窓を 出して」と お願いして 答えを 待つよ (解析中も 画面が 固まらない)
#    ・前の zenity と 同じ 書き方 (_zen(["--list", ...])) で 呼べるよ (根こそぎの 中は そのまま)
#    ・解析中は「作業ダイアログ」1 つ: 今の 作業 (大きく はっきり)・ゲージ (%)・⏹️ 止める
#      途中の あいさつは 出さないよ。ようすの 窓 (流れる 文) は 設定で 出す / 出さない (はじめは 出さない)
#    ・窓の 大きさは ノートパソコン (1366×768) が 基準。画面の 使える 広さの 92% より 大きく ならないよ
#    ・odameとClaudeの共同作品
# ==============================================================================
import gi                                   # noqa: E402
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk, Pango  # noqa: E402

SCREEN_FIT = 0.92           # 画面の 使える 広さの 92% まで
ZENITY = "gtk" if Gdk.Display.get_default() is not None else None   # 画面が 使える しるし (前の 名前の まま)
ZEN_ENV = None
ICON_PATH = None
_LOG_PROC = None            # 前の 名前の まま (ようすの 窓が 開いて いる 時は 窓の 部品)
THEME_NAME = "CuteHandmadePastel"

KINDS = ("question", "info", "warning", "error", "entry", "password", "list", "file-selection",
         "progress", "text-info")
FLAGS = ("checklist", "radiolist", "directory", "hide-text", "no-cancel", "auto-close", "auto-scroll",
         "pulsate", "no-markup", "multiple")
VALUES = ("title", "text", "width", "height", "window-icon", "ok-label", "cancel-label", "column",
          "hide-column", "print-column", "separator", "filename", "file-filter", "percentage", "font",
          "timeout", "entry-text")


def parse(argv):
    """前の zenity と 同じ 書き方の 引数を 読む"""
    o = {"kind": None, "column": [], "file-filter": [], "rows": []}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a.startswith("--"):
            name, eq, val = a[2:].partition("=")
            if name in KINDS:
                o["kind"] = name
            elif name in FLAGS:
                o[name] = True
            elif name in VALUES:
                if not eq:
                    i += 1
                    val = argv[i] if i < len(argv) else ""
                if name in ("column", "file-filter"):
                    o[name].append(val)
                else:
                    o[name] = val
        else:
            o["rows"].append(a)
        i += 1
    return o


def to_int(v, d):
    try:
        return int(v)
    except (TypeError, ValueError):
        return d


# ------------------------------------------------------------------------------
# 🧵 GTK スレッド と お願いの 係
# ------------------------------------------------------------------------------
_GTK_THREAD = None
_GTK_READY = threading.Event()


def _gtk_loop():
    _apply_css()
    _GTK_READY.set()
    Gtk.main()


def _start_gtk():
    global _GTK_THREAD
    if _GTK_THREAD is None and ZENITY:
        _GTK_THREAD = threading.Thread(target=_gtk_loop, name="gtk", daemon=True)
        _GTK_THREAD.start()
        _GTK_READY.wait(20)


def ui(fn, *a, **k):
    """解析の 流れから 画面に お願いして、終わるまで 待つ (画面の 流れの 中なら そのまま 動かす)"""
    if threading.current_thread() is _GTK_THREAD:
        return fn(*a, **k)
    _start_gtk()
    if _GTK_THREAD is None:
        raise RuntimeError("画面 (GTK) が 使えないよ")
    ev = threading.Event()
    box = {}

    def run():
        try:
            box["r"] = fn(*a, **k)
        except BaseException as e:          # noqa: BLE001 (お願いした 方に 返す)
            box["e"] = e
        ev.set()
        return False
    GLib.idle_add(run)
    while not ev.wait(0.2):                 # Ctrl+C (止める) も 受けとれる ように 少しずつ 待つ
        pass
    if "e" in box:
        raise box["e"]
    return box.get("r")


def ui_later(fn, *a):
    """待たずに 画面を 書きかえる (作業ダイアログの 文字・ゲージ)"""
    if _GTK_THREAD is None:
        return
    GLib.idle_add(lambda: (fn(*a), False)[1])


# ------------------------------------------------------------------------------
# 🎨 色 (10 色の パステル・cute-USB-write と 同じ)
#    背景・文字・入力欄・えらんだ 色・マウスを のせた 色・枠   文字は どれも 濃い 色で 読みやすく
# ------------------------------------------------------------------------------
PALETTES = {
    "sakura":   {"label": "🌸 さくら（ピンク）", "c": ("#ffeaf2", "#43182b", "#fffafd", "#ea86b0", "#ffd6e6", "#d0538a")},
    "blue":     {"label": "🩵 スカイブルー（水色）", "c": ("#e3f2ff", "#0f2c45", "#fbfdff", "#6cb6f3", "#cbe6ff", "#3e8fd0")},
    "lavender": {"label": "💜 ラベンダー（むらさき）", "c": ("#efe9ff", "#22163f", "#fffaff", "#9d80ea", "#ddd0ff", "#7a5fd0")},
    "mint":     {"label": "🍃 ミント（みどり）", "c": ("#e4f7f0", "#0f362c", "#fbfffd", "#5fc3a3", "#c9eee1", "#2f9478")},
    "cream":    {"label": "🍮 クリーム（きいろ）", "c": ("#fff4dc", "#3a2f16", "#fffdf7", "#ddb24c", "#f6e2b4", "#b78a1c")},
    "peach":    {"label": "🍑 ピーチ（オレンジ系）", "c": ("#ffebdf", "#44210f", "#fffaf6", "#f09a68", "#ffd6bd", "#d26a35")},
    "soda":     {"label": "🫧 ソーダ（すっきり水色）", "c": ("#e1f8f8", "#0e3438", "#fafefe", "#4fc3c8", "#c3eff0", "#22979c")},
    "wakaba":   {"label": "🌱 わかば（黄緑）", "c": ("#ecf7de", "#22330f", "#fbfef6", "#97cc58", "#d8eeba", "#5f9a26")},
    "milktea":  {"label": "🧋 ミルクティー（ベージュ）", "c": ("#f3e9df", "#36261a", "#fdfaf7", "#c49a72", "#e8d5c2", "#9a6f48")},
    "gray":     {"label": "🩶 グレー（目に やさしい）", "c": ("#eceff3", "#1b222b", "#fcfdfe", "#93a0b1", "#dbe0e7", "#66768b")},
}
# 🌐 html の レポートで 使う 色 (上の 色から 作る)
for _p in PALETTES.values():
    _bg, _fg, _base, _ac, _hv, _bd = _p["c"]
    _p.update({"bg": _base, "header": _hv, "accent": _ac, "accent_dark": _bd, "border": _hv,
               "hover": _bg, "soft": _bg, "select": _hv, "row1": _bg, "row2": _base, "slider": _bd})
PALETTE_OLD = {"sora": "blue", "lemon": "cream"}      # Ver.3 までの 色の 名前 → 今の 名前
DEFAULT_PALETTE = "sakura"
CONF_DIR = Path.home() / ".config" / "cute_iso_tool"
PALETTE_FILE = CONF_DIR / "palette.txt"
SIZE_FILE = CONF_DIR / "window-size.txt"
LOGWIN_FILE = CONF_DIR / "log-window.txt"

# 🔤 文字の 大きさと 字体 (Ver.3.1 から・ダイアログ と ようすの 窓 を 別々に・1pt きざみ)
FONT_PT_MIN, FONT_PT_MAX = 9, 28
FONT_DEFAULT = {"dialog": 13, "log": 13, "dialog_face": "", "log_face": ""}   # 字体の "" は 自動
FONT_OLD_KEYS = {"normal": 12, "medium": 13, "large": 15}
FONT_UI_CANDIDATES = ["Noto Sans CJK JP", "Noto Sans JP", "Source Han Sans JP", "BIZ UDPGothic", "IPAexGothic",
                      "IPAPGothic", "TakaoPGothic", "VL PGothic"]
FONT_MONO_CANDIDATES = ["Noto Sans Mono CJK JP", "Source Han Mono", "BIZ UDGothic", "IPAGothic", "TakaoGothic",
                        "VL Gothic", "Noto Sans CJK JP"]
FONT_FILE = CONF_DIR / "font.txt"
_JA_FONTS = None


def load_palette():
    """覚えてある 色の名前を 読む。なければ 標準の 色 (前の 名前も 読める)"""
    try:
        name = PALETTE_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        name = ""
    name = PALETTE_OLD.get(name, name)
    return name if name in PALETTES else DEFAULT_PALETTE


def save_palette(name):
    try:
        PALETTE_FILE.parent.mkdir(parents=True, exist_ok=True)
        PALETTE_FILE.write_text(name, encoding="utf-8")
    except OSError:
        pass


def load_font():
    """🔤 文字の 設定を 読む (前の normal / medium / large も そのまま 使える)"""
    conf = dict(FONT_DEFAULT)
    try:
        text = FONT_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        text = ""
    if text in FONT_OLD_KEYS:
        conf["dialog"] = conf["log"] = FONT_OLD_KEYS[text]
        return conf
    for line in text.splitlines():
        key, _, val = line.partition("=")
        key, val = key.strip(), val.strip()
        if key in ("dialog", "log") and val.isdigit():
            conf[key] = min(max(int(val), FONT_PT_MIN), FONT_PT_MAX)
        elif key in ("dialog_face", "log_face"):
            conf[key] = re.sub(r"[^\w .\-]", "", val)[:80]
    return conf


def save_font(conf):
    try:
        FONT_FILE.parent.mkdir(parents=True, exist_ok=True)
        FONT_FILE.write_text("".join(f"{k}={conf[k]}\n" for k in ("dialog", "log", "dialog_face", "log_face")), encoding="utf-8")
    except OSError:
        pass


def ja_fonts():
    """この PC に ある 日本語の 字体の 名前 (fc-list)"""
    global _JA_FONTS
    if _JA_FONTS is None:
        names = []
        try:
            r = subprocess.run(["fc-list", ":lang=ja", "family"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                               text=True, errors="replace", timeout=20)
            for line in r.stdout.splitlines():
                first = line.split(",")[0].strip().replace("\\", "")
                if first and first not in names:
                    names.append(first)
        except (OSError, subprocess.TimeoutExpired):
            pass
        _JA_FONTS = sorted(names, key=str.lower)
    return _JA_FONTS


def font_face(conf, kind):
    """使う 字体 (自動 の 時は 読みやすい 順に、この PC に ある ものを さがす)"""
    face = conf.get(f"{kind}_face") or ""
    have = ja_fonts()
    if face and face in have:
        return face
    for c in (FONT_MONO_CANDIDATES if kind == "log" else FONT_UI_CANDIDATES):
        if c in have:
            return c
    return "monospace" if kind == "log" else "sans-serif"


def font_label(conf):
    return (f"ダイアログ {conf['dialog']}pt {font_face(conf, 'dialog')} / "
            f"ようすの 窓 {conf['log']}pt {font_face(conf, 'log')}")


def log_window_on():
    """👀 ようすの 窓 (流れる 文) を 出すか (はじめは 出さない)"""
    try:
        return LOGWIN_FILE.read_text(encoding="utf-8").strip() == "on"
    except OSError:
        return False


def set_log_window(on):
    try:
        LOGWIN_FILE.parent.mkdir(parents=True, exist_ok=True)
        LOGWIN_FILE.write_text("on" if on else "off", encoding="utf-8")
    except OSError:
        pass


def build_pastel_css(name, conf):
    bg, fg, base, accent, hover, border = PALETTES.get(name, PALETTES[DEFAULT_PALETTE])["c"]
    ui_face, mono = font_face(conf, "dialog"), font_face(conf, "log")
    pt = conf["dialog"]
    return f"""
/* 🎀 根こそぎ解析 の 色 (odameとClaudeの共同作品) */
window, dialog, .background {{ background-color: {bg}; color: {fg}; }}
* {{ font-family: "{ui_face}"; font-size: {pt}pt; }}
label, checkbutton, radiobutton {{ color: {fg}; }}
headerbar, .titlebar {{ background-color: {bg}; background-image: none; color: {fg}; box-shadow: none; }}
entry, spinbutton, treeview, list, list row {{ background-color: {base}; color: {fg}; }}
textview, textview text {{ background-color: {base}; color: {fg}; font-family: "{mono}"; font-size: {conf['log']}pt; }}
treeview.view {{ padding: 3px 6px; }}
treeview.view:selected, row:selected {{ background-color: {accent}; color: {fg}; }}
treeview header button {{ background-image: none; background-color: {bg}; color: {fg}; border: none; }}
button {{ background-image: none; background-color: {base}; color: {fg}; border: 2px solid {border};
          border-radius: 12px; padding: 6px 14px; box-shadow: none; }}
button:hover {{ background-image: none; background-color: {hover}; }}
button:active, button:checked {{ background-image: none; background-color: {accent}; color: {fg}; }}
button.cu-go {{ background-color: {hover}; border-color: {accent}; }}
button.cu-stop {{ border-color: #c93a3a; }}
entry, spinbutton {{ border: 2px solid {border}; border-radius: 10px; padding: 6px 10px; }}
checkbutton check, treeview check, treeview radio {{ border-radius: 4px; border: 2px solid {border}; background-color: {base}; }}
treeview check:checked, treeview radio:checked {{ background-color: {accent}; color: {fg}; }}
progressbar trough {{ min-height: 22px; border-radius: 11px; background-color: {base}; border: 2px solid {border}; }}
progressbar progress {{ min-height: 22px; border-radius: 11px; background-color: {accent}; }}
scrollbar slider {{ background-color: {border}; border-radius: 8px; min-width: 8px; }}
scrolledwindow.cu-text, scrolledwindow.cu-text viewport {{ background-color: {bg}; border: none; }}
.cu-box {{ background-color: {base}; border: 2px solid {border}; border-radius: 14px; padding: 10px 14px; }}
.cu-now {{ font-size: {pt + 4}pt; color: {fg}; }}
.cu-detail {{ color: {fg}; }}
.cu-pct {{ font-size: {pt + 2}pt; color: {fg}; }}
"""


_CSS_PROVIDER = None


def _apply_css():
    global _CSS_PROVIDER
    scr = Gdk.Screen.get_default()
    if scr is None:
        return
    if _CSS_PROVIDER is not None:
        Gtk.StyleContext.remove_provider_for_screen(scr, _CSS_PROVIDER)
    _CSS_PROVIDER = Gtk.CssProvider()
    _CSS_PROVIDER.load_from_data(build_pastel_css(load_palette(), load_font()).encode())
    Gtk.StyleContext.add_provider_for_screen(scr, _CSS_PROVIDER, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def _setup_pastel_theme():
    """色と 字を 選び直した 時に、すぐ 画面に 当てる (この PC の 設定は 変えない)"""
    if _GTK_THREAD is not None:
        ui(_apply_css)


PASTEL_ICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">
  <rect x="2" y="2" width="60" height="60" rx="18" fill="#ffd6ea"/>
  <path d="M32 47 C14 35 12 27 16 21 C20 15 29 16 32 23 C35 16 44 15 48 21 C52 27 50 35 32 47 Z" fill="#ff8fc0"/>
  <circle cx="20" cy="14" r="3" fill="#fff"/>
  <circle cx="45" cy="50" r="2.5" fill="#bfe6ff"/>
</svg>
"""


def _make_pastel_icon():
    """窓に 出す ハート型の アイコン (パステル) を 一時フォルダに 作る"""
    global ICON_PATH
    if ICON_PATH:
        return
    try:
        icon_dir = Path(tempfile.mkdtemp(prefix="cute_icon_"))
        TEMP_DIRS.append(str(icon_dir))                # 🧹 あとで お掃除
        icon = icon_dir / "cute.svg"
        icon.write_text(PASTEL_ICON_SVG, encoding="utf-8")
        ICON_PATH = str(icon)
    except OSError:
        ICON_PATH = None


# ------------------------------------------------------------------------------
# 📐 窓の 大きさ (ノートパソコン 基準・手で 変えたら 覚える)
# ------------------------------------------------------------------------------
def workarea_rect():
    """画面の 使える 所 (パネルを 除いた 所) の 左上 と 広さ。わからない 時は ノートパソコンの 1366×720"""
    try:
        disp = Gdk.Display.get_default()
        mon = disp.get_primary_monitor() or disp.get_monitor(0)
        a = mon.get_workarea()
        if a.width > 200 and a.height > 200:
            return a.x, a.y, a.width, a.height
    except Exception:                       # noqa: BLE001
        pass
    return 0, 0, 1366, 720


def workarea():
    return workarea_rect()[2:]


def _sizes():
    out = {}
    try:
        for line in SIZE_FILE.read_text(encoding="utf-8").splitlines():
            k, _, v = line.partition("=")
            w, _, h = v.partition("x")
            if w.strip().isdigit() and h.strip().isdigit():
                out[k.strip()] = (int(w), int(h))
    except OSError:
        pass
    return out


def _remember(kind, win, asked):
    """手で 大きさを 変えた 時 だけ 覚える (画面に 合わせて 縮んだ だけの 時は 覚えない)"""
    try:
        w, h = win.get_size()
    except Exception:                       # noqa: BLE001
        return
    if abs(w - asked[0]) <= 12 and abs(h - asked[1]) <= 12:
        return
    s = _sizes()
    s[kind] = (w, h)
    try:
        SIZE_FILE.parent.mkdir(parents=True, exist_ok=True)
        SIZE_FILE.write_text("".join(f"{k}={a}x{b}\n" for k, (a, b) in s.items()), encoding="utf-8")
    except OSError:
        pass


def fit_size(w, h, kind=None):
    """覚えた 大きさ (あれば) を 使って、画面に 収まる 大きさに する"""
    if kind and kind in _sizes():
        w, h = _sizes()[kind]
    W, H = workarea()
    w = min(w, int(W * SCREEN_FIT))
    if h > 0:
        h = min(h, int(H * SCREEN_FIT))
    return w, h


def bring_front(win):
    """🪟 [Ver.3.9.1] 2 つ目からの 画面も 前に 出す (いまの 時刻を 付けて 前に 出して もらう)"""
    def now(w):
        try:
            gi.require_version("GdkX11", "3.0")
            from gi.repository import GdkX11
            return GdkX11.x11_get_server_time(w.get_window())
        except Exception:                   # noqa: BLE001
            return Gtk.get_current_event_time() or 0

    def on_realize(w):
        try:
            w.get_window().set_user_time(now(w))
        except Exception:                   # noqa: BLE001
            pass

    def on_map(w, *a):
        try:
            w.present_with_time(now(w))
        except Exception:                   # noqa: BLE001
            pass
        return False
    win.connect("realize", on_realize)
    win.connect("map-event", on_map)


def _set_icon(win):
    _make_pastel_icon()
    if ICON_PATH:
        try:
            win.set_icon_from_file(ICON_PATH)
        except GLib.Error:
            pass


def make_label(text, o, sel=True, width_chars=None):
    lb = Gtk.Label(xalign=0, wrap=True, selectable=sel)
    lb.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    if width_chars:
        lb.set_max_width_chars(width_chars)
    text = (text or "").replace("\\n", "\n").replace("\\t", "\t")
    if o.get("no-markup"):
        lb.set_text(text)
    else:
        try:
            Pango.parse_markup(text, -1, "\0")
            lb.set_markup(text)
        except GLib.Error:
            lb.set_text(text)       # 「<」などが 入って いても そのまま 出す
    return lb


def scroll_label(lb, maxh):
    sw = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vscrollbar_policy=Gtk.PolicyType.AUTOMATIC)
    sw.get_style_context().add_class("cu-text")
    sw.set_propagate_natural_height(True)
    sw.set_max_content_height(maxh)
    sw.add(lb)
    return sw


def base_dialog(o, title_default="🌸"):
    d = Gtk.Dialog(title=o.get("title") or title_default)
    d.set_position(Gtk.WindowPosition.CENTER)
    d.set_keep_above(True)
    bring_front(d)
    _set_icon(d)
    box = d.get_content_area()
    box.set_spacing(8)
    box.set_border_width(12)
    return d, box


def _go(btn):
    btn.get_style_context().add_class("cu-go")


def _add_timeout(d, o, res):
    t = to_int(o.get("timeout"), 0)
    if t > 0:
        def done():
            res["timeout"] = True
            d.response(Gtk.ResponseType.DELETE_EVENT)
            return False
        GLib.timeout_add_seconds(t, done)


# 💬 はい / いいえ ・ お知らせ   戻り値 (番号, 出力)  0 = OK / 1 = キャンセル・閉じた / 5 = 時間切れ
def _do_message(o):
    kind = o["kind"]
    emo = {"question": "🎀", "info": "🌸", "warning": "🥺", "error": "💔"}[kind]
    d, box = base_dialog(o, emo)
    width = to_int(o.get("width"), 520)
    W, H = workarea()
    row = Gtk.Box(spacing=12)
    e = Gtk.Label(label=emo)
    attrs = Pango.AttrList()
    attrs.insert(Pango.attr_scale_new(2.0))
    e.set_attributes(attrs)
    e.set_valign(Gtk.Align.START)
    row.pack_start(e, False, False, 0)
    ml = make_label(o.get("text", ""), o, width_chars=1)
    txt = (o.get("text") or "").replace("\\n", "\n")
    if txt.count("\n") > 22 or len(txt) > 2000:        # とても 長い 文 だけ スクロール
        row.pack_start(scroll_label(ml, int(H * SCREEN_FIT) - 160), True, True, 0)
    else:
        row.pack_start(ml, True, True, 0)
    row.set_size_request(fit_size(width, -1)[0] - 24, -1)    # 文の 幅を 先に 決める (下に 空きが 出ない)
    box.pack_start(row, True, True, 0)
    if kind == "question":
        d.add_button(o.get("cancel-label") or "いいえ", Gtk.ResponseType.CANCEL)
        _go(d.add_button(o.get("ok-label") or "はい", Gtk.ResponseType.OK))
    else:
        _go(d.add_button(o.get("ok-label") or "OK", Gtk.ResponseType.OK))
    d.set_default_response(Gtk.ResponseType.OK)
    d.set_default_size(fit_size(width, -1)[0], -1)
    res = {}
    _add_timeout(d, o, res)
    d.show_all()
    r = d.run()
    d.destroy()
    if res.get("timeout"):
        return 5, ""
    return (0 if r == Gtk.ResponseType.OK else 1), ""


# ⌨️ 入力 ・ 🔐 パスワード (パスワードは 返す だけ・ファイルには 書かない)
def _do_entry(o):
    d, box = base_dialog(o, "🌷")
    box.set_size_request(fit_size(to_int(o.get("width"), 520), -1)[0] - 24, -1)
    if o.get("text"):
        box.pack_start(make_label(o["text"], o, width_chars=1), False, False, 0)
    elif o["kind"] == "password":
        box.pack_start(make_label("🔐 パスワードを 入れてね", o), False, False, 0)
    en = Gtk.Entry(activates_default=True)
    if o["kind"] == "password" or o.get("hide-text"):
        en.set_visibility(False)
        en.set_invisible_char("●")
        en.set_input_purpose(Gtk.InputPurpose.PASSWORD)
    else:
        en.set_text(o.get("entry-text", ""))
    box.pack_start(en, False, False, 0)
    d.add_button(o.get("cancel-label") or "キャンセル", Gtk.ResponseType.CANCEL)
    _go(d.add_button(o.get("ok-label") or "OK 🌸", Gtk.ResponseType.OK))
    d.set_default_response(Gtk.ResponseType.OK)
    d.set_default_size(fit_size(to_int(o.get("width"), 520), -1)[0], -1)
    d.show_all()
    en.grab_focus()
    r = d.run()
    txt = en.get_text()
    en.set_text("")
    d.destroy()
    if r != Gtk.ResponseType.OK:
        return 1, ""
    return 0, txt


def col_set(spec):
    out = set()
    for x in (spec or "").split(","):
        if x.strip().isdigit():
            out.add(int(x) - 1)
    return out


# 📋 一覧 (1 つ 選ぶ / ✔ で いくつも / ◉ で 1 つ)
#    一覧が ぜんぶ 見える 高さまで、画面に 収まる 範囲で 自動で のびるよ (スクロール しなくて いい ように)
def _do_list(o):
    cols = o["column"] or ["内容"]
    n = len(cols)
    check = o.get("checklist") or o.get("radiolist")
    data = o["rows"]
    rows = [data[i:i + n] for i in range(0, len(data) - len(data) % n, n)]
    types = [bool if (check and j == 0) else str for j in range(n)]
    store = Gtk.ListStore(*types)
    for r in rows:
        store.append([(v.upper() == "TRUE") if (check and j == 0) else v for j, v in enumerate(r)])
    d, box = base_dialog(o, "🌸")
    asked = fit_size(max(to_int(o.get("width"), 760), 900), min(to_int(o.get("height"), 520), 560), "list")
    W, H = workarea()
    if o.get("text"):
        tl = make_label(o["text"], o, width_chars=1)
        tl.set_size_request(asked[0] - 40, -1)
        txt = o["text"].replace("\\n", "\n")
        if txt.count("\n") > 14 or len(txt) > 1400:      # とても 長い 説明 だけ スクロール
            box.pack_start(scroll_label(tl, int(H * 0.40)), False, False, 0)
        else:
            box.pack_start(tl, False, False, 0)
    view = Gtk.TreeView(model=store)
    view.set_enable_search(True)
    hide = col_set(o.get("hide-column"))
    texts = []
    for j, name in enumerate(cols):
        if check and j == 0:
            cr = Gtk.CellRendererToggle()
            cr.set_radio(bool(o.get("radiolist")))

            def toggled(_c, path):
                it = store.get_iter(path)
                if o.get("radiolist"):
                    for row in store:
                        row[0] = False
                    store[it][0] = True
                else:
                    store[it][0] = not store[it][0]
            cr.connect("toggled", toggled)
            col = Gtk.TreeViewColumn(name, cr, active=0)
        else:
            cr = Gtk.CellRendererText()
            cr.set_property("wrap-mode", Pango.WrapMode.WORD_CHAR)
            cr.set_property("wrap-width", max(200, asked[0] - 80))
            cr.set_property("ypad", 2)
            texts.append(cr)
            col = Gtk.TreeViewColumn(name, cr, text=j)
            col.set_resizable(True)
            col.set_expand(j == n - 1)
        col.set_visible(j not in hide)
        view.append_column(col)
    sw = Gtk.ScrolledWindow()
    sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    sw.set_shadow_type(Gtk.ShadowType.IN)
    sw.set_propagate_natural_height(True)
    sw.set_min_content_height(120)
    sw.set_max_content_height(int(H * SCREEN_FIT) - 220)
    sw.add(view)
    box.pack_start(sw, True, True, 0)

    def rewrap(_v, alloc):
        """窓の 幅に 合わせて 折り返しの 幅を 決め直す (行の 高さが ぴったりに なる)"""
        ww = max(200, alloc.width - (40 if check else 24))
        for c in texts:
            if c.get_property("wrap-width") != ww:
                c.set_property("wrap-width", ww)
                GLib.idle_add(lambda: (view.columns_autosize(), False)[1])
    view.connect("size-allocate", rewrap)
    d.add_button(o.get("cancel-label") or "キャンセル", Gtk.ResponseType.CANCEL)
    _go(d.add_button(o.get("ok-label") or "決定 🌸", Gtk.ResponseType.OK))
    d.set_default_response(Gtk.ResponseType.OK)
    if not check:
        view.connect("row-activated", lambda *_: d.response(Gtk.ResponseType.OK))
        if len(store):
            view.get_selection().select_path(Gtk.TreePath.new_first())
    else:
        def act(_v, path, _c):              # ✔ の 一覧は 行を ダブルクリック / Enter でも ✔ を 切りかえる
            it = store.get_iter(path)
            if o.get("radiolist"):
                for row in store:
                    row[0] = False
                store[it][0] = True
            else:
                store[it][0] = not store[it][0]
        view.connect("row-activated", act)
    d.set_default_size(asked[0], -1)
    d.show_all()
    vis = next((c for c in view.get_columns() if c.get_visible()), None)

    def grow(tries=[0]):
        """一覧が ぜんぶ 見える 高さまで のばす (画面に 収まる 範囲で)"""
        tries[0] += 1
        if vis is None or not len(store):
            return False
        if tries[0] < 3:                     # 幅が 決まって 行の 高さを 計り直す まで 少し 待つ
            return True
        total = 0
        for i in range(len(store)):
            total += view.get_background_area(Gtk.TreePath.new_from_indices([i]), vis).height
        if total <= 0 and tries[0] < 20:
            return True
        head = view.convert_bin_window_to_widget_coords(0, 0)[1]     # 見出しの 高さ
        other = d.get_size()[1] - sw.get_allocated_height()
        maxh = int(H * SCREEN_FIT) - other
        want = min(total + max(head, 0) + 6, max(maxh, 120))
        if os.environ.get("CUTE_DEBUG"):
            sys.__stderr__.write(f"grow total={total} head={head} other={other} maxh={maxh} want={want}\n")
        if want > sw.get_allocated_height():
            sw.set_max_content_height(max(want, sw.get_max_content_height()))
            sw.set_min_content_height(want)
        GLib.timeout_add(150, recenter)
        return False

    def recenter():
        """のびた 分 だけ 下に はみ出さない ように、まん中に 置き直す"""
        dw, dh = d.get_size()
        ax, ay, aw, ah = workarea_rect()
        d.move(ax + max(0, (aw - dw) // 2), ay + max(0, (ah - dh) // 2))
        shown["s"] = (dw, dh)
        return False
    shown = {"s": None}
    GLib.timeout_add(60, grow)
    if "list" in _sizes():
        d.resize(asked[0], asked[1])
    view.grab_focus()
    r = d.run()
    if shown["s"]:
        _remember("list", d, tuple(shown["s"]))
    pc = o.get("print-column") or "1"
    sep = o.get("separator", "|")
    pick = list(range(n)) if pc.upper() == "ALL" else ([j for j in sorted(col_set(pc)) if j < n] or [0])

    def fmt(row):
        return sep.join(str(row[j]) for j in pick)
    if check:
        out = [fmt(row) for row in store if row[0]]
    else:
        m, it = view.get_selection().get_selected()
        out = [fmt(m[it])] if it else []
    d.destroy()
    if r != Gtk.ResponseType.OK:
        return 1, ""
    if not out and not check:
        return 1, ""
    return 0, sep.join(out)


# 📁 ファイル ・ フォルダーを 選ぶ (大きさは 手で 変えられる・変えたら 覚える)
def _do_file(o):
    isdir = bool(o.get("directory"))
    d = Gtk.FileChooserDialog(title=o.get("title") or "📁 えらんでね",
                              action=Gtk.FileChooserAction.SELECT_FOLDER if isdir else Gtk.FileChooserAction.OPEN)
    d.add_button(o.get("cancel-label") or "キャンセル", Gtk.ResponseType.CANCEL)
    _go(d.add_button(o.get("ok-label") or "えらぶ 🌸", Gtk.ResponseType.OK))
    d.set_default_response(Gtk.ResponseType.OK)
    d.set_keep_above(True)
    bring_front(d)
    _set_icon(d)
    d.set_local_only(True)
    start = o.get("filename", "")
    if start:
        if start.endswith(os.sep) or os.path.isdir(start):
            if os.path.isdir(start):
                d.set_current_folder(start.rstrip(os.sep) or os.sep)
        elif os.path.exists(start):
            d.set_filename(start)
        elif os.path.isdir(os.path.dirname(start)):
            d.set_current_folder(os.path.dirname(start))
    for spec in o["file-filter"]:
        name, bar, pats = spec.partition("|")
        if not bar:
            name, pats = spec, spec
        ff = Gtk.FileFilter()
        ff.set_name(name.strip() or pats.strip())
        for p in pats.split():
            ff.add_pattern(p)
        d.add_filter(ff)
    asked = fit_size(860, 560, "file")
    d.set_default_size(*asked)
    d.set_position(Gtk.WindowPosition.CENTER)
    r = d.run()
    path = d.get_filename() or ""
    _remember("file", d, asked)
    d.destroy()
    if r != Gtk.ResponseType.OK or not path:
        return 1, ""
    return 0, path


# 🪟 文の 窓 (ファイルの 中身を 見せる)
def _do_text(o):
    d, box = base_dialog(o, "🩵")
    tv = Gtk.TextView(editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD_CHAR)
    tv.set_left_margin(6)
    buf = tv.get_buffer()
    sw = Gtk.ScrolledWindow()
    sw.add(tv)
    box.pack_start(sw, True, True, 0)
    _go(d.add_button(o.get("ok-label") or "とじる 🌸", Gtk.ResponseType.OK))
    d.set_default_size(*fit_size(760, 520, "text"))
    fn = o.get("filename")
    if fn:
        try:
            with open(fn, encoding="utf-8", errors="replace") as f:
                buf.set_text(f.read())
        except OSError as e:
            buf.set_text(f"読めなかったよ: {e}")
    else:
        buf.set_text(o.get("text", ""))
    d.show_all()
    r = d.run()
    d.destroy()
    return (0 if r == Gtk.ResponseType.OK else 1), ""


def _dialog(o):
    k = o["kind"]
    if k in ("question", "info", "warning", "error"):
        return _do_message(o)
    if k in ("entry", "password"):
        return _do_entry(o)
    if k == "list":
        return _do_list(o)
    if k == "file-selection":
        return _do_file(o)
    if k == "text-info":
        return _do_text(o)
    return 1, ""


def _zen(args):
    """窓を 1 回 出す (前の zenity と 同じ 書き方)。(終了の 番号, 答え) を 返す"""
    try:
        return ui(_dialog, parse(list(args)))
    except KeyboardInterrupt:
        raise
    except Exception as exc:                # noqa: BLE001 (窓が 出せない 時は キャンセルと 同じ)
        sys.__stderr__.write(f"画面を 出せなかったよ: {exc}\n")
        return 1, ""


def ask_question(title, text, yes="はい", no="いいえ"):
    width = 680 if len(text) > 240 else 520          # 長い 確認は 少し 広く (ノートパソコンでも 収まる)
    code, _ = _zen(["--question", f"--title=🎀 {title} 🎀", f"--text=🌷 {text} 🌷",
                    f"--ok-label={yes}", f"--cancel-label={no}", f"--width={width}"])
    return code == 0


def show_message(kind, title, text):
    """kind は info / warning / error"""
    icon = {"info": "🌸", "warning": "🥺", "error": "💔"}.get(kind, "🌸")
    _zen([f"--{kind}", f"--title={icon} {title} ♡", f"--text={text} ♡", "--width=520"])


def ask_list(title, text, rows, multi=False, height=520):
    """rows = [(id, 表示名)] を 一覧で出す。選んだ id のリストを返す (キャンセルは None)。
    multi=True ならチェックボックスで 複数選べる。"""
    if multi:
        head = ["--list", "--checklist", "--column=選ぶ", "--column=ID", "--column=内容",
                "--hide-column=2", "--print-column=2"]
        data = []
        for ident, label in rows:
            data += ["FALSE", ident, label]
    else:
        head = ["--list", "--column=ID", "--column=内容", "--hide-column=1", "--print-column=1"]
        data = []
        for ident, label in rows:
            data += [ident, label]
    code, out = _zen([*head, f"--title={title}", f"--text={text}", "--width=760", f"--height={height}",
                      "--separator=|", *data])
    if code != 0:
        return None
    return [x for x in out.split("|") if x]


# ------------------------------------------------------------------------------
# 👀 ようすの 窓 (設定で 出す 時 だけ・print の 出力が 流れる)
# ------------------------------------------------------------------------------
class _LogWin:
    def __init__(self):
        self.win = None
        self.buf = None
        self.tv = None

    def open(self):
        if self.win is not None:
            return
        w = Gtk.Window(title="🩵 根こそぎ解析 の ようす 🩵")
        w.set_default_size(*fit_size(900, 560, "log"))
        _set_icon(w)
        self.tv = Gtk.TextView(editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.NONE)   # 図の 線が くずれない
        self.tv.set_left_margin(6)
        self.buf = self.tv.get_buffer()
        sw = Gtk.ScrolledWindow()
        sw.add(self.tv)
        w.add(sw)
        w.connect("delete-event", lambda *_: (self.close(), True)[1])
        self.win = w
        w.show_all()

    def add(self, text):
        if self.buf is None:
            return
        self.buf.insert(self.buf.get_end_iter(), text)
        self.tv.scroll_to_mark(self.buf.get_insert(), 0.0, False, 0, 0)
        self.buf.place_cursor(self.buf.get_end_iter())

    def close(self):
        if self.win is not None:
            _remember("log", self.win, fit_size(900, 560))
            self.win.destroy()
        self.win = self.buf = self.tv = None


_LOGWIN = _LogWin()


class _TeeStream:
    """print の 出力を ふつうの 出力と ようすの 窓の 両方に 流す"""

    def __init__(self, original):
        self.original = original

    def write(self, text):
        try:
            self.original.write(text)
        except Exception:                   # noqa: BLE001
            pass
        if _LOGWIN.win is not None:
            ui_later(_LOGWIN.add, re.sub(r"\033\[[0-9;]*m", "", text))
        return len(text)

    def flush(self):
        try:
            self.original.flush()
        except Exception:                   # noqa: BLE001
            pass

    def isatty(self):
        return False

    def __getattr__(self, name):
        return getattr(self.original, name)


def start_log_window():
    """画面の 準備 (色・アイコン)。ようすの 窓は 設定で「出す」の 時 だけ 開く"""
    global _LOG_PROC
    _make_pastel_icon()
    _start_gtk()
    if not log_window_on():
        return
    ui(_LOGWIN.open)
    _LOG_PROC = _LOGWIN
    if not isinstance(sys.stdout, _TeeStream):
        sys.stdout = _TeeStream(sys.stdout)
        sys.stderr = _TeeStream(sys.stderr)


def cleanup_temp_dirs():
    """🧹 このツールが 作った 一時フォルダを ぜんぶ 消す (終わる時に 呼ばれるよ)"""
    for d in TEMP_DIRS:
        shutil.rmtree(d, ignore_errors=True)
    TEMP_DIRS.clear()


def close_log_window():
    """ツールが 終わる 時に、ようすの 窓も 一緒に 閉じる"""
    global _LOG_PROC
    if _LOGWIN.win is not None:
        try:
            ui(_LOGWIN.close)
        except Exception:                   # noqa: BLE001
            pass
    _LOG_PROC = None


def change_log_window():
    """👀 ようすの 窓を 出す / 出さない を 切りかえる (すぐ 変わるよ)"""
    on = not log_window_on()
    set_log_window(on)
    if on:
        start_log_window()
    else:
        close_log_window()
    cute_ok("👀 ようすの 窓: " + ("出す" if on else "出さない (作業ダイアログ だけ)"))


def _do_font(o):
    """🔤 [Ver.4.0.2] 文字の 設定を 1 枚の 窓で (大きさ・字体を その場で えらぶ・決定で おわり)
    戻り値: ("ok" / "reset" / None, conf)"""
    conf = dict(o["conf"])
    d, box = base_dialog({"title": "🔤 文字の 設定"}, "🔤")
    width = fit_size(620, -1)[0]
    box.set_size_request(width - 24, -1)
    box.pack_start(make_label("読みやすく したい 所を えらんで「決定」してね ♡", {}), False, False, 0)
    g = Gtk.Grid(column_spacing=10, row_spacing=8)
    spins, combos = {}, {}
    for row, (kind, name) in enumerate((("dialog", "ダイアログ"), ("log", "ようすの 窓"))):
        g.attach(Gtk.Label(label=f"🔠 {name}の 大きさ", xalign=0), 0, row * 2, 1, 1)
        adj = Gtk.Adjustment(value=conf[kind], lower=FONT_PT_MIN, upper=FONT_PT_MAX, step_increment=1, page_increment=2)
        sp = Gtk.SpinButton(adjustment=adj, digits=0, numeric=True)
        sp.set_activates_default(True)
        hb = Gtk.Box(spacing=6)
        hb.pack_start(sp, False, False, 0)
        hb.pack_start(Gtk.Label(label=f"pt  (はじめ {FONT_DEFAULT[kind]}pt・ノートパソコンは 12〜14pt)", xalign=0), False, False, 0)
        g.attach(hb, 1, row * 2, 1, 1)
        spins[kind] = sp
        key = kind + "_face"
        g.attach(Gtk.Label(label=f"✒️ {name}の 字体", xalign=0), 0, row * 2 + 1, 1, 1)
        cb = Gtk.ComboBoxText()
        cb.append("", f"✨ 自動 (おすすめ: {o['auto'][kind]})")
        good = FONT_MONO_CANDIDATES if kind == "log" else FONT_UI_CANDIDATES
        for fn in o["faces"]:
            cb.append(fn, fn + ("  💖 読みやすい" if fn in good else ""))
        if conf[key] and conf[key] not in o["faces"]:
            cb.append(conf[key], conf[key])
        cb.set_active_id(conf[key] or "")
        cb.set_hexpand(True)
        g.attach(cb, 1, row * 2 + 1, 1, 1)
        combos[key] = cb
    box.pack_start(g, False, False, 0)
    if not o["faces"]:
        box.pack_start(make_label("(日本語の 字体が 見つからないよ・fonts-noto-cjk を 入れると えらべるよ)", {}), False, False, 0)
    d.add_button("🌷 はじめに 戻す", 10)
    d.add_button("キャンセル", Gtk.ResponseType.CANCEL)
    _go(d.add_button("決定 🌸", Gtk.ResponseType.OK))
    d.set_default_response(Gtk.ResponseType.OK)
    d.set_default_size(width, -1)
    d.show_all()
    r = d.run()
    for kind, sp in spins.items():
        sp.update()
        conf[kind] = int(sp.get_value())
    for key, cb in combos.items():
        conf[key] = cb.get_active_id() or ""
    d.destroy()
    if r == Gtk.ResponseType.OK:
        return "ok", conf
    if r == 10:
        return "reset", conf
    return None, conf


def change_font():
    """🔤 文字の 大きさ (1pt きざみ) と 字体を えらび直す。決定で 覚えて すぐ 画面に 当たるよ
    📐 [Ver.4.0.2] 1 枚の 窓 (ご本人「決定 押しても また 後の 画面に 戻されて 初期画面に 行けない」)"""
    conf = load_font()
    auto = {k: font_face(dict(conf, **{k + "_face": ""}), k) for k in ("dialog", "log")}
    try:
        what, new = ui(_do_font, {"conf": conf, "faces": ja_fonts()[:80], "auto": auto})
    except KeyboardInterrupt:
        raise
    except Exception as exc:                # noqa: BLE001
        sys.__stderr__.write(f"画面を 出せなかったよ: {exc}\n")
        return
    if not what:
        return
    conf = dict(FONT_DEFAULT) if what == "reset" else new
    save_font(conf)
    _setup_pastel_theme()
    cute_ok(f"🔤 文字: {font_label(conf)} にしたよ ♡")


def change_palette():
    """色を 選び直す。選んだら 覚えて、すぐ 新しい 色に なるよ"""
    rows = [(key, value["label"]) for key, value in PALETTES.items()]
    picked = ask_list("🎨 どの色にする？", "すきな色を 1つ 選んでね ♡（次に 開く時も 覚えているよ）", rows)
    if not picked:
        return
    save_palette(picked[0])
    _setup_pastel_theme()
    cute_ok(f"色を 「{PALETTES[picked[0]]['label']}」 にしました ♡")


# ------------------------------------------------------------------------------
# 📊 作業ダイアログ (解析中・⏹️ 止める つき)
#   ・いま 何を して いるか だけを 大きく はっきり 出すよ (途中の あいさつは 出さない)
#   ・ゲージ (0〜100%)・その 下に 小さく 今の ようす
#   ・⏹️ 止める (と ×) → 「本当に 止める？」を 1 回 聞く ([Ver.3.4] の まま)
#   ・道具を 入れて いる 間 (apt) は 止めない (とちゅうで 止めると apt が こわれる ため)
# ------------------------------------------------------------------------------
STOP_REQUESTED = False        # ⏹️ 停止ボタンで 止めた 時 True (ログの「中断」の 言葉を 変える)
_BUSY_WANTED = False
_BUSY_LAST = (0, "準備しています…")


class _WorkWin:
    def __init__(self):
        self.win = None
        self.now = None
        self.detail = None
        self.bar = None
        self.pct = None
        self.pulse_id = None
        self.nostop = False
        self.asking = False

    def open(self, title, first, nostop):
        self.close()
        self.nostop = nostop
        w = Gtk.Window(title=title)
        w.set_position(Gtk.WindowPosition.CENTER)
        w.set_keep_above(True)
        bring_front(w)
        _set_icon(w)
        ww = fit_size(640, -1)[0]
        w.set_border_width(16)
        w.set_resizable(False)              # 中身に ぴったりの 大きさ (文が 変わっても 空きが 出ない)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_size_request(ww - 32, -1)
        w.add(box)
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        inner.get_style_context().add_class("cu-box")
        self.now = Gtk.Label(label=first, xalign=0, wrap=True)
        self.now.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        self.now.set_max_width_chars(1)        # 幅は 窓に 合わせる (高さが ぴったりに なる)
        self.now.get_style_context().add_class("cu-now")
        inner.pack_start(self.now, False, False, 0)
        self.detail = Gtk.Label(label="", xalign=0, wrap=True)
        self.detail.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        self.detail.set_max_width_chars(1)
        self.detail.set_lines(3)
        self.detail.set_ellipsize(Pango.EllipsizeMode.END)
        self.detail.get_style_context().add_class("cu-detail")
        inner.pack_start(self.detail, False, False, 0)
        box.pack_start(inner, False, False, 0)
        row = Gtk.Box(spacing=12)
        self.bar = Gtk.ProgressBar()
        self.bar.set_valign(Gtk.Align.CENTER)
        row.pack_start(self.bar, True, True, 0)
        self.pct = Gtk.Label(label="" if nostop else "0%")
        self.pct.set_width_chars(5)
        self.pct.get_style_context().add_class("cu-pct")
        row.pack_start(self.pct, False, False, 0)
        box.pack_start(row, False, False, 0)
        if nostop:
            self.pulse_id = GLib.timeout_add(150, self._pulse)
            w.connect("delete-event", lambda *_: True)
        else:
            b = Gtk.Button(label="⏹️ 止める")
            b.get_style_context().add_class("cu-stop")
            b.set_halign(Gtk.Align.END)
            b.connect("clicked", lambda *_: self.ask_stop())
            box.pack_start(b, False, False, 0)
            w.connect("delete-event", lambda *_: (self.ask_stop(), True)[1])
        self.win = w
        w.show_all()

    def _pulse(self):
        if self.bar is None:
            return False
        self.bar.pulse()
        return True

    def say(self, text):
        if self.now is not None and text and self.now.get_text() != text:
            self.now.set_text(text)
            self._fit()

    def info(self, text):
        if self.detail is not None:
            self.detail.set_text(text or "")
            self._fit()

    def _fit(self):
        """文が 短く なったら 窓も 縮める (下に 空きが 残らない ように)"""
        if self.win is not None:
            self.win.resize(self.win.get_size()[0], 1)

    def frac(self, pct):
        if self.bar is not None and self.pulse_id is None:
            self.bar.set_fraction(max(0, min(100, pct)) / 100)
            self.pct.set_text(f"{int(pct)}%")

    def ask_stop(self):
        """⏹️ 停止ボタン (または ×) … 本当に 止める？ を 1 回 聞く (画面の 流れで 動く)"""
        if self.asking or self.win is None:
            return
        self.asking = True
        code, _ = _do_message(parse(["--question", "--title=⏹️ 止める？", "--width=440",
                                     "--ok-label=⏹️ 止める", "--cancel-label=▶️ 続ける",
                                     "--text=本当に 止める？\n\n今 動いて いる 道具を 止めて、\nここまでの 結果を ログに 残すよ (中断)"]))
        self.asking = False
        if code == 0 and _BUSY_WANTED:
            self.say("⏹️ 止めて いるよ …")
            self.info("動いて いる 道具を 止めて、ここまでの 結果を ログに 残して いるよ")
            threading.Thread(target=force_stop, daemon=True).start()

    def close(self):
        if self.pulse_id:
            GLib.source_remove(self.pulse_id)
            self.pulse_id = None
        if self.win is not None:
            self.win.destroy()
        self.win = self.now = self.detail = self.bar = self.pct = None


_WORK = _WorkWin()


# ⏹️ [Ver.3.4] 合図 (Ctrl+C) を 受けとれる ように (後ろで 起動された 時は 合図が 無視に なって いる ことが あるため)
try:
    if signal.getsignal(signal.SIGINT) in (signal.SIG_IGN, signal.SIG_DFL, None):
        signal.signal(signal.SIGINT, signal.default_int_handler)
except (ValueError, OSError):
    pass


def stop_word():
    """⏹️ [Ver.3.4] 中断の わけ (停止ボタン か Ctrl+C か)"""
    return "停止ボタン" if STOP_REQUESTED else "Ctrl+C"


def _busy_nostop(text):
    """道具を 入れて いる 間 (apt) は 止めない (とちゅうで 止めると apt が こわれる ため)"""
    return text is not None and "道具を 自動で 入れて" in text


def _child_pids():
    """⏹️ 自分から 生まれた 道具 (孫も) の 番号 (/proc を たどる)"""
    kids, me = {}, os.getpid()
    try:
        for d in os.listdir("/proc"):
            if not d.isdigit():
                continue
            try:
                with open(f"/proc/{d}/stat", encoding="utf-8", errors="replace") as f:
                    ppid = int(f.read().rsplit(")", 1)[1].split()[1])
            except (OSError, ValueError, IndexError):
                continue
            kids.setdefault(ppid, []).append(int(d))
    except OSError:
        return []
    out, todo = [], [me]
    while todo:
        for c in kids.get(todo.pop(), []):
            out.append(c)
            todo.append(c)
    return out


def force_stop():
    """⏹️ [Ver.3.4] 強制停止: 動いて いる 道具 (sudo の 先も) を 止めて、本体に Ctrl+C と 同じ 合図
    → それぞれの 解析が「中断 — ここまでの結果のみ」で ログを 残して、部屋を 外して 終わる"""
    global STOP_REQUESTED
    STOP_REQUESTED = True
    cute_warn("⏹️ 停止ボタンが 押されたので 止めるよ (ここまでの 結果を ログに 残すよ)")
    pids = _child_pids()
    if pids:
        mine = []
        for p in pids:
            try:
                os.kill(p, signal.SIGTERM)
                mine.append(p)
            except (ProcessLookupError, PermissionError):
                pass
        rest = [str(p) for p in pids if p not in mine]
        if rest:     # root の 道具 (sudo の 先) は sudo -n で (パスワードは 聞かない・覚えて いる 間 だけ)
            try:
                subprocess.run(["sudo", "-n", "kill", "-TERM", *rest], stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
            except (OSError, subprocess.SubprocessError):
                pass
    os.kill(os.getpid(), signal.SIGINT)


def start_busy_notice(text=None):
    """解析の 間 ずっと 出しておく 作業ダイアログ (ツールが 終わると 一緒に 閉じる)
    text を わたすと はじめの 文を 変えられるよ (道具の インストール中 など)"""
    global _BUSY_WANTED, _BUSY_LAST, STOP_REQUESTED
    if _WORK.win is not None:
        return
    STOP_REQUESTED = False
    nostop = _busy_nostop(text)
    _BUSY_WANTED, _BUSY_LAST = True, (0, "準備しています…")
    title = "🧰 じゅんび中 ・ 根こそぎ解析" if nostop else "🌷 解析中 ・ 根こそぎ解析"
    ui(_WORK.open, title, text or "🔎 解析を はじめるよ", nostop)


def set_progress(percent, text=""):
    """作業ダイアログの ゲージを 進める (0〜100)。窓が 無ければ 何もしない"""
    global _BUSY_LAST
    pct = max(0, min(100, int(percent)))
    _BUSY_LAST = (min(pct, 99), text or _BUSY_LAST[1])
    if _WORK.win is None:
        return
    if text:
        ui_later(_WORK.say, str(text).replace("\n", " "))
    ui_later(_WORK.frac, min(pct, 99))


def work_now(text):
    """今の 作業 (大きい 字) を 変える (STEP の 見出し)"""
    if _WORK.win is not None and text:
        ui_later(_WORK.say, str(text))


def work_detail(text):
    """今の ようす (小さい 字) を 変える"""
    if _WORK.win is not None:
        ui_later(_WORK.info, str(text))


def stop_gtk():
    """終わる 時に 画面の 流れを 止める"""
    if _GTK_THREAD is not None:
        GLib.idle_add(lambda: (Gtk.main_quit(), False)[1])
        _GTK_THREAD.join(3)


def close_busy_notice():
    global _BUSY_WANTED
    _BUSY_WANTED = False
    if _WORK.win is not None and _GTK_THREAD is not None:
        try:
            ui(_WORK.close)
        except Exception:                   # noqa: BLE001
            pass



def ask_start():
    """開始の 確認 (Nemo で 何個も 選んだ 時は 最初の 1回 だけ 聞くよ)"""
    global BATCH_STARTED
    if not (BATCH_MODE and BATCH_STARTED):
        recent = "\n".join(RECENT_LINES[-12:])
        RECENT_LINES.clear()
        if not ask_question("開始の確認", "この内容で 開始しますか？" + (f"\n\n{recent}" if recent else "")):
            return False
        BATCH_STARTED = True
    start_busy_notice()
    return True


RECENT_LINES = []     # 🆕 [Ver.4.0] 開始の 確認で 見せる「ここまでの 内容」(画面 だけ・ファイルには 書かない)


def _note(text):
    """🆕 [Ver.4.0] 作業ダイアログの 小さい 字 と 開始の 確認 に 出す"""
    text = text.strip()
    if not text:
        return
    RECENT_LINES.append(text)
    del RECENT_LINES[:-30]
    work_detail(text)


def print_cute(msg="", color=C.PINK):
    if sys.stdout.isatty() and os.environ.get("NO_COLOR") is None:
        print(f"{color}{msg}{C.RESET}", flush=True)
    else:
        print(msg, flush=True)


def cute_line(char="─", color=C.BABYBLUE, width=62):
    print_cute(char * width, color)


def cute_header(title="根こそぎ解析ツール", subtitle="ISO・ディスク・圧縮ファイルの中身を調べて、きれいに記録するよ！"):
    print()
    cute_line("═", C.BABYBLUE)
    print_cute(f"       🩵  Cute handmade Linux  🩵   {VERSION}", C.LAVENDER)
    print_cute(f"       🌸 {title} 🌸", C.PINK)
    print_cute(f"       {subtitle}", C.BABYBLUE)
    print_cute(f"       {CREDIT}", C.PEACH)
    cute_line("═", C.BABYBLUE)


def cute_section(number, title, detail=""):
    print()
    print_cute(f"  🩵  STEP {number}  ✧  {title}", C.BABYBLUE)
    if detail:
        print_cute(f"      {detail}", C.GRAY)
    cute_line("─", C.LAVENDER)


def cute_ok(message):
    print_cute(f"  🌿  ✓ {message}", C.MINT)
    _note(f"🌿 {message}")


def cute_info(message):
    print_cute(f"  🩵  ♡ {message}", C.BABYBLUE)
    _note(f"🩵 {message}")


def cute_warn(message):
    print_cute(f"  💛  ⚠ {message}", C.YELLOW)
    _note(f"💛 {message}")


def cute_error(message):
    print_cute(f"  ❤️  ✗ {message}", C.RED)
    _note(f"❤️ {message}")


def cute_done(message="ぜんぶ終わったよ！おつかれさま 💖"):
    print()
    cute_line("═", C.PINK)
    print_cute(f"   🎀 {message} 🎀", C.PINK)
    cute_line("═", C.PINK)


def get_human_size(size_bytes):
    try:
        size_bytes = int(size_bytes)
    except (ValueError, TypeError):
        return str(size_bytes)
    if size_bytes == 0:
        return "0 B"
    units = ("B", "KB", "MB", "GB", "TB", "PB")
    value = float(size_bytes)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            return f"{int(value)} {unit}" if unit == "B" else f"{value:.2f} {unit}"
        value /= 1024
    return f"{value:.2f} PB"


def run_command(args, *, check=False, input_text=None, capture=True):
    """コマンドを安全に配列引数で実行する。
    🆕 [Ver.4.0] 「zenity」と 書いた 呼び出しは、この ファイルの 中の GTK の ダイアログで 出すよ"""
    if args and args[0] == "zenity":
        code, out = _zen(list(args[1:]))
        if check and code != 0:
            raise subprocess.CalledProcessError(code, list(args), out, "")
        return subprocess.CompletedProcess(list(args), code, out + ("\n" if out else ""), "")
    return subprocess.run(
        args,
        input=input_text,
        text=True,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
        check=check,
    )


def choose_file():
    cute_section(1, "ISOファイルを選択", "調べたい .iso ファイルを選んでね")
    try:
        result = run_command([
            "zenity", "--file-selection",
            "--title=🌸 展開したいファイルを選んでね 🌸",
            f"--filename={str(Path.cwd())}{os.sep}",
            "--file-filter=ファイル | *.iso",
        ])
        if result.returncode == 0:
            chosen = result.stdout.strip()
            if chosen:
                return Path(chosen).expanduser()
            cute_warn("ファイル名が取得できませんでした")
            return None
        if result.returncode == 1:
            cute_info("選択をキャンセルしました")
            return None
        cute_warn("画面で 選べなかったので、別の 方法を 試すよ")
    except FileNotFoundError:
        cute_warn("Zenityが見つかりません。Tkinterを試します")

    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        chosen = filedialog.askopenfilename(
            title="🌸 展開したいファイルを選んでね 🌸",
            initialdir=str(Path.cwd()),
            filetypes=[("ファイル", "*.iso"), ("すべてのファイル", "*.*")]
        )
        root.destroy()
        return Path(chosen).expanduser() if chosen else None
    except Exception as exc:
        cute_error(f"ファイル選択ダイアログを開けませんでした: {exc}")
        return None


def choose_destination():
    cute_section(2, "保存先フォルダを選択", "マウント済みの場所にあるフォルダを選んでね")
    try:
        result = run_command([
            "zenity", "--file-selection", "--directory",
            "--title=🩵 保存先フォルダを選んでね 🩵",
            f"--filename={str(Path.cwd())}{os.sep}"
        ])
        if result.returncode == 0 and result.stdout.strip():
            return Path(result.stdout.strip()).expanduser()
        if result.returncode == 1:
            cute_info("保存先の選択をキャンセルしました")
            return None
        cute_warn("画面で 選べませんでした")
    except FileNotFoundError:
        pass

    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        chosen = filedialog.askdirectory(
            title="🩵 保存先フォルダを選んでね 🩵",
            initialdir=str(Path.cwd())
        )
        root.destroy()
        return Path(chosen).expanduser() if chosen else None
    except Exception as exc:
        cute_error(f"保存先ダイアログを開けませんでした: {exc}")
        return None


def validate_iso(path):
    if not path.exists():
        raise ValueError("選択したISOファイルが見つかりません")
    if not path.is_file():
        raise ValueError("選択したパスは通常のファイルではありません")
    if path.suffix.lower() != ".iso":
        raise ValueError("拡張子が .iso ではありません")
    if not os.access(path, os.R_OK):
        raise PermissionError("ISOファイルを読み取る権限がありません")
    if path.stat().st_size == 0:
        raise ValueError("ISOファイルのサイズが0バイトです")


def get_mount_info(path):
    """findmntがあれば保存先のマウント情報を取得する。"""
    try:
        result = run_command([
            "findmnt", "-T", str(path), "-n", "-o", "TARGET,FSTYPE,OPTIONS"
        ])
        if result.returncode == 0 and result.stdout.strip():
            parts = result.stdout.strip().split(None, 2)
            if len(parts) == 3:
                return parts[0], parts[1], parts[2]
    except FileNotFoundError:
        pass
    return None


def safe_output_directory(destination, iso_path, timestamp):
    """既存の中身を上書きしないディレクトリ名を選ぶ。"""
    base = destination / f"{iso_path.stem}_extracted"
    candidate = base
    counter = 1
    while candidate.exists():
        if candidate.is_dir() and not any(candidate.iterdir()):
            # 空フォルダのみ再利用する
            return candidate
        candidate = destination / f"{iso_path.stem}_extracted_{timestamp}_{counter}"
        counter += 1
    return candidate


def get_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def owner_name(uid):
    try:
        return pwd.getpwuid(uid).pw_name
    except (KeyError, AttributeError):
        return str(uid)


def group_name(gid):
    try:
        return grp.getgrgid(gid).gr_name
    except (KeyError, AttributeError):
        return str(gid)


# ==============================================================================
# 💿 [1] ISO の くわしい 解析 (Ver.2.0)
#    A. 展開する 前 (ISO ファイル そのもの)
#       ・ハッシュ (SHA-256 / SHA-1 / MD5) と、近くの チェックサムファイルとの 照合
#       ・ボリューム記述子 (作成日時・作成ソフト・Joliet / Rock Ridge / UDF)
#       ・El Torito (BIOS / UEFI の 起動イメージ) と efi.img の 中身
#       ・先頭 32KB (システムエリア): ハイブリッド ISO か (USB に そのまま 書いて 起動できるか)
#    B. 展開した 後 (中身)
#       ・ディストリ判定 / md5sum.txt の 照合 / 起動メニュー / カーネル・initrd
#       ・squashfs (OS 本体) の 情報・全ファイル一覧・パッケージ一覧
#       ・Windows ISO の エディション / EFI ブートファイルと セキュアブート署名
# ==============================================================================
ISO_SECTOR = 2048
ELTORITO_PLATFORMS = {0x00: "BIOS (x86 PC)", 0x01: "PowerPC", 0x02: "Mac", 0xEF: "UEFI"}
ELTORITO_MEDIA = {0: "エミュレーションなし", 1: "1.2MB フロッピー", 2: "1.44MB フロッピー",
                  3: "2.88MB フロッピー", 4: "ハードディスク"}


def iso_hashes(path):
    """ISO 本体の SHA-256 / SHA-1 / MD5 を 1回 読むだけで 計算"""
    sha256, sha1, md5 = hashlib.sha256(), hashlib.sha1(), hashlib.md5()
    total = path.stat().st_size
    done = 0
    last = time.time()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            sha256.update(chunk)
            sha1.update(chunk)
            md5.update(chunk)
            done += len(chunk)
            now = time.time()
            if now - last >= 1:
                print(f"\r  🩵 ♡ ISO の ハッシュを 計算中… {done * 100 / max(total, 1):5.1f}%   ", end="", flush=True)
                last = now
    print()
    return {"sha256": sha256.hexdigest(), "sha1": sha1.hexdigest(), "md5": md5.hexdigest()}


# ------------------------------------------------------------------------------
# 🔏 [Ver.2.5] GPG の 署名の 確かめ (ご本人 2026-12-01「GPG が 通せる 形が 良い」)
#   SHA256SUMS などが 配布元の 本物か を、署名 (.gpg・.sig・.asc・クリア署名) で 確かめるよ
#   ・鍵は 勝手に 作らない・勝手に ダウンロード しない (危ないから)
#   ・使う 鍵: ① この PC に もともと ある 鍵 (/usr/share/keyrings・/etc/apt/trusted.gpg.d)
#              ② 自分で 置いた 鍵 (~/.Cute-Management-Office/根こそぎ解析/gpg-keys/ の .asc・.gpg)
#   ・~/.gnupg は さわらない (一時フォルダの 中 だけで 確かめて、終わったら 消す)
# ------------------------------------------------------------------------------
GPG_USER_KEYS = Path.home() / ".Cute-Management-Office" / "根こそぎ解析" / "gpg-keys"
GPG_SYS_KEYS = ["/usr/share/keyrings", "/etc/apt/trusted.gpg.d"]


def gpg_keyrings(tmp):
    """使える 鍵の 束 (gpgv の --keyring に 渡す) を 集める。.asc は 一時フォルダで 形を 変える"""
    rings = []
    dirs = [Path(d) for d in GPG_SYS_KEYS] + [GPG_USER_KEYS]
    for d in dirs:
        if not d.is_dir():
            continue
        for k in sorted(d.iterdir()):
            if not k.is_file():
                continue
            try:
                head = k.read_bytes()[:64]
            except OSError:
                continue
            if b"-----BEGIN PGP PUBLIC KEY BLOCK-----" in head or k.suffix.lower() == ".asc":
                dst = Path(tmp) / f"k{len(rings)}.gpg"
                code, _ = run_tool(["gpg", "--homedir", tmp, "--batch", "--quiet", "--dearmor", "-o", str(dst), str(k)],
                                   timeout=60)
                if code == 0 and dst.is_file():
                    rings.append((str(dst), str(k)))
            elif k.suffix.lower() in (".gpg", ".kbx", ".pgp"):
                rings.append((str(k), str(k)))
    return rings


def iso_gpg_verify(sumfiles):
    """チェックサムファイルの 署名を 確かめる。戻り値: (文章, まとめ行, 署名OKの ファイル名の 集まり)"""
    out, card, good = [], [], set()
    targets = []
    for f in sumfiles:
        if f.suffix.lower() in (".gpg", ".sig", ".asc"):
            continue
        sig = next((f.parent / (f.name + e) for e in (".gpg", ".sig", ".asc") if (f.parent / (f.name + e)).is_file()), None)
        try:
            clear = b"-----BEGIN PGP SIGNED MESSAGE-----" in f.read_bytes()[:4096]
        except OSError:
            clear = False
        if sig or clear:
            targets.append((f, sig))
    if not targets:
        out.append("  (署名の ファイル (SHA256SUMS.gpg・sha256sum.txt.gpg・.sig・.asc) は なかったよ)\n"
                   "  💡 配布元の 署名の ファイルも ISO と 同じ フォルダに 置くと、GPG で 本物か 確かめるよ\n")
        return "".join(out), card, good
    if not shutil.which("gpgv", path=SEARCH_PATH_TOOLS):
        out.append("  (gpgv が 無いので 署名は 確かめられなかったよ・gpgv で 入るよ)\n")
        return "".join(out), card, good
    tmp = tempfile.mkdtemp(prefix="cute_gpg_")
    TEMP_DIRS.append(tmp)
    os.chmod(tmp, 0o700)
    rings = gpg_keyrings(tmp)
    out.append(f"  使った 鍵の 束: {len(rings)} 個 (この PC の 鍵 + {GPG_USER_KEYS} の 鍵)\n")
    for f, sig in targets:
        args = ["gpgv", "--homedir", tmp, "--status-fd", "1"]
        for r, _src in rings:
            args += ["--keyring", r]
        args += ([str(sig), str(f)] if sig else [str(f)])
        code, res = run_tool(args, timeout=120)
        st = res.splitlines()
        goods = [l.split(" ", 3)[3] if len(l.split(" ", 3)) > 3 else "?" for l in st if l.startswith("[GNUPG:] GOODSIG")]
        fprs = [l.split()[2] for l in st if l.startswith("[GNUPG:] VALIDSIG") and len(l.split()) > 2]
        bad = any(l.startswith("[GNUPG:] BADSIG") for l in st)
        nokey = [l.split()[2] for l in st if l.startswith("[GNUPG:] NO_PUBKEY") and len(l.split()) > 2]
        exp = any(l.startswith(("[GNUPG:] EXPKEYSIG", "[GNUPG:] REVKEYSIG")) for l in st)
        name = f.name + (f" + {sig.name}" if sig else " (クリア署名)")
        if code == 0 and goods:
            good.add(f.name)
            out.append(f"  {name}: ✅ 署名 OK  鍵: {goods[0]}\n      指紋: {fprs[0] if fprs else '?'}\n")
            card.append(f"🔏 GPG 署名: {f.name} ✅ 本物 ({goods[0][:60]})")
        elif bad:
            out.append(f"  {name}: ❌ 署名が 合わない (書きかえられた / こわれた かも)\n")
            card.append(f"🔏 GPG 署名: {f.name} ❌ 合わない")
        elif nokey:
            out.append(f"  {name}: ❓ 鍵が 無いので 確かめられない (鍵の ID: {', '.join(nokey)})\n"
                       f"      💡 配布元の 公開鍵 (.asc) を {GPG_USER_KEYS} に 置いてね (自動では 取らないよ)\n"
                       f"         鍵の 指紋は 配布元の ページで 確かめてから 置いてね\n")
            card.append(f"🔏 GPG 署名: {f.name} ❓ 鍵が 無い ({', '.join(nokey)})")
        else:
            out.append(f"  {name}: ⚠ 確かめられなかった{' (期限切れ・取り消しの 鍵)' if exp else ''}\n")
            card.append(f"🔏 GPG 署名: {f.name} ⚠ 確かめられなかった")
        out.append("      " + "\n      ".join(l for l in st if l.startswith("[GNUPG:]")) + "\n")
    shutil.rmtree(tmp, ignore_errors=True)
    return "".join(out), card, good


def iso_checksum_match(path, hashes):
    """同じ フォルダの SHA256SUMS などに この ISO の 名前が あれば、照合する"""
    names = []
    for pat in ("SHA256SUMS*", "SHA1SUMS*", "MD5SUMS*", "sha256sum*.txt", "md5sum*.txt", "*.sha256",
                "*.sha256sum", "*.sha1", "*.md5", "CHECKSUM*", "*.DIGESTS", "*-CHECKSUM", "sha256sums*"):
        names += [p for p in path.parent.glob(pat) if p.is_file() and p.stat().st_size < 4 * 1024 * 1024]
    out, card = [], []
    names = [p for p in names if p.suffix.lower() not in (".gpg", ".sig", ".asc")] + \
            [p for p in path.parent.glob("*") if p.is_file() and p.suffix.lower() in (".gpg", ".sig", ".asc")
             and p.stat().st_size < 4 * 1024 * 1024 and p.with_suffix("") in names]
    gtext, gcard, gpg_good = iso_gpg_verify(sorted(set(names)))     # 🔏 [Ver.2.5] 先に 署名
    for f in sorted(set(names)):
        if f.suffix.lower() in (".gpg", ".sig", ".asc"):
            continue
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for ln in text.splitlines():
            if path.name not in ln:
                continue
            m = re.search(r"\b([0-9a-fA-F]{32}|[0-9a-fA-F]{40}|[0-9a-fA-F]{64})\b", ln)
            if not m:
                continue
            want = m.group(1).lower()
            algo = {32: "md5", 40: "sha1", 64: "sha256"}[len(want)]
            ok = hashes[algo] == want
            signed = f.name in gpg_good
            out.append(f"  {f.name}: {algo.upper()} → {'✅ 一致 (本物・こわれていない)' if ok else '❌ 不一致 (こわれた / ちがう ISO かも)'}"
                       + (" / 🔏 署名 OK の チェックサム" if signed else "") + "\n")
            card.append(f"🔏 {f.name} と 照合: " + ("✅ 一致" if ok else "❌ 不一致")
                        + (" (GPG 署名 OK = 配布元の 本物 と 同じ)" if ok and signed else ""))
    if not out:
        out.append("  (ISO と 同じ フォルダに、この ISO の 名前が 書かれた チェックサムファイルは なかったよ)\n"
                   "  💡 配布元の SHA256SUMS を ISO と 同じ フォルダに 置くと、自動で 照合するよ\n")
    out.append("\n🔏 GPG の 署名\n" + gtext)
    card += gcard
    return "".join(out), card


def _iso_text(b):
    return b.decode("ascii", "replace").strip() or "-"


def _iso_date(b):
    s = b[:16].decode("ascii", "replace")
    if not s.strip("0 \x00"):
        return "-"
    tz = struct.unpack("b", b[16:17])[0] * 15 if len(b) > 16 else 0
    return f"{s[0:4]}-{s[4:6]}-{s[6:8]} {s[8:10]}:{s[10:12]}:{s[12:14]} (UTC{'+' if tz >= 0 else '-'}{abs(tz) // 60:02d}:{abs(tz) % 60:02d})"


def iso_descriptors(path):
    """ボリューム記述子 と El Torito を 自前で 読む。戻り値: (文章, まとめ行, 起動エントリ)"""
    read = lambda off, ln: read_bytes(path, off, ln)
    out, card, boot_entries = [], [], []
    pvd = None
    joliet = rock = udf = False
    boot_cat = None
    vd_list = []
    terminator = False
    for i in range(16, 80):
        d = read(i * ISO_SECTOR, ISO_SECTOR)
        if len(d) < ISO_SECTOR:
            break
        ident = d[1:6]
        if ident not in (b"CD001", b"BEA01", b"NSR02", b"NSR03", b"TEA01", b"BOOT2", b"CDW02"):
            if terminator:
                break
            continue
        t = d[0]
        if ident == b"CD001":
            name = {0: "ブートレコード", 1: "基本 (PVD)", 2: "追加 (SVD / Joliet)", 3: "パーティション", 255: "終わり"}.get(t, str(t))
            vd_list.append(f"  セクタ {i:>3}: CD001 {name}")
            if t == 0 and d[7:30].startswith(b"EL TORITO"):
                boot_cat = struct.unpack("<I", d[71:75])[0]
            elif t == 1:
                pvd = d
            elif t == 2 and d[88:91] in (b"%/@", b"%/C", b"%/E"):
                joliet = True
            elif t == 255:
                terminator = True
        else:
            vd_list.append(f"  セクタ {i:>3}: {ident.decode()} (UDF の しるし)")
            if ident in (b"NSR02", b"NSR03"):
                udf = True
    if pvd is None:
        return "(ISO9660 の 基本記述子が 見つからなかったよ … ISO ではない / UDF だけ かも)\n", \
               ["❓ ISO9660 の 形では なかったよ"], []
    # Rock Ridge: ルートディレクトリの 中に "SP" / "RR" / "PX" が あるか 見る
    root_lba = struct.unpack("<I", pvd[156 + 2:156 + 6])[0]
    rootdir = read(root_lba * ISO_SECTOR, ISO_SECTOR)
    rock = b"SP\x07\x01\xbe\xef" in rootdir or b"RRIP" in rootdir or b"PX" in rootdir[:300]
    blocks = struct.unpack("<I", pvd[80:84])[0]
    bsize = struct.unpack("<H", pvd[128:130])[0]
    rows = [
        ("システム ID", _iso_text(pvd[8:40])),
        ("ボリューム名", _iso_text(pvd[40:72])),
        ("ボリュームの 大きさ", f"{blocks:,} ブロック × {bsize} = {get_human_size(blocks * bsize)}"),
        ("実ファイルの 大きさ", f"{get_human_size(path.stat().st_size)}"
                             + ("" if path.stat().st_size >= blocks * bsize else "  ⚠ ISO が 途中で 切れている かも (ダウンロード失敗?)")),
        ("ボリュームセット", _iso_text(pvd[190:318])),
        ("発行者", _iso_text(pvd[318:446])),
        ("作った 人 (Data preparer)", _iso_text(pvd[446:574])),
        ("作った ソフト (Application)", _iso_text(pvd[574:702])),
        ("作成日時", _iso_date(pvd[813:830])),
        ("更新日時", _iso_date(pvd[830:847])),
        ("Joliet (Windows の 長い名前)", "✅ あり" if joliet else "なし"),
        ("Rock Ridge (Linux の 権限・リンク)", "✅ あり" if rock else "なし"),
        ("UDF", "✅ あり" if udf else "なし"),
    ]
    out.append("🌸 [ボリューム情報 (自前で 読んだ PVD)]\n" + "".join(f"  {jpad(k, 34)}: {v}\n" for k, v in rows) + "\n")
    out.append("🌸 [ボリューム記述子の 並び]\n" + "\n".join(vd_list) + "\n\n")
    card.append(f"🏷️ ボリューム名「{_iso_text(pvd[40:72])}」 / 作成 {_iso_date(pvd[813:830])}")

    # --- El Torito (起動カタログ) ---
    if boot_cat is None:
        out.append("🌸 [El Torito (CD からの 起動)]\n  起動カタログは ないよ → この ISO は CD / DVD として 起動しない\n\n")
        card.append("🥾 El Torito: なし (起動しない ISO)")
        return "".join(out), card, boot_entries
    cat = read(boot_cat * ISO_SECTOR, ISO_SECTOR)

    def entry(b, platform):
        count = struct.unpack("<H", b[6:8])[0]
        rba = struct.unpack("<I", b[8:12])[0]
        return {"boot": b[0] == 0x88, "media": b[1], "seg": struct.unpack("<H", b[2:4])[0],
                "sys": b[4], "count": count, "rba": rba, "platform": platform}
    plat0 = cat[1]
    valid = cat[30:32] == b"\x55\xaa"
    boot_entries.append(entry(cat[32:64], plat0))
    off = 64
    while off + 32 <= ISO_SECTOR:
        h = cat[off]
        if h not in (0x90, 0x91):
            break
        plat = cat[off + 1]
        n = struct.unpack("<H", cat[off + 2:off + 4])[0]
        off += 32
        for _ in range(n):
            if off + 32 > ISO_SECTOR:
                break
            b = cat[off:off + 32]
            off += 32
            if b[0] == 0x44:
                continue
            boot_entries.append(entry(b, plat))
        if h == 0x91:
            break
    out.append(f"🌸 [El Torito (CD からの 起動カタログ)]\n  カタログの 場所: セクタ {boot_cat}  "
               f"確認キー 55AA: {'✅' if valid else '❌'}\n")
    for k, e in enumerate(boot_entries, 1):
        size = e["count"] * 512
        img = read(e["rba"] * ISO_SECTOR, max(size, 2048))
        if e["platform"] == 0xEF and len(img) >= 512 and img[510:512] == b"\x55\xaa":
            bps = struct.unpack("<H", img[11:13])[0] or 512
            ts = struct.unpack("<H", img[19:21])[0] or struct.unpack("<I", img[32:36])[0]
            if ts and bps * ts > size:
                size = bps * ts
        e["size"] = size
        out.append(f"  ┌ 起動 {k}: {ELTORITO_PLATFORMS.get(e['platform'], hex(e['platform']))}"
                   f"  {'(起動できる)' if e['boot'] else '(起動しない 印)'}\n")
        out.append(f"  │   方式: {ELTORITO_MEDIA.get(e['media'] & 0x0F, e['media'])} / 読み込み セグメント 0x{e['seg']:04X}\n")
        out.append(f"  │   イメージの 場所: セクタ {e['rba']:,}  大きさ {get_human_size(size)}\n")
        out.append(f"  └   中身の 正体: {identify_boot_code(img[:2048]) if e['platform'] != 0xEF else file_magic(img[:65536])[:100]}\n")
    out.append("\n")
    bios = any(e["platform"] == 0x00 and e["boot"] for e in boot_entries)
    uefi = any(e["platform"] == 0xEF for e in boot_entries)
    card.append(f"🥾 CD/DVD 起動: BIOS {'✅' if bios else '❌'} / UEFI {'✅' if uefi else '❌'}")

    # --- efi.img の 中身 ---
    for e in boot_entries:
        if e["platform"] != 0xEF:
            continue
        data = read(e["rba"] * ISO_SECTOR, min(e["size"], 128 * 1024 * 1024))
        if not data:
            continue
        tmpd = tempfile.mkdtemp(prefix="cute_efiimg_")
        TEMP_DIRS.append(tmpd)
        img = Path(tmpd) / "efi.img"
        img.write_bytes(data)
        if shutil.which("mdir"):
            code, listing = run_tool(["mdir", "-/", "-a", "-i", str(img), "::/"])
            out.append(text_section("UEFI 起動イメージ (efi.img) の 中身 (mdir)", listing))
        else:
            seven = shutil.which("7zz") or shutil.which("7z")
            if seven:
                out.append(tool_section("UEFI 起動イメージ (efi.img) の 中身 (7z)", [seven, "l", str(img)]))
        signers = [m.decode() for m in (b"Microsoft Corporation UEFI CA 2011", b"Microsoft UEFI CA 2023",
                                         b"Microsoft Windows Production PCA 2011", b"Windows UEFI CA 2023")
                   if m in data]
        out.append("🌸 [efi.img の セキュアブート署名]\n  " +
                   (("✅ " + ", ".join(signers)) if signers else "⚠ Microsoft の 署名は 見つからなかったよ") + "\n\n")
        shutil.rmtree(tmpd, ignore_errors=True)
        break
    return "".join(out), card, boot_entries


def iso_system_area(path):
    """先頭 32KB (システムエリア) … USB に そのまま 書いて 起動できる ハイブリッド ISO か"""
    size = path.stat().st_size
    text, lcard, parts = layout_report(lambda off, ln: read_bytes(path, off, ln), size, 512, what="ISO")
    sa = read_bytes(path, 0, 32768)
    card = []
    hybrid = sa[510:512] == b"\x55\xaa"
    apm = sa[512:514] == b"PM" or sa[:2] == b"ER"
    if not sa.strip(b"\x00"):
        card.append("💾 USB に そのまま 書いて 起動: ❌ (システムエリアが 空っぽ・ハイブリッドではない)")
    elif hybrid:
        card.append("💾 USB に そのまま 書いて 起動 (ハイブリッド ISO): ✅ (dd / Etcher / cute-USB-write で OK)")
    else:
        card.append("💾 ハイブリッド: ❓ (システムエリアに 何か あるけど MBR ではない)")
    if apm:
        card.append("🍎 Apple のパーティションマップ (Mac 起動用) も あるよ")
    # 🟠 [Ver.2.4] GPT だけの 形 (保護用 MBR 0xEE だけ) は 古い BIOS (TOSHIBA など) が はじく ことが ある
    if hybrid:
        types = [sa[446 + 16 * i + 4] for i in range(4)]
        used = [t for t in types if t]
        if used and all(t == 0xEE for t in used):
            card.append("⚠️ GPT だけの 形 (保護用 MBR 0xEE): 古い BIOS は はじく ことが あるよ "
                        "→ cute-USB-write の「DD だけ」(MBR に 書きかえ) か「ISO まるごと置き方式」を 使ってね")
        elif 0xEE in used:
            card.append("💡 MBR と GPT の 両方を 持つ 形 (ハイブリッド MBR)")
        elif used:
            card.append("✅ MBR の 形 (古い BIOS でも 読める 形)")
    head = "🌸 [システムエリア (先頭 32KB) の 正体]\n  " + file_magic(sa) + "\n\n"
    return head + text, card + [c for c in lcard if "パーティション方式" in c or "ブートコード" in c]


def inspect_iso(iso_path):
    """💿 ISO ファイル そのものの くわしい 解析。戻り値: (文章, まとめ行)"""
    sections, card = [], []
    cute_info("ISO の ハッシュを 計算するよ (SHA-256 / SHA-1 / MD5)")
    hashes = iso_hashes(iso_path)
    sections.append("🌸 [ISO 本体の ハッシュ]\n"
                    f"  SHA-256 : {hashes['sha256']}\n  SHA-1   : {hashes['sha1']}\n  MD5     : {hashes['md5']}\n\n")
    ctext, ccard = iso_checksum_match(iso_path, hashes)
    sections.append("🌸 [チェックサムファイルとの 照合]\n" + ctext + "\n")
    card += ccard or ["🔏 チェックサム照合: 照合ファイルが なかったよ (同じ フォルダに SHA256SUMS を 置くと 自動で 照合)"]
    card.append(f"🔐 SHA-256: {hashes['sha256']}")

    cute_info("ボリューム情報と 起動の しくみ (El Torito) を 読むよ")
    dtext, dcard, _ = iso_descriptors(iso_path)
    sections.append(dtext)
    card += dcard

    cute_info("先頭 32KB (USB 起動用の しくみ) を 読むよ")
    stext, scard = iso_system_area(iso_path)
    sections.append(stext)
    card += scard

    # 道具の 生の 出力 (くらべて 見られるように)
    sections.append(tool_section("file (形式)", ["file", "-b", str(iso_path)]))
    sections.append(tool_section("xorriso El Torito 報告", ["xorriso", "-indev", str(iso_path),
                                                           "-report_el_torito", "plain"], timeout=300))
    sections.append(tool_section("xorriso 再現コマンド (同じ ISO を 作る 設定)", ["xorriso", "-indev", str(iso_path),
                                                                         "-report_el_torito", "as_mkisofs"], timeout=300))
    sections.append(tool_section("xorriso システムエリア 報告", ["xorriso", "-indev", str(iso_path),
                                                              "-report_system_area", "plain"], timeout=300))
    sections.append(tool_section("xorriso PVD 情報", ["xorriso", "-indev", str(iso_path), "-pvd_info"], timeout=300))
    sections.append(tool_section("isoinfo -d (ボリューム記述子)", ["isoinfo", "-d", "-i", str(iso_path)]))
    sections.append(tool_section("fdisk -l (パーティション)", ["fdisk", "-l", str(iso_path)]))
    sections.append(tool_section("sfdisk -d (パーティションの ダンプ)", ["sfdisk", "-d", str(iso_path)]))
    return "".join(sections), card


# ---------- B. 展開した 後 ----------

def _find_ci(root, rels):
    """🔬 [Ver.3.4] 大文字 小文字 気にしないで 探す (efi/microsoft/boot/BCD・EFI/BOOT など)"""
    found = []
    for rel in rels:
        cur = [root]
        for part in rel.split("/"):
            nxt = []
            for c in cur:
                try:
                    nxt += [c / n for n in os.listdir(c) if n.lower() == part.lower()]
                except OSError:
                    pass
            cur = nxt
        found += [p for p in cur if p not in found and "_deep_extract" not in p.parts]
    return found


def _find(root, patterns, limit=200):
    """展開先の 中から 探す (_deep_extract の 中は 見ない)"""
    found = []
    for pat in patterns:
        for p in root.glob(pat):
            if "_deep_extract" in p.parts:
                continue
            if p not in found:
                found.append(p)
            if len(found) >= limit:
                return found
    return found


def iso_verify_sums(root):
    """ISO の 中の md5sum.txt / sha256sum.txt で、中の ファイルを ぜんぶ 照合する"""
    out, card = [], []
    for name in ("md5sum.txt", "MD5SUMS", "sha256sum.txt", "SHA256SUMS", "sha1sum.txt"):
        f = root / name
        if not f.is_file():
            continue
        good, bad, missing = 0, [], []
        lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
        for ln in lines:
            m = re.match(r"^([0-9a-fA-F]{32,64})\s+\*?(.+)$", ln.strip())
            if not m:
                continue
            want, rel = m.group(1).lower(), strip_dot_slash(m.group(2).strip())
            algo = {32: hashlib.md5, 40: hashlib.sha1, 64: hashlib.sha256}.get(len(want))
            target = root / rel
            if algo is None:
                continue
            if not target.is_file():
                missing.append(rel)
                continue
            h = algo()
            try:
                with target.open("rb") as fh:
                    for chunk in iter(lambda: fh.read(4 * 1024 * 1024), b""):
                        h.update(chunk)
            except OSError:
                missing.append(rel)
                continue
            if h.hexdigest() == want:
                good += 1
            else:
                bad.append(rel)
        total = good + len(bad) + len(missing)
        out.append(f"🌸 [{name} で 中身を 照合]\n  ✅ 一致: {good:,} / {total:,}\n")
        for b in bad[:200]:
            out.append(f"  ❌ 不一致: {b}\n")
        for b in missing[:200]:
            out.append(f"  ❓ 見つからない: {b}\n")
        out.append("\n")
        card.append(f"🧾 {name} 照合: " + ("✅ ぜんぶ 一致" if not bad and not missing else f"❌ 不一致 {len(bad)} / 無い {len(missing)}")
                    + f" ({good:,}/{total:,})")
    if not out:
        out.append("🌸 [中身の 照合]\n  (ISO の 中に md5sum.txt / sha256sum.txt は なかったよ)\n\n")
    return "".join(out), card


def iso_boot_menus(root):
    """起動メニュー (GRUB / ISOLINUX / systemd-boot) の 項目と 起動オプション"""
    cfgs = _find(root, ["boot/grub/*.cfg", "boot/grub/*/*.cfg", "boot/grub2/*.cfg", "isolinux/*.cfg",
                        "syslinux/*.cfg", "boot/syslinux/*.cfg", "boot/isolinux/*.cfg", "EFI/BOOT/*.cfg",
                        "EFI/boot/*.cfg", "EFI/*/grub.cfg", "loader/entries/*.conf", "loader/loader.conf",
                        "boot/*/loader/entries/*.conf", "isolinux/*.conf"])
    out = []
    total_entries = 0
    for cfg in sorted(cfgs):
        try:
            text = cfg.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rel = cfg.relative_to(root)
        entries = []
        cur = None
        for ln in text.splitlines():
            s = ln.strip()
            m = re.match(r"""^menuentry\s+['"]([^'"]+)['"]""", s)
            if m:
                cur = {"title": m.group(1), "kernel": "", "opts": "", "initrd": ""}
                entries.append(cur)
                continue
            m = re.match(r"^(label|title)\s+(.+)$", s, re.I)
            if m:
                cur = {"title": m.group(2), "kernel": "", "opts": "", "initrd": ""}
                entries.append(cur)
                continue
            if cur is None:
                continue
            m = re.match(r"^menu\s+label\s+(.+)$", s, re.I)
            if m:
                cur["title"] = m.group(1).replace("^", "")
                continue
            m = re.match(r"^(linux|linuxefi|linux16|kernel)\s+(\S+)\s*(.*)$", s, re.I)
            if m:
                cur["kernel"], cur["opts"] = m.group(2), (cur["opts"] + " " + m.group(3)).strip()
                continue
            m = re.match(r"^(initrd|initrdefi|initrd16)\s+(.+)$", s, re.I)
            if m:
                cur["initrd"] = m.group(2)
                continue
            m = re.match(r"^(append|options)\s+(.+)$", s, re.I)
            if m:
                cur["opts"] = (cur["opts"] + " " + m.group(2)).strip()
        total_entries += len(entries)
        out.append(f"🌸 [起動メニュー: {rel}]  ({len(entries)} 項目)\n")
        for e in entries:
            out.append(f"  ▸ {e['title']}\n")
            if e["kernel"]:
                out.append(f"      カーネル   : {e['kernel']}\n")
            if e["initrd"]:
                out.append(f"      initrd     : {e['initrd']}\n")
            if e["opts"]:
                out.append(f"      オプション : {e['opts']}\n")
        out.append("  ── 設定ファイルの 中身 ──\n")
        out.append("  " + _limit_lines(text, 300).replace("\n", "\n  ") + "\n\n")
    if not out:
        out.append("🌸 [起動メニュー]\n  (設定ファイルは 見つからなかったよ)\n\n")
    return "".join(out), [f"📋 起動メニュー: {len(cfgs)} ファイル / {total_entries} 項目"] if cfgs else []


def iso_kernels(root):
    out, card = [], []
    kernels = [p for p in _find(root, ["**/vmlinuz*", "**/vmlinux*", "**/bzImage", "arch/boot/*/vmlinuz*",
                                       "images/pxeboot/vmlinuz*", "boot/*/linux*", "casper/linux*"])
               if p.is_file() and "squashfs" not in p.name]
    for k in kernels:
        code, info = run_tool(["file", "-b", str(k)])
        out.append(f"  🧠 {k.relative_to(root)}  ({get_human_size(k.stat().st_size)})\n      {info.strip()}\n")
        m = re.search(r"version (\S+)", info)
        if m:
            card.append(f"🧠 カーネル: {m.group(1)}")
    initrds = [p for p in _find(root, ["**/initrd*", "**/initramfs*", "**/initrd.img*"]) if p.is_file()]
    for r in initrds:
        code, info = run_tool(["file", "-b", str(r)])
        out.append(f"  📦 {r.relative_to(root)}  ({get_human_size(r.stat().st_size)})\n      {info.strip()}\n")
    text = "🌸 [カーネル と initrd]\n" + ("".join(out) or "  (見つからなかったよ)\n") + "\n"
    for r in initrds[:4]:
        code, listing = run_tool(["lsinitramfs", "-l", str(r)], timeout=600)
        if code is None:
            text += text_section(f"initrd の 中身: {r.relative_to(root)}", "(lsinitramfs が 無いので スキップ・initramfs-tools-core で 入るよ)")
            continue
        n = len(listing.splitlines())
        mods = len(re.findall(r"\.ko(\.zst|\.xz|\.gz)?$", listing, re.M))
        fw = listing.count("/firmware/")
        text += text_section(f"initrd の 中身: {r.relative_to(root)}  ({n:,} 行 / ドライバ {mods:,} 個 / ファームウェア {fw:,} 個)",
                             _limit_lines(listing, 20000))
    return text, card[:3]


def iso_squashfs(root, mode):
    """squashfs (OS 本体) の 情報・全ファイル一覧・パッケージ一覧。
    mode = 'list' (一覧だけ) / 'full' (全部展開は 深掘り側で するので ここは 一覧と 情報)"""
    out, card = [], []
    stats_rows = []
    sqs = [p for p in _find(root, ["**/*.squashfs", "**/*.sfs", "**/squashfs.img", "**/*.squashfs.img",
                                   "**/airootfs.sfs", "LiveOS/*.img"]) if p.is_file()]
    usq = shutil.which("unsquashfs", path=SEARCH_PATH_TOOLS)
    for sq in sqs:
        rel = sq.relative_to(root)
        if usq is None:
            out.append(text_section(f"squashfs: {rel}", "(unsquashfs が 無いので スキップ・squashfs-tools で 入るよ)"))
            continue
        code, sb = run_tool([usq, "-s", str(sq)], timeout=120)
        comp = re.search(r"Compression (\S+)", sb)
        bsz = re.search(r"Block size (\d+)", sb)
        made = re.search(r"Creation or last append time (.+)", sb)
        out.append(text_section(f"squashfs の 基本情報: {rel}  ({get_human_size(sq.stat().st_size)})", sb))
        cute_info(f"squashfs の 中身を 一覧に しているよ: {rel}")
        code, listing = run_tool([usq, "-lls", str(sq)], timeout=3600)
        rows = parse_unsquashfs_listing(listing)
        files = [r for r in rows if r[0] == "F"]
        total = sum(r[2] for r in files)
        stats_rows += [(k, f"{rel}/{n}", s, m, mo) for k, n, s, m, mo in rows]
        out.append(f"🌸 [squashfs の 全ファイル一覧: {rel}]  (ファイル {len(files):,} 個 / 展開すると {get_human_size(total)})\n")
        out.append("   💡 元の 持ち主 (root/root) と 権限 (setuid など) が そのまま 見られるよ\n")
        out.append(listing.strip() + "\n\n")
        card.append(f"🗜️ squashfs {rel}: {comp.group(1) if comp else '?'} 圧縮 / ファイル {len(files):,} 個 / "
                    f"展開後 {get_human_size(total)}" + (f" / 作成 {made.group(1).strip()}" if made else ""))
        if bsz:
            pass
    for mf in _find(root, ["**/*.manifest", "**/filesystem.packages", "**/*.packages"]):
        try:
            text = mf.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        n = len([x for x in text.splitlines() if x.strip()])
        out.append(text_section(f"入っている パッケージ: {mf.relative_to(root)}  ({n:,} 個)", text))
        card.append(f"📦 パッケージ一覧 {mf.name}: {n:,} 個")
    for sf in _find(root, ["**/filesystem.size"]):
        try:
            v = int(sf.read_text().strip())
            out.append(text_section(f"インストール後の 大きさ: {sf.relative_to(root)}", f"{v:,} Bytes ({get_human_size(v)})"))
        except (OSError, ValueError):
            pass
    if not sqs:
        out.append("🌸 [squashfs]\n  (squashfs は 入っていなかったよ)\n\n")
    if mode == "full" and sqs:
        out.append("💡 squashfs は「全部展開」を 選んだので、4. 圧縮の 中の 圧縮 と 6. ファイル一覧 にも 中身が 入っているよ\n\n")
    return "".join(out), card, stats_rows


# ------------------------------------------------------------------------------
# 🪟 [Ver.2.5] Windows の ISO を 根こそぎ (ご本人 2026-12-01「これでは 根こそぎ ではない」)
#   ・wim / esd の 中の 全部の ファイル (イメージ 1 番は 全部・2 番から は 1 番との ちがい)
#   ・wim の 中の wim (Winre.wim など) も 取り出して 同じ ように 根こそぎ (3 段 まで)
#   ・起動の 係の 中身 (winpeshl.ini・startnet.cmd・ReAgent.xml・RecEnv.exe・setup.exe)
#   ・起動の 設定 (BCD) の 中の 文字 (どの wim を 起動 するか)
#   ・BIOS / UEFI / セキュアブート (2011 と 2023 の 証明書) / 修復に 使える 回復環境 / 4GB の かべ
# ------------------------------------------------------------------------------
WIM_NEST_MAX = 3
WIM_KEY_TEXT = ["windows/system32/winpeshl.ini", "windows/system32/startnet.cmd",
                "windows/system32/recovery/reagent.xml", "windows/system32/recovery/winre.xml",
                "sources/recovery/recenv.ini"]
WIM_KEY_EXIST = ["sources/recovery/recenv.exe", "setup.exe", "sources/setup.exe", "sources/setuphost.exe",
                 "windows/system32/recovery/winre.wim", "windows/system32/winload.efi", "windows/system32/winload.exe",
                 "windows/boot/efi/bootmgfw.efi", "windows/system32/ntoskrnl.exe"]


def _wim_time(s):
    try:
        return datetime.strptime(s.strip(), "%a %b %d %H:%M:%S %Y UTC").timestamp()
    except ValueError:
        return 0


def wim_entries(wim, idx):
    """wimdir --detailed を 読んで [{path, kind, size, mtime, sha1}] に する"""
    code, text = run_tool(["wimdir", str(wim), str(idx), "--detailed"], timeout=7200)
    rows, cur = [], None
    for ln in text.splitlines():
        s = ln.strip()
        if s.startswith("Full Path"):
            if cur:
                rows.append(cur)
            cur = {"path": s.split("=", 1)[1].strip().strip('"').lstrip("/"), "attr": 0, "size": 0,
                   "mtime": 0, "sha1": "", "_sz": False, "_h": False}
        elif cur is None:
            continue
        elif s.startswith("Attributes") and "=" in s:
            try:
                cur["attr"] = int(s.split("=", 1)[1].strip(), 16)
            except ValueError:
                pass
        elif s.startswith("Last Write Time") and "=" in s:
            cur["mtime"] = _wim_time(s.split("=", 1)[1])
        elif s.startswith("Hash") and "=" in s and not cur["_h"]:
            h = s.split("=", 1)[1].strip()
            cur["_h"] = True
            if h.startswith("0x") and set(h[2:]) != {"0"}:
                cur["sha1"] = h[2:]
        elif s.startswith("Uncompressed size") and not cur["_sz"]:
            m = re.search(r"(\d+)", s.split("=", 1)[1])
            cur["_sz"] = True
            cur["size"] = int(m.group(1)) if m else 0
    if cur:
        rows.append(cur)
    for r in rows:
        a = r["attr"]
        r["kind"] = "D" if a & 0x10 else ("L" if a & 0x400 else "F")
    return code, [r for r in rows if r["path"]]


def wim_listing_text(rows):
    lines = []
    for r in rows:
        tag = {"D": "[DIR] ", "L": "[LINK]", "F": "[FILE]"}[r["kind"]]
        t = datetime.fromtimestamp(r["mtime"]).strftime("%Y-%m-%d %H:%M:%S") if r["mtime"] else "-"
        lines.append(f"{tag} {t}  {get_human_size(r['size']) if r['kind'] == 'F' else '-':>11}  {r['size']:>15,}  {r['path']}")
        if r["sha1"] and r["kind"] == "F":
            lines.append(f"{'':69}└ SHA-1 {r['sha1']}")
    return "\n".join(lines)


def wim_stdout(wim, idx, path):
    code, data = run_tool(["wimextract", str(wim), str(idx), "/" + path, "--to-stdout", "--no-acls"],
                          timeout=600, binary=True)
    return data if code == 0 else b""


def wim_pe_version(data):
    key = "ProductVersion".encode("utf-16-le")
    i = data.rfind(key)
    if i < 0:
        return None
    j = i + len(key)
    while j + 1 < len(data) and data[j:j + 2] == b"\0\0":
        j += 2
    k = j
    while k + 1 < len(data) and data[k:k + 2] != b"\0\0":
        k += 2
    return data[j:k].decode("utf-16-le", "replace")[:40]


def utf16_strings(data, minlen=4):
    seen, outl = set(), []
    for m in re.finditer(rb"(?:[\x20-\x7e]\x00){%d,}" % minlen, data):
        s = m.group(0).decode("utf-16-le", "replace")
        if s not in seen:
            seen.add(s)
            outl.append(s)
    return outl


def sb_marks(data):
    found = []
    for name in ("Microsoft Windows Production PCA 2011", "Microsoft Corporation UEFI CA 2011",
                 "Windows UEFI CA 2023", "Microsoft UEFI CA 2023"):
        if name.encode() in data:
            found.append(name)
    return found


def wim_deep(wim, label, depth, out, card, stats_rows, tmp_root):
    """1 つの wim / esd を 根こそぎ (中の wim も)"""
    code, info = run_tool(["wiminfo", str(wim)], timeout=600)
    out.append(text_section(f"Windows イメージ: {label}", info))
    n_img = int((re.search(r"^Image Count:\s*(\d+)", info, re.M) or [0, 1])[1]) if info else 1
    boot_idx = int((re.search(r"^Boot Index:\s*(\d+)", info, re.M) or [0, 0])[1]) if info else 0
    names = re.findall(r"^Name:\s*(.+)$", info, re.M)
    if boot_idx and boot_idx <= len(names):
        card.append(f"🥾 {label}: 起動する イメージは {boot_idx} 番「{names[boot_idx - 1].strip()}」 (全部で {n_img} 個)")
    base = None
    for idx in range(1, n_img + 1):
        cute_info(f"{label} の {idx} 番の 中身を 一覧に しているよ (大きい 時は 数分)")
        code, rows = wim_entries(wim, idx)
        nm = names[idx - 1].strip() if idx - 1 < len(names) else "?"
        files = [r for r in rows if r["kind"] == "F"]
        total = sum(r["size"] for r in files)
        stats_rows += [(r["kind"], f"{label}[{idx}]/{r['path']}", r["size"], r["mtime"], "-") for r in rows]
        head = f"{label} の {idx} 番「{nm}」"
        if base is None:
            out.append(f"🌸 [{head} の 全ファイル一覧]  (ファイル {len(files):,} 個 / 展開すると {get_human_size(total)})\n")
            out.append("   💡 1段目 = 種類 更新日時 大きさ 名前 / 2段目 = wim の 中の SHA-1\n")
            out.append(wim_listing_text(rows) + "\n\n")
            base = {r["path"].lower(): r for r in rows}
        else:
            cur = {r["path"].lower(): r for r in rows}
            add = [cur[k] for k in cur if k not in base]
            gone = [base[k] for k in base if k not in cur]
            chg = [cur[k] for k in cur if k in base and (cur[k]["sha1"] != base[k]["sha1"] or cur[k]["size"] != base[k]["size"])]
            out.append(f"🌸 [{head}: 1 番との ちがい]  (ファイル {len(files):,} 個 / 増えた {len(add):,} / 無い {len(gone):,} / 中身が ちがう {len(chg):,})\n")
            for title, lst in (("➕ 増えた もの", add), ("➖ 1 番に あって ここに 無い もの", gone), ("✏️ 中身が ちがう もの", chg)):
                out.append(f"  {title}\n" + (wim_listing_text(lst) if lst else "  (なし)") + "\n")
            out.append("\n")
        low = {r["path"].lower(): r for r in rows}
        # 起動の 係の 中身
        keys = []
        for k in WIM_KEY_TEXT:
            if k in low and low[k]["kind"] == "F":
                data = wim_stdout(wim, idx, low[k]["path"])
                txt = data.decode("utf-16", "replace") if data[:2] in (b"\xff\xfe", b"\xfe\xff") else data.decode("utf-8", "replace")
                keys.append(f"--- /{low[k]['path']} ---\n{txt.strip() or '(空っぽ)'}")
        ex = []
        for k in WIM_KEY_EXIST:
            if k in low:
                r = low[k]
                v = ""
                if r["path"].lower().endswith((".exe", ".efi")) and r["size"] < 64 * 1024 * 1024:
                    v = wim_pe_version(wim_stdout(wim, idx, r["path"])) or ""
                ex.append(f"  ✅ /{r['path']}  {get_human_size(r['size'])}" + (f"  版 {v}" if v else ""))
            else:
                ex.append(f"  ・ /{k} は 無い")
        out.append(text_section(f"{head} の 起動の 係", "\n".join(ex) + ("\n\n" + "\n\n".join(keys) if keys else "")))
        if idx == boot_idx or n_img == 1:
            role = []
            if "sources/recovery/recenv.exe" in low:
                role.append("修復の 画面 (RecEnv)")
            if "setup.exe" in low or "sources/setup.exe" in low:
                role.append("セットアップ")
            if role:
                card.append(f"🧭 {label} [{idx}] の 中: " + "・".join(role))
        # 中の wim / esd (Winre.wim など)
        nested = [r for r in files if r["path"].lower().endswith((".wim", ".esd")) and r["size"] > 0]
        for r in nested:
            nl = f"{label}[{idx}]/{r['path']}"
            same = idx > 1 and base is not None and r["path"].lower() in base and base[r["path"].lower()]["sha1"] == r["sha1"]
            if "recovery/winre.wim" in r["path"].lower() and not same:
                card.append(f"🩺 修復に 使える 回復環境: {nl} ({get_human_size(r['size'])}) ✅")
            if depth >= WIM_NEST_MAX:
                out.append(text_section(f"中の イメージ: {nl}", f"({WIM_NEST_MAX} 段より 深いので 開かないよ)"))
                continue
            if same:
                out.append(text_section(f"中の イメージ: {nl}", "(1 番と 同じ もの なので 1 番で 調べたよ)"))
                continue
            d = tempfile.mkdtemp(prefix="cute_wim_", dir=tmp_root)
            cute_info(f"中の イメージを 取り出して いるよ: {nl}")
            code, msg = run_tool(["wimextract", str(wim), str(idx), "/" + r["path"], f"--dest-dir={d}", "--no-acls"],
                                 timeout=3600)
            got = [p for p in Path(d).iterdir() if p.is_file()] if os.path.isdir(d) else []
            if code == 0 and got:
                wim_deep(got[0], nl, depth + 1, out, card, stats_rows, tmp_root)
            else:
                out.append(text_section(f"中の イメージ: {nl}", f"(取り出せなかったよ)\n{msg}"))
            shutil.rmtree(d, ignore_errors=True)


def iso_windows(root, bcd=True):
    """🪟 Windows の イメージ (wim の 中・起動の 設定)。bcd=False は BCD を 読まない (USB で もう 読んだ 時)"""
    out, card, stats_rows = [], [], []
    wims = _find(root, ["sources/install.wim", "sources/install.esd", "sources/boot.wim", "sources/*.swm"])
    if wims and not shutil.which("wimdir"):
        out.append(text_section("Windows イメージ", "(wimdir が 無いので 中身は 見られないよ・wimtools で 入るよ)"))
    tmp_root = tempfile.mkdtemp(prefix="cute_wimroot_")
    TEMP_DIRS.append(tmp_root)
    for w in wims:
        rel = str(w.relative_to(root))
        if shutil.which("wiminfo") and shutil.which("wimdir"):
            info = run_tool(["wiminfo", str(w)], timeout=300)[1]
            bn = re.findall(r"^Display Name:\s*(.+)$", info, re.M) or re.findall(r"^Name:\s*(.+)$", info, re.M)
            builds = re.findall(r"^Build:\s*(\d+)", info, re.M)
            if bn and "install" in w.name:
                card.append(f"🪟 Windows エディション ({len(bn)}): " + ", ".join(dict.fromkeys(bn))[:200])
            if builds and "install" in w.name:
                card.append(f"🪟 ビルド番号: {builds[0]} → {windows_name('10.0.' + builds[0])}")
            wim_deep(w, rel, 1, out, card, stats_rows, tmp_root)
        else:
            seven = shutil.which("7zz") or shutil.which("7z")
            if seven:
                out.append(tool_section(f"Windows イメージ: {rel} (7z)", [seven, "l", str(w)]))
            else:
                out.append(text_section(f"Windows イメージ: {rel}", "(wiminfo も 7z も 無いので スキップ)"))
        try:
            if w.stat().st_size > 4 * 1024 ** 3 - 1:
                card.append(f"🧱 {rel} は {get_human_size(w.stat().st_size)}: FAT32 の USB には そのまま 入らないよ (4GB の かべ・分割 (swm) か NTFS)")
        except OSError:
            pass
    shutil.rmtree(tmp_root, ignore_errors=True)
    # 🔬 [Ver.3.4] ISO の BCD も ディスクと 同じ 読み方 (全部の 設定・ramdisk の 置き場所)
    if bcd and _find_ci(root, ["boot/bcd", "efi/microsoft/boot/bcd"]):
        try:
            wtext, wcard = windeep_report(run_windeep(root))
            out.append(wtext)
            card += wcard
        except Exception as exc:          # 読めなくても 下の 文字 だけの 読み方は 出す
            out.append(text_section("起動の 設定 (BCD)", f"(くわしく 読めなかった: {exc})"))
    # 🥾 起動の 設定 (BCD) の 中の 文字
    for b in _find_ci(root, ["boot/bcd", "efi/microsoft/boot/bcd"]):
        try:
            data = b.read_bytes()
        except OSError:
            continue
        strs = [s for s in utf16_strings(data) if not re.fullmatch(r"[0-9A-Fa-f{}\-]+", s)]
        out.append(text_section(f"起動の 設定 (BCD): {b.relative_to(root)}", "\n".join("  " + s for s in strs),
                                note="BCD の 中の 文字だけ (どの wim・どの 起動の 係を 使うか)"))
        w = sorted({s for s in strs if s.lower().endswith((".wim", ".efi", ".exe", ".sdi"))})
        if w:
            card.append(f"🥾 BCD ({b.relative_to(root)}) が 使う もの: " + ", ".join(w)[:200])
    # 🥾 BIOS / UEFI / セキュアブートの 準備
    if wims:
        def has(*ps):
            return all(_find(root, [p]) for p in ps)
        bios = all(_find_ci(root, [p]) for p in ("bootmgr", "boot/bcd"))           # 🔬 [Ver.3.4] 大文字 小文字 気にしない (BCD・EFI)
        uefi = all(_find_ci(root, [p]) for p in ("efi/boot/bootx64.efi", "efi/microsoft/boot/bcd"))
        card.append(f"🥾 Windows の 起動: BIOS {'✅' if bios else '❌'} (bootmgr・boot/bcd) / UEFI {'✅' if uefi else '❌'} (bootx64.efi・efi/microsoft/boot/bcd)")
        for e in _find_ci(root, ["efi/boot/bootx64.efi", "bootmgr.efi"]):
            try:
                data = e.read_bytes()
            except OSError:
                continue
            m = sb_marks(data)
            v = wim_pe_version(data)
            note = ""
            if any("2023" in x for x in m) and not any("2011" in x for x in m):
                note = " ⚠ 2023 の 証明書 だけ: 古い PC (2023 の 証明書が 入って いない) は セキュアブート ON だと はじく かも"
            card.append(f"🔐 {e.relative_to(root)}: 署名 {', '.join(m) or '?'}" + (f" / 版 {v}" if v else "") + note)
    for f in _find(root, ["sources/ei.cfg", "sources/idwbinfo.txt", "sources/lang.ini", "autorun.inf"]):
        try:
            out.append(text_section(f"{f.relative_to(root)}", f.read_text(encoding="utf-8", errors="replace")))
        except OSError:
            pass
    return "".join(out), card, stats_rows


def iso_distro(root, probe):
    """ディストリ (中身の OS) の 判定"""
    ex = lambda p: (root / p).exists()
    guess = []
    if ex(".disk/info"):
        try:
            guess.append("📀 " + (root / ".disk/info").read_text(encoding="utf-8", errors="replace").strip())
        except OSError:
            pass
    checks = [("casper", "Ubuntu 系 Live (casper)"), ("live", "Debian Live 系 (live-boot)"),
              ("arch", "Arch Linux 系 (archiso)"), ("LiveOS", "Fedora / RHEL 系 Live"),
              ("images/pxeboot", "Fedora / RHEL 系 インストーラー"), ("sources/install.wim", "Windows インストーラー"),
              ("sources/install.esd", "Windows インストーラー (esd)"), ("boot/x86_64/loader", "openSUSE 系"),
              ("isolinux", "ISOLINUX で BIOS 起動"), ("EFI/BOOT", "UEFI 起動の 入り口あり"),
              ("pool", "パッケージ倉庫 (pool) あり = オフラインで 入れられる"), ("preseed", "自動インストール設定 (preseed)"),
              ("ventoy", "Ventoy"), ("efi/boot", "UEFI 起動の 入り口あり")]
    for p, name in checks:
        if ex(p):
            guess.append(f"🔎 {name}  ({p})")
    for f in (".disk/info", ".disk/release_notes_url", ".disk/casper-uuid-generic", "README.diskdefines",
              ".treeinfo", "media.repo", "arch/version", "version"):
        if ex(f) and (root / f).is_file():
            try:
                guess.append(f"   📝 {f}: " + (root / f).read_text(encoding="utf-8", errors="replace").strip()[:300])
            except OSError:
                pass
    text = "🌸 [中身の 正体 (ディストリ 判定)]\n" + ("\n".join("  " + g for g in guess) if guess else "  (手がかりが なかったよ)") + "\n\n"
    efi_text, efi_card = efi_report((probe or {}).get("efi") or {})
    text += "🌸 [EFI ブートファイル (アーキテクチャ・種類・セキュアブート署名)]\n" + efi_text + "\n"
    card = []
    first = next((g for g in guess if g.startswith("📀")), None) or next((g for g in guess if g.startswith("🔎")), None)
    if first:
        card.append("🐧 中身: " + first.lstrip("📀🔎 ").strip())
    return text, card + efi_card



# ==============================================================================
# 🟠 [Ver.2.4] 新しい Ubuntu (24.04 から) と Linux Mint の ライブの しくみ
#    ・本体の 重ね方 (minimal → standard → live の 3 枚重ね・layerfs-path)
#    ・起動の 文字に boot=casper が ある か (Ubuntu には 無い → ライブの 見分けは /rofs)
#    ・新しい インストーラーの 案内 (install-sources.yaml)
#    ・snap の 最初から 入る もの (seed.yaml) と 前もって 入れた 記録 (preseed の state.json)
#    ・/etc/skel の リンク (ライブの 人を 作る 所で 止まる 原因に なった)・自分で 足した 係 (systemd)
#    (ご本人 2026-11-21: cute-moment の Ubuntu が ローディングで 止まった 件で わかった こと)
# ==============================================================================
def _layer_chain(top_name):
    """minimal.standard.live → [minimal, minimal.standard, minimal.standard.live]"""
    base = top_name[:-len(".squashfs")] if top_name.endswith(".squashfs") else top_name
    chain = [base]
    while "." in base:
        base = base.rsplit(".", 1)[0]
        chain.insert(0, base)
    return [c + ".squashfs" for c in chain]


def _usq_cat(sq, inner):
    usq = shutil.which("unsquashfs", path=SEARCH_PATH_TOOLS)
    if usq is None:
        return None
    code, out = run_tool([usq, "-cat", str(sq), inner], timeout=300)
    return out if code == 0 else None


def _usq_list(sq, inner):
    usq = shutil.which("unsquashfs", path=SEARCH_PATH_TOOLS)
    if usq is None:
        return ""
    code, out = run_tool([usq, "-lls", str(sq), inner], timeout=300)
    return out if code == 0 else ""


def iso_live_details(root):
    out, card = [], []
    casper = root / "casper"
    if not casper.is_dir():
        return "", []
    sqs = sorted(p.name for p in casper.glob("*.squashfs"))
    layered = any(n.startswith("minimal") for n in sqs)
    # ① 起動メニューの 文字 (layerfs-path・boot=casper・persistent・iso-scan)
    cfg_text = ""
    for cfg in _find(root, ["boot/grub/*.cfg", "isolinux/*.cfg", "boot/grub/*/*.cfg"]):
        try:
            cfg_text += cfg.read_text(encoding="utf-8", errors="replace") + "\n"
        except OSError:
            pass
    lines = [l.strip() for l in cfg_text.splitlines() if re.match(r"^\s*(linux|linuxefi|append)\s", l)]
    lp = sorted(set(re.findall(r"layerfs-path=(\S+)", cfg_text)))
    has_bc = any("boot=casper" in l for l in lines)
    rows = [f"本体の ファイル: {', '.join(sqs) or '(なし)'}",
            f"重ねる 形 (3 枚重ね など): {'はい' if layered else 'いいえ (1 枚)'}",
            f"起動メニューの layerfs-path: {', '.join(lp) or '(なし → いちばん 上まで 全部 重ねる)'}",
            f"起動の 文字に boot=casper: {'あり' if has_bc else 'なし'}",
            f"persistent (保存領域): {'あり' if 'persistent' in cfg_text else 'なし'} / "
            f"iso-scan (ISO ファイルから 起動): {'あり' if 'iso-scan' in cfg_text else 'なし'}"]
    if layered:
        tops = lp or [max((n for n in sqs if n.startswith("minimal") and "secureboot" not in n
                           and not re.search(r"\.[a-z]{2}\.squashfs$", n)), key=lambda n: n.count("."), default="")]
        for t in [t for t in tops if t]:
            chain = _layer_chain(Path(t).name)
            miss = [c for c in chain if c not in sqs]
            rows.append(f"重なる 順番 ({t}): {' → '.join(chain)}" + (f"   ❌ 無い 層: {', '.join(miss)}" if miss else ""))
            if miss:
                card.append(f"❌ 起動に 要る 層が 無いよ: {', '.join(miss)} (File system layers are missing に なる)")
    out.append(text_section("ライブの しくみ (casper)", "\n".join("  " + r for r in rows)))
    card.append(f"🐧 ライブ: {'3 枚重ね (Ubuntu 24.04 から の 形)' if layered else '本体 1 枚'} / boot=casper {'あり' if has_bc else 'なし'}")
    if not has_bc:
        card.append("💡 起動の 文字に boot=casper が 無いよ → ライブか どうかは /rofs で 見分けてね (Ubuntu の 形)")
    # ② インストーラーの 案内
    isy = casper / "install-sources.yaml"
    if isy.is_file():
        t = isy.read_text(encoding="utf-8", errors="replace")
        out.append(text_section("新しい インストーラーの 案内 (casper/install-sources.yaml)", t))
        paths = re.findall(r"^[\s-]*path:\s*(\S+)", t, re.M)
        bad = [p for p in paths if p not in sqs]
        card.append(f"🧭 インストーラーの 案内: {', '.join(paths) or '?'}" + (f"  ❌ 無い ファイル: {', '.join(bad)}" if bad else " ✅"))
    # ③ いちばん 上の 層 (または 1 枚) で snap・skel・自分で 足した 係を 見る
    order = _layer_chain(Path(lp[0]).name) if (layered and lp) else ([n for n in sqs if n == "filesystem.squashfs"] or sqs[-1:])
    if layered and not lp:
        order = _layer_chain(tops[0]) if tops and tops[0] else sqs
    layers = [casper / n for n in order if (casper / n).is_file()]
    if not layers or shutil.which("unsquashfs", path=SEARCH_PATH_TOOLS) is None:
        return "".join(out), card
    seed = None
    for sq in reversed(layers):
        seed = _usq_cat(sq, "var/lib/snapd/seed/seed.yaml")
        if seed:
            break
    if seed:
        names = re.findall(r"^\s*-?\s*name:\s*(\S+)", seed, re.M)
        state = None
        for sq in reversed(layers):
            s = _usq_cat(sq, "var/lib/snapd/state.json")
            if s:
                try:
                    state = json.loads(s)
                except ValueError:
                    state = None
                break
        body = f"  最初から 入る snap (seed.yaml): {len(names)} 個\n    " + " ".join(names) + "\n"
        if state:
            d = state.get("data", {})
            pre = d.get("preseeded")
            ss = sorted((d.get("snaps") or {}).keys())
            body += f"  前もって 入れた 記録 (preseed): {'あり' if pre else 'なし'}\n    記録の snap: {' '.join(ss)}\n"
            extra = [s for s in ss if s not in names]
            if pre and extra:
                body += f"  ⚠️ seed.yaml から 外したのに 記録に 残って いる snap: {' '.join(extra)}\n"
                body += "     (ライブでは まだ 動くよ。消すのは インストールした あとが 安全)\n"
                card.append(f"⚠️ snap: seed から 外したのに 前もって 入れた 記録に 残って いる: {' '.join(extra)}")
            card.append(f"📦 snap: 最初から {len(names)} 個 / preseed {'あり' if pre else 'なし'}")
        out.append(text_section("snap (最初から 入る もの と 前もって 入れた 記録)", body))
    # /etc/skel (リンクが あると ライブの 人を 作る 所で 止まる ことが ある)
    skel = "\n".join(l for sq in layers for l in _usq_list(sq, "etc/skel").splitlines() if "etc/skel" in l)
    links = [l for l in skel.splitlines() if l.startswith("l")]
    out.append(text_section("/etc/skel (新しい 人の 部屋の ひな形)", skel or "(なし)"))
    if links:
        card.append(f"⚠️ /etc/skel に リンクが {len(links)} 個: ライブの 人を 作る 所 (adduser) で 止まる ことが あるよ")
    # 自分で 足した 係 (パッケージ ではない /etc/systemd/system の service)
    units = []
    for sq in layers:
        for l in _usq_list(sq, "etc/systemd/system").splitlines():
            m = re.search(r"squashfs-root/etc/systemd/system/([^/\s]+\.service)$", l)
            if m and not l.startswith("l"):
                units.append((sq, m.group(1)))
    if units:
        body = ""
        for sq, u in units:
            t = _usq_cat(sq, f"etc/systemd/system/{u}") or ""
            body += f"  ── {u}  ({sq.name}) ──\n  " + t.strip().replace("\n", "\n  ") + "\n"
        out.append(text_section("自分で 足した 係 (/etc/systemd/system の service)", body,
                                note="Condition の 行で ライブ / インストール後 の どちらで 動くかが わかるよ"))
        card.append(f"⚙️ 自分で 足した 係: {len(units)} 個 ({', '.join(u for _, u in units[:5])})")
    return "".join(out), card


def inspect_iso_tree(root, sq_mode):
    """💿 展開した ISO の 中身を くわしく 解析。戻り値: (文章, まとめ行, squashfs の 一覧行)"""
    parts, card = [], []
    probe = run_probe(root, as_root=False)
    t, c = iso_distro(root, probe)
    parts.append(t)
    card += c
    cute_info("md5sum.txt などで 中身を 照合しているよ")
    t, c = iso_verify_sums(root)
    parts.append(t)
    card += c
    t, c = iso_boot_menus(root)
    parts.append(t)
    card += c
    cute_info("ライブの しくみ (重ね方・snap・自分で 足した 係) を 調べているよ")
    t, c = iso_live_details(root)           # 🟠 [Ver.2.4] 新しい Ubuntu / Mint の ライブ
    parts.append(t)
    card += c
    cute_info("カーネルと initrd を 調べているよ")
    t, c = iso_kernels(root)
    parts.append(t)
    card += c
    cute_info("Windows の イメージ (wim の 中・中の wim・起動の 設定) を 調べているよ")
    t, c, win_rows = iso_windows(root)     # 🪟 [Ver.2.5] wim の 中まで 根こそぎ
    parts.append(t)
    card += c
    cute_info("squashfs (OS 本体) を 調べているよ")
    t, c, sq_rows = iso_squashfs(root, sq_mode)
    parts.append(t)
    card += c
    return "".join(parts), card, sq_rows + win_rows


def copy_iso_contents(iso_path, out_dir, src_dev=None):
    """ISOを読み取り専用でマウントしてコピーする。
    💿 [Ver.3.4] src_dev (光学ドライブ) の 時は ディスクを 直接 つなぐ。読めない ファイルが あっても 止めずに、
       読めなかった ものを 返す (ご本人 2026-12-14: 写した ISO が 短くて boot.wim が 入力/出力エラー)"""
    mount_dir = Path(tempfile.mkdtemp(prefix="cute_iso_mount_"))
    mounted = False
    bad = []
    try:
        if src_dev:
            run_command(["sudo", "mount", "-o", "ro", str(src_dev), str(mount_dir)], check=True)
        else:
            run_command(
                ["sudo", "mount", "-o", "loop,ro", str(iso_path), str(mount_dir)],
                check=True,
            )
        mounted = True
        # cp -a でISO内の属性をできるだけ保つ。コピー先は新規ディレクトリ。
        if src_dev:
            r = run_command(["sudo", "cp", "-a", f"{mount_dir}/.", str(out_dir)])
            if r.returncode != 0:
                bad = [x.strip() for x in (r.stderr or "").splitlines() if x.strip()]
                cute_warn(f"💿 読めなかった ものが {len(bad)} 件 あったよ (止めずに 続けるよ・ログに 書くよ)")
                for x in bad[:5]:
                    cute_warn(x)
        else:
            run_command(["sudo", "cp", "-a", f"{mount_dir}/.", str(out_dir)], check=True)

        # 展開したものを、実行したユーザーの所有物にする（rootのままにしない）。
        # -h: シンボリックリンク自体だけを対象にし、リンク先（展開先の外）には触れない。
        uid, gid = os.getuid(), os.getgid()
        run_command(["sudo", "chown", "-R", "-h", f"{uid}:{gid}", str(out_dir)], check=True)
        # ISO内は読み取り専用の権限が多いので、所有者に読み書き(フォルダは実行)を付ける。
        # chmod -R はシンボリックリンクをたどらない。
        fix = run_command(["chmod", "-R", "u+rwX", str(out_dir)])
        if fix.returncode != 0:
            cute_warn("一部の権限を変更できませんでした（展開自体は完了しています）")
            if fix.stderr:
                cute_warn(fix.stderr.strip().splitlines()[0])
        else:
            cute_ok("展開したファイルの所有者を、いまのユーザーにしました")
    finally:
        if mounted:
            unmount = run_command(["sudo", "umount", str(mount_dir)])
            if unmount.returncode != 0:
                cute_error(f"ISOのマウント解除に失敗しました: {mount_dir}")
                if unmount.stderr:
                    cute_error(unmount.stderr.strip())
        try:
            mount_dir.rmdir()
        except OSError:
            # マウント解除に失敗した場合は、危険なので強制削除しない。
            pass
    return bad


def get_sha256_head(path):
    """SHA-256 と、ファイルの 先頭 4 バイト (ELF / PE の 見分け用) を 1回で 読む"""
    digest = hashlib.sha256()
    head = b""
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            if not head:
                head = chunk[:4]
            digest.update(chunk)
    return digest.hexdigest(), head


def scan_extracted_tree(out_dir):
    """展開した フォルダの 中を ぜんぶ 調べる (一覧・SHA-256・統計)。
    一覧は 2段: 1段目 = 種類・権限・更新日時・大きさ・名前 / 2段目 = SHA-256"""
    total_files = 0
    total_dirs = 0
    total_links = 0
    total_bytes = 0
    records = []
    errors = []
    stats = FileStats()

    all_paths = sorted(out_dir.rglob("*"))
    n_all = max(len(all_paths), 1)
    last = time.time()

    for number, path in enumerate(all_paths, 1):
        rel_path = clean_text(path.relative_to(out_dir))
        # ⏱️ 1秒ごとに ようすを 出す
        now = time.time()
        if now - last >= 1:
            print(f"\r  🩵 ♡ 調べています… {number:,} / {n_all:,} 件   ", end="", flush=True)
            last = now
        try:
            st = path.lstat()
            mode_str = stat.filemode(st.st_mode)
            mtime = fmt_time(st.st_mtime)

            if stat.S_ISLNK(st.st_mode):
                total_links += 1
                target = clean_text(os.readlink(path))
                records.append(fmt_record("L", mode_str, None, mtime, 0, None, rel_path, target, False))
                stats.add("L", rel_path, 0, st.st_mtime, mode_str)
            elif stat.S_ISDIR(st.st_mode):
                total_dirs += 1
                records.append(fmt_record("D", mode_str, None, mtime, 0, None, rel_path, "", False))
                stats.add("D", rel_path, 0, st.st_mtime, mode_str)
            elif stat.S_ISREG(st.st_mode):
                total_files += 1
                total_bytes += st.st_size
                head = b""
                try:
                    digest, head = get_sha256_head(path)
                except OSError as exc:
                    digest = "HASH_ERROR"
                    errors.append(f"{rel_path}: SHA-256計算失敗: {exc}")
                records.append(fmt_record("F", mode_str, None, mtime, st.st_size, digest, rel_path, "", True))
                stats.add("F", rel_path, st.st_size, st.st_mtime, mode_str, head)
            else:
                records.append(fmt_record("O", mode_str, None, mtime, st.st_size, None, rel_path, "", False))
                stats.add("O", rel_path, st.st_size, st.st_mtime, mode_str)
        except OSError as exc:
            errors.append(f"{rel_path}: 情報取得失敗: {exc}")
    print()

    return {
        "files": total_files,
        "dirs": total_dirs,
        "links": total_links,
        "bytes": total_bytes,
        "records": records,
        "errors": errors,
        "stats": stats,
    }


def prune_old_logs(log_dir, keep_path):
    """新しい順に LOG_KEEP_COUNT 個だけ残す。このツールが作ったログ(.log)だけが対象。
    🐛 [修正] 今回 作った ログは 数に 入れず 必ず 残すよ
       (前は ディスクを 6台 以上 一気に 調べると、同じ回の 最初の ログが 消えていた)
    🌐 ログと 同じ 名前の .html も 一緒に 消すよ"""
    if LOG_KEEP_COUNT <= 0:
        return
    CURRENT_RUN_LOGS.add(str(keep_path))
    found = []
    for path in log_dir.glob("*.log"):
        try:
            if path.is_symlink() or not path.is_file() or str(path) in CURRENT_RUN_LOGS:
                continue
            with path.open("r", encoding="utf-8", errors="replace") as stream:
                head = stream.read(1)
            if head not in ("♡", "🎀"):      # このツールのログ以外は触らない
                continue
            found.append((path.stat().st_mtime, path.name, path))
        except OSError:
            continue
    found.sort(reverse=True)                   # 新しい順
    keep_others = max(LOG_KEEP_COUNT - len(CURRENT_RUN_LOGS), 0)
    removed = 0
    for _, _, path in found[keep_others:]:
        try:
            path.unlink()
            removed += 1
            html_twin = path.with_suffix(".html")
            if html_twin.is_file() and not html_twin.is_symlink():
                html_twin.unlink()
        except OSError:
            pass
    if removed:
        cute_info(f"古いログを {removed} 個削除しました（最新 {LOG_KEEP_COUNT} 個を保持）")


def log_writer(func):
    """ログ書き込みの後に、HTML 版を 作って、古いログを整理する。"""
    def wrapper(log_file, *args, **kwargs):
        result = func(log_file, *args, **kwargs)
        try:
            html_file = write_html_report(log_file)
            if html_file:
                cute_ok(f"見やすい HTML 版も 作ったよ: {html_file.name}")
        except Exception as exc:              # HTML が 作れなくても ログは 残っているので 止めない
            cute_warn(f"HTML 版は 作れませんでした: {exc}")
        prune_old_logs(log_file.parent, log_file)
        return result
    wrapper.__name__ = func.__name__
    wrapper.__doc__ = func.__doc__
    return wrapper


# ==============================================================================
# 深掘り解析：アーカイブを再帰展開（安全制限付き）
# - 元ISOは変更しない。展開物はISO展開先/_deep_extract以下に保存。
# - ZIP/TAR系とgzip/bzip2/xz単体圧縮に対応。7z/RAR等は対応ツールがない場合も含め、
#   自動実行せず、未対応としてログに記録する。
# ==============================================================================
import csv
import zipfile
import tarfile
import gzip
import bz2
import lzma

DEEP_MAX_DEPTH = 5
DEEP_MAX_ARCHIVES = 2000
DEEP_MAX_MEMBER_BYTES = 2 * 1024 * 1024 * 1024
DEEP_MAX_TOTAL_BYTES = 20 * 1024 * 1024 * 1024
DEEP_MAX_FILES = 20000


def _is_absolute_member(member_name):
    """先頭が / や C: の 名前か (バックアップの tar で よく ある 形)"""
    name = str(member_name).replace("\\", "/")
    return name.startswith("/") or (len(name) >= 2 and name[1] == ":")


def _safe_archive_target(root, member_name):
    """アーカイブ内パスの traversal (..) を拒否する。
    🐛 [改良] 先頭の / や C: は、ふつうの tar と 同じように 外して、展開先の 中に 出すよ
       (前は 全部 拒否していたので、--absolute-names で 作った バックアップが 1つも 出せなかったよ)"""
    name = str(member_name).replace("\\", "/")     # 🐛 Windows 式の \ を / に (前は \\ を探していた)
    if len(name) >= 2 and name[1] == ":":
        name = name[2:]
    name = name.lstrip("/")
    if not name:
        return None
    parts = [p for p in name.split("/") if p not in ("", ".")]
    if any(p == ".." for p in parts):
        return None
    target = (root / Path(*parts)).resolve()
    try:
        target.relative_to(root.resolve())
    except ValueError:
        return None
    return target



# ==============================================================================
# 🧰 道具の 自動インストール (Ver.2.1)
#    ・このツールで 使う 道具を ぜんぶ 確かめて、足りない ものは 聞かずに 自動で 入れるよ
#    ・管理者パスワードだけは 画面で 聞くよ (キーリングに あれば それを 使う)
#    ・1つ 入らなくても ほかは 入れる / 最後に 入らなかった ものを まとめて 教えるよ
#    ・入れる 時は 質問が 出ない モード (noninteractive) と おすすめ追加なし で 入れるよ
# ==============================================================================
# (説明, 見つかれば OK の コマンド, apt の パッケージ, 代わりの パッケージ)
REQUIRED_TOOLS = [
    # 🧱 基本
    ("file (ファイルの 正体)", ["file"], "file", None),
    ("lsblk / findmnt / wipefs / blkid / sfdisk (ディスクの 基本)", ["lsblk", "findmnt"], "util-linux", None),
    ("wipefs (しるしの 一覧)", ["wipefs"], "util-linux", None),
    ("fdisk (パーティション表)", ["fdisk"], "fdisk", None),
    ("parted (空き領域つきの 表)", ["parted"], "parted", None),
    ("udevadm (デバイスの 情報)", ["udevadm"], "udev", None),
    ("secret-tool (キーリングの パスワード)", ["secret-tool"], "libsecret-tools", None),
    # 🧅 圧縮ファイル
    ("7z/7zz (7z・RAR・CAB・ARJ・LZH・cpio・rpm・wim・dmg・仮想ディスク など)", ["7zz", "7z", "7za"], "7zip", "p7zip-full"),
    ("unar / lsar (RAR・RAR5 を 読む・Ver.3.6)", ["lsar", "unar"], "unar", None),
    ("zstd (.zst)", ["zstd"], "zstd", None),
    ("lz4 (.lz4)", ["lz4"], "lz4", None),
    ("lzip (.lz)", ["lzip"], "lzip", None),
    ("xz (.xz)", ["xz"], "xz-utils", None),
    ("unsquashfs (squashfs・snap)", ["unsquashfs"], "squashfs-tools", None),
    ("bsdtar (そのほかの 形式の 最後の 手段)", ["bsdtar"], "libarchive-tools", None),
    ("dpkg-deb (.deb の 解析)", ["dpkg-deb"], "dpkg", None),
    # 💿 ISO
    ("xorriso (ISO の 起動の しくみ El Torito)", ["xorriso"], "xorriso", None),
    ("isoinfo (ISO の ボリューム情報)", ["isoinfo"], "genisoimage", None),
    ("mtools (ISO の 中の efi.img を のぞく)", ["mdir"], "mtools", None),
    ("lsinitramfs (initrd の 中身一覧)", ["lsinitramfs"], "initramfs-tools-core", None),
    ("wiminfo (Windows ISO の エディション)", ["wiminfo"], "wimtools", None),
    ("gpgv (GPG の 署名の 確かめ・鍵は 作らない)", ["gpgv"], "gpgv", None),
    ("gpg (.asc の 鍵の 形を 変える だけ)", ["gpg"], "gpg", None),
    # 💗 ディスクの 健康・しくみ
    ("smartctl (ディスクの 健康診断 SMART)", ["smartctl"], "smartmontools", None),
    ("nvme (NVMe SSD の 健康診断)", ["nvme"], "nvme-cli", None),
    ("hdparm (SATA ディスクの 情報)", ["hdparm"], "hdparm", None),
    ("sgdisk (GPT の 整合性 チェック)", ["sgdisk"], "gdisk", None),
    ("efibootmgr (この PC の 起動順)", ["efibootmgr"], "efibootmgr", None),
    ("mokutil (セキュアブートの 状態)", ["mokutil"], "mokutil", None),
    ("lsusb (USB の 情報)", ["lsusb"], "usbutils", None),
    # 🔧 ファイルシステム (どれも 読むだけで 使うよ)
    ("dumpe2fs (ext2/3/4)", ["dumpe2fs"], "e2fsprogs", None),
    ("ntfsinfo (NTFS)", ["ntfsinfo"], "ntfs-3g", None),
    ("fsck.fat / fatlabel (FAT)", ["fsck.fat"], "dosfstools", None),
    ("fsck.exfat / dump.exfat (exFAT)", ["fsck.exfat"], "exfatprogs", None),
    ("btrfs (btrfs)", ["btrfs"], "btrfs-progs", None),
    ("xfs_info (xfs)", ["xfs_info"], "xfsprogs", None),
    ("dump.f2fs (f2fs)", ["dump.f2fs"], "f2fs-tools", None),
    ("cryptsetup (LUKS 暗号化の ヘッダ・パスワードで 開ける)", ["cryptsetup"], "cryptsetup", None),
    ("python3-evtx (Windows の イベントログ)", ["evtx_dump.py"], "python3-evtx", None),
    ("pvdisplay / lvs (LVM)", ["pvdisplay"], "lvm2", None),
    ("mdadm (ソフトウェア RAID)", ["mdadm"], "mdadm", None),
]


def _missing_tools():
    """入っていない 道具 (コマンドが 1つも 見つからない もの) の 一覧"""
    return [(label, cmds, pkg, alt) for label, cmds, pkg, alt in REQUIRED_TOOLS
            if not any(shutil.which(c, path=SEARCH_PATH_TOOLS) for c in cmds)]


def _run_streamed(cmd):
    """コマンドの 出力を 1行ずつ 作業ダイアログ (と ようすの 窓) に 流しながら 動かす"""
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                errors="replace", env={**os.environ, "DEBIAN_FRONTEND": "noninteractive"})
    except OSError as exc:
        print(f"    (動かせませんでした: {exc})")
        return -1
    for line in proc.stdout:
        line = line.rstrip()
        if line:
            print(f"    │ {line}")
            work_detail(line)
    return proc.wait()


def ensure_optional_tools():
    """🧰 足りない 道具を 自動で ぜんぶ 入れる (聞かないよ。パスワードだけ 画面で 聞く)"""
    cute_section(0, "道具の 確認と 自動インストール", f"このツールで 使う 道具 {len(REQUIRED_TOOLS)} 種類を 確かめるよ")
    missing = _missing_tools()
    if not missing:
        cute_ok("道具は ぜんぶ そろっています ✨")
        return
    for label, _, pkg, _ in missing:
        cute_info(f"足りない: {label}  → パッケージ {pkg}")

    managers = [
        (["apt-get", "install", "-y", "-q", "--no-install-recommends",
          "-o", "Dpkg::Options::=--force-confdef", "-o", "Dpkg::Options::=--force-confold"], ["apt-get", "update", "-q"]),
        (["dnf", "install", "-y"], None),
        (["pacman", "-S", "--needed", "--noconfirm"], None),
        (["zypper", "--non-interactive", "install"], None),
    ]
    manager = next((item for item in managers if shutil.which(item[0][0])), None)
    if manager is None:
        cute_warn("パッケージマネージャーが 見つからないので 入れられませんでした (その 項目は スキップするよ)")
        return
    if not ask_sudo():
        cute_warn("管理者の 認証が できなかったので、道具は 入れずに 進むよ (その 項目は スキップ)")
        return
    install_cmd, update_cmd = manager
    prefix = [] if os.geteuid() == 0 else ["sudo", "-n", "env", "DEBIAN_FRONTEND=noninteractive"]

    start_busy_notice("🧰 足りない 道具を 自動で 入れているよ")
    try:
        if update_cmd:
            set_progress(3, "パッケージの 一覧を 新しく しています")
            cute_info("パッケージの 一覧を 新しく しているよ (apt-get update)")
            _run_streamed(prefix + update_cmd)
        pkgs = list(dict.fromkeys(pkg for _, _, pkg, _ in missing))
        # まず まとめて 入れる (速い)。だめなら 1つずつ (1つ 失敗しても ほかは 入る)
        set_progress(10, f"{len(pkgs)} 個の パッケージを 入れています")
        cute_info(f"まとめて 入れるよ: {' '.join(pkgs)}")
        if _run_streamed(prefix + install_cmd + pkgs) != 0:
            cute_warn("まとめて 入れられなかったので、1つずつ 入れるよ")
            for n, pkg in enumerate(pkgs, 1):
                set_progress(10 + int(85 * n / len(pkgs)), f"{pkg} を 入れています ({n}/{len(pkgs)})")
                if _run_streamed(prefix + install_cmd + [pkg]) != 0:
                    alt = next((a for _, _, p, a in missing if p == pkg and a), None)
                    if alt:
                        cute_info(f"{pkg} が 入らなかったので 代わりの {alt} を 試すよ")
                        _run_streamed(prefix + install_cmd + [alt])
    finally:
        close_busy_notice()

    still = _missing_tools()
    if still:
        names = "\n".join(f"・{label} ({pkg})" for label, _, pkg, _ in still)
        for label, _, pkg, _ in still:
            cute_warn(f"入らなかった: {label} ({pkg}) → その 項目は スキップして ログに 書くよ")
        show_message("warning", "入らなかった 道具が あるよ",
                     f"次の 道具は 入れられなかったよ 🥺\n{names}\n\nその 項目だけ スキップして 続けるよ")
    else:
        cute_ok("足りなかった 道具を ぜんぶ 入れたよ ✨")


SEARCH_PATH_TOOLS = os.environ.get("PATH", "") + ":/usr/sbin:/sbin:/usr/local/sbin"

# 🧅 [3] 圧縮ファイル で、中に 入っていた時にも 開く 7-Zip の 形式 (exe や 画像などは 開かないよ)
ARCHIVE_7Z_TYPES = {
    "7z", "rar", "rar5", "cab", "arj", "lzh", "cpio", "rpm", "ar", "wim", "xar", "dmg", "squashfs",
    "cramfs", "iso", "udf", "chm", "nsis", "z", "lzma", "lzma86", "zstd", "lz4", "xz", "gzip",
    "bzip2", "tar", "zip", "swm", "split",
}


def deep_extract_archives(out_dir, log_dir, initial=None, top_dest=None, extended=False,
                          max_depth=None, max_files=None, title="ISO", log_prefix="", write_side=True):
    """深掘り展開。
    [1] ISO   : いつもどおり (extended=False)
    [3] 圧縮  : initial = 選んだ ファイル、top_dest = その中身を 出す場所、extended=True で
                zstd / lz4 / lzip / .Z / lzma / squashfs / 7-Zip の いろいろな 形式 / bsdtar も 開くよ。
                圧縮の 中の 圧縮も、max_depth 重まで 最後まで 開くよ"""
    max_depth = max_depth or DEEP_MAX_DEPTH
    max_files = max_files or DEEP_MAX_FILES
    root = Path(out_dir)
    deep_root = root / "_deep_extract"
    deep_root.mkdir(exist_ok=True)
    archive_log = log_dir / f"{log_prefix}archives.csv"
    errors_log = log_dir / f"{log_prefix}deep_errors.log"
    summary_log = log_dir / f"{log_prefix}deep_analysis.log"
    seen = set()
    archive_rows = []
    errors = []
    total_written = 0
    extracted_files = 0
    inspected_archives = 0

    # 7z/7zz supports 7z, RAR and CAB. Use its listing mode to validate every
    # member path and declared size before extraction; never enable link extraction.
    seven_zip = shutil.which("7zz") or shutil.which("7z") or shutil.which("7za")
    lsar_bin, unar_bin = shutil.which("lsar"), shutil.which("unar")     # 📦 [Ver.3.6] RAR

    def list_rar_unar(path):
        """📦 [Ver.3.6] lsar の 一覧 (JSON) を 読んで、危ない パス・リンク・大きすぎ を 先に ことわる"""
        if not (lsar_bin and unar_bin):
            return None, "unar / lsar が 未インストール (パッケージ unar)"
        try:
            r = subprocess.run([lsar_bin, "-j", "--", str(path)], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               stdin=subprocess.DEVNULL, text=True, errors="replace", timeout=120)
            data = json.loads(r.stdout or "{}")
        except (OSError, subprocess.TimeoutExpired, ValueError) as exc:
            return None, f"lsar の 一覧が 読めない: {exc}"
        entries = []
        for e in data.get("lsarContents") or []:
            member = str(e.get("XADFileName") or "")
            if not member:
                continue
            if e.get("XADIsEncrypted"):
                return None, "🔒 パスワード付きの RAR (開けないので とばす)"
            if _safe_archive_target(Path("/tmp/safe-check-root"), member) is None:
                return None, f"危険な RAR パスを拒否: {member}"
            if e.get("XADLinkDestination") or e.get("XADIsLink"):
                return None, f"リンクの メンバーを拒否: {member}"
            is_dir = bool(e.get("XADIsDirectory"))
            try:
                size = int(e.get("XADFileSize") or 0)
            except (TypeError, ValueError):
                return None, f"メンバーサイズを解析できません: {member}"
            if size < 0 or size > DEEP_MAX_MEMBER_BYTES:
                return None, f"巨大メンバーを拒否: {member} ({size} bytes)"
            entries.append({"path": member, "size": size, "is_dir": is_dir})
        if not entries:
            return None, "RAR の 中身を 確認できませんでした" + (f" ({(r.stderr or '').strip()[-200:]})" if r.stderr else "")
        return entries, ""

    def record_error(path, message):
        errors.append(f"{datetime.now().isoformat(timespec='seconds')} | {path} | {message}")

    def copy_limited(src, dst, limit):
        nonlocal total_written, extracted_files
        dst.parent.mkdir(parents=True, exist_ok=True)
        written = 0
        with open(dst, "xb") as out:
            while True:
                chunk = src.read(min(1024 * 1024, limit - written + 1))
                if not chunk:
                    break
                written += len(chunk)
                if written > limit or total_written + written > DEEP_MAX_TOTAL_BYTES:
                    raise ValueError("展開サイズ上限を超過")
                out.write(chunk)
        total_written += written
        extracted_files += 1
        return written

    def safe_name(path):
        return hashlib.sha256(str(path).encode("utf-8", "replace")).hexdigest()[:12] + "_" + path.name

    def rel(path):
        """ログに 書く 名前 (展開先の 中なら 相対、外 (選んだ ファイル) なら そのまま)"""
        try:
            return str(Path(path).relative_to(root))
        except ValueError:
            return str(path)

    def seven_type(path):
        """7-Zip で 開ける 形式なら、その 名前 (Type) を 返すよ"""
        if not seven_zip:
            return ""
        try:
            probe = subprocess.run([seven_zip, "l", "-slt", "--", str(path)], stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True, errors="replace", timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            return ""
        if probe.returncode != 0:
            return ""
        m = re.search(r"^Type = (.+)$", probe.stdout, re.M)
        return m.group(1).strip() if m else ""

    def extended_kind(path, top):
        """🧅 [3] で 使う 形式の 見分け (ファイルの 先頭の しるしで 見るので、拡張子が 無くても 分かるよ)"""
        try:
            with open(path, "rb") as f:
                head = f.read(8)
        except OSError:
            return ""
        if head.startswith(b"\x28\xb5\x2f\xfd"):
            return "ZSTD"
        if head.startswith(b"\x04\x22\x4d\x18"):
            return "LZ4"
        if head.startswith(b"LZIP"):
            return "LZIP"
        if head.startswith(b"\x1f\x9d"):
            return "COMPRESS"
        if head.startswith(b"\x1f\x8b"):
            return "GZIP"
        if head.startswith(b"BZh"):
            return "BZIP2"
        if head.startswith(b"\xfd7zXZ\x00"):
            return "XZ"
        if head[:4] in (b"hsqs", b"sqsh") and shutil.which("unsquashfs", path=SEARCH_PATH_TOOLS):
            return "SQUASHFS"
        if head[:3] == b"\x5d\x00\x00":
            return "LZMA"
        t = seven_type(path)
        # 選んだ ファイル そのものは 7-Zip が 開ける 形式 なら なんでも (仮想ディスクなども)。
        # 中から 出てきた ファイルは、圧縮・まとめの 形式 だけ (exe などは 開かないよ)
        if t and (top or t.lower() in ARCHIVE_7Z_TYPES):
            return "7Z:" + t
        if top and shutil.which("bsdtar"):
            try:
                pr = subprocess.run(["bsdtar", "-tf", str(path)], stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True, errors="replace", timeout=120)
                if pr.returncode == 0 and pr.stdout.strip():
                    return "BSDTAR"
            except (OSError, subprocess.TimeoutExpired):
                pass
        return ""

    def not_really_tar(path):
        """🧅 tarfile.is_tarfile は ゆるくて、ISO なども tar と 言ってしまうので 確かめるよ"""
        try:
            with open(path, "rb") as f:
                f.seek(32769)
                if f.read(5) == b"CD001":             # ISO9660 の しるし
                    return True
            with tarfile.open(path, mode="r:*") as tf:
                return tf.next() is None              # 中身が 1つも 無い tar は tar じゃない
        except Exception:
            return True

    def strip_name(path):
        """1つだけの 圧縮 (.zst など) を 開いた 時の 中身の 名前"""
        name = path.name
        low = name.lower()
        for suf, rep in ((".tzst", ".tar"), (".tlz4", ".tar"), (".tlz", ".tar"), (".taz", ".tar"),
                         (".tgz", ".tar"), (".tbz2", ".tar"), (".txz", ".tar")):
            if low.endswith(suf):
                return name[:-len(suf)] + rep
        for suf in (".zst", ".zstd", ".lz4", ".lz", ".z", ".lzma", ".gz", ".bz2", ".xz"):
            if low.endswith(suf) and len(name) > len(suf):
                return name[:-len(suf)]
        return name + ".中身"

    def tidy_extracted(dest, path):
        """外の 道具で 出した あと: リンクや 特殊ファイルは 作らない (記録して 消す)・上限を 確かめる"""
        nonlocal total_written, extracted_files
        count = 0
        size = 0
        for dirpath, dirnames, filenames in os.walk(dest, followlinks=False):
            for name in dirnames + filenames:
                p = Path(dirpath) / name
                try:
                    st = p.lstat()
                except OSError:
                    continue
                if stat.S_ISLNK(st.st_mode):
                    try:
                        target = os.readlink(p)
                    except OSError:
                        target = "?"
                    record_error(path, f"リンクは 作らないよ (記録だけ): {rel(p)} -> {target}")
                    p.unlink()
                elif stat.S_ISDIR(st.st_mode):
                    continue
                elif not stat.S_ISREG(st.st_mode):
                    record_error(path, f"特殊ファイルは 作らないよ (記録だけ): {rel(p)}")
                    p.unlink()
                else:
                    if st.st_size > DEEP_MAX_MEMBER_BYTES:
                        raise ValueError(f"展開後の巨大ファイルを検出: {rel(p)}")
                    count += 1
                    size += st.st_size
        if count + extracted_files > max_files:
            raise ValueError("展開ファイル数上限を超過（展開後確認）")
        if total_written + size > DEEP_MAX_TOTAL_BYTES:
            raise ValueError("合計展開サイズ上限を超過（展開後確認）")
        extracted_files += count
        total_written += size

    def stream_tool(cmd, target):
        """外の 道具 (zstd -dc など) の 出力を、上限つきで ファイルに 書くよ"""
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        ok = False
        try:
            copy_limited(proc.stdout, target, DEEP_MAX_MEMBER_BYTES)
            ok = True
        finally:
            try:
                proc.stdout.close()
            except OSError:
                pass
            # ふつうに 読み終わったときは 道具が 自分で 終わるのを 待つよ。
            # とちゅうで 失敗 (上限こえ など) したときだけ 止めるね
            if not ok and proc.poll() is None:
                proc.kill()
            err = proc.stderr.read().decode("utf-8", "replace") if proc.stderr else ""
            rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"{cmd[0]} が 失敗しました (終了コード {rc}): {err.strip()[-500:]}")

    def list_external_archive(path, fmt=None):
        """7-Zipの技術的な一覧を読み、危険なパス/巨大な展開を事前に拒否する。
        fmt: 7-Zip の 形式名 (Ar など)。わたすと「その形式で 1重だけ」開くよ
             (わたさないと deb などを 中まで 何重にも まとめて 開いて しまい、一覧が 読めないため)"""
        if not seven_zip:
            return None, "7z/7zz が未インストールです（7z/RAR/CABはスキップ）"
        try:
            result = subprocess.run(
                [seven_zip, "l", "-slt"] + ([f"-t{fmt}"] if fmt else []) + ["--", str(path)],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                errors="replace", timeout=120
            )
        except subprocess.TimeoutExpired:
            return None, "7-Zip一覧取得がタイムアウトしました"
        except OSError as exc:
            return None, f"7-Zip一覧取得失敗: {exc}"
        if result.returncode != 0:
            return None, (result.stderr or result.stdout or "7-Zip一覧取得に失敗").strip()

        # In -slt output, each entry is a blank-line-separated key/value block
        # after the ---------- delimiter.
        output = result.stdout
        if "----------" not in output:
            return None, "7-Zipの一覧形式を解析できません"
        body = output.split("----------", 1)[1]
        entries = []
        for block in re.split(r"\n\s*\n", body):
            fields = {}
            for line in block.splitlines():
                if " = " in line:
                    k, v = line.split(" = ", 1)
                    fields[k.strip()] = v.strip()
            member = fields.get("Path")
            if not member:
                continue
            # Ignore the archive's own header if the tool includes it.
            if os.path.normpath(member) == os.path.normpath(str(path)):
                continue
            target = _safe_archive_target(Path("/tmp/safe-check-root"), member)
            if target is None:
                return None, f"危険な7z/RAR/CABパスを拒否: {member}"
            attrs = fields.get("Attributes", "")
            is_dir = fields.get("Folder") == "+" or attrs.startswith("D")
            # Do not extract Unix symlinks or other link-like entries.
            if "L" in attrs and not is_dir:
                return None, f"リンク属性のメンバーを拒否: {member}"
            try:
                size = int(fields.get("Size", "0") or "0")
            except ValueError:
                return None, f"メンバーサイズを解析できません: {member}"
            if size < 0 or size > DEEP_MAX_MEMBER_BYTES:
                return None, f"巨大メンバーを拒否: {member} ({size} bytes)"
            entries.append({"path": member, "size": size, "is_dir": is_dir})
        if not entries:
            return None, "アーカイブ内のメンバーを確認できませんでした"
        return entries, ""

    def process_archive(path, depth, dest_override=None):
        nonlocal inspected_archives, total_written, extracted_files
        try:
            st = path.lstat()
            if not stat.S_ISREG(st.st_mode) or path.is_symlink():
                return
            key = (str(path.resolve()), st.st_size, st.st_mtime_ns)
            if key in seen:
                return
            seen.add(key)
            if depth > max_depth or inspected_archives >= DEEP_MAX_ARCHIVES:
                return

            kind = ""
            mvol = re.search(r"\.part(\d+)\.rar$", path.name.lower())
            if (mvol and int(mvol.group(1)) > 1) or re.search(r"\.r\d\d$", path.name.lower()):
                return      # 📦 [Ver.3.6] 分かれた RAR の 2 巻目 から は 1 巻目と いっしょに 開く
            try:
                with open(path, "rb") as _fo:
                    _magic = _fo.read(8)
            except OSError:
                _magic = b""
            if _magic.startswith(b"!<arch>\n"):
                return      # 📦 [Ver.3.9] .deb (ar の 形) は 開かない。zipfile が 中の 文字を ZIP の しるしと 見まちがえて ❌ に して いた
            if _magic.startswith(b"Rar!\x1a\x07"):
                kind = "RAR"     # 📦 [Ver.3.6] 先頭の しるしで RAR (名前が .rar で なくても)
            elif zipfile.is_zipfile(path):
                kind = "ZIP"
            elif tarfile.is_tarfile(path) and not (extended and not_really_tar(path)):
                kind = "TAR"
            else:
                suffix = path.name.lower()
                if suffix.endswith(".gz") and not suffix.endswith(".tar.gz"):
                    kind = "GZIP"
                elif suffix.endswith(".bz2") and not suffix.endswith(".tar.bz2"):
                    kind = "BZIP2"
                elif suffix.endswith(".xz") and not suffix.endswith(".tar.xz"):
                    kind = "XZ"
                elif suffix.endswith((".7z", ".rar", ".cab")):
                    kind = {".7z": "7Z", ".rar": "RAR", ".cab": "CAB"}[
                        next(ext for ext in (".7z", ".rar", ".cab") if suffix.endswith(ext))
                    ]
                elif seven_zip:
                    # Detect extensionless or mislabeled 7z/RAR/CAB files using 7-Zip.
                    try:
                        probe = subprocess.run(
                            [seven_zip, "l", "-slt", "--", str(path)],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            errors="replace", timeout=30
                        )
                        if probe.returncode == 0 and "----------" in probe.stdout:
                            lower = probe.stdout.lower()
                            if "type = 7z" in lower:
                                kind = "7Z"
                            elif "type = rar" in lower:
                                kind = "RAR"
                            elif "type = cab" in lower:
                                kind = "CAB"
                    except (OSError, subprocess.TimeoutExpired):
                        pass
                if not kind and extended:
                    kind = extended_kind(path, top=(initial is not None and depth == 1))
                if not kind:
                    return

            if kind in ("7Z", "RAR", "CAB") and not seven_zip and not (kind == "RAR" and lsar_bin and unar_bin):
                inspected_archives += 1
                archive_rows.append({
                    "archive": rel(path), "type": kind, "depth": depth,
                    "status": "SKIPPED", "files_extracted": 0, "bytes_extracted": 0,
                    "destination": "", "detail": "7z/7zz が未インストールです。p7zip/7zip系パッケージを導入してください。",
                })
                record_error(path, f"{kind}を検出しましたが、7z/7zzが未インストールのため展開できません")
                return

            inspected_archives += 1
            dest = dest_override or (deep_root / f"depth_{depth:02d}" / safe_name(path))
            dest.mkdir(parents=True, exist_ok=True)
            count_before = extracted_files
            bytes_before = total_written
            status = "OK"
            detail = ""
            try:
                use_unar = False
                if kind in ("7Z", "RAR", "CAB") or kind.startswith("7Z:"):
                    fmt = kind[3:] if kind.startswith("7Z:") else None
                    entries, list_error = list_external_archive(path, fmt) if seven_zip else (None, "7z が 無い")
                    if entries is None and kind == "RAR":
                        # 📦 [Ver.3.6] 7z で 読めない RAR は unar で
                        entries, list_error2 = list_rar_unar(path)
                        if entries is None:
                            raise ValueError(f"{list_error2} (7z: {list_error[:200]})")
                        use_unar = True
                        detail = "📦 unar で 開いた (7z では 読めなかった)"
                    if entries is None:
                        raise ValueError(list_error)
                    file_entries = [e for e in entries if not e["is_dir"]]
                    declared_bytes = sum(e["size"] for e in file_entries)
                    if len(file_entries) + extracted_files > max_files:
                        raise ValueError("展開ファイル数上限を超過（事前確認）")
                    if total_written + declared_bytes > DEEP_MAX_TOTAL_BYTES:
                        raise ValueError("合計展開サイズ上限を超過（事前確認）")
                    # Preflight all member paths again against the real destination.
                    for entry in entries:
                        if _safe_archive_target(dest, entry["path"]) is None:
                            raise ValueError(f"危険な7z/RAR/CABパスを拒否: {entry['path']}")
                    # Extract to a fresh directory, with symlink/hardlink extraction disabled.
                    if use_unar:
                        result = subprocess.run(
                            [unar_bin, "-q", "-D", "-nr", "-f", "-p", "", "-o", str(dest), "--", str(path)],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True,
                            errors="replace", timeout=900
                        )
                    else:
                        result = subprocess.run(
                            [seven_zip, "x", "-y", "-snl-", "-snh-"] + ([f"-t{fmt}"] if fmt else []) + [f"-o{dest}", "--", str(path)],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            errors="replace", timeout=900
                        )
                    if result.returncode != 0:
                        raise RuntimeError((result.stderr or result.stdout or f"{'unar' if use_unar else '7-Zip'}終了コード {result.returncode}").strip()[-2000:])
                    # Count actual regular files and bytes, enforce limits, and reject links.
                    actual_bytes = 0
                    actual_count = 0
                    for child in dest.rglob("*"):
                        if child.is_symlink():
                            raise ValueError(f"展開されたシンボリックリンクを検出: {child}")
                        if child.is_file():
                            child_size = child.stat().st_size
                            if child_size > DEEP_MAX_MEMBER_BYTES:
                                raise ValueError(f"展開後の巨大ファイルを検出: {child}")
                            actual_bytes += child_size
                            actual_count += 1
                    if actual_count + extracted_files > max_files:
                        raise ValueError("展開ファイル数上限を超過（展開後確認）")
                    if total_written + actual_bytes > DEEP_MAX_TOTAL_BYTES:
                        raise ValueError("合計展開サイズ上限を超過（展開後確認）")
                    extracted_files += actual_count
                    total_written += actual_bytes
                elif kind == "ZIP":
                    abs_count = 0
                    with zipfile.ZipFile(path) as zf:
                        for member in zf.infolist():
                            if member.is_dir():
                                continue
                            if extracted_files >= max_files:
                                raise ValueError("展開ファイル数上限を超過")
                            target = _safe_archive_target(dest, member.filename)
                            if target is None:
                                record_error(path, f"危険なZIPパスを拒否: {member.filename}")
                                continue
                            if _is_absolute_member(member.filename):
                                abs_count += 1
                            mode = (member.external_attr >> 16) & 0xFFFF
                            if stat.S_ISLNK(mode):
                                record_error(path, f"ZIPシンボリックリンクを拒否: {member.filename}")
                                continue
                            if member.file_size > DEEP_MAX_MEMBER_BYTES:
                                record_error(path, f"巨大メンバーを拒否: {member.filename}")
                                continue
                            try:
                                with zf.open(member) as src:
                                    copy_limited(src, target, min(DEEP_MAX_MEMBER_BYTES, member.file_size))
                            except FileExistsError:
                                record_error(path, f"重複出力を拒否: {member.filename}")
                    if abs_count:
                        record_error(path, f"お知らせ: 先頭が / の 名前 {abs_count} 個は、/ を 外して 展開先の 中に 出したよ (ふつうの unzip と 同じ)")
                elif kind == "TAR":
                    abs_count = 0
                    with tarfile.open(path, mode="r:*") as tf:
                        for member in tf:
                            if member.isdir():
                                continue
                            if not member.isfile():
                                record_error(path, f"リンク/特殊ファイルを拒否: {member.name}")
                                continue
                            if extracted_files >= max_files:
                                raise ValueError("展開ファイル数上限を超過")
                            if member.size > DEEP_MAX_MEMBER_BYTES:
                                record_error(path, f"巨大メンバーを拒否: {member.name}")
                                continue
                            target = _safe_archive_target(dest, member.name)
                            if target is None:
                                record_error(path, f"危険なTARパスを拒否: {member.name}")
                                continue
                            if _is_absolute_member(member.name):
                                abs_count += 1
                            src = tf.extractfile(member)
                            if src is None:
                                continue
                            try:
                                with src:
                                    copy_limited(src, target, min(DEEP_MAX_MEMBER_BYTES, member.size))
                            except FileExistsError:
                                record_error(path, f"重複出力を拒否: {member.name}")
                    if abs_count:
                        record_error(path, f"お知らせ: 先頭が / の 名前 {abs_count} 個は、/ を 外して 展開先の 中に 出したよ (ふつうの tar と 同じ)")
                elif kind in ("ZSTD", "LZ4", "LZIP", "COMPRESS"):
                    # 🧅 1つだけの 圧縮 (外の 道具で ほどくよ)。.Z は gzip で ほどけるよ
                    cmd = {"ZSTD": ["zstd", "-dc", "--"], "LZ4": ["lz4", "-dc", "--"],
                           "LZIP": ["lzip", "-dc", "--"], "COMPRESS": ["gzip", "-dc", "--"]}[kind]
                    if not shutil.which(cmd[0]):
                        raise ValueError(f"{cmd[0]} が 未インストールのため 展開できません")
                    if extracted_files >= max_files:
                        raise ValueError("展開ファイル数上限を超過")
                    target = _safe_archive_target(dest, strip_name(path)) or dest / "decompressed_data"
                    stream_tool(cmd + [str(path)], target)
                elif kind == "LZMA":
                    target = _safe_archive_target(dest, strip_name(path)) or dest / "decompressed_data"
                    with lzma.open(path, "rb", format=lzma.FORMAT_ALONE) as src:
                        copy_limited(src, target, DEEP_MAX_MEMBER_BYTES)
                elif kind == "SQUASHFS":
                    # 🧅 squashfs (Live の 中身・snap など)。先に 一覧で 大きさと 数を 確かめるよ
                    usq = shutil.which("unsquashfs", path=SEARCH_PATH_TOOLS)
                    lst = subprocess.run([usq, "-lls", str(path)], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                         text=True, errors="replace", timeout=600)
                    if lst.returncode != 0:
                        raise RuntimeError(f"unsquashfs の 一覧に 失敗: {lst.stderr.strip()[-500:]}")
                    n_files, n_bytes = 0, 0
                    for ln in lst.stdout.splitlines():
                        parts = ln.split()
                        if len(parts) >= 6 and ln[:1] == "-":
                            n_files += 1
                            try:
                                n_bytes += int(parts[2])
                            except ValueError:
                                pass
                    if n_files + extracted_files > max_files:
                        raise ValueError(f"展開ファイル数上限を超過（事前確認: {n_files:,} 個）")
                    if total_written + n_bytes > DEEP_MAX_TOTAL_BYTES:
                        raise ValueError(f"合計展開サイズ上限を超過（事前確認: {get_human_size(n_bytes)}）")
                    r2 = subprocess.run([usq, "-no-progress", "-no-xattrs", "-f", "-d", str(dest), str(path)],
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                        errors="replace", timeout=3600)
                    if r2.returncode != 0:
                        raise RuntimeError(f"unsquashfs が 失敗: {(r2.stderr or r2.stdout).strip()[-800:]}")
                    tidy_extracted(dest, path)
                elif kind == "BSDTAR":
                    # 🧅 最後の 手段: libarchive。「..」や 絶対パスは bsdtar が 自分で 拒否するよ
                    r3 = subprocess.run(["bsdtar", "-xf", str(path), "-C", str(dest), "--no-same-owner"],
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                        errors="replace", timeout=3600)
                    if r3.returncode != 0:
                        raise RuntimeError(f"bsdtar が 失敗: {(r3.stderr or r3.stdout).strip()[-800:]}")
                    tidy_extracted(dest, path)
                else:
                    opener = {"GZIP": gzip.open, "BZIP2": bz2.open, "XZ": lzma.open}[kind]
                    name = path.name
                    for suffix in (".gz", ".bz2", ".xz"):
                        if name.lower().endswith(suffix):
                            name = name[:-len(suffix)] or "decompressed_data"
                            break
                    target = _safe_archive_target(dest, name)
                    if target is None:
                        target = dest / "decompressed_data"
                    if extracted_files >= max_files:
                        raise ValueError("展開ファイル数上限を超過")
                    with opener(path, "rb") as src:
                        copy_limited(src, target, DEEP_MAX_MEMBER_BYTES)
            except Exception as exc:
                status = "ERROR"
                detail = f"{type(exc).__name__}: {exc}"
                record_error(path, detail)
            archive_rows.append({
                "archive": rel(path),
                "type": kind,
                "depth": depth,
                "status": status,
                "files_extracted": extracted_files - count_before,
                "bytes_extracted": total_written - bytes_before,
                "destination": rel(dest),
                "detail": detail,
            })
            if status == "OK":
                for child in sorted(dest.rglob("*")):
                    if child.is_file() and not child.is_symlink():
                        process_archive(child, depth + 1)
        except (OSError, PermissionError) as exc:
            record_error(path, f"{type(exc).__name__}: {exc}")

    if initial is not None:                       # 🧅 [3] 選んだ ファイルから 始めるよ
        for archive_path in initial:
            if top_dest is not None:
                Path(top_dest).mkdir(parents=True, exist_ok=True)
            process_archive(Path(archive_path), 1, dest_override=Path(top_dest) if top_dest else None)
    else:
        initial = []
        for p in root.rglob("*"):
            try:
                if deep_root == p or deep_root in p.parents:
                    continue
                if p.is_file() and not p.is_symlink():
                    initial.append(p)
            except OSError:
                pass
        for archive_path in sorted(initial):
            process_archive(archive_path, 1)

    if not write_side:                           # 🧅 [3] は ログを 1つに まとめるので、別の ファイルは 作らないよ
        return {"archives": inspected_archives, "files": extracted_files, "bytes": total_written,
                "errors": errors, "log": None, "rows": archive_rows}
    with archive_log.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "archive", "type", "depth", "status", "files_extracted",
            "bytes_extracted", "destination", "detail"
        ])
        writer.writeheader()
        writer.writerows(archive_rows)
    errors_log.write_text(
        "\n".join(errors) + "\n" if errors else "深掘り展開中のエラーはありません。\n",
        encoding="utf-8"
    )
    summary_log.write_text(
        f"{title} 深掘り解析サマリー\n"
        f"実行日時: {datetime.now().isoformat(timespec='seconds')}\n"
        f"解析アーカイブ数: {inspected_archives}\n"
        f"追加展開ファイル数: {extracted_files}\n"
        f"追加展開サイズ: {get_human_size(total_written)}\n"
        f"最大再帰深度: {max_depth}\n"
        f"エラー/警告数: {len(errors)}\n"
        f"7z実行ファイル: {seven_zip or '未インストール'}\n"
        + ("対応: ZIP, TAR系, gzip, bzip2, xz, lzma, zstd, lz4, lzip, .Z, squashfs, 7-Zip の 形式 "
           "(7z, RAR, CAB, ARJ, LZH, cpio, rpm, deb, wim, dmg, ISO, 仮想ディスク など), bsdtar\n" if extended else
           "対応: ZIP, TAR系, gzip, bzip2, xz, 7z, RAR, CAB（後者3形式は7z/7zzが必要）\n") +
        "未対応形式は archives.csv / files log を参照してください。\n",
        encoding="utf-8"
    )
    return {
        "archives": inspected_archives,
        "files": extracted_files,
        "bytes": total_written,
        "errors": errors,
        "log": summary_log,
        "rows": archive_rows,
    }

@log_writer
def write_report(log_file, iso_path, out_dir, disk_info, scan, started, finished, mode="iso", deep=None,
                 card=None, detail_text="", detail_title=""):
    """ISO / 圧縮ファイル / .deb の レポート。
    1. ひと目でわかるまとめ → 2. 構造 → 3. 中身の くわしい 解析 → 4. 圧縮の中の圧縮
    → 5. ファイルの 統計 → 6. ファイル一覧 → 7. エラー の 順に 書くよ"""
    titles = {
        "deb": "DEB PACKAGE DEEP ANALYSIS REPORT",
        "archive": "ARCHIVE DEEP ANALYSIS REPORT",
        "iso": "ISO EXTRACTION & DEEP ANALYSIS REPORT",
    }
    source_label = {"deb": ".deb パッケージ", "archive": "圧縮ファイル", "iso": "ISO"}.get(mode, "ISO")
    elapsed = str(finished - started).split(".")[0]
    errors_total = len(scan["errors"]) + (len(deep["errors"]) if deep else 0)

    with log_file.open("w", encoding="utf-8") as w:
        w.write("♡" * 86 + "\n")
        w.write(f" 🎀 CUTE HANDMADE LINUX — {titles.get(mode, titles['iso'])} 🎀\n")
        w.write(f"    {VERSION}   {CREDIT}\n")
        w.write("♡" * 86 + "\n\n")

        # 📖 読み方
        w.write("📖 このログの読み方\n")
        w.write("  1. ひと目でわかるまとめ … まずここだけ 見れば OK\n")
        w.write("  2. 構造の 情報 ........ 道具で 調べた 生の 情報\n")
        w.write("  3. 中身の くわしい 解析 … OS の 正体・起動メニュー・照合 など\n")
        w.write("  4. 圧縮の 中の 圧縮 ..... 何重に なっていたか\n")
        w.write("  5. ファイルの 統計 ...... 種類ごと・大きい順・新しい順 など\n")
        w.write("  6. ファイル一覧 ......... 1段目 = 種類 権限 更新日時 大きさ 名前 / 2段目 = SHA-256\n")
        w.write("  7. エラー\n")
        w.write("  探すときのヒント:  grep '^\\[FILE\\]' ログ名   /   grep -F 'ファイル名' ログ名\n")
        w.write(HTML_HINT())

        # 1. まとめ
        section_rule(w, "1. 🍰 SUMMARY / ひと目でわかるまとめ")
        w.write(f"{source_label:<12}: {iso_path}\n")
        w.write(f"展開先      : {out_dir}\n")
        w.write(f"開始 / 終了 : {started.strftime('%Y-%m-%d %H:%M:%S')} → {finished.strftime('%Y-%m-%d %H:%M:%S')}"
                f"（所要 {elapsed}）\n")
        w.write(f"OS / Python : {platform.platform()} / {platform.python_version()}\n\n")
        if card:
            w.write("💡 わかったこと\n")
            for line in card:
                w.write(f"  {line}\n")
            w.write("\n")
        w.write(f"フォルダ数        : {scan['dirs']:,}\n")
        w.write(f"ファイル数        : {scan['files']:,}\n")
        w.write(f"シンボリックリンク: {scan['links']:,}\n")
        w.write(f"合計サイズ        : {scan['bytes']:,} Bytes ({get_human_size(scan['bytes'])})\n")
        if deep:
            w.write(f"開いた 圧縮       : {deep['archives']:,} 個 (出した ファイル {deep['files']:,} 個 / "
                    f"{get_human_size(deep['bytes'])})\n")
        w.write(f"エラー・注意      : {errors_total} 件\n\n")
        if mode in ("archive", "deb"):
            w.write("※ 展開した ファイルは、実行した ユーザーの 持ち物です。リンク・特殊ファイルは 作っていません。\n\n")
        else:
            w.write("※ 展開後のファイルは、実行したユーザーの所有物に変更しています。\n")
            w.write("  そのため 権限は『展開後の状態』です (setuid などの 元の 権限は squashfs の 一覧で 見られるよ)。\n\n")

        # 2. 構造
        section_rule(w, "2. 💿 STRUCTURE / 構造の 情報" if mode == "iso" else "2. 📦 ARCHIVE INFORMATION / 圧縮ファイルの情報")
        w.write(disk_info + "\n")

        # 3. くわしい 解析
        section_rule(w, f"3. 🔍 DETAILS / {detail_title or '中身の くわしい 解析'}")
        w.write((detail_text or "(この モードでは 2. に まとめて あるよ)\n") + "\n")

        # 4. 圧縮の中の圧縮
        section_rule(w, "4. 🧅 NESTED ARCHIVES / 圧縮の 中の 圧縮 (何重に なっていたか)")
        if deep is None:
            w.write("(深掘りは していません)\n\n")
        else:
            w.write(f"{'重さ':<6} {'形式':<16} {'結果':<7} {'ファイル数':>10} {'大きさ':>11}  圧縮ファイル\n")
            w.write(f"{'':<6} {'':<16} {'':<7} {'':>10} {'':>11}    └ 出した 場所 (メモ)\n")
            w.write("-" * 100 + "\n")
            for row in deep.get("rows", []):
                indent = "  " * (int(row["depth"]) - 1)
                icon = "✅" if row["status"] == "OK" else ("⏭️" if row["status"] == "SKIPPED" else "❌")
                w.write(f"{indent + str(row['depth']) + '重':<6} {row['type']:<16} {icon} {row['status']:<5} "
                        f"{row['files_extracted']:>10,} {get_human_size(row['bytes_extracted']):>11}  {row['archive']}\n")
                memo = f"  ({row['detail']})" if row.get("detail") else ""
                w.write(f"{'':<6} {'':<16} {'':<7} {'':>10} {'':>11}    └ {row['destination']}{memo}\n")
            if not deep.get("rows"):
                w.write("(開ける 形式の ファイルは ありませんでした)\n")
            w.write(f"\n合計: 開いた 圧縮 {deep['archives']:,} 個 / 出した ファイル {deep['files']:,} 個 / "
                    f"{get_human_size(deep['bytes'])} / エラー・注意 {len(deep['errors'])} 件\n")
            if deep["errors"]:
                w.write("\n[エラー・注意 (リンクは 作らずに 記録だけ した もの などを ふくむ)]\n")
                w.write("\n".join(deep["errors"]) + "\n")
            w.write("\n")

        # 5. 統計
        section_rule(w, "5. 📊 STATISTICS / ファイルの 統計")
        if scan.get("stats"):
            w.write(scan["stats"].render())
        w.write("\n")

        # 6. 一覧
        section_rule(w, "6. 📂 FILE LIST / ファイル一覧")
        w.write(file_list_header(False))
        w.write("\n".join(scan["records"]) + "\n\n")

        # 7. エラー
        section_rule(w, "7. 💔 ERRORS / エラー")
        if scan["errors"]:
            w.write("\n".join(scan["errors"]) + "\n")
        else:
            w.write("エラーは ありませんでした ✅\n")
        w.write("\n" + "♡" * 30 + "  END OF REPORT  " + "♡" * 30 + "\n")
        w.write(f"{CREDIT}\n")


def prepare_log_dir(sub=None):
    """ログの 保存先 = 設定の ログの 場所 (はじめは <保存先>/根こそぎ解析/ログ・だめなら ホームに 作るよ)
    📁 [Ver.3.0] sub を わたすと その 下の フォルダー (ISO・圧縮ファイル など)"""
    if sub:
        top = prepare_log_dir()
        return log_kind_dir(top, sub) if top is not None else None
    candidates = [
        log_root_dir(),
        tool_base_dir() / LOG_SUBDIR,
        Path.home() / TOOL_FOLDER_NAME / LOG_SUBDIR,
    ]
    for candidate in candidates:
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            if os.access(candidate, os.W_OK | os.X_OK):
                return candidate
        except OSError:
            continue
    return None


@log_writer
def write_failure_log(log_file, iso_path, out_dir, started, status, detail,
                      source_label="ISO", dest_label="展開先"):
    """途中で失敗・中断した場合でも必ず残す簡易ログ。"""
    with log_file.open("w", encoding="utf-8") as stream:
        stream.write("🎀 CUTE HANDMADE LINUX — INCOMPLETE LOG (とちゅうまでの ログ) 🎀\n")
        stream.write(f"   {VERSION}   {CREDIT}\n\n")
        stream.write(f"状態         : {status}\n")
        stream.write(f"{source_label}          : {iso_path}\n")
        stream.write(f"{dest_label}       : {out_dir}\n")
        stream.write(f"開始日時     : {started.strftime('%Y-%m-%d %H:%M:%S')}\n")
        stream.write(f"記録日時     : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        stream.write(detail + "\n")


def ask_sudo(step=None):
    """sudo認証。キーリングを先に試し、だめなら画面にパスワード入力を出す（ターミナル不要）。
    🐛 [修正] STEP の 番号は 呼ぶ 所が わたすよ (前は どこでも STEP 3 で、番号が ずれていた)"""
    if step is not None:
        cute_section(step, "権限と実行条件を確認", "読み取り専用の マウントや ディスクを 読むのに 必要な 認証です")

    if run_command(["sudo", "-n", "true"]).returncode == 0:
        cute_ok("sudo認証はすでに有効です")
        return True

    user = os.environ.get("USER") or os.environ.get("LOGNAME") or ""
    try:
        secret = run_command(["secret-tool", "lookup", "service", "cute-sudo-password", "user", user])
        password = secret.stdout
        # secret-toolの末尾改行だけを1つ取り除く。空白は保持する。
        if password.endswith("\n"):
            password = password[:-1]
        if secret.returncode == 0 and password:
            auth = run_command(["sudo", "-S", "-p", "", "-v"], input_text=password + "\n")
            password = ""
            if auth.returncode == 0:
                cute_ok("キーリングで認証できました")
                return True
            cute_warn("キーリング認証に失敗しました。画面で入力してもらいます")
    except FileNotFoundError:
        cute_info("secret-toolがないため、画面で入力してもらいます")
    except Exception as exc:
        cute_warn(f"キーリングを利用できません: {exc}")

    for attempt in range(3):
        code, password = _zen(["--password", "--title=🌷 sudo のパスワードを入力してね 🌷"])
        if code != 0 or not password:
            break
        auth = run_command(["sudo", "-S", "-p", "", "-v"], input_text=password + "\n")
        password = ""
        if auth.returncode == 0:
            cute_ok("sudo認証に成功しました")
            return True
        if attempt < 2:
            show_message("warning", "パスワードが違うみたい", f"もう一度 入力してね（{attempt + 2}回目 / 3回まで）")
    cute_error("sudo認証に失敗しました")
    return False


def keep_sudo_alive(stop_event):
    while not stop_event.wait(45):
        result = subprocess.run(
            ["sudo", "-n", "true"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if result.returncode != 0:
            # パスワードをバックグラウンドで尋ねず、安全に停止する。
            return


# ==============================================================================
# 💽 保存媒体モード（本体ディスク / USB を番号で選んで、読み取り専用で根こそぎ解析）
#    ・保存媒体には一切書き込みません（ro マウント / すでにマウント済みならそのまま読むだけ）
#    ・ファイルはコピーせず、その場で一覧・SHA-256 を取ってログに残します
# ==============================================================================
SEARCH_PATH = os.environ.get("PATH", "") + ":/usr/sbin:/sbin:/usr/local/sbin"
ROOT_PREFIX = ["sudo"]  # テスト時のみ空にする

NON_MOUNTABLE_FS = {
    "swap", "crypto_luks", "lvm2_member", "linux_raid_member",
    "ddf_raid_member", "isw_raid_member", "zfs_member", "bitlocker",
}

# root 権限で動く「読み取り専用」スキャナ。1行1JSONで結果を返す。
# -xdev 相当（別ファイルシステムには入らない）。数値のUID/GIDを記録する。
ROOT_SCAN_CODE = r'''
import os, sys, stat, json, hashlib, time

root = sys.argv[1]
do_hash = sys.argv[2] == "1"


def out(obj):
    sys.stdout.write(json.dumps(obj) + "\n")


def sha256_of(path):
    """SHA-256 と 先頭 4 バイト (ELF / PE の 見分け用)"""
    digest = hashlib.sha256()
    head = b""
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            if not head:
                head = chunk[:4]
            digest.update(chunk)
    return digest.hexdigest(), head.hex()


try:
    root_dev = os.lstat(root).st_dev
except OSError as exc:
    out({"t": "e", "m": "%s: %s" % (root, exc)})
    sys.stdout.flush()
    sys.exit(2)

count = 0
total = 0
last = time.time()


def on_error(exc):
    out({"t": "e", "m": "走査エラー %s: %s" % (getattr(exc, "filename", ""), exc.strerror or exc)})


for dirpath, dirnames, filenames in os.walk(root, onerror=on_error):
    keep = []
    for name in sorted(dirnames + filenames):
        path = os.path.join(dirpath, name)
        rel = os.path.relpath(path, root)
        try:
            st = os.lstat(path)
        except OSError as exc:
            out({"t": "e", "m": "%s: 情報取得失敗: %s" % (rel, exc)})
            continue
        try:
            mtime = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(st.st_mtime))
        except (OverflowError, OSError, ValueError):
            mtime = "-"
        rec = {"t": "r", "m": stat.filemode(st.st_mode), "o": str(st.st_uid),
               "g": str(st.st_gid), "p": rel, "s": st.st_size, "h": None, "l": "", "mt": mtime,
               "me": st.st_mtime, "x": ""}
        if stat.S_ISLNK(st.st_mode):
            rec["k"] = "L"
            try:
                rec["l"] = os.readlink(path)
            except OSError as exc:
                rec["l"] = "?"
                out({"t": "e", "m": "%s: リンク先取得失敗: %s" % (rel, exc)})
        elif stat.S_ISDIR(st.st_mode):
            rec["k"] = "D"
            if st.st_dev == root_dev:
                keep.append(name)
        elif stat.S_ISREG(st.st_mode):
            rec["k"] = "F"
            total += st.st_size
            if do_hash:
                try:
                    rec["h"], rec["x"] = sha256_of(path)
                except OSError as exc:
                    rec["h"] = "HASH_ERROR"
                    out({"t": "e", "m": "%s: SHA-256計算失敗: %s" % (rel, exc)})
        else:
            rec["k"] = "O"
        out(rec)
        count += 1
        now = time.time()
        if now - last >= 1:
            out({"t": "p", "n": count, "b": total})
            sys.stdout.flush()
            last = now
    dirnames[:] = keep

out({"t": "done", "n": count})
sys.stdout.flush()
'''


def truthy(value):
    return value in (True, 1, "1", "true", "True")


def node_mountpoints(node):
    mps = node.get("mountpoints")
    if mps is None:
        mps = [node.get("mountpoint")]
    return [m for m in mps if m and str(m).startswith("/")]


def device_model(dev):
    return " ".join(
        part.strip() for part in (dev.get("vendor") or "", dev.get("model") or "") if part and part.strip()
    )


def is_removable(dev):
    tran = (dev.get("tran") or "").lower()
    return tran == "usb" or truthy(dev.get("rm")) or truthy(dev.get("hotplug"))


def read_lsblk():
    cols = "NAME,PATH,TYPE,SIZE,FSTYPE,LABEL,UUID,{mp},RM,HOTPLUG,TRAN,MODEL,VENDOR,SERIAL"
    for mp in ("MOUNTPOINTS", "MOUNTPOINT"):
        try:
            result = run_command(["lsblk", "-J", "-b", "-o", cols.format(mp=mp)])
        except FileNotFoundError:
            return None
        if result.returncode == 0 and result.stdout.strip():
            try:
                return json.loads(result.stdout).get("blockdevices", [])
            except ValueError:
                continue
    return None


def make_entry(node, depth):
    return {
        "name": node.get("name") or "?",
        "path": node.get("path") or f"/dev/{node.get('name')}",
        "size": node.get("size"),
        "fstype": node.get("fstype") or "",
        "label": node.get("label") or "",
        "uuid": node.get("uuid") or "",
        "mountpoints": node_mountpoints(node),
        "type": (node.get("type") or "").lower(),
        "depth": depth,
    }


def flatten_nodes(node, depth, out):
    for child in node.get("children") or []:
        out.append(make_entry(child, depth))
        flatten_nodes(child, depth + 1, out)


def node_is_mountable(entry):
    fstype = entry["fstype"].lower()
    return bool(fstype) and fstype not in NON_MOUNTABLE_FS


def node_skip_reason(entry):
    fstype = entry["fstype"].lower()
    if not fstype:
        return "ファイルシステムを認識できません（未フォーマット / BIOS boot / MSR など）"
    if fstype == "crypto_luks":
        return "暗号化(LUKS)のためファイル一覧は取れません（ヘッダ情報のみ記録）"
    if fstype == "swap":
        return "スワップ領域のためファイルはありません"
    return f"{entry['fstype']} は直接マウントできないため情報のみ記録"


def show_storage_menu(only_img=None):
    """ディスク単位で『本体 / USB / 光学』に分けて表示し、ディスクごとに番号を振る。
    🧱 [Ver.3.7] only_img = {ループの パス: img ファイル} の 時は、その img だけ 出す"""
    devices = read_lsblk()
    if devices is None:
        cute_error("lsblk で保存媒体の一覧を取得できませんでした")
        return []

    groups = {"internal": [], "usb": [], "optical": [], "img": []}
    for dev in devices:
        name = dev.get("name") or ""
        dtype = (dev.get("type") or "").lower()
        if only_img is not None:
            if (dev.get("path") or f"/dev/{name}") in only_img:
                groups["img"].append(dev)
            continue
        if dtype not in ("disk", "rom") or name.startswith(("zram", "ram", "loop")):
            continue
        if dtype == "rom":
            groups["optical"].append(dev)
        elif is_removable(dev):
            groups["usb"].append(dev)
        else:
            groups["internal"].append(dev)

    titles = (
        ("internal", "🖥️  本体ディスク（内蔵）", C.LAVENDER),
        ("usb", "🔌 USB・取り外し可能", C.PEACH),
        ("optical", "💿 光学ドライブ", C.BABYBLUE),
    ) if only_img is None else (("img", "🧱 img ファイル（読む だけで つないだ もの）", C.MINT),)
    items = []
    print()
    for key, title, color in titles:
        print_cute(f"  {title}", color)
        cute_line("─", color, 58)
        if not groups[key]:
            print_cute("     (なし)", C.GRAY)
            print()
            continue
        for dev in groups[key]:
            nodes = []
            if (dev.get("fstype") and not (dev.get("children") or [])):
                nodes.append(make_entry(dev, 1))   # パーティションなしでディスク直にFS
            flatten_nodes(dev, 1, nodes)
            number = len(items) + 1
            dpath = dev.get("path") or f"/dev/{dev.get('name')}"
            item = {
                "no": number, "name": dev.get("name") or "?", "path": dpath,
                "size": dev.get("size"), "group": key, "model": device_model(dev),
                "serial": (dev.get("serial") or "").strip(), "tran": dev.get("tran") or "-",
                "nodes": nodes,
            }
            if key == "img":          # 🧱 [Ver.3.7] img の 名前で 出す・ログも img の 名前で
                imgf = Path(only_img[dpath])
                item["model"] = f"img: {imgf.name}"
                item["tran"] = "img"
                item["tag"] = "IMG_" + imgf.stem
                item["logdir"] = "img_" + sanitize_name(imgf.stem)
                item["img_file"] = str(imgf)
            items.append(item)
            model = item["model"] or "(不明なモデル)"
            print_cute(f"   [{number}] 💽 {dpath}  {model}  {get_human_size(item['size'])}  ({item['tran']})", color)
            if not nodes:
                print_cute("        ・ パーティション / ファイルシステムなし（ディスク情報のみ記録）", C.GRAY)
            for k, entry in enumerate(nodes, 1):
                entry["sel"] = f"{number}-{k}"          # 領域だけ選ぶときの番号 (例: 2-1)
                tag = f"[{entry['sel']}]"
                indent = "      " * 1 + "   " * entry["depth"]
                label = f"「{entry['label']}」" if entry["label"] else ""
                mount_text = f"→ {entry['mountpoints'][0]}" if entry["mountpoints"] else "(未マウント)"
                if node_is_mountable(entry):
                    print_cute(f"{indent}{tag} ✓ {entry['name']}  {get_human_size(entry['size'])}  "
                               f"{entry['fstype']}  {label} {mount_text}", C.MINT)
                else:
                    kind = entry["fstype"] or "不明"
                    print_cute(f"{indent}{tag} ・ {entry['name']}  {get_human_size(entry['size'])}  {kind}  (情報のみ)", C.GRAY)
        print()
    cute_info("✓ = 全ファイル一覧まで取る / ・ = 情報だけ記録")
    cute_info("番号 2 = ディスク全体 / 番号 2-1 = その中の領域だけ（例: 2-1 は 1 番目の領域）")
    return items


def choose_storage_items(items):
    """ディスク全体 (例: 2) と 領域だけ (例: 2-1) を、混ぜて 複数 選べる。
    🧺 [Ver.3.3] チェックの あとに「選んだ もの」の 画面。➕ 足す で 1 つずつ 足せる
       (チェックが 1 つしか 入らない 時でも 複数 選べる ように・ご本人 2026-12-13)"""
    by_no = {item["no"]: item for item in items}
    by_sel = {}
    for item in items:
        for entry in item["nodes"]:
            by_sel[entry["sel"]] = (item, entry)
    rows = []
    for item in items:
        model = item["model"] or ""
        rows.append((str(item["no"]),
                     f"ディスク全体  {item['path']}  {model}  {get_human_size(item['size'])}  ({item['tran']})"))
        for entry in item["nodes"]:
            rows.append((entry["sel"],
                         f"      領域 {entry['sel']}  {entry['name']}  {get_human_size(entry['size'])}  "
                         f"{entry['fstype'] or '不明'}  {entry['label'] or ''}"))
    label_of = dict(rows)

    def to_tokens(picked):
        raw = ",".join(picked)
        normalized = (raw.replace("、", ",").replace("，", ",").replace("　", ",")
                      .replace(" ", ",").replace("－", "-").replace("ー", "-"))
        toks = [t for t in normalized.split(",") if t]
        bad = [t for t in toks if not ((t.isdigit() and int(t) in by_no) or t in by_sel)]
        return [t for t in toks if t not in bad], bad

    chosen = []                                     # 🧺 選んだ 順に (同じ ものは 1 回)
    while not chosen:
        picked = ask_list("🩵 解析するものを選んでね 🩵",
                          "ディスク全体 or 領域だけ を チェックしてね（複数OK） ♡\n"
                          "1 つしか 入らない 時は、次の 画面の「➕ もっと 足す」で 足せるよ",
                          rows, multi=True)
        if picked is None:
            return None
        toks, bad = to_tokens(picked)
        if bad:
            cute_error(f"その番号は選べません: {bad}")
        if not toks:
            show_message("warning", "選ばれていません", "解析するものに チェックを入れてね")
            continue
        chosen = list(dict.fromkeys(toks))

    while True:                                     # 🧺 選んだ もの の 確認 (足す・外す・選び直す)
        sheet = [("__go", f"🌸 この {len(chosen)} 個で 始める")]
        rest = [(i, l) for i, l in rows if i not in chosen]
        if rest:
            sheet.append(("__add", "➕ もっと 足す (1 つずつ)"))
        sheet.append(("__redo", "🔁 はじめから 選び直す"))
        for t in chosen:
            sheet.append(("__del:" + t, f"   ✔ {label_of[t].strip()}   (えらぶと 外すよ)"))
        got = ask_list(f"🧺 選んだ もの ({len(chosen)} 個)",
                       "このまま 始めるなら「🌸 始める」・足すなら「➕」・外したい ものは ✔ の 行を えらんでね ♡",
                       sheet)
        if got is None:
            return None
        g = got[0] if got else ""
        if g == "__go":
            break
        if g == "__redo":
            return choose_storage_items(items)
        if g == "__add":
            add = ask_list("➕ 足す ものを 選んでね", "1 つ えらんで OK ♡ (キャンセルで もどる)", rest)
            if add:
                chosen.append(add[0])
            continue
        if g.startswith("__del:"):
            chosen = [t for t in chosen if t != g[6:]]
            if not chosen:
                return choose_storage_items(items)
            continue

    whole_nos = [int(t) for t in chosen if t.isdigit()]
    part_sels = [t for t in chosen if not t.isdigit()]
    selected = []
    for no in dict.fromkeys(whole_nos):
        item = by_no[no]
        selected.append(dict(item, scope="ディスク全体", tag=item.get("tag", item["name"])))     # 🧱 [Ver.3.7] img は IMG_名前

    # 同じディスクを丸ごと選んだ場合は、その中の領域指定は不要（重複させない）
    partial = {}
    for sel in dict.fromkeys(part_sels):
        item, entry = by_sel[sel]
        if item["no"] in whole_nos:
            continue
        partial.setdefault(item["no"], (item, []))[1].append(entry)
    for item, entries in partial.values():
        names = [e["name"] for e in entries]
        selected.append(dict(
            item,
            nodes=entries,
            scope="領域のみ: " + ", ".join(names),
            tag=f"{item.get('tag', item['name'])}_{'_'.join(names)}",
        ))
    return selected


def ntfs_rescue_parts(entry, mount_path):
    """🩺 [Ver.3.5] Windows の 部屋なら、Cute-rescue が 使う 修復の 部品が 読めるか (読む だけ・sudo で 先頭 だけ 読む)"""
    root = Path(mount_path)
    if not _find_ci(root, ["windows/boot"]):
        return []
    drv = run_command(["findmnt", "-no", "FSTYPE", "--target", str(mount_path)]).stdout.strip() or "?"
    parts = [("Windows/Boot/DVD/EFI/BCD", True), ("Windows/Boot/EFI/bootmgfw.efi", True),
             ("Windows/Boot/DVD/EFI/boot.sdi", False), ("Windows/System32/boot.sdi", False), ("Windows/Boot/PCAT/bootmgr", False)]
    rows, bad = [], 0
    for rel, must in parts:
        hit = (_find_ci(root, [rel.lower()]) or [None])[0]
        if not hit:
            rows.append(f"      {rel}: なし")
            bad += must
            continue
        r = subprocess.run(["sudo", "-n", "head", "-c", "4096", str(hit)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        okr = r.returncode == 0 and len(r.stdout or b"") > 0
        rows.append(f"      {rel}: {'✅ 読める' if okr else '🗜️ 読めない (Windows の 圧縮)'}")
        bad += must and not okr
    head = (f"🩺 {entry['name']}: Cute-rescue の 修復の 部品 ({drv} で 読んだ) … "
            + ("✅ そろって いるよ (ISO なしで 修復ディスクを 作れる)" if not bad else "⚠ 読めない ものが あるよ"))
    if bad and drv == "fuseblk":
        head += "\n      💡 ntfs-3g で つながった まま だった (使用中で 外せなかった)。ファイルを 閉じて もう 一度 調べると ntfs3 で 読める ことが 多いよ"
    return [head] + rows


@contextmanager
def readonly_access(item):
    """すでにマウント済みならそこを読むだけ。未マウントなら ro で一時マウントする。
    🔌 [Ver.3.5] 本体 (今 動いて いる Linux) 以外の つながって いる 部屋は、いったん 外して 読む だけで つなぎ直して 読む
       (調べる 間に 中身が 変わらない・NTFS は ntfs3 で 読むので Windows の 圧縮も 読める)
       外さない もの: / ・ /boot ・ /home など 本体の 部屋、ライブの USB、ログ・作業の 保存先・この ツールが ある 部屋
       使用中で 外せない 時は つながった まま 読む・調べ終わったら つなぎ直す (ご本人 2026-12-15「本体は だめ だけど 他は 良い」)"""
    back = ""
    if item["mountpoints"]:
        mp0 = item["mountpoints"][0]
        keep = unmount_guard(item, mp0)
        if keep:
            cute_info(f"🔌 {item['path']} は 外さないで 読むよ ({keep})")
        else:
            cute_info(f"🔌 {item['path']} を いったん 外して、読む だけで つなぎ直して 調べるよ (あとで 元に 戻すよ)")
            os.sync()
            if run_command(["sudo", "umount", item["path"]]).returncode == 0:
                back = mp0
            else:
                cute_info(f"🔌 {item['path']} は 使用中で 外せないので、つながった まま 読むよ")
        if not back:
            yield Path(mp0), "すでにマウント済みの場所を読み取りのみで利用（再マウントなし）"
            return
    try:
        with _readonly_mount(item) as got:
            yield got[0], got[1] + (f"・🗜️ ntfs-3g の つながり ({back}) を いったん 外して 読んだ" if back else "")
    finally:
        if back:
            r = run_command(["udisksctl", "mount", "-b", item["path"], "--no-user-interaction"])
            if r.returncode != 0 and not back.startswith(("/media/", "/run/media/")):
                r = run_command(["sudo", "mount", back])
            if r.returncode == 0:
                cute_info(f"🔌 {item['path']} を つなぎ直したよ")
            else:
                cute_error(f"{item['path']} を つなぎ直せなかったよ (ファイルマネージャーで クリックすると つながるよ)")


def unmount_guard(item, mp0):
    """🔌 [Ver.3.5] 外しては いけない 理由 (無い 時は 空)"""
    if len(item.get("mountpoints") or []) > 1:
        return "いくつもの 場所に つながって いる"
    sysmp = ("/", "/boot", "/boot/efi", "/efi", "/home", "/usr", "/var", "/opt", "/srv", "/tmp", "/root",
             "/cdrom", "/rofs", "/isodevice", "/run/live/medium", "/lib/live/mount/medium")
    if mp0 in sysmp or mp0.startswith(("/usr/", "/var/", "/boot/", "/snap/", "/run/live/")):
        return "本体・ライブの 部屋"
    if (item.get("fstype") or "").lower() in ("swap", "squashfs", "iso9660", "udf", ""):
        return "外さない 種類"
    here = []
    try:
        st = load_settings()
        here += [log_root_dir(st), tool_base_dir(st)]
    except Exception:
        pass
    here += [Path(os.environ.get("NEKOSOGI_SELF") or sys.argv[0] or "."), Path.home()]
    mpp = Path(mp0)
    for h in here:
        try:
            hp = Path(h).resolve()
        except OSError:
            continue
        if hp == mpp or mpp in hp.parents:
            return "ログ・作業の 保存先 か この ツールが ある 部屋"
    return ""


@contextmanager
def _readonly_mount(item):
    """未マウントの 部屋を ro で 一時マウントする"""

    mount_dir = Path(tempfile.mkdtemp(prefix="cute_disk_mount_"))
    mounted = False
    try:
        opts = ["ro", "nodev", "nosuid", "noexec"]
        fstype = item["fstype"].lower()
        if fstype in ("ext3", "ext4"):
            opts.append("noload")      # ジャーナルを再生しない（書き込みを避ける）
        elif fstype == "xfs":
            opts.append("norecovery")
        drv = ""
        if fstype == "ntfs":
            # 🗜️ [Ver.3.5] ntfs3 が 先 (Windows の 圧縮 CompactOS の ファイルも 読める ことが 多い)・だめなら いつもの (ntfs-3g)
            if run_command(["sudo", "mount", "-t", "ntfs3", "-o", ",".join(opts), item["path"], str(mount_dir)]).returncode == 0:
                drv = "ntfs3"
        if not drv:
            run_command(["sudo", "mount", "-o", ",".join(opts), item["path"], str(mount_dir)], check=True)
        mounted = True
        yield mount_dir, f"読み取り専用で一時マウント ({','.join(opts)}{'・' + drv if drv else ''})"
    finally:
        if mounted:
            unmount = run_command(["sudo", "umount", str(mount_dir)])
            if unmount.returncode != 0:
                cute_error(f"マウント解除に失敗しました: {mount_dir}")
                if unmount.stderr:
                    cute_error(unmount.stderr.strip())
        try:
            mount_dir.rmdir()
        except OSError:
            pass


def collect_info(commands):
    sections = []
    for title, command in commands:
        sections.append(f"🌸 [{title}]\n")
        tool = command[1] if command[0] == "sudo" else command[0]
        if shutil.which(tool, path=SEARCH_PATH) is None:
            sections.append("(コマンドがインストールされていないためスキップ)\n\n")
            continue
        try:
            result = run_command(command)
            output = (result.stdout or "").strip()
            error = (result.stderr or "").strip()
            if output:
                sections.append(output + "\n")
            if error:
                sections.append(f"[標準エラー]\n{error}\n")
            if result.returncode != 0 and not output and not error:
                sections.append(f"(終了コード {result.returncode})\n")
        except Exception as exc:
            sections.append(f"(情報取得エラー: {exc})\n")
        sections.append("\n")
    return "".join(sections)


def inspect_disk(disk):
    d = disk["path"]
    return collect_info([
        ("lsblk -f (ディスク全体)", ["lsblk", "-f", d]),
        ("lsblk 詳細", ["lsblk", "-o",
                       "NAME,SIZE,TYPE,FSTYPE,LABEL,UUID,PARTUUID,PARTLABEL,RO,RM,HOTPLUG,TRAN,MODEL,VENDOR,SERIAL",
                       d]),
        ("fdisk -l (パーティションテーブル)", ["sudo", "fdisk", "-l", d]),
        ("sfdisk -d (パーティションテーブルのダンプ)", ["sudo", "sfdisk", "-d", d]),
        ("parted (空き領域を含む)", ["sudo", "parted", "-s", d, "unit", "B", "print", "free"]),
        ("udevadm info", ["udevadm", "info", "--query=property", f"--name={d}"]),
        ("smartctl -a (健康状態・SMART)", ["sudo", "smartctl", "-a", d]),
    ])


def inspect_node(entry, mount_path=None):
    path = entry["path"]
    commands = [
        ("blkid", ["sudo", "blkid", path]),
        ("file -s", ["sudo", "file", "-s", "-L", path]),
    ]
    if entry["fstype"].lower() == "crypto_luks":
        commands.append(("cryptsetup luksDump (ヘッダのみ)", ["sudo", "cryptsetup", "luksDump", path]))
    if mount_path is not None:
        commands += [
            ("findmnt", ["findmnt", "-S", path]),
            ("df -hT", ["df", "-hT", str(mount_path)]),
            ("df -i (inode)", ["df", "-i", str(mount_path)]),
        ]
    return collect_info(commands)


RAW_HASH_CODE = r'''
import sys, json, hashlib, time
path = sys.argv[1]
digest = hashlib.sha256()
done = 0
last = time.time()
try:
    with open(path, "rb", buffering=0) as stream:
        while True:
            chunk = stream.read(8 * 1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
            done += len(chunk)
            now = time.time()
            if now - last >= 1:
                print(json.dumps({"t": "p", "b": done}), flush=True)
                last = now
except OSError as exc:
    print(json.dumps({"t": "e", "m": str(exc), "b": done}), flush=True)
    sys.exit(2)
print(json.dumps({"t": "done", "b": done, "h": digest.hexdigest()}), flush=True)
'''


def raw_disk_sha256(disk):
    """ディスク全体（生データ）のSHA-256。root権限で読み取りのみ。"""
    cmd = ROOT_PREFIX + ["python3", "-c", RAW_HASH_CODE, disk["path"]]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, errors="replace", bufsize=1)
    result = {"hash": "", "bytes": 0, "error": ""}
    total = int(disk["size"]) if str(disk.get("size") or "").isdigit() else 0
    try:
        for line in proc.stdout:
            try:
                obj = json.loads(line)
            except ValueError:
                if line.strip():
                    result["error"] += clean_text(line.strip()) + "\n"
                continue
            if obj.get("t") == "p":
                pct = f" ({obj['b'] * 100 / total:.1f}%)" if total else ""
                print(f"\r  🩵 ♡ ディスク全体を読み取り中… {get_human_size(obj['b'])}{pct}   ",
                      end="", flush=True)
            elif obj.get("t") == "e":
                result["error"] += f"{obj.get('m')} (読めたバイト数: {obj.get('b', 0):,})\n"
                result["bytes"] = obj.get("b", 0)
            elif obj.get("t") == "done":
                result["hash"], result["bytes"] = obj["h"], obj["b"]
    except BaseException:
        try:
            proc.terminate()
        except OSError:
            pass
        raise
    finally:
        print()
    proc.wait()
    return result


def clean_text(text):
    """不正なバイト列(サロゲート)を含む名前でもログに書けるようにする。"""
    return str(text).encode("utf-8", "backslashreplace").decode("utf-8")


def file_list_header(with_owner):
    """ファイル一覧の 見出し (持ち主の 列が ある 時と ない 時で 幅を 合わせる)"""
    own = jpad("持ち主(UID:GID)", 16) if with_owner else ""
    first = (f"{jpad('種類', 7)}{jpad('権限', 11)}{own}{jpad('更新日時', 19)}  "
             f"{jrjust('大きさ', 10)} {jrjust('バイト数', 17)}  名前\n")
    pad = 85 if with_owner else 69
    return first + " " * pad + "└ SHA-256 (調べた 時だけ)\n" + "-" * 100 + "\n"



def fmt_record(kind, mode_str, owner, mtime, size, digest, rel, target, do_hash):
    """ファイル一覧の 1件を 2段で 書く (横に 長く ならないように)
    1段目: [種類] 権限 持ち主 更新日時 大きさ バイト数 名前
    2段目: └ SHA-256 (ファイルで、ハッシュを 取った 時だけ)"""
    tag = {"L": "[LINK] ", "D": "[DIR]  ", "F": "[FILE] "}.get(kind, "[OTHER]")
    own = f"{owner:<15} " if owner is not None else ""
    if kind in ("F", "O"):
        size_h = get_human_size(size)
        size_b = f"{size:,}"
    else:
        size_h, size_b = "-", "-"
    name = rel + ("/" if kind == "D" else "") + (f" -> {target}" if kind == "L" else "")
    if kind == "L" and "reparse tag 0x80000017" in (target or ""):
        name += "  🗜️ 圧縮 (Windows の CompactOS・ntfs-3g では 読めない)"     # 🗜️ [Ver.3.5]
    line = f"{tag}{mode_str:<10} {own}{mtime:<19}  {size_h:>10} {size_b:>17}  {name}"
    if do_hash and kind == "F":
        line += "\n" + " " * (85 if owner is not None else 69) + f"└ SHA-256 {digest or '-'}"
    return line


def format_scan_record(kind, mode_str, owner, group, mtime, size, digest, rel, target, do_hash):
    """ディスク用 (持ち主は UID:GID の 数字)"""
    return fmt_record(kind, mode_str, f"{owner}:{group}", mtime, size, digest, rel, target, do_hash)


def scan_tree_as_root(mount_path, do_hash):
    """root権限の読み取り専用スキャナで全ファイルを列挙し、必要ならSHA-256も計算する。"""
    cmd = ROOT_PREFIX + ["python3", "-c", ROOT_SCAN_CODE, str(mount_path), "1" if do_hash else "0"]
    proc = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, errors="replace", bufsize=1,
    )
    counts = {"files": 0, "dirs": 0, "links": 0, "bytes": 0}
    entries = []
    errors = []
    stats = FileStats()
    finished_ok = False
    try:
        for line in proc.stdout:
            line = line.rstrip("\n")
            try:
                obj = json.loads(line)
            except ValueError:
                if line.strip():
                    errors.append(f"[スキャナ出力] {clean_text(line)}")
                continue
            kind = obj.get("t")
            if kind == "r":
                k = obj["k"]
                rel = clean_text(obj["p"])
                target = clean_text(obj.get("l", ""))
                if k == "L":
                    counts["links"] += 1
                elif k == "D":
                    counts["dirs"] += 1
                elif k == "F":
                    counts["files"] += 1
                    counts["bytes"] += obj["s"]
                try:
                    head = bytes.fromhex(obj.get("x") or "")
                except ValueError:
                    head = b""
                stats.add(k, rel, obj["s"], obj.get("me") or 0, obj["m"], head)
                entries.append((rel, format_scan_record(
                    k, obj["m"], obj["o"], obj["g"], obj.get("mt", "-"), obj["s"], obj.get("h"),
                    rel, target, do_hash)))
            elif kind == "e":
                errors.append(clean_text(obj["m"]))
            elif kind == "p":
                print(f"\r  🩵 ♡ 走査中… {obj['n']:,} 件 / {get_human_size(obj['b'])}   ",
                      end="", flush=True)
            elif kind == "done":
                finished_ok = True
    except BaseException:
        try:
            proc.terminate()
        except OSError:
            pass
        raise
    finally:
        print()
    rc = proc.wait()
    if not finished_ok:
        raise RuntimeError(f"スキャナが最後まで完了しませんでした (終了コード {rc})。詳細:\n" + "\n".join(errors[:10]))
    entries.sort(key=lambda e: e[0])
    return {
        "files": counts["files"], "dirs": counts["dirs"], "links": counts["links"],
        "bytes": counts["bytes"], "records": [e[1] for e in entries], "errors": errors,
        "stats": stats,
    }


def sanitize_name(text):
    return "".join(ch if (ch.isalnum() or ch in "-_.") else "_" for ch in text)


def fs_details(entry, mount_path=None):
    """ファイルシステムごとの くわしい 情報 (どれも 読むだけ・書き込みは しないよ)。
    戻り値: (文章, まとめ行リスト)"""
    fst = (entry["fstype"] or "").lower()
    p = entry["path"]
    out, card = [], []
    out.append(tool_section("blkid -p (直接 のぞいた くわしい 情報)", ["blkid", "-p", "-o", "export", p], sudo=True))
    out.append(tool_section("wipefs -n (書かれている しるし 全部・消さないよ)", ["wipefs", "-n", p], sudo=True))
    if fst in ("ext2", "ext3", "ext4"):
        code, txt = run_tool(["dumpe2fs", "-h", p], sudo=True)
        keys = ["Filesystem volume name", "Filesystem UUID", "Filesystem created", "Last mount time",
                "Last write time", "Last mounted on", "Mount count", "Maximum mount count", "Last checked",
                "Filesystem state", "Errors behavior", "Lifetime writes", "Block size", "Block count",
                "Free blocks", "Reserved block count", "Inode count", "Free inodes", "Filesystem features",
                "Filesystem OS type", "Journal size", "Default mount options"]
        kv = dict(re.findall(r"^([A-Za-z][A-Za-z /]+?):\s+(.*)$", txt, re.M))
        jp = {"Filesystem volume name": "ラベル", "Filesystem created": "作った 日", "Last mount time": "最後に つないだ 日",
              "Last write time": "最後に 書いた 日", "Last mounted on": "最後に つないだ 場所", "Mount count": "つないだ 回数",
              "Last checked": "最後の チェック", "Filesystem state": "状態", "Errors behavior": "エラーの 時",
              "Lifetime writes": "今までの 書き込み量", "Filesystem features": "機能"}
        rows = [f"  {jpad(jp.get(k, k), 22)}: {kv[k]}" for k in keys if k in kv]
        out.append(text_section("ext の 大事な 情報 (dumpe2fs から まとめた)", "\n".join(rows)))
        state = kv.get("Filesystem state", "")
        if state and state != "clean":
            card.append(f"⚠ {entry['name']}: ext の 状態が「{state}」(チェックが 必要 かも)")
        out.append(text_section("dumpe2fs -h (生の 出力)", txt))
    elif fst == "ntfs":
        out.append(tool_section("ntfsinfo -m (NTFS の くわしい 情報)", ["ntfsinfo", "-m", "-f", p], sudo=True))
        out.append(tool_section("ntfslabel (ラベル)", ["ntfslabel", "-f", p], sudo=True))
    elif fst == "vfat":
        out.append(tool_section("fsck.fat -n -v (読むだけ チェック・直さないよ)", ["fsck.fat", "-n", "-v", p], sudo=True,
                                note="マウント中だと 書きかけの 差が 出ることが あるよ"))
        out.append(tool_section("fatlabel", ["fatlabel", p], sudo=True))
    elif fst == "exfat":
        code, txt = run_tool(["dump.exfat", p], sudo=True)
        out.append(text_section("dump.exfat (exFAT の 中身の 情報)", txt))
        out.append(tool_section("fsck.exfat -n (読むだけ チェック)", ["fsck.exfat", "-n", p], sudo=True))
    elif fst == "btrfs":
        out.append(tool_section("btrfs filesystem show", ["btrfs", "filesystem", "show", p], sudo=True))
        if mount_path:
            out.append(tool_section("btrfs filesystem usage", ["btrfs", "filesystem", "usage", str(mount_path)], sudo=True))
            out.append(tool_section("btrfs subvolume list", ["btrfs", "subvolume", "list", str(mount_path)], sudo=True))
    elif fst == "xfs":
        out.append(tool_section("xfs_info", ["xfs_info", str(mount_path) if mount_path else p], sudo=True))
    elif fst == "f2fs":
        out.append(tool_section("dump.f2fs", ["dump.f2fs", p], sudo=True, limit=200))
    elif fst in ("iso9660", "udf"):
        out.append(tool_section("isoinfo -d", ["isoinfo", "-d", "-i", p], sudo=True))
    elif fst == "lvm2_member":
        out.append(tool_section("pvdisplay -m (LVM)", ["pvdisplay", "-m", p], sudo=True))
        out.append(tool_section("lvs (論理ボリューム)", ["lvs", "-a", "-o", "+devices"], sudo=True))
    elif fst == "linux_raid_member":
        out.append(tool_section("mdadm --examine (RAID)", ["mdadm", "--examine", p], sudo=True))
    elif fst == "bitlocker":
        out.append(text_section("BitLocker", "🔒 Windows の BitLocker で 暗号化されているよ。中身は 見られないよ"))
        card.append(f"🔒 {entry['name']}: BitLocker で 暗号化")
    elif fst == "crypto_luks":
        card.append(f"🔒 {entry['name']}: LUKS で 暗号化")
    return "".join(out), card


def fs_usage(mount_path):
    """使用量 (statvfs)。戻り値: dict"""
    try:
        sv = os.statvfs(mount_path)
    except OSError:
        return None
    total = sv.f_blocks * sv.f_frsize
    free = sv.f_bavail * sv.f_frsize
    used = (sv.f_blocks - sv.f_bfree) * sv.f_frsize
    return {"total": total, "used": used, "free": free, "inodes": sv.f_files, "ifree": sv.f_ffree}


def analyze_node(entry, do_hash, index, total):
    """ディスク内の1パーティション(領域)を調べる。失敗しても全体は止めない。"""
    result = {"entry": entry, "info": "", "scan": None, "note": "", "error": "",
              "vbr": "", "fsinfo": "", "usage": None, "os_text": "", "os_one": "", "card": [], "probe": {}}
    set_progress(20 + int(65 * index / max(total, 1)), f"領域を解析しています [{index}/{total}]")
    cute_section(5, f"[{index}/{total}] {entry['path']}",
                 f"{entry['fstype'] or '不明'}  {get_human_size(entry['size'])}")
    # 🥾 先頭セクタ (VBR)
    result["vbr"] = analyze_vbr(read_bytes(entry["path"], 0, 512, as_root=True))
    if not node_is_mountable(entry):
        result["note"] = node_skip_reason(entry)
        result["info"] = inspect_node(entry)
        result["fsinfo"], result["card"] = fs_details(entry)
        cute_info(result["note"])
        return result
    try:
        with readonly_access(entry) as (mount_path, note):
            cute_info(f"{note} → {mount_path}")
            result["note"] = f"{note} / アクセス先: {mount_path}"
            result["info"] = inspect_node(entry, mount_path)
            result["usage"] = fs_usage(mount_path)
            cute_info("ファイルシステムの くわしい 情報を 集めているよ")
            result["fsinfo"], result["card"] = fs_details(entry, mount_path)
            parts = []
            if (entry.get("fstype") or "").lower() == "ntfs":     # 🩺 [Ver.3.5] Cute-rescue の 修復の 部品が 読めるか
                try:
                    parts = ntfs_rescue_parts(entry, mount_path)
                except Exception as exc:      # 部品の しらべは おまけ (止めない)
                    cute_error(f"修復の 部品の しらべで エラー: {exc}")
            cute_info("中に 入っている OS を 調べているよ")
            probe = run_probe(mount_path, as_root=True)
            result["probe"] = probe                  # 🏅 [Ver.3.0] 合格の 評価で 使う
            result["os_text"], result["os_one"] = os_report(probe)
            if parts:     # 🩺 [Ver.3.5] いつも 中身の 欄に 出す (読めない 時は ⚠ で 注意にも)
                result["os_text"] += text_section("🩺 Cute-rescue の 修復の 部品 (ISO なしで 修復ディスクを 作る 時に 使う)", "\n".join(parts))
                if "⚠" in parts[0]:
                    result["card"] = list(result["card"]) + ["⚠ " + parts[0].split("\n", 1)[0]]
            pex = probe.get("exists") or {}
            # 🐛 [Ver.3.4] NTFS (Rufus) は 名前の 大文字 小文字を 区別する → boot/bcd (小文字) を 見落として いた
            if pex.get("Windows/System32/ntoskrnl.exe") or pex.get("EFI/Microsoft/Boot/BCD") or pex.get("Boot/BCD") \
                    or _find_ci(Path(mount_path), ["boot/bcd", "efi/microsoft/boot/bcd"]):
                cute_info("🪟 Windows の 中身 (レジストリ・BCD・イベントログ) を 読んでいるよ (読む だけ)")
                deep = run_windeep(mount_path)          # 🪟 [Ver.3.1]
                result["windeep"] = deep
                wtext, wcard = windeep_report(deep)
                result["os_text"] += wtext
                result["card"] = list(result["card"]) + wcard
            # 🩺 [Ver.3.4] この 部屋の Windows の 回復環境 (Winre.wim) の 版 (Cute が Linux から 読んで 使う もの)
            for wr in _find_ci(Path(mount_path), ["Recovery/WindowsRE/Winre.wim", "Windows/System32/Recovery/Winre.wim"]):
                try:
                    info = run_tool(["wiminfo", str(wr), "1"], timeout=120)[1] if shutil.which("wiminfo") else ""
                    bld = re.search(r"^Build:\s*(\d+)", info, re.M)
                    spb = re.search(r"^Service Pack Build:\s*(\d+)", info, re.M)
                    ver = f"{bld.group(1)}.{spb.group(1) if spb else '?'}" if bld else "? (wiminfo が 無い か 読めない)"
                    st = wr.stat()
                    line = (f"🩺 回復環境: /{wr.relative_to(mount_path)}  版 {ver}  {get_human_size(st.st_size)}  "
                            f"{datetime.fromtimestamp(st.st_mtime).strftime('%Y-%m-%d %H:%M')}")
                    result["card"] = list(result["card"]) + [line]
                    result["os_text"] += text_section("🩺 Windows の 回復環境 (Winre.wim)", line + "\n" + info.strip())
                except Exception as exc:
                    result["card"] = list(result["card"]) + [f"🩺 回復環境: /{wr.relative_to(mount_path)} (読めなかった: {exc})"]
            # 🩺 [Ver.3.4] 起動した USB (マイクロソフトの USB・Rufus・Cute の 部屋) も boot.wim / install.* の 中まで
            #   (前は ISO の 時 だけ だった・ご本人「起動した USB は 深く 調べないの？」2026-12-14)
            if _find_ci(Path(mount_path), ["sources/boot.wim"]) or _find(Path(mount_path), ["sources/install.wim", "sources/install.esd", "sources/*.swm"]):
                cute_info("🩺 Windows の イメージ (boot.wim・install の 中) を 調べているよ (数分 かかる 時も)")
                try:
                    wt, wc, _rows = iso_windows(Path(mount_path), bcd=False)
                    result["os_text"] += wt
                    result["card"] = list(result["card"]) + wc
                except Exception as exc:
                    result["os_text"] += text_section("Windows イメージ", f"(読めなかったよ: {exc})")
            cute_info("ぜんぶの ファイルを 調べているよ")
            result["scan"] = scan_tree_as_root(mount_path, do_hash)
        scan = result["scan"]
        cute_ok(f"ファイル {scan['files']:,} 個 / フォルダ {scan['dirs']:,} 個 / {get_human_size(scan['bytes'])}")
        cute_ok(f"中身: {result['os_one']}")
        if scan["errors"]:
            cute_warn(f"{len(scan['errors'])} 件のエラーがありました（ログに記録）")
    except KeyboardInterrupt:
        raise
    except subprocess.CalledProcessError as exc:
        result["error"] = f"コマンド失敗: {exc.cmd}\n終了コード: {exc.returncode}\n{exc.stderr or ''}".strip()
        cute_error(f"この領域は解析できませんでした: {str(exc.stderr or exc).strip()}")
        if not result["info"]:
            result["info"] = inspect_node(entry)
        if not result["fsinfo"]:
            result["fsinfo"], result["card"] = fs_details(entry)
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        cute_error(f"この領域は解析できませんでした: {exc}")
    return result


@log_writer
def write_disk_report(log_file, disk, disk_info, results, raw, do_hash, started, finished, status, extra=None):
    extra = extra or {}
    scans = [r["scan"] for r in results if r["scan"]]
    total_files = sum(s["files"] for s in scans)
    total_dirs = sum(s["dirs"] for s in scans)
    total_links = sum(s["links"] for s in scans)
    total_bytes = sum(s["bytes"] for s in scans)
    total_errors = sum(len(s["errors"]) for s in scans)
    failed = [r for r in results if r["error"]]
    elapsed = str(finished - started).split(".")[0]

    # 注意が必要な点を先に集めて、冒頭に出す
    attention = []
    if not status.startswith("完了") or "一部" in status:
        attention.append(f"状態: {status}")
    for line in extra.get("health_card", []) + extra.get("layout_card", []):
        if line.startswith(("⚠", "❌")) or "❌" in line or "⚠" in line:
            attention.append(line)
    for r in results:
        attention += [c for c in r.get("card", []) if c.startswith(("⚠", "❌"))]
    for r in failed:
        first = r["error"].splitlines()[0] if r["error"] else ""
        attention.append(f"{r['entry']['path']} は解析できませんでした（{first}）")
    for r in results:
        if r["scan"] and r["scan"]["errors"]:
            attention.append(f"{r['entry']['path']} で解析エラー {len(r['scan']['errors'])} 件（6. の [解析エラー] を見てね）")
    if raw is not None and not raw["hash"]:
        attention.append("ディスク全体の生データSHA-256を最後まで計算できませんでした")
    if not attention:
        attention.append("✅ 特になし（すべて正常に完了しました）")

    with log_file.open("w", encoding="utf-8") as w:
        w.write("♡" * 86 + "\n")
        w.write(" 🎀 CUTE HANDMADE LINUX — WHOLE DISK ANALYSIS REPORT 🎀\n")
        w.write(f"    {VERSION}   {CREDIT}\n")
        w.write("♡" * 86 + "\n\n")

        w.write("📖 このログの読み方\n")
        w.write("  0. 合格の 評価 と 図解 ..... 🏅 ✅/⚠️/❌・🗺️ 部屋の 並び・🥾 起動の 流れ (Ver.3.0)\n")
        w.write("  1. ひと目でわかるまとめ .... まずここだけ見ればOK（健康・方式・使用量・中身・注意点）\n")
        w.write("  2. 健康診断 ................ SMART / NVMe / USB の つながり方\n")
        w.write("  3. パーティション構造 ...... MBR / GPT を 自前で 読んだ 結果・すき間の 中身\n")
        w.write("  4. ディスク全体の情報 ...... 道具の 生の 出力 (fdisk / parted / udev …)\n")
        w.write("  5. この PC の 起動設定 ..... efibootmgr (UEFI の 起動順)\n")
        w.write("  6. 各領域の詳細 ............ 先頭セクタ・FS 情報・中の OS・統計・全ファイル一覧\n")
        if raw is not None:
            w.write("  7. 生データSHA-256 ......... ディスク全セクタのハッシュ\n")
        w.write("  ファイル一覧は 2段: 1段目 = 種類 権限 持ち主 更新日時 大きさ 名前 / 2段目 = SHA-256\n")
        w.write("  探すときのヒント:\n")
        w.write("    grep '^\\[FILE\\]' ログ名        ファイルだけ表示\n")
        w.write("    grep '^\\[DIR\\]' ログ名         フォルダだけ表示\n")
        w.write("    grep -F 'ファイル名' ログ名      名前で探す\n")
        w.write(HTML_HINT())
        w.write(USAGE_DIAGRAM + "\n")

        section_rule(w, "0. 🏅 PASS / 合格の 評価 と 🗺️ 図解")
        w.write(extra.get("pass_text", "(合格の 評価は 作れなかったよ)\n") + "\n")
        w.write(extra.get("rooms_text", "") + "\n")

        section_rule(w, "1. 🍰 SUMMARY / ひと目でわかるまとめ")
        w.write(f"ディスク     : {disk['path']}  {disk['model']}\n")
        w.write(f"対象         : {disk.get('scope', 'ディスク全体')}\n")
        w.write(f"容量         : {disk['size']} Bytes ({get_human_size(disk['size'])})\n")
        w.write(f"接続         : {disk['tran']}   シリアル: {disk['serial'] or '-'}\n")
        w.write(f"状態         : {status}\n")
        w.write(f"開始 / 終了  : {started.strftime('%Y-%m-%d %H:%M:%S')} → {finished.strftime('%Y-%m-%d %H:%M:%S')}"
                f"（所要 {elapsed}）\n")
        w.write("実施内容     : 健康診断 / パーティション構造 / 全領域の 全ファイル一覧 / 中の OS 判定")
        if do_hash:
            w.write(" / SHA-256(ファイル)")
        if raw is not None:
            w.write(" / SHA-256(ディスク全体)")
        w.write("\n")
        w.write(f"OS / Python  : {platform.platform()} / {platform.python_version()}\n\n")

        w.write("💗 健康カルテ\n")
        for line in extra.get("health_card", ["❓ 取れなかったよ"]):
            w.write(f"  {line}\n")
        w.write("\n🧩 しくみ\n")
        for line in extra.get("layout_card", []):
            w.write(f"  {line}\n")
        w.write("\n💽 領域ごとの 使用量と 中身\n")
        if not results:
            w.write("  (パーティション / ファイルシステムなし)\n")
        for i, r in enumerate(results, 1):
            e = r["entry"]
            u = r.get("usage")
            label = f"「{e['label']}」" if e["label"] else ""
            w.write(f"  [6-{i}] {e['name']} {label} {e['fstype'] or '不明'} {get_human_size(e['size'])}\n")
            if u:
                w.write(f"        {human_bar(u['used'], u['total'])}  使用 {get_human_size(u['used'])} / "
                        f"空き {get_human_size(u['free'])} / 全体 {get_human_size(u['total'])}\n")
            if r.get("os_one"):
                w.write(f"        中身: {r['os_one']}\n")
            elif r.get("note"):
                w.write(f"        {r['note']}\n")
        w.write("\n")
        w.write(f"領域数           : {len(results)}（解析できなかった領域 {len(failed)}）\n")
        w.write(f"フォルダ数       : {total_dirs:,}\n")
        w.write(f"ファイル数       : {total_files:,}\n")
        w.write(f"シンボリックリンク: {total_links:,}\n")
        w.write(f"ファイル合計サイズ: {total_bytes:,} Bytes ({get_human_size(total_bytes)})\n")
        w.write(f"解析エラー数     : {total_errors}\n")
        if raw is not None:
            w.write(f"ディスク全体SHA-256: {raw['hash'] or '(計算できませんでした)'}\n")
        w.write("\n⚠ 注意が必要な点\n")
        for line in attention:
            w.write(f"  ・{line}\n")
        w.write("\n※ 保存媒体には書き込んでいません（読み取り専用）。\n")
        w.write("※ Owner / Group は、媒体に記録された数値ID(UID/GID)です。\n")
        w.write("※ Modified は最終更新日時です。マウント済みの領域は解析中に内容が変わることがあります。\n")
        w.write("※ 一覧にあるのは『現在存在するファイル』です。削除済みファイルや未使用領域の中身は\n")
        w.write("   ファイル一覧には出ません。(すき間の 先頭は 3. で のぞいて いるよ)\n\n")

        section_rule(w, "2. 💗 HEALTH / 健康診断 (SMART・NVMe・USB)")
        w.write(extra.get("health_detail", "(なし)") + "\n")

        section_rule(w, "3. 🧩 LAYOUT / パーティション構造 (自前で 読んだ 結果)")
        w.write(extra.get("layout_text", "(なし)") + "\n")

        section_rule(w, "4. 💽 DISK INFORMATION / ディスク全体の情報 (道具の 生の 出力)")
        w.write(disk_info + "\n")

        section_rule(w, "5. 💻 THIS PC BOOT / この PC の 起動設定")
        w.write(extra.get("efiboot", "(なし)") + "\n")

        section_rule(w, "6. 📂 PARTITION DETAILS / 各領域の詳細")
        w.write("\n")
        for i, r in enumerate(results, 1):
            e = r["entry"]
            section_rule(w, f"📦 6-{i}  {e['path']}  ({e['fstype'] or '不明'}, {get_human_size(e['size'])})", "#")
            w.write(f"メモ        : {r['note'] or '-'}\n")
            w.write(f"ラベル      : {e['label'] or '-'}   UUID: {e['uuid'] or '-'}\n")
            w.write(f"先頭セクタ  : {r.get('vbr') or '-'}\n")
            u = r.get("usage")
            if u:
                w.write(f"使用量      : {human_bar(u['used'], u['total'])}  使用 {get_human_size(u['used'])} / "
                        f"空き {get_human_size(u['free'])} / 全体 {get_human_size(u['total'])}\n")
                w.write(f"inode       : {u['inodes'] - u['ifree']:,} / {u['inodes']:,} 使用\n")
            if r["error"]:
                w.write(f"[この領域のエラー]\n{r['error']}\n")
            w.write("\n")
            if r.get("os_text"):
                w.write("────── 🐧🪟 中に 入っているもの ──────\n")
                w.write(r["os_text"] + "\n")
            w.write("────── 🔧 ファイルシステムの くわしい 情報 ──────\n")
            w.write(r.get("fsinfo", "") + "\n")
            w.write("────── 🛠️ 道具の 出力 ──────\n")
            w.write(r["info"] + "\n")
            scan = r["scan"]
            if scan:
                w.write("────── 📊 ファイルの 統計 ──────\n")
                if scan.get("stats"):
                    w.write(scan["stats"].render() + "\n")
                w.write("────── 📂 全ファイル一覧 ──────\n")
                w.write(file_list_header(True))
                w.write("\n".join(scan["records"]) + "\n\n")
                w.write(f"[6-{i} のまとめ] フォルダ {scan['dirs']:,} / ファイル {scan['files']:,} / "
                        f"リンク {scan['links']:,} / {scan['bytes']:,} Bytes ({get_human_size(scan['bytes'])}) / "
                        f"エラー {len(scan['errors'])}\n")
                if scan["errors"]:
                    w.write("[解析エラー]\n" + "\n".join(scan["errors"]) + "\n")
            w.write("\n")

        if raw is not None:
            section_rule(w, "7. 🔐 WHOLE DISK RAW SHA-256 / ディスク全体の生データハッシュ")
            w.write(f"SHA-256   : {raw['hash'] or '(計算できませんでした)'}\n")
            w.write(f"読み取り量: {raw['bytes']:,} Bytes\n")
            if raw["error"]:
                w.write(f"エラー    : {raw['error']}\n")
            w.write("※ 書き込み可でマウント中の領域を含む場合、値は再計算で変わることがあります。\n\n")

        w.write("♡" * 30 + "  END OF REPORT  " + "♡" * 30 + "\n")
        w.write(f"{CREDIT}\n")


def analyze_disk(disk, log_dir, do_hash, do_raw, timestamp):
    """ディスク1台を丸ごと解析して1つのログにまとめる。戻り値: ok / fail / interrupted"""
    started = datetime.now()
    log_root = log_dir
    log_dir = log_kind_dir(log_root, disk.get("logdir", disk["name"]))   # 📁 [Ver.3.0] デバイス (sda など) ごとに フォルダー・🧱 [Ver.3.7] img は img_名前
    log_file = log_dir / f"DISK_{sanitize_name(disk.get('tag', disk['name']))}_{timestamp}.log"
    results, raw, disk_info = [], None, ""
    extra = {}
    status, outcome = "完了", "ok"

    set_progress(5, "ディスクの 健康診断を しています")
    cute_section(4, f"{disk['path']} ディスク全体の情報", "健康診断・パーティション構造・道具の 出力を 集めます")
    try:
        cute_info("💗 健康診断 (SMART / NVMe / USB の 速さ)")
        extra["health_card"], extra["health_detail"] = disk_health(disk)
        for line in extra["health_card"][:3]:
            cute_info(line)

        set_progress(10, "パーティション構造を 読んでいます")
        cute_info("🧩 MBR / GPT を 読んでいるよ")
        ss = 512
        try:
            ss = int(_sys_read(f"/sys/block/{disk['name']}/queue/logical_block_size") or 512)
        except ValueError:
            pass
        size = int(disk["size"]) if str(disk.get("size") or "").isdigit() else 0
        extra["layout_text"], extra["layout_card"], _ = layout_report(
            lambda off, ln: read_bytes(disk["path"], off, ln, as_root=True), size, ss)
        for line in extra["layout_card"]:
            cute_info(line)

        set_progress(15, "道具で 情報を 集めています")
        disk_info = inspect_disk(disk)
        extra["efiboot"] = tool_section("efibootmgr -v (UEFI の 起動順・この PC の 設定)", ["efibootmgr", "-v"],
                                        note="これは 調べた ディスクではなく、今 動いている PC の 設定だよ")
        extra["efiboot"] += text_section("この PC の 起動方式",
                                         "UEFI で 起動中 ✅" if Path("/sys/firmware/efi").is_dir() else "BIOS (レガシー) で 起動中")
        sb = run_tool(["mokutil", "--sb-state"])[1]
        extra["efiboot"] += text_section("セキュアブートの 状態 (mokutil)", sb)
        cute_ok("ディスク全体の情報を取得しました")

        nodes = []
        for entry in disk["nodes"]:                    # 🔐 [Ver.3.1] パスワードを 聞いた LUKS は 開けて 中も 調べる
            nodes.append(entry)
            if (entry.get("fstype") or "").lower() == "crypto_luks" and entry["path"] in LUKS_KEYS:
                inner, msg = luks_open(entry)
                entry["luks_msg"] = msg
                cute_info(f"{entry['path']}: {msg}")
                nodes += inner
        if not nodes:
            cute_info("パーティション / ファイルシステムはありません（ディスク情報のみ記録）")
        for index, entry in enumerate(nodes, 1):
            r = analyze_node(entry, do_hash, index, len(nodes))
            if entry.get("luks_msg"):
                r["note"] = entry["luks_msg"]
            results.append(r)
        luks_merge(results)
        if do_raw:
            set_progress(88, "ディスク全体のSHA-256を計算しています（時間がかかります）")
            cute_section(6, "ディスク全体の生データSHA-256", "全セクタを読み取ります（時間がかかります）")
            raw = raw_disk_sha256(disk)
            if raw["hash"]:
                cute_ok("生データのSHA-256を計算しました")
            else:
                cute_warn("生データのSHA-256を最後まで計算できませんでした（ログに記録）")
        if any(r["error"] for r in results):
            status, outcome = "完了（一部の領域は解析できませんでした）", "fail"
    except KeyboardInterrupt:
        cute_warn("処理を中断しました（ここまでの結果をログに保存します）")
        status, outcome = f"中断 ({stop_word()}) — ここまでの結果のみ", "interrupted"
    except Exception as exc:
        cute_error(f"処理中にエラーが発生しました: {exc}")
        status, outcome = f"エラー終了: {type(exc).__name__}: {exc}", "fail"
    finally:
        luks_close_all()                               # 🔐 [Ver.3.1] 開けた 暗号化は 必ず 閉じる
        set_progress(95, "ログを書いています")
        cute_section(7, "レポートを保存", f"{log_dir} フォルダに詳細を記録します")
        ev = None
        try:                                        # 🏅🗺️ [Ver.3.0] 合格の 評価と 図解
            ev = boot_and_pass(disk, results, extra, status)
            extra["pass_text"] = pass_text(disk, ev)
            extra["rooms_text"] = diagram_rooms_text(disk, ev["segs"])
            DIAGRAMS[str(log_file)] = dict(ev, title=f"{disk['path']}  {disk.get('model') or ''}  "
                                                     f"{LAST_LAYOUT.get('scheme', '?')}  {get_human_size(_int(disk['size']))}")
            cute_info(f"🏅 合格の 評価: {ev['verdict']} {ev['word']} ({ev['basis']})")
        except Exception as exc:
            cute_warn(f"合格の 評価・図解は 作れなかったよ: {exc}")
        if ev is not None:                          # 📋 [Ver.3.2] 先に 合格表へ 書いて、ログの 中にも 入れる
            pt = write_pass_row(log_root, disk, ev, log_file)
            if pt:
                cute_ok(f"📋 合格表に 書いたよ: {pt}")
                extra["pass_text"] = extra.get("pass_text", "") + "\n" + pass_table_text(log_root, log_file)
        try:
            write_disk_report(log_file, disk, disk_info, results, raw, do_hash,
                              started, datetime.now(), status, extra)
            cute_ok(f"ログ保存完了: {log_file}")
        except Exception as log_exc:
            cute_error(f"ログを保存できませんでした: {log_exc}")
            outcome = "fail"
    return outcome


# ==============================================================================
# 📦 [3] 圧縮ファイル モード (できる 形式 ぜんぶ・圧縮の 中の 圧縮も 最後まで 根こそぎ)
#    ・元の ファイルは 変えないよ。中身は 選んだ 保存先に 出すよ (sudo は 使わないよ)
#    ・中から 出てきた 圧縮ファイルも、さらに 開くよ (最大 ARCHIVE_MAX_DEPTH 重まで)
#    ・「..」や 絶対パス・リンク・特殊ファイルは 作らないで 記録だけ。大きさと 数に 上限あり
# ==============================================================================
ARCHIVE_MAX_DEPTH = 10            # 圧縮の 中の 圧縮を 何重まで 開くか
ARCHIVE_MAX_FILES = 500000        # 出す ファイルの 数の 上限 (squashfs などは ファイルが 多いので 大きめ)
ARCHIVE_INFO_LINES = 400          # 圧縮ファイルの 情報で、道具の 出力を 何行まで ログに 書くか

ARCHIVE_FILTER = ("圧縮ファイル | *.zip *.7z *.rar *.tar *.gz *.tgz *.bz2 *.tbz *.tbz2 *.xz *.txz *.zst *.zstd "
                  "*.tzst *.lz4 *.lz *.lzma *.Z *.taz *.cab *.arj *.lzh *.lha *.cpio *.rpm *.deb *.apk *.jar *.war "
                  "*.xpi *.epub *.docx *.xlsx *.pptx *.odt *.wim *.xar *.pkg *.dmg *.iso *.img *.squashfs *.sfs "
                  "*.snap *.vhd *.vhdx *.vmdk *.qcow2 *.vdi *.msi *.chm *.001")


def choose_archive_file():
    cute_section(1, "圧縮ファイルを選択", "調べたい 圧縮ファイルを 選んでね (どんな 形式でも いいよ)")
    try:
        result = run_command([
            "zenity", "--file-selection",
            "--title=🌸 調べたい 圧縮ファイルを 選んでね 🌸",
            f"--filename={str(Path.cwd())}{os.sep}",
            f"--file-filter={ARCHIVE_FILTER}",
            "--file-filter=すべての ファイル | *",
        ])
        if result.returncode == 0 and result.stdout.strip():
            return Path(result.stdout.strip()).expanduser()
        if result.returncode == 1:
            cute_info("選択をキャンセルしました")
            return None
    except FileNotFoundError:
        cute_warn("Zenityが見つかりません。Tkinterを試します")
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        chosen = filedialog.askopenfilename(title="🌸 調べたい 圧縮ファイルを 選んでね 🌸",
                                            initialdir=str(Path.cwd()),
                                            filetypes=[("すべての ファイル", "*.*")])
        root.destroy()
        return Path(chosen).expanduser() if chosen else None
    except Exception as exc:
        cute_error(f"ファイル選択ダイアログを開けませんでした: {exc}")
        return None


def inspect_archive(path):
    """圧縮ファイルの 情報 (形式・SHA-256・道具で 見た 中身の 一覧)"""
    sections = [f"🌸 [ファイル]\n名前: {path.name}\n大きさ: {path.stat().st_size:,} Bytes ({get_human_size(path.stat().st_size)})\n"]
    try:
        sections.append(f"SHA-256: {get_sha256(path)}\n\n")
    except OSError as exc:
        sections.append(f"SHA-256: 計算できませんでした ({exc})\n\n")
    seven = shutil.which("7zz") or shutil.which("7z") or shutil.which("7za")
    commands = [("形式 / file", ["file", "-b", str(path)])]
    if seven:
        commands.append(("7-Zip の 技術情報 (7z l -slt)", [seven, "l", "-slt", "--", str(path)]))
    if shutil.which("bsdtar"):
        commands.append(("bsdtar の 一覧 (bsdtar -tvf)", ["bsdtar", "-tvf", str(path)]))
    for title, command in commands:
        sections.append(f"🌸 [{title}]\n")
        try:
            r = run_command(command)
            text = ((r.stdout or "") + ("\n[標準エラー]\n" + r.stderr if (r.stderr or "").strip() else "")).strip()
            lines = text.splitlines()
            if len(lines) > ARCHIVE_INFO_LINES:
                lines = lines[:ARCHIVE_INFO_LINES] + [f"… (のこり {len(lines) - ARCHIVE_INFO_LINES:,} 行は 省略。中身は 下の 一覧に ぜんぶ あるよ)"]
            sections.append(("\n".join(lines) if lines else f"(出力なし・終了コード {r.returncode})") + "\n\n")
        except Exception as exc:
            sections.append(f"(情報取得エラー: {exc})\n\n")
    return "".join(sections)


def run_archive_mode(archive_path=None):
    """[3] 圧縮ファイル (Nemo から 来た 時は archive_path が わたされるよ)"""
    if archive_path is None:
        archive_path = choose_archive_file()
    if archive_path is None:
        cute_info("またね！ 選択をキャンセルしました")
        return 0
    try:
        archive_path = archive_path.resolve(strict=True)
        if not archive_path.is_file():
            raise ValueError("選んだ ものは ふつうの ファイルでは ありません")
        if not os.access(archive_path, os.R_OK):
            raise PermissionError("このファイルを 読む 権限が ありません")
        if archive_path.stat().st_size == 0:
            raise ValueError("ファイルの 大きさが 0 バイトです")
        cute_ok(f"ファイルを 確認しました: {archive_path.name}  ({get_human_size(archive_path.stat().st_size)})")
    except Exception as exc:
        cute_error(str(exc))
        return 1

    # 📁 保存先 (作業ファイルも ログも ここに まとめて 出るよ)
    if not confirm_settings(need_work=True, size_hint=archive_path.stat().st_size * 4):
        cute_info("またね！ 開始せずに終了しました")
        return 0
    destination = prepare_work_dir()
    if destination is None:
        return 1

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = safe_output_directory(destination, archive_path, timestamp)
    log_dir = prepare_log_dir("圧縮ファイル")
    if log_dir is None:
        cute_error("ログフォルダを準備できません（どの候補にも書き込めません）")
        return 1
    stem = sanitize_name(archive_path.name)
    log_file = log_dir / f"ARCHIVE_{stem}_{timestamp}.log"

    cute_section(3, "実行前の最終確認", "元の ファイルは 変えないよ。中身を 保存先に 出すよ")
    cute_info(f"圧縮ファイル: {archive_path}")
    cute_info(f"展開先      : {out_dir}")
    cute_info(f"ログ        : {log_file}")
    cute_info(f"圧縮の 中の 圧縮も、最大 {ARCHIVE_MAX_DEPTH} 重まで ぜんぶ 開くよ")
    cute_warn("展開先に 十分な 空き容量が あるか 確認してね (中身は 元の 何倍にも なることが あるよ)")
    if not ask_start():
        cute_info("開始せずに終了しました")
        return 0

    started = datetime.now()
    report_written = False
    fail_status, fail_detail = "", ""
    try:
        set_progress(10, "圧縮ファイルの情報を集めています")
        cute_section(4, "圧縮ファイルの 情報を 集める", "形式・SHA-256・中身の 一覧")
        info = inspect_archive(archive_path)
        cute_ok("圧縮ファイルの 情報を 集めました")

        set_progress(30, "圧縮の中身を展開しています")
        cute_section(5, "根こそぎ 展開", "圧縮の 中の 圧縮も、最後まで 開くよ")
        out_dir.mkdir(parents=False, exist_ok=False)
        deep = deep_extract_archives(out_dir, log_dir, initial=[archive_path], top_dest=out_dir / "01_中身",
                                     extended=True, max_depth=ARCHIVE_MAX_DEPTH, max_files=ARCHIVE_MAX_FILES,
                                     title="圧縮ファイル", write_side=False)
        top = deep["rows"][0] if deep["rows"] else None
        if top is None:
            cute_warn("この ファイルは 開ける 形式では ありませんでした (情報だけ 記録するよ)")
        elif top["status"] != "OK":
            cute_warn(f"いちばん 外側を 開けませんでした: {top['detail']}")
        else:
            depth_max = max(int(r["depth"]) for r in deep["rows"])
            cute_ok(f"開いた 圧縮 {deep['archives']:,} 個 (いちばん 深くて {depth_max} 重) / 出した ファイル {deep['files']:,} 個")
        if deep["errors"]:
            cute_warn(f"{len(deep['errors'])} 件の エラー・注意が あります (ログに 記録)")

        set_progress(75, "ファイルを解析しています（SHA-256）")
        cute_section(6, "ファイル解析とSHA-256", "出した ファイル ぜんぶを 調べるよ")
        scan = scan_extracted_tree(out_dir)
        cute_ok(f"ファイル {scan['files']:,} 個 / フォルダ {scan['dirs']:,} 個 / {get_human_size(scan['bytes'])}")

        set_progress(92, "ログを書いています")
        cute_section(7, "レポートを保存", f"{log_root_dir()} フォルダに詳細を記録します")
        write_report(log_file, archive_path, out_dir, info, scan, started, datetime.now(), mode="archive", deep=deep)
        report_written = True
        cute_ok(f"ログ保存完了: {log_file}")
        finish_work([out_dir], log_file)
        cute_done()
        return 0
    except KeyboardInterrupt:
        cute_warn("処理を中断しました")
        fail_status, fail_detail = f"中断 ({stop_word()})", "ユーザーにより中断されました"
        return 130
    except Exception as exc:
        cute_error(f"処理中にエラーが発生しました: {exc}")
        fail_status, fail_detail = "例外", f"{type(exc).__name__}: {exc}"
        return 1
    finally:
        if not report_written:
            try:
                write_failure_log(log_file, archive_path, out_dir, started, fail_status or "未完了", fail_detail,
                                  source_label="圧縮ファイル")
                cute_warn(f"途中経過のログを保存しました: {log_file}")
            except Exception as log_exc:
                cute_error(f"ログも保存できませんでした: {log_exc}")


# ==============================================================================
# 📦 [4] .deb パッケージ 根こそぎ解析
#   - コントロール情報 (dpkg-deb --info)・依存関係・中身の一覧
#   - メンテナースクリプト (preinst/postinst/prerm/postrm) は 実行せず 中身だけ 読む
#     (install/remove のとき root で 動くので いちばん 大事に 見るところ)
#   - 特別な 権限 (setuid / setgid / 全員が書ける) の ファイルを 洗い出す
#   - データ部分 (data.tar) を 取り出し、圧縮の中の圧縮も 深掘り (リンクは 作らない)
# ==============================================================================

DEB_SCRIPT_NAMES = ("preinst", "postinst", "prerm", "postrm", "config", "triggers")
DEB_CHECK_WORDS = ("curl", "wget", "base64", "eval", "/dev/tcp", "netcat", "nc ", "python -c",
                   "perl -e", "chmod", "chattr", "crontab", "useradd", "usermod", "sudoers",
                   "rm -rf", "ld.so.preload", "systemctl", "| sh", "| bash")


def choose_deb_file():
    cute_section(1, ".debファイルを選択", "調べたい .deb パッケージを 選んでね")
    try:
        result = run_command([
            "zenity", "--file-selection",
            "--title=🌸 調べたい .deb を 選んでね 🌸",
            f"--filename={str(Path.cwd())}{os.sep}",
            "--file-filter=Debian パッケージ | *.deb",
            "--file-filter=すべての ファイル | *",
        ])
        if result.returncode == 0 and result.stdout.strip():
            return Path(result.stdout.strip()).expanduser()
        if result.returncode == 1:
            cute_info("選択をキャンセルしました")
            return None
    except FileNotFoundError:
        cute_warn("Zenityが見つかりません。Tkinterを試します")
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        chosen = filedialog.askopenfilename(
            title="🌸 調べたい .deb を 選んでね 🌸",
            initialdir=str(Path.cwd()),
            filetypes=[("Debian パッケージ", "*.deb"), ("すべての ファイル", "*.*")],
        )
        root.destroy()
        return Path(chosen).expanduser() if chosen else None
    except Exception as exc:
        cute_error(f"ファイル選択ダイアログを開けませんでした: {exc}")
        return None


def _deb_tool(args):
    """dpkg-deb を 配列引数で 実行して 標準出力を返す。失敗したら 例外にする。"""
    r = run_command(["dpkg-deb", *args])
    if r.returncode != 0:
        raise RuntimeError(f"dpkg-deb {args[0]} が 失敗: {(r.stderr or r.stdout or '').strip()[-800:]}")
    return r.stdout or ""


def _limit_lines(text, limit=None):
    lines = text.strip().splitlines()
    limit = limit or ARCHIVE_INFO_LINES
    if len(lines) > limit:
        lines = lines[:limit] + [f"… (のこり {len(lines) - limit:,} 行は 省略。中身は 下の 一覧に ぜんぶ あるよ)"]
    return "\n".join(lines) if lines else "(出力なし)"


def _deb_special_files(listing):
    """dpkg-deb --contents の 出力から setuid / setgid / 全員が書ける ファイルを 洗い出す"""
    flags = []
    for line in listing.splitlines():
        parts = line.split(None, 5)
        if len(parts) < 6:
            continue
        perm, name = parts[0], parts[5]
        notes = []
        if len(perm) >= 10:
            if perm[3] in "sS":
                notes.append("setuid")
            if perm[6] in "sS":
                notes.append("setgid")
            if perm[8] == "w":
                notes.append("全員が書ける")
        if notes:
            flags.append(f"{perm}  {name}  ({', '.join(notes)})")
    return flags


def _deb_script_report(control_dir):
    """メンテナースクリプトの 中身を そのまま 見せて、要確認の 言葉を 行番号つきで 出す (実行はしない)"""
    parts = []
    found = False
    for name in DEB_SCRIPT_NAMES:
        path = control_dir / name
        if not path.is_file():
            continue
        found = True
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            text = f"(読めませんでした: {exc})"
        parts.append(f"🌸 [{name}]  ※ インストール/削除のとき root で 実行されるよ\n")
        parts.append(_limit_lines(text) + "\n")
        hits = []
        for no, row in enumerate(text.splitlines(), 1):
            low = row.lower()
            words = [w for w in DEB_CHECK_WORDS if w in low]
            if words:
                hits.append(f"  行 {no}: {row.strip()[:160]}   ← {', '.join(words)}")
        if hits:
            parts.append("⚠ 要確認の 行 (言葉が 見つかった 行。悪いとは 限らないよ):\n"
                         + "\n".join(hits[:300]) + "\n")
        parts.append("\n")
    if not found:
        parts.append("(メンテナースクリプトは ありませんでした)\n\n")
    return "".join(parts)


def inspect_deb(path, control_dir):
    """.deb の 情報 (形式・SHA-256・コントロール情報・特別な権限・スクリプト) を まとめる"""
    size = path.stat().st_size
    sections = [f"🌸 [ファイル]\n名前: {path.name}\n大きさ: {size:,} Bytes ({get_human_size(size)})\n"]
    try:
        sections.append(f"SHA-256: {get_sha256(path)}\n\n")
    except OSError as exc:
        sections.append(f"SHA-256: 計算できませんでした ({exc})\n\n")

    sections.append("🌸 [コントロール情報 (dpkg-deb --info)]\n")
    sections.append(_limit_lines(_deb_tool(["--info", str(path)])) + "\n\n")

    listing = _deb_tool(["--contents", str(path)])
    flags = _deb_special_files(listing)
    sections.append("🌸 [特別な 権限の ファイル (setuid / setgid / 全員が書ける)]\n")
    sections.append(("\n".join(flags) if flags else "(見つかりませんでした)") + "\n\n")

    # メンテナースクリプトは 取り出すだけ (dpkg-deb -e)。実行は しないよ
    _deb_tool(["--control", str(path), str(control_dir)])
    sections.append("🌸 [メンテナースクリプト (実行は していません・中身を 読むだけ)]\n")
    sections.append(_deb_script_report(control_dir))
    return "".join(sections)


def run_deb_select_mode(deb_path=None, destination=None, extra_info="", confirm=True, tag="DEB"):
    """[4-A] 今 ある .deb を 選んで 解析 (今まで どおり)。
    [4-B] から 呼ぶ 時は deb_path・destination・extra_info (apt の くわしい 情報) を わたして、確認は 1 回 だけに するよ"""
    if deb_path is None:
        deb_path = choose_deb_file()
    if deb_path is None:
        cute_info("またね！ 選択をキャンセルしました")
        return 0
    try:
        deb_path = deb_path.resolve(strict=True)
        if not deb_path.is_file():
            raise ValueError("選んだ ものは ふつうの ファイルでは ありません")
        if not os.access(deb_path, os.R_OK):
            raise PermissionError("このファイルを 読む 権限が ありません")
        if deb_path.stat().st_size == 0:
            raise ValueError("ファイルの 大きさが 0 バイトです")
        with deb_path.open("rb") as fh:
            if fh.read(8) != b"!<arch>\n":
                raise ValueError(".deb の 形式では ありません (ar アーカイブの 印が ないよ)")
        if not shutil.which("dpkg-deb"):
            raise RuntimeError("dpkg-deb が 見つかりません (dpkg パッケージが 必要です)")
        cute_ok(f"パッケージを 確認しました: {deb_path.name}  ({get_human_size(deb_path.stat().st_size)})")
    except Exception as exc:
        cute_error(str(exc))
        return 1

    if destination is None:
        # 📁 保存先 (作業ファイルも ログも ここに まとめて 出るよ)
        if not confirm_settings(need_work=True, size_hint=deb_path.stat().st_size * 5):
            cute_info("またね！ 開始せずに終了しました")
            return 0
        destination = prepare_work_dir()
        if destination is None:
            return 1

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = safe_output_directory(destination, deb_path, timestamp)
    log_dir = prepare_log_dir("deb")
    if log_dir is None:
        cute_error("ログフォルダを準備できません（どの候補にも書き込めません）")
        return 1
    stem = sanitize_name(deb_path.name)
    log_file = log_dir / f"{tag}_{stem}_{timestamp}.log"

    cute_section(3, "実行前の最終確認", "元の .deb は 変えないよ。中身を 保存先に 出すよ (スクリプトは 実行しない)")
    cute_info(f".deb        : {deb_path}")
    cute_info(f"展開先      : {out_dir}")
    cute_info(f"ログ        : {log_file}")
    cute_info("内容: コントロール情報 / メンテナースクリプト / データ部分の 根こそぎ展開 (圧縮の中の圧縮も)")
    cute_warn("展開先に 十分な 空き容量が あるか 確認してね")
    if confirm and not ask_start():
        cute_info("開始せずに終了しました")
        return 0

    started = datetime.now()
    created_output = False
    report_written = False
    fail_status, fail_detail = "", ""
    try:
        out_dir.mkdir(parents=False, exist_ok=False)
        created_output = True

        set_progress(10, "コントロール情報を集めています")
        cute_section(4, "コントロール情報を 集める", "依存関係・特別な権限・メンテナースクリプトを 読むよ")
        info = extra_info + inspect_deb(deb_path, out_dir / "00_コントロール")
        cute_ok("コントロール情報を 集めました (スクリプトは 実行していません)")

        set_progress(30, "データ部分を展開しています")
        cute_section(5, "データ部分を 根こそぎ 展開", "リンクは 作らず、圧縮の 中の 圧縮も 最後まで 開くよ")
        tmp_dir = Path(tempfile.mkdtemp(prefix=".deb_tmp_", dir=str(out_dir.parent)))
        try:
            tar_path = tmp_dir / "data.tar"
            with tar_path.open("wb") as fh:
                r = subprocess.run(["dpkg-deb", "--fsys-tarfile", str(deb_path)],
                                   stdout=fh, stderr=subprocess.PIPE)
            if r.returncode != 0:
                raise RuntimeError("データ部分を 取り出せませんでした: "
                                   f"{r.stderr.decode('utf-8', 'replace').strip()[-800:]}")
            deep = deep_extract_archives(out_dir, log_dir, initial=[tar_path], top_dest=out_dir / "01_中身",
                                         extended=True, max_depth=ARCHIVE_MAX_DEPTH,
                                         max_files=ARCHIVE_MAX_FILES, title=".debパッケージ",
                                         write_side=False)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

        top = deep["rows"][0] if deep["rows"] else None
        if top is None:
            cute_warn("データ部分が 開ける 形式では ありませんでした (情報だけ 記録するよ)")
        elif top["status"] != "OK":
            cute_warn(f"データ部分を 開けませんでした: {top['detail']}")
        else:
            depth_max = max(int(r["depth"]) for r in deep["rows"])
            cute_ok(f"開いた 圧縮 {deep['archives']:,} 個 (いちばん 深くて {depth_max} 重) / 出した ファイル {deep['files']:,} 個")
        if deep["errors"]:
            cute_warn(f"{len(deep['errors'])} 件の エラー・注意が あります (ログに 記録)")

        set_progress(75, "ファイルを解析しています（SHA-256）")
        cute_section(6, "ファイル解析とSHA-256", "出した ファイル ぜんぶを 調べるよ")
        scan = scan_extracted_tree(out_dir)
        cute_ok(f"ファイル {scan['files']:,} 個 / フォルダ {scan['dirs']:,} 個 / {get_human_size(scan['bytes'])}")

        set_progress(92, "ログを書いています")
        cute_section(7, "レポートを保存", f"{log_root_dir()} フォルダに詳細を記録します")
        write_report(log_file, deb_path, out_dir, info, scan, started, datetime.now(), mode="deb", deep=deep)
        report_written = True
        cute_ok(f"ログ保存完了: {log_file}")
        finish_work([out_dir], log_file)
        cute_done()
        return 0
    except KeyboardInterrupt:
        cute_warn("処理を中断しました")
        fail_status, fail_detail = f"中断 ({stop_word()})", "ユーザーにより中断されました"
        return 130
    except subprocess.CalledProcessError as exc:
        cute_error(f"コマンドに失敗しました: {exc.cmd}")
        fail_status = "コマンド失敗"
        fail_detail = f"コマンド: {exc.cmd}\n終了コード: {exc.returncode}\n標準エラー:\n{exc.stderr or ''}"
        return 1
    except Exception as exc:
        cute_error(f"処理中にエラーが発生しました: {exc}")
        if created_output:
            cute_warn(f"途中まで作成されたフォルダ: {out_dir}")
            cute_warn("データ保護のため、自動削除せず残しています")
        fail_status, fail_detail = "例外", f"{type(exc).__name__}: {exc}"
        return 1
    finally:
        if not report_written:
            try:
                write_failure_log(log_file, deb_path, out_dir, started, fail_status or "未完了", fail_detail,
                                  source_label=".debパッケージ")
                cute_warn(f"途中経過のログを保存しました: {log_file}")
            except Exception as log_exc:
                cute_error(f"ログも保存できませんでした: {log_exc}")

# ==============================================================================
# 🎀 [4] .deb の 調べ方を えらぶ (ご本人の 希望で 2 つに 分けたよ)
#   [A] 今 ある .deb を 選んで 解析 … 今まで どおり
#   [B] パッケージ名を 入れて ダウンロードして 解析 … apt の 情報も 合わせて くわしく
#       (apt-get download で 持ってくるよ。ダウンロードは ふつうの ユーザーで・
#        apt の 一覧を 新しく する 時 だけ sudo を 使うよ)
# ==============================================================================

def _check_destination(destination):
    """保存先を 確かめる (使えなければ None)"""
    try:
        destination = destination.resolve(strict=True)
        if not destination.is_dir():
            raise ValueError("保存先はフォルダではありません")
        if not os.access(destination, os.W_OK | os.X_OK):
            raise PermissionError("保存先フォルダに書き込めません")
        mount_info = get_mount_info(destination)
        if mount_info and "ro" in mount_info[2].split(","):
            raise PermissionError("保存先は読み取り専用でマウントされています")
        return destination
    except Exception as exc:
        cute_error(f"保存先を利用できません: {exc}")
        return None


def run_deb_mode():
    if not ZENITY:
        return run_deb_select_mode()
    pick = ask_list("🎀 .deb の 調べ方を えらんでね 🎀", "🌷 どちらで 調べる？ 🌷", [
        ("local", "📂 [A] 今 ある .deb を 選んで 解析 (今まで どおり)"),
        ("download", "🌐 [B] パッケージ名を 入れて ダウンロードして 解析 (apt の 情報も くわしく)"),
    ])
    if not pick:
        cute_info("またね！ 選択をキャンセルしました")
        return 0
    if pick[0] == "download":
        return run_deb_download_mode()
    return run_deb_select_mode()


PKG_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9.+-]+(:[a-z0-9-]+)?$")


def _cmd_text(title, args, limit=None, env=None):
    """コマンドを 動かして「見出し・コマンド・終了コード・出力」を 文字に する (失敗しても 止まらない)"""
    try:
        r = subprocess.run(args, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           env=env or {**os.environ, "LC_ALL": "C"}, timeout=300)
        body = r.stdout or ""
        code = r.returncode
    except Exception as exc:
        body, code = f"(動かせませんでした: {exc})", -1
    return (f"🌸 [{title}]\n$ {' '.join(args)}   → 終了コード {code}\n"
            + _limit_lines(body, limit) + "\n\n")


def _deb_questions(control_dir):
    """debconf の 質問 (templates) を 読んで、入れる 時に 聞いてくる ものを 出す。
    ライセンスの 同意など (聞かれて 答えられないと インストールが 失敗する もの) に 印を つけるよ"""
    tpl = control_dir / "templates"
    if not tpl.is_file():
        return "🌸 [入れる 時の 質問 (debconf templates)]\n(質問は ありません)\n\n"
    text = tpl.read_text(encoding="utf-8", errors="replace")
    rows, cur = [], {}
    for line in text.splitlines() + [""]:
        if not line.strip():
            if cur.get("Template"):
                rows.append(cur)
            cur = {}
            continue
        if line[0] in " \t":
            continue
        k, _, v = line.partition(":")
        if k in ("Template", "Type", "Default", "Description") and k not in cur:
            cur[k] = v.strip()
    out = ["🌸 [入れる 時の 質問 (debconf templates)]\n"]
    for r in rows:
        name = r.get("Template", "")
        low = (name + " " + r.get("Description", "")).lower()
        mark = "  ⚠️ 同意が いる (聞かれて 答えないと 失敗する かも)" if any(w in low for w in ("license", "eula", "agree", "accept")) else ""
        out.append(f"  {name:<50} 形: {r.get('Type', '?'):<10} 初め: {r.get('Default', '-'):<10} {r.get('Description', '')[:70]}{mark}\n")
    out.append("  (config スクリプト: " + ("あり" if (control_dir / "config").is_file() else "なし") + ")\n\n")
    return "".join(out)


def _deb_md5_check(deb_path, control_dir):
    """DEBIAN/md5sums と、.deb の 中身の 本当の md5 を くらべる (中身が 正しいか)"""
    sums = control_dir / "md5sums"
    if not sums.is_file():
        return "🌸 [中身の md5 の 確かめ]\n(md5sums が 入って いない パッケージだよ)\n\n"
    want = {}
    for line in sums.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.split(None, 1)
        if len(parts) == 2:
            want[strip_dot_slash(parts[1].strip())] = parts[0]
    got, bad = {}, []
    try:
        p = subprocess.Popen(["dpkg-deb", "--fsys-tarfile", str(deb_path)], stdout=subprocess.PIPE)
        with tarfile.open(fileobj=p.stdout, mode="r|") as tf:
            for m in tf:
                if not m.isfile():
                    continue
                f = tf.extractfile(m)
                if f is None:
                    continue
                h = hashlib.md5()
                for chunk in iter(lambda: f.read(1024 * 1024), b""):
                    h.update(chunk)
                got[strip_dot_slash(m.name)] = h.hexdigest()
        p.wait()
    except Exception as exc:
        return f"🌸 [中身の md5 の 確かめ]\n(確かめられませんでした: {exc})\n\n"
    for name, md5 in want.items():
        if name not in got:
            bad.append(f"  ❓ 中身に 無い: {name}")
        elif got[name] != md5:
            bad.append(f"  ❌ md5 が ちがう: {name}")
    ok_n = len(want) - len(bad)
    return ("🌸 [中身の md5 の 確かめ (DEBIAN/md5sums と くらべた)]\n"
            f"  ✅ 合っている: {ok_n:,} / {len(want):,} ファイル\n"
            + ("\n".join(bad[:300]) + "\n" if bad else "") + "\n")


def _apt_record(pkg, version):
    """apt-cache show から、その 版の 記録 (Filename・Size・SHA256 など) を 取り出す"""
    r = run_command(["apt-cache", "show", f"{pkg}={version}"]) if version else run_command(["apt-cache", "show", pkg])
    rec = {}
    for line in (r.stdout or "").splitlines():
        if not line.strip():
            if rec:
                break
            continue
        if line[0] in " \t":
            continue
        k, _, v = line.partition(":")
        rec.setdefault(k, v.strip())
    return rec


def apt_detail_info(pkg, deb_path, uri_line):
    """[B] だけの くわしい 情報 (apt から 見た この パッケージ)"""
    parts = [
        "♡" * 60 + "\n🌐 [B] ダウンロードして 解析 … apt から 見た くわしい 情報\n" + "♡" * 60 + "\n\n",
        f"🌸 [パッケージ名]\n{pkg}\n\n",
        f"🌸 [ダウンロード元 (apt-get download --print-uris)]\n{uri_line or '(取れませんでした)'}\n\n",
    ]
    ver = ""
    pol = run_command(["apt-cache", "policy", pkg], input_text=None)
    for line in (pol.stdout or "").splitlines():
        if line.strip().startswith(("Candidate:", "候補:")):
            ver = line.split(":", 1)[1].strip()
    parts.append(_cmd_text("版と リポジトリ (apt-cache policy)", ["apt-cache", "policy", pkg]))
    rec = _apt_record(pkg, ver)
    if rec:
        sha = get_sha256(deb_path)
        want = rec.get("SHA256", "")
        verdict = "(一覧に SHA256 が 無い)" if not want else ("✅ 合っている (本物)" if want == sha else "❌ 合わない (こわれた・ちがう ファイル かも)")
        parts.append("🌸 [本物か 確かめ (リポジトリの 記録 と くらべた)]\n"
                     f"  版           : {rec.get('Version', '?')}\n"
                     f"  リポジトリの 大きさ: {rec.get('Size', '?')} Bytes / 実物: {deb_path.stat().st_size:,} Bytes\n"
                     f"  リポジトリの SHA256: {want or '(無し)'}\n"
                     f"  実物の SHA256      : {sha}\n"
                     f"  結果         : {verdict}\n\n")
    parts.append(_cmd_text("リポジトリの 記録 全部 (apt-cache show)", ["apt-cache", "show", pkg]))
    parts.append(_cmd_text("いる もの (apt-cache depends)", ["apt-cache", "depends", pkg]))
    parts.append(_cmd_text("これを 使って いる もの (この PC に 入って いる もの だけ)", ["apt-cache", "rdepends", "--installed", pkg]))
    parts.append(_cmd_text("この PC に 入って いるか (dpkg -s)", ["dpkg", "-s", pkg]))
    parts.append(_cmd_text("入れたら 一緒に 入る もの (apt-get install -s・ためし だけ)",
                           ["apt-get", "install", "-s", "--no-install-recommends", pkg]))
    # .deb の 中の 質問・md5 (コントロールを 一時 フォルダーに 出して 読むよ)
    tmp = Path(tempfile.mkdtemp(prefix=".deb_ctl_"))
    try:
        run_command(["dpkg-deb", "--control", str(deb_path), str(tmp / "c")])
        parts.append(_deb_questions(tmp / "c"))
        parts.append(_deb_md5_check(deb_path, tmp / "c"))
        cf = tmp / "c" / "conffiles"
        parts.append("🌸 [設定ファイル (conffiles・入れかえの 質問が 出る ことが ある)]\n"
                     + (cf.read_text(encoding="utf-8", errors="replace") if cf.is_file() else "(無し)\n") + "\n")
        tr = tmp / "c" / "triggers"
        parts.append("🌸 [トリガー (ほかの パッケージの 後で 動く 係)]\n"
                     + (tr.read_text(encoding="utf-8", errors="replace") if tr.is_file() else "(無し)\n") + "\n")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    parts.append("♡" * 60 + "\n🎀 ここから 下は [A] と 同じ 解析 だよ\n" + "♡" * 60 + "\n\n")
    return "".join(parts)


def run_deb_download_mode():
    """[4-B] パッケージ名を 入れて、apt-get download で 持ってきて、くわしく 解析する"""
    cute_section(1, "パッケージ名を 入れる", "スペースで 区切ると いくつでも 調べられるよ (例: ubiquity casper)")
    if not shutil.which("apt-get") or not shutil.which("dpkg-deb"):
        cute_error("apt-get か dpkg-deb が 見つかりません")
        return 1
    code, text = _zen(["--entry", "--title=🌐 ダウンロードして 調べる パッケージ 🌐",
                       "--text=🌷 sudo apt download の 後ろに 書く 名前 だけ 入れてね 🌷\n(スペースで 区切ると いくつでも・例: ubiquity casper e2fsprogs)\nあとは 自動で ダウンロードと 解析を するよ",
                       "--width=560"])
    if code != 0 or not text.strip():
        cute_info("またね！ キャンセルしました")
        return 0
    names, skipped = [], []
    for w in text.replace(",", " ").split():
        w = w.strip().lower()
        if w in ("sudo", "apt", "apt-get", "download", "install", "-y"):
            continue      # 「sudo apt download xxx」と そのまま 書いても OK
        (names if PKG_NAME_RE.match(w) else skipped).append(w)
    names = list(dict.fromkeys(names))
    if skipped:
        cute_warn(f"名前に 見えないので とばすよ: {' '.join(skipped)}")
    if not names:
        cute_error("調べる パッケージが ありません")
        return 1
    cute_ok(f"調べる パッケージ: {' '.join(names)}")

    # 📁 保存先 (ダウンロードした .deb も 解析の 中身も ログも ここに まとめて 出るよ)
    if not confirm_settings(need_work=True):
        cute_info("またね！ 開始せずに終了しました")
        return 0
    work = prepare_work_dir()
    if work is None:
        return 1
    destination = work / "deb-ダウンロード解析"
    try:
        destination.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        cute_error(f"保存先を 作れませんでした: {destination} ({exc})")
        return 1
    start_busy_notice()

    # 🔄 apt の 一覧を 新しく する (sudo apt update と 同じ・パスワードが いる 時 だけ 窓が 出るよ)
    #   (古い 一覧だと、もう 無い 版を 取りに 行って「404 Not Found」に なる ことが あるため)
    if ask_sudo():
        set_progress(2, "apt の 一覧を 新しく しています")
        cute_info("apt の 一覧を 新しく しているよ (sudo apt-get update)…")
        r = run_command(["sudo", "apt-get", "update", "-q"])
        (cute_ok if r.returncode == 0 else cute_warn)(f"apt-get update (終了コード {r.returncode})")
    else:
        cute_warn("sudo が 使えなかったので、今の 一覧の まま ダウンロードするよ")

    dl_dir = destination / f"ダウンロード_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    cute_section(2, "ダウンロードして 解析", "1 つずつ くわしく 解析するよ (スクリプトは 実行しない)")
    cute_info(f"パッケージ  : {' '.join(names)}")
    cute_info(f"ダウンロード: {dl_dir}")
    cute_info(f"解析の 保存先: {destination}")
    dl_dir.mkdir(parents=True, exist_ok=False)

    results, total = [], len(names)
    for i, pkg in enumerate(names, 1):
        set_progress(int((i - 1) * 100 / total), f"{pkg} を ダウンロードしています ({i}/{total})")
        cute_section(3, f"ダウンロード ({i}/{total})", pkg)
        uri = run_command(["apt-get", "download", "--print-uris", pkg])
        uri_line = (uri.stdout or "").strip().splitlines()[0] if (uri.stdout or "").strip() else ""
        before = set(dl_dir.glob("*.deb"))
        r = subprocess.run(["apt-get", "download", pkg], cwd=str(dl_dir), text=True,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        new = sorted(set(dl_dir.glob("*.deb")) - before)
        if r.returncode != 0 or not new:
            cute_error(f"{pkg} を ダウンロード できませんでした: {(r.stdout or '').strip()[-400:]}")
            results.append((pkg, "❌ ダウンロード できなかった"))
            continue
        deb = new[0]
        cute_ok(f"ダウンロード: {deb.name} ({get_human_size(deb.stat().st_size)})")
        extra = apt_detail_info(pkg, deb, uri_line)
        rc = run_deb_select_mode(deb_path=deb, destination=destination, extra_info=extra,
                                 confirm=False, tag="DEBDL")
        results.append((pkg, "✅ 解析 できた" if rc == 0 else f"❌ 解析で エラー ({rc})"))
    set_progress(100, "おわったよ")
    cute_section(4, "まとめ", "")
    for pkg, res in results:
        cute_info(f"{pkg:<30} {res}")
    cute_ok(f"ダウンロードした .deb: {dl_dir}")
    finish_work([dl_dir], None)
    return 0 if all(res.startswith("✅") for _, res in results) else 1



# ==============================================================================
# 🩺 [5] この パソコン の 困った を 根こそぎ (Ver.2.4・ご本人)
#    起動で 止まる・アップデートや 画面の 入れかえ (Cinnamon ⇄ Xfce) が 途中で 止まる 時に、
#    原因を 探す ための 記録を まとめて 1 つの ログに するよ (読むだけ・何も 変えない)
#    ① この パソコン (ライブ か インストール済み か・起動方式・起動の 文字)
#    ② 画面の 形 (Cinnamon / Xfce / GNOME …・ログイン画面・入って いる まとめ役)
#    ③ apt / dpkg の 健康 (止まった 作業・こわれた パッケージ・ロック・最後の エラー)
#    ④ systemd (失敗した 係・待って いる 係・起動の 時間・今回 と 前回の エラー)
#    ⑤ snap / Flatpak ⑥ ライブ・インストーラー・cute の ログ ⑦ ディスクの 空き ⑧ 画面の エラー
# ==============================================================================
SYS_TAIL = 300          # 長い ログは 後ろから 何行 見せるか


def _tail(text, n=SYS_TAIL):
    lines = (text or "").rstrip().splitlines()
    if len(lines) <= n:
        return "\n".join(lines)
    return f"(… 前の {len(lines) - n:,} 行は 省略・後ろの {n} 行 …)\n" + "\n".join(lines[-n:])


def _read_any(path, sudo=False):
    """ふつうに 読めなければ sudo で 読む (読むだけ)"""
    p = Path(path)
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except (OSError, PermissionError):
        if sudo:
            code, out = run_tool(["cat", str(p)], sudo=True, timeout=60)
            return out if code == 0 else ""
        return ""


def _file_section(title, path, sudo=False, n=SYS_TAIL, grep=None):
    t = _read_any(path, sudo=sudo)
    if not t:
        return text_section(f"{title}  ({path})", "(無い か 読めなかったよ)")
    if grep:
        t = "\n".join(l for l in t.splitlines() if re.search(grep, l))
    return text_section(f"{title}  ({path})", _tail(t, n))


LAST_SYS = {}          # 🏅 [Ver.3.2] [5] の 合格の 評価と 合格表で 使う


def sys_boot_disk(is_live):
    """💽 [Ver.3.2] 起動した ディスク (インストール済み = / の ディスク・ライブ = 起動した USB / DVD)。読む だけ"""
    src = ""
    for mp in (["/cdrom", "/run/live/medium", "/media/cdrom", "/isodevice"] if is_live else ["/"]):
        code, out = run_tool(["findmnt", "-no", "SOURCE", mp], timeout=20)
        out = (out or "").strip().splitlines()
        if code == 0 and out and out[0].startswith("/dev/"):
            src = re.sub(r"\[.*\]$", "", out[0]); break
    if not src and is_live:
        code, out = run_tool(["blkid", "-L", "CUTE_ISO"], timeout=20)
        src = (out or "").strip()
    info = {"path": src or "?", "model": "-", "size": "-", "scheme": "?", "tran": ""}
    if not src:
        return info
    code, chain = run_tool(["lsblk", "-sno", "NAME,TYPE", src], timeout=20)
    disk = ""
    for line in (chain or "").splitlines():
        parts = line.replace("└─", " ").replace("├─", " ").split()
        if len(parts) >= 2 and parts[-1] in ("disk", "rom"):
            disk = "/dev/" + parts[0]
    disk = disk or src
    code, d = run_tool(["lsblk", "-dnP", "-o", "PTTYPE,SIZE,TRAN,MODEL", disk], timeout=20)
    kv = dict(re.findall(r'(\w+)="([^"]*)"', (d or "").splitlines()[0] if (d or "").strip() else ""))
    pt = kv.get("PTTYPE", "")
    if not pt:                                        # udev の 記録が 無い 時は ディスクを 直に 読む (読む だけ)
        code, b = run_tool(["blkid", "-p", "-o", "value", "-s", "PTTYPE", disk], sudo=True, timeout=20)
        pt = (b or "").strip().splitlines()[0] if (b or "").strip() else ""
    info.update(path=disk, part=src, scheme={"dos": "MBR (DOS)", "gpt": "GPT"}.get(pt, pt or "?"),
                size=kv.get("SIZE") or "-", tran=kv.get("TRAN") or "", model=(kv.get("MODEL") or "-").strip())
    return info


def sys_collect():
    secs, card = {}, []
    is_live = os.path.ismount("/rofs") or "boot=casper" in _read_any("/proc/cmdline")
    osr = _read_any("/etc/os-release")
    name = (re.search(r'^PRETTY_NAME="?([^"\n]+)', osr, re.M) or [None, "?"])[1]
    uefi = Path("/sys/firmware/efi").is_dir()
    card.append(f"💻 {name} / {'🐧 ライブ (USB・DVD から)' if is_live else '💽 インストール済み'} / {'UEFI' if uefi else 'BIOS'} で 起動")
    bd = sys_boot_disk(is_live)                       # 💽 [Ver.3.2]
    card.append(f"💽 起動した ディスク: {bd['path']}  {bd['model']}  {bd['size']}  {bd['scheme']}"
                + (f"  ({bd['tran']})" if bd.get("tran") else "") + ("  ← ライブの USB / DVD" if is_live else ""))
    LAST_SYS.clear(); LAST_SYS.update(name=name, live=is_live, uefi=uefi, disk=bd)

    # ① この パソコン
    s = text_section("OS", osr)
    s += tool_section("カーネル", ["uname", "-a"])
    s += text_section("起動の 文字 (/proc/cmdline)", _read_any("/proc/cmdline"))
    s += text_section("ライブ か どうか", f"/rofs: {'つながって いる → ライブ' if os.path.ismount('/rofs') else '無い'}\n"
                      f"/cdrom: {'つながって いる' if os.path.ismount('/cdrom') else '無い'}")
    s += tool_section("起動して からの 時間", ["uptime"])
    s += tool_section("セキュアブート", ["mokutil", "--sb-state"])
    s += tool_section("UEFI の 起動順", ["efibootmgr", "-v"]) if uefi else ""
    secs["1. この パソコン"] = s

    # ② 画面の 形
    env = {k: os.environ.get(k, "") for k in ("XDG_CURRENT_DESKTOP", "DESKTOP_SESSION", "XDG_SESSION_TYPE", "GDMSESSION")}
    sess = []
    for d in ("/usr/share/xsessions", "/usr/share/wayland-sessions"):
        try:
            sess += [f"{d}/{f}" for f in sorted(os.listdir(d))]
        except OSError:
            pass
    dm = _read_any("/etc/X11/default-display-manager").strip()
    s = text_section("今の 画面", "\n".join(f"{k}={v}" for k, v in env.items()))
    s += text_section("えらべる 画面の 形 (セッション)", "\n".join(sess))
    s += text_section("ログイン画面の 係 (display manager)", dm or "(わからない)")
    lc = ""
    for pat in ("/etc/lightdm/lightdm.conf", "/etc/lightdm/slick-greeter.conf", "/etc/lightdm/lightdm-gtk-greeter.conf"):
        t = _read_any(pat)
        if t:
            lc += f"── {pat} ──\n{t}\n"
    for d in ("/etc/lightdm/lightdm.conf.d", "/usr/share/lightdm/lightdm.conf.d"):
        try:
            for f in sorted(os.listdir(d)):
                lc += f"── {d}/{f} ──\n{_read_any(f'{d}/{f}')}\n"
        except OSError:
            pass
    s += text_section("LightDM の 設定 (いつもの 画面 user-session など)", lc or "(LightDM は 無いよ)")
    user = os.environ.get("USER") or pwd.getpwuid(os.getuid()).pw_name
    s += text_section(f"{user} の いつもの 画面 (AccountsService)", _read_any(f"/var/lib/AccountsService/users/{user}", sudo=True))
    s += text_section("~/.dmrc", _read_any(Path.home() / ".dmrc"))
    code, dl = run_tool(["dpkg-query", "-W", "-f", "${db:Status-Abbrev} ${Package} ${Version}\n",
                         "mint-meta-*", "cinnamon", "cinnamon-session", "cinnamon-core", "xfce4", "xfce4-session",
                         "xfwm4", "mate-session-manager", "gnome-shell", "ubuntu-desktop*", "gdm3", "lightdm",
                         "slick-greeter", "lightdm-gtk-greeter", "muffin", "nemo", "thunar", "nautilus"], timeout=60)
    s += text_section("画面の まとめ役・部品 (入って いるか)", dl,
                      note="ii = 入って いる / rc = 消したけど 設定が 残って いる / それ以外は 途中で 止まって いるかも")
    des = [n for n, mark in (("Cinnamon", "cinnamon.desktop"), ("Xfce", "xfce.desktop"), ("MATE", "mate.desktop"),
                             ("GNOME", "gnome.desktop"), ("Ubuntu", "ubuntu.desktop")) if any(x.endswith(mark) for x in sess)]
    card.append(f"🖥️ 画面: 今 {env['XDG_CURRENT_DESKTOP'] or '?'} / えらべる {', '.join(des) or '?'} / ログイン画面 {Path(dm).name if dm else '?'}")
    secs["2. 画面の 形"] = s

    # ③ apt / dpkg
    s = ""
    code, audit = run_tool(["dpkg", "--audit"], timeout=120)
    s += text_section("dpkg --audit (途中で 止まった・こわれた パッケージ)", audit or "(なし ✅)")
    code, chk = run_tool(["apt-get", "check"], sudo=True, timeout=300)
    s += text_section(f"apt-get check (つながりの 確認) → 終了コード {code}", chk)
    code, hold = run_tool(["apt-mark", "showhold"], timeout=60)
    s += text_section("止めて いる パッケージ (hold)", hold or "(なし)")
    code, all_ = run_tool(["dpkg-query", "-W", "-f", "${db:Status-Abbrev} ${Package} ${Version}\n"], timeout=120)
    odd = [l for l in all_.splitlines() if l[:2] not in ("ii", "rc")]
    rc_n = len([l for l in all_.splitlines() if l[:2] == "rc"])
    s += text_section("ふつうでない 状態の パッケージ (ii / rc 以外)", "\n".join(odd) or "(なし ✅)",
                      note=f"設定だけ 残って いる (rc): {rc_n} 個")
    code, lk = run_tool(["fuser", "-v", "/var/lib/dpkg/lock-frontend", "/var/lib/dpkg/lock",
                         "/var/lib/apt/lists/lock", "/var/cache/apt/archives/lock"], sudo=True, timeout=30)
    s += text_section("apt / dpkg の ロックを 持って いる プログラム", lk or "(だれも 持って いない ✅)")
    code, ps = run_tool(["ps", "-eo", "pid,etime,stat,args"], timeout=30)
    s += text_section("今 動いて いる apt / dpkg / アップデート の 係",
                      "\n".join(l for l in ps.splitlines() if re.search(r"apt|dpkg|unattended|mintupdate|packagekit|snapd", l)
                                and "ps -eo" not in l) or "(なし)")
    term = _read_any("/var/log/apt/term.log", sudo=True)
    errs = [l for l in term.splitlines() if re.search(r"^E:|dpkg: error|Errors were encountered|returned error|failed|エラー", l)]
    s += text_section("apt の 最後の エラーらしい 行 (term.log)", _tail("\n".join(errs), 60) or "(なし ✅)")
    s += _file_section("apt の 画面の 記録 (term.log)", "/var/log/apt/term.log", sudo=True)
    s += _file_section("apt の 履歴 (history.log)", "/var/log/apt/history.log", sudo=True, n=150)
    s += _file_section("dpkg の 記録 (dpkg.log)", "/var/log/dpkg.log", n=200)
    src = ""
    for p in ["/etc/apt/sources.list"] + sorted(str(x) for x in Path("/etc/apt/sources.list.d").glob("*")):
        t = _read_any(p)
        if t.strip():
            src += f"── {p} ──\n{t}\n"
    s += text_section("パッケージの 置き場 (sources)", src)
    pref = "".join(f"── {x} ──\n{_read_any(x)}\n" for x in sorted(Path("/etc/apt/preferences.d").glob("*")))
    s += text_section("apt の 決まり (preferences.d・入れない もの など)", pref or "(なし)")
    if audit.strip() or odd:
        card.append(f"❌ apt / dpkg: 途中で 止まった パッケージ が あるよ ({len(odd)} 個) → 3. を 見てね")
    elif errs:
        card.append(f"⚠️ apt: 前に エラーが 出た 記録 {len(errs)} 行 (3. の 最後の エラー)")
    else:
        card.append("✅ apt / dpkg: こわれた パッケージは 無いよ")
    if lk.strip():
        card.append("⚠️ apt / dpkg の ロックを 持って いる プログラムが いるよ (3.)")
    secs["3. apt / dpkg の 健康"] = s

    # ④ systemd
    s = ""
    code, failed = run_tool(["systemctl", "--failed", "--no-pager", "--no-legend"], timeout=60)
    s += text_section("失敗した 係", failed or "(なし ✅)")
    code, jobs = run_tool(["systemctl", "list-jobs", "--no-pager"], timeout=60)
    s += text_section("待って いる 係 (起動が 終わらない 時は ここ)", jobs)
    s += tool_section("起動に かかった 時間", ["systemd-analyze"], timeout=60)
    s += tool_section("時間が かかった 係 (上から 30)", ["systemd-analyze", "blame", "--no-pager"], timeout=60, limit=30)
    s += tool_section("起動の 道すじ (critical-chain)", ["systemd-analyze", "critical-chain", "--no-pager"], timeout=60)
    code, jw = run_tool(["journalctl", "-b", "-p", "warning", "--no-pager", "-q"], sudo=True, timeout=300)
    s += text_section("今回の 起動の 注意と エラー (journalctl -b -p warning)", _tail(jw))
    code, jp = run_tool(["journalctl", "-b", "-1", "-p", "err", "--no-pager", "-q"], sudo=True, timeout=300)
    s += text_section("前回の 起動の エラー (journalctl -b -1 -p err)", _tail(jp, 200),
                      note="前回 止まって 電源を 切った 時は、ここに 原因が 出る ことが あるよ")
    s += tool_section("起動の 一覧 (最近 10 回)", ["journalctl", "--list-boots", "--no-pager"], sudo=True, timeout=60, limit=10)
    code, dm_ = run_tool(["dmesg", "-l", "err,warn", "-T"], sudo=True, timeout=60)
    s += text_section("カーネルの 注意と エラー (dmesg)", _tail(dm_, 200))
    nf = len([l for l in failed.splitlines() if l.strip()])
    nj = len([l for l in jobs.splitlines() if re.match(r"^\s*\d+\s", l)])
    card.append(("⚠️" if nf else "✅") + f" systemd: 失敗した 係 {nf} 個 / 待って いる 係 {nj} 個")
    secs["4. systemd (起動の 係)"] = s

    # ⑤ snap / Flatpak
    s = ""
    if shutil.which("snap"):
        s += tool_section("snap の 一覧", ["snap", "list"], timeout=60)
        s += tool_section("snap の 作業 (changes)", ["snap", "changes"], timeout=60)
        s += tool_section("snapd の 準備 (seeded)", ["systemctl", "status", "snapd.seeded.service", "--no-pager"], timeout=60)
        card.append("📦 snap: あるよ")
    else:
        s += text_section("snap", "(snap は 入って いないよ ✅)")
    s += tool_section("Flatpak の 一覧", ["flatpak", "list"], timeout=60) if shutil.which("flatpak") else text_section("Flatpak", "(入って いないよ)")
    secs["5. snap / Flatpak"] = s

    # ⑥ ライブ・インストーラー・cute の ログ
    s = _file_section("ライブの 記録 (casper.log)", "/var/log/casper.log", sudo=True)
    inst = Path("/var/log/installer")
    if inst.is_dir():
        code, ls = run_tool(["ls", "-laR", str(inst)], sudo=True, timeout=60)
        s += text_section("インストーラーの ログ 一覧 (/var/log/installer)", _tail(ls, 120))
        for name_ in ("syslog", "debug", "curtin-install.log", "subiquity-server-debug.log"):
            for p in (inst / name_, inst / "curtin-install" / name_):
                if p.exists():
                    s += _file_section(f"インストーラー {name_}", p, sudo=True, n=150)
    for p in sorted(Path("/var/log").glob("cute-moment*")):
        if p.is_file():
            s += _file_section("cute-moment の 記録", p, sudo=True, n=200)
        elif p.is_dir():
            for q in sorted(p.glob("*.log"))[:6]:
                s += _file_section("cute-moment の ライブの 見張り係", q, sudo=True, n=120)
    secs["6. ライブ・インストーラー・cute の ログ"] = s

    # ⑦ ディスク
    s = tool_section("空き (df -h)", ["df", "-hT", "-x", "tmpfs", "-x", "devtmpfs", "-x", "squashfs"])
    s += tool_section("ファイルの 数の 空き (df -i)", ["df", "-i", "-x", "tmpfs", "-x", "devtmpfs", "-x", "squashfs"])
    s += tool_section("ディスクの 並び (lsblk -f)", ["lsblk", "-f"])
    s += tool_section("メモリー", ["free", "-h"])
    s += tool_section("スワップ", ["swapon", "--show"])
    code, df = run_tool(["df", "-P", "/", "/var", "/tmp"], timeout=30)
    full = [l for l in df.splitlines()[1:] if re.search(r"\s(9[5-9]|100)%\s", l)]
    if full:
        card.append("❌ ディスクが いっぱい (95% 以上): " + ", ".join(l.split()[-1] for l in full))
    secs["7. ディスクと メモリー"] = s

    # ⑧ 画面の エラー
    s = _file_section("画面の エラー (~/.xsession-errors)", Path.home() / ".xsession-errors", n=200)
    s += _file_section("Xorg の エラー (EE)", "/var/log/Xorg.0.log", grep=r"\(EE\)|\(WW\)", n=120)
    s += _file_section("Xorg の エラー (自分の)", Path.home() / ".local/share/xorg/Xorg.0.log", grep=r"\(EE\)", n=80)
    for p in sorted(Path("/var/log/lightdm").glob("*.log")) if Path("/var/log/lightdm").is_dir() else []:
        s += _file_section("LightDM", p, sudo=True, n=120)
    s += _file_section("Cinnamon の 記録", Path.home() / ".cinnamon/glass.log", n=120)
    secs["8. 画面の エラー"] = s
    return secs, card


def sys_pass(card, status):
    """🏅 [Ver.3.2] [5] の 合格の 評価 (ひと目で わかる まとめ の ✅⚠️❌ から)"""
    items = []
    if LAST_SYS:
        items.append(("✅", f"起動 できた: {'UEFI' if LAST_SYS['uefi'] else 'BIOS'} / {LAST_SYS['disk']['scheme']} の ディスク"
                            f" ({'ライブ' if LAST_SYS['live'] else 'インストール済み'})"))
    for c in card:
        for m in ("✅", "⚠️", "❌"):
            if c.startswith(m):
                items.append((m, c[len(m):].strip())); break
    if status != "完了":
        items.append(("⚠️", f"集める のが 最後まで いかなかった ({status})"))
    verdict = "❌" if any(m == "❌" for m, _ in items) else ("⚠️" if any(m == "⚠️" for m, _ in items) else "✅")
    word = {"✅": "合格", "⚠️": "注意 (動くけど 気に なる 所が ある)", "❌": "不合格"}[verdict]
    return {"verdict": verdict, "word": word, "items": items}


def write_sys_pass_row(log_dir_root, ev, log_file):
    """📋 [Ver.3.2] [5] の 1 行を [2] と 同じ 合格表へ (基準「この PC」)"""
    f = Path(log_dir_root) / PASS_TABLE_NAME
    d = LAST_SYS.get("disk", {})
    try:
        new = not f.exists()
        with f.open("a", encoding="utf-8") as w:
            if new:
                w.write("日時 | デバイス | モデル | 大きさ | 形 | 中身 | 基準 | UEFI | BIOS | 結果 | ⚠️ | ❌ | ログ\n")
            nw = sum(1 for m, _ in ev["items"] if m == "⚠️")
            nb = sum(1 for m, _ in ev["items"] if m == "❌")
            what = f"{LAST_SYS.get('name', '?')} ({'ライブ' if LAST_SYS.get('live') else 'インストール済み'})"
            uefi = LAST_SYS.get("uefi")
            w.write(" | ".join([datetime.now().strftime("%Y-%m-%d %H:%M"), d.get("path", "?"), d.get("model") or "-",
                                d.get("size") or "-", d.get("scheme", "?"), what, "この PC (起動 できた 形)",
                                "✅" if uefi else "-", "-" if uefi else "✅", ev["verdict"], str(nw), str(nb),
                                f"{log_file.parent.name}/{log_file.name}"]) + "\n")
        return f
    except OSError:
        return None


@log_writer
def write_sys_report(log_file, secs, card, started, finished, status, ev=None, table=""):
    attention = [c for c in card if c.startswith(("⚠", "❌"))] or ["✅ 特に なし"]
    with log_file.open("w", encoding="utf-8") as w:
        w.write("♡" * 86 + "\n")
        w.write(" 🎀 CUTE HANDMADE LINUX — PC HEALTH REPORT (この パソコン の 困った を 根こそぎ) 🎀\n")
        w.write(f"    {VERSION}   {CREDIT}\n")
        w.write("♡" * 86 + "\n\n")
        w.write(f"状態     : {status}\n開始     : {started:%Y-%m-%d %H:%M:%S}\n終了     : {finished:%Y-%m-%d %H:%M:%S}\n\n")
        w.write("📖 このログの読み方\n  まず「ひと目でわかるまとめ」と「気を つける ところ」を 見てね。\n"
                "  起動で 止まる → 4. / アップデート・画面の 入れかえで 止まる → 3. と 2. / ライブ・インストール → 6.\n\n")
        w.write("═" * 86 + "\n 0. ひと目でわかるまとめ\n" + "═" * 86 + "\n")
        for c in card:
            w.write(f"  {c}\n")
        w.write("\n  ⚠️ 気を つける ところ\n")
        for c in attention:
            w.write(f"    {c}\n")
        w.write("\n")
        if ev:                                        # 🏅📋 [Ver.3.2] 合格の 評価 と 合格表
            w.write("═" * 86 + "\n 0.5 🏅 合格の 評価 と 📋 合格表\n" + "═" * 86 + "\n")
            w.write(f"🏅 合格の 評価: {ev['verdict']} {ev['word']}\n")
            w.write("   基準: この PC が 起動 できた 形 と、apt / dpkg・systemd・ディスクの 空き\n")
            for m, t in ev["items"]:
                w.write(f"   {m} {t}\n")
            nw = sum(1 for m, _ in ev["items"] if m == "⚠️"); nb = sum(1 for m, _ in ev["items"] if m == "❌")
            w.write(f"\n   ✅ {len(ev['items']) - nw - nb} 個 / ⚠️ {nw} 個 / ❌ {nb} 個\n\n")
            if table:
                w.write(table + "\n")
        for title, body in secs.items():
            w.write("═" * 86 + f"\n {title}\n" + "═" * 86 + "\n")
            w.write(body + "\n")
        w.write(f"\n{CREDIT}\n")


def run_sys_mode():
    cute_section(1, "この パソコン の 困った を 根こそぎ", "起動・アップデート・画面の 入れかえで 止まった 原因を 集めるよ (読むだけ)")
    if not confirm_settings(need_work=False):
        cute_info("またね！ 開始せずに終了しました")
        return 0
    log_dir = prepare_log_dir("このパソコン")
    if log_dir is None:
        cute_error("ログフォルダを準備できません（どの候補にも書き込めません）")
        return 1
    cute_info("journalctl・apt の 記録・ロックの 持ち主 などは sudo で 読むよ (何も 変えないよ)")
    if not ask_start():
        cute_info("開始せずに終了しました")
        return 0
    if not ask_sudo(step=2):
        return 1
    stop_event = threading.Event()
    keepalive_thread = threading.Thread(target=keep_sudo_alive, args=(stop_event,), daemon=True)
    keepalive_thread.start()
    started = datetime.now()
    log_file = log_dir / f"PC_{started:%Y%m%d_%H%M%S}.log"
    status, secs, card = "完了", {}, []
    try:
        set_progress(10, "この パソコン の ようすを 集めています")
        start_busy_notice("🩺 この パソコン の ようすを 集めているよ…")
        secs, card = sys_collect()
        for c in card:
            cute_info(c)
    except KeyboardInterrupt:
        status = f"中断 ({stop_word()}) — ここまでの結果のみ"
    except Exception as exc:
        status = f"エラー終了: {type(exc).__name__}: {exc}"
        cute_error(status)
    finally:
        stop_event.set()
        keepalive_thread.join(timeout=1)
        close_busy_notice()
    cute_section(3, "レポートを保存", f"{log_root_dir()} フォルダに 記録します")
    ev, table = None, ""
    try:                                              # 🏅📋 [Ver.3.2] 合格の 評価 → 合格表 (先に 書いて ログにも 入れる)
        ev = sys_pass(card, status)
        cute_info(f"🏅 合格の 評価: {ev['verdict']} {ev['word']}")
        root = prepare_log_dir() or log_dir
        pt = write_sys_pass_row(root, ev, log_file)
        if pt:
            cute_ok(f"📋 合格表に 書いたよ: {pt}")
            table = pass_table_text(root, log_file)
    except Exception as exc:
        cute_warn(f"合格の 評価は 作れなかったよ: {exc}")
    try:
        write_sys_report(log_file, secs, card, started, datetime.now(), status, ev, table)
        cute_ok(f"ログ保存完了: {log_file}")
    except Exception as exc:
        cute_error(f"ログを保存できませんでした: {exc}")
        return 1
    if status == "完了":
        cute_done()
        return 0
    return 1


def choose_mode():
    while True:
        print()
        RECENT_LINES.clear()
        rows = [
            ("iso", "🍓 [1] ISOファイルを展開・超くわしく解析 (起動の しくみ・中の OS・squashfs まで)"),
            ("disk", "🩵 [2] 本体ディスク / USB を根こそぎ解析 (健康診断・パーティション構造・中の OS まで)"),
            ("archive", "🫧 [3] 圧縮ファイルを根こそぎ解析・ログを作る（圧縮の中の圧縮も最後まで）"),
            ("deb", "🎀 [4] .debパッケージを根こそぎ解析・ログを作る（[A] 今ある .deb を選ぶ / [B] ダウンロードして くわしく）"),
            ("sys", "🩺 [5] この パソコン の 困った を 根こそぎ（起動・アップデート・画面の 入れかえ で 止まった 時）"),
            ("diff", "🔍 [6] 2つの ログを 比べる（増えた / 無くなった / 中身が ちがう ファイル・ISO の 入れかえ 確認に）"),
            ("img", "🧱 [7] img ファイルを 根こそぎ（CUTE_RESCUE.img など を ディスク / USB と 同じく・読む だけ）"),
            ("settings", f"📁 保存先・お掃除の 設定（今: {tool_base_dir()} / ログ以外を消す: {'はい' if load_settings()['delete_work'] else 'いいえ'} / html: {'作る' if load_settings()['html'] else '作らない'}）"),
            ("nemo", "🖱️ Nemo の 右クリックに 入れる / 外す"),
            ("color", f"🎨 色を変える（いまの色: {PALETTES[load_palette()]['label']}）"),
            ("font", f"🔤 文字の 大きさ・字体を 変える（いま: {font_label(load_font())}）"),
            ("logwin", f"👀 ようすの 窓（流れる 文）: {'出す' if log_window_on() else '出さない'} → 切りかえる"),
        ]
        picked = ask_list("🌸 どれにする？ 🌸", "やりたいことを 1つ 選んでね ♡", rows)
        if not picked:
            return None
        if picked[0] == "color":
            change_palette()
            continue
        if picked[0] == "font":
            change_font()
            continue
        if picked[0] == "logwin":
            change_log_window()
            continue
        return picked[0]


# ==============================================================================
# 🔐 [Ver.3.1] Linux の 暗号化 (LUKS) を パスワードで 開けて 読む
#    ・聞くのは 解析を 始める 前に 1 回 だけ (部屋 ごとに 3 回まで やり直せる)
#    ・パスワードは cryptsetup に 標準入力で わたす だけ。ファイル・ログ・引数には 出さない
#    ・開ける 時は --readonly (読む だけ)。終わったら 必ず 閉じる
#    ・中が LVM の 時も 読む (この PC と 同じ 名前の LVM の 時は、この PC を 守るため 開けない)
#    ・Windows の BitLocker は 対象外 (開けない)
# ==============================================================================
LUKS_KEYS = {}      # デバイスの パス → パスワード (メモリ だけ)
LUKS_OPENED = []    # 開けた もの (閉じる 順に 使う): ("luks", 名前) / ("vg", VG 名)


def _sudo_n():
    return ["sudo", "-n"] if ROOT_PREFIX else []


def luks_targets(selected):
    """えらんだ ディスクの 中の、まだ 開いて いない LUKS の 部屋"""
    res = []
    for disk in selected:
        for e in disk.get("nodes") or []:
            if (e.get("fstype") or "").lower() != "crypto_luks":
                continue
            try:
                holders = os.listdir(f"/sys/class/block/{e['name']}/holders")
            except OSError:
                holders = []
            if holders:
                cute_info(f"🔓 {e['path']} は もう 開いて いる (この PC が 使って いる) ので、そのまま 読むよ")
                continue
            res.append(e)
    return res


def ask_luks_passwords(selected):
    """🔐 解析の 前に、LUKS の パスワードを 聞いて 確かめる (開けは しない・確かめ だけ)"""
    LUKS_KEYS.clear()
    targets = luks_targets(selected)
    if not targets:
        return
    if shutil.which("cryptsetup", path=SEARCH_PATH) is None:
        cute_warn("cryptsetup が 無いので、暗号化の 部屋は 開けずに 進むよ")
        return
    names = "\n".join(f"・{e['path']}  ({get_human_size(e['size'])})" for e in targets)
    if not ask_question("暗号化 (LUKS) の 部屋が あるよ",
                        f"Linux の 暗号化 (LUKS) の 部屋が {len(targets)} 個 あるよ\n{names}\n\n"
                        "パスワードで 開けて、中も 読む？\n(読む だけ・書きこまない・パスワードは どこにも 残さない)",
                        yes="開けて 読む", no="開けない"):
        cute_info("🔒 暗号化の 部屋は 開けずに 進むよ (見出し だけ 記録)")
        return
    for e in targets:
        for attempt in range(3):
            code, pw = _zen(["--password", f"--title=🔐 {e['path']} ({get_human_size(e['size'])}) の LUKS パスワード 🔐"])
            if code != 0 or not pw:
                cute_info(f"🔒 {e['path']} は 開けずに 進むよ")
                break
            r = run_command(_sudo_n() + ["cryptsetup", "open", "--test-passphrase", e["path"]], input_text=pw + "\n")
            if r.returncode == 0:
                LUKS_KEYS[e["path"]] = pw
                cute_ok(f"🔑 {e['path']} の パスワード OK (開けるのは 解析の 時)")
                pw = ""
                break
            pw = ""
            if attempt < 2:
                show_message("warning", "パスワードが 違う みたい", f"{e['path']}\nもう一度 入れてね ({attempt + 2} 回目 / 3 回まで)")
            else:
                cute_warn(f"🔒 {e['path']} は パスワードが 合わなかったので 開けずに 進むよ")


def _blk(dev):
    """blkid で 種類・名前・UUID を 読む"""
    r = run_command(_sudo_n() + ["blkid", "-p", "-o", "export", dev])
    kv = dict(re.findall(r"^(\w+)=(.*)$", r.stdout or "", re.M))
    size = run_command(_sudo_n() + ["blockdev", "--getsize64", dev]).stdout.strip()
    return kv.get("TYPE", ""), kv.get("LABEL", ""), kv.get("UUID", ""), int(size) if size.isdigit() else 0


def luks_open(entry):
    """🔓 読む だけで 開けて、中の 部屋 (LVM なら 中の 部屋 ぜんぶ) を 返す。戻り値: (部屋の 一覧, ひとこと)"""
    pw = LUKS_KEYS.get(entry["path"])
    if not pw:
        return [], ""
    mname = "cute_ro_" + re.sub(r"[^A-Za-z0-9_]", "_", entry["name"])
    r = run_command(_sudo_n() + ["cryptsetup", "open", "--readonly", "--type", "luks", entry["path"], mname],
                    input_text=pw + "\n")
    pw = ""
    if r.returncode != 0:
        return [], "🔒 開けなかった: " + ((r.stderr or "").strip().splitlines() or ["?"])[-1]
    LUKS_OPENED.append(("luks", mname))
    run_command(["udevadm", "settle", "--timeout=10"])
    dev = f"/dev/mapper/{mname}"
    devs, msg = [dev], ""
    ftype = _blk(dev)[0]
    if ftype.lower() == "lvm2_member":
        vg = run_command(_sudo_n() + ["pvs", "--noheadings", "-o", "vg_name", dev]).stdout.strip()
        allvg = run_command(_sudo_n() + ["vgs", "--noheadings", "-o", "vg_name"]).stdout.split()
        if not vg:
            msg = "中は LVM だけど、まとまり (VG) が 読めなかった"
            devs = []
        elif allvg.count(vg) > 1:
            msg = f"中は LVM「{vg}」。この PC にも 同じ 名前が あるので、この PC を 守るため 開けない"
            devs = []
        else:
            run_command(_sudo_n() + ["vgchange", "-ay", vg])
            LUKS_OPENED.append(("vg", vg))
            run_command(["udevadm", "settle", "--timeout=10"])
            lvs = run_command(_sudo_n() + ["lvs", "--noheadings", "-o", "lv_path", vg]).stdout.split()
            devs = [p for p in lvs if p.startswith("/dev/")]
            msg = f"中は LVM「{vg}」・部屋 {len(devs)} 個"
    res = []
    for d in devs:
        t, lab, uid, size = _blk(d)
        res.append({"name": f"{entry['name']}→{os.path.basename(d)}", "path": d, "size": size, "fstype": t,
                    "label": lab, "uuid": uid, "mountpoints": [], "type": "crypt", "depth": entry.get("depth", 1) + 1,
                    "inner_of": entry["path"]})
    head = f"🔓 パスワードで 開けたよ (読む だけ) → {mname}"
    return res, head + (f" / {msg}" if msg else "")


def luks_close_all():
    """🔐 開けた ものを 逆の 順に ぜんぶ 閉じる"""
    while LUKS_OPENED:
        kind, name = LUKS_OPENED.pop()
        if kind == "vg":
            r = run_command(_sudo_n() + ["vgchange", "-an", name])
        else:
            r = run_command(_sudo_n() + ["cryptsetup", "close", name])
        if r.returncode == 0:
            cute_info(f"🔐 閉じたよ: {name}")
        else:
            cute_warn(f"閉じられなかった: {name} ({(r.stderr or '').strip()[:120]})")


def luks_merge(results):
    """🔓 中の OS を、外側の LUKS の 部屋の 結果に のせる (図解と 合格の 評価で 使う)"""
    for r in results:
        if (r["entry"].get("fstype") or "").lower() != "crypto_luks":
            continue
        inner = [x for x in results if x["entry"].get("inner_of") == r["entry"]["path"]]
        if not inner:
            continue
        best = next((x for x in inner if "🐧" in (x.get("os_one") or "")), None) or \
            next((x for x in inner if x.get("probe")), None)
        if best:
            r["probe"] = best.get("probe") or {}
            r["os_one"] = "🔓 " + (best.get("os_one") or "")
        r["card"] = list(r.get("card") or []) + [f"🔓 {r['entry']['name']}: パスワードで 開けて 中を 読んだよ ({len(inner)} 個)"]


# ==============================================================================
# 🧱 [Ver.3.7] img ファイルを ディスクと 同じく 根こそぎ (ご本人 2026-12-16「img も 調べられる ように」)
#    読む だけの ループ (losetup -r -P) で つないで、[2] と 同じ 調べ方を する。終わったら 必ず 外す
# ==============================================================================
IMG_EXTS = (".img", ".raw")
_PACKED_MAGIC = (b"\xfd7zXZ", b"\x1f\x8b", b"PK\x03\x04", b"7z\xbc\xaf", b"\x28\xb5\x2f\xfd", b"BZh", b"Rar!")


def is_disk_img(path):
    """🧱 ディスクの 形の img か (名前が .img / .raw で、中が 圧縮 でも ISO でも ない)"""
    if not path.is_file() or not path.name.lower().endswith(IMG_EXTS):
        return False
    try:
        with path.open("rb") as f:
            head = f.read(8)
    except OSError:
        return False
    return bool(head) and not head.startswith(_PACKED_MAGIC)


def choose_img_file():
    cute_section(1, "img ファイルを選択", "調べたい .img ファイルを選んでね (読む だけ)")
    try:
        result = run_command(["zenity", "--file-selection", "--title=🧱 調べたい img を 選んでね",
                              f"--filename={str(Path.cwd())}{os.sep}",
                              "--file-filter=img | *.img *.IMG *.raw *.RAW", "--file-filter=すべて | *"])
    except FileNotFoundError:
        cute_error("GTK の 部品が 無いので えらべないよ")
        return None
    chosen = result.stdout.strip() if result.returncode == 0 else ""
    return Path(chosen).expanduser() if chosen else None


def run_img_mode(path=None):
    path = path or choose_img_file()
    if not path:
        cute_info("またね！ 選択をキャンセルしました")
        return 0
    if not is_disk_img(path):
        show_message("warning", "img では ないかも", f"{path.name} は ディスクの 形の img では ないみたい\n(圧縮の img は [3] 圧縮ファイル で 開いてね)")
        return 1
    if not ask_sudo():
        return 1
    r = run_command(["sudo", "losetup", "-r", "-P", "-f", "--show", str(path)])
    loop = r.stdout.strip() if r.returncode == 0 else ""
    if not loop.startswith("/dev/loop"):
        cute_error(f"img を つなげなかったよ: {(r.stderr or '').strip()}")
        return 1
    cute_ok(f"🧱 {path.name} を 読む だけで つないだよ → {loop}")
    try:
        run_command(["sudo", "udevadm", "settle", "--timeout=10"])
        return run_disk_mode({loop: str(path)})
    finally:
        d = run_command(["sudo", "losetup", "-d", loop])
        if d.returncode == 0:
            cute_ok(f"🧱 {loop} を 外したよ ({path.name} は そのまま)")
        else:
            cute_warn(f"🧱 {loop} を 外せなかったよ (あとで 自動で 外れるよ): {(d.stderr or '').strip()}")


def run_disk_mode(only_img=None):
    cute_section(1, "ディスクを選択", "ディスク全体を読み取り専用で調べます。ファイルのコピーはしません")
    items = show_storage_menu(only_img)
    if not items:
        cute_info("解析できる保存媒体が見つかりませんでした")
        return 1
    selected = choose_storage_items(items)
    if not selected:
        cute_info("またね！ 選択をキャンセルしました")
        return 0

    # 📁 ログの 保存先 (ディスク解析は 作業ファイルを 作らないよ)
    if not confirm_settings(need_work=False):
        cute_info("またね！ 開始せずに終了しました")
        return 0
    log_dir = prepare_log_dir()
    if log_dir is None:
        cute_error("ログフォルダを準備できません（どの候補にも書き込めません）")
        return 1

    cute_section(2, "実行前の最終確認", "ディスクそのものには書き込みません")
    for disk in selected:
        cute_info(f"{disk['path']}  {disk['model']}  {get_human_size(disk['size'])}  "
                  f"対象: {disk.get('scope', 'ディスク全体')}（領域 {len(disk['nodes'])} 個）")
    cute_info(f"ログ保存先: {log_dir}")
    cute_warn("ファイル数が多いディスクや、SHA-256を選んだ場合は、時間がかかることがあります")

    cute_info("実施内容: 健康診断 / パーティション構造 / 先頭セクタ / ファイルシステム詳細 / 中の OS / 全ファイル一覧 / 統計")

    # 🔐 SHA-256 は 毎回 えらべるよ (前は 固定で OFF だった)
    pick = ask_list("🔐 SHA-256 (指紋) も 取る？", "時間が かかる ものほど くわしいよ ♡  (えらばずに キャンセルすると「取らない」)", [
        ("none", "🌷 取らない (いちばん 速い)"),
        ("files", "📄 ファイル ひとつずつ (実行ファイルの 判定も するよ・時間 かかる)"),
        ("raw", "💽 ディスク全体の 生データ (全セクタを 読む・時間 かかる)"),
        ("both", "👑 両方 (いちばん くわしい・いちばん 時間 かかる)"),
    ])
    choice = pick[0] if pick else "none"
    do_hash = choice in ("files", "both")   # 全ファイルのSHA-256
    do_raw = choice in ("raw", "both")      # ディスク全体(生データ)のSHA-256
    cute_info(f"SHA-256: ファイルごと {'する' if do_hash else 'しない'} / ディスク全体 {'する' if do_raw else 'しない'}")
    if not ask_start():
        cute_info("開始せずに終了しました")
        return 0

    if not ask_sudo(step=3):
        return 1
    ask_luks_passwords(selected)                     # 🔐 [Ver.3.1] 聞くのは 始める 前に まとめて

    stop_event = threading.Event()
    keepalive_thread = threading.Thread(target=keep_sudo_alive, args=(stop_event,), daemon=True)
    keepalive_thread.start()

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    results = []
    try:
        for disk in selected:
            outcome = analyze_disk(disk, log_dir, do_hash, do_raw, timestamp)
            results.append((disk["path"], outcome))
            if outcome == "interrupted":
                break
    finally:
        luks_close_all()
        LUKS_KEYS.clear()                            # 🔐 パスワードは メモリからも 消す
        stop_event.set()
        keepalive_thread.join(timeout=1)

    print()
    for path, outcome in results:
        label = {"ok": "✓ 完了", "fail": "△ 一部/全部失敗（ログ参照）", "interrupted": "⚠ 中断"}[outcome]
        cute_info(f"{path} : {label}")
    if all(outcome == "ok" for _, outcome in results) and len(results) == len(selected):
        cute_done()
        return 0
    cute_warn(f"完了しなかったものがあります。{log_root_dir()} のログを確認してください")
    return 1


def show_usage():
    """起動時に、かんたんな使い方を表示する。"""
    print()
    cute_line("─", C.LAVENDER)
    print_cute(f"  📖 かんたんな使い方  ({VERSION})", C.LAVENDER)
    print_cute("  [1] ISOファイルを展開・解析（ハッシュ照合・BIOS/UEFI起動・ハイブリッド判定・squashfs）", C.WHITE)
    print_cute("  [2] 本体ディスク / USB を解析（健康診断・MBR/GPT・中の OS・ファイル統計）", C.WHITE)
    print_cute("  📝 ログは .log と 見やすい .html の 2つ できるよ", C.WHITE)
    print_cute("  [3] 圧縮ファイルを根こそぎ解析", C.WHITE)
    print_cute("  [4] .debパッケージを根こそぎ解析（スクリプトは実行せず中身を確認）", C.WHITE)
    print_cute("  [5] この パソコン の 困った を 根こそぎ（起動・apt・画面の 入れかえ・snap・ライブ の 記録）", C.WHITE)
    print_cute("  [6] 2つの ログを 比べる（差分・Windows の ISO を 入れかえた 時の 確かめ など）", C.WHITE)
    print_cute("  [7] img ファイルを 根こそぎ（CUTE_RESCUE.img など を ディスクと 同じく・読む だけで つなぐ）", C.WHITE)
    print_cute("  番号の書き方:  2 = ディスク全体 / 2-1 = ディスク2の1番目の領域", C.WHITE)
    print_cute("  複数選ぶとき:  一覧で チェックを入れて 選ぶ（キャンセルで やめる）", C.WHITE)
    print_cute("  🪟 Windows は レジストリ・BCD・イベントログ まで / 🔐 Linux の 暗号化 (LUKS) は パスワードで 開けて 読む (Ver.3.1)", C.WHITE)
    print_cute("  ※ 解析は読み取り専用。保存媒体には書き込みません", C.GRAY)
    cute_line("─", C.LAVENDER)
    for ln in USAGE_DIAGRAM.splitlines():         # 📖 [Ver.3.0] 使い方の 図解
        print_cute("  " + ln, C.LAVENDER)
    cute_line("─", C.LAVENDER)


# ==============================================================================
# 🔍 [Ver.3.3] [6] 2つの ログを 比べる (差分) (ご本人 2026-12-13「差分も 見れると 良いね・こういう 時」)
#    前に 作った .log を 2 つ 選ぶと、ファイル一覧を 部屋ごとに 比べるよ (ログを 読む だけ・ディスクも ISO も さわらない)
#    読める 一覧: [1] ISO の ファイル一覧 (SHA-256)・Windows イメージ (wim) の 中身 (SHA-1)・squashfs の 中身・
#                 [2] ディスクの 部屋ごとの 全ファイル一覧・[3] [4] の 一覧
# ==============================================================================
_DF_ITEM = re.compile(r"^\[(FILE|DIR|LINK)\]\s+(?:[-dlcbpsDL][-rwxsStT]{9}\S*\s+)?(?:\d+:\d+\s+)?"
                      r"(\d{4}-\d\d-\d\d \d\d:\d\d(?::\d\d)?|-)\s+(?:-|[\d.,]+\s*[KMGTP]?i?B)\s+([\d,]+|-)\s\s(.+)$")
_DF_SQ = re.compile(r"^([-dlcbps])[-rwxsStT]{9}\S*\s+\S+/\S+\s+(\d+)\s+(\d{4}-\d\d-\d\d \d\d:\d\d)\s+(.+)$")
_DF_HASH = re.compile(r"^\s+└ (SHA-256|SHA-1) ([0-9a-fA-F]{20,})")
_DF_PART = re.compile(r"^ 📦 6-(\d+)\s+(\S+)\s+\((.*)\)")
_DF_WIM = re.compile(r"^🌸 \[(.+?) の (\d+) 番「(.*)」 の 全ファイル一覧\]")
_DF_SQH = re.compile(r"^🌸 \[squashfs の 全ファイル一覧: (.+?)\]")


def diff_parse_log(path):
    """ログの ファイル一覧を 読む → {部屋: {名前: (種類, 日時, バイト, ハッシュ)}}・まとめの 行・見出し"""
    rooms, summary, title = {}, [], ""
    base, sub, last, in_sum = None, None, None, False
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for n, line in enumerate(f):
            line = line.rstrip("\n")
            if n < 6 and not title and ("REPORT" in line or "解析" in line or "PC " in line):
                title = line.strip()
            if in_sum:
                if line.startswith("====") or line.startswith("═══"):
                    if summary:
                        in_sum = False
                elif line.strip() and len(summary) < 300:
                    summary.append(line.strip())
            if "SUMMARY" in line or "ひと目でわかるまとめ" in line:
                if not line.lstrip().startswith(("1.", "  1.")) or "SUMMARY" in line or line.startswith(" 0."):
                    in_sum = True
                continue
            m = _DF_PART.match(line)
            if m:
                base, sub, last = f"部屋 {m.group(1)} ({m.group(3).split(',')[0]})", None, None
                continue
            if line.startswith(" 6. 📂 FILE LIST"):
                base, sub, last = "ISO の 中", None, None
                continue
            if line.startswith("🌸 ["):
                m = _DF_WIM.match(line)
                m2 = _DF_SQH.match(line)
                if m:
                    sub = f"Windows イメージ {m.group(1)} [{m.group(2)}] {m.group(3)}"
                elif m2:
                    sub = f"squashfs {m2.group(1)}"
                elif "番との ちがい" in line:
                    sub = "-"                         # wim の 中の 比べは 読まない
                else:
                    sub = None
                last = None
                continue
            room = sub if sub else base
            if not room or room == "-":
                continue
            m = _DF_HASH.match(line)
            if m and last is not None:
                d = rooms[last[0]]
                k, t, b, _ = d[last[1]]
                d[last[1]] = (k, t, b, m.group(2).lower())
                continue
            m = _DF_ITEM.match(line)
            if m:
                kind = {"FILE": "F", "DIR": "D", "LINK": "L"}[m.group(1)]
                b = int(m.group(3).replace(",", "")) if m.group(3) != "-" else -1
                name = m.group(4).strip()
                rooms.setdefault(room, {})[name] = (kind, m.group(2), b if kind == "F" else -1, "")
                last = (room, name)
                continue
            if room.startswith("squashfs"):
                m = _DF_SQ.match(line)
                if m:
                    kind = {"-": "F", "d": "D", "l": "L"}.get(m.group(1), "F")
                    name = m.group(4).strip()
                    if name.startswith("squashfs-root/"):
                        name = name[len("squashfs-root/"):]
                    rooms.setdefault(room, {})[name] = (kind, m.group(3), int(m.group(2)) if kind == "F" else -1, "")
                    last = (room, name)
    return rooms, summary, title


DIFF_MERGED = [None]      # 🔍 部屋を まとめた 時の 中身 (レポートで 使う)


def diff_compare(ra, rb):
    """部屋ごとに 比べる → [(部屋, 増えた, 無い, 中身, 日付だけ, 同じ数, 前だけの部屋?)]
    部屋の 名前が 1 つも 合わない 時 (ISO の 形 と DD の 形 など) は、部屋を まとめて 比べる"""
    out = []
    if ra and rb and not set(ra) & set(rb):
        def merged(r):
            m = {}
            for v in r.values():
                m.update(v)
            return m
        key = "ぜんぶの 部屋 (まとめて)"
        ra, rb = {key: merged(ra)}, {key: merged(rb)}
        DIFF_MERGED[0] = (ra, rb)
    else:
        DIFF_MERGED[0] = None
    for room in list(dict.fromkeys(list(ra) + list(rb))):
        a, b = ra.get(room), rb.get(room)
        if a is None or b is None:
            out.append((room, [], [], [], [], 0, "前だけ" if b is None else "今だけ", len(a or b)))
            continue
        add = sorted(k for k in b if k not in a)
        gone = sorted(k for k in a if k not in b)
        chg, dat, same = [], [], 0
        for k in a:
            if k not in b:
                continue
            ka, ta, ba, ha = a[k]
            kb, tb, bb, hb = b[k]
            if ka != kb or ba != bb or (ha and hb and ha != hb):
                chg.append(k)
            elif ta != tb and ka == "F":
                dat.append(k)
            else:
                same += 1
        chg.sort(key=lambda k: -abs(b[k][2] - a[k][2]))
        out.append((room, add, gone, chg, dat, same, "", 0))
    return out


def _df_size(v):
    return get_human_size(v) if v >= 0 else "-"


@log_writer
def write_diff_report(log_file, pa, pb, ra, rb, sa, sb, res, ta, tb):
    with log_file.open("w", encoding="utf-8") as w:
        w.write("♡" * 86 + "\n")
        w.write(" 🎀 CUTE HANDMADE LINUX — LOG DIFF REPORT (2つの ログを 比べる) 🎀\n")
        w.write(f"    {VERSION}   {CREDIT}\n")
        w.write("♡" * 86 + "\n\n")
        w.write("📖 このログの読み方\n  1. まとめ … 部屋ごとに 増えた / 無くなった / 中身が ちがう の 数\n"
                "  2. まとめ欄の ちがい … それぞれの ログの「ひと目でわかるまとめ」で ちがう 行\n"
                "  3. くわしい ちがい … 部屋ごとの ファイルの 名前 (中身が ちがう ものは 大きさの 差が 大きい 順)\n"
                "  ➕ 今だけに ある / ➖ 前だけに ある / ✏️ 大きさか 中身 (SHA) が ちがう / 🕒 日付だけ ちがう\n"
                "  ※ ログを 読んで 比べた だけ。ディスクや ISO には さわって いないよ\n\n")
        for tag, p, t, r in (("① 前", pa, ta, ra), ("② 今", pb, tb, rb)):
            try:
                st = Path(p).stat()
                when = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")
            except OSError:
                when = "?"
            n = sum(len(v) for v in r.values())
            w.write(f"{tag}: {p}\n      ({when} ・ {t or '-'} ・ 一覧の 行 {n:,} 個 ・ 部屋 {len(r)} 個)\n")
        w.write("\n" + "=" * 100 + "\n 1. 🍰 SUMMARY / ひと目でわかるまとめ\n" + "=" * 100 + "\n")
        tot = [0, 0, 0, 0]
        for room, add, gone, chg, dat, same, only, cnt in res:
            if only:
                w.write(f"  {'➖' if only == '前だけ' else '➕'} {room}: {only}に ある 部屋 ({cnt:,} 個)\n")
                continue
            mark = "🟰" if not (add or gone or chg) else "🔀"
            w.write(f"  {mark} {room}: ➕ {len(add):,} / ➖ {len(gone):,} / ✏️ {len(chg):,} / 🕒 {len(dat):,} / 同じ {same:,}\n")
            for i, v in enumerate((add, gone, chg, dat)):
                tot[i] += len(v)
        if not res:
            w.write("  (どちらの ログにも ファイル一覧が 見つからなかったよ)\n")
        w.write(f"\n  ぜんぶで: ➕ 増えた {tot[0]:,} / ➖ 無くなった {tot[1]:,} / ✏️ 中身が ちがう {tot[2]:,} / 🕒 日付だけ {tot[3]:,}\n")
        if res and not any(tot[:3]) and not any(r[6] for r in res):
            w.write("  🌸 ファイルの 名前・大きさ・中身は 同じ だよ\n")
        w.write("\n" + "=" * 100 + "\n 2. 📝 まとめ欄の ちがい\n" + "=" * 100 + "\n")
        only_a = [x for x in sa if x not in set(sb)]
        only_b = [x for x in sb if x not in set(sa)]
        if not only_a and not only_b:
            w.write("  (まとめ欄は 同じ・または まとめ欄が 無い ログ)\n")
        for x in only_a:
            w.write(f"  ➖ 前: {x}\n")
        for x in only_b:
            w.write(f"  ➕ 今: {x}\n")
        w.write("\n" + "=" * 100 + "\n 3. 🔍 くわしい ちがい\n" + "=" * 100 + "\n")
        for room, add, gone, chg, dat, same, only, cnt in res:
            w.write(f"\n🌸 [{room}]\n")
            if only:
                w.write(f"   {only}に ある 部屋だよ ({cnt:,} 個)\n")
                continue
            a, b = ra[room], rb[room]
            for title, lst, src in (("➕ 今だけに ある", add, b), ("➖ 前だけに ある", gone, a)):
                w.write(f"  {title} ({len(lst):,} 個)\n")
                for k in lst:
                    w.write(f"     {src[k][0]} {_df_size(src[k][2]):>11}  {k}\n")
            w.write(f"  ✏️ 大きさか 中身が ちがう ({len(chg):,} 個・差が 大きい 順)\n")
            for k in chg:
                ka, ta_, ba, ha = a[k]
                kb, tb_, bb, hb = b[k]
                dif = bb - ba if ba >= 0 and bb >= 0 else 0
                sign = "+" if dif > 0 else ("-" if dif < 0 else "±")
                w.write(f"     {k}\n        前 {_df_size(ba):>11} ({ba:,})  {ta_}  {ha[:16] if ha else ''}\n"
                        f"        今 {_df_size(bb):>11} ({bb:,})  {tb_}  {hb[:16] if hb else ''}   差 {sign}{get_human_size(abs(dif))}\n")
            w.write(f"  🕒 日付だけ ちがう ({len(dat):,} 個・大きさと 中身は 同じ)\n")
            for k in dat[:500]:
                w.write(f"     {a[k][1]} → {b[k][1]}  {k}\n")
            if len(dat) > 500:
                w.write(f"     … ほか {len(dat) - 500:,} 個\n")
        w.write(f"\n{CREDIT}\n")


def pick_log(title, start):
    code, out = _zen(["--file-selection", f"--title={title}", f"--filename={start}{os.sep}",
                      "--file-filter=ログ (.log) | *.log", "--file-filter=すべて | *"])
    if code != 0 or not out.strip():
        return None
    return Path(out.strip()).expanduser()


def run_diff_mode(pa=None, pb=None):
    """🔍 [6] 2つの ログを 比べる"""
    cute_section(1, "2つの ログを 比べる", "前に 作った .log を 2 つ えらぶよ (読む だけ)")
    start = log_root_dir()
    if pa is None:
        pa = pick_log("🔍 ① 前の ログ (比べる もと) を 選んでね", start)
        if pa is None:
            cute_info("またね！ 選択をキャンセルしました")
            return 0
    if pb is None:
        pb = pick_log("🔍 ② 今の ログ (新しい 方) を 選んでね", pa.parent)
        if pb is None:
            cute_info("またね！ 選択をキャンセルしました")
            return 0
    if pa.resolve() == pb.resolve():
        show_message("warning", "同じ ログだよ", "ちがう 2 つの ログを 選んでね")
        return 1
    log_dir = prepare_log_dir("比べる")
    if log_dir is None:
        cute_error("ログフォルダを準備できません（どの候補にも書き込めません）")
        return 1
    cute_info(f"① 前: {pa}")
    cute_info(f"② 今: {pb}")
    start_busy_notice("🔍 2つの ログを 比べているよ…")
    try:
        set_progress(10, "① 前の ログを 読んでいます")
        ra, sa, ta = diff_parse_log(pa)
        set_progress(45, "② 今の ログを 読んでいます")
        rb, sb, tb = diff_parse_log(pb)
        set_progress(80, "比べています")
        res = diff_compare(ra, rb)
        if DIFF_MERGED[0]:
            ra, rb = DIFF_MERGED[0]
        log_file = log_dir / f"DIFF_{datetime.now():%Y%m%d_%H%M%S}.log"
        write_diff_report(log_file, pa, pb, ra, rb, sa, sb, res, ta, tb)
        set_progress(100, "おわったよ")
    except OSError as exc:
        close_busy_notice()
        cute_error(f"ログを 読めなかったよ: {exc}")
        return 1
    close_busy_notice()
    tot = [sum(len(r[i]) for r in res) for i in (1, 2, 3)]
    cute_ok(f"ログ保存完了: {log_file}")
    show_message("info", "比べ おわったよ",
                 f"➕ 増えた {tot[0]:,} / ➖ 無くなった {tot[1]:,} / ✏️ 中身が ちがう {tot[2]:,}\n\n📝 {log_file}")
    cute_done()
    return 0


def main():
    if os.geteuid() == 0:
        cute_header()
        cute_error("最初からsudoで起動しないでください")
        cute_info("通常ユーザーとして実行すると、ダイアログを表示できます")
        return 1

    cute_header()
    show_usage()
    RECENT_LINES.clear()                 # 🆕 [Ver.4.0] 開始の 確認には 今回の 内容 だけ 出す

    # 🖱️ Nemo (右クリック) や コマンドで ファイルが わたされたら、メニューを 出さずに すぐ 解析
    targets = selected_targets()
    if len(targets) == 2 and all(t.suffix == ".log" for t in targets):   # 🔍 [Ver.3.3] .log を 2 つ わたすと 比べる
        return run_diff_mode(*sorted(targets, key=lambda t: t.stat().st_mtime))
    if targets:
        cute_info(f"わたされた ファイル: {len(targets)} 個")
        return run_targets(targets)

    while True:
        mode = choose_mode()
        if mode is None:
            cute_info("またね！ 終了します")
            return 0
        if mode == "settings":
            change_settings_menu()
            continue
        if mode == "nemo":
            nemo_menu()
            continue
        break
    if mode == "disk":
        return run_disk_mode()
    if mode == "archive":
        return run_archive_mode()
    if mode == "deb":
        return run_deb_mode()
    if mode == "sys":
        return run_sys_mode()
    if mode == "diff":
        return run_diff_mode()
    if mode == "img":
        return run_img_mode()
    return run_iso_mode()


def disc_fs_size(dev, sudo=False):
    """💿 [Ver.3.4] ディスクの 中身の 本当の 大きさ (ISO9660 の 16 番目の 箱の 80 バイト目)。
    ドライブは「入れ物 全体」(DVD なら 4.7GB〜) を 教える ので、そのまま だと 大きすぎる (ご本人 2026-12-14: 1.2GB が 22.56GB)
    読めない 時は 0"""
    try:
        if sudo:
            r = subprocess.run(["sudo", "dd", f"if={dev}", "bs=2048", "skip=16", "count=1", "status=none"],
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            pvd = r.stdout
        else:
            with open(dev, "rb") as f:
                f.seek(16 * 2048)
                pvd = f.read(2048)
    except OSError:
        return 0
    if len(pvd) >= 84 and pvd[1:6] == b"CD001":
        return int.from_bytes(pvd[80:84], "little") * 2048
    return 0


def optical_discs():
    """💿 [Ver.3.4] 光学ドライブに 入って いる ディスク (中身の ある もの だけ) → [(path, 大きさ, 名前, 機械)]"""
    out = []
    for dev in read_lsblk() or []:
        if (dev.get("type") or "").lower() != "rom":
            continue
        try:
            size = int(dev.get("size") or 0)
        except (TypeError, ValueError):
            size = 0
        if size <= 0:
            continue
        path = dev.get("path") or f"/dev/{dev.get('name')}"
        fs = disc_fs_size(path)
        if 0 < fs <= size:
            size = fs
        out.append((path, size, (dev.get("label") or "").strip(), device_model(dev) or ""))
    return out


def copy_disc_image(dev, size, dest):
    """💿 [Ver.3.4] ディスクを 読む だけで ISO に 写す (ディスクには 書かない)。2048 バイト ずつ・大きさ ぴったり"""
    drive = size
    fs = disc_fs_size(dev, sudo=True)
    if fs > 0:
        size = fs           # 中身の 本当の 大きさ だけ 写す (入れ物 全体は 写さない)
    count = size // 2048
    cute_info(f"💿 {dev} を 読んで {dest.name} に 写して いるよ ({get_human_size(size)})")
    r = subprocess.run(["sudo", "dd", f"if={dev}", f"of={dest}", "bs=2048", f"count={count}",
                        "iflag=fullblock", "status=progress"])
    if r.returncode != 0:
        raise RuntimeError(f"ディスクを 読めなかったよ ({dev}・終わりの 番号 {r.returncode})")
    uid, gid = os.getuid(), os.getgid()
    run_command(["sudo", "chown", f"{uid}:{gid}", str(dest)])
    got = dest.stat().st_size
    notes = [f"💿 ドライブが 教えた 大きさ {drive:,} バイト・中身 (ISO9660) {fs:,} バイト・写せた ISO {got:,} バイト"]
    if got != count * 2048:
        cute_warn(f"写せた 大きさが ちがうよ ({get_human_size(got)} / {get_human_size(count * 2048)})")
    # ISO9660 の 決まりの 大きさ (16 番目の 箱の 80 バイト目) と くらべる
    try:
        with dest.open("rb") as f:
            f.seek(16 * 2048)
            pvd = f.read(2048)
        if pvd[1:6] == b"CD001":
            vol = int.from_bytes(pvd[80:84], "little") * 2048
            if vol > got:
                notes.append("⚠️ 写した ISO は ISO9660 より 短い (ドライブが 小さく 教えて いる)。"
                             "中身は ディスクを 直接 つないで 写すよ・ハッシュや El Torito は 短い ISO の もの")
                cute_warn(notes[-1])
    except OSError:
        pass
    cute_ok(f"💿 写したよ: {dest}")
    return notes


def run_iso_mode(iso_path=None):
    """[1] ISO の 展開・解析 (Nemo から 来た 時は iso_path が わたされるよ)
    💿 [Ver.3.4] 光学ドライブに ディスクが 入って いる 時は、ディスクも 選べるよ
       (ImgBurn などで 焼いた ディスク・Windows の 修復ディスク など。読む だけで ISO に 写してから 調べる)"""
    disc = None
    if iso_path is None:
        discs = optical_discs()
        if discs:
            rows = [("file", "📄 ISO ファイルを 選ぶ")]
            rows += [(d[0], f"💿 ディスク {d[0]}  {d[2] or '(名前 なし)'}  {get_human_size(d[1])}  {d[3]}") for d in discs]
            pick = ask_list("💿 何を 調べる？", "ISO ファイル か、光学ドライブの ディスク を えらんでね ♡\n"
                            "ディスクは 読む だけ (書きこみ しない)。いったん ISO に 写してから 調べるよ", rows)
            if pick is None:
                cute_info("またね！ 選択をキャンセルしました")
                return 0
            disc = next((d for d in discs if pick and d[0] == pick[0]), None)
        if disc is None:
            iso_path = choose_file()
    if iso_path is None and disc is None:
        cute_info("またね！ ISO選択をキャンセルしました")
        return 0

    if disc:
        dname = sanitize_name(disc[2] or Path(disc[0]).name) or "disc"
        cute_ok(f"ディスクを 確認しました: {disc[0]}  {disc[2]}  {disc[3]}")
        cute_info(f"サイズ: {get_human_size(disc[1])}")
        src_size = disc[1]
    else:
        try:
            validate_iso(iso_path)
            iso_path = iso_path.resolve()
            cute_ok(f"ISOを確認しました: {iso_path.name}")
            cute_info(f"サイズ: {get_human_size(iso_path.stat().st_size)}")
        except Exception as exc:
            cute_error(str(exc))
            return 1
        src_size = iso_path.stat().st_size

    # 📁 保存先 (作業ファイルも ログも ここに まとめて 出るよ)
    if not confirm_settings(need_work=True, size_hint=src_size * (3 if disc else 2)):
        cute_info("またね！ 開始せずに終了しました")
        return 0
    destination = prepare_work_dir()
    if destination is None:
        return 1
    if disc:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        iso_path = destination / f"ディスク_{dname}_{stamp}.iso"

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = safe_output_directory(destination, iso_path, timestamp)
    log_dir = prepare_log_dir("ISO")
    if log_dir is None:
        cute_error("ログフォルダを準備できません（どの候補にも書き込めません）")
        return 1

    log_file = log_dir / f"ISO_{sanitize_name(iso_path.stem)}_{timestamp}.log"

    # 🗜️ squashfs (Live ISO の OS 本体) を どうするか えらぶ
    sq_pick = ask_list("🗜️ squashfs (OS 本体) は どうする？",
                       "Live ISO の 中の OS 本体 (filesystem.squashfs など) の 調べ方を えらんでね ♡", [
                           ("list", "📜 一覧だけ (速い・容量 いらない・元の 権限も 見られる) ← おすすめ"),
                           ("full", "📦 全部展開して SHA-256 まで (数GB・数十万ファイル・時間と 容量が たくさん いるよ)"),
                       ])
    if sq_pick is None:
        cute_info("開始せずに終了しました")
        return 0
    sq_mode = sq_pick[0] if sq_pick else "list"

    cute_section(3, "実行前の最終確認", "物理ディスクそのものには書き込みません")
    if disc:
        cute_info(f"ディスク  : {disc[0]}  {disc[2]}  {disc[3]} (読む だけ → 下の ISO に 写す)")
    cute_info(f"ISO       : {iso_path}")
    cute_info(f"保存先    : {destination}")
    cute_info(f"展開先    : {out_dir}")
    cute_info(f"ログ      : {log_file}" + ("  (+ 同じ 名前の .html)" if load_settings()["html"] else "  (html は 作らない)"))
    cute_info(f"squashfs  : {'一覧だけ' if sq_mode == 'list' else '全部展開して SHA-256 まで'}")
    cute_warn("展開先に十分な空き容量があることを確認してください")

    if not ask_start():
        cute_info("開始せずに終了しました")
        return 0

    if not ask_sudo(step=4):
        return 1

    started = datetime.now()
    stop_event = threading.Event()
    keepalive_thread = threading.Thread(
        target=keep_sudo_alive, args=(stop_event,), daemon=True
    )
    keepalive_thread.start()

    created_output = False
    report_written = False
    fail_status = ""
    fail_detail = ""
    try:
        if disc:
            set_progress(2, "ディスクを 読んで ISO に 写しています")
            disc_notes = copy_disc_image(disc[0], disc[1], iso_path)
        # STEP 5: ISO ファイル そのもの
        set_progress(5, "ISO の ハッシュと 起動の しくみを 調べています")
        cute_section(5, "ISO ファイル そのものを 解析", "ハッシュ・照合・ボリューム情報・El Torito・ハイブリッド判定")
        disk_info, card = inspect_iso(iso_path)
        if disc:
            card[0:0] = [f"💿 ディスクから 写した: {disc[0]}  {disc[2] or '(名前 なし)'}  {disc[3]}  {get_human_size(disc[1])}"] + disc_notes
        for line in card:
            cute_info(line)
        cute_ok("ISOの構造情報を取得しました")

        # STEP 6: 展開
        set_progress(25, "ISOを展開しています（時間がかかります）")
        cute_section(6, "ISOを読み取り専用で展開", "元のISOは変更しません")
        out_dir.mkdir(parents=False, exist_ok=False)
        created_output = True
        bad = copy_iso_contents(iso_path, out_dir, src_dev=disc[0] if disc else None)
        if bad:
            card.append(f"⚠️ ディスクから 読めなかった もの {len(bad)} 件 (下の 解析は 読めた もの だけ)")
            card += [f"   {x}" for x in bad[:20]]
        cute_ok("ISOのファイルを展開しました" + (" (ディスクを 直接 つないだよ)" if disc else ""))

        # STEP 7: 中身の くわしい 解析
        set_progress(40, "中身を くわしく 調べています (ディストリ・照合・起動メニュー・squashfs)")
        cute_section(7, "中身の くわしい 解析", "ディストリ判定・md5 照合・起動メニュー・カーネル・squashfs・Windows")
        tree_text, tree_card, sq_rows = inspect_iso_tree(out_dir, sq_mode)
        card += tree_card
        if sq_rows:
            sq_stats = FileStats()
            sq_stats.merge_listing(sq_rows)
            tree_text += "🌸 [squashfs・Windows イメージの 中身の 統計]\n" + sq_stats.render() + "\n"
        for line in tree_card:
            cute_info(line)

        # STEP 8: 中の 圧縮
        set_progress(55, "内部の圧縮ファイルを開いています")
        cute_section(8, "内部アーカイブを再帰的に展開",
                     "ZIP/TAR/gzip/bzip2/xz/7z/RAR/CAB" + (" + squashfs / zstd / lz4 など ぜんぶ" if sq_mode == "full" else ""))
        if sq_mode == "full":
            deep = deep_extract_archives(out_dir, log_file.parent, extended=True, max_depth=ARCHIVE_MAX_DEPTH,
                                         max_files=ARCHIVE_MAX_FILES, title="ISO", write_side=False)
        else:
            deep = deep_extract_archives(out_dir, log_file.parent, title="ISO", write_side=False)
        cute_ok(f"深掘り解析: アーカイブ {deep['archives']:,} 個 / 追加ファイル {deep['files']:,} 個")
        if deep["errors"]:
            cute_warn(f"深掘り解析で {len(deep['errors'])} 件のエラー/警告 (ログの 4. に 記録)")

        # STEP 9: 全ファイル
        set_progress(80, "ファイルを解析しています（SHA-256）")
        cute_section(9, "ファイル解析とSHA-256", "ISO内と追加展開ファイルを解析します")
        scan = scan_extracted_tree(out_dir)
        cute_ok(f"ファイル {scan['files']:,} 個 / フォルダ {scan['dirs']:,} 個")
        cute_info(f"合計サイズ: {get_human_size(scan['bytes'])}")
        if scan["errors"]:
            cute_warn(f"解析中に {len(scan['errors'])} 件のエラーがありました。ログを確認してください")

        # STEP 10: レポート
        set_progress(95, "ログを書いています")
        cute_section(10, "レポートを保存", f"{log_root_dir()} フォルダに詳細を記録します")
        finished = datetime.now()
        write_report(log_file, iso_path, out_dir, disk_info, scan, started, finished, mode="iso", deep=deep,
                     card=card, detail_text=tree_text, detail_title="中身の くわしい 解析 (ディストリ・照合・起動・squashfs)")
        report_written = True
        cute_ok(f"ログ保存完了: {log_file}")
        finish_work([out_dir] + ([iso_path] if disc else []), log_file)
        cute_done()
        return 0

    except KeyboardInterrupt:
        cute_warn("処理を中断しました")
        fail_status, fail_detail = f"中断 ({stop_word()})", "ユーザーにより中断されました"
        return 130
    except subprocess.CalledProcessError as exc:
        cute_error(f"コマンドに失敗しました: {exc.cmd}")
        if exc.stderr:
            cute_error(str(exc.stderr).strip())
        cute_warn("不完全な展開先は安全のため自動削除しません。内容を確認してください")
        fail_status = "コマンド失敗"
        fail_detail = f"コマンド: {exc.cmd}\n終了コード: {exc.returncode}\n標準エラー:\n{exc.stderr or ''}"
        return 1
    except Exception as exc:
        cute_error(f"処理中にエラーが発生しました: {exc}")
        if created_output:
            cute_warn(f"途中まで作成されたフォルダ: {out_dir}")
            cute_warn("データ保護のため、自動削除せず残しています")
        fail_status, fail_detail = "例外", f"{type(exc).__name__}: {exc}"
        return 1
    finally:
        stop_event.set()
        keepalive_thread.join(timeout=1)
        if not report_written:
            try:
                write_failure_log(log_file, iso_path, out_dir, started,
                                  fail_status or "未完了", fail_detail)
                cute_warn(f"途中経過のログを保存しました: {log_file}")
            except Exception as log_exc:
                cute_error(f"ログも保存できませんでした: {log_exc}")


# ==============================================================================
# 📁 保存先の 設定 (Ver.2.3)
#    ・作業ファイル (展開した 中身) も ログも、ぜんぶ 選んだ 保存先に まとめて 出るよ
#
#        <保存先>/根こそぎ解析/
#            ├─ ログ/   … .log と .html (新しい順に LOG_KEEP_COUNT 個 残す)
#            └─ 作業/   … ISO・圧縮・.deb を 展開した 中身 (deb ダウンロードも ここ)
#
#    ・「ログ以外を 消す」が はい なら、ログを 書いた あとで 作業/ の 中身を 消すよ
#    ・設定は 覚えておくよ (~/.config/cute_iso_tool/settings.json)
# ==============================================================================
SETTINGS_FILE = Path.home() / ".config" / "cute_iso_tool" / "settings.json"
TOOL_FOLDER_NAME = "根こそぎ解析"
LOG_SUBDIR = "ログ"
WORK_SUBDIR = "作業"
SETTINGS_CONFIRMED = False      # まとめて 解析する 時は、設定の 確認を 1回 だけに するため
BATCH_MODE = False              # Nemo で 何個も 選んだ 時
BATCH_STARTED = False


def load_settings():
    data = {}
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    root = data.get("save_root") or str(Path.home())
    # 📝 [Ver.3.0] ログ (.log と .html) の 場所は 設定で 決める (空 = 保存先の 中の 根こそぎ解析/ログ)
    return {"save_root": root, "delete_work": bool(data.get("delete_work", False)),
            "log_root": data.get("log_root") or "",
            "html": bool(data.get("html", True))}        # 🌐 [Ver.3.3] html も 作る (はじめは はい)


def log_root_dir(settings=None):
    """📝 [Ver.3.0] ログ (.log と .html は 同じ 場所) の 場所"""
    settings = settings or load_settings()
    return Path(settings["log_root"]) if settings.get("log_root") else tool_base_dir(settings) / LOG_SUBDIR


def save_settings(settings):
    try:
        SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS_FILE.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass


def tool_base_dir(settings=None):
    settings = settings or load_settings()
    return Path(settings["save_root"]) / TOOL_FOLDER_NAME


def choose_save_root(current):
    """📁 保存先フォルダを ダイアログで 選ぶ (書き込めるか・読み取り専用で ないか 確かめるよ)"""
    code, out = _zen(["--file-selection", "--directory",
                      "--title=📁 保存先を 選んでね (作業ファイルも ログも ここに まとめて 出るよ) 📁",
                      f"--filename={current}{os.sep}"])
    if code != 0 or not out.strip():
        return None
    return _check_destination(Path(out.strip()).expanduser())


def _do_settings(o):
    """📁 [Ver.4.0.1] 保存先の 設定を 1 枚の 窓で (レ点は その場で 切りかえ・決定で おわり)
    戻り値: ("go" / "dest" / "log" / "logreset" / None, delete_work, html)"""
    d, box = base_dialog({"title": o["title"]}, "📁")
    width = fit_size(720, -1)[0]
    box.set_size_request(width - 24, -1)
    box.pack_start(make_label(o["info"], {"no-markup": True}, width_chars=1), False, False, 0)
    btns = Gtk.Box(spacing=6)
    picked = {"what": None}

    def pick(_b, what):
        picked["what"] = what
        d.response(Gtk.ResponseType.APPLY)
    for what, label in (("dest", "📁 保存先を 変える"), ("log", "📝 ログの 場所を 変える")) + \
            ((("logreset", "↩️ ログの 場所を 戻す"),) if o["log_custom"] else ()):
        b = Gtk.Button(label=label)
        b.connect("clicked", pick, what)
        btns.pack_start(b, False, False, 0)
    box.pack_start(btns, False, False, 0)
    ck_clean = Gtk.CheckButton(label="🧹 ログ以外 (作業ファイル) を 消す")
    ck_clean.set_active(o["delete_work"])
    if o["need_work"]:
        box.pack_start(ck_clean, False, False, 0)
    ck_html = Gtk.CheckButton(label="🌐 html も 作る (外すと .log だけ)")
    ck_html.set_active(o["html"])
    box.pack_start(ck_html, False, False, 0)
    d.add_button("キャンセル", Gtk.ResponseType.CANCEL)
    _go(d.add_button(o["ok"], Gtk.ResponseType.OK))
    d.set_default_response(Gtk.ResponseType.OK)
    d.set_default_size(width, -1)
    d.show_all()
    r = d.run()
    vals = (ck_clean.get_active(), ck_html.get_active())
    d.destroy()
    if r == Gtk.ResponseType.OK:
        return ("go",) + vals
    if r == Gtk.ResponseType.APPLY:
        return (picked["what"],) + vals
    return (None,) + vals


def confirm_settings(need_work=True, size_hint=0, step=2):
    """▶️ 始める 前に 保存先と「ログ以外を 消す」を 確かめる・変える。
    戻り値: True = 進む / False = やめる"""
    global SETTINGS_CONFIRMED
    if SETTINGS_CONFIRMED:
        return True
    cute_section(step, "保存先の 確認", "作業ファイルの 場所と、ログ (.log と .html) の 場所を 確かめるよ")
    settings = load_settings()
    while True:
        base = tool_base_dir(settings)
        try:
            Path(settings["save_root"]).mkdir(parents=True, exist_ok=True)
            free = shutil.disk_usage(settings["save_root"]).free
        except OSError:
            free = 0
        enough = (not size_hint) or free >= size_hint
        info = (f"📁 保存先: {base}\n"
                + (f"      └─ {WORK_SUBDIR}/  (展開した 作業ファイル)\n" if need_work else "")
                + f"📝 ログ (.log と .html): {log_root_dir(settings)}\n"
                + "      ├─ sda/ sdb/ … (ディスクは デバイスごと)・ISO/ 圧縮ファイル/ deb/ このパソコン/\n"
                + f"      └─ {PASS_TABLE_NAME}\n"
                + f"💾 空き: {get_human_size(free)}"
                + (f"  /  必要そう: {get_human_size(size_hint)} {'✅' if enough else '⚠ 足りない かも'}" if size_hint else ""))
        # 📁 [Ver.4.0.1] 1 枚の 窓: レ点は その場で 切りかえ・決定で おわり (ご本人「設定を 変えて 決定 押しても 設定画面に 戻される」)
        try:
            picked = ui(_do_settings, {"title": "📁 保存先の 設定 📁" if step == 0 else "📁 保存先の 確認 📁",
                                       "info": info, "need_work": need_work, "log_custom": bool(settings.get("log_root")),
                                       "delete_work": settings["delete_work"], "html": settings["html"],
                                       "ok": "決定 🌸" if step == 0 else "▶️ この 設定で 始める"})
        except KeyboardInterrupt:
            raise
        except Exception as exc:            # noqa: BLE001
            sys.__stderr__.write(f"画面を 出せなかったよ: {exc}\n")
            picked = (None, settings["delete_work"], settings["html"])
        if need_work:
            settings["delete_work"] = picked[1]
        settings["html"] = picked[2]
        if not picked[0]:
            cute_info("保存先の 確認で やめたよ")
            return False
        if picked[0] == "go":
            if step != 0 and not enough and not ask_question("空きが 足りない かも",
                                               f"空き {get_human_size(free)} / 必要そう {get_human_size(size_hint)}\n\nこのまま 続ける？"):
                continue
            save_settings(settings)
            if step == 0:                            # 📁 [Ver.4.0.1] メニューの 設定: 覚えて メニューに 戻る
                cute_ok(f"設定を 覚えたよ: {base}")
                return True
            SETTINGS_CONFIRMED = True
            cute_ok(f"保存先: {base}")
            if need_work:
                cute_ok("ログ以外を 消す: " + ("はい (ログを 書いた あとで 作業ファイルを 消すよ)" if settings["delete_work"] else "いいえ (作業ファイルも 残すよ)"))
            return True
        if picked[0] == "dest":
            new = choose_save_root(settings["save_root"])
            if new is not None:
                settings["save_root"] = str(new)
        elif picked[0] == "log":
            code, outp = _zen(["--file-selection", "--directory",
                               "--title=📝 ログ (.log と .html) を 出す 場所を 選んでね (中に sda などの フォルダーを 作るよ)",
                               f"--filename={log_root_dir(settings)}{os.sep}"])
            if code == 0 and outp.strip():
                ok = _check_destination(Path(outp.strip()).expanduser())
                if ok is not None:
                    settings["log_root"] = str(ok)
        elif picked[0] == "logreset":
            settings["log_root"] = ""


def change_settings_menu():
    """メニューの「📁 保存先・お掃除の 設定」"""
    global SETTINGS_CONFIRMED
    SETTINGS_CONFIRMED = False
    confirm_settings(need_work=True, step=0)
    SETTINGS_CONFIRMED = False          # 解析の 時は もう一度 確かめるよ


def prepare_work_dir():
    """作業フォルダ (<保存先>/根こそぎ解析/作業) を 用意する"""
    work = tool_base_dir() / WORK_SUBDIR
    try:
        work.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        cute_error(f"作業フォルダを 作れませんでした: {work} ({exc})")
        return None
    return _check_destination(work)


def finish_work(paths, log_file):
    """🧹「ログ以外を 消す」が はい なら、作業ファイルを 消して ログに 書き足す"""
    settings = load_settings()
    work_root = (tool_base_dir(settings) / WORK_SUBDIR).resolve()
    if not settings["delete_work"]:
        for p in paths:
            cute_ok(f"作業ファイル (展開先): {p}")
        return
    removed = []
    for p in paths:
        try:
            rp = Path(p).resolve()
            if work_root not in rp.parents:          # 🛡️ 作業フォルダの 外は ぜったい 消さない
                cute_warn(f"作業フォルダの 外なので 消さないよ: {rp}")
                continue
            if rp.exists():
                shutil.rmtree(rp)
                removed.append(str(rp))
        except OSError as exc:
            cute_warn(f"消せなかった: {p} ({exc})")
    try:
        if work_root.is_dir() and not any(work_root.iterdir()):
            work_root.rmdir()
    except OSError:
        pass
    cute_ok(f"🧹 ログ以外 (作業ファイル {len(removed)} 個の フォルダ) を 消したよ")
    if log_file is None:
        return
    try:
        with log_file.open("a", encoding="utf-8") as w:
            w.write("\n🧹 「ログ以外を 消す」が はい だったので、ログを 書いた あとで 作業ファイルを 消しました\n")
            for r in removed:
                w.write(f"   消した: {r}\n")
        write_html_report(log_file)
    except OSError:
        pass


# ==============================================================================
# 🖱️ Nemo との 連携 (Ver.2.3)
#    ・Nemo で 右クリックした ファイルを 受け取って、種類で モードを 自動で 決めるよ
#        .iso → [1] / .deb → [4-A] / 圧縮ファイル → [3]
#    ・Nemo の スクリプトフォルダに 入れても、Nemo アクション (右クリックに 直接) でも 動くよ
#    ・メニューの「🖱️ Nemo の 右クリックに 入れる / 外す」で 登録できるよ
# ==============================================================================
NEMO_DIR = Path.home() / ".local" / "share" / "nemo"
NEMO_INSTALL_DIR = NEMO_DIR / "actions" / "cute-nekosogi"
NEMO_INSTALLED_SCRIPT = NEMO_INSTALL_DIR / "nekosogi.py"     # 🆕 [Ver.4.0] Python の まま
NEMO_OLD_SCRIPT = NEMO_INSTALL_DIR / "nekosogi.sh"           # Ver.3 までの 入り口 (入れ直す 時に 片付ける)
NEMO_SCRIPT_ENTRY = NEMO_DIR / "scripts" / "🎀 根こそぎ解析"
ARCHIVE_EXTS = ["zip", "7z", "rar", "tar", "gz", "tgz", "bz2", "tbz", "tbz2", "xz", "txz", "zst", "zstd", "tzst",
                "lz4", "lz", "lzma", "Z", "taz", "cab", "arj", "lzh", "lha", "cpio", "rpm", "apk", "jar", "war",
                "xpi", "epub", "wim", "xar", "pkg", "dmg", "img", "squashfs", "sfs", "snap", "vhd", "vhdx",
                "vmdk", "qcow2", "vdi", "msi", "chm", "001"]
NEMO_ACTIONS = {
    "cute-nekosogi-iso.nemo_action": ("🍓 ISO を 根こそぎ解析", "ISO を 超くわしく 解析して ログを 作るよ", "media-optical",
                                      "NotNone", "iso;"),
    "cute-nekosogi-deb.nemo_action": ("🎀 .deb を 根こそぎ解析", ".deb を くわしく 解析して ログを 作るよ", "package-x-generic",
                                      "NotNone", "deb;"),
    "cute-nekosogi-archive.nemo_action": ("🫧 圧縮ファイルを 根こそぎ解析", "圧縮の 中の 圧縮まで 開いて ログを 作るよ",
                                          "package-x-generic", "NotNone", ";".join(e for e in ARCHIVE_EXTS if e != "img") + ";"),
    "cute-nekosogi-img.nemo_action": ("🧱 img を ディスクとして 根こそぎ解析", "img を 読む だけで つないで ディスクと 同じく 調べるよ",
                                      "drive-harddisk", "NotNone", "img;raw;"),
    "cute-nekosogi-menu.nemo_action": ("🩵 根こそぎ解析ツール (ディスク / USB も)", "根こそぎ解析ツールの メニューを 開くよ",
                                       "drive-harddisk", "None", "any;"),
}


def selected_targets():
    """Nemo (や コマンド) から わたされた ファイルの 一覧"""
    raw = os.environ.get("NEMO_SCRIPT_SELECTED_FILE_PATHS", "")
    items = [x for x in raw.split("\n") if x.strip()] if raw.strip() else list(sys.argv[1:])
    out = []
    for x in items:
        p = Path(x).expanduser()
        if not p.is_absolute():
            p = Path.cwd() / p
        if p.exists() and p not in out:
            out.append(p)
    return out


def classify_target(path):
    """ファイルの 種類で モードを 決める: iso / deb / archive / None"""
    if not path.is_file():
        return None
    name = path.name.lower()
    try:
        with path.open("rb") as f:
            head = f.read(8)
            f.seek(32769)
            cd = f.read(5)
    except OSError:
        return None
    if name.endswith(".iso") or cd == b"CD001":
        return "iso"
    if name.endswith(".deb") and head == b"!<arch>\n":
        return "deb"
    if is_disk_img(path):         # 🧱 [Ver.3.7]
        return "img"
    if any(name.endswith("." + e.lower()) for e in ARCHIVE_EXTS):
        return "archive"
    return None


def run_targets(targets):
    """Nemo で 選んだ ファイルを 1つずつ 解析する"""
    global BATCH_MODE
    BATCH_MODE = len(targets) > 1
    results = []
    for n, path in enumerate(targets, 1):
        kind = classify_target(path)
        cute_section(f"{n}/{len(targets)}", f"{path.name}", {"iso": "ISO", "deb": ".deb", "archive": "圧縮ファイル", "img": "img (ディスクとして)"}.get(kind, "?"))
        if kind == "iso":
            rc = run_iso_mode(path)
        elif kind == "deb":
            rc = run_deb_select_mode(deb_path=path)
        elif kind == "archive":
            rc = run_archive_mode(path)
        elif kind == "img":
            rc = run_img_mode(path)
        else:
            cute_warn(f"この ファイルは 解析できる 種類では ないよ: {path.name}")
            rc = 1
        results.append((path.name, rc))
        close_busy_notice()
        if rc == 130:
            break
    if len(results) > 1:
        lines = "\n".join(f"{'✅' if rc == 0 else '❌'} {name}" for name, rc in results)
        show_message("info", "まとめ", f"{len(results)} 個 解析したよ\n\n{lines}")
    return 0 if all(rc == 0 for _, rc in results) else (130 if any(rc == 130 for _, rc in results) else 1)


def nemo_menu():
    """🖱️ Nemo の 右クリックに 入れる / 外す"""
    self_path = os.environ.get("NEKOSOGI_SELF", "")
    installed = NEMO_INSTALLED_SCRIPT.is_file()
    pick = ask_list("🖱️ Nemo の 右クリック", "どうする？ ♡\n(入れた あとで ツールを 新しく した 時は、もう一度「入れる」を 押すと 新しく なるよ)", [
        ("action", "🖱️ 右クリックに 直接 出す (ファイルの 種類に 合った 項目だけ 出るよ) ← おすすめ"),
        ("script", "📜 右クリックの「スクリプト」の 中に 入れる"),
        ("both", "🎀 両方に 入れる"),
        ("remove", "🧹 Nemo から 外す" + (" (今 入っているよ)" if installed else " (今は 入っていないよ)")),
    ])
    if not pick:
        return
    choice = pick[0]
    if choice == "remove":
        for name in NEMO_ACTIONS:
            (NEMO_DIR / "actions" / name).unlink(missing_ok=True)
        NEMO_SCRIPT_ENTRY.unlink(missing_ok=True)
        shutil.rmtree(NEMO_INSTALL_DIR, ignore_errors=True)
        cute_ok("Nemo から 外したよ")
        show_message("info", "外したよ", "Nemo の 右クリックから 外したよ 🧹")
        return
    if not self_path or not Path(self_path).is_file():
        show_message("error", "入れられません", "ツール本体の 場所が わからなかったよ。ツールを 直接 起動してから 押してね")
        return
    try:
        NEMO_INSTALL_DIR.mkdir(parents=True, exist_ok=True)
        if Path(self_path).resolve() != NEMO_INSTALLED_SCRIPT.resolve():
            shutil.copy2(self_path, NEMO_INSTALLED_SCRIPT)
        NEMO_INSTALLED_SCRIPT.chmod(0o755)
        NEMO_OLD_SCRIPT.unlink(missing_ok=True)
        for name in NEMO_ACTIONS:                 # いったん 外してから 入れ直す
            (NEMO_DIR / "actions" / name).unlink(missing_ok=True)
        NEMO_SCRIPT_ENTRY.unlink(missing_ok=True)
        if choice in ("action", "both"):
            for name, (label, comment, icon, selection, exts) in NEMO_ACTIONS.items():
                exec_line = f"{NEMO_INSTALLED_SCRIPT}" + (" %F" if selection != "None" else "")
                (NEMO_DIR / "actions" / name).write_text(
                    "[Nemo Action]\n"
                    "Active=true\n"
                    f"Name={label}\n"
                    f"Comment={comment} ({CREDIT})\n"
                    f"Exec={exec_line}\n"
                    f"Icon-Name={icon}\n"
                    f"Selection={selection}\n"
                    f"Extensions={exts}\n"
                    "Quote=double\n", encoding="utf-8")
        if choice in ("script", "both"):
            NEMO_SCRIPT_ENTRY.parent.mkdir(parents=True, exist_ok=True)
            NEMO_SCRIPT_ENTRY.write_text(
                "#!/usr/bin/env python3\n"
                f"# 🎀 根こそぎ解析 ({VERSION}) を Nemo の スクリプトから 呼ぶ 入り口\n"
                f"# {CREDIT}\n"
                "import os, sys\n"
                f"tool = {str(NEMO_INSTALLED_SCRIPT)!r}\n"
                "os.execv(sys.executable, [sys.executable, tool, *sys.argv[1:]])\n", encoding="utf-8")
            NEMO_SCRIPT_ENTRY.chmod(0o755)
    except OSError as exc:
        show_message("error", "入れられませんでした", f"{exc}")
        return
    where = {"action": "右クリックに 直接", "script": "右クリックの「スクリプト」の 中", "both": "右クリックに 直接 と「スクリプト」の 中"}[choice]
    cute_ok(f"Nemo に 入れたよ: {where}")
    show_message("info", "入れたよ",
                 f"Nemo の {where} に 入れたよ 🎀\n\n"
                 "・.iso / .deb / 圧縮ファイルを 右クリック → 解析\n"
                 "・何も 選ばずに 右クリック → ツールの メニュー (ディスク / USB も)\n\n"
                 "出てこない 時は Nemo を 開き直してね")



# ==============================================================================
# 🔬 Ver.2.0 の くわしい 解析パーツ (ISO と ディスクで 共通に 使うよ)
#    ・道具を 動かす 部品 / バイトを 読む 部品
#    ・MBR / GPT / VBR (先頭セクタ) を 自前で 読む 部品
#    ・ディスクの 健康カルテ (SMART / NVMe / USB の 速さ)
#    ・中に 入っている OS の 判定 / EFI ファイルの 署名
#    ・ファイルの 統計 (種類ごと・大きい順・新しい順 …)
#    ・HTML 版 レポート
# ==============================================================================

def text_width(text):
    """画面での 文字の 幅 (日本語・絵文字は 2 として 数える)"""
    import unicodedata
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 0 if unicodedata.combining(ch) else 1
               for ch in str(text))


def jpad(text, width):
    """日本語が まざっても 縦が そろうように 空白で うめる"""
    text = str(text)
    return text + " " * max(width - text_width(text), 0)


def jrjust(text, width):
    """日本語が まざっても 右に そろえる"""
    text = str(text)
    return " " * max(width - text_width(text), 0) + text


def strip_dot_slash(name):
    """先頭の「./」や「/」だけ 外す
    🐛 [修正] 前は lstrip("./") で、.disk の 「.」 まで 消えていた"""
    while name.startswith("./"):
        name = name[2:]
    return name.lstrip("/")


def section_rule(w, title, char="="):
    """ログの 大きな 見出し (HTML 版は この 形を 見て 目次を 作るよ)"""
    w.write(char * 100 + "\n")
    w.write(f" {title}\n")
    w.write(char * 100 + "\n")


def fmt_time(epoch):
    """数字の 時刻 → 2024-01-02 03:04:05"""
    try:
        return datetime.fromtimestamp(epoch).strftime("%Y-%m-%d %H:%M:%S")
    except (OverflowError, OSError, ValueError, TypeError):
        return "-"


def human_bar(used, total, width=28):
    """使用量を ▓▓▓░░ 65.0% の 形で 見せる"""
    try:
        ratio = (used / total) if total else 0.0
    except (TypeError, ZeroDivisionError):
        ratio = 0.0
    ratio = max(0.0, min(1.0, ratio))
    filled = int(round(ratio * width))
    return "▓" * filled + "░" * (width - filled) + f" {ratio * 100:5.1f}%"


def run_tool(args, sudo=False, timeout=600, binary=False, merge=True, input_bytes=None):
    """道具を 1つ 動かす。戻り値は (終了コード, 出力)。
    道具が 入っていなければ (None, 「入っていないので スキップ」)。
    sudo=True の 時は「sudo -n」(パスワードを 聞かない) で 動かすよ (認証は 先に ask_sudo で 済ませる)"""
    tool = args[0]
    if shutil.which(tool, path=SEARCH_PATH_TOOLS) is None:
        return None, (b"" if binary else f"({tool} が 入っていないので スキップしたよ)")
    cmd = (["sudo", "-n"] + args) if (sudo and ROOT_PREFIX) else list(args)
    try:
        r = subprocess.run(cmd, input=input_bytes, stdout=subprocess.PIPE,
                           stderr=(subprocess.DEVNULL if binary else (subprocess.STDOUT if merge else subprocess.PIPE)),
                           timeout=timeout, env={**os.environ, "LC_ALL": "C"})
    except subprocess.TimeoutExpired:
        return -1, (b"" if binary else "(時間切れで 止めました)")
    except OSError as exc:
        return -1, (b"" if binary else f"(動かせませんでした: {exc})")
    if binary:
        return r.returncode, r.stdout or b""
    return r.returncode, (r.stdout or b"").decode("utf-8", "replace")


def tool_section(title, args, sudo=False, timeout=600, limit=None, note=""):
    """道具の 出力を「🌸 [見出し] / $ コマンド → 終了コード / 出力」の 形に する"""
    code, out = run_tool(args, sudo=sudo, timeout=timeout)
    shown = ("sudo " if sudo else "") + " ".join(str(a) for a in args)
    head = f"🌸 [{title}]\n"
    if note:
        head += f"   💡 {note}\n"
    if code is not None:
        head += f"$ {shown}   → 終了コード {code}\n"
    body = _limit_lines(out, limit) if limit else (out.strip() or "(出力なし)")
    return head + body + "\n\n"


def text_section(title, body, note=""):
    head = f"🌸 [{title}]\n"
    if note:
        head += f"   💡 {note}\n"
    return head + (body.rstrip() or "(なし)") + "\n\n"


def read_bytes(path, offset, length, as_root=False):
    """ファイル / デバイスの offset から length バイト 読む (読めなければ b'')"""
    if length <= 0:
        return b""
    if not as_root:
        try:
            with open(path, "rb") as f:
                f.seek(offset)
                return f.read(length)
        except OSError:
            return b""
    code, data = run_tool(["dd", f"if={path}", "bs=65536", f"skip={offset}", f"count={length}",
                           "iflag=skip_bytes,count_bytes", "status=none"], sudo=True, binary=True, timeout=120)
    return data if code == 0 else b""


def file_magic(data):
    """バイト列が 何者か (file コマンドに 聞く)"""
    code, out = run_tool(["file", "-b", "-"], input_bytes=data, timeout=60)
    return out.strip() if code == 0 else "?"


# ------------------------------------------------------------------------------
# 🧩 MBR / GPT / VBR (先頭セクタ) の 解析
# ------------------------------------------------------------------------------
MBR_TYPES = {
    0x00: "空き", 0x01: "FAT12", 0x04: "FAT16 (32MB 未満)", 0x05: "拡張パーティション",
    0x06: "FAT16", 0x07: "NTFS / exFAT", 0x0b: "FAT32 (CHS)", 0x0c: "FAT32 (LBA)",
    0x0e: "FAT16 (LBA)", 0x0f: "拡張パーティション (LBA)", 0x11: "隠し FAT12", 0x12: "診断 / リカバリ",
    0x14: "隠し FAT16", 0x16: "隠し FAT16", 0x17: "隠し NTFS / exFAT", 0x1b: "隠し FAT32",
    0x1c: "隠し FAT32 (LBA)", 0x1e: "隠し FAT16 (LBA)", 0x27: "Windows 回復 (WinRE)",
    0x42: "Windows 動的ディスク", 0x82: "Linux スワップ", 0x83: "Linux", 0x85: "Linux 拡張",
    0x8e: "Linux LVM", 0xa5: "FreeBSD", 0xa6: "OpenBSD", 0xa8: "macOS UFS", 0xa9: "NetBSD",
    0xab: "macOS 起動", 0xaf: "macOS HFS+", 0xbe: "Solaris 起動", 0xda: "ファイルシステム以外のデータ",
    0xee: "GPT 保護 (protective MBR)", 0xef: "EFI システム (ESP)", 0xfb: "VMware VMFS", 0xfd: "Linux RAID",
}

GPT_TYPES = {
    "C12A7328-F81F-11D2-BA4B-00A0C93EC93B": "EFI システム (ESP)",
    "21686148-6449-6E6F-744E-656564454649": "BIOS ブート (GRUB 用)",
    "E3C9E316-0B5C-4DB8-817D-F92DF00215AE": "Microsoft 予約 (MSR)",
    "EBD0A0A2-B9E5-4433-87C0-68B6B72699C7": "Microsoft 基本データ (NTFS / FAT / exFAT)",
    "DE94BBA4-06D1-4D40-A16A-BFD50179D6AC": "Windows 回復環境 (WinRE)",
    "5808C8AA-7E8F-42E0-85D2-E1E90434CFB3": "Windows LDM メタデータ",
    "AF9B60A0-1431-4F62-BC68-3311714A69AD": "Windows LDM データ",
    "E75CAF8F-F680-4CEE-AFA3-B001E56EFC2D": "Windows 記憶域スペース",
    "0FC63DAF-8483-4772-8E79-3D69D8477DE4": "Linux ファイルシステム",
    "4F68BCE3-E8CD-4DB1-96E7-FBCAF984B709": "Linux ルート (x86-64)",
    "44479540-F297-41B2-9AF7-D131D5F0458A": "Linux ルート (x86)",
    "B921B045-1DF0-41C3-AF44-4C6F280D3FAE": "Linux ルート (ARM64)",
    "933AC7E1-2EB4-4F13-B844-0E14E2AEF915": "Linux /home",
    "3B8F8425-20E0-4F3B-907F-1A25A76F98E8": "Linux /srv",
    "BC13C2FF-59E6-4262-A352-B275FD6F7172": "Linux 起動 (/boot, XBOOTLDR)",
    "0657FD6D-A4AB-43C4-84E5-0933C84B4F4F": "Linux スワップ",
    "E6D6D379-F507-44C2-A23C-238F2A3DF928": "Linux LVM",
    "A19D880F-05FC-4D3B-A006-743F0F84911E": "Linux RAID",
    "CA7D7CCB-63ED-4C53-861C-1742536059CC": "Linux LUKS (暗号化)",
    "7FFEC5C9-2D00-49B7-8941-3EA10A5586B7": "Linux dm-crypt",
    "8DA63339-0007-60C0-C436-083AC8230908": "Linux 予約",
    "48465300-0000-11AA-AA11-00306543ECAC": "macOS HFS+",
    "7C3457EF-0000-11AA-AA11-00306543ECAC": "macOS APFS",
    "426F6F74-0000-11AA-AA11-00306543ECAC": "macOS 起動 (Recovery)",
    "516E7CB4-6ECF-11D6-8FF8-00022D09712B": "FreeBSD データ",
    "83BD6B9D-7F41-11DC-BE0B-001560B84F0F": "FreeBSD 起動",
    "6A898CC3-1DD2-11B2-99A6-080020736631": "Solaris / ZFS",
    "FE3A2A5D-4F32-41A7-B725-ACCC3285A309": "ChromeOS カーネル",
    "3CB8E202-3B7E-47DD-8A3C-7FF2A13CFCEC": "ChromeOS ルート",
    "AA31E02A-400F-11DB-9590-000C2911D1B8": "VMware VMFS",
    "00000000-0000-0000-0000-000000000000": "未使用",
}

GPT_ATTR_BITS = {0: "必須 (システム)", 1: "EFI から 無視", 2: "古い BIOS で 起動可",
                 60: "読み取り専用", 62: "隠し", 63: "自動マウントしない"}


def identify_boot_code(code):
    """ブートコード (MBR の 先頭 440 バイト / VBR) の 正体を 文字の 手がかりで 当てる"""
    if not code.strip(b"\x00"):
        return "なし (ぜんぶ 0) … UEFI 専用 か、データ用"
    low = code.lower()
    checks = [
        (b"this is not a bootable disk", "起動しない (mkfs で 作った ときの 案内メッセージ だけ)"),
        (b"ventoy", "Ventoy"),
        (b"rufus", "Rufus の MBR"),
        (b"isolinux", "ISOLINUX / isohybrid (syslinux 系)"),
        (b"syslinux", "SYSLINUX"),
        (b"grub", "GRUB (Linux の ブートローダー)"),
        (b"lilo", "LILO"),
        (b"freedos", "FreeDOS"),
        (b"bootmgr", "Windows BOOTMGR を 呼ぶ (Vista 以降)"),
        (b"ntldr", "Windows NTLDR を 呼ぶ (XP 以前)"),
        (b"invalid partition table", "Windows 標準 MBR (Vista / 7 / 8 / 10 / 11)"),
        (b"missing operating system", "DOS / Windows 系の 標準 MBR"),
        (b"no operating system", "起動 OS なしの 案内 だけ"),
    ]
    for key, name in checks:
        if key in low:
            return name
    return "不明な ブートコード (何かは 入っている)"


def check_align(start_lba, ss):
    off = start_lba * ss
    if off % (1024 * 1024) == 0:
        return "✅ 1MiB 境界"
    if off % 4096 == 0:
        return "✅ 4KiB 境界"
    return "⚠ ずれている (SSD / 4K ディスクだと 遅く なることが あるよ)"


def parse_mbr_entries(sec, base=0):
    parts = []
    for i in range(4):
        e = sec[446 + 16 * i: 446 + 16 * (i + 1)]
        if len(e) < 16:
            break
        status, ptype = e[0], e[4]
        start, count = struct.unpack("<II", e[8:16])
        if ptype == 0 and count == 0:
            continue
        parts.append({"no": i + 1, "boot": status == 0x80, "status": status, "type": ptype,
                      "start": base + start, "rel_start": start, "count": count})
    return parts


def parse_gpt(read, ss, total_bytes):
    """GPT を 読む。read(offset, length) → bytes"""
    hdr = read(ss, 512)
    if hdr[:8] != b"EFI PART":
        return None
    rev = struct.unpack("<I", hdr[8:12])[0]
    hsize = struct.unpack("<I", hdr[12:16])[0]
    crc = struct.unpack("<I", hdr[16:20])[0]
    cur, backup, first, last = struct.unpack("<QQQQ", hdr[24:56])
    dguid = str(uuid.UUID(bytes_le=bytes(hdr[56:72]))).upper()
    elba, n, esize = struct.unpack("<QII", hdr[72:88])
    ent_crc = struct.unpack("<I", hdr[88:92])[0]
    h2 = bytearray(hdr[:max(min(hsize, 512), 92)])
    h2[16:20] = b"\x00\x00\x00\x00"
    crc_ok = (zlib.crc32(bytes(h2)) & 0xFFFFFFFF) == crc
    n_read = min(n, 1024)
    esize = esize if 128 <= esize <= 4096 else 128
    table = read(elba * ss, n_read * esize)
    ent_crc_ok = ((zlib.crc32(table) & 0xFFFFFFFF) == ent_crc) if (n_read == n and len(table) == n * esize) else None
    entries = []
    for i in range(n_read):
        e = table[i * esize:(i + 1) * esize]
        if len(e) < 128 or not e[:16].strip(b"\x00"):
            continue
        tguid = str(uuid.UUID(bytes_le=bytes(e[0:16]))).upper()
        pguid = str(uuid.UUID(bytes_le=bytes(e[16:32]))).upper()
        s, en, attr = struct.unpack("<QQQ", e[32:56])
        name = e[56:128].decode("utf-16-le", "replace").split("\x00")[0]
        flags = [label for bit, label in GPT_ATTR_BITS.items() if attr & (1 << bit)]
        entries.append({"no": i + 1, "type_guid": tguid, "type": GPT_TYPES.get(tguid, "不明な 種類"),
                        "guid": pguid, "start": s, "end": en, "count": en - s + 1, "attr": attr,
                        "flags": flags, "name": name})
    # 予備 (バックアップ) GPT
    bk = read(backup * ss, 512) if backup * ss < total_bytes else b""
    return {"rev": f"{rev >> 16}.{rev & 0xFFFF}", "hsize": hsize, "crc_ok": crc_ok, "cur": cur,
            "backup": backup, "backup_ok": bk[:8] == b"EFI PART", "first": first, "last": last,
            "disk_guid": dguid, "entries_lba": elba, "n": n, "esize": esize,
            "ent_crc_ok": ent_crc_ok, "entries": entries}


def analyze_vbr(sec):
    """パーティションの 先頭セクタ (VBR) の 正体"""
    if len(sec) < 512:
        return "(読めませんでした)"
    oem = sec[3:11].replace(b"\0", b" ").decode("ascii", "replace").strip() or "-"   # 🐛 [Ver.3.1] 0 の 文字で ログが「バイナリ」扱いに ならないように
    sig = "✓" if sec[510:512] == b"\x55\xaa" else "なし"
    return f"OEM名「{oem}」 / 55AA 署名: {sig} / ブートコード: {identify_boot_code(sec[:510])}"


def layout_report(read, total_bytes, ss, what="ディスク"):
    """MBR と GPT を 自前で 読んで、くわしい 説明を 作る。
    戻り値: (文章, まとめの行リスト, パーティションのリスト)"""
    out = []
    card = []
    parts_all = []
    sec0 = read(0, 512)
    if len(sec0) < 512:
        return "(先頭セクタを 読めませんでした)\n", ["❓ 先頭セクタを 読めませんでした"], []
    total_sectors = total_bytes // ss if ss else 0

    out.append(f"🌸 [基本]\n  {what}の 大きさ : {total_bytes:,} Bytes ({get_human_size(total_bytes)})\n"
               f"  セクタの 大きさ  : {ss} Bytes   セクタ数: {total_sectors:,}\n\n")

    # --- MBR ---
    sig_ok = sec0[510:512] == b"\x55\xaa"
    boot_code = identify_boot_code(sec0[:440])
    disk_sig = sec0[440:444][::-1].hex().upper()
    mbr_parts = parse_mbr_entries(sec0) if sig_ok else []
    out.append("🌸 [先頭セクタ (LBA 0 / MBR)]\n")
    out.append(f"  55AA 署名     : {'✅ あり' if sig_ok else '❌ なし (MBR として 読めない)'}\n")
    out.append(f"  ブートコード  : {boot_code}\n")
    out.append(f"  ディスク署名  : 0x{disk_sig}\n")
    if mbr_parts:
        out.append(f"  {jpad('番号', 5)} {jpad('起動', 4)} {jpad('種類', 36)} {jrjust('開始LBA', 14)} "
                   f"{jrjust('セクタ数', 14)} {jrjust('大きさ', 11)}  境界\n")
        for p in mbr_parts:
            tname = f"0x{p['type']:02X} {MBR_TYPES.get(p['type'], '不明')}"
            align = "-" if p["type"] == 0xEE else check_align(p["start"], ss)
            out.append(f"  {p['no']:<5} {'★' if p['boot'] else ' ':<4} {jpad(tname, 36)} {p['start']:>14,} "
                       f"{p['count']:>14,} {get_human_size(p['count'] * ss):>11}  {align}\n")
    elif sig_ok:
        out.append("  (MBR の パーティションは 空っぽ)\n")
    out.append("\n")

    # 拡張パーティション (論理パーティションの くさり) を たどる
    logical = []
    for p in mbr_parts:
        if p["type"] in (0x05, 0x0F, 0x85):
            ext_base = p["start"]
            cur = ext_base
            for guard in range(128):
                ebr = read(cur * ss, 512)
                if len(ebr) < 512 or ebr[510:512] != b"\x55\xaa":
                    break
                ents = parse_mbr_entries(ebr)
                if not ents:
                    break
                first = ents[0]
                if first["type"] not in (0x05, 0x0F, 0x85) and first["count"]:
                    logical.append({"no": 5 + len(logical), "type": first["type"], "start": cur + first["rel_start"],
                                    "count": first["count"], "boot": first["boot"]})
                nxt = [e for e in ents[1:] if e["type"] in (0x05, 0x0F, 0x85)]
                if not nxt:
                    break
                cur = ext_base + nxt[0]["rel_start"]
    if logical:
        out.append("🌸 [論理パーティション (拡張の 中)]\n")
        for p in logical:
            tname = f"0x{p['type']:02X} {MBR_TYPES.get(p['type'], '不明')}"
            out.append(f"  {p['no']:<5} {jpad(tname, 36)} {p['start']:>14,} {p['count']:>14,} "
                       f"{get_human_size(p['count'] * ss):>11}  {check_align(p['start'], ss)}\n")
        out.append("\n")

    # --- GPT ---
    gpt = parse_gpt(read, ss, total_bytes)
    if gpt is None and ss != 4096:
        g4 = parse_gpt(read, 4096, total_bytes)     # 4K セクタで 作られた GPT かも
        if g4:
            gpt, ss = g4, 4096
            out.append("💡 GPT は 4096 バイトの セクタで 作られていたよ\n\n")
    if gpt:
        out.append("🌸 [GPT ヘッダ (LBA 1)]\n")
        out.append(f"  版                 : {gpt['rev']}\n")
        out.append(f"  ヘッダの CRC        : {'✅ 正しい' if gpt['crc_ok'] else '❌ 合わない (こわれている かも)'}\n")
        ec = gpt["ent_crc_ok"]
        out.append(f"  一覧の CRC          : {'✅ 正しい' if ec else ('❓ 確かめられない' if ec is None else '❌ 合わない')}\n")
        out.append(f"  ディスク GUID       : {gpt['disk_guid']}\n")
        out.append(f"  使える 範囲 (LBA)   : {gpt['first']:,} 〜 {gpt['last']:,}\n")
        out.append(f"  予備 GPT の 場所    : LBA {gpt['backup']:,}  → "
                   f"{'✅ あった' if gpt['backup_ok'] else '⚠ 見つからない (ディスクの 最後が こわれた / 大きさが 変わった かも)'}\n")
        if total_sectors and gpt["backup"] != total_sectors - 1:
            if what == "ISO" and gpt["backup_ok"] and gpt["backup"] < total_sectors - 1:
                # 💿 [Ver.3.9] ISO は 後ろに すき間 (うめ草) が あるのが ふつう (純正の ISO でも 同じ)・起動には 関係ない
                out.append(f"  💡 予備 GPT の 後ろに すき間 {(total_sectors - 1 - gpt['backup']) * ss // 1024:,} KB "
                           "(ISO では ふつう・起動には 関係 ないよ)\n")
            else:
                out.append(f"  ⚠ 予備 GPT が ディスクの 最後 (LBA {total_sectors - 1:,}) に ないよ "
                           "(イメージを 大きい ディスクに 書いた 時に よく あるよ)\n")
        out.append(f"  パーティション枠     : {gpt['n']} 個 × {gpt['esize']} Bytes (一覧は LBA {gpt['entries_lba']})\n\n")
        out.append("🌸 [GPT パーティション]\n")
        for p in gpt["entries"]:
            out.append(f"  ┌ {p['no']:>3} 「{p['name'] or '名前なし'}」  {p['type']}\n")
            out.append(f"  │   範囲: LBA {p['start']:,} 〜 {p['end']:,}  ({p['count']:,} セクタ / "
                       f"{get_human_size(p['count'] * ss)})   {check_align(p['start'], ss)}\n")
            out.append(f"  │   種類 GUID : {p['type_guid']}\n")
            out.append(f"  │   固有 GUID : {p['guid']} (PARTUUID)\n")
            out.append(f"  └   属性      : 0x{p['attr']:016X} {('(' + ', '.join(p['flags']) + ')') if p['flags'] else ''}\n")
        out.append("\n")
        non_prot = [p for p in mbr_parts if p["type"] != 0xEE]
        if non_prot:
            out.append("⚠ ハイブリッド MBR: GPT なのに MBR にも ふつうの パーティションが あるよ "
                       "(ISO を USB に 書いた 時 など に 多いよ)\n\n")
        parts_all = [{"no": p["no"], "start": p["start"], "count": p["count"], "desc": p["type"]} for p in gpt["entries"]]
        lo, hi = gpt["first"], gpt["last"]
        scheme = "GPT" + (" + ハイブリッドMBR" if non_prot else "")
    else:
        parts_all = [{"no": p["no"], "start": p["start"], "count": p["count"],
                      "desc": MBR_TYPES.get(p["type"], "?")} for p in mbr_parts if p["type"] not in (0x05, 0x0F, 0x85)]
        parts_all += [{"no": p["no"], "start": p["start"], "count": p["count"],
                       "desc": MBR_TYPES.get(p["type"], "?")} for p in logical]
        lo, hi = 1, max(total_sectors - 1, 1)
        scheme = "MBR (DOS)" if mbr_parts else "なし (パーティション表が 見つからない)"

    # --- すき間 (どこにも 使われていない 場所) ---
    gaps = []
    pos = lo
    for p in sorted(parts_all, key=lambda x: x["start"]):
        if p["start"] > pos:
            gaps.append((pos, p["start"] - 1))
        pos = max(pos, p["start"] + p["count"])
    if hi >= pos:
        gaps.append((pos, hi))
    out.append("🌸 [すき間 (どの パーティションにも 入っていない 場所)]\n")
    shown = 0
    for a, b in gaps:
        size = (b - a + 1) * ss
        if size < 64 * 1024:
            continue
        shown += 1
        if shown > 24:
            out.append("  … (すき間が 多いので ここまで)\n")
            break
        sample = read(a * ss, min(size, 1024 * 1024))
        if not sample:
            what_in = "読めなかった"
        elif not sample.strip(b"\x00"):
            what_in = "ぜんぶ 0 (空っぽ)"
        else:
            nz = len(sample) - sample.count(b"\x00")
            what_in = f"データあり ({nz:,} バイトが 0 以外) → {file_magic(sample)[:90]}"
        out.append(f"  LBA {a:>14,} 〜 {b:>14,}  {get_human_size(size):>10}  先頭 1MiB の 中身: {what_in}\n")
    if not shown:
        out.append("  (64KiB 以上の すき間は ないよ)\n")
    out.append("  💡 MBR の すぐ 後ろの すき間に「GRUB2 core image」が あれば、BIOS 起動用の GRUB が 埋め込まれているよ\n\n")

    card.append(f"🧩 パーティション方式: {scheme} / パーティション {len(parts_all)} 個")
    card.append(f"🥾 MBR の ブートコード: {boot_code}")
    if gpt and (not gpt["crc_ok"] or not gpt["backup_ok"]):
        card.append("⚠ GPT に 気になる 所が あるよ (3. を 見てね)")
    bad_align = [p for p in parts_all if p["start"] * ss % 4096]
    if bad_align:
        card.append(f"⚠ 境界が ずれている パーティション: {len(bad_align)} 個")
    # 🗺️ [Ver.3.0] 図解と 合格の 評価の ために 覚えて おく
    LAST_LAYOUT.clear()
    LAST_LAYOUT.update({"scheme": scheme, "boot_code": boot_code, "ss": ss, "parts": parts_all, "gpt": gpt,
                        "ext": [] if gpt else [(p["start"], p["count"]) for p in mbr_parts if p["type"] in (0x05, 0x0F, 0x85)],
                        "bad_align": len(bad_align)})
    return "".join(out), card, parts_all


# ------------------------------------------------------------------------------
# 💗 ディスクの 健康カルテ
# ------------------------------------------------------------------------------
USB_SPEEDS = {"1.5": "USB 1.0 (Low 1.5Mbps)", "12": "USB 1.1 (Full 12Mbps)", "480": "USB 2.0 (High 480Mbps)",
              "5000": "USB 3.2 Gen1 (5Gbps)", "10000": "USB 3.2 Gen2 (10Gbps)",
              "20000": "USB 3.2 Gen2x2 (20Gbps)", "40000": "USB4 (40Gbps)"}


def _sys_read(path):
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


def usb_info(name):
    """/sys から USB の つながり方を 読む (root は いらないよ)。戻り値: (文章, まとめ行)"""
    try:
        real = Path(os.path.realpath(f"/sys/block/{name}/device"))
    except OSError:
        return "", []
    dev = None
    p = real
    while str(p).startswith("/sys/devices") and p != p.parent:
        if (p / "idVendor").is_file() and (p / "speed").is_file():
            dev = p
            break
        p = p.parent
    if dev is None:
        return "", []
    root_hub = dev
    while root_hub.parent != root_hub and (root_hub.parent / "idVendor").is_file():
        root_hub = root_hub.parent
    speed = _sys_read(dev / "speed")
    ver = _sys_read(dev / "version")
    bus_speed = _sys_read(root_hub / "speed")
    rows = [
        ("メーカー", _sys_read(dev / "manufacturer") or "-"),
        ("製品名", _sys_read(dev / "product") or "-"),
        ("シリアル", _sys_read(dev / "serial") or "-"),
        ("ID (vendor:product)", f"{_sys_read(dev / 'idVendor')}:{_sys_read(dev / 'idProduct')}"),
        ("USB の 規格 (機器)", ver or "-"),
        ("今の つながり速度", USB_SPEEDS.get(speed, f"{speed} Mbps")),
        ("差し込み口(バス)の 最大", USB_SPEEDS.get(bus_speed, f"{bus_speed} Mbps")),
        ("バス / 機器番号", f"{_sys_read(dev / 'busnum')} / {_sys_read(dev / 'devnum')}"),
        ("最大電力", _sys_read(dev / "bMaxPower") or "-"),
        ("sys の 場所", str(dev)),
    ]
    text = "🌸 [USB の つながり方 (/sys から)]\n" + "".join(f"  {jpad(k, 24)}: {v}\n" for k, v in rows)
    card = [f"🔌 USB: {USB_SPEEDS.get(speed, speed + ' Mbps')} で つながっているよ"]
    try:
        if ver and float(ver.split()[0]) >= 3.0 and speed in ("480", "12", "1.5"):
            msg = "⚠ USB3 対応なのに USB2 以下の 速さで 動いているよ (差し込み口 / ケーブル / ハブを 確かめてね)"
            text += f"  {msg}\n"
            card.append(msg)
    except ValueError:
        pass
    return text + "\n", card


def _smart_json(path):
    """smartctl の JSON (いくつかの つなぎ方を 試すよ)"""
    for extra in ([], ["-d", "sat"], ["-d", "scsi"]):
        code, out = run_tool(["smartctl", "-j", "-x", *extra, path], sudo=True, timeout=180, merge=False)
        if code is None:
            return None, None              # smartctl が 入っていない
        try:
            j = json.loads(out)
        except ValueError:
            continue
        if j.get("smart_status") is not None or j.get("nvme_smart_health_information_log") \
                or j.get("ata_smart_attributes"):
            return j, extra
    return None, []


def disk_health(disk):
    """💗 健康カルテ。戻り値: (まとめ行リスト, くわしい 文章)"""
    path, name = disk["path"], disk["name"]
    card, detail = [], []
    sysb = Path("/sys/block") / name
    rot = _sys_read(sysb / "queue" / "rotational")
    kind = "NVMe SSD" if name.startswith("nvme") else ("HDD (回る ディスク)" if rot == "1" else "SSD / フラッシュ (回らない)")
    if disk.get("group") == "optical":
        kind = "光学ドライブ"
    rows = [
        ("種類", kind),
        ("論理 / 物理 セクタ", f"{_sys_read(sysb / 'queue/logical_block_size')} / {_sys_read(sysb / 'queue/physical_block_size')} Bytes"),
        ("読み取り専用 (ro)", "はい" if _sys_read(sysb / "ro") == "1" else "いいえ"),
        ("取り外し可能", "はい" if _sys_read(sysb / "removable") == "1" else "いいえ"),
        ("TRIM (discard) 対応", "はい" if _sys_read(sysb / "queue/discard_max_bytes") not in ("", "0") else "いいえ"),
        ("I/O スケジューラ", _sys_read(sysb / "queue/scheduler") or "-"),
        ("先読み", (_sys_read(sysb / "queue/read_ahead_kb") or "-") + " KB"),
        ("sys の 場所", os.path.realpath(str(sysb))),
    ]
    detail.append("🌸 [ディスクの 基本 (/sys から)]\n" + "".join(f"  {jpad(k, 22)}: {v}\n" for k, v in rows) + "\n")
    card.append(f"💽 種類: {kind}")

    utext, ucard = usb_info(name)
    if utext:
        detail.append(utext)
        card += ucard

    j, extra = _smart_json(path)
    if extra is None:
        extra = []
        verdict = "❓ smartctl が 入っていないので 取れなかったよ (smartmontools を 入れてね)"
    else:
        verdict = "❓ 健康状態は 取れなかったよ (USB の 変換チップが SMART を 通さない ことが 多いよ)"
    if j:
        warn, bad = [], []
        passed = (j.get("smart_status") or {}).get("passed")
        hours = (j.get("power_on_time") or {}).get("hours")
        temp = (j.get("temperature") or {}).get("current")
        cycles = j.get("power_cycle_count")
        rows = [("モデル", j.get("model_name") or j.get("model_family") or "-"),
                ("ファームウェア", j.get("firmware_version") or "-"),
                ("シリアル", j.get("serial_number") or "-"),
                ("SMART 総合判定", {True: "✅ PASSED (合格)", False: "❌ FAILED (不合格)"}.get(passed, "❓ 不明")),
                ("通電時間", f"{hours:,} 時間 (約 {hours / 24 / 365:.1f} 年)" if isinstance(hours, int) else "-"),
                ("電源を 入れた 回数", f"{cycles:,} 回" if isinstance(cycles, int) else "-"),
                ("温度", f"{temp} ℃" if temp is not None else "-")]
        if j.get("rotation_rate"):
            rows.append(("回転数", f"{j['rotation_rate']} rpm"))
        if extra:
            rows.append(("つなぎ方", " ".join(extra)))
        if passed is False:
            bad.append("SMART が 不合格")
        if isinstance(temp, int) and temp >= 60:
            warn.append(f"温度が 高め ({temp}℃)")

        attrs = {a.get("id"): a for a in (j.get("ata_smart_attributes") or {}).get("table", [])}

        def raw(i):
            return ((attrs.get(i) or {}).get("raw") or {}).get("value")
        for i, label, level in ((5, "代替処理済みセクタ", "warn"), (197, "代替待ちセクタ", "bad"),
                                (198, "回復できない セクタ", "bad"), (187, "訂正できない エラー", "warn"),
                                (199, "ケーブルの 通信エラー (CRC)", "info")):
            v = raw(i)
            if v is not None:
                rows.append((label, f"{v:,}"))
                if v and level == "bad":
                    bad.append(f"{label} {v}")
                elif v and level == "warn":
                    warn.append(f"{label} {v}")
        lbas = raw(241)
        if lbas:
            rows.append(("総書き込み量 (目安)", f"{get_human_size(lbas * 512)} (LBA × 512 で 計算・メーカーで 単位が ちがう ことも)"))
        for i, label in ((177, "寿命 (ウェアレベリング)"), (231, "SSD の のこり寿命"), (233, "メディア 消耗度"), (202, "寿命 消費")):
            if i in attrs:
                rows.append((label, f"{attrs[i].get('value')} / 100 (正規化値・100 が 新品)"))
        nv = j.get("nvme_smart_health_information_log")
        if nv:
            used = nv.get("percentage_used")
            rows += [("NVMe 寿命 消費", f"{used}%" if used is not None else "-"),
                     ("NVMe 予備領域", f"{nv.get('available_spare')}% (しきい値 {nv.get('available_spare_threshold')}%)"),
                     ("NVMe 書き込み量", get_human_size((nv.get("data_units_written") or 0) * 512000)),
                     ("NVMe 読み込み量", get_human_size((nv.get("data_units_read") or 0) * 512000)),
                     ("メディア エラー", f"{nv.get('media_errors', 0):,}"),
                     ("急な 電源断", f"{nv.get('unsafe_shutdowns', 0):,} 回"),
                     ("重大 警告", f"0x{nv.get('critical_warning', 0):02X}")]
            if nv.get("critical_warning"):
                bad.append("NVMe の 重大 警告")
            if (nv.get("media_errors") or 0) > 0:
                warn.append(f"メディア エラー {nv['media_errors']}")
            if isinstance(used, int) and used >= 90:
                warn.append(f"寿命を {used}% 使っている")
        tests = ((j.get("ata_smart_self_test_log") or {}).get("standard") or {}).get("table") or []
        if tests:
            t0 = tests[0]
            rows.append(("前回の 自己テスト", f"{(t0.get('type') or {}).get('string', '?')} → "
                                          f"{(t0.get('status') or {}).get('string', '?')} ({t0.get('lifetime_hours', '?')} 時間目)"))
        detail.append("🌸 [健康カルテ (smartctl の JSON から まとめた)]\n"
                      + "".join(f"  {jpad(k, 22)}: {v}\n" for k, v in rows) + "\n")
        if bad:
            verdict = "❌ 危険: " + " / ".join(bad) + " → 大事な データは 今すぐ バックアップしてね"
        elif warn:
            verdict = "⚠ 注意: " + " / ".join(warn)
        elif passed:
            verdict = "✅ 良好 (気になる 数字は なかったよ)"
        if isinstance(hours, int):
            card.append(f"⏱️ 通電 {hours:,} 時間 / 🌡️ {temp if temp is not None else '-'}℃")
    card.insert(0, f"💗 健康: {verdict}")

    detail.append(tool_section("smartctl -x (いちばん くわしい 版)", ["smartctl", "-x", *extra, path], sudo=True, timeout=180))
    if name.startswith("nvme"):
        detail.append(tool_section("nvme id-ctrl (コントローラ情報)", ["nvme", "id-ctrl", path], sudo=True))
        detail.append(tool_section("nvme smart-log", ["nvme", "smart-log", path], sudo=True))
        detail.append(tool_section("nvme error-log", ["nvme", "error-log", path], sudo=True, limit=200))
    elif disk.get("group") != "optical":
        detail.append(tool_section("hdparm -I (ATA の 情報・対応機能)", ["hdparm", "-I", path], sudo=True))
    if utext:
        code, out = run_tool(["lsusb", "-t"])
        detail.append(text_section("lsusb -t (USB の 木)", out))
    return card, "".join(detail)


# ------------------------------------------------------------------------------
# 🐧🪟 中に 入っている OS / ブートローダーの 判定
#    (1回の 呼び出しで ぜんぶ 調べる 小さな プログラム。ディスクは root で、ISO は ふつうに 動かす)
# ------------------------------------------------------------------------------
PROBE_CODE = r'''
import os, sys, json, glob, struct
root = sys.argv[1]
req = json.loads(sys.argv[2])
out = {"exists": {}, "read": {}, "glob": {}, "pever": {}, "efi": {}}
J = lambda p: os.path.join(root, p)
for p in req.get("exists", []):
    out["exists"][p] = os.path.lexists(J(p))
for p in req.get("read", []):
    try:
        with open(J(p), "rb") as f:
            out["read"][p] = f.read(65536).decode("utf-8", "replace")
    except OSError:
        pass
for g in req.get("glob", []):
    try:
        out["glob"][g] = sorted(os.path.relpath(x, root) for x in glob.glob(J(g)))[:300]
    except OSError:
        out["glob"][g] = []

def pe_version(fp):
    try:
        with open(fp, "rb") as f:
            data = f.read(96 * 1024 * 1024)
    except OSError:
        return None
    key = "ProductVersion".encode("utf-16-le")
    i = data.rfind(key)
    if i < 0:
        return None
    j = i + len(key)
    while j + 1 < len(data) and data[j:j + 2] == b"\0\0":
        j += 2
    k = j
    while k + 1 < len(data) and data[k:k + 2] != b"\0\0":
        k += 2
    return data[j:k].decode("utf-16-le", "replace")[:40]

for p in req.get("pever", []):
    if os.path.isfile(J(p)):
        out["pever"][p] = pe_version(J(p))

MARKS = [b"Microsoft Corporation UEFI CA 2011", b"Microsoft Windows Production PCA 2011",
         b"Microsoft UEFI CA 2023", b"Windows UEFI CA 2023", b"Canonical Ltd. Secure Boot Signing",
         b"Debian Secure Boot Signer", b"Red Hat Secure Boot Signing", b"SUSE Linux Enterprise Secure Boot",
         b"Fedora Secure Boot Signer", b"Microsoft Corporation Third Party Marketplace Root",
         b"Microsoft Root Certificate Authority 2010"]
ARCH = {0x8664: "x64", 0x14c: "ia32 (32bit)", 0xaa64: "ARM64", 0x1c2: "ARM", 0x1c4: "ARM", 0x5064: "RISC-V 64"}
seen = set()
for g in req.get("efiglob", []):
    for fp in glob.glob(J(g)):
        rel = os.path.relpath(fp, root)
        if rel in seen or not os.path.isfile(fp):
            continue
        seen.add(rel)
        info = {"size": os.path.getsize(fp), "arch": "?", "signers": [], "kind": ""}
        try:
            with open(fp, "rb") as f:
                data = f.read(32 * 1024 * 1024)
            if data[:2] == b"MZ" and len(data) > 0x40:
                pe = struct.unpack("<I", data[0x3c:0x40])[0]
                if data[pe:pe + 4] == b"PE\0\0":
                    info["arch"] = ARCH.get(struct.unpack("<H", data[pe + 4:pe + 6])[0], "?")
            info["signers"] = [m.decode() for m in MARKS if m in data]
            low = data.lower()
            for key, name in ((b"shim", "shim (セキュアブートの 橋渡し)"), (b"grub", "GRUB"),
                              (b"systemd-boot", "systemd-boot"), (b"bootmgfw", "Windows Boot Manager"),
                              (b"windows boot manager", "Windows Boot Manager"), (b"refind", "rEFInd"),
                              (b"memtest", "memtest"), (b"ventoy", "Ventoy")):
                if key in low:
                    info["kind"] = name
                    break
        except OSError:
            pass
        out["efi"][rel] = info
        if len(out["efi"]) > 200:
            break
print(json.dumps(out))
'''

OS_PROBE_REQ = {
    "exists": ["Windows/System32/ntoskrnl.exe", "Windows/System32/config/SOFTWARE", "bootmgr", "BOOTMGR",
               "Boot/BCD", "EFI/Microsoft/Boot/BCD", "Recovery/WindowsRE/Winre.wim", "pagefile.sys",
               "hiberfil.sys", "swapfile.sys", "$Recycle.Bin", "System Volume Information", "Users",
               "Program Files", "etc/fstab", "boot/grub/grub.cfg", "boot/grub2/grub.cfg", "grub/grub.cfg",
               "ventoy", "casper", "live", ".disk/info", "sources/install.wim", "sources/install.esd",
               "sources/install.swm", "sources/boot.wim",
               "System/Library/CoreServices/SystemVersion.plist", "DCIM", "Android", "lost+found",
               "home", "root", "var/log", "snap", "boot/efi", "EFI"],
    "read": ["etc/os-release", "usr/lib/os-release", "etc/hostname", "etc/fstab", "etc/lsb-release",
             ".disk/info", "etc/linuxmint/info", "System/Library/CoreServices/SystemVersion.plist",
             "etc/default/grub", "etc/machine-id", "boot/grub/grub.cfg"],
    "glob": ["boot/vmlinuz-*", "boot/initrd.img-*", "vmlinuz-*", "initrd.img-*", "lib/modules/*", "usr/lib/modules/*", "home/*",
             "Users/*", "EFI/*", "efi/*"],
    "pever": ["Windows/System32/ntoskrnl.exe", "EFI/Microsoft/Boot/bootmgfw.efi", "bootmgr"],
    "efiglob": ["EFI/*/*.efi", "EFI/*/*.EFI", "efi/*/*.efi", "efi/*/*.EFI", "EFI/*/*/*.efi", "EFI/*/*/*.EFI"],
}


# 🪟 [Ver.3.1] Windows の 中身 (レジストリ・BCD・イベントログ) を 読む コード (root で 動かす・読む だけ)
WINDEEP_CODE = r'''
import os, sys, json, struct, uuid, re, time, html
from datetime import datetime, timedelta, timezone
root = sys.argv[1]
out = {"reg": {}, "bcd": [], "evtx": {}, "notes": []}


def ci(rel):
    """大文字 小文字を 気にせず さがす (NTFS は どちらでも 同じ 名前)"""
    cur = root
    for part in rel.split("/"):
        try:
            names = os.listdir(cur)
        except OSError:
            return None
        hit = next((n for n in names if n == part), None) or next((n for n in names if n.lower() == part.lower()), None)
        if hit is None:
            return None
        cur = os.path.join(cur, hit)
    return cur


def ft(v):
    """FILETIME (1601 年から 100ns) → 文字"""
    try:
        if not v or v <= 0 or v >= 0x7FFFFFFFFFFFFFFF:
            return ""
        return (datetime(1601, 1, 1, tzinfo=timezone.utc) + timedelta(microseconds=v // 10)).strftime("%Y-%m-%d %H:%M:%S UTC")
    except (OverflowError, ValueError):
        return ""


class Hive:
    """🗝️ レジストリ (regf) を 読む だけの 小さな しくみ (書きこまない)"""

    def __init__(self, path):
        with open(path, "rb") as f:
            self.d = f.read(600 * 1024 * 1024)
        if self.d[:4] != b"regf":
            raise ValueError("regf ではない")
        s1, s2 = struct.unpack("<II", self.d[4:12])
        self.dirty = s1 != s2
        self.root = struct.unpack("<I", self.d[0x24:0x28])[0]

    def cell(self, off):
        p = 4096 + off
        size = struct.unpack("<i", self.d[p:p + 4])[0]
        return self.d[p + 4:p + abs(size)]

    def nk(self, off):
        c = self.cell(off)
        if c[:2] != b"nk":
            return None
        flags = struct.unpack("<H", c[2:4])[0]
        nlen = struct.unpack("<H", c[72:74])[0]
        raw = c[76:76 + nlen]
        name = raw.decode("latin-1") if flags & 0x20 else raw.decode("utf-16-le", "replace")
        return {"name": name, "time": struct.unpack("<Q", c[4:12])[0],
                "nsub": struct.unpack("<I", c[20:24])[0], "sub": struct.unpack("<I", c[28:32])[0],
                "nval": struct.unpack("<I", c[36:40])[0], "val": struct.unpack("<I", c[40:44])[0], "off": off}

    def _list(self, off, depth=0):
        if off in (0, 0xFFFFFFFF) or depth > 4:
            return []
        c = self.cell(off)
        sig, n = c[:2], struct.unpack("<H", c[2:4])[0]
        if sig in (b"lf", b"lh"):
            return [struct.unpack("<I", c[4 + 8 * i:8 + 8 * i])[0] for i in range(n)]
        if sig == b"li":
            return [struct.unpack("<I", c[4 + 4 * i:8 + 4 * i])[0] for i in range(n)]
        if sig == b"ri":
            res = []
            for i in range(n):
                res += self._list(struct.unpack("<I", c[4 + 4 * i:8 + 4 * i])[0], depth + 1)
            return res
        return []

    def subkeys(self, key):
        if not key or not key["nsub"]:
            return []
        res = []
        for o in self._list(key["sub"]):
            k = self.nk(o)
            if k:
                res.append(k)
        return res

    def key(self, path, base=None):
        k = base or self.nk(self.root)
        for part in [p for p in path.split("\\") if p]:
            k = next((s for s in self.subkeys(k) if s["name"].lower() == part.lower()), None)
            if k is None:
                return None
        return k

    def values(self, key):
        res = {}
        if not key or not key["nval"] or key["val"] in (0, 0xFFFFFFFF):
            return res
        lst = self.cell(key["val"])
        for i in range(min(key["nval"], len(lst) // 4)):
            vo = struct.unpack("<I", lst[4 * i:4 * i + 4])[0]
            c = self.cell(vo)
            if c[:2] != b"vk":
                continue
            nlen, dsize, doff, vtype, flags = struct.unpack("<HIIIH", c[2:18])
            raw = c[20:20 + nlen]
            name = raw.decode("latin-1") if flags & 1 else raw.decode("utf-16-le", "replace")
            if dsize & 0x80000000:
                data = struct.pack("<I", doff)[:dsize & 0x7FFFFFFF]
            elif dsize == 0:
                data = b""
            else:
                cd = self.cell(doff)
                if cd[:2] == b"db" and dsize > 16344:
                    n = struct.unpack("<H", cd[2:4])[0]
                    segs = self.cell(struct.unpack("<I", cd[4:8])[0])
                    data = b"".join(self.cell(struct.unpack("<I", segs[4 * j:4 * j + 4])[0])[:16344] for j in range(n))[:dsize]
                else:
                    data = cd[:dsize]
            res[name.lower()] = (vtype, data, name)
        return res

    def val(self, key, name, default=None):
        v = self.values(key).get(name.lower())
        return conv(v) if v else default


def conv(v):
    vtype, data = v[0], v[1]
    if vtype in (1, 2):
        return data.decode("utf-16-le", "replace").split("\0")[0]
    if vtype == 7:
        return [s for s in data.decode("utf-16-le", "replace").split("\0") if s]
    if vtype == 4 and len(data) >= 4:
        return struct.unpack("<I", data[:4])[0]
    if vtype == 11 and len(data) >= 8:
        return struct.unpack("<Q", data[:8])[0]
    return data


def hive(rel, label):
    p = ci(rel)
    if not p:
        return None
    try:
        h = Hive(p)
        if h.dirty:
            out["notes"].append(f"{label}: まだ 本体に 書かれて いない 変更が .LOG に 残って いる (少し 古い 情報 かも)")
        return h
    except Exception as exc:
        out["notes"].append(f"{label}: 読めなかった ({type(exc).__name__}: {exc})")
        return None


def dev_text(b):
    """BCD の デバイス (どの 部屋か) を 読む"""
    if not isinstance(b, bytes) or len(b) < 0x20:
        return {"kind": "?"}
    t = struct.unpack("<I", b[0x10:0x14])[0]
    if t == 5:
        return {"kind": "boot"}
    if t == 6 and len(b) >= 0x48:
        style = struct.unpack("<I", b[0x34:0x38])[0]
        if style == 0:
            return {"kind": "gpt", "part": str(uuid.UUID(bytes_le=b[0x20:0x30])), "disk": str(uuid.UUID(bytes_le=b[0x38:0x48]))}
        if style == 1:
            return {"kind": "mbr", "offset": struct.unpack("<Q", b[0x20:0x28])[0], "sig": "%08x" % struct.unpack("<I", b[0x38:0x3C])[0]}
    if t == 4:
        return {"kind": "ramdisk"}
    if t == 8:
        return {"kind": "locate"}
    # 💾 [Ver.3.4] ramdisk (メモリの 中に wim を 読む・回復環境 / ISO の Windows Setup)
    #   0x20 = 3 (ramdisk)・0x40 = 5 (ファイル)・0x44 から 置き場の 部屋 (boot か 部屋)・その 後ろに wim の 場所 (UTF-16)
    if t == 0 and len(b) >= 0x50 and struct.unpack("<I", b[0x20:0x24])[0] == 3 \
            and struct.unpack("<I", b[0x40:0x44])[0] == 5:
        parent = dev_text(b[0x34:])
        psz = struct.unpack("<I", b[0x4C:0x50])[0]
        path = ""
        if 0 < psz < len(b) - 0x44:
            raw = b[0x44 + psz:]
            end = next((i for i in range(0, len(raw) - 1, 2) if raw[i:i + 2] == b"\0\0"), len(raw) & ~1)
            path = raw[:end].decode("utf-16-le", "replace")
        return {"kind": "ramdisk", "wim": path, "parent": parent}
    return {"kind": f"type{t}"}


# ---------------- 🗝️ レジストリ ----------------
reg = out["reg"]
sw = hive("Windows/System32/config/SOFTWARE", "SOFTWARE")
if sw:
    cv = sw.key(r"Microsoft\Windows NT\CurrentVersion")
    if cv:
        for k in ("ProductName", "EditionID", "DisplayVersion", "ReleaseId", "CurrentBuild", "CurrentBuildNumber",
                  "UBR", "InstallationType", "CompositionEditionID"):
            v = sw.val(cv, k)
            if v not in (None, b""):
                reg[k] = v
        it = sw.val(cv, "InstallDate")
        if isinstance(it, int) and it > 0:
            reg["InstallDate"] = datetime.fromtimestamp(it, timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        reg["sw_time"] = ft(cv["time"])
    apps = []
    for base in (r"Microsoft\Windows\CurrentVersion\Uninstall", r"WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"):
        k = sw.key(base)
        for s in sw.subkeys(k):
            vals = sw.values(s)
            nm = conv(vals["displayname"]) if "displayname" in vals else ""
            if not isinstance(nm, str) or not nm.strip():
                continue
            g = lambda n: (conv(vals[n]) if n in vals else "")
            apps.append({"name": nm.strip()[:120], "ver": str(g("displayversion"))[:40], "pub": str(g("publisher"))[:60],
                         "date": str(g("installdate"))[:10], "sys": g("systemcomponent") == 1,
                         "bits": "32" if base.startswith("WOW") else "64"})
        if len(apps) > 2000:
            break
    seen, uniq = set(), []
    for a in sorted(apps, key=lambda x: x["name"].lower()):
        key = (a["name"], a["ver"])
        if key not in seen:
            seen.add(key)
            uniq.append(a)
    reg["apps"] = uniq
    runs = []
    for base in (r"Microsoft\Windows\CurrentVersion\Run", r"WOW6432Node\Microsoft\Windows\CurrentVersion\Run"):
        for _, v in sw.values(sw.key(base)).items():
            c = conv(v)
            runs.append({"name": v[2][:80], "cmd": (c if isinstance(c, str) else "")[:200]})
    reg["run"] = runs
sy = hive("Windows/System32/config/SYSTEM", "SYSTEM")
if sy:
    cur = sy.val(sy.key("Select"), "Current", 1) or 1
    cs = sy.key("ControlSet%03d" % cur)
    if cs:
        reg["ComputerName"] = sy.val(sy.key(r"Control\ComputerName\ComputerName", cs), "ComputerName")
        sd = sy.val(sy.key(r"Control\Windows", cs), "ShutdownTime")
        if isinstance(sd, bytes) and len(sd) >= 8:
            reg["ShutdownTime"] = ft(struct.unpack("<Q", sd[:8])[0])
        reg["TimeZone"] = sy.val(sy.key(r"Control\TimeZoneInformation", cs), "TimeZoneKeyName")
        hb = sy.val(sy.key(r"Control\Session Manager\Power", cs), "HiberbootEnabled")
        if isinstance(hb, int):
            reg["FastStartup"] = hb
        reg["ControlSet"] = cur
    md = []
    for _, v in sy.values(sy.key("MountedDevices")).items():
        name, b = v[2], v[1]
        if not name.lower().startswith("\\dosdevices\\"):
            continue
        letter = name[-2:]
        if len(b) == 12:
            md.append({"letter": letter, "kind": "mbr", "sig": "%08x" % struct.unpack("<I", b[:4])[0],
                       "offset": struct.unpack("<Q", b[4:12])[0]})
        elif len(b) == 24 and b[:8] == b"DMIO:ID:":
            md.append({"letter": letter, "kind": "gpt", "part": str(uuid.UUID(bytes_le=b[8:24]))})
        else:
            md.append({"letter": letter, "kind": "other"})
    reg["drives"] = sorted(md, key=lambda x: x["letter"])
sam = hive("Windows/System32/config/SAM", "SAM")
if sam:
    users = []
    names = sam.key(r"SAM\Domains\Account\Users\Names")
    ukey = sam.key(r"SAM\Domains\Account\Users")
    for n in sam.subkeys(names):
        vals = sam.values(n)
        rid = vals[""][0] if "" in vals else None
        u = {"name": n["name"][:60], "rid": rid}
        if rid is not None:
            fk = sam.key("%08X" % rid, ukey)
            f = sam.val(fk, "F") if fk else None
            if isinstance(f, bytes) and len(f) >= 0x44:
                u["last"] = ft(struct.unpack("<Q", f[8:16])[0])
                u["disabled"] = bool(struct.unpack("<H", f[0x38:0x3A])[0] & 1)
                u["count"] = struct.unpack("<H", f[0x42:0x44])[0]
        users.append(u)
    reg["users"] = users

# ---------------- 🥾 BCD ----------------
TYPES = {0x101FFFFF: "UEFI の 起動項目 (PC 本体に 登録)", 0x10100001: "fwbootmgr (UEFI の 起動順)", 0x10100002: "bootmgr (Windows Boot Manager)",
         0x10200003: "osloader (Windows を 起動)", 0x10200004: "resume (休止から 戻る)",
         0x10200005: "memdiag (メモリ診断)", 0x10400008: "bootsector", 0x10300006: "ntldr (古い Windows)"}
for rel in ("EFI/Microsoft/Boot/BCD", "Boot/BCD"):
    p = ci(rel)
    if not p:
        continue
    try:
        h = Hive(p)
    except Exception as exc:
        out["notes"].append(f"{rel}: 読めなかった ({exc})")
        continue
    objs, allobjs = [], []
    for o in h.subkeys(h.key("Objects")):
        typ = h.val(h.key("Description", o), "Type")
        el = h.key("Elements", o)
        e = {}
        for s in h.subkeys(el):
            v = h.values(s).get("element")
            if v:
                e[s["name"].upper()] = conv(v)
        ob = {"id": o["name"].lower(), "type": TYPES.get(typ, "0x%08X" % typ if isinstance(typ, int) else "?"),
              "desc": e.get("12000004") if isinstance(e.get("12000004"), str) else ""}
        if typ in (0x10100001, 0x10100002):
            ob["default"] = (e.get("23000003") or "").lower() if isinstance(e.get("23000003"), str) else ""
            ob["order"] = [x.lower() for x in e.get("24000001") or [] if isinstance(x, str)]
            to = e.get("25000004")
            if isinstance(to, bytes) and len(to) >= 8:
                ob["timeout"] = struct.unpack("<Q", to[:8])[0]
            ob["path"] = e.get("12000002") if isinstance(e.get("12000002"), str) else ""
            ob["dev"] = dev_text(e.get("11000001"))
        elif typ is not None and (typ & 0xF0000000) == 0x10000000 and (typ & 0x00F00000) == 0x00200000:
            ob["path"] = e.get("12000002") if isinstance(e.get("12000002"), str) else ""
            ob["dev"] = dev_text(e.get("11000001"))
            if "21000001" in e:
                ob["osdev"] = dev_text(e.get("21000001"))
            if isinstance(e.get("22000002"), str):
                ob["root"] = e["22000002"]
        # 🔬 [Ver.3.4] 全部の 設定 (くらべる 用・ご本人「動いた ものを 深く 探る」)
        rows = []
        for k in sorted(e):
            v, fmt = e[k], (int(k, 16) >> 24) & 0xF if all(c in "0123456789ABCDEF" for c in k) else 0
            if fmt == 1 and isinstance(v, bytes):
                v = {"dev": dev_text(v)}
            elif fmt == 5 and isinstance(v, bytes) and len(v) >= 8:
                v = struct.unpack("<Q", v[:8])[0]
            elif fmt == 6 and isinstance(v, bytes) and len(v) >= 1:
                v = bool(v[0])
            elif fmt == 7 and isinstance(v, bytes):
                v = [struct.unpack("<Q", v[i:i + 8])[0] for i in range(0, len(v) - 7, 8)]
            elif isinstance(v, bytes):
                v = "hex:" + v[:48].hex() + ("…" if len(v) > 48 else "")
            rows.append([k, v])
        allobjs.append({"id": o["name"].lower(), "type": ob["type"], "desc": ob["desc"], "elems": rows})
        if typ is None or (isinstance(typ, int) and typ & 0xF0000000 != 0x10000000 and not ob["desc"]):
            continue          # 共通の 設定 (inherit) など、起動の 項目 では ない もの
        objs.append(ob)
    out["bcd"].append({"file": rel, "dirty": h.dirty, "objects": objs, "all": allobjs})

# ---------------- 📜 イベントログ ----------------
KEY = {("kernel-power", 41): "電源が 急に 切れた / 固まって 再起動 (正しく 終われなかった)",
       ("eventlog", 6008): "前回 正しく 終われなかった",
       ("eventlog", 6005): "起動 (記録の 開始)", ("eventlog", 6006): "正しく 終了",
       ("user32", 1074): "再起動 / シャットダウン の 指示",
       ("kernel-general", 12): "Windows が 起動", ("kernel-general", 13): "Windows が 終了",
       ("bugcheck", 1001): "ブルースクリーン (BSOD) で 止まった",
       ("wer-systemerrorreporting", 1001): "ブルースクリーン (BSOD) で 止まった",
       ("windowsupdateclient", 19): "更新が 入った", ("windowsupdateclient", 20): "更新に 失敗",
       ("disk", 7): "ディスクに 読めない 所 (不良 セクタ)", ("disk", 11): "ディスクの 読み書き エラー",
       ("disk", 51): "ページングの 読み書き エラー", ("disk", 153): "ディスクの 読み書きを やり直した",
       ("storahci", 129): "ディスクの 返事が 遅い (リセット)", ("stornvme", 129): "SSD の 返事が 遅い (リセット)",
       ("ntfs", 55): "NTFS が こわれて いる", ("ntfs", 98): "NTFS の 修理が 要る", ("ntfs", 137): "NTFS の 記録が こわれた",
       ("kernel-pnp", 219): "ドライバーが 読みこめなかった",
       ("application error", 1000): "アプリが 落ちた", ("application hang", 1002): "アプリが 固まった"}
SCM = {7000: "サービスが 始まらなかった", 7001: "サービスが 始まらなかった (たよる 先が だめ)",
       7009: "サービスの 返事が 遅い", 7011: "サービスの 返事が 遅い", 7023: "サービスが エラーで 止まった",
       7024: "サービスが エラーで 止まった", 7031: "サービスが 急に 止まった", 7034: "サービスが 急に 止まった"}
RX = {"id": re.compile(r"<EventID[^>]*>(\d+)</EventID>"), "lv": re.compile(r"<Level>(\d+)</Level>"),
      "tm": re.compile(r'<TimeCreated SystemTime="([^"]+)"'), "pv": re.compile(r'<Provider Name="([^"]*)"'),
      "dt": re.compile(r"<Data(?: Name=\"[^\"]*\")?>([^<]{1,200})</Data>")}
try:
    import warnings
    warnings.simplefilter("ignore")
    try:
        from Evtx.Evtx import Evtx
    except ImportError:
        sys.path.append("/usr/lib/python3/dist-packages")
        from Evtx.Evtx import Evtx
except Exception:
    Evtx = None
for name in ("System", "Application"):
    p = ci(f"Windows/System32/winevt/Logs/{name}.evtx")
    if not p:
        continue
    if Evtx is None:
        out["evtx"][name] = {"err": "道具 (python3-evtx) が 無いので 読めない"}
        continue
    ev = {"n": 0, "lv": {}, "key": [], "err": [], "top": {}, "first": "", "last": "", "cut": False}
    t0 = time.time()
    try:
        with Evtx(p) as log:
            chunks = []
            for ch in log.chunks():
                try:
                    if ch.check_magic():
                        chunks.append((ch.log_last_record_number(), ch))
                except Exception:
                    continue
            chunks.sort(key=lambda x: -x[0])
            for _, ch in chunks:
                if time.time() - t0 > 90 or ev["n"] >= 40000:
                    ev["cut"] = True
                    break
                try:
                    recs = list(ch.records())
                except Exception:
                    continue
                for r in recs:
                    try:
                        x = r.xml()
                    except Exception:
                        continue
                    g = {k: (rx.search(x).group(1) if rx.search(x) else "") for k, rx in RX.items() if k != "dt"}
                    eid, lv, tm = int(g["id"] or 0), int(g["lv"] or 0), g["tm"][:19].replace("T", " ")
                    prov = re.sub(r"^Microsoft-Windows-", "", g["pv"])
                    ev["n"] += 1
                    ev["lv"][lv] = ev["lv"].get(lv, 0) + 1
                    if tm:
                        ev["first"] = min(ev["first"] or tm, tm)
                        ev["last"] = max(ev["last"], tm)
                    pl = prov.lower()
                    what = KEY.get((pl, eid)) or (SCM.get(eid) if pl == "service control manager" else None)
                    dd = [" ".join(re.sub(r"<[^>]+>", " ", html.unescape(d)).split()) for d in RX["dt"].findall(x)[:4]]
                    data = " | ".join(d for d in dd if d)[:200]
                    if what:
                        ev["key"].append((tm, eid, prov, what, data))
                    if lv in (1, 2):
                        ev["err"].append((tm, eid, prov, data))
                    if lv in (1, 2, 3):
                        k = f"{prov} {eid} ({'重大' if lv == 1 else 'エラー' if lv == 2 else '警告'})"
                        ev["top"][k] = ev["top"].get(k, 0) + 1
    except Exception as exc:
        ev["fail"] = f"{type(exc).__name__}: {exc}"
    ev["key"] = sorted(ev["key"], reverse=True)[:80]
    ev["err"] = sorted(ev["err"], reverse=True)[:60]
    ev["top"] = sorted(ev["top"].items(), key=lambda x: -x[1])[:25]
    ev["sec"] = round(time.time() - t0, 1)
    out["evtx"][name] = ev
print(json.dumps(out, ensure_ascii=False, default=str))
'''


def run_probe(root, as_root=False, req=None):
    """PROBE_CODE を 動かして 結果 (dict) を 返す"""
    cmd = (["sudo", "-n"] if (as_root and ROOT_PREFIX) else []) + \
          ["python3", "-c", PROBE_CODE, str(root), json.dumps(req or OS_PROBE_REQ)]
    try:
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                           errors="replace", timeout=600)
        return json.loads(r.stdout or "{}")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {}



def run_windeep(root):
    """🪟 [Ver.3.1] Windows の 中身 (レジストリ・BCD・イベントログ) を 読む だけ (書きこまない)"""
    cmd = (["sudo", "-n"] if ROOT_PREFIX else []) + ["python3", "-W", "ignore", "-c", WINDEEP_CODE, str(root)]
    try:
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                           errors="replace", timeout=900)
        return json.loads(r.stdout or "{}")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {}


def part_lookup():
    """💽 この PC の 部屋を「GPT の 部屋 ID」と「MBR の 署名・始まり」で 引ける 表に する"""
    gpt, mbr = {}, {}
    try:
        r = run_command(["lsblk", "-J", "-b", "-o", "NAME,PATH,TYPE,PARTUUID,PTUUID,PTTYPE"])
        devs = json.loads(r.stdout or "{}").get("blockdevices", [])
    except (OSError, ValueError):
        devs = []
    for d in devs:
        for c in d.get("children") or []:
            pu = (c.get("partuuid") or "").lower()
            if pu and (c.get("pttype") or d.get("pttype")) == "gpt":
                gpt[pu] = c.get("path")
            elif (c.get("pttype") or d.get("pttype")) == "dos":
                sig = (c.get("ptuuid") or d.get("ptuuid") or "").lower()
                start = _int(_sys_read(f"/sys/class/block/{c.get('name')}/start")) * 512
                if sig:
                    mbr[(sig, start)] = c.get("path")
    return gpt, mbr


def dev_where(dev, look):
    """BCD / MountedDevices の 行き先 → (/dev/sdX3 など or '', 説明)"""
    gpt, mbr = look
    k = (dev or {}).get("kind")
    if k == "gpt":
        p = gpt.get(dev.get("part", "").lower(), "")
        return p, f"GPT の 部屋 {dev.get('part', '')[:13]}… → " + (p or "この PC に 見つからない")
    if k == "mbr":
        p = mbr.get((dev.get("sig", ""), dev.get("offset", -1)), "")
        return p, f"MBR 署名 {dev.get('sig')}・{dev.get('offset', 0) // 1048576} MiB から → " + (p or "この PC に 見つからない")
    if k == "ramdisk" and (dev.get("wim") or dev.get("parent")):     # 💾 [Ver.3.4] どの 部屋の どの wim か
        p, where = dev_where(dev.get("parent") or {}, look)
        return p, f"メモリの 中 (ramdisk) ← {where} の {dev.get('wim') or '?'}"
    return "", {"boot": "起動した 部屋 (boot)", "ramdisk": "メモリの 中 (回復用 の wim など)",
                "locate": "さがして 決める (locate)"}.get(k, "その他の 形")


BCD_NAMES = {
    "11000001": "置き場所 (device)", "12000002": "ファイル (path)", "12000004": "名前 (description)", "12000005": "言葉 (locale)",
    "14000006": "引きつぐ 設定 (inherit)", "23000006": "休止から 戻る 項目 (resumeobject)", "15000011": "デバッグの 形 (debugtype)", "14000008": "回復の 項目 (recoverysequence)", "16000009": "自動で 回復 (recoveryenabled)",
    "16000048": "署名の 確認を しない (nointegritychecks)", "16000049": "テスト署名 (testsigning)", "1600004E"[0:8]: "?",
    "15000007": "メモリを 切る (truncatememory)", "16000060": "isolatedcontext", "17000077": "allowedinmemorysettings",
    "21000001": "Windows の 部屋 (osdevice)", "22000002": "Windows の フォルダー (systemroot)", "23000003": "いつもの 起動先 (default)",
    "24000001": "メニューの 順 (displayorder)", "24000002": "1 回 だけの 順 (bootsequence)", "24000010": "道具の 順 (toolsdisplayorder)",
    "25000004": "待つ 秒 (timeout)", "26000010": "detecthal", "26000020": "WinPE (winpe)", "26000022": "nx",
    "250000C2": "起動メニューの 形 (bootmenupolicy)", "26000081": "logo 消し", "12000030": "起動の オプション (loadoptions)",
    "31000003": "ramdisk の sdi の 置き場所 (ramdisksdidevice)", "32000004": "ramdisk の sdi (ramdisksdipath)",
    "35000001": "ramdisk の 始まり (ramdiskimageoffset)", "16000024": "高い 画面 (highestmode)", "260000B0": "?",
    "16000020": "?", "25000020": "nx の 方針 (nx)", "26000024": "?", "250000F3": "?", "25000008": "?",
}
BCD_NAMES = {k: v for k, v in BCD_NAMES.items() if v != "?"}


def bcd_dump(objs, look=None):
    """🔬 [Ver.3.4] BCD の 全部の 項目と 設定 (読む だけ)"""
    look = look or part_lookup()
    ids = {o["id"]: (o.get("desc") or f"{o['type']} {o['id'][:9]}…") for o in objs}
    lines = []
    for o in sorted(objs, key=lambda x: (x["type"], x["id"])):
        lines.append(f"  ▸ {o.get('desc') or '(名前 なし)'}  [{o['type']}]  {o['id']}")
        for k, v in o["elems"]:
            if isinstance(v, dict) and "dev" in v:
                t = dev_where(v["dev"], look)[1]
            elif isinstance(v, bool):
                t = "はい" if v else "いいえ"
            elif isinstance(v, list):
                t = " → ".join((f"{ids[x]}" if isinstance(x, str) and x.lower() in ids else str(x)) for x in v) or "(空)"
            elif isinstance(v, str) and v.lower() in ids and v.lower() != o["id"]:
                t = f"{ids[v.lower()]} {v}"
            else:
                t = str(v)
            lines.append(f"      {k}  {BCD_NAMES.get(k, ''):<26} {t}")
    return "\n".join(lines) or "(項目が 無い)"


def windeep_report(deep, look=None):
    """🪟 読んだ 中身を 文章に。戻り値: (文章, カード)"""
    if not deep:
        return "", []
    look = look or part_lookup()
    out, card = [], []
    reg = deep.get("reg") or {}
    if reg:
        lines = []
        pn = reg.get("ProductName", "")
        build = str(reg.get("CurrentBuild") or reg.get("CurrentBuildNumber") or "")
        name = pn
        if build.isdigit() and int(build) >= 22000 and "Windows 10" in pn:
            name = pn.replace("Windows 10", "Windows 11") + " (レジストリの 名前は Windows 10 の まま・build で 判定)"
        ver = ".".join(x for x in (build, str(reg.get("UBR", ""))) if x)
        lines += [f"  名前           : {name or '-'}",
                  f"  エディション   : {reg.get('EditionID', '-')}",
                  f"  版             : {reg.get('DisplayVersion') or reg.get('ReleaseId') or '-'}  (build {ver or '-'})",
                  f"  入れた 日      : {reg.get('InstallDate', '-')}",
                  f"  PC の 名前     : {reg.get('ComputerName') or '-'}",
                  f"  最後に 終了    : {reg.get('ShutdownTime') or '-'}",
                  f"  時間帯         : {reg.get('TimeZone') or '-'}"]
        fs = reg.get("FastStartup")
        if fs is not None:
            lines.append("  高速スタートアップ: " + ("ON (電源を 切っても 半分 休止の まま → Linux から 書くと 危ない)" if fs else "OFF"))
            if fs:
                card.append("💤 Windows の 高速スタートアップが ON (Linux から 書く 前に OFF に してね)")
        out.append(text_section("🗝️ Windows の 情報 (レジストリ・読む だけ)", "\n".join(lines)))
        card.append(f"🪟 {name or 'Windows'} / 最後に 終了 {reg.get('ShutdownTime') or '-'}")
        users = reg.get("users") or []
        if users:
            ul = []
            for u in users:
                st = "使えない (無効)" if u.get("disabled") else "使える"
                ul.append(f"  👤 {u['name']}  (番号 {u.get('rid')})  {st}  最後の ログイン {u.get('last') or 'なし'}  "
                          f"ログイン {u.get('count', '-')} 回")
            out.append(text_section("👤 ユーザー (SAM・パスワードは 読まない)", "\n".join(ul)))
        drives = reg.get("drives") or []
        if drives:
            dl = []
            for d in drives:
                if d["kind"] in ("gpt", "mbr"):
                    dl.append(f"  {d['letter']} → {dev_where(d, look)[1]}")
                else:
                    dl.append(f"  {d['letter']} → USB や CD など (取り外せる もの)")
            out.append(text_section("🔤 ドライブ文字 (C: など が どの 部屋 だったか)", "\n".join(dl)))
        apps = reg.get("apps") or []
        if apps:
            al = [f"  {'⚙️' if a['sys'] else '📦'} {a['name']}  {a['ver']}  {a['pub']}  {a['date']}  ({a['bits']}bit)" for a in apps]
            out.append(text_section(f"📦 入って いる アプリ ({len(apps)} 個)", "\n".join(al),
                                    note="PC 全体に 入った もの (ユーザー だけの アプリは 入らない)・⚙️ は Windows の 部品"))
        runs = reg.get("run") or []
        if runs:
            out.append(text_section("🚀 Windows の 起動と 一緒に 動く もの (Run)",
                                    "\n".join(f"  {r['name']}: {r['cmd']}" for r in runs)))
    bcds = deep.get("bcd") or []
    for b in bcds:
        objs = b.get("objects") or []
        by = {o["id"]: o for o in objs}
        bm = next((o for o in objs if o["type"].startswith("bootmgr")), None)
        bl = []
        if bm:
            de = by.get(bm.get("default", ""), {})
            bl.append(f"  いつもの 起動先 : {de.get('desc') or bm.get('default') or '-'}")
            if "timeout" in bm:
                bl.append(f"  待つ 時間       : {bm['timeout']} 秒")
            order = [by.get(i, {}).get("desc") or i for i in bm.get("order") or []]
            if order:
                bl.append("  メニューの 順   : " + " → ".join(order))
        for o in objs:
            if o["type"].startswith(("osloader", "resume", "bootmgr", "memdiag")):
                bl.append(f"  ▸ {o.get('desc') or '(名前 なし)'}  [{o['type']}]")
                if o.get("path"):
                    bl.append(f"      起動する ファイル: {o['path']}")
                if o.get("osdev"):
                    bl.append(f"      Windows の 部屋: {dev_where(o['osdev'], look)[1]}" + (f"  ({o['root']})" if o.get("root") else ""))
                elif o.get("dev"):
                    bl.append(f"      置き場所: {dev_where(o['dev'], look)[1]}")
            elif o["type"].startswith("UEFI の 起動項目"):
                bl.append(f"  ▸ {o.get('desc') or '(名前 なし)'}  [PC 本体の 起動順に 登録 された 写し]")
        if b.get("dirty"):
            bl.append("  (⚠ 書きかけの 変更が 残って いる)")
        out.append(text_section(f"🥾 起動の 設定 (BCD・{b['file']})", "\n".join(bl) or "(項目が 無い)",
                                note="BCD は Windows の 起動の 設定。読む だけ"))
        if b.get("all"):
            out.append(text_section(f"🔬 BCD の 全部の 設定 ({b['file']})", bcd_dump(b["all"], look),
                                    note="動いた USB と くらべる 用 (同じ ものは 同じ 行に なる)・番号は BCD の 設定の 番号"))
        if bm:
            de = by.get(bm.get("default", ""), {})
            p, txt = dev_where(de.get("osdev") or de.get("dev"), look) if de else ("", "")
            card.append(f"🥾 BCD ({b['file']}) の いつもの 起動先: {de.get('desc') or '-'} → {p or txt or '-'}")
    for name, ev in (deep.get("evtx") or {}).items():
        if ev.get("err") and isinstance(ev["err"], str):
            out.append(text_section(f"📜 イベントログ {name}", ev["err"]))
            continue
        lv = {str(k): v for k, v in (ev.get("lv") or {}).items()}
        el = [f"  読んだ 数: {ev.get('n', 0):,} 件  ({ev.get('first') or '-'} 〜 {ev.get('last') or '-'} UTC)"
              + ("  ※ 多いので 新しい 方 だけ" if ev.get("cut") else ""),
              f"  重大 {lv.get('1', 0)} / エラー {lv.get('2', 0)} / 警告 {lv.get('3', 0)} / 情報 {lv.get('4', 0) + lv.get('0', 0)}"]
        if ev.get("fail"):
            el.append(f"  (とちゅうで 読めなく なった: {ev['fail']})")
        if ev.get("key"):
            el.append("\n  🔔 大事な できごと (新しい 順)")
            el += [f"    {k[0]}  {k[3]}  [{k[2]} {k[1]}]" + (f"  {k[4]}" if k[4] else "") for k in ev["key"]]
        if ev.get("top"):
            el.append("\n  📊 多い エラー・警告")
            el += [f"    {c:>5} 回  {k}" for k, c in ev["top"]]
        if ev.get("err"):
            el.append("\n  ❗ 新しい エラー (重大・エラー)")
            el += [f"    {e[0]}  [{e[2]} {e[1]}]  {e[3]}" for e in ev["err"]]
        out.append(text_section(f"📜 イベントログ {name} (Windows の 記録・読む だけ)", "\n".join(el),
                                note="説明の 文は Windows の 中 (DLL) に あるので、番号と 中の 文字 だけ 出すよ"))
        bad = [k for k in ev.get("key") or [] if k[1] in (41, 6008, 1001) or "ディスク" in k[3] or "NTFS" in k[3]]
        if bad:
            card.append(f"🔔 {name} の 記録: {bad[0][3]} ({bad[0][0]}) など {len(bad)} 件 (合格の 判定には 入れない)")
    for n in deep.get("notes") or []:
        out.append(text_section("🗒️ メモ", n))
    return "".join(out), card


def windows_name(ver):
    """ntoskrnl の 版 (10.0.22631.xxx) → Windows 11 など"""
    try:
        parts = [int(x) for x in re.findall(r"\d+", ver)[:3]]
    except (TypeError, ValueError):
        return "Windows"
    if len(parts) < 3:
        return "Windows"
    major, minor, build = parts
    if major == 10:
        return "Windows 11" if build >= 22000 else "Windows 10"
    return {(6, 3): "Windows 8.1", (6, 2): "Windows 8", (6, 1): "Windows 7",
            (6, 0): "Windows Vista", (5, 1): "Windows XP"}.get((major, minor), "Windows")


def efi_report(efi):
    """EFI ファイルの 一覧 (アーキテクチャ・種類・署名)"""
    if not efi:
        return "(EFI ファイルは 見つからなかったよ)\n", []
    lines, card = [], []
    for rel, info in sorted(efi.items()):
        sign = ", ".join(info.get("signers") or []) or "署名の 手がかり なし"
        lines.append(f"  📄 {rel}\n      大きさ {get_human_size(info.get('size', 0))} / {info.get('arch', '?')} / "
                     f"{info.get('kind') or '種類不明'}\n      署名: {sign}\n")
    ms = [r for r, i in efi.items() if any("Microsoft" in s or "Windows" in s for s in i.get("signers", []))]
    card.append("🔐 セキュアブート: " + ("✅ Microsoft の 署名つき EFI が あるよ (セキュアブート ON でも 起動できそう)"
                                     if ms else "⚠ Microsoft 署名つきの EFI が 見つからない (セキュアブートは OFF が 必要 かも)"))
    archs = sorted({i.get("arch", "?") for i in efi.values()})
    card.append("🧠 EFI の アーキテクチャ: " + ", ".join(archs))
    return "".join(lines), card


def os_report(probe, label="この 領域"):
    """PROBE の 結果から「何が 入っているか」を 文章に する。戻り値: (文章, ひとこと)"""
    if not probe:
        return "(調べられませんでした)\n", ""
    ex = probe.get("exists", {})
    rd = probe.get("read", {})
    gl = probe.get("glob", {})
    pv = probe.get("pever", {})
    found, lines = [], []

    osr = rd.get("etc/os-release") or rd.get("usr/lib/os-release")
    if osr:
        kv = dict(re.findall(r'^(\w+)="?(.*?)"?$', osr, re.M))
        name = kv.get("PRETTY_NAME") or kv.get("NAME") or "Linux"
        found.append(f"🐧 {name}")
        lines.append("🌸 [Linux の 情報 (os-release)]\n" + osr.strip() + "\n\n")
        if rd.get("etc/linuxmint/info"):
            lines.append("🌸 [Linux Mint の 情報]\n" + rd["etc/linuxmint/info"].strip() + "\n\n")
        if rd.get("etc/hostname"):
            lines.append(f"🌸 [ホスト名]\n{rd['etc/hostname'].strip()}\n\n")
        kern = (gl.get("boot/vmlinuz-*") or []) + [p for p in (gl.get("lib/modules/*") or [])]
        if kern:
            lines.append("🌸 [カーネル]\n" + "\n".join("  " + k for k in kern) + "\n\n")
        if rd.get("etc/fstab"):
            lines.append("🌸 [起動時に つなぐ 場所 (etc/fstab)]\n" + rd["etc/fstab"].strip() + "\n\n")
        if rd.get("etc/default/grub"):
            lines.append("🌸 [GRUB の 設定 (etc/default/grub)]\n" + rd["etc/default/grub"].strip() + "\n\n")
        users = gl.get("home/*") or []
        if users:
            lines.append("🌸 [ユーザーの フォルダ (home)]\n" + "\n".join("  " + u for u in users) + "\n\n")
    if ex.get("Windows/System32/ntoskrnl.exe"):
        ver = pv.get("Windows/System32/ntoskrnl.exe") or ""
        found.append(f"🪟 {windows_name(ver)}" + (f" (カーネル版 {ver})" if ver else ""))
        info = [f"  ntoskrnl.exe の 版 : {ver or '-'}",
                f"  pagefile.sys       : {'あり' if ex.get('pagefile.sys') else 'なし'}",
                f"  hiberfil.sys       : {'あり (高速スタートアップ / 休止状態 → Linux から 書くと 危ないよ)' if ex.get('hiberfil.sys') else 'なし'}",
                f"  ユーザー           : {', '.join(gl.get('Users/*') or []) or '-'}"]
        lines.append("🌸 [Windows の 情報]\n" + "\n".join(info) + "\n\n")
    if ex.get("Recovery/WindowsRE/Winre.wim"):
        found.append("🩹 Windows 回復環境 (WinRE)")
    if ex.get("EFI/Microsoft/Boot/BCD") or ex.get("EFI/Microsoft/Boot/bootmgfw.efi"):
        found.append("🔑 Windows Boot Manager (EFI)")
    if ex.get("bootmgr") or ex.get("BOOTMGR") or ex.get("Boot/BCD"):
        bm = pv.get("bootmgr")
        found.append("🥾 Windows BIOS 起動 (bootmgr)" + (f" {bm}" if bm else ""))
    if ex.get("ventoy"):
        found.append("🎒 Ventoy")
    if ex.get("casper") or ex.get("live") or ex.get(".disk/info"):
        found.append("💿 Live 起動の しくみ (casper / live)")
        if rd.get(".disk/info"):
            lines.append(f"🌸 [.disk/info]\n{rd['.disk/info'].strip()}\n\n")
    if ex.get("sources/install.wim") or ex.get("sources/install.esd") or ex.get("sources/install.swm"):
        found.append("📀 Windows インストールメディア")
    elif ex.get("sources/boot.wim") and (ex.get("bootmgr") or ex.get("BOOTMGR") or ex.get("EFI/Microsoft/Boot/BCD")):
        found.append("🩺 Windows 修復メディア (boot.wim)")     # 🩺 [Ver.3.4] 修復ディスク・Cute の 修復の 部屋 など
    if ex.get("System/Library/CoreServices/SystemVersion.plist"):
        found.append("🍎 macOS")
    if ex.get("DCIM"):
        found.append("📷 カメラの 写真 (DCIM)")
    if ex.get("Android"):
        found.append("🤖 Android の データ")
    if any(ex.get(p) for p in ("boot/grub/grub.cfg", "boot/grub2/grub.cfg", "grub/grub.cfg")):
        found.append("🐃 GRUB の 設定あり")
        if rd.get("boot/grub/grub.cfg"):
            menus = re.findall(r"""^\s*menuentry\s+['"]([^'"]+)['"]""", rd["boot/grub/grub.cfg"], re.M)
            if menus:
                lines.append("🌸 [GRUB の 起動メニュー (boot/grub/grub.cfg)]\n"
                             + "\n".join(f"  ▸ {m}" for m in menus) + "\n\n")
    efi_text, efi_card = efi_report(probe.get("efi") or {})
    if probe.get("efi"):
        found.append("🔑 EFI ブートファイル " + str(len(probe["efi"])) + " 個")
        lines.append("🌸 [EFI ブートファイル (アーキテクチャ・種類・署名)]\n" + efi_text + "\n")
        lines.append("  " + "\n  ".join(efi_card) + "\n\n")
    if ex.get("System Volume Information") or ex.get("$Recycle.Bin"):
        found.append("🗑️ Windows が 使った ことの ある ドライブ")
    if ex.get("lost+found") and not osr:
        found.append("📁 Linux の ファイルシステム (データ用 かも)")
    one = " / ".join(found) if found else "OS や 起動の しくみは 見つからなかったよ (データ用 かも)"
    head = f"🌸 [{label}に 入っているもの]\n  " + ("\n  ".join(found) if found else one) + "\n\n"
    return head + "".join(lines), one


# ------------------------------------------------------------------------------
# 📊 ファイルの 統計
# ------------------------------------------------------------------------------
class FileStats:
    """ファイルを 1件ずつ 足していくと、種類ごと・大きい順 などの 統計を 作るよ
    (何百万件でも 速いように、TOP だけ 覚えておく しくみ)"""

    def __init__(self, top=30):
        self.top = top
        self.ext = {}
        self.big = []
        self.new = []
        self.old = []
        self.files = self.dirs = self.links = self.others = 0
        self.bytes = 0
        self.zero = 0
        self.hidden = 0
        self.hidden_samples = []
        self.special = []
        self.elf = []
        self.pe = []
        self.magic_checked = 0
        self.deepest = (0, "")
        self.longest = (0, "")
        self.future = 0

    def add(self, kind, rel, size, mtime, mode_str, head=b""):
        rel = str(rel)
        depth = rel.count("/") + 1
        if depth > self.deepest[0]:
            self.deepest = (depth, rel)
        base = rel.rsplit("/", 1)[-1]
        if len(base) > self.longest[0]:
            self.longest = (len(base), rel)
        if base.startswith(".") and base not in (".", ".."):
            self.hidden += 1
            if len(self.hidden_samples) < 40:
                self.hidden_samples.append(rel)
        notes = []
        if len(mode_str) >= 10:
            if mode_str[3] in "sS":
                notes.append("setuid")
            if mode_str[6] in "sS":
                notes.append("setgid")
            if mode_str[8] == "w" and kind == "F":
                notes.append("全員が 書ける")
        if notes and len(self.special) < 3000:
            self.special.append(f"{mode_str}  {rel}  ({', '.join(notes)})")
        if kind == "D":
            self.dirs += 1
            return
        if kind == "L":
            self.links += 1
            return
        if kind != "F":
            self.others += 1
            return
        self.files += 1
        self.bytes += size
        if size == 0:
            self.zero += 1
        if mtime and mtime > time.time() + 86400:
            self.future += 1
        ext = base.rsplit(".", 1)[-1].lower() if "." in base.strip(".") else "(拡張子なし)"
        if len(ext) > 12:
            ext = "(長い拡張子)"
        e = self.ext.setdefault(ext, [0, 0])
        e[0] += 1
        e[1] += size
        item = (size, rel)
        if len(self.big) < self.top:
            heapq.heappush(self.big, item)
        elif item > self.big[0]:
            heapq.heapreplace(self.big, item)
        if mtime:
            item = (mtime, rel)
            if len(self.new) < self.top:
                heapq.heappush(self.new, item)
            elif item > self.new[0]:
                heapq.heapreplace(self.new, item)
            item = (-mtime, rel)
            if len(self.old) < 10:
                heapq.heappush(self.old, item)
            elif item > self.old[0]:
                heapq.heapreplace(self.old, item)
        if head:
            self.magic_checked += 1
            if head.startswith(b"\x7fELF") and len(self.elf) < 3000:
                self.elf.append(rel)
            elif head.startswith(b"MZ") and len(self.pe) < 3000:
                self.pe.append(rel)

    def merge_listing(self, rows):
        for kind, rel, size, mtime, mode in rows:
            self.add(kind, rel, size, mtime, mode)

    @staticmethod
    def _label(ext):
        return ext if ext.startswith("(") else "." + ext

    def render(self):
        o = []
        o.append(f"ファイル {self.files:,} 個 / フォルダ {self.dirs:,} 個 / リンク {self.links:,} 個 / "
                 f"そのほか {self.others:,} 個 / 合計 {get_human_size(self.bytes)}\n\n")
        o.append("📊 拡張子ごと (大きさ順 TOP 30)\n")
        o.append(f"  {jpad('拡張子', 16)} {jrjust('個数', 10)} {jrjust('大きさ', 11)}  割合\n")
        for ext, (n, b) in sorted(self.ext.items(), key=lambda x: -x[1][1])[:30]:
            o.append(f"  {jpad(self._label(ext), 16)} {n:>10,} {get_human_size(b):>11}  {human_bar(b, self.bytes, 20)}\n")
        o.append(f"  (拡張子の 種類は ぜんぶで {len(self.ext):,} 個)\n\n")
        o.append("🔢 拡張子ごと (個数順 TOP 15)\n")
        for ext, (n, b) in sorted(self.ext.items(), key=lambda x: -x[1][0])[:15]:
            o.append(f"  {jpad(self._label(ext), 16)} {n:>10,} 個  {human_bar(n, self.files, 20)}\n")
        o.append("\n🏔️ 大きい ファイル TOP 30\n")
        for size, rel in sorted(self.big, reverse=True):
            o.append(f"  {get_human_size(size):>11}  {rel}\n")
        o.append("\n🕒 最近 更新された ファイル TOP 30\n")
        for mt, rel in sorted(self.new, reverse=True):
            o.append(f"  {fmt_time(mt)}  {rel}\n")
        o.append("\n🕰️ いちばん 古い ファイル TOP 10\n")
        for mt, rel in sorted(self.old, reverse=True):
            o.append(f"  {fmt_time(-mt)}  {rel}\n")
        if self.future:
            o.append(f"\n⚠ 未来の 日付の ファイル: {self.future:,} 個 (時計が ずれた PC で 作られた かも)\n")
        o.append(f"\n📦 0 バイトの ファイル: {self.zero:,} 個\n")
        o.append(f"🙈 隠しファイル / フォルダ (. で 始まる): {self.hidden:,} 個\n")
        for s in self.hidden_samples[:20]:
            o.append(f"    {s}\n")
        o.append(f"📏 いちばん 深い 場所: {self.deepest[0]} 階層  {self.deepest[1]}\n")
        o.append(f"📛 いちばん 長い 名前: {self.longest[0]} 文字  {self.longest[1]}\n")
        o.append(f"\n🛡️ 特別な 権限 (setuid / setgid / 全員が 書ける): {len(self.special):,} 個\n")
        for s in self.special[:300]:
            o.append(f"    {s}\n")
        if self.magic_checked:
            o.append(f"\n⚙️ 実行ファイルの 中身判定 (先頭の しるしで 見たよ・{self.magic_checked:,} 個 調べた)\n")
            o.append(f"  🐧 Linux の 実行ファイル (ELF): {len(self.elf):,} 個\n")
            for s in self.elf[:100]:
                o.append(f"      {s}\n")
            o.append(f"  🪟 Windows / EFI の 実行ファイル (PE): {len(self.pe):,} 個\n")
            for s in self.pe[:100]:
                o.append(f"      {s}\n")
        else:
            o.append("\n⚙️ 実行ファイルの 中身判定は、SHA-256 を 取った 時だけ するよ\n")
        return "".join(o)


def parse_unsquashfs_listing(text, prefix="squashfs-root"):
    """unsquashfs -lls の 出力を (種類, 名前, 大きさ, 時刻, 権限) の 並びに する"""
    rows = []
    for ln in text.splitlines():
        parts = ln.split(None, 5)
        if len(parts) < 6 or len(parts[0]) != 10:
            continue
        mode, _owner, size, d, t, name = parts
        kind = {"-": "F", "d": "D", "l": "L"}.get(mode[0], "O")
        if kind == "L" and " -> " in name:
            name = name.split(" -> ", 1)[0]
        if name.startswith(prefix):
            name = name[len(prefix):].lstrip("/")
        if not name:
            continue
        try:
            sz = int(size) if size.isdigit() else 0
        except ValueError:
            sz = 0
        try:
            mt = datetime.strptime(f"{d} {t}", "%Y-%m-%d %H:%M").timestamp()
        except ValueError:
            mt = 0
        rows.append((kind, name, sz, mt, mode))
    return rows


# ------------------------------------------------------------------------------
# 🌐 HTML 版 レポート (ログの 見出しから 目次を 作り、検索も できる)
# ------------------------------------------------------------------------------
# ==============================================================================
# 🗺️🏅 [Ver.3.0] 図解 と 合格の 評価 (ご本人 2026-12-09)
#   ・図解: 🗺️ 部屋の 並び (大きさの 帯) / 🥾 起動の 流れ / 📖 ツールの 使い方
#   ・合格の 評価: ✅ 合格 / ⚠️ 注意 / ❌ 不合格
#       OS (Linux・Windows) が 入って いる デバイス → 起動の 基準 (起動 できる 形か)
#       入って いない デバイス (データ用・空っぽ) → デバイスの 状態 だけの 基準
#   ・合格表: <ログの 場所>/合格表.txt に 1 行ずつ たまる
# ==============================================================================
LAST_LAYOUT = {}       # layout_report が 読んだ 形 (図解と 合格の 評価で 使う)
DIAGRAMS = {}          # ログの 場所 → html で 描く 図の データ
PASS_TABLE_NAME = "合格表.txt"

USAGE_DIAGRAM = """\
📖 図解: この ツールの 使い方
  ┌───────────────┐
  │ 🎀 メニュー   │
  └──────┬────────┘
         ├─[1] 💿 ISO ────────→ 展開・起動の しくみ・中の OS・squashfs・wim ─┐
         ├─[2] 💽 ディスク/USB → 健康・部屋の 並び・中の OS・🏅 合格の 評価 ─┤
         ├─[3] 📦 圧縮ファイル → 中の 中まで 開いて 一覧 ─────────────────┤
         ├─[4] 📦 .deb ────────→ 中身・スクリプト (動かさない) ─────────────┤
         └─[5] 🩺 この パソコン → 起動・apt・画面の 困った を 集める ────────┤
                                                                            ▼
  📝 ログの 場所 (設定で 決める・.log と .html は 同じ 場所)
     ├─ sda/ ・ sdb/ ・ nvme0n1/ … [2] は デバイスごとに フォルダー
     ├─ ISO/ ・ 圧縮ファイル/ ・ deb/ ・ このパソコン/
     └─ 合格表.txt  ([2] の 🏅 合格の 評価が 1 行ずつ たまる)
  🔒 調べる 物には 書きこまない (読む だけ)
"""


def log_kind_dir(log_dir, sub):
    """📁 [Ver.3.0] ログの 場所の 下に 種類・デバイスごとの フォルダー"""
    d = Path(log_dir) / sanitize_name(sub)
    try:
        d.mkdir(parents=True, exist_ok=True)
        if os.access(d, os.W_OK | os.X_OK):
            return d
    except OSError:
        pass
    return Path(log_dir)


def _int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


def disk_rooms(disk, results):
    """🗺️ ディスクの 部屋 (パーティション) を 始まりの 順に。えらばなかった 部屋も 入れる (図解は いつも 全体)"""
    by_path = {r["entry"]["path"]: r for r in results}
    rooms = []
    node = None
    for dev in read_lsblk() or []:
        if dev.get("name") == disk["name"]:
            node = dev
            break
    kids = []
    if node:
        flat = []
        flatten_nodes(node, 1, flat)
        kids = [e for e in flat if e["type"] == "part"]
    lay_parts = {p["start"] * LAST_LAYOUT.get("ss", 512): p for p in LAST_LAYOUT.get("parts", [])}
    for e in kids:
        start = _int(_sys_read(f"/sys/class/block/{e['name']}/start")) * 512
        size = _int(e["size"])
        r = by_path.get(e["path"]) or {}
        probe = r.get("probe") or {}
        lp = lay_parts.get(start) or {}
        rooms.append({"name": e["name"], "path": e["path"], "no": _int(_sys_read(f"/sys/class/block/{e['name']}/partition")),
                      "start": start, "size": size, "fstype": e["fstype"], "label": e["label"], "uuid": e["uuid"],
                      "desc": lp.get("desc", ""), "os": r.get("os_one", ""), "probe": probe, "result": r})
    if not rooms and disk.get("nodes"):
        e = disk["nodes"][0]          # 部屋なしで ディスクに 直接 (ISO を 書いた USB など)
        r = by_path.get(e["path"]) or {}
        rooms.append({"name": e["name"], "path": e["path"], "no": 0, "start": 0, "size": _int(disk["size"]),
                      "fstype": e["fstype"], "label": e["label"], "uuid": e["uuid"], "desc": "部屋なし (ディスク全体)",
                      "os": r.get("os_one", ""), "probe": r.get("probe") or {}, "result": r})
    rooms.sort(key=lambda x: (x["start"], x["no"]))
    return rooms


def room_kind(rm):
    """部屋の 短い 名前と 色の 種類"""
    d, fs, lab, os_ = rm["desc"], (rm["fstype"] or "").lower(), rm["label"], rm["os"]
    if "EFI" in d or ("vfat" == fs and any(k.upper().startswith("EFI/") for k in (rm["probe"].get("efi") or {}))):
        return "EFI", "efi"
    if "BIOS ブート" in d:
        return "BIOS 起動", "boot"
    if "🪟" in os_:
        return "Windows", "win"
    if "🐧" in os_:
        return "Linux", "linux"
    if "回復" in d:
        return "回復", "win"
    if "MSR" in d:
        return "MSR", "boot"
    if fs == "swap" or "スワップ" in d:
        return "swap", "swap"
    if lab.upper() == "CUTE_RESCUE":
        return "CUTE_RESCUE", "rescue"
    if "Live" in os_ or "Ventoy" in os_ or "インストールメディア" in os_ or "修復メディア" in os_:
        return "起動 USB", "live"
    if fs:
        return lab or fs, "data"
    return d or "?", "other"


def disk_segments(disk, rooms):
    """帯の 部品 (部屋・拡張・すき間) を 始まりの 順に"""
    total = _int(disk["size"]) or 1
    segs, pos = [], 0
    ext = [(s * LAST_LAYOUT.get("ss", 512), c * LAST_LAYOUT.get("ss", 512)) for s, c in LAST_LAYOUT.get("ext", [])]
    for rm in rooms:
        if rm["start"] - pos >= max(64 * 1024 * 1024, total // 100):
            segs.append({"kind": "free", "label": "すき間", "start": pos, "size": rm["start"] - pos, "no": None})
        k, cls = room_kind(rm)
        inext = any(a <= rm["start"] < a + c for a, c in ext)
        segs.append({"kind": cls, "label": k, "start": rm["start"], "size": rm["size"], "no": rm["no"],
                     "room": rm, "inext": inext})
        pos = max(pos, rm["start"] + rm["size"])
    if total - pos >= max(64 * 1024 * 1024, total // 100):
        segs.append({"kind": "free", "label": "すき間", "start": pos, "size": total - pos, "no": None})
    return segs


def diagram_rooms_text(disk, segs):
    total = _int(disk["size"]) or 1
    width = 60
    bar = ""
    marks = "123456789abcdefghijklmnopqrstuvwxyz"
    for s in segs:
        w = max(1, round(s["size"] / total * width))
        ch = "." if s["kind"] == "free" else (marks[s["no"] - 1] if s.get("no") and 0 < s["no"] <= len(marks) else "#")
        bar += ch * w
    out = [f"🗺️ 図解: 部屋の 並び  {disk['path']}  {LAST_LAYOUT.get('scheme', '?')}  {get_human_size(total)}",
           f"  |{bar}|",
           "   (数字 = 部屋の 番号・. = すき間・左が ディスクの 始まり)"]
    ext = LAST_LAYOUT.get("ext", [])
    shown_ext = False
    for s in segs:
        if s["kind"] == "free":
            out.append(f"  ……   {jpad('すき間', 14)} {get_human_size(s['size']):>9}   (どの 部屋にも 入って いない)")
            continue
        rm = s["room"]
        if s.get("inext") and not shown_ext and ext:
            ss = LAST_LAYOUT.get("ss", 512)
            out.append(f"  [拡張] 入れ物  {get_human_size(ext[0][1] * ss):>9}   (MBR の 4 つの 枠を こえる ための 入れ物・中に 論理の 部屋)")
            shown_ext = True
        lead = "    └" if s.get("inext") else "  "
        lab = f"「{rm['label']}」" if rm["label"] else ""
        out.append(f"{lead}[{rm['no'] or '-'}] {jpad(s['label'], 14)} {get_human_size(rm['size']):>9}   "
                   f"{rm['fstype'] or '-'} {lab}  {rm['os'] or ''}".rstrip())
    return "\n".join(out) + "\n"


def _efi_find(probe, *names):
    """EFI ファイルの 一覧から 名前で さがす (大文字 小文字 気にしない)"""
    efi = probe.get("efi") or {}
    low = {k.lower(): k for k in efi}
    hit = []
    for n in names:
        hit += [low[k] for k in low if k.endswith(n.lower())]
    return hit


def boot_and_pass(disk, results, extra, status):
    """🥾 起動の 流れ と 🏅 合格の 評価。戻り値: dict"""
    rooms = disk_rooms(disk, results)
    segs = disk_segments(disk, rooms)
    scheme = LAST_LAYOUT.get("scheme", "?")
    bcode = LAST_LAYOUT.get("boot_code", "")
    items = []          # (✅/⚠️/❌/❓, 文)

    # ---- デバイスの 状態 (いつも) ----
    hc = (extra.get("health_card") or ["❓"])[0]
    hmark = "❌" if "❌" in hc else "⚠️" if "⚠" in hc else "✅" if "✅" in hc else "❓"
    items.append((hmark, "健康 (SMART): " + re.sub(r"^(✅|⚠️?|❌|❓)\s*", "", hc.replace("💗 健康: ", ""))
                  + ("  (取れない 時は 合否に 入れない)" if hmark == "❓" else "")))
    if scheme.startswith("なし") and not rooms:
        items.append(("⚠️", "部屋の 表が 無い (空っぽ・まだ 何も 入って いない)"))
    else:
        items.append(("✅", f"部屋の 表: {scheme}・部屋 {len(rooms)} 個"))
    g = LAST_LAYOUT.get("gpt") or {}
    if g:
        if not g.get("crc_ok"):
            items.append(("❌", "GPT の 見出しが こわれて いる (CRC が 合わない)"))
        if g.get("ent_crc_ok") is False:
            items.append(("❌", "GPT の 部屋の 一覧が こわれて いる (CRC が 合わない)"))
        if not g.get("backup_ok"):
            items.append(("⚠️", "予備の GPT が 見つからない (ディスクの 最後)"))
    if LAST_LAYOUT.get("bad_align"):
        items.append(("⚠️", f"境界が ずれた 部屋 {LAST_LAYOUT['bad_align']} 個 (遅く なる ことが ある)"))
    for r in results:
        for c in r.get("card", []):
            if c.startswith(("⚠", "❌")):
                items.append(("❌" if c.startswith("❌") else "⚠️", c.lstrip("⚠❌️ ")))
        if r.get("error"):
            items.append(("⚠️", f"{r['entry']['name']} は 調べられなかった"))
        u = r.get("usage")
        fs0 = str((r.get("entry") or {}).get("fstype") or r.get("fstype") or "").lower()
        if fs0 in ("iso9660", "udf", "squashfs", "erofs"):     # 📀 [Ver.3.4] 読む だけの 形は いつも 100% (⚠️ に しない)
            u = None
        if u and u["total"] and u["used"] / u["total"] >= 0.95:
            items.append(("⚠️", f"{r['entry']['name']} が ほぼ いっぱい ({u['used'] * 100 // u['total']}%)"))
    if not status.startswith("完了"):
        items.append(("⚠️", f"とちゅうまで: {status}"))

    # ---- 中の OS ----
    esp = [rm for rm in rooms if room_kind(rm)[1] == "efi"]
    esp_probe = {}
    for rm in esp:
        esp_probe.setdefault("efi", {}).update(rm["probe"].get("efi") or {})
    all_ex = {}
    for rm in rooms:
        for k, v in (rm["probe"].get("exists") or {}).items():
            all_ex[k] = all_ex.get(k) or v
    linux = [rm for rm in rooms if "🐧" in rm["os"]]
    wins = [rm for rm in rooms if "🪟" in rm["os"]]
    lives = [rm for rm in rooms if any(k in rm["os"] for k in ("Live 起動", "Ventoy", "インストールメディア", "修復メディア"))]
    has_os = bool(linux or wins or lives)
    flows, boot_items = [], []
    uefi_any = bios_any = False

    def efi_names(rel_list):
        return "・".join(sorted({r.split("/")[-1] for r in rel_list})[:4])

    for rm in linux:
        pr = rm["probe"]
        gl, rd = pr.get("glob") or {}, pr.get("read") or {}
        nm = rm["os"].split(" / ")[0]
        kern = (gl.get("boot/vmlinuz-*") or []) + [x for o in rooms for x in ((o["probe"].get("glob") or {}).get("vmlinuz-*") or [])]
        initrd = (gl.get("boot/initrd.img-*") or []) + [x for o in rooms for x in ((o["probe"].get("glob") or {}).get("initrd.img-*") or [])]
        boot_items.append(("✅" if kern else "❌", f"{nm} ({rm['name']}): カーネル " + (f"{len(kern)} 個" if kern else "が 無い")))
        boot_items.append(("✅" if initrd else "❌", f"{nm} ({rm['name']}): 起動用データ (initrd) " + (f"{len(initrd)} 個" if initrd else "が 無い")))
        cfg = any((o["probe"].get("exists") or {}).get(p) for o in rooms for p in ("boot/grub/grub.cfg", "grub/grub.cfg", "boot/grub2/grub.cfg"))
        boot_items.append(("✅" if cfg else "❌", f"{nm} ({rm['name']}): GRUB の 起動メニュー (grub.cfg) " + ("あり" if cfg else "が 無い")))
        fst = rd.get("etc/fstab") or ""
        m = re.search(r"^\s*UUID=([0-9A-Fa-f-]+)\s+/\s", fst, re.M)
        if m:
            here = m.group(1).lower() in ({x["uuid"].lower() for x in rooms if x["uuid"]}
                                          | {r["entry"]["uuid"].lower() for r in results if r["entry"].get("uuid")})
            boot_items.append(("✅" if here else "⚠️", f"{nm} ({rm['name']}): fstab の / (UUID {m.group(1)[:13]}…) "
                               + ("は この ディスクに ある" if here else "が この ディスクに 無い (ほかの ディスク かも)")))
        shim = _efi_find(esp_probe, "shimx64.efi", "grubx64.efi", "bootx64.efi")
        uefi_ok = bool(esp and shim and kern)
        if scheme.startswith("GPT"):
            bios_ok = "GRUB" in bcode and any(room_kind(o)[1] == "boot" and "BIOS" in room_kind(o)[0] for o in rooms) and bool(kern)
        else:
            bios_ok = "GRUB" in bcode and bool(kern)
        uefi_any |= uefi_ok
        bios_any |= bios_ok
        e_no = esp[0]["no"] if esp else "-"
        flows.append(f"  UEFI の PC: 電源 → UEFI → EFI の 部屋 [{e_no}] ({efi_names(shim) or '起動の 係が 無い'}) → GRUB → {nm} [{rm['no'] or '-'}]  "
                     + ("✅" if uefi_ok else "❌"))
        flows.append(f"  BIOS の PC: 電源 → BIOS → ディスクの 先頭 (MBR: {bcode or '?'}) → GRUB → {nm} [{rm['no'] or '-'}]  "
                     + ("✅" if bios_ok else "❌"))
    for rm in wins:
        nm = rm["os"].split(" / ")[0]
        bmg = _efi_find(esp_probe, "microsoft/boot/bootmgfw.efi")
        bcd = all_ex.get("EFI/Microsoft/Boot/BCD")
        uefi_ok = bool(esp and bmg and bcd)
        bios_ok = scheme.startswith("MBR") and (all_ex.get("bootmgr") or all_ex.get("BOOTMGR")) and all_ex.get("Boot/BCD") \
            and any(k in bcode for k in ("Windows", "BOOTMGR", "GRUB"))
        bios_ok = bool(bios_ok)
        uefi_any |= uefi_ok
        bios_any |= bios_ok
        boot_items.append(("✅", f"{nm} ({rm['name']}): Windows の 本体 (ntoskrnl.exe) あり"))
        if (rm["probe"].get("exists") or {}).get("hiberfil.sys"):
            boot_items.append(("⚠️", f"{nm} ({rm['name']}): 休止 / 高速スタートアップ の まま (Linux から 書くと 危ない)"))
        e_no = esp[0]["no"] if esp else "-"
        flows.append(f"  UEFI の PC: 電源 → UEFI → EFI の 部屋 [{e_no}] (bootmgfw.efi・BCD {'あり' if bcd else 'なし'}) → {nm} [{rm['no'] or '-'}]  "
                     + ("✅" if uefi_ok else "❌"))
        flows.append(f"  BIOS の PC: 電源 → BIOS → ディスクの 先頭 (MBR: {bcode or '?'}) → bootmgr → {nm} [{rm['no'] or '-'}]  "
                     + ("✅" if bios_ok else "❌"))
    if wins:                                         # 🥾 [Ver.3.1] BCD の いつもの 起動先
        look = part_lookup()
        wpaths = {rm["path"]: rm for rm in wins}
        for rm0 in rooms:
            for b in ((rm0.get("result") or {}).get("windeep") or {}).get("bcd") or []:
                objs = {o["id"]: o for o in b.get("objects") or []}
                bm = next((o for o in objs.values() if o["type"].startswith("bootmgr")), None)
                de = objs.get((bm or {}).get("default", "")) or {}
                dev = de.get("osdev") or de.get("dev")
                if not bm or not dev or dev.get("kind") not in ("gpt", "mbr"):
                    continue
                p, txt = dev_where(dev, look)
                where = f"{b['file']} ({rm0['name']})"
                if p in wpaths:
                    boot_items.append(("✅", f"BCD {where} の いつもの 起動先 → {de.get('desc') or 'Windows'} ({os.path.basename(p)})"))
                elif p:
                    boot_items.append(("⚠️", f"BCD {where} の いつもの 起動先は {p} (この ディスクの Windows では ない)"))
                else:
                    boot_items.append(("⚠️", f"BCD {where} の いつもの 起動先が 見つからない ({txt})"))
    for rm in lives:
        # 🥾 [Ver.3.4] 名前は Live の 印を 先に (CUTE_RESCUE は Windows の 起動係も 入って いて、前は「Windows Boot Manager」と 出て いた)
        parts = rm["os"].split(" / ")
        nm = next((x for x in parts if any(k in x for k in ("Live 起動", "Ventoy", "インストールメディア", "修復メディア"))), parts[0])
        if nm.count("(") > nm.count(")"):            # 「(casper / live)」の 途中で 切れた 時は かっこを 外す
            nm = nm.rsplit(" (", 1)[0]
        if any("Windows Boot Manager" in x or "bootmgr" in x for x in parts) and nm != parts[0]:
            nm += " ＋ 🪟 Windows の 起動係"
        bx = _efi_find(rm["probe"], "boot/bootx64.efi") or _efi_find(esp_probe, "boot/bootx64.efi")
        gx = _efi_find(rm["probe"], "boot/grubx64.efi") or _efi_find(esp_probe, "boot/grubx64.efi")
        uefi_ok = bool(bx)
        bios_ok = any(k in bcode for k in ("ISOLINUX", "SYSLINUX", "GRUB", "Ventoy", "BOOTMGR", "Rufus"))
        uefi_any |= uefi_ok
        bios_any |= bios_ok
        flows.append(f"  UEFI の PC: 電源 → UEFI → EFI/BOOT/BOOTX64.EFI{' → GRUB' if gx else ''} → {nm} [{rm['no'] or '-'}]  " + ("✅" if uefi_ok else "❌"))
        flows.append(f"  BIOS の PC: 電源 → BIOS → ディスクの 先頭 ({bcode or '?'}) → {nm} [{rm['no'] or '-'}]  " + ("✅" if bios_ok else "❌"))
    if has_os:
        boot_items.insert(0, ("✅" if (uefi_any or bios_any) else "❌",
                              "起動 できる 形: " + " / ".join([("UEFI ✅" if uefi_any else "UEFI ❌"), ("BIOS ✅" if bios_any else "BIOS ❌")])
                              + ("" if (uefi_any or bios_any) else " → どちらからも 起動 できない")))
        # 片方 だけの 時は ❌ に しない (UEFI だけ・BIOS だけ の 作りは ふつう)
        boot_items = [(m, t) for m, t in boot_items]
        basis = "起動の 基準 (OS が 入って いる)"
        items_all = items + boot_items
    else:
        flows.append("  (OS が 入って いないので 起動は しない デバイス・データ用)")
        basis = "デバイスの 状態 だけ (OS が 入って いない)"
        items_all = items
    marks = [m for m, _ in items_all if m != "❓"]
    verdict = "❌" if "❌" in marks else "⚠️" if "⚠️" in marks else "✅"
    word = {"✅": "合格", "⚠️": "注意 (動くけど 気に なる 所が ある)", "❌": "不合格"}[verdict]
    what = " / ".join(sorted({room_kind(rm)[0] for rm in linux + wins + lives})) or "データ用"
    return {"rooms": rooms, "segs": segs, "flows": flows, "items": items_all, "verdict": verdict, "word": word,
            "basis": basis, "has_os": has_os, "what": what, "uefi": uefi_any, "bios": bios_any}



# 💬 [Ver.3.1] 合格 しなかった 時の 直し方の ヒント (ご本人: 「AI に 相談して user が 直す」「CUTE_RESCUE も」)
FIX_HINTS = [
    ("健康", "ディスクが 弱って いる かも。直す 前に、大事な データを 先に バックアップしてね"),
    ("GPT の", "GPT は ディスクの 最後に 予備が あるので、そこから 直せる ことが 多いよ"),
    ("予備の GPT", "予備の GPT は、ディスクの 大きさを 変えた 後などに 消える ことが あるよ"),
    ("高速スタートアップ", "Windows を 起動して、電源の 設定で 高速スタートアップを OFF に して、シャットダウンしてね"),
    ("休止", "Windows を 起動して、電源の 設定で 高速スタートアップを OFF に して、シャットダウンしてね"),
    ("カーネル", "Live USB から 起動して、中に 入って (chroot) カーネルを 入れ直すと 直る ことが 多いよ"),
    ("initrd", "Live USB から 起動して、中に 入って (chroot) update-initramfs で 作り直すと 直る ことが 多いよ"),
    ("grub.cfg", "Live USB から 起動して、中に 入って (chroot) update-grub で 作り直すと 直る ことが 多いよ"),
    ("起動 できる 形", "起動の 係 (GRUB や bootmgr) を 入れ直すと 直る ことが 多いよ"),
    ("いっぱい", "いらない ファイルを 消して、空きを 作ってね"),
    ("境界", "動くので、このままでも 大丈夫。気に なる 時だけ 作り直してね"),
    ("調べられなかった", "読めなかった 部屋は、こわれて いるか、暗号化 などで 開けなかった かも"),
    ("こわれ", "ファイルシステムの 確かめ (fsck / chkdsk) で 直る ことが 多いよ"),
]


def fix_advice(ev):
    """⚠️ / ❌ の 時 だけ、直し方の ヒントを 返す (✅ の 時は 空っぽ)"""
    if ev.get("verdict") == "✅":
        return []
    out = ["💬 直し方の ヒント (自分でも 直せる ことが 多いよ)"]
    seen = set()
    for m, t in ev.get("items") or []:
        if m not in ("⚠️", "❌"):
            continue
        for key, hint in FIX_HINTS:
            if key in t and hint not in seen:
                seen.add(hint)
                out.append(f"   {m} {t[:60]}{'…' if len(t) > 60 else ''}\n      → {hint}")
                break
    out += ["",
            "   1. この ログ (.log か .html) を AI (Claude など) に 見せて「直し方を 教えて」と 相談してね",
            "      ログに パスワードは 入って いないよ。ユーザー名や ファイルの 名前は 入って いるので、",
            "      気に なる 所は 消してから 見せてね",
            "   2. 直す 前に、大事な データは 先に バックアップしてね",
            "   3. 起動 しない 時は、CUTE_RESCUE (修復セット) から 起動すると、直す 道具が そろって いるよ 🩹"]
    return out


def pass_text(disk, ev):
    out = [f"🏅 合格の 評価: {ev['verdict']} {ev['word']}",
           f"   基準: {ev['basis']}",
           f"   デバイス: {disk['path']}  {disk.get('model') or ''}  {get_human_size(_int(disk['size']))}  中身: {ev['what']}", ""]
    for m, t in ev["items"]:
        out.append(f"   {m} {t}")
    out += ["", f"   ✅ {sum(1 for m, _ in ev['items'] if m == '✅')} 個 / ⚠️ {sum(1 for m, _ in ev['items'] if m == '⚠️')} 個 / "
                f"❌ {sum(1 for m, _ in ev['items'] if m == '❌')} 個", ""]
    out.append("🥾 図解: 起動の 流れ")
    out += ev["flows"]
    adv = fix_advice(ev)                             # 💬 [Ver.3.1] 合格 しなかった 時の 直し方
    if adv:
        out += [""] + adv
    return "\n".join(out) + "\n"


def write_pass_row(log_dir_root, disk, ev, log_file):
    """📋 合格表 (たまって いく 1 行)"""
    f = Path(log_dir_root) / PASS_TABLE_NAME
    try:
        new = not f.exists()
        with f.open("a", encoding="utf-8") as w:
            if new:
                w.write("日時 | デバイス | モデル | 大きさ | 形 | 中身 | 基準 | UEFI | BIOS | 結果 | ⚠️ | ❌ | ログ\n")
            nw = sum(1 for m, _ in ev["items"] if m == "⚠️")
            nb = sum(1 for m, _ in ev["items"] if m == "❌")
            w.write(" | ".join([datetime.now().strftime("%Y-%m-%d %H:%M"), disk["path"], (disk.get("model") or "-").strip(),
                                get_human_size(_int(disk["size"])), LAST_LAYOUT.get("scheme", "?"), ev["what"],
                                "起動" if ev["has_os"] else "状態", ("✅" if ev["uefi"] else "❌") if ev["has_os"] else "-",
                                ("✅" if ev["bios"] else "❌") if ev["has_os"] else "-", ev["verdict"], str(nw), str(nb),
                                f"{log_file.parent.name}/{log_file.name}"]) + "\n")
        return f
    except OSError:
        return None


def pass_table_text(log_dir_root, this_log=None, n=30):
    """📋 [Ver.3.2] ログの 中に 入れる 合格表 (これまでの 結果・新しい 方が 下・★ が 今回)"""
    f = Path(log_dir_root) / PASS_TABLE_NAME
    try:
        rows = f.read_text(encoding="utf-8").splitlines()
    except OSError:
        return ""
    if len(rows) < 2:
        return ""
    head, body = rows[0], rows[1:]
    mark = f"{this_log.parent.name}/{this_log.name}" if this_log else None
    out = [f"📋 合格表 (これまでの 結果・新しい 方が 下・★ が 今回・全部 {len(body)} 行)  {f}", "   " + head]
    if len(body) > n:
        out.append(f"   … (古い {len(body) - n} 行は {PASS_TABLE_NAME} を 見てね)")
    for r in body[-n:]:
        out.append(("★ " if mark and r.rstrip().endswith(mark) else "   ") + r)
    return "\n".join(out) + "\n"


def diagram_html(d):
    """🗺️ html の 図 (帯・部屋の 表・起動の 流れ・合格の 評価)"""
    e = htmlmod.escape
    total = sum(s["size"] for s in d["segs"]) or 1
    bar = "".join(
        f'<div class="seg k-{s["kind"]}{" inext" if s.get("inext") else ""}" style="flex:{max(s["size"] / total, 0.012):.4f}" '
        f'title="{e(s["label"])} {e(get_human_size(s["size"]))}"><b>{e(str(s["no"] or ""))}</b><span>{e(s["label"])}</span></div>'
        for s in d["segs"])
    rows = "".join(
        f'<tr><td>{e(str(s["no"] or "…"))}</td><td><i class="dot k-{s["kind"]}"></i>{e(s["label"])}'
        f'{" <small>(拡張の 中)</small>" if s.get("inext") else ""}</td><td>{e(get_human_size(s["size"]))}</td>'
        f'<td>{e((s.get("room") or {}).get("fstype") or "-")}</td><td>{e((s.get("room") or {}).get("label") or "")}</td>'
        f'<td>{e((s.get("room") or {}).get("os") or "")}</td></tr>' for s in d["segs"])
    cls = {"✅": "good", "⚠️": "warn", "❌": "bad"}.get(d["verdict"], "")
    items = "".join(f'<li class="{ {"✅": "good", "⚠️": "warn", "❌": "bad"}.get(m, "")}">{e(m)} {e(t)}</li>' for m, t in d["items"])
    flows = "".join(f'<div class="flow">{"".join("<span>" + e(x.strip()) + "</span>" for x in f.split("→"))}</div>' for f in d["flows"])
    return (f'<section class="dia"><h2>🗺️ {e(d["title"])}</h2>'
            f'<div class="badge {cls}">🏅 {e(d["verdict"])} {e(d["word"])}<small>{e(d["basis"])}</small></div>'
            f'<div class="bar">{bar}</div><table class="rooms"><tr><th>番号</th><th>部屋</th><th>大きさ</th><th>形</th>'
            f'<th>名前</th><th>中身</th></tr>{rows}</table><h3>🥾 起動の 流れ</h3>{flows}'
            f'<h3>🏅 合格の 評価の 中身</h3><ul class="pass">{items}</ul>'
            + (f'<h3>💬 直し方の ヒント</h3><pre class="fix">{e(chr(10).join(fix_advice(d)[1:]))}</pre>' if fix_advice(d) else "")
            + '</section>')


HTML_MAX_LINES = 60000


def HTML_HINT():
    """🌐 [Ver.3.3] ログの 頭の html の 案内 (html を 作らない 時は 空行 だけ)"""
    return ("  同じ 名前の .html を ブラウザで 開くと、目次と 検索つきで 見やすいよ ♡\n\n"
            if load_settings()["html"] else "  (html は 作らない 設定だよ・設定で「はい」に できるよ)\n\n")


def write_html_report(log_file):
    if not load_settings()["html"]:                 # 🌐 [Ver.3.3] 設定で html を 作らない (.log だけ)
        return None
    try:
        text = log_file.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    pal = PALETTES[load_palette()]
    lines = text.splitlines()
    rule1 = re.compile(r"^={40,}$")
    rule2 = re.compile(r"^#{40,}$")
    sections = []
    cur = [1, "はじめに", []]
    i = 0
    while i < len(lines):
        ln = lines[i]
        hit = False
        for lvl, rule in ((1, rule1), (2, rule2)):
            if rule.match(ln) and i + 2 < len(lines) and rule.match(lines[i + 2]):
                sections.append(cur)
                cur = [lvl, lines[i + 1].strip(), []]
                i += 3
                hit = True
                break
        if not hit:
            cur[2].append(ln)
            i += 1
    sections.append(cur)

    def line_html(s):
        e = htmlmod.escape(s)
        if any(m in s for m in ("❌", "✗", "💔", "FAILED")):
            return f'<span class="bad">{e}</span>'
        if any(m in s for m in ("⚠", "❓", "🥺")):
            return f'<span class="warn">{e}</span>'
        if any(m in s for m in ("✅", "✓")):
            return f'<span class="good">{e}</span>'
        if s.startswith("🌸 [") or s.startswith("  🌸 ["):
            return f'<span class="sub">{e}</span>'
        return e

    toc, body = [], []
    for n, (lvl, title, sl) in enumerate(sections):
        if not sl and n == 0:
            continue
        sid = f"s{n}"
        toc.append(f'<li class="l{lvl}"><a href="#{sid}">{htmlmod.escape(title)}</a></li>')
        cut = len(sl) > HTML_MAX_LINES
        shown = sl[:HTML_MAX_LINES]
        is_open = "" if len(sl) > 3000 else " open"
        note = (f'<p class="note">✂ 長いので はじめの {HTML_MAX_LINES:,} 行 だけ 表示 '
                f'(のこり {len(sl) - HTML_MAX_LINES:,} 行は .log を 見てね)</p>') if cut else ""
        big = f'<span class="cnt">{len(sl):,} 行</span>' if len(sl) > 3000 else ""
        body.append(f'<details id="{sid}" class="l{lvl}"{is_open}><summary>{htmlmod.escape(title)} {big}</summary>'
                    f'{note}<pre>{chr(10).join(line_html(x) for x in shown)}</pre></details>')

    css = f"""
*{{font-weight:normal !important;box-sizing:border-box}}
body{{margin:0;background:{pal['bg']};color:#1e1226;font-family:'Noto Sans CJK JP','Noto Sans JP',sans-serif}}
header{{background:{pal['header']};padding:18px 26px;border-bottom:3px solid {pal['accent_dark']}}}
header h1{{margin:0;font-size:22px}} header p{{margin:4px 0 0;color:#5b4a66}}
.wrap{{display:flex;gap:18px;padding:18px}}
nav{{position:sticky;top:10px;align-self:flex-start;width:300px;max-height:92vh;overflow:auto;
background:#fff;border:2px solid {pal['border']};border-radius:16px;padding:12px}}
nav ul{{list-style:none;margin:0;padding:0}} nav li{{margin:3px 0}} nav li.l2{{margin-left:16px;font-size:13px}}
nav a{{color:#4a3557;text-decoration:none}} nav a:hover{{background:{pal['hover']};border-radius:8px}}
main{{flex:1;min-width:0}}
#q{{width:100%;padding:10px 14px;font-size:15px;border:2px solid {pal['accent_dark']};border-radius:14px;margin-bottom:6px}}
#hint{{font-size:13px;color:#7a6a85;margin:0 0 12px}}
details{{background:#fff;border:2px solid {pal['border']};border-radius:16px;margin:0 0 14px;overflow:hidden}}
details.l2{{margin-left:22px;border-style:dashed}}
summary{{cursor:pointer;padding:10px 16px;background:{pal['soft']};font-size:16px}}
summary:hover{{background:{pal['hover']}}}
pre{{margin:0;padding:12px 16px;overflow:auto;font-family:'Noto Sans Mono CJK JP',monospace;font-size:13px;line-height:1.5;white-space:pre}}
.bad{{background:#ffe0e6}} .warn{{background:#fff6d6}} .good{{background:#e6fbef}} .sub{{color:#9a4f7c}}
.cnt{{font-size:12px;color:#8a7a95;margin-left:8px}} .note{{margin:8px 16px;color:#9a6a20}}
mark{{background:{pal['accent']}}}
footer{{text-align:center;padding:18px;color:#7a6a85}}
.dia{{background:#fff;border:2px solid {pal['accent_dark']};border-radius:16px;padding:14px 18px;margin:0 0 16px}}
.dia h2{{margin:0 0 8px;font-size:18px}} .dia h3{{margin:14px 0 6px;font-size:15px}}
.badge{{display:inline-block;padding:8px 16px;border-radius:14px;font-size:18px;margin-bottom:10px}}
.badge small{{display:block;font-size:12px;color:#5b4a66}}
.badge.good{{background:#d8f7e6}} .badge.warn{{background:#fff1c4}} .badge.bad{{background:#ffd6de}}
.bar{{display:flex;height:58px;border:2px solid #8a7a95;border-radius:10px;overflow:hidden;margin:6px 0 10px}}
.seg{{min-width:22px;padding:4px;border-right:1px solid #fff;overflow:hidden;white-space:nowrap;font-size:12px;color:#1e1226}}
.seg b{{display:block;font-size:14px}} .seg.inext{{border-top:6px solid #8a6aa8}}
.k-efi{{background:#ffd08a}} .k-boot{{background:#e0c8a8}} .k-linux{{background:#9fe3b8}} .k-win{{background:#9cc8ff}}
.k-data{{background:#d6c8f5}} .k-rescue{{background:#ffb3c8}} .k-swap{{background:#d0d0d0}} .k-live{{background:#ffe08a}}
.k-free{{background:repeating-linear-gradient(45deg,#fff,#fff 6px,#eee 6px,#eee 12px);color:#888}} .k-other{{background:#eee}}
.dot{{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px;vertical-align:middle}}
table.rooms{{border-collapse:collapse;font-size:13px;width:100%}} table.rooms td,table.rooms th{{border-bottom:1px solid #eee;padding:3px 8px;text-align:left}}
.flow{{margin:4px 0;font-size:13px}} .flow span{{display:inline-block;background:{pal['soft']};border-radius:10px;padding:3px 10px;margin:2px}}
.flow span+span:before{{content:"→ ";color:#9a4f7c}}
ul.pass{{list-style:none;padding:0;margin:0;font-size:14px}} ul.pass li{{padding:2px 8px;border-radius:8px;margin:2px 0}}
ul.pass li.good{{background:#e6fbef}} ul.pass li.warn{{background:#fff6d6}} ul.pass li.bad{{background:#ffe0e6}}
pre.fix{{white-space:pre-wrap;background:#f3f0ff;border-radius:10px;padding:10px;font-size:13px}}
"""
    js = r"""
const pres=[...document.querySelectorAll('pre')];
pres.forEach(p=>{p._h=p.innerHTML;p._l=p.textContent.split('\n');});
const esc=s=>s.replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
let tm=null;
document.getElementById('q').addEventListener('input',ev=>{clearTimeout(tm);tm=setTimeout(()=>{
 const q=ev.target.value.trim().toLowerCase();let total=0;
 pres.forEach(p=>{const d=p.closest('details');
  if(!q){p.innerHTML=p._h;d.style.display='';return;}
  const hit=p._l.filter(l=>l.toLowerCase().includes(q));total+=hit.length;
  if(!hit.length){d.style.display='none';return;}
  d.style.display='';d.open=true;
  p.innerHTML=hit.slice(0,5000).map(l=>{const e=esc(l);const i=e.toLowerCase().indexOf(esc(q));
   return i<0?e:e.slice(0,i)+'<mark>'+e.slice(i,i+esc(q).length)+'</mark>'+e.slice(i+esc(q).length);}).join('\n');});
 document.getElementById('hint').textContent=q?('🔎 '+total.toLocaleString()+' 行 見つかったよ'):'🔎 名前や 言葉で しぼりこめるよ ♡';
},250);});
"""
    title = htmlmod.escape(log_file.stem)
    dd = DIAGRAMS.get(str(log_file))         # 🗺️ [Ver.3.0] 図解 (ディスクの 時)
    dia = diagram_html(dd) if dd else ""
    page = (f"<!DOCTYPE html><html lang='ja'><head><meta charset='utf-8'><title>{title}</title>"
            f"<style>{css}</style></head><body>"
            f"<header><h1>🎀 根こそぎ解析レポート 🎀</h1><p>{title} ・ {VERSION} ・ {htmlmod.escape(CREDIT)}</p></header>"
            f"<div class='wrap'><nav><ul>{''.join(toc)}</ul></nav><main>"
            f"<input id='q' placeholder='🔎 さがす (ファイル名・言葉)'><p id='hint'>🔎 名前や 言葉で しぼりこめるよ ♡</p>"
            f"{dia}{''.join(body)}</main></div>"
            f"<footer>💖 odame と Claude の 共同作品 💖<br>{VERSION}</footer>"
            f"<script>{js}</script></body></html>")
    html_file = log_file.with_suffix(".html")
    html_file.write_text(page, encoding="utf-8")
    return html_file



if __name__ == "__main__":
    if not ZENITY:
        print("画面 (GTK) を 出せないよ。デスクトップの 中で 起動してね ♡"
              "（GTK の 部品: sudo apt install python3-gi gir1.2-gtk-3.0）", file=sys.stderr)
        sys.exit(1)
    start_log_window()
    atexit.register(stop_gtk)              # 🆕 [Ver.4.0] 画面の 流れを 止める (いちばん 最後)
    atexit.register(cleanup_temp_dirs)     # 🧹 一時フォルダの お掃除
    atexit.register(luks_close_all)        # 🔐 [Ver.3.1] 開けた 暗号化は どの 終わり方でも 閉じる
    atexit.register(close_log_window)      # どの終わり方でも、ようすの窓を 閉じる
    atexit.register(close_busy_notice)     # 作業ダイアログも 同じく 閉じる
    try:
        ensure_optional_tools()
        code = main()
    except KeyboardInterrupt:
        cute_warn("とちゅうで 止めたよ (Ctrl+C)")
        code = 130
    close_busy_notice()
    cleanup_temp_dirs()

    # 🌙 お見送り画面 (ふつうに 終わった 時も、Ctrl+C の 時も)
    if code not in (0, 130):
        show_message("error", "うまくいきませんでした",
                     "くわしい原因は ログフォルダの 記録に 残してあるよ ♡")
    else:
        cute_done("おつかれさま！ またね 👋  " + CREDIT)
        _zen(["--info", "--title=🌸 おつかれさま 🌸",
              "--text=🎀 おわったよ ♡\n\n"
              f"📝 ログは「{log_root_dir()}」に .log と .html で 置いてあるよ\n"
              "🧹 一時ファイルは お掃除したよ\n\n"
              f"{CREDIT}\n{VERSION}",
              "--width=460", "--timeout=8"])
    sys.exit(code)
