#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ==============================================================================
# 💿 cute-USB-write V85.1.1  〜 起動 USB つくり屋さん 〜   (完全 Python ・ 完全 GTK 版)
#
#   💖 ODAME × AI-Claude君 共同制作  (odameとClaudeの共同作品) 💖
#
#   ISO / img ファイルから、パソコンを起動できる USB を作る Linux のアプリだよ。
#   install はいらない ポータブル式。好きな場所に置いて、ダブルクリックするだけ。
#
# 🔄 V85.1.1 (2026-12-29) GitHub に 出す 形 (コメントの 名前を「ご本人」に・動きは 同じ)
#
# 🔄 V85.1 (2026-12-28 ご本人「cute-USB-write は 少し ウィンドウが 大きい」)
#   ・📐 選ぶ 窓を 720x470 → 660x420・ISO を 選ぶ 窓を 820x540 → 760x500
#   ・📐 一覧の 行の すき間を つめた (行が 多い 窓が 縦に のびない)
#   ・手で 変えて 覚えた 大きさは そのまま 使うよ
#
# 🔄 V85 で 変わったこと (ご本人 2026-12-28「完全 python と 完全 GTK と
#                         ダイアログも 可愛く あと まてねを 削除」「ウィンドウの 大きさは
#                         ノートパソコンで 考えて」)
#   ・🐍 ぜんぶ Python に 書き直したよ (bash の 部分は もう 無いよ)
#   ・🎀 画面は ぜんぶ 自前の GTK の 窓 (zenity も 実況ターミナルも 使わない)
#       作業中は「作業ダイアログ」1 つだけ: 今の 作業 (大きく はっきり)・ゲージ (%)・
#       残り時間 と 速さ・⛔ 止める。途中の あいさつ は 出さないよ
#   ・🛡️ USB ガード (守り神) の インストーラー と 中身 (見張り役・書き込み係・守り神・
#       usb-guard コマンド) も ぜんぶ Python に (usb-guard-install.py)
#   ・🎨 色は 今までの 10 色 テーマ (スカイブルー・ラベンダー・ミント・さくら・クリーム・
#       ピーチ・ソーダ・わかば・ミルクティー・グレー)。濃い 文字・丸い ボタン
#   ・💻 窓の 大きさは ノートパソコン (1366×768) を 基準に 決めたよ。
#       どの 窓も 画面の 使える 広さに 自動で 収まるよ (はみ出さない)。
#       手で 大きさを 変えると 覚えるよ (設定.conf の MENU_W / MENU_H / DIALOG_W / DIALOG_H)
#   ・☕「のんびり 待ってね」のような 待ってね の 文は ぜんぶ 消したよ
#   ・🔐 パスワードは 画面の 中と sudo への 標準入力 だけ (ファイル・ログ・引数には 出さない)
#   ・作り方・書き方・ログの 形・置き場所 (管理室) は V84 と 同じ
#
#   V84 までの 歩み (bash 版) は 管理室の 説明書 にも 書いて あるよ
# ==============================================================================
#
# 🗺️ プログラムの 流れ (はじめての 人 むけ)
#   起動 → 設定を 読む → 管理者の 許可 (鍵束 → だめなら パスワードの 窓)
#     → 道具の 確認 (足りない 時は 自動で 入れる) → 🔁 最初の 画面
#         ① ISO / img を 選ぶ → ② 調べて 判別結果を 見せる → ③ USB を 選ぶ
#         ④ 作り方を 選ぶ (保存領域・データの 部屋も) → ⑤ 最終確認 (パスワード)
#         ⑥ 書き込み (作業ダイアログ) → ⑦ 結果 → (QEMU で 起動テスト) → 最初の 画面
#     → ☕ おわる / × / Ctrl+C … 作業場所を ピカピカに お掃除して 終わる
#
#   しくみ:
#     ・画面 (GTK) は いつも 1 本目の 流れ (メインスレッド) で 動くよ
#     ・作業は 2 本目の 流れ (作業スレッド) で 動いて、画面には「お願い」を 送るよ
#       (こうすると、書き込み中も 画面が 固まらないよ)
#     ・管理者の 力が いる コマンドは sudo で 動かすよ (このアプリ 自体は ふつうの ユーザー)
# ==============================================================================

import ast
import glob
import os
import pwd
import re
import select
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import threading
import time

# ------------------------------------------------------------------------------
# 🎛️ 設定 (ここを 変えると 動きが 変わるよ)
# ------------------------------------------------------------------------------
TOOL_VER = "V85.1.1"
APP_NAME = "cute-USB-write"
UEFI_NTFS_URL = "https://github.com/pbatard/rufus/raw/master/res/uefi/uefi-ntfs.img"   # UEFI:NTFS (署名つき)
WIM_SPLIT_MB = 3800          # FAT32方式で install.wim を 分ける 大きさ (MB)
WIPE_TOP_MB = 8              # 先頭 8MB を ゼロで 消す (古い 表・署名を 残さない)
WIPE_END_MB = 1              # 最後 1MB を ゼロで 消す (GPT の 控えを 残さない)
EXT4_ESP_MIN_MB = 256        # ext4 方式の ① の 最小の 大きさ (MB)
ISOFILE_ESP_MB = 256         # ISO まるごと置き方式の ① の 大きさ (MB)
ISOFILE_DIR = "cute-iso"     # ISO まるごと置き方式の ② の 中の ISO の 部屋
QEMU_MAX_MB = 4096           # 起動テストの 仮想パソコンの メモリの 上限
LOG_KEEP = 10                # ログは 新しい 10 個を 残す
UPDATE_CHECK_URL = os.environ.get("UPDATE_CHECK_URL", "")   # 新しい 版の 確認先 (空なら お休み)
DD_GPT_TO_MBR = os.environ.get("DD_GPT_TO_MBR", "1") == "1"

# 💻 窓の 大きさ (ノートパソコン 1366×768 が 基準・倍率を かける 前の 数)
MENU_W_DEF, MENU_H_DEF = 660, 420        # 選ぶ 窓 (作り方・USB など)  📐 [V85.1] 少し 小さく (720x470 → 660x420)
DIALOG_W_DEF, DIALOG_H_DEF = 760, 500    # ISO を 選ぶ 窓  📐 [V85.1] 820x540 → 760x500
SCREEN_FIT = 0.92                        # 画面の 使える 広さの 92% まで

# 🌷 文字の 色 (白っぽい 背景でも 読みやすい 濃さ)
P_PINK, P_LAV, P_MINT, P_PEACH = "#a3285f", "#4f3196", "#0d5a47", "#8c3f12"
P_BLUE, P_GRAY, P_GOLD, P_RED = "#145a8c", "#2f3d4f", "#674a00", "#9c1f37"

# 🎨 10 色の テーマ (背景・文字・入力欄・えらんだ 色・マウスを のせた 色・枠)
THEMES = {
    "blue":     ("🩵 スカイブルー", "やさしいブルー・基本のおすすめ", "#e3f2ff", "#0f2c45", "#fbfdff", "#6cb6f3", "#cbe6ff", "#3e8fd0"),
    "lavender": ("💜 ラベンダー", "ふんわり紫", "#efe9ff", "#22163f", "#fffaff", "#9d80ea", "#ddd0ff", "#7a5fd0"),
    "mint":     ("🍃 ミント", "さわやかな緑", "#e4f7f0", "#0f362c", "#fbfffd", "#5fc3a3", "#c9eee1", "#2f9478"),
    "sakura":   ("🌸 さくら", "やさしいピンク", "#ffeaf2", "#43182b", "#fffafd", "#ea86b0", "#ffd6e6", "#d0538a"),
    "cream":    ("🍮 クリーム", "あたたかいアイボリー", "#fff4dc", "#3a2f16", "#fffdf7", "#ddb24c", "#f6e2b4", "#b78a1c"),
    "peach":    ("🍑 ピーチ", "やわらかいオレンジ", "#ffebdf", "#44210f", "#fffaf6", "#f09a68", "#ffd6bd", "#d26a35"),
    "soda":     ("🫧 ソーダ", "すっきり水色", "#e1f8f8", "#0e3438", "#fafefe", "#4fc3c8", "#c3eff0", "#22979c"),
    "wakaba":   ("🌱 わかば", "明るい黄緑", "#ecf7de", "#22330f", "#fbfef6", "#97cc58", "#d8eeba", "#5f9a26"),
    "milktea":  ("🧋 ミルクティー", "おちついたベージュ", "#f3e9df", "#36261a", "#fdfaf7", "#c49a72", "#e8d5c2", "#9a6f48"),
    "gray":     ("🩶 グレー", "シンプルで目にやさしい", "#eceff3", "#1b222b", "#fcfdfe", "#93a0b1", "#dbe0e7", "#66768b"),
}

# ------------------------------------------------------------------------------
# 📁 置き場所
#   APP_DIR … このアプリが 置いて ある フォルダー (ISO を さがす・sozai/isos)
#   OFFICE  … 管理室 ~/.Cute-Management-Office/cute-USB-write (設定・説明書・作業場所・ログ)
# ------------------------------------------------------------------------------
IS_APPIMAGE = bool(os.environ.get("APPIMAGE") and os.environ.get("APPDIR")
                   and os.path.isfile(os.environ.get("APPIMAGE", "")))
SELF = os.path.realpath(os.environ["APPIMAGE"] if IS_APPIMAGE else __file__)
APP_DIR = os.path.dirname(SELF)
RES_DIR = os.path.join(os.environ.get("APPDIR", ""), "usr/share/cute-USB-write") if IS_APPIMAGE else APP_DIR
REAL_USER = (os.environ.get("SUDO_USER") if os.geteuid() == 0 else "") or pwd.getpwuid(os.getuid()).pw_name   # sudo で 動かした 時は 元の 人
try:
    REAL_HOME = pwd.getpwnam(REAL_USER).pw_dir
except KeyError:
    REAL_HOME = os.path.expanduser("~")
OFFICE = os.path.join(REAL_HOME, ".Cute-Management-Office", "cute-USB-write")
SETTINGS_FILE = os.path.join(OFFICE, "設定.conf")
LOG_DIR = os.path.join(OFFICE, "logs")
MANUAL_DIR = os.path.join(OFFICE, "manual")
WORK_DIR = os.path.join(OFFICE, f"work_{os.getpid()}")
os.environ["PATH"] = os.environ.get("PATH", "/usr/bin:/bin") + ":/usr/sbin:/sbin"

# 🧪 テスト用: ループデバイス (/dev/loopN) も USB として 選べるように する (ふだんは 空)
TEST_DEVS = [d for d in os.environ.get("CUTE_USBW_TEST_DEVS", "").split(",") if d]


def dbg(*a):
    """CUTE_USBW_DEBUG=1 の 時 だけ、ターミナルに 様子を 出すよ (ふだんは 何も 出さない)"""
    if os.environ.get("CUTE_USBW_DEBUG") == "1":
        print("[cute-USB-write]", *a, file=sys.stderr, flush=True)


# ------------------------------------------------------------------------------
# 📦 今の 状態 (選んだ ISO・USB・作り方 など) を 1 か所に まとめた 箱
# ------------------------------------------------------------------------------
class State:
    def __init__(self):
        self.reset_iso()
        self.usb_dev = ""
        self.usb_bytes = 0
        self.reset_plan()
        self.preset_iso = ""          # --iso で 渡された ISO
        self.iso_from_preset = False
        self.win_isos = []            # --win-iso (Windows の 部屋に 入れる ISO)
        self.win11_bypass = False
        self.from_cute = False
        self.cute_extras = []
        self.menu_action = "back"     # 一つ前へ = back / 最初の 画面へ = home
        self.pw = ""                  # 最終確認で 確かめた パスワード (メモリの 中 だけ)
        self.current_dev = ""         # 書き込み中の USB (止めた 時に アンマウントする)
        self.writing = False
        self.stop_req = False         # ⛔ 止める が 押された
        self.cleaned = False
        self.qemu_acl_dev = ""
        self.acronis_bios_ok = False
        self.dd_new_part = ""
        self.changed_files = []
        self.iso_has_persistent = False

    def reset_iso(self):
        self.iso_path = ""
        self.iso_kind = "other"
        self.iso_label = ""
        self.iso_bytes = 0
        self.iso_hybrid = False
        self.iso_efi = False
        self.iso_bios = False
        self.iso_maxfile = 0
        self.iso_maxname = ""
        self.live_type = ""
        self.iso_layered = False
        self.iso_winrec = False
        self.img_fs = ""
        self.img_fslabel = ""
        self.img_rescue_boot = ""

    def reset_plan(self):
        self.scheme = ""
        self.method = ""
        self.persist_mb = 0
        self.persist_gb = 0
        self.dd_persist = False
        self.dd_only = False
        self.linux_fs = "fat"
        self.data_fs = "none"
        self.ext4_data_fs = "ntfs"
        self.win_rooms = []           # [(ラベル, ISO, MB, 名前)]
        self.win_rooms_mb = 0
        self.cute_original = False
        self.plan_err = False
        self.uefi_ntfs_img = ""
        self.uefi_ntfs_mb = 16
        self.uefi_ntfs_kind = "grub"


st = State()


class QuitApp(Exception):
    """☕ おわる / × で すぐ 終わる 合図"""


class Stopped(Exception):
    """⛔ 止める が 押された 合図"""


class WriteFail(Exception):
    """書き込みの 途中で 失敗した 合図 (どこで 失敗したかは ログに 書いて あるよ)"""


# ==============================================================================
# ⚙️ 設定ファイル (管理室の 設定.conf ・ 1 行に「名前=値」・手で 書きかえても OK)
# ==============================================================================
CFG = {
    "SNAP_BLOCK": "ask",          # ask = 最初に 聞く / yes = Snap を 消して ブロック / no = 何も しない
    "UI_SCALE": "1.0",            # 窓と 文字の 大きさ 0.9 / 1.0 / 1.25
    "UI_THEME": "blue",           # 10 色 テーマ
    "REGISTER": "none",           # 📌 メニュー登録 none / menu / desktop / both
    "QEMU_SIZE": "1280x800",      # 起動テストの 窓 1024x768 / 1280x800 / 1600x900 / 1920x1080 / full
    "SHOW_GOODBYE": "off",        # 終わる 時の「またね」の 窓 on / off
    "MENU_W": str(MENU_W_DEF), "MENU_H": str(MENU_H_DEF),
    "DIALOG_W": str(DIALOG_W_DEF), "DIALOG_H": str(DIALOG_H_DEF),
}


def load_settings():
    """設定を 読むよ (中身は 実行しない・知らない 値は 使わない)"""
    os.makedirs(OFFICE, exist_ok=True)
    if not os.path.isfile(SETTINGS_FILE):
        # 前の 設定 (アプリの 横の 隠しフォルダー) が あれば 写すよ (前の 場所は そのまま)
        for old in (os.path.join(APP_DIR, ".cute/cute-USB-write/設定.conf"),
                    os.path.join(OFFICE, ".cute/cute-USB-write/設定.conf")):
            if os.path.isfile(old):
                try:
                    shutil.copy2(old, SETTINGS_FILE)
                except OSError:
                    pass
                break
    if not os.path.isfile(SETTINGS_FILE):
        return
    try:
        lines = open(SETTINGS_FILE, encoding="utf-8", errors="replace").read().splitlines()
    except OSError:
        return
    for line in lines:
        if "=" not in line or line.lstrip().startswith("#"):
            continue
        k, v = (x.strip() for x in line.split("=", 1))
        if k == "SNAP_BLOCK" and v in ("ask", "yes", "no"):
            CFG[k] = v
        elif k == "UI_SCALE" and re.fullmatch(r"[0-9]+(\.[0-9]+)?", v):
            f = float(v)
            CFG[k] = "0.9" if f < 0.95 else ("1.0" if f < 1.125 else "1.25")
        elif k == "UI_THEME" and v in THEMES:
            CFG[k] = v
        elif k == "REGISTER" and v in ("none", "menu", "desktop", "both"):
            CFG[k] = v
        elif k == "QEMU_SIZE" and v in ("1024x768", "1280x800", "1600x900", "1920x1080", "full"):
            CFG[k] = v
        elif k == "SHOW_GOODBYE" and v in ("on", "off"):
            CFG[k] = v
        elif k in ("MENU_W", "MENU_H", "DIALOG_W", "DIALOG_H") and v.isdigit() and 300 <= int(v) <= 4000:
            CFG[k] = v
    # 📐 [V85.1] V85 の はじめの 大きさ (手で 変えて いない 時) は 新しい 小さめの 大きさに
    if (CFG["MENU_W"], CFG["MENU_H"]) == ("720", "470"):
        CFG["MENU_W"], CFG["MENU_H"] = str(MENU_W_DEF), str(MENU_H_DEF)
    if (CFG["DIALOG_W"], CFG["DIALOG_H"]) == ("820", "540"):
        CFG["DIALOG_W"], CFG["DIALOG_H"] = str(DIALOG_W_DEF), str(DIALOG_H_DEF)


def save_settings():
    text = f"""# 💖 cute-USB-write の 設定 (ODAME × AI-Claude君 共同制作)
# SNAP_BLOCK … ask = 最初に 聞く / yes = Snap を 消して ブロック / no = 何も しない
SNAP_BLOCK={CFG['SNAP_BLOCK']}
# UI_SCALE   … 窓と 文字の 大きさ 0.9 = 小さめ / 1.0 = ふつう / 1.25 = 大きめ
UI_SCALE={CFG['UI_SCALE']}
# UI_THEME   … blue / lavender / mint / sakura / cream / peach / soda / wakaba / milktea / gray
UI_THEME={CFG['UI_THEME']}
# REGISTER   … 📌 メニュー登録 none / menu / desktop / both (最初の 画面の「📌 メニューに 登録」で 変えてね)
REGISTER={CFG['REGISTER']}
# QEMU_SIZE  … 🖥️ 起動テストの 窓 1024x768 / 1280x800 / 1600x900 / 1920x1080 / full (全画面)
QEMU_SIZE={CFG['QEMU_SIZE']}
# SHOW_GOODBYE … 終わる 時の「またね」の 窓 on = 出す / off = 出さない
SHOW_GOODBYE={CFG['SHOW_GOODBYE']}
# MENU_W / MENU_H / DIALOG_W / DIALOG_H … 窓の 大きさ (手で 変えると 自動で 覚えるよ・倍率を かける 前の 数)
MENU_W={CFG['MENU_W']}
MENU_H={CFG['MENU_H']}
DIALOG_W={CFG['DIALOG_W']}
DIALOG_H={CFG['DIALOG_H']}
"""
    try:
        os.makedirs(OFFICE, exist_ok=True)
        tmp = SETTINGS_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, SETTINGS_FILE)
    except OSError:
        pass


def scale():
    try:
        return float(CFG["UI_SCALE"])
    except ValueError:
        return 1.0


def scale_name():
    return {"0.9": "小さめ (0.9 倍)", "1.0": "ふつう (1.0 倍)", "1.25": "大きめ (1.25 倍)"}.get(CFG["UI_SCALE"], CFG["UI_SCALE"] + " 倍")


def theme_name():
    return THEMES.get(CFG["UI_THEME"], THEMES["blue"])[0].split(" ", 1)[1]


# ==============================================================================
# 🔤 文字の 小さな 道具
# ==============================================================================
def esc(s):
    """画面の 飾り文字 (Pango) に そのまま 入れても 壊れない 形に する"""
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def mk(color, text, size=None):
    """色つきの 文字   mk(P_PINK, "こんにちは", "large")"""
    if size:
        return f'<span size="{size}" foreground="{color}">{esc(text)}</span>'
    return f'<span foreground="{color}">{esc(text)}</span>'


def gb_text(b):
    """バイト数 → "14.8 GB" """
    try:
        return f"{int(b) / 1000000000:.1f} GB"
    except (TypeError, ValueError):
        return "? GB"


def fmt_sec(t):
    t = int(max(0, t))
    if t >= 3600:
        return f"{t // 3600}時間{t % 3600 // 60}分"
    if t >= 60:
        return f"{t // 60}分{t % 60}秒"
    return f"{t}秒"


def home_short(p):
    """ホームは ~ で 見せる (持ち主の 名前を 出さない)"""
    p = str(p)
    return "~" + p[len(REAL_HOME):] if p == REAL_HOME or p.startswith(REAL_HOME + "/") else p


def normalize_word(s):
    """入力された 言葉を そろえる (前後の 空白を 取る・全角英字を 半角に・大文字に)"""
    s = (s or "").strip(" \t\r\n　")
    out = []
    for ch in s:
        o = ord(ch)
        if 0xFF21 <= o <= 0xFF3A or 0xFF41 <= o <= 0xFF5A:
            ch = chr(o - 0xFEE0)
        out.append(ch)
    return "".join(out).upper()


def have(cmd):
    return shutil.which(cmd) is not None or os.access(f"/usr/sbin/{cmd}", os.X_OK) or os.access(f"/sbin/{cmd}", os.X_OK)


# ==============================================================================
# 🛡️ コマンドを 動かす 係
#   ・sh()   … 調べるだけの 小さな コマンド (ログには 書かない)
#   ・step() … 書き込みの 1 ステップ (ログに きれいに 残す)
#   ・管理者の 力が いる 時は sudo -n で 動かすよ (許可は 最初に もらって、見守り係が 延長するよ)
#   ・動いている コマンドは 覚えておいて、⛔ 止める で まとめて 止めるよ
# ==============================================================================
PROCS = set()
PROCS_LOCK = threading.Lock()
C_ENV = ["env", "LC_ALL=C.UTF-8", "LANG=C.UTF-8"]       # 道具の 出力を 英語に そろえる (読み取りやすい)


def _env():
    e = dict(os.environ)
    e["LC_ALL"] = "C.UTF-8"
    e["LANG"] = "C.UTF-8"
    return e


def sudo_alive():
    if os.geteuid() == 0:
        return True
    return subprocess.run(["sudo", "-n", "true"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL).returncode == 0


def sudo_validate(pw, forget=False):
    """パスワードで sudo を 通す (標準入力で だけ 渡すよ)"""
    if os.geteuid() == 0:
        return True
    args = ["sudo", "-S", "-p", ""] + (["-k"] if forget else []) + ["-v"]
    r = subprocess.run(args, input=(pw + "\n").encode(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return r.returncode == 0


def sudo_refresh():
    """許可が 切れて いたら、最終確認の パスワード (メモリの 中) で 延長するよ"""
    if sudo_alive():
        return True
    if st.pw:
        return sudo_validate(st.pw)
    return False


def full_cmd(cmd, priv):
    cmd = [str(x) for x in cmd]
    if priv and os.geteuid() != 0:
        return ["sudo", "-n"] + C_ENV + cmd
    return cmd


def popen(cmd, priv=False, stdin=None):
    if priv:
        sudo_refresh()
    p = subprocess.Popen(full_cmd(cmd, priv), stdin=stdin if stdin is not None else subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=_env(), start_new_session=False)
    with PROCS_LOCK:
        PROCS.add(p)
    return p


def _forget(p):
    with PROCS_LOCK:
        PROCS.discard(p)


def sh(cmd, priv=False, input=None, check_stop=True):
    """コマンドを 動かして (終了コード, 出力) を 返す。出力は 標準出力と エラーを まとめた もの"""
    try:
        p = popen(cmd, priv, stdin=subprocess.PIPE if input is not None else None)
    except FileNotFoundError:
        return 127, f"{cmd[0]}: 見つからないよ"
    try:
        data = input.encode() if isinstance(input, str) else input
        out, _ = p.communicate(data)
    finally:
        _forget(p)
    if check_stop and st.stop_req:
        raise Stopped()
    return p.returncode, (out or b"").decode("utf-8", errors="replace")


def out_of(cmd, priv=False):
    """出力だけ (前後の 空白を 取る・失敗しても 空)"""
    rc, o = sh(cmd, priv, check_stop=False)
    return o.strip() if rc == 0 else ""


def priv_ok(cmd):
    """管理者の 力で 動かして、うまく いったか だけ 返す (止める 合図では 止まらない・お片付け用にも 使う)"""
    return sh(cmd, priv=True, check_stop=False)[0] == 0


def priv_quiet(cmd):
    sh(cmd, priv=True, check_stop=False)


def descendants(pid):
    """子ども・孫… の 番号を 深い 方から 返す (/proc を 見るよ)"""
    kids = {}
    for d in os.listdir("/proc"):
        if not d.isdigit():
            continue
        try:
            with open(f"/proc/{d}/stat", "rb") as f:
                s = f.read().decode(errors="replace")
            ppid = int(s.rsplit(")", 1)[1].split()[1])
            kids.setdefault(ppid, []).append(int(d))
        except (OSError, IndexError, ValueError):
            continue
    res = []

    def walk(p):
        for c in kids.get(p, []):
            walk(c)
            res.append(c)
    walk(pid)
    return res


def stop_children():
    """動いている コマンド (dd・rsync など) を ぜんぶ 止めるよ (深い 方から・管理者の 力で TERM)"""
    with PROCS_LOCK:
        procs = list(PROCS)
    me = os.getpid()
    targets = []
    for p in procs:
        targets += descendants(p.pid) + [p.pid]
    for pid in targets:
        if pid == me:
            continue
        try:
            os.kill(pid, 0)
        except OSError:
            continue
        if subprocess.run(["sudo", "-n", "kill", "-TERM", str(pid)], stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL).returncode != 0:
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass
    # 消えきるまで 少し 待つ (長くても 3 秒)
    for _ in range(30):
        alive = False
        for pid in targets:
            try:
                os.kill(pid, 0)
                alive = True
            except OSError:
                pass
        if not alive:
            break
        time.sleep(0.1)


# ==============================================================================
# 📝 ログの しくみ (エラーが あった 時 だけ 残すよ)
#   ・作業中は 一時ファイル (/tmp) に ためておくよ
#   ・エラー・失敗・中断の 時 だけ、管理室の logs/ に
#       cute_usb_write_<ISO の 名前>_<sdX>_<日時>.log
#     という 名前で 保存するよ (新しい 10 個を 残すよ)
#   ・どの ステップで、どの コマンドを 動かして、どう なったかを 見やすく 書くよ
# ==============================================================================
LINE_EQ = "=" * 80
LINE_MI = "-" * 80


class Log:
    def __init__(self):
        self.file = ""
        self.pending = False
        self.errors = []
        self.step_no = 0
        self.stamp = ""
        self.lock = threading.Lock()

    def start(self):
        self.discard()
        self.errors = []
        self.step_no = 0
        self.stamp = time.strftime("%Y%m%d_%H%M%S")
        try:
            fd, path = tempfile.mkstemp(prefix=f"cute_usb_write_{self.stamp}_", suffix=".tmp")
            os.close(fd)
        except OSError:
            self.file = ""
            return
        self.file = path
        self.pending = True
        fw = "UEFI" if os.path.isdir("/sys/firmware/efi") else "BIOS"
        u = os.uname()
        self.write("\n".join([
            LINE_EQ,
            f"  💖 cute-USB-write {TOOL_VER}  作業ログ",
            "  ODAME × AI-Claude君 共同制作 (odameとClaudeの共同作品)",
            LINE_EQ,
            f"  日時       : {time.strftime('%Y-%m-%d %H:%M:%S')}",
            f"  パソコン   : {u.nodename} / {u.release} / {fw} で起動中",
            LINE_EQ]) + "\n", mode="w")

    def write(self, text, mode="a"):
        if not self.file:
            return
        with self.lock:
            try:
                with open(self.file, mode, encoding="utf-8") as f:
                    f.write(text)
            except OSError:
                pass

    def raw(self, *lines):
        dbg(*lines)
        self.write("".join(str(x) + "\n" for x in lines))

    def section(self, title):
        self.raw("", LINE_MI, f"  {title}", LINE_MI)

    def kv(self, k, v):
        # 日本語の 幅を 気にして、14 文字ぶんに そろえる
        w = sum(2 if ord(c) > 0x2E7F else 1 for c in k)
        self.raw(f"  {k}{' ' * max(0, 14 - w)} : {v}")

    def error(self, msg):
        self.errors.append(f"[{time.strftime('%H:%M:%S')}] {msg}")
        self.raw(f"  ❌ エラー: {msg}")

    def warn(self, msg):
        self.raw(f"  ⚠️ 注意: {msg}")

    def _final_path(self):
        stamp = self.stamp or time.strftime("%Y%m%d_%H%M%S")
        if st.iso_path and st.usb_dev:
            name = os.path.splitext(os.path.basename(st.iso_path))[0]
            name = re.sub(r"[^0-9A-Za-z_.+\-]", "-", name)
            name = re.sub(r"-+", "-", name).strip("-") or "ISO"
            new = os.path.join(LOG_DIR, f"cute_usb_write_{name}_{os.path.basename(st.usb_dev)}_{stamp}.log")
        else:
            new = os.path.join(LOG_DIR, f"cute_usb_write_{stamp}.log")
        base, n = new, 1
        while os.path.exists(new):
            new = base[:-4] + f"_{n}.log"
            n += 1
        return new

    def _commit(self):
        try:
            os.makedirs(LOG_DIR, exist_ok=True)
            new = self._final_path()
            shutil.move(self.file, new)
        except OSError:
            return False
        self.file, self.pending = new, False
        logs = sorted(glob.glob(os.path.join(LOG_DIR, "cute_usb_write_*.log")), key=os.path.getmtime, reverse=True)
        for old in logs[LOG_KEEP:]:
            try:
                os.remove(old)
            except OSError:
                pass
        return True

    def discard(self):
        if self.pending and self.file:
            try:
                os.remove(self.file)
            except OSError:
                pass
        self.file, self.pending = "", False

    def finish(self, result):
        """ログを 締めくくる (結果と エラーの まとめ)。エラーが 無ければ 捨てるよ"""
        if not self.file:
            return
        lines = ["", LINE_EQ, f"  結果 : {result}", f"  終了 : {time.strftime('%Y-%m-%d %H:%M:%S')}"]
        if self.errors:
            lines += [LINE_MI, f"  ❌ エラーのまとめ ({len(self.errors)}件)"] + [f"    ・{e}" for e in self.errors]
        else:
            lines.append("  エラー : なし 🌸")
        lines += [LINE_EQ, "  ＼(^o^)／  ODAME × AI-Claude君 共同制作", LINE_EQ]
        self.raw(*lines)
        if self.pending:
            if self.errors or "失敗" in result or "中断" in result:
                if not self._commit():
                    self.pending = False
            else:
                self.discard()

    def shown(self):
        """結果の 窓に 出す ログの 場所"""
        if self.file and not self.pending:
            return home_short(self.file)
        return home_short(LOG_DIR) + " (エラーの 時 だけ 作るよ・今回は エラー なし)"


L = Log()


def clean_output(out, keep=60):
    """\\r (上書き) と \\b (バックスペース) の 飾りを 取って、読みやすく する"""
    out = out.replace("\r", "\n")
    while re.search(r"[^\x08]\x08", out):
        out = re.sub(r"[^\x08]\x08", "", out)
    out = out.replace("\x08", "")
    lines = [ln for ln in out.split("\n") if ln.strip()]
    return lines[:keep]

# ==============================================================================
# 🎀 GTK の 画面 (ぜんぶ 自前の 窓・zenity は 使わない)
#   ・窓は いつも 1 本目の 流れ (メインスレッド) で 作るよ
#   ・作業スレッドからは ui() で「この 窓を 出して」と お願いして、答えを 待つよ
# ==============================================================================
try:
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gdk, GLib, Gtk, Pango
    HAVE_GTK = True
except (ImportError, ValueError):
    HAVE_GTK = False

APP_ICON = ""
for _ic in (os.path.join(APP_DIR, ".cute-USB-write_icon.png"), os.path.join(APP_DIR, "cute-USB-write_icon.png"),
            os.path.join(APP_DIR, "Cute-USB-write_icon.png"), os.path.join(APP_DIR, "Cute-USB-write.png"),
            os.path.join(APP_DIR, "cute-USB-write.png"), os.path.join(RES_DIR, "cute-USB-write_icon.png"),
            os.path.join(OFFICE, "cute-USB-write_icon.png")):
    if os.path.isfile(_ic):
        APP_ICON = _ic
        break


def ui(fn, *a, **k):
    """作業スレッドから 画面の 係に お願いして、終わるまで 待つよ"""
    if threading.current_thread() is threading.main_thread():
        return fn(*a, **k)
    ev = threading.Event()
    box = {}

    def run():
        try:
            box["r"] = fn(*a, **k)
        except BaseException as e:          # noqa: BLE001 (作業スレッドに そのまま 返す)
            box["e"] = e
        ev.set()
        return False
    GLib.idle_add(run)
    ev.wait()
    if "e" in box:
        raise box["e"]
    return box.get("r")


def ui_later(fn, *a):
    """待たずに 画面を 書きかえる (作業ダイアログの 文字・ゲージ)"""
    GLib.idle_add(lambda: (fn(*a), False)[1])


_CSS_PROVIDER = None


def apply_css():
    """選んだ 色と 大きさを 画面ぜんぶに 当てるよ (この アプリの 中 だけ・OS の 設定は 変えない)"""
    global _CSS_PROVIDER
    _, _, bg, fg, base, accent, hover, border = THEMES.get(CFG["UI_THEME"], THEMES["blue"])
    s = scale()
    fs = int(round(13 * s))
    css = f"""
/* CUTE-USBW-CSS-V85 (odameとAI-Claude君の共同制作) */
window, dialog, .background, messagedialog {{ background-color: {bg}; color: {fg}; font-size: {fs}px; }}
label, checkbutton, radiobutton {{ color: {fg}; }}
entry, textview, textview text, treeview, list, list row, spinbutton {{
  background-color: {base}; color: {fg};
}}
treeview.view {{ padding: 2px 6px; }}
treeview.view:selected, row:selected, .view:selected {{ background-color: {accent}; color: {fg}; }}
treeview header button {{ background-image: none; background-color: {bg}; color: {fg}; border: none; font-weight: bold; }}
button {{
  background-image: none; background-color: {base}; color: {fg};
  border: 2px solid {border}; border-radius: 12px; padding: 6px 14px; font-weight: bold;
}}
button:hover {{ background-image: none; background-color: {hover}; }}
button:active, button:checked {{ background-image: none; background-color: {accent}; color: {fg}; }}
button.cu-go {{ background-color: {hover}; border-color: {accent}; }}
button.cu-stop {{ border-color: #c93a3a; }}
entry, spinbutton {{ border: 2px solid {border}; border-radius: 10px; padding: 6px 10px; }}
checkbutton check {{ border-radius: 3px; min-width: 16px; min-height: 16px; border: 2px solid {border}; }}
progressbar trough {{ min-height: 22px; border-radius: 11px; background-color: {base}; border: 2px solid {border}; }}
progressbar progress {{ min-height: 22px; border-radius: 11px; background-color: {accent}; }}
.cu-now {{ font-size: {int(round(18 * s))}px; color: {fg}; }}
.cu-detail {{ font-size: {int(round(14 * s))}px; color: {fg}; }}
.cu-pct {{ font-size: {int(round(16 * s))}px; color: {fg}; }}
.cu-box {{ background-color: {base}; border: 2px solid {border}; border-radius: 14px; padding: 10px 14px; }}
headerbar, .titlebar {{ background-color: {bg}; color: {fg}; }}
scrolledwindow.cu-text, scrolledwindow.cu-text viewport {{ background-color: {bg}; border: none; }}
scale trough {{ min-height: 10px; border-radius: 5px; background-color: {base}; border: 1px solid {border}; }}
scale highlight {{ background-color: {accent}; border-radius: 5px; }}
"""
    scr = Gdk.Screen.get_default()
    if scr is None:
        return
    if _CSS_PROVIDER is not None:
        Gtk.StyleContext.remove_provider_for_screen(scr, _CSS_PROVIDER)
    _CSS_PROVIDER = Gtk.CssProvider()
    _CSS_PROVIDER.load_from_data(css.encode())
    Gtk.StyleContext.add_provider_for_screen(scr, _CSS_PROVIDER, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def workarea():
    """画面の 使える 広さ (パネルを 除いた 所)。わからない 時は ノートパソコンの 1366×720"""
    try:
        disp = Gdk.Display.get_default()
        mon = disp.get_primary_monitor() or disp.get_monitor(0)
        r = mon.get_workarea()
        if r.width > 200 and r.height > 200:
            return r.width, r.height
    except Exception:                       # noqa: BLE001
        pass
    return 1366, 720


def fit_size(w, h):
    """倍率を かけて、画面に 収まる 大きさに する (ノートパソコンでも はみ出さない)"""
    s = scale()
    W, H = workarea()
    w = int(w * s)
    h = int(h * max(1.0, s))
    return min(w, int(W * SCREEN_FIT)), min(h, int(H * SCREEN_FIT))


def remember_size(kind, win, asked_w, asked_h):
    """手で 大きさを 変えた 時 だけ 覚えるよ (画面に 合わせて 縮んだ だけの 時は 覚えない)"""
    try:
        w, h = win.get_size()
    except Exception:                       # noqa: BLE001
        return
    if abs(w - asked_w) <= 12 and abs(h - asked_h) <= 12:
        return
    s = scale()
    nw, nh = int(w / s + 0.5), int(h / max(1.0, s) + 0.5)
    if nw < 300 or nh < 300:
        return
    if kind == "dialog":
        CFG["DIALOG_W"], CFG["DIALOG_H"] = str(nw), str(nh)
    else:
        CFG["MENU_W"], CFG["MENU_H"] = str(nw), str(nh)
    save_settings()
    L.raw(f"  📐 窓の 大きさを 覚えた: {kind} {w}x{h} (倍率前 {nw}x{nh})")


def _new_dialog(title, width=None, height=None):
    d = Gtk.Dialog(title=title)
    d.set_position(Gtk.WindowPosition.CENTER)
    d.set_keep_above(True)
    d.set_urgency_hint(True)
    if APP_ICON:
        try:
            d.set_icon_from_file(APP_ICON)
        except GLib.Error:
            pass
    area = d.get_content_area()
    area.set_spacing(10)
    area.set_border_width(14)
    if width:
        W, H = workarea()
        w = min(int(width * scale()), int(W * SCREEN_FIT))
        hh = -1 if not height else min(int(height * max(1.0, scale())), int(H * SCREEN_FIT))
        d.set_default_size(w, hh)
    return d


def _markup_label(markup, wrap=True, width_chars=None):
    lb = Gtk.Label()
    lb.set_markup(markup)
    lb.set_xalign(0)
    lb.set_line_wrap(wrap)
    lb.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    if width_chars:
        lb.set_max_width_chars(width_chars)
    lb.set_selectable(False)
    return lb


def _scrolled_markup(markup, max_h, width=None):
    """長い 文は 縦に スクロール できる 箱に 入れる (ノートパソコンで 窓が 縦に はみ出さない)
       width を 渡すと、その 幅で 折り返す (横に はみ出して 切れない ように)"""
    lb = _markup_label(markup, width_chars=int(width / 11) if width else None)
    lb.set_margin_start(4)
    lb.set_margin_end(4)
    sw = Gtk.ScrolledWindow()
    sw.get_style_context().add_class("cu-text")
    sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    sw.set_propagate_natural_height(True)
    sw.set_max_content_height(max_h)
    sw.add(lb)
    return sw


def _present(d):
    d.show_all()
    try:
        d.present_with_time(int(time.time()) & 0xFFFFFFFF)
    except Exception:                       # noqa: BLE001
        d.present()


R_QUIT = -4      # × と 同じ (Gtk.ResponseType.DELETE_EVENT)


def ui_question(markup, buttons, width=560, default=None):
    """好きな ボタンを 並べた 窓。押した ボタンの 名前を 返す (× は "quit")
       buttons … 左から 並べる ボタンの 名前の 一覧 (いちばん 右が いつもの 決定)"""
    d = _new_dialog(f"💖 cute-USB-write {TOOL_VER}", width)
    W, H = workarea()
    d.get_content_area().pack_start(_scrolled_markup(markup, int(H * SCREEN_FIT) - 140, width), True, True, 0)
    for i, name in enumerate(buttons):
        b = d.add_button(name, i + 1)
        if i == len(buttons) - 1:
            b.get_style_context().add_class("cu-go")
    d.set_default_response(len(buttons) if default is None else buttons.index(default) + 1)
    _present(d)
    r = d.run()
    d.destroy()
    if r is None or r < 1 or r > len(buttons):
        return "quit"
    return buttons[r - 1]


def ui_msg(kind, markup, width=520):
    """お知らせの 窓 (info / warning / error)"""
    icon = {"info": "dialog-information", "warning": "dialog-warning", "error": "dialog-error"}.get(kind, "dialog-information")
    d = _new_dialog(f"💖 cute-USB-write {TOOL_VER}", width)
    box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
    img = Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.DIALOG)
    img.set_valign(Gtk.Align.START)
    box.pack_start(img, False, False, 0)
    W, H = workarea()
    box.pack_start(_scrolled_markup(markup, int(H * SCREEN_FIT) - 140, width - 60), True, True, 0)
    d.get_content_area().pack_start(box, True, True, 0)
    b = d.add_button("OK 🌸", 1)
    b.get_style_context().add_class("cu-go")
    d.set_default_response(1)
    _present(d)
    d.run()
    d.destroy()


def ui_entry(title, markup, hide=False, ok="OK 🌸", cancel="やめる", width=600):
    """文字を 入れる 窓 (hide=True で ● に する)。やめる・× は None"""
    d = _new_dialog(title, width)
    area = d.get_content_area()
    area.pack_start(_markup_label(markup), False, False, 0)
    e = Gtk.Entry()
    e.set_visibility(not hide)
    if hide:
        e.set_invisible_char("●")
    e.set_activates_default(True)
    area.pack_start(e, False, False, 4)
    d.add_button(cancel, 2)
    b = d.add_button(ok, 1)
    b.get_style_context().add_class("cu-go")
    d.set_default_response(1)
    _present(d)
    e.grab_focus()
    r = d.run()
    v = e.get_text() if r == 1 else None
    e.set_text("")
    d.destroy()
    return v


def ui_scale(markup, mn, mx, val, ok="決定 🌸", cancel="もどる"):
    """数を 選ぶ 窓 (スライダー ＋ 数を 入れる 欄)"""
    d = _new_dialog(f"💖 cute-USB-write {TOOL_VER}", 560)
    area = d.get_content_area()
    area.pack_start(_markup_label(markup), False, False, 0)
    adj = Gtk.Adjustment(value=val, lower=mn, upper=mx, step_increment=1, page_increment=1)
    sc = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=adj)
    sc.set_digits(0)
    sc.set_value_pos(Gtk.PositionType.RIGHT)
    spin = Gtk.SpinButton(adjustment=adj, climb_rate=1, digits=0)
    spin.set_activates_default(True)
    row = Gtk.Box(spacing=10)
    row.pack_start(sc, True, True, 0)
    row.pack_start(spin, False, False, 0)
    area.pack_start(row, False, False, 4)
    d.add_button(cancel, 2)
    b = d.add_button(ok, 1)
    b.get_style_context().add_class("cu-go")
    d.set_default_response(1)
    _present(d)
    r = d.run()
    v = int(adj.get_value()) if r == 1 else None
    d.destroy()
    return v


def ui_menu(title, markup, default, items, extra=None, back="一つ前へ", home=True):
    """いちばん 大事な 係:「えらぶ」
       items … [(キー, 名前, 中身), ...]
       返す 値 … ("ok", キー, 名前) / ("back",) / ("home",) / ("extra",) / ("quit",)
       ・行を 選んで [決定 🌸] か Enter (ダブルクリックでも 決定)
       ・× と ☕ おわる は すぐ 終わる"""
    d = _new_dialog(f"💖 cute-USB-write ・ {title}")
    asked = fit_size(int(CFG["MENU_W"]), int(CFG["MENU_H"]))
    d.set_default_size(*asked)
    area = d.get_content_area()
    if markup:
        area.pack_start(_scrolled_markup(markup, int(asked[1] * 0.42)), False, False, 0)
    store = Gtk.ListStore(str, str, str)
    sel_iter = None
    for key, name, detail in items:
        it = store.append([key, name, detail])
        if key == default:
            sel_iter = it
    tv = Gtk.TreeView(model=store)
    tv.set_headers_visible(True)
    tv.set_enable_search(False)
    for i, head in ((1, "えらぶもの"), (2, "中身")):
        cell = Gtk.CellRendererText()
        cell.set_property("ellipsize", Pango.EllipsizeMode.NONE)
        cell.set_property("wrap-mode", Pango.WrapMode.WORD_CHAR)
        cell.set_property("wrap-width", int(asked[0] * (0.34 if i == 1 else 0.52)))
        cell.set_property("ypad", 1)     # 📐 [V85.1] 行の すき間を つめる (窓が 縦に のびない)
        col = Gtk.TreeViewColumn(head, cell, text=i)
        col.set_resizable(True)
        col.set_expand(i == 2)
        tv.append_column(col)
    sel = tv.get_selection()
    if sel_iter is None and len(store):
        sel_iter = store.get_iter_first()
    if sel_iter is not None:
        sel.select_iter(sel_iter)
    sw = Gtk.ScrolledWindow()
    sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    sw.set_shadow_type(Gtk.ShadowType.IN)
    sw.add(tv)
    area.pack_start(sw, True, True, 0)
    # ボタン: [追加] [🏠 最初の画面へ] [↩️ 一つ前へ] [☕ おわる] [決定 🌸]
    if extra:
        d.add_button(extra, 10)
    if home:
        d.add_button("🏠 最初の画面へ", 11)
    if back and back != "☕ おわる":
        d.add_button("↩️ " + back, 12)
    d.add_button("☕ おわる", 13)
    b = d.add_button("決定 🌸 (Enter)", 1)
    b.get_style_context().add_class("cu-go")
    d.set_default_response(1)
    tv.connect("row-activated", lambda *_: d.response(1))
    # 一覧が ぜんぶ 見える 高さまで、画面に 収まる 範囲で 自動で のばすよ (スクロール しなくて いい ように)
    W, H = workarea()
    sw.set_propagate_natural_height(True)
    sw.set_max_content_height(int(H * SCREEN_FIT) - 200)
    d.set_default_size(asked[0], -1)
    _present(d)
    cur_h = d.get_size()[1]
    if cur_h < asked[1]:
        d.resize(asked[0], asked[1])
    asked = (asked[0], max(asked[1], cur_h))
    tv.grab_focus()
    if sel_iter is not None:
        tv.scroll_to_cell(store.get_path(sel_iter), None, True, 0.4, 0)
        tv.set_cursor(store.get_path(sel_iter), None, False)
    r = d.run()
    model, it = sel.get_selected()
    pick = (model[it][0], model[it][1]) if it is not None else (None, None)
    remember_size("menu", d, *asked)
    d.destroy()
    if r == 1:
        if pick[0] is None:
            return ("back",)
        return ("ok", pick[0], pick[1])
    return {10: ("extra",), 11: ("home",), 12: ("back",)}.get(r, ("quit",))


def ui_file(title, folder):
    """ISO / img を 選ぶ 窓 (大きさは 手で 変えられる・変えたら 覚える)"""
    d = Gtk.FileChooserDialog(title=title, action=Gtk.FileChooserAction.OPEN)
    d.add_button("やめる", Gtk.ResponseType.CANCEL)
    b = d.add_button("えらぶ 🌸", Gtk.ResponseType.OK)
    b.get_style_context().add_class("cu-go")
    d.set_default_response(Gtk.ResponseType.OK)
    if APP_ICON:
        try:
            d.set_icon_from_file(APP_ICON)
        except GLib.Error:
            pass
    for name, pats in (("ISO・img (*.iso *.img)", ["*.iso", "*.ISO", "*.img", "*.IMG"]),
                       ("ISOイメージ (*.iso)", ["*.iso", "*.ISO"]),
                       ("ディスクイメージ (*.img)", ["*.img", "*.IMG"]),
                       ("すべてのファイル", ["*"])):
        f = Gtk.FileFilter()
        f.set_name(name)
        for p in pats:
            f.add_pattern(p)
        d.add_filter(f)
    if folder and os.path.isdir(folder):
        d.set_current_folder(folder)
    asked = fit_size(int(CFG["DIALOG_W"]), int(CFG["DIALOG_H"]))
    d.set_default_size(*asked)
    d.set_position(Gtk.WindowPosition.CENTER)
    _present(d)
    r = d.run()
    path = d.get_filename() if r == Gtk.ResponseType.OK else None
    remember_size("dialog", d, *asked)
    d.destroy()
    return path


def ui_text(title, text, width=760, height=520):
    """長い 文を 見せる 窓 (説明書 など)"""
    d = _new_dialog(title)
    d.set_default_size(*fit_size(width, height))
    tv = Gtk.TextView()
    tv.set_editable(False)
    tv.set_cursor_visible(False)
    tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
    tv.set_left_margin(10)
    tv.set_right_margin(10)
    tv.get_buffer().set_text(text)
    sw = Gtk.ScrolledWindow()
    sw.add(tv)
    d.get_content_area().pack_start(sw, True, True, 0)
    b = d.add_button("とじる 🌸", 1)
    b.get_style_context().add_class("cu-go")
    _present(d)
    d.run()
    d.destroy()


# ------------------------------------------------------------------------------
# 📊 作業ダイアログ (moment と 同じ 形)
#   ・いま 何を して いるか だけを、大きく はっきり 出すよ
#   ・ゲージは 0% → 100% (戻らない)・その下に 今の 作業の %・残り時間・速さ
#   ・⛔ 止める (と ×) で、すぐ 止まるよ (USB は 作り直しに なるよ)
# ------------------------------------------------------------------------------
class WorkWin:
    def __init__(self):
        self.win = None
        self.now = None
        self.detail = None
        self.bar = None
        self.pct = None
        self.on_stop = None
        self.pulse_id = None

    def open(self, title, first, can_stop=True, real_bar=True, on_stop=None):
        self.close()
        self.on_stop = on_stop
        w = Gtk.Window(title=f"💖 cute-USB-write ・ {title}")
        w.set_position(Gtk.WindowPosition.CENTER)
        w.set_keep_above(True)
        if APP_ICON:
            try:
                w.set_icon_from_file(APP_ICON)
            except GLib.Error:
                pass
        w.set_default_size(fit_size(620, 200)[0], -1)
        w.set_border_width(16)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        w.add(box)
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        inner.get_style_context().add_class("cu-box")
        self.now = Gtk.Label(label=first)
        self.now.get_style_context().add_class("cu-now")
        self.now.set_line_wrap(True)
        self.now.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        self.now.set_xalign(0)
        inner.pack_start(self.now, False, False, 0)
        self.detail = Gtk.Label(label="")
        self.detail.get_style_context().add_class("cu-detail")
        self.detail.set_line_wrap(True)
        self.detail.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        self.detail.set_xalign(0)
        inner.pack_start(self.detail, False, False, 0)
        box.pack_start(inner, False, False, 0)
        row = Gtk.Box(spacing=12)
        self.bar = Gtk.ProgressBar()
        self.bar.set_valign(Gtk.Align.CENTER)
        row.pack_start(self.bar, True, True, 0)
        self.pct = Gtk.Label(label="0%")
        self.pct.get_style_context().add_class("cu-pct")
        self.pct.set_width_chars(5)
        row.pack_start(self.pct, False, False, 0)
        box.pack_start(row, False, False, 0)
        if can_stop:
            b = Gtk.Button(label="⛔ 止める")
            b.get_style_context().add_class("cu-stop")
            b.set_halign(Gtk.Align.END)
            b.connect("clicked", lambda *_: self._stop())
            box.pack_start(b, False, False, 0)
            w.connect("delete-event", lambda *_: (self._stop(), True)[1])
        else:
            w.connect("delete-event", lambda *_: True)      # 道具の 準備 (apt) は 途中で 止めない
        if not real_bar:
            self.pct.set_text("")
            self.pulse_id = GLib.timeout_add(150, self._pulse)
        self.win = w
        w.show_all()
        try:
            w.present_with_time(int(time.time()) & 0xFFFFFFFF)
        except Exception:                   # noqa: BLE001
            w.present()

    def _pulse(self):
        if self.bar is None:
            return False
        self.bar.pulse()
        return True

    def _stop(self):
        if self.on_stop:
            self.on_stop()

    def say(self, text):
        if self.now is not None:
            self.now.set_text(text)

    def info(self, text):
        if self.detail is not None:
            self.detail.set_text(text)

    def frac(self, pct):
        if self.bar is not None and self.pulse_id is None:
            p = max(0, min(100, int(pct)))
            self.bar.set_fraction(p / 100)
            self.pct.set_text(f"{p}%")

    def close(self):
        if self.pulse_id:
            GLib.source_remove(self.pulse_id)
            self.pulse_id = None
        if self.win is not None:
            self.win.destroy()
        self.win = self.now = self.detail = self.bar = self.pct = None


WW = WorkWin()


# 作業スレッドから 使う 短い 名前
def gui_msg(kind, markup, width=520):
    ui(ui_msg, kind, markup, width)


def gui_ask(markup, yes, no, width=560):
    """はい = True / いいえ = False。× と ☕ おわる は すぐ 終わる"""
    r = ui(ui_question, markup, [no, "☕ おわる", yes], width)
    if r == yes:
        return True
    if r == no:
        return False
    raise QuitApp()


def ask_menu(title, markup, default, items, extra=None, back="一つ前へ", home=True):
    """選んだ キーを 返す。一つ前へ・最初の画面へ は None (st.menu_action に 理由)。
       追加ボタンは "__extra"。☕ おわる・× は すぐ 終わる"""
    r = ui(ui_menu, title, markup, default, items, extra, back, home)
    if r[0] == "ok":
        L.raw(f"  選んだもの ({title}): {r[2]}")
        ask_menu.name = r[2]
        return r[1]
    if r[0] == "extra":
        return "__extra"
    if r[0] == "home":
        st.menu_action = "home"
        return None
    if r[0] == "back":
        st.menu_action = "back"
        return None
    L.raw("  ☕ おわる (× ・ おわる) で 終了")
    raise QuitApp()


ask_menu.name = ""


def work_open(title, first, can_stop=True, real_bar=True):
    ui(WW.open, title, first, can_stop, real_bar, request_stop if can_stop else None)


def work_say(text):
    dbg("📌", text)
    ui_later(WW.say, text)


def work_info(text):
    ui_later(WW.info, text)


def work_frac(pct):
    ui_later(WW.frac, pct)


def work_close():
    ui(WW.close)


def request_stop():
    """⛔ 止める・× が 押された 時 (画面の 係で 動く) … すぐ 止めるよ"""
    if st.stop_req:
        return
    st.stop_req = True
    WW.say("⛔ 止めて いるよ …")
    WW.info("動いている 道具を 止めて、お片付け して いるよ")
    threading.Thread(target=stop_children, daemon=True).start()

# ==============================================================================
# 📊 本物の 進み具合 (ゲージ ＋ % ＋ 残り時間)
#   ・ゲージは 書き込み 全体の 0% → 100%。戻らずに、どんどん 伸びるよ
#   ・時間が かかる 作業 (dd・くらべる・コピー・install.wim の 分割) は「受け持ち」を 決めて、
#     その 道具が 出す 進み具合 (書いた バイト数・%) を 読んで、受け持ちの 中で 伸ばすよ
#   ・すぐ 終わる 小さな ステップは 1% ずつ 上がるよ (止まって 見えない ように)
# ==============================================================================
class Prog:
    def __init__(self):
        self.on = False
        self.cur = 0
        self.cap = 5
        self.ps = None
        self.pe = None

    def reset(self, cap=5):
        self.cur, self.cap, self.ps, self.pe = 0, cap, None, None

    def phase(self, s, e):
        self.ps, self.pe = s, e

    def send(self, p):
        p = int(p)
        if not self.on or p < self.cur:
            return
        self.cur = p
        work_frac(p)

    def bump(self):
        if self.on and self.cur < self.cap:
            self.send(self.cur + 1)


P = Prog()


def check_stop():
    if st.stop_req:
        raise Stopped()


def step(desc, cmd, must=True, ok_check=None):
    """書き込みの 1 ステップ (sudo で 動かして、ログに きれいに 残す)。
       must=True の 時は、失敗したら そこで 書き込みを やめるよ"""
    check_stop()
    L.step_no += 1
    n = L.step_no
    t0 = time.time()
    work_say(f"⏳ {desc}")
    L.raw("", f"  [ステップ {n}] {desc}", "    $ " + " ".join(str(c) for c in cmd))
    rc, out = sh(cmd, priv=True)
    if rc != 0 and ok_check is not None and ok_check():
        L.raw(f"    (終了コード {rc} だったけど、終わったあとを 調べたら ちゃんと できて いたよ)")
        rc = 0
    P.bump()
    for line in clean_output(out):
        L.raw("    | " + line)
    dt = int(time.time() - t0)
    if rc == 0:
        L.raw(f"    => ✅ 成功 ({dt}秒)")
        return True
    L.raw(f"    => ❌ 失敗 (終了コード {rc} / {dt}秒)")
    L.errors.append(f"[ステップ {n}] {desc} (終了コード {rc})")
    if must:
        raise WriteFail(desc)
    return False


def live_fraction(text, total):
    """道具の 出力から 今の 作業の 進み具合 (0〜1) を 読む
       dd …「123456 bytes」/ rsync・wimlib …「45%」/ pv -n …「45」だけの 行"""
    text = text.replace("\r", "\n")
    m = re.findall(r"(?m)^(\d+) bytes", text)
    if m and total > 0:
        return min(1.0, int(m[-1]) / total)
    m = re.findall(r"(\d{1,3}(?:\.\d+)?)%", text)
    if m:
        return min(1.0, float(m[-1]) / 100)
    m = re.findall(r"(?m)^(\d{1,3})$", text)
    if m:
        return min(1.0, int(m[-1]) / 100)
    return None


def step_live(desc, cmd, must=True, total=None):
    """時間が かかる 道具 (dd・rsync・cmp・wimlib) 用。1 秒ごとに 進み具合を 読んで 見せるよ"""
    check_stop()
    L.step_no += 1
    n = L.step_no
    t0 = time.time()
    total = st.iso_bytes if total is None else total
    work_say(f"⏳ {desc}")
    work_info("📊 残り時間を 計算中…")
    L.raw("", f"  [ステップ {n}] {desc}", "    $ " + " ".join(str(c) for c in cmd))
    ps = P.ps if P.ps is not None else P.cur
    pe = P.pe if P.pe is not None else min(95, P.cur + 30)
    ps = max(ps, P.cur)
    P.ps = P.pe = None
    P.send(ps)
    p = popen(cmd, priv=True)
    buf = bytearray()
    lock = threading.Lock()

    def reader():
        while True:
            chunk = p.stdout.read1(65536) if hasattr(p.stdout, "read1") else p.stdout.read(4096)
            if not chunk:
                break
            with lock:
                buf.extend(chunk)
                if len(buf) > 262144:
                    del buf[:len(buf) - 131072]
    th = threading.Thread(target=reader, daemon=True)
    th.start()
    try:
        while p.poll() is None:
            time.sleep(1)
            with lock:
                text = buf[-16384:].decode("utf-8", errors="replace")
            f = live_fraction(text, total)
            el = time.time() - t0
            if f is not None:
                P.send(ps + (pe - ps) * f)
                info = f"📊 {int(f * 100)}%"
                if el >= 3 and f >= 0.02:
                    rem = el * (1 - f) / f
                    spd = f * total / el / 1000000 if total else 0
                    info += f" ・ 残り 約{fmt_sec(rem)}" + (f" ・ {spd:.1f} MB/s" if spd else "")
                else:
                    info += " ・ 残り時間を 計算中…"
            else:
                info = f"📊 経過 {fmt_sec(el)}"
            work_info(info)
        th.join(timeout=5)
    finally:
        _forget(p)
    if st.stop_req:
        raise Stopped()
    rc = p.returncode
    with lock:
        text = buf.decode("utf-8", errors="replace")
    lines = [ln for ln in text.replace("\r", "\n").split("\n")
             if ln.strip() and not re.search(r"[0-9]%\s", ln) and not re.fullmatch(r"\d{1,3}", ln.strip())]
    for ln in lines[-25:]:
        L.raw("    | " + ln)
    dt = int(time.time() - t0)
    work_info("")
    if rc == 0:
        P.send(pe)
        P.cap = 99
        L.raw(f"    => ✅ 成功 ({dt}秒)")
        return True
    L.raw(f"    => ❌ 失敗 (終了コード {rc} / {dt}秒)")
    L.errors.append(f"[ステップ {n}] {desc} (終了コード {rc})")
    if must:
        raise WriteFail(desc)
    return False


def pending_kb():
    """USB などに まだ 送って いない 量 (KB) … Dirty ＋ Writeback"""
    s = 0
    try:
        for line in open("/proc/meminfo"):
            if line.startswith(("Dirty:", "Writeback:")):
                s += int(line.split()[1])
    except (OSError, ValueError):
        pass
    return s


def kb_text(k):
    return f"{k / 1048576:.1f}GB" if k > 1048576 else f"{k // 1024}MB"


def flush_with_progress():
    """🧹 仕上げ: パソコンに たまって いる 分を USB に 送りきるまでを 見せるよ"""
    t0 = time.time()
    p0 = prev = pending_kb()
    prev_t = t0
    spd = 0
    p = popen(["sync"])
    try:
        while p.poll() is None:
            time.sleep(2)
            now = time.time()
            k = pending_kb()
            if now > prev_t and prev > k:
                spd = (spd + (prev - k) / (now - prev_t)) / 2
            prev, prev_t = k, now
            if spd > 0:
                txt = f"🧹 USB ：書込み {kb_text(k)} … 残り {fmt_sec(k / spd)} ・USB 抜かないで"
            else:
                txt = f"🧹 USB ：書込み {kb_text(k)} … 経過 {fmt_sec(now - t0)} ・USB 抜かないで"
            if p0 > 0:
                P.send(max(95, min(99, 95 + 4 * (p0 - k) // p0)))
            work_say("🧹 仕上げ中 … USB に 書き込んで いるよ")
            work_info(txt)
    finally:
        _forget(p)
    work_info("")
    L.raw(f"  仕上げ (USB に 送る): {fmt_sec(time.time() - t0)} (はじめの 送り残し {p0 // 1024}MB)")


# ==============================================================================
# 💾 ディスクの 判定 (システムが 使って いる ディスクは、絶対に 選ばせないよ)
# ==============================================================================
def dev_field(dev, field):
    return out_of(["lsblk", "-dno", field, dev]).split("\n")[0].strip()


def dev_bytes(dev):
    v = out_of(["lsblk", "-bdno", "SIZE", dev]).split("\n")[0].strip()
    return int(v) if v.isdigit() else 0


def parent_disks(src):
    src = src.split("[", 1)[0]
    if not os.path.exists(src):
        return []
    o = out_of(["lsblk", "-snlpo", "NAME,TYPE", src])
    return [ln.split()[0] for ln in o.splitlines() if len(ln.split()) >= 2 and ln.split()[1] == "disk"]


def system_disks():
    res = set()
    for mp in ("/", "/boot", "/boot/efi", "/home", "/usr", "/var"):
        src = out_of(["findmnt", "-no", "SOURCE", mp]).split("\n")[0]
        if src:
            res.update(parent_disks(src))
    try:
        for line in open("/proc/swaps").read().splitlines()[1:]:
            if line.startswith("/dev/"):
                res.update(parent_disks(line.split()[0]))
    except OSError:
        pass
    return res


def disk_of_path(path):
    o = out_of(["df", "--output=source", path]).splitlines()
    return parent_disks(o[-1].strip()) if o else []


def part_path(dev, n):
    """/dev/sdb + 1 → /dev/sdb1 、 /dev/nvme0n1 + 1 → /dev/nvme0n1p1"""
    return f"{dev}p{n}" if dev[-1:].isdigit() else f"{dev}{n}"


def data_label(dev):
    """データの 部屋の ラベル「USB(32GB)」/「Disk(500GB)」"""
    kind = "USB" if dev_field(dev, "RM") == "1" or dev_field(dev, "TRAN") == "usb" else "Disk"
    b = dev_bytes(dev) or st.usb_bytes
    return f"{kind}({int(b / 1000000000 + 0.5)}GB)"


def mounts_under(d):
    """フォルダーの 中で マウント されて いる ものを 深い 方から 出す (/proc/mounts を 直接 読む)"""
    res = []
    try:
        for line in open("/proc/mounts", encoding="utf-8", errors="replace"):
            parts = line.split()
            if len(parts) < 2:
                continue
            mp = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), parts[1])
            if mp == d or mp.startswith(d + "/"):
                res.append(mp)
    except OSError:
        pass
    return sorted(res, reverse=True)


def umount(mp):
    if not priv_ok(["umount", mp]):
        priv_quiet(["umount", "-l", mp])


def unmount_dev(dev):
    """USB の 全パーティションを アンマウント (自動マウント されたものも。数回 くり返すよ)"""
    if not os.path.exists(dev):
        return
    for _ in range(3):
        busy = False
        for line in out_of(["lsblk", "-lnpo", "NAME,MOUNTPOINT", dev]).splitlines():
            parts = line.split(None, 1)
            if len(parts) == 2 and parts[1].strip():
                busy = True
                if not priv_ok(["umount", parts[0]]):
                    priv_quiet(["umount", "-l", parts[0]])
        if not busy:
            break
        time.sleep(1)
    try:
        swaps = [ln.split()[0] for ln in open("/proc/swaps").read().splitlines()[1:] if ln.strip()]
    except OSError:
        swaps = []
    for part in out_of(["lsblk", "-lnpo", "NAME", dev]).split():
        if part in swaps:
            priv_quiet(["swapoff", part])


def dev_mounted(dev):
    return any(ln.strip() for ln in out_of(["lsblk", "-lnpo", "MOUNTPOINT", dev]).splitlines())


def clean_workspace():
    """作業フォルダーの お掃除 (マウントを 深い 方から 外して、フォルダーごと 消すよ)"""
    if os.path.isdir(WORK_DIR):
        for mp in mounts_under(WORK_DIR):
            umount(mp)
        if not priv_ok(["rm", "-rf", WORK_DIR]):
            shutil.rmtree(WORK_DIR, ignore_errors=True)
    # 前に 強制終了などで 残った 作業フォルダー (今 動いて いない もの だけ)
    for d in glob.glob(os.path.join(OFFICE, "work_*")) + glob.glob(os.path.join(APP_DIR, "ubt_work_*")):
        pid = d.rsplit("_", 1)[-1]
        if not pid.isdigit() or int(pid) == os.getpid():
            continue
        try:
            os.kill(int(pid), 0)
            continue
        except OSError:
            pass
        for mp in mounts_under(d):
            umount(mp)
        priv_quiet(["rm", "-rf", d])
        L.raw(f"  🧹 前に 残って いた 作業フォルダーを お片付け: {d}")
    for f in glob.glob(os.path.join(OFFICE, "jikkyo_*.txt")):      # V84 までの 実況ファイル
        try:
            os.remove(f)
        except OSError:
            pass


def work_dir():
    os.makedirs(WORK_DIR, exist_ok=True)
    return WORK_DIR


def wpath(*names):
    return os.path.join(WORK_DIR, *names)


def hide_persist_part(part):
    """保存領域に「自動で つながない (63)」の 印 (GPT の 時 だけ)"""
    if not os.path.exists(part):
        return
    disk = "/dev/" + out_of(["lsblk", "-no", "PKNAME", part]).split("\n")[0].strip()
    try:
        num = open(f"/sys/class/block/{os.path.basename(part)}/partition").read().strip()
    except OSError:
        return
    pt = out_of(["blkid", "-p", "-o", "value", "-s", "PTTYPE", disk], priv=True)
    before = [ln.split()[0] for ln in out_of(["lsblk", "-lnpo", "NAME,TYPE", disk]).splitlines()
              if len(ln.split()) == 2 and ln.split()[1] == "part"]
    if num and pt == "gpt" and priv_ok(["sgdisk", "-A", f"{num}:set:63", disk]):
        L.kv("保存領域の印", "自動でつながない(63)")
        # sgdisk は 表を 読み直させるので、部屋 (sdX1…) が いったん 消えて また 現れるよ → 戻るまで 待つ
        priv_quiet(["udevadm", "settle"])
        for p in before:
            for _ in range(15):
                if os.path.exists(p):
                    break
                time.sleep(1)
                priv_quiet(["partx", "-u", disk])


# ==============================================================================
# 🔐 管理者の 許可 (sudo)
#   ① もう 通って いれば そのまま ② ログインの 鍵束 (cute-GPG-password で しまった もの)
#   ③ だめなら パスワードの 窓 (3 回まで)
#   通った あとは、見守り係が 50 秒ごとに 延長するよ (長い 書き込みの 途中で 切れない ように)
# ==============================================================================
def get_sudo():
    if sudo_alive():
        return True
    if have("secret-tool"):
        r = subprocess.run(["secret-tool", "lookup", "service", "cute-sudo-password", "user", REAL_USER],
                           capture_output=True, text=True)
        pw = r.stdout.rstrip("\n") if r.returncode == 0 else ""
        ok = bool(pw) and sudo_validate(pw)
        pw = ""
        if ok:
            return True
    for n in (1, 2, 3):
        pw = ui(ui_entry, f"🔐 cute-USB-write ・ パスワード ({n}/3)",
                mk(P_PINK, "🔐 ログインの パスワードを 入れてね", "large") + "\n" +
                mk(P_GRAY, "USB を 作るのに、管理者の 許可が いるよ"), True, "OK 🌸", "やめる")
        if pw is None:
            return False
        ok = sudo_validate(pw)
        pw = ""
        if ok:
            return True
        if n < 3:
            gui_msg("warning", mk(P_GOLD, "🔐 パスワードが ちがう みたい…", "large") + f"\nもう 一度 入れてね (あと {3 - n} 回)")
    return False


def sudo_keeper():
    while True:
        time.sleep(50)
        if subprocess.run(["sudo", "-n", "-v"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode != 0 and st.pw:
            sudo_validate(st.pw)


# ==============================================================================
# 🧰 必要な 道具 (足りない 時 だけ、聞かずに 自動で 入れるよ)
# ==============================================================================
TOOL_PKG = {
    "parted": "parted", "sgdisk": "gdisk", "sfdisk": "fdisk", "wipefs": "util-linux",
    "mkfs.vfat": "dosfstools", "mkfs.ntfs": "ntfs-3g", "mkfs.ext4": "e2fsprogs", "rsync": "rsync",
    "7z": "p7zip-full", "wimlib-imagex": "wimtools", "mcopy": "mtools", "grub-install": "grub-common",
    "curl": "curl", "xdotool": "xdotool", "qemu-system-x86_64": "qemu-system-x86", "setfacl": "acl",
    "mkfs.exfat": "exfatprogs", "syslinux": "syslinux", "extlinux": "extlinux", "pv": "pv",
    "secret-tool": "libsecret-tools", "xdg-open": "xdg-utils", "file": "file", "xprop": "x11-utils",
    "xinput": "xinput", "fatlabel": "dosfstools",
}
MUST_TOOLS = ["parted", "sgdisk", "wipefs", "mkfs.vfat", "mkfs.ntfs", "mkfs.ext4", "rsync", "7z", "mcopy", "grub-install"]


def apt_install(pkgs, title="道具の準備"):
    """apt で 入れる (作業ダイアログ・途中で 止めない)"""
    work_open(title, "📦 道具の 一覧を 更新して いるよ (apt update)", can_stop=False, real_bar=False)
    try:
        sh(["apt-get", "update", "-qq"], priv=True, check_stop=False)
        work_say("📦 道具を 入れて いるよ: " + " ".join(pkgs))
        sh(["env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "install", "-y"] + list(pkgs), priv=True, check_stop=False)
    finally:
        work_close()


def check_tools():
    pkgs = []
    for c, p in TOOL_PKG.items():
        if not have(c):
            pkgs.append(p)
    for d, p in (("/usr/lib/grub/i386-pc", "grub-pc-bin"), ("/usr/lib/syslinux/modules/bios", "syslinux-common"),
                 ("/usr/lib/grub/x86_64-efi", "grub-efi-amd64-bin")):
        if not os.path.isdir(d):
            pkgs.append(p)
    if not os.path.isdir("/usr/share/ovmf") and not os.path.isdir("/usr/share/OVMF"):
        pkgs.append("ovmf")
    if have("qemu-system-x86_64"):
        r = sh(["qemu-system-x86_64", "-display", "help"], check_stop=False)[1]
        if "gtk" not in r.split() and sh(["apt-cache", "show", "qemu-system-gui"], check_stop=False)[0] == 0:
            pkgs.append("qemu-system-gui")
    if "libfuse.so.2" not in out_of(["ldconfig", "-p"]):
        pkgs.append("libfuse2t64" if sh(["apt-cache", "show", "libfuse2t64"], check_stop=False)[0] == 0 else "libfuse2")
    pkgs = sorted(set(pkgs))
    if pkgs:
        apt_install(pkgs)
    miss = [c for c in MUST_TOOLS if not have(c)]
    if miss:
        gui_msg("error", mk(P_RED, "❌ どうしても 無いと 困る 道具が そろわなかったよ", "large") + "\n" + esc(" ".join(miss)) +
                "\n" + mk(P_GRAY, "sudo apt install parted gdisk dosfstools ntfs-3g e2fsprogs rsync p7zip-full mtools grub-common grub-pc-bin grub-efi-amd64-bin wimtools"))
        return False
    return True


def block_snap():
    """🚫 Snap の 根絶やし ＆ ブロック (はじめの 1 回だけ 聞くよ)"""
    pref = "/etc/apt/preferences.d/nosnap.pref"
    has_snap = sh(["dpkg", "-s", "snapd"], check_stop=False)[0] == 0
    if not has_snap and os.path.isfile(pref):
        return
    if CFG["SNAP_BLOCK"] == "ask":
        yes = gui_ask(mk(P_PEACH, "🚫 Snap を 消して、もう 入らない ように ブロック する？", "large") + "\n\n" +
                      mk(P_GRAY, "この パソコンの 設定 (/etc/apt) が 変わるよ。答えは 設定ファイルに 覚えて おくね") + "\n" +
                      mk(P_GRAY, "あとで 変えたい 時は 管理室 (~/.Cute-Management-Office/cute-USB-write) の 設定.conf の SNAP_BLOCK を ask に してね"),
                      "ブロックする", "しない")
        CFG["SNAP_BLOCK"] = "yes" if yes else "no"
        save_settings()
    if CFG["SNAP_BLOCK"] != "yes":
        return
    if has_snap:
        sh(["env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "purge", "-y", "snapd"], priv=True, check_stop=False)
    if not os.path.isfile(pref):
        tmp = wpath("nosnap.pref")
        with open(tmp, "w") as f:
            f.write("Package: snapd\nPin: release a=*\nPin-Priority: -10\n")
        sh(["install", "-m", "0644", tmp, pref], priv=True, check_stop=False)
        os.remove(tmp)


def check_update():
    """🤖 新しい 版の 確認 (UPDATE_CHECK_URL が 空なら お休み)"""
    if not UPDATE_CHECK_URL:
        L.raw("  🤖 自動UPDATE確認: 確認先が 未設定なので お休み")
        return
    latest = out_of(["curl", "-fsSL", "--max-time", "5", UPDATE_CHECK_URL]).split("\n")[0].strip()
    if latest and latest != TOOL_VER:
        gui_msg("info", mk(P_GOLD, f"🤖 新しい 版 {latest} が あるよ！", "large") + f"\n(今は {TOOL_VER})")

# ==============================================================================
# 📀 ① ISO / img を 選ぶ
# ==============================================================================
def pick_iso():
    """選んだら True。やめたら False (st.pick_canceled = ファイルの 窓で やめた)"""
    st.reset_iso()
    st.pick_canceled = False
    if st.preset_iso and os.path.isfile(st.preset_iso):
        st.iso_path = os.path.realpath(st.preset_iso)
        st.preset_iso = ""
        st.iso_from_preset = True
        return True
    # このフォルダーの いちばん 新しい ISO / img を すぐ 選べるよ
    cands = [f for f in glob.glob(os.path.join(APP_DIR, "*")) if os.path.isfile(f) and f.lower().endswith((".iso", ".img"))]
    if cands:
        newest = max(cands, key=os.path.getmtime)
        k = ask_menu("どの ISO を書く？", mk(P_PINK, "💿 どの ISO / img を USB に 書く？", "large"), "newest", [
            ("newest", "💿 この フォルダーの いちばん 新しい ISO / img",
             f"{os.path.basename(newest)} ({time.strftime('%m/%d %H:%M', time.localtime(os.path.getmtime(newest)))}・{gb_text(os.path.getsize(newest))})"),
            ("dialog", "📂 ファイルを 選ぶ 窓で 選ぶ", "ほかの 場所の ISO / img を 選ぶよ")])
        if k is None:
            return False
        if k == "newest":
            st.iso_path = os.path.realpath(newest)
            return True
    time.sleep(2)            # 約束: ファイルを 選ぶ 窓は 少し 待ってから 開く
    path = ui(ui_file, "💿 USB に 書き込む ISO / img を 選んでね", APP_DIR)
    if not path:
        st.pick_canceled = True
        return False
    if not os.path.isfile(path):
        gui_msg("error", mk(P_RED, "❌ ファイルが 見つからないよ") + "\n" + esc(path))
        return False
    st.iso_path = os.path.realpath(path)
    return True


# ==============================================================================
# 🔎 ② ISO を 調べる (中身の 一覧・起動の しくみ・いちばん 大きい ファイル)
# ==============================================================================
def list_7z(iso, udf=False):
    """7z で 中身の 一覧を 読む → [(大きさ, パス)] (フォルダーは -1)"""
    cmd = ["7z", "l"] + (["-tudf"] if udf else []) + ["-slt", "-ba", iso]
    rc, o = sh(cmd, check_stop=False)
    res = []
    path, folder, size = None, "", 0
    for line in o.splitlines() + [""]:
        if line.startswith("Path = "):
            path = line[7:]
        elif line.startswith("Folder = "):
            folder = line[9:].strip()
        elif line.startswith("Size = "):
            try:
                size = int(line[7:].strip() or 0)
            except ValueError:
                size = 0
        elif not line.strip():
            if path is not None:
                res.append((-1 if folder == "+" else size, path))
            path, folder, size = None, "", 0
    return res


def read_bytes(path, off, n, priv=False):
    if priv:
        rc, o = sh(["dd", f"if={path}", "bs=1", f"skip={off}", f"count={n}", "status=none"], priv=True, check_stop=False)
        return o.encode("latin-1", errors="ignore") if rc == 0 else b""
    try:
        with open(path, "rb") as f:
            f.seek(off)
            return f.read(n)
    except OSError:
        return b""


def dev_read(dev, off, n):
    """USB (root しか 読めない) から バイトを 読む (sudo の dd → 16 進で 受け取る)"""
    rc, o = sh(["sh", "-c", f"dd if='{dev}' bs=512 skip={off // 512} count={(off % 512 + n + 511) // 512} iflag=direct status=none 2>/dev/null | od -An -v -tx1"],
               priv=True, check_stop=False)
    try:
        data = bytes.fromhex("".join(o.split()))
    except ValueError:
        return b""
    s = off % 512
    return data[s:s + n]


def rescue_iso_gpt(iso):
    """新しい CUTE_RESCUE.iso (GPT ＋ MBR) か … MBR の 1 番目 か 4 番目の 部屋が 0xEE"""
    b = read_bytes(iso, 450, 49)
    return len(b) == 49 and 0xEE in (b[0], b[16], b[32], b[48])


def analyze_iso(iso):
    st.iso_kind, st.iso_label = "other", ""
    st.iso_hybrid = st.iso_efi = st.iso_bios = st.iso_layered = st.iso_winrec = False
    st.iso_maxfile, st.iso_maxname, st.live_type = 0, "", ""
    st.img_fs = st.img_fslabel = st.img_rescue_boot = ""
    st.iso_bytes = os.path.getsize(iso)
    sig = read_bytes(iso, 510, 2) == b"\x55\xaa"
    if iso.lower().endswith(".img"):
        # 💾 img は 中を 調べず、DD で そのまま 書くよ (表の 形で 作り方が 決まる)
        st.iso_kind = "img"
        st.iso_label = out_of(["blkid", "-p", "-o", "value", "-s", "PTTYPE", iso])
        if not st.iso_label:
            st.img_fs = out_of(["blkid", "-p", "-o", "value", "-s", "TYPE", iso])
            st.img_fslabel = out_of(["blkid", "-p", "-o", "value", "-s", "LABEL", iso])
            if st.img_fslabel == "CUTE_RESCUE" and have("mdir"):
                rc = subprocess.run(["mdir", "-b", "-i", iso, "::/.cute_rescue_boot"], env=dict(_env(), MTOOLS_SKIP_CHECK="1"),
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
                st.img_rescue_boot = "1" if rc == 0 else "0"
        st.iso_hybrid = sig
        return
    st.iso_label = out_of(["blkid", "-p", "-o", "value", "-s", "LABEL", iso])
    lst = list_7z(iso)
    lst_udf = list_7z(iso, udf=True)
    if len(lst_udf) > len(lst):             # Windows の ISO は UDF 側に だけ 中身が ある ことが あるよ
        lst = lst_udf
    names = [p.replace("\\", "/") for _, p in lst]
    low = [n.lower() for n in names]

    def has(rx):
        r = re.compile(rx, re.I)
        return any(r.search(n) for n in names)
    if has(r"^(\.cute_rescue_boot|cute-room\.cfg)$"):
        st.iso_kind = "rescue"
    elif has(r"^sources/install\.(wim|esd|swm)$") or (has(r"^bootmgr$") and has(r"^efi/microsoft/")):
        st.iso_kind = "windows"
        st.iso_winrec = not has(r"^sources/install\.(wim|esd|swm)$")
    elif has(r"^casper/(vmlinuz|filesystem)"):
        st.iso_kind, st.live_type = "linux", "casper"
    elif has(r"^live/(vmlinuz|filesystem)"):
        st.iso_kind, st.live_type = "linux", "live"
    elif has(r"^(boot/grub/grub\.cfg|isolinux/isolinux\.cfg)$") and has(r"(vmlinuz|bzimage|linux)") \
            and not any("acronis" in n for n in low) and "acronis" not in st.iso_label.lower():
        st.iso_kind = "linux"
    st.iso_efi = has(r"^efi/boot/bootx64\.efi$")
    st.iso_layered = has(r"^casper/minimal(\.[a-z0-9-]+)*\.squashfs$")
    st.iso_bios = has(r"^(isolinux/isolinux\.bin|bootmgr|boot/grub/i386-pc/|syslinux/)")
    st.iso_hybrid = sig
    if lst:
        big = max(lst, key=lambda x: x[0])
        st.iso_maxfile, st.iso_maxname = max(0, big[0]), big[1]


def kind_text():
    if st.iso_kind == "rescue":
        return "🧱 CUTE_RESCUE (救済セットの ISO)"
    if st.iso_kind == "img":
        if st.iso_label:
            return f"💾 ディスクイメージ (img・表の形: {st.iso_label})"
        return f"💾 ディスクイメージ (img・表の形: なし・部屋 1 つ ({st.img_fs} {st.img_fslabel}))" if st.img_fs else "💾 ディスクイメージ (img)"
    if st.iso_kind == "windows":
        return "🩺 Windows 修復ディスク (回復環境)" if st.iso_winrec else "🪟 Windows インストールメディア"
    if st.iso_kind == "linux":
        return f"🐧 Linux ライブ ({st.live_type or 'その他'})"
    return "🛡️ その他 (Acronis など)"


def log_iso_info():
    L.section("🔎 ISO を 調べた 結果")
    L.kv("ファイル", st.iso_path)
    L.kv("ラベル", st.iso_label or "(なし)")
    L.kv("大きさ", f"{gb_text(st.iso_bytes)} ({st.iso_bytes} バイト)")
    L.kv("種類", kind_text())
    L.kv("UEFI起動", "あり" if st.iso_efi else "なし")
    L.kv("BIOS起動", "あり" if st.iso_bios else "なし")
    L.kv("DD書込み", "できる" if st.iso_hybrid else "できない")
    L.kv("最大ファイル", f"{st.iso_maxname} ({gb_text(st.iso_maxfile)})")


def iso_info_dialog():
    """判別 結果を 見せる。次へ = True / 一つ前へ・最初の画面へ = False (× ・ おわる は すぐ 終わる)"""
    note = ""
    k = st.iso_kind
    if k == "rescue":
        icon, kind, col = "🧱", "CUTE_RESCUE (救済セットの ISO)", P_MINT
        plan = "💽 DD (そのまま) で 書くよ (BIOS ＋ UEFI で 救済 だけで 起動)"
        note = ("✨ 新しい CUTE_RESCUE.iso (GPT ＋ MBR) だよ。USB に DD で 書いても、BIOS ＋ UEFI で Windows の 修復が 動くよ"
                if rescue_iso_gpt(st.iso_path) else
                "⚠️ 古い CUTE_RESCUE.iso だよ。UEFI の Windows 修復は DD だと 0xc000000e に なるよ。handmade 5.11.297 以降で 作り直すと USB でも 動くよ")
    elif k == "img":
        icon, kind, col = "💾", "ディスクイメージ (img)", P_PEACH
        plan = "💽 表の形で 作り方が 決まるよ: MBR → DD ＋ データ ／ GPT → DD ＋ 保存場所 (ext4・DATE)"
    elif k == "windows":
        icon, kind, col = "🪟", "Windows インストールメディア", P_BLUE
        plan = "🪟 NTFS方式 / 🎀 FAT32方式 から 選べるよ"
        note = "💡 修復に 使う 時: 中の boot.wim が 古いと 0xc000000e・最初の 画面に 戻る ことが あるよ (修復ディスクの ISO が いちばん 確か)"
        if st.iso_winrec:
            icon, kind = "🩺", "Windows 修復ディスク (回復環境)"
            note = "🩺 修復 だけの ディスクだよ (インストールは できない)・いちばん 確かな 修復"
    elif k == "linux":
        icon, kind, col = "🐧", f"Linux ライブ ({st.live_type or 'その他'})", P_MINT
        plan = "🌸 ふんわり標準方式 / 💽 DD / 🧸 ISO まるごと置き方式 から 選べるよ"
    else:
        icon, kind, col = "🛡️", "その他 (Acronis など)", P_PEACH
        plan = ("💽 DD (＋データ) ⭐ / 📂 普通の書き方 (FAT32 ＋データ) から 選べるよ" if st.iso_hybrid
                else "📂 ESPコピーで 書くよ (そのまま 書いても 起動しない 形の ISO だったよ)")

    def yn(v, a="あり", b="なし"):
        return mk(P_MINT, a) if v else mk(P_GOLD, b)
    t = (mk(col, f"{icon} {kind}", "x-large") + "\n\n" +
         mk(P_PINK, "📀 ファイル") + "  " + esc(os.path.basename(st.iso_path)) + "\n" +
         mk(P_PINK, "🏷️ ラベル") + "    " + esc(st.iso_label or "(なし)") + "\n" +
         mk(P_PINK, "📏 大きさ") + "    " + esc(gb_text(st.iso_bytes)) + "\n" +
         mk(P_PINK, "⚡ UEFI起動") + "  " + yn(st.iso_efi) + "     " + mk(P_PINK, "🕰️ BIOS起動") + "  " + yn(st.iso_bios) + "\n" +
         mk(P_PINK, "💽 DD書込み") + "  " + (mk(P_MINT, "できる") if st.iso_hybrid else mk(P_LAV, "できない")))
    if st.iso_maxfile > 4294967295:
        t += "\n" + mk(P_PINK, "🐘 4GB超え") + "   " + mk(P_GOLD, f"{st.iso_maxname} ({gb_text(st.iso_maxfile)})")
    t += "\n\n" + mk(P_LAV, "🎀 " + plan)
    if note:
        t += "\n" + mk(P_GOLD, note)
    st.menu_action = "back"
    btns = ["🏠 最初の画面へ"]
    if not st.iso_from_preset:
        btns.append("↩️ 一つ前へ")
    btns += ["やめる (終了)" if st.iso_from_preset else "☕ おわる", "次へ 🌸"]
    r = ui(ui_question, t, btns, 640)
    if r == "次へ 🌸":
        return True
    if r == "🏠 最初の画面へ":
        st.menu_action = "home"
        return False
    if r == "↩️ 一つ前へ":
        return False
    raise QuitApp()


# ==============================================================================
# 💾 ③ USB を 選ぶ (🔒 = システムが 使って いる ディスク / ISO が 入って いる ディスク)
#   戻り値: "ok" = 選んだ / "back" = 戻る / "again" = 一覧の 更新
# ==============================================================================
def list_usb():
    devs = []
    names = out_of(["lsblk", "-dnpo", "NAME"]).split()
    for d in names + [t for t in TEST_DEVS if t not in names]:
        b = os.path.basename(d)
        if d not in TEST_DEVS:
            if re.match(r"^(loop|sr|zram|ram|fd)", b):
                continue
            if dev_field(d, "TYPE") != "disk":
                continue
            if dev_field(d, "TRAN") != "usb" and dev_field(d, "RM") != "1":
                continue
        if dev_bytes(d) == 0:
            continue
        devs.append(d)
    return devs


def pick_usb(title="書き込む USB を えらんでね"):
    sysd = system_disks()
    iso_disk = disk_of_path(st.iso_path)[0] if st.iso_path and disk_of_path(st.iso_path) else ""
    st.usb_dev = ""
    items, locked, devs = [], {}, {}
    first_ok = None
    for i, d in enumerate(list_usb(), 1):
        size, model = dev_field(d, "SIZE"), dev_field(d, "MODEL")
        now = "/".join(" ".join(ln.split()) for ln in out_of(["lsblk", "-lnpo", "FSTYPE,LABEL", d]).splitlines() if ln.strip())[:60]
        key = str(i)
        devs[key] = d
        if d in sysd:
            locked[key] = "今 動いて いる システムが 使って いるよ"
        elif iso_disk and d == iso_disk:
            locked[key] = "書き込む ISO が 入って いるよ"
        if key in locked:
            items.append((key, f"🔒 {d} ({size})", "選べないよ: " + locked[key]))
        else:
            first_ok = first_ok or key
            items.append((key, f"🍀 {d} ({size}) {model or '(名前なし)'}", "今の中身: " + (now or "(からっぽ)")))
    t = mk(P_PINK, "💾 " + title, "large") + "\n" + mk(P_GRAY, "🔒 は 選べないよ (システムが 使って いる ディスク / ISO が 入って いる ディスク)")
    if not items:
        t += "\n" + mk(P_GOLD, "USB が 見つからなかったよ。挿してから 🔄 一覧を 更新 を 押してね")
        items.append(("none", "(USB が 見つからないよ)", "挿してから 🔄 を 押してね"))
    k = ask_menu(title, t, first_ok, items, extra="🔄 一覧を 更新")
    if k is None:
        return "back"
    if k in ("__extra", "none"):
        return "again"
    if k in locked:
        gui_msg("error", mk(P_RED, "🔒 その ディスクは 選べないよ") + "\n" + esc(locked[k]))
        return "again"
    st.usb_dev = devs[k]
    st.usb_bytes = dev_bytes(st.usb_dev)
    if dev_mounted(st.usb_dev):              # 選んだら すぐ、自動マウントを 外すよ (中身は まだ 消さない)
        unmount_dev(st.usb_dev)
    if st.iso_path and st.usb_bytes <= st.iso_bytes:
        gui_msg("error", mk(P_RED, "❌ USB が ISO より 小さいよ") + f"\nUSB {esc(gb_text(st.usb_bytes))} ／ ISO {esc(gb_text(st.iso_bytes))}\nもっと 大きい USB を 選んでね")
        return "again"
    return "ok"


def pick_usb_loop(title=None):
    while True:
        r = pick_usb(title) if title else pick_usb()
        if r != "again":
            return r == "ok"


# ==============================================================================
# 🎀 ④ 作り方を 選ぶ
#   決まった ことは st.scheme (gpt / mbr / dd)・st.method・保存領域・データの 部屋 に 入るよ
#   戻り値 False … 自分で 戻った (st.plan_err = True なら「作れない 組み合わせ」)
# ==============================================================================
def choose_plan():
    st.reset_plan()
    k = st.iso_kind
    if k == "rescue":
        st.method, st.scheme, st.dd_only, st.data_fs = "dd", "dd", True, "none"
        L.raw("  作り方: CUTE_RESCUE.iso → DD だけ (" + ("GPT ＋ MBR" if rescue_iso_gpt(st.iso_path) else "古い 形 (MBR だけ)") + ")")
        return True
    if k == "img":
        return choose_img()
    if k == "windows":
        t = (mk(P_BLUE, "🪟 Windows の 作り方を えらんでね", "large") + "\n" +
             mk(P_GRAY, "💡 UEFI:NTFS は「UEFI の パソコンで NTFS から 起動する ための 小さな 係」だよ") + "\n" +
             mk(P_GRAY, "   MBR でも 付けるから、BIOS と UEFI の 両方で 起動 できるよ") + "\n" +
             mk(P_LAV, "💡 迷ったら ⭐。UEFI の 設定で 起動 できない 時は FAT32方式 を 試してね"))
        r = ask_menu("作り方 (Windows)", t, "ntfs_gpt", [
            ("ntfs_mbr", "🪟 NTFS方式・MBR (BIOS + UEFI)", "[NTFS] + [UEFI:NTFS]  古い パソコンでも 起動"),
            ("ntfs_gpt", "🪟 NTFS方式・GPT (UEFI)", "[NTFS] + [UEFI:NTFS]  ⭐ Windows 11 の おすすめ"),
            ("fat_mbr", "🎀 FAT32方式・MBR (BIOS + UEFI)", "[FAT32]  install.wim は 自動で 分割"),
            ("fat_gpt", "🎀 FAT32方式・GPT (UEFI)", "[FAT32]  install.wim は 自動で 分割")])
        if r is None:
            return False
        st.method = "win_ntfs" if r.startswith("ntfs") else "win_fat32"
        st.scheme = "gpt" if r.endswith("gpt") else "mbr"
        return True
    if k == "linux":
        return choose_linux()
    return choose_other()


def choose_img():
    pt = st.iso_label
    if st.usb_bytes and st.usb_bytes < st.iso_bytes:
        gui_msg("error", mk(P_RED, "❌ USB が img より 小さいよ") + "\n" + esc(f"{gb_text(st.usb_bytes)} < {gb_text(st.iso_bytes)}"))
        st.plan_err = True
        return False
    t = mk(P_PEACH, "💾 img の 作り方を えらんでね", "large") + "\n" + mk(P_GRAY, f"img の 表の 形: {pt or '不明'}  (dos = MBR ／ gpt = GPT)")
    items = [("img_dd", "💽 DD だけ (そのまま)", "何も 足さない・USB イメージライターと 同じ")]
    default = "img_dd"
    if pt == "dos":
        items.append(("img_mbr", "💽 MBR: DD ＋ 拡張・論理の データ", "[img][拡張: ext4 DATE] 残り 全部を データに  ⭐"))
        default = "img_mbr"
    elif pt == "gpt":
        items.append(("img_gpt", "💽 GPT: DD ＋ 保存場所", "[img][保存場所: ext4 DATE] 大きさを えらべるよ  ⭐"))
        default = "img_gpt"
    elif st.img_fs:
        t += "\n" + mk(P_GRAY, f"表が 無い img だよ (中身: {st.img_fs} {st.img_fslabel})。USB に 表を 作って、① の 部屋に 入れられるよ")
        if st.img_fslabel == "CUTE_RESCUE" and st.img_rescue_boot == "0":
            t += ("\n" + mk(P_GOLD, "⚠️ 古い CUTE_RESCUE.img だよ (起動の 部品 なし)。書いても この USB だけでは 起動 しないよ") +
                  "\n" + mk(P_GOLD, "   handmade (5.11.166 から) の [2] → [4] で 作り直してから 書いてね"))
        elif st.img_fslabel == "CUTE_RESCUE":
            t += "\n" + mk(P_MINT, "🔌 CUTE_RESCUE だよ。MBR で 書くと BIOS でも UEFI でも 救済 だけで 起動 できるよ")
        items.append(("wrap_mbr", "📦 MBR: [img の 部屋] ＋ 拡張・論理の データ", f"[① {st.img_fs}][拡張: ext4 DATE] 残り 全部を データに  ⭐"))
        items.append(("wrap_gpt", "📦 GPT: [img の 部屋] ＋ 保存場所", f"[① {st.img_fs}][保存場所: ext4 DATE] 大きさを えらべるよ"))
        default = "wrap_mbr"
    else:
        t += "\n" + mk(P_GOLD, "⚠️ 表の 形が わからないので、DD だけ に なるよ")
    r = ask_menu("作り方 (img)", t, default, items)
    if r is None:
        return False
    if r == "img_mbr":
        st.method, st.scheme, st.data_fs = "dd", "mbr", "ext4"
    elif r == "img_gpt":
        st.method, st.scheme, st.dd_persist = "dd", "gpt", True
        if not ask_persistence():
            return False
    elif r == "wrap_mbr":
        st.method, st.scheme, st.data_fs = "img_wrap", "mbr", "ext4"
    elif r == "wrap_gpt":
        st.method, st.scheme, st.dd_persist = "img_wrap", "gpt", True
        if not ask_persistence():
            return False
    else:
        st.method, st.scheme, st.dd_only = "dd", "dd", True
    L.raw(f"  作り方: img → {r} (表の 形: {pt or '不明'})")
    return True


def choose_linux():
    st.linux_fs = "fat"
    t = mk(P_MINT, "🐧 Linux の 作り方を えらんでね", "large")
    if st.iso_maxfile > 4294967295:
        st.linux_fs = "ntfs"
        t += ("\n" + mk(P_GOLD, f"🐘 4GB を 超える ファイルが あるよ: {st.iso_maxname} ({gb_text(st.iso_maxfile)})") +
              "\n" + mk(P_GRAY, "   ふんわり標準方式は NTFS で 作るよ (ISO まるごと置き方式なら そのまま 入るよ)"))
    t += "\n" + mk(P_GRAY, "💡 ふんわり標準方式は、BIOS は Syslinux・UEFI は ISO の 中の GRUB で 起動するよ")
    std_parts = "[NTFS] (+ 保存領域) + [UEFI:NTFS]" if st.linux_fs == "ntfs" else "[FAT32] (+ 保存領域)"
    has_win = bool(st.win_isos)
    items = []
    default = "std_mbr"
    if st.from_cute:
        t += "\n\n" + mk(P_PINK, "🌸 この USB に 入る もの", "large") + "\n" + mk(P_MINT, "🐧 Cute (ライブ・日本語・update できる・install も できる)")
        for x in st.win_isos:
            t += "\n" + mk(P_BLUE, f"🪟 {os.path.basename(x)} (自分の 部屋に)")
        for x in st.cute_extras:
            t += "\n" + mk(P_PEACH, f"🛡️ {x} (Cute の 起動メニューに)")
        t += "\n" + mk(P_LAV, "💻 This PC (この パソコンの Windows / Linux へ)")
        std_parts = "[本体 (4GB を こえたら 自動で NTFS)] ＋ 保存領域" + (" ＋ 🪟 Windows の 部屋" if has_win else "")
        items += [("original", "🌸 Cute オリジナル (MBR・BIOS + UEFI)", std_parts + "  ⭐ おすすめ"),
                  ("std_gpt", "🌸 ふんわり標準方式・GPT (UEFI だけ)", std_parts)]
        default = "original"
    else:
        items.append(("std_mbr", "🌸 ふんわり標準方式・MBR (BIOS + UEFI)", std_parts + ("" if st.iso_layered else "  ⭐ おすすめ")))
        items.append(("std_gpt", "🌸 ふんわり標準方式・GPT (UEFI)", std_parts))
    if has_win:
        t += "\n" + mk(P_GRAY, "(Windows も 入れるので、Windows の 部屋が 作れる 書き方 だけを 出して いるよ)")
    else:
        if st.iso_hybrid:
            items.append(("dd_only", "💽 DD だけ (ISO を そのまま)", "[ISO] 何も 足さない・USB イメージライターと 同じ"))
            items.append(("dd", "💽 DD (＋データ)", "[ISO][5M EFI][拡張: データ]"))
        else:
            t += "\n" + mk(P_LAV, "(この ISO は そのまま 書いても 起動しない 形なので、DD は 選べないよ)")
        if st.live_type in ("casper", "live"):
            if st.iso_layered:
                items.append(("isofile", "🧸 ISO まるごと置き方式・MBR (BIOS + UEFI)",
                              "[FAT32 起動][ext4 ISO 置き場][拡張: データ (形は 選べる)][保存領域]  ⭐ 新しい Ubuntu に おすすめ"))
                if not st.from_cute:
                    default = "isofile"
                t += "\n" + mk(P_MINT, "🧸 この ISO は 新しい Ubuntu の 3枚重ねの 形だよ → ISO まるごと置き方式が おすすめ")
            else:
                items.append(("isofile", "🧸 ISO まるごと置き方式・MBR (BIOS + UEFI)", "[FAT32 起動][ext4 ISO 置き場][拡張: データ (形は 選べる)][保存領域]"))
            items.append(("isofile_gpt", "🧸 ISO まるごと置き方式・GPT (UEFI)", "[FAT32 起動 (EFI)][ext4 ISO 置き場][データ (形は 選べる)][保存領域]"))
    r = ask_menu("作り方 (Linux)", t, default, items)
    if r is None:
        return False
    m = {"original": ("linux_copy", "mbr"), "std_mbr": ("linux_copy", "mbr"), "std_gpt": ("linux_copy", "gpt"),
         "dd": ("dd", "dd"), "dd_only": ("dd", "dd"), "isofile": ("linux_isofile", "mbr"), "isofile_gpt": ("linux_isofile", "gpt")}
    st.method, st.scheme = m[r]
    st.cute_original = r == "original"
    st.dd_only = r == "dd_only"
    if not ask_win_rooms():
        return False
    if st.win_rooms_mb > 0 and st.iso_bytes + st.win_rooms_mb * 1048576 + 512 * 1048576 > st.usb_bytes:
        gui_msg("error", mk(P_RED, "❌ USB が 小さすぎて、Windows の 部屋が 入らないよ", "large") +
                f"\nいる 大きさ: 約 {gb_text(st.iso_bytes + st.win_rooms_mb * 1048576 + 512 * 1048576)} ／ USB: {gb_text(st.usb_bytes)}")
        st.plan_err = True
        return False
    if st.method in ("linux_isofile", "linux_copy") or st.dd_persist:
        if not ask_persistence():
            return False
    if st.method == "linux_isofile":
        if not ask_ext4_data_fs():
            return False
    if st.method == "dd" and st.dd_only:
        st.data_fs = "none"
    elif st.method == "dd":
        if not ask_data_fs():
            return False
        if st.dd_persist and st.persist_mb > 0:
            check_iso_persistent()
    return True


def choose_other():
    if st.iso_hybrid:
        t = (mk(P_PEACH, "🛡️ Acronis などの 作り方を えらんでね", "large") + "\n" +
             mk(P_GRAY, "💡 Acronis は DD が いちばん 確実だよ") + "\n" +
             mk(P_LAV, "💡 普通の書き方は [FAT32] ＋ 拡張・論理で 残りを データに するよ (挑戦用)") + "\n" +
             mk(P_LAV, "   BIOS は 1CuteOS と 同じ やり方 (GRUB → dat2 / dat3 / dat4) で 起動するよ"))
        r = ask_menu("作り方 (Acronis など)", t, "dd", [
            ("dd_only", "💽 DD だけ (ISO を そのまま)", "[ISO] 何も 足さない・USB イメージライターと 同じ"),
            ("dd", "💽 DD (＋データ)", "[ISO][拡張: データ]  ⭐ 確実 (BIOS + UEFI)"),
            ("fat_data", "📂 普通の書き方 (FAT32 ＋データ・MBR)", "[FAT32][拡張: データ]  BIOS + UEFI・挑戦")])
        if r is None:
            return False
    else:
        r = "esp_copy"
    big = st.iso_maxfile > 4294967295
    if r in ("fat_data", "esp_copy") and big:
        gui_msg("error", mk(P_RED, "❌ 4GB を 超える ファイルが あるので、FAT32 には 入らないよ") + "\n" + esc(f"{st.iso_maxname} ({gb_text(st.iso_maxfile)})"))
        st.plan_err = True
        return False
    if r == "fat_data":
        st.method, st.scheme = "fat_data", "mbr"
        if not st.iso_efi:
            L.warn("この ISO には UEFI 用の 起動ファイルが 見つからないので、起動しないかも しれないよ")
        return ask_data_fs()
    if r == "dd_only":
        st.method, st.scheme, st.dd_only, st.data_fs = "dd", "dd", True, "none"
        return True
    if r == "dd":
        st.method, st.scheme = "dd", "dd"
        return ask_data_fs()
    st.method, st.scheme = "esp_copy", "gpt"
    L.raw("  作り方: Acronis など (DD できない 形) → ESPコピー に 自動で 決めたよ")
    if not st.iso_efi:
        L.warn("この ISO には UEFI 用の 起動ファイルが 見つからないので、起動しないかも しれないよ")
    return True


# ==============================================================================
# 🪟 Windows の 部屋 (Cute の USB に Windows 10 / 11 を 相乗り させるよ・ふんわり標準方式 だけ)
# ==============================================================================
def iso_is_windows(iso):
    o = sh(["7z", "l", "-ba", iso], check_stop=False)[1]
    return re.search(r"(^|[ /\\])sources[/\\]install\.(wim|esd)$", o, re.I | re.M) is not None


def iso_has_win_rooms_menu(iso):
    return "CUTE_WIN1" in sh(["7z", "e", "-so", iso, "boot/grub/grub.cfg"], check_stop=False)[1]


def find_nocase(cur, rel):
    """大文字 / 小文字を 気にせず、フォルダーの 中の ファイルを 探す (管理者の 力で)"""
    for part in rel.strip("/").split("/"):
        if not part:
            continue
        rc, o = sh(["find", cur, "-mindepth", "1", "-maxdepth", "1", "-iname", part, "-print", "-quit"], priv=True, check_stop=False)
        nxt = o.strip().split("\n")[0] if rc == 0 else ""
        if not nxt:
            return ""
        cur = nxt
    return cur


def detect_win_ver(iso):
    mp = wpath("wdet")
    priv_quiet(["mkdir", "-p", mp])
    name = ""
    if priv_ok(["mount", "-o", "loop,ro", iso, mp]):
        wim = find_nocase(mp, "sources/install.wim") or find_nocase(mp, "sources/install.esd")
        if wim and have("wiminfo"):
            o = sh(["wiminfo", wim, "1"], priv=True, check_stop=False)[1]
            for line in o.splitlines():
                m = re.match(r"^(Display Name|Name):\s*(.*)$", line)
                if m and "windows" in m.group(2).lower():
                    name = m.group(2).strip()
                    break
        umount(mp)
    ver = "11" if "Windows 11" in name else ("10" if "Windows 10" in name else "")
    if not ver:
        ver = "11" if re.search(r"(win(dows)?[ _.-]*11|w11|11[ _.-]*(pro|home|x64))", os.path.basename(iso), re.I) else "10"
        name = name or f"Windows {ver}"
    return ver, name


def plan_win_rooms(isos):
    st.win_rooms, st.win_rooms_mb = [], 0
    used = set()
    for iso in isos:
        if not os.path.isfile(iso):
            L.warn(f"Windows の ISO が 見つからないよ: {iso}")
            continue
        ver, name = detect_win_ver(iso)
        lab = f"CUTE_WIN{ver}"
        if lab in used:
            L.warn(f"{name} は 1 つだけ 入れられるよ。{os.path.basename(iso)} は とばすね")
            continue
        used.add(lab)
        b = os.path.getsize(iso)
        mb = (b + b // 25) // 1048576 + 300
        st.win_rooms.append((lab, iso, mb, name))
        st.win_rooms_mb += mb
        L.raw(f"  Windows の 部屋: {lab} = {os.path.basename(iso)} ({name} / {mb}MB)")


def ask_win_rooms():
    st.win_rooms, st.win_rooms_mb = [], 0
    if st.win_isos:
        if st.method != "linux_copy":
            gui_msg("warning", mk(P_GOLD, "⚠️ Windows の 部屋は、ふんわり標準方式の 時 だけ 作れるよ", "large") + "\n今回は Windows なしで 書くね")
            return True
        plan_win_rooms(st.win_isos)
        return True
    if st.method != "linux_copy":
        return True
    d = os.path.join(APP_DIR, "sozai", "isos")
    if not os.path.isdir(d) or not iso_has_win_rooms_menu(st.iso_path):
        return True
    cands = [f for f in sorted(glob.glob(os.path.join(d, "*"))) if f.lower().endswith(".iso") and os.path.isfile(f) and iso_is_windows(f)]
    if not cands:
        return True
    items = [("none", "⬜ Windows は 入れない", "Cute だけの USB に するよ")]
    for i, f in enumerate(cands, 1):
        items.append((str(i), f"🪟 {os.path.basename(f)}", f"{gb_text(os.path.getsize(f))} ・ この Windows だけ 入れる"))
    if len(cands) >= 2:
        items.append(("all", "🌈 全部 入れる", "Windows 10 と 11 を 1 つずつ まで"))
    r = ask_menu("Windows も相乗り？", mk(P_BLUE, "🪟 Windows の インストーラーも、この USB に 入れる？", "large") + "\n" +
                 mk(P_GRAY, "sozai/isos に Windows の ISO が あったよ。入れると、Cute の 起動メニュー (UEFI) に「Install Windows」が 出るよ") + "\n" +
                 mk(P_GRAY, "Windows ごとに 自分の 部屋 (NTFS) を 作るので、その ぶん USB を 使うよ"), "none", items)
    if r is None:
        return False
    if r == "none":
        return True
    plan_win_rooms(cands if r == "all" else [cands[int(r) - 1]])
    if any(w[0] == "CUTE_WIN11" for w in st.win_rooms):
        if gui_ask(mk(P_GOLD, "🪟 Windows 11 の「この パソコンでは 実行 できません」の チェックを とばす？", "large") + "\n\n" +
                   mk(P_GRAY, "TPM・Secure Boot・CPU・メモリ・容量の チェックを とばす 設定 (autounattend.xml) を 入れるよ") + "\n" +
                   mk(P_RED, "⚠️ おすすめは しないよ: 古い パソコンは CPU や メモリが 追いつかないし、更新の たびに 対策 されるため"),
                   "とばす", "とばさない ⭐"):
            st.win11_bypass = True
    return True


# ==============================================================================
# 💾 保存領域 (persistence) の 大きさ (img の 時は「保存場所」)
# ==============================================================================
def persist_word():
    return "保存場所" if st.iso_kind == "img" else "保存領域"


def persist_bar_markup(total, per):
    width = 30
    pw = per * width // total if total > 0 else 0
    if per > 0 and pw < 1:
        pw = 1
    src = "img" if st.iso_kind == "img" else "ISO"
    return (f'<span foreground="{P_PINK}">{"■" * (width - pw)}</span>' +
            (f'<span foreground="{P_MINT}">{"■" * pw}</span>' if pw else "") + "\n" +
            mk(P_PINK, f"■ 本体 ({src} の 中身) {total - per}GB") + "   " + mk(P_MINT, f"■ {persist_word()} {per}GB"))


def ask_persistence():
    usb_gb = st.usb_bytes // 1000000000
    max_gb = (st.usb_bytes - st.iso_bytes - st.win_rooms_mb * 1048576) // 1000000000 - 1
    if (not st.live_type and st.iso_kind != "img") or max_gb < 1:
        st.persist_mb = st.persist_gb = 0
        st.dd_persist = False
        return True
    label = "persistence" if st.live_type == "live" else "casper-rw"
    if st.dd_persist and st.live_type != "live":
        label = "writable"
    if st.iso_kind == "img":
        label = "DATE"
    items = [("0", "⬜ 作らない", f"{persist_word()}なしで 作るよ")]
    for p in (2, 4, 8, 16, 32):
        if p <= max_gb:
            items.append((str(p), {2: "🌱 2GB", 4: "🌿 4GB", 8: "🌳 8GB"}.get(p, f"🏔️ {p}GB"),
                          {2: "設定を 少し 残したい", 4: "⭐ おすすめ", 8: "アプリも 入れたい"}.get(p, "たっぷり")))
    items.append(("max", f"🌈 残り 全部 ({max_gb}GB)", "USB の 残りを 全部 使うよ"))
    items.append(("input", "✏️ 自分で 決める", f"1〜{max_gb}GB"))
    default = "4" if max_gb >= 4 else "max"
    src = "img" if st.iso_kind == "img" else "ISO"
    t = (mk(P_MINT, f"💾 {persist_word()}の 大きさを 決めてね", "large") + "\n" +
         mk(P_GRAY, "DATE ラベルの ext4 の ただの 保存場所だよ (Linux の 保存領域 では ないよ)" if st.iso_kind == "img"
            else "ライブ起動で 変えた 設定や ファイルを 残して おく 場所だよ") + "\n" +
         mk(P_LAV, f"USB {usb_gb}GB ／ {src} の 中身 {gb_text(st.iso_bytes)} ／ {persist_word()}は 最大 {max_gb}GB (ext4・ラベル {label})"))
    while True:
        r = ask_menu(f"{persist_word()}の大きさ", t, default, items)
        if r is None:
            return False
        if r == "max":
            gb = max_gb
        elif r == "input":
            gb = ui(ui_scale, mk(P_MINT, f"✏️ {persist_word()}を 何GB に する？", "large"), 1, max_gb, min(4, max_gb))
            if gb is None:
                continue
        else:
            gb = int(r)
        if not gui_ask(mk(P_MINT, f"💾 {persist_word()} {gb}GB で 決定 する？", "large") + "\n\n" + persist_bar_markup(usb_gb, gb),
                       "決定 🌸", "選び直す"):
            continue
        st.persist_gb = gb
        st.persist_mb = gb * 1000000000 // 1048576
        if gb == 0:
            st.dd_persist = False
        L.raw(f"  {persist_word()}: {gb}GB (ext4 / {label})")
        return True


def ask_data_fs():
    """DD などの あと、残りを データの 置き場に するか・どの 形に するか"""
    st.data_fs = "none"
    t = (mk(P_PEACH, "📦 USB の 残りを、データ置き場に する？", "large") + "\n" +
         mk(P_GRAY, "Windows・Mac と ファイルを やり取り する 置き場だよ (ラベル: DATA)") + "\n" +
         mk(P_GRAY, "💡 Windows 10(1703) より 古い Windows は USB の 1 番目 しか 見せて くれないので、データ置き場は 見えないよ"))
    r = ask_menu("データ置き場", t, "exfat", [
        ("exfat", "🌈 exFAT", "Windows・Mac・Linux ぜんぶで 読み書き OK・4GB 超えも OK  ⭐ おすすめ"),
        ("fat32", "🎀 FAT32", "いちばん 古い 機器でも 使える・4GB を 超える ファイルは 入らないよ"),
        ("ntfs", "🪟 NTFS", "Windows 向け・Mac は 読む だけ"),
        ("ext4", "🐧 ext4", "Linux 専用・いちばん 安定"),
        ("none", "⬜ 作らない", "USB の 残りは 空いた ままに するよ")])
    if r is None:
        return False
    st.data_fs = r
    L.raw(f"  データ領域: {r}")
    return True


DATA_FS_NAME = {"ntfs": "NTFS", "exfat": "exFAT (守り神付き)", "fat32": "FAT32", "ext4": "ext4", "ext3": "ext3", "ext2": "ext2",
                "btrfs": "btrfs", "xfs": "XFS", "f2fs": "F2FS", "jfs": "JFS", "nilfs2": "NILFS2"}
DATA_FS_TOOL = {"ntfs": ("mkfs.ntfs", "ntfs-3g"), "exfat": ("mkfs.exfat", "exfatprogs"), "fat32": ("mkfs.vfat", "dosfstools"),
                "ext4": ("mkfs.ext4", "e2fsprogs"), "ext3": ("mkfs.ext3", "e2fsprogs"), "ext2": ("mkfs.ext2", "e2fsprogs"),
                "btrfs": ("mkfs.btrfs", "btrfs-progs"), "xfs": ("mkfs.xfs", "xfsprogs"), "f2fs": ("mkfs.f2fs", "f2fs-tools"),
                "jfs": ("mkfs.jfs", "jfsutils"), "nilfs2": ("mkfs.nilfs2", "nilfs-tools")}


def data_fs_name(fs):
    return DATA_FS_NAME.get(fs, fs)


def ensure_data_fs_tool(fs):
    cmd, pkg = DATA_FS_TOOL.get(fs, ("mkfs.ext4", "e2fsprogs"))
    if have(cmd):
        return True
    L.raw(f"  道具が 無いので 入れる: {pkg} ({cmd})")
    apt_install([pkg])
    if have(cmd):
        return True
    L.warn(f"{pkg} を 入れられなかったよ ({cmd} が 無いので、この 形では 作れないよ)")
    return False


def data_fs_label(fs, label):
    if fs == "fat32":
        return label.upper()[:11]
    if fs == "exfat":
        return label[:15]
    if fs == "xfs":
        return label[:12]
    if fs in ("ext4", "ext3", "ext2", "jfs", "nilfs2"):
        return label[:16]
    return label


def ask_ext4_data_fs():
    st.ext4_data_fs = "ntfs"
    while True:
        t = (mk(P_PEACH, "📦 ③ データの 部屋の 形を えらんでね", "large") + "\n" +
             mk(P_GRAY, "USB の 残りの 大きな 部屋だよ (ラベル: USB(容量) / Disk(容量))") + "\n" +
             mk(P_GRAY, "💡 Windows でも 使いたい → NTFS / exFAT / FAT32 ・ Linux だけ → ext4 など") + "\n" +
             mk(P_GRAY, "💡 道具が 入って いない 形を えらぶと、自動で 入れるよ"))
        r = ask_menu("データの部屋の形", t, "ntfs", [
            ("ntfs", "🪟 NTFS", "Windows 向け・Mac は 読む だけ  (今まで どおり)"),
            ("exfat", "🛡️ exFAT (守り神付き)", "Windows・Mac・Linux ぜんぶ OK・4GB 超えも OK ＋ 守り神 (自動で 直す) の インストーラー 入り"),
            ("fat32", "🎀 FAT32", "いちばん 古い 機器でも 使える・4GB を 超える ファイルは 入らないよ"),
            ("ext4", "🐧 ext4", "Linux 専用・いちばん 安定"),
            ("ext3", "🐧 ext3", "Linux 専用・古い Linux 向け"),
            ("ext2", "🐧 ext2", "Linux 専用・ジャーナル 無し (書き込みが 少なくて すむ)"),
            ("btrfs", "🌳 btrfs", "Linux 専用・圧縮や スナップショットが 使えるよ"),
            ("xfs", "🧱 XFS", "Linux 専用・大きな ファイルが 得意"),
            ("f2fs", "⚡ F2FS", "Linux 専用・USB / SSD などの フラッシュ 向け"),
            ("jfs", "📚 JFS", "Linux 専用・軽くて 安定"),
            ("nilfs2", "🕰️ NILFS2", "Linux 専用・過去の 状態にも どせる (連続 スナップショット)")])
        if r is None:
            return False
        st.ext4_data_fs = r
        if ensure_data_fs_tool(r):
            break
        gui_msg("error", mk(P_RED, f"❌ {data_fs_name(r)} の 道具を 入れられなかったよ", "large") + "\nほかの 形を えらんでね (ネットに つながって いるか、確かめてね)")
    L.raw(f"  ③ データの 部屋の 形: {st.ext4_data_fs}")
    return True


def check_iso_persistent():
    """DD は 起動メニューを 書きかえられないので、ISO に 最初から persistent が 入って いるか 調べる"""
    st.iso_has_persistent = False
    o = sh(["7z", "l", "-ba", st.iso_path], check_stop=False)[1]
    cfgs = []
    for line in o.splitlines():
        name = line.split()[-1] if line.split() else ""
        if re.search(r"(^|/)(grub\.cfg|loopback\.cfg|isolinux\.cfg|live\.cfg|txt\.cfg)$", name, re.I):
            cfgs.append(name)
    for f in cfgs[:10]:
        txt = sh(["7z", "x", "-so", st.iso_path, f], check_stop=False)[1]
        if re.search(r"(^|\s)persistent(\s|$)", txt, re.M):
            st.iso_has_persistent = True
            break
    L.raw("  ISO の 起動メニュー: " + ("persistent あり" if st.iso_has_persistent else "persistent なし (起動時に 手で 足す 必要 あり)"))

# ==============================================================================
# 🔧 書き込みの 部品たち
#   ① アンマウント → ② 初期化 → ③ パーティション作成 ＆ フォーマット → ④ 書き込み → ⑤ 確認
# ==============================================================================
def stage(name):
    work_say(name)
    L.raw("", f"  ━━━ {name} ━━━")


def priv_read(path):
    rc, o = sh(["cat", path], priv=True, check_stop=False)
    return o if rc == 0 else ""


def priv_write(path, text, mode=None):
    """管理者の 場所に 文字の ファイルを 書く (作業フォルダーに 書いてから 写すよ)"""
    fd, tmp = tempfile.mkstemp(dir=work_dir(), prefix=".w_")
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    ok = priv_ok(["install", "-m", mode or "0644", tmp, path]) if mode else priv_ok(["cp", "-f", tmp, path])
    os.remove(tmp)
    return ok


def ptest(path, flag="-f"):
    return sh(["test", flag, path], priv=True, check_stop=False)[0] == 0


def wipe_forget_parts(dev):
    """前の 部屋 (sdX1 など) を カーネルに 忘れて もらう (まだ 使われて いたら 何が 使って いるか 出して 止まる)"""
    def left_parts():
        return [ln.split()[0] for ln in out_of(["lsblk", "-lnpo", "NAME,TYPE", dev]).splitlines()
                if len(ln.split()) == 2 and ln.split()[1] == "part"]
    unmount_dev(dev)
    for c in (["partx", "-d", dev], ["blockdev", "--rereadpt", dev], ["udevadm", "settle"]):
        priv_quiet(c)
    unmount_dev(dev)
    left = left_parts()
    if not left:
        return
    who = []
    for p in left:
        b = os.path.basename(p)
        for h in glob.glob(f"/sys/class/block/{b}/holders/*"):
            who.append(f"{b} → {os.path.basename(h)} (暗号の 箱・LVM など)")
        mp = out_of(["lsblk", "-lnpo", "MOUNTPOINT", p]).split("\n")[0].strip()
        if mp:
            who.append(f"{b} → つないだ まま ({mp})")
        o = sh(["fuser", "-v", p], priv=True, check_stop=False)[1]
        progs = sorted({ln.split()[-1] for ln in o.splitlines()[1:] if ln.split()})
        if progs:
            who.append(f"{b} → 開いて いる プログラム: {' '.join(progs)}")
    for c in (["partx", "-d", dev], ["blockdev", "--rereadpt", dev], ["udevadm", "settle"]):
        priv_quiet(c)
    left = left_parts()
    if not left:
        return
    L.error(f"前の 部屋 ({' '.join(left)}) を まだ 使って いるので、USB を 作り直せないよ" + (": " + " / ".join(who) if who else ""))
    L.error("  → USB を いったん 抜いて 差し直してね (ディスクの 時は PC を 再起動)。開いて いる 暗号の 箱・ファイルマネージャーも 閉じてね")
    raise WriteFail("前の 部屋を まだ 使って いる")


def wipe_usb(dev):
    """USB を まっさらに する (先頭 8MB と 最後 1MB を ゼロで 消して、古い 表や 署名を 残さない)"""
    total_mb = st.usb_bytes // 1048576
    stage("🔌 ① アンマウント")
    unmount_dev(dev)
    if dev_mounted(dev):
        L.error("使用中で 外せない パーティションが あるよ (ファイルマネージャー などで 開いて いたら 閉じてね)")
        raise WriteFail("アンマウント できない")
    L.raw("  USB の マウントを 全部 外したよ")
    stage("🧽 ② 初期化 (USB を まっさらに する)")
    step("古い パーティションの 署名を 消す (wipefs)", ["wipefs", "-a", "-f", dev], must=False)
    step(f"USB の 先頭 {WIPE_TOP_MB}MB を ゼロで 消す", ["dd", "if=/dev/zero", f"of={dev}", "bs=1M", f"count={WIPE_TOP_MB}", "conv=fsync", "status=none"])
    step(f"USB の 最後の {WIPE_END_MB}MB を ゼロで 消す (GPT の 控え)",
         ["dd", "if=/dev/zero", f"of={dev}", "bs=1M", f"count={WIPE_END_MB}", f"seek={total_mb - WIPE_END_MB}", "conv=fsync", "status=none"])
    step("MBR / GPT の 残りを 消す (sgdisk -Z)", ["sgdisk", "-Z", dev], must=False)
    wipe_forget_parts(dev)


def wait_part(path, dev, tries=15):
    for _ in range(tries):
        if os.path.exists(path):
            return True
        time.sleep(1)
        priv_quiet(["partx", "-u", dev])
    return os.path.exists(path)


def refresh_parts(dev, count):
    """パーティションを 作った あと、カーネルに 知らせて、デバイスが 現れるまで 待つ"""
    for c in (["partprobe", dev], ["partx", "-u", dev], ["udevadm", "settle"]):
        priv_quiet(c)
    for n in range(1, count + 1):
        if not wait_part(part_path(dev, n), dev):
            L.error(f"パーティション {part_path(dev, n)} が 現れなかったよ")
            raise WriteFail("パーティションが 現れない")
    time.sleep(1)
    unmount_dev(dev)


def mount_to(src, name, kind=""):
    """ISO / USB の パーティションを 作業フォルダーの 中に マウントする"""
    mp = wpath(name)
    priv_quiet(["mkdir", "-p", mp])
    if os.path.isfile(src):
        step(f"ISO を マウント ({name})", ["mount", "-o", "loop,ro", src, mp])
    elif kind == "ntfs":
        unmount_dev(src)
        if have("ntfs-3g"):
            if not step(f"USB の NTFS を マウント ({name})", ["mount", "-t", "ntfs-3g", "-o", "big_writes", src, mp], must=False):
                step("USB の NTFS を マウント (ntfs3)", ["mount", "-t", "ntfs3", src, mp])
        else:
            step(f"USB の NTFS を マウント ({name})", ["mount", "-t", "ntfs3", src, mp])
    else:
        unmount_dev(src)
        step(f"USB を マウント ({name})", ["mount", src, mp])
    return mp


def copy_files(src, dst, excludes=()):
    """ISO の 中身を USB へ コピーする (FAT32 / NTFS は 持ち主を 覚えられないので -rt)
       ・ISO の 中の ショートカット (シンボリックリンク) は、本物の ファイルとして コピー (--copy-links)
       ・行き先の 無い リンクは コピーから 外すよ"""
    opts = ["-rt", "--copy-links", "--modify-window=2", "--info=progress2", "--stats", "--no-inc-recursive"]
    rc, o = sh(["find", src, "-xtype", "l", "-print"], priv=True, check_stop=False)
    for broken in o.splitlines():
        if broken.strip():
            rel = broken[len(src) + 1:] if broken.startswith(src + "/") else broken
            opts.append(f"--exclude=/{rel}")
            L.warn(f"ISO 内の 参照先が ない リンクを コピー対象から 除外: {rel}")
    for ex in excludes:
        opts.append(f"--exclude=/{ex}")
    stage("📂 ④ 書き込み (ISO の 中身を コピー)")
    P.phase(10, 60 if st.method == "win_fat32" else (50 if st.win_rooms else 90))
    step_live("ISO の 中身を USB へ コピー", ["rsync"] + opts + [src + "/", dst + "/"])


def count_files(d):
    rc, o = sh(["find", d, "-type", "f"], priv=True, check_stop=False)
    return len([x for x in o.splitlines() if x.strip()])


def compare_counts(src, dst, skip=0):
    """ファイルの 数を くらべて、コピーもれが 無いか 確かめる"""
    a, b = count_files(src), count_files(dst)
    L.raw(f"    ファイル数: ISO {a} 個 / USB {b} 個 (分割・除外ぶん {skip})")
    if b >= a - skip:
        return
    L.error(f"ファイル数が 足りないよ (ISO {a} 個 / USB {b} 個)")
    raise WriteFail("ファイル数が 足りない")


def make_label(kind, default):
    lab = st.iso_label or default
    if kind == "fat":
        lab = re.sub(r"[^A-Za-z0-9_-]", "", lab).upper()[:11]
    else:
        lab = re.sub(r"[^A-Za-z0-9 _.-]", "", lab)[:32]
    return lab or default


# ------------------------------------------------------------------------------
# 🧩 UEFI:NTFS (パソコンの UEFI は NTFS を 直接 読めないので、小さな FAT の 係を 付けるよ)
#   ① 署名つきの uefi-ntfs.img を 取ってくる (Secure Boot でも OK)
#   ② 取れなかったら、GRUB で 同じ 働きを する 係を 作る (Secure Boot は オフに してね)
# ------------------------------------------------------------------------------
def prepare_uefi_ntfs():
    img = wpath("uefi-ntfs.img")
    st.uefi_ntfs_img, st.uefi_ntfs_mb, st.uefi_ntfs_kind = "", 16, "grub"
    stage("🧩 ⓪ UEFI 起動の 係 (UEFI:NTFS) を 用意")
    rc, _ = sh(["curl", "-fsSL", "--max-time", "30", "-o", img, UEFI_NTFS_URL])
    if rc == 0 and os.path.isfile(img) and os.path.getsize(img) >= 524288 and \
            "BOOTX64" in sh(["mdir", "-i", img, "::/EFI/BOOT"], check_stop=False)[1].upper():
        st.uefi_ntfs_img = img
        st.uefi_ntfs_mb = (os.path.getsize(img) + 1048575) // 1048576
        st.uefi_ntfs_kind = "signed"
        L.raw(f"  UEFI:NTFS: 署名つき ({UEFI_NTFS_URL}) {st.uefi_ntfs_mb}MB")
    else:
        try:
            os.remove(img)
        except OSError:
            pass
        L.warn("署名つきの UEFI:NTFS を 取れなかったので、GRUB で 代わりを 作るよ (Secure Boot は オフに してね)")


def fill_uefi_ntfs(part, ntfs_part):
    if st.uefi_ntfs_kind == "signed":
        step("UEFI:NTFS を 書き込む (署名つき)", ["dd", f"if={st.uefi_ntfs_img}", f"of={part}", "bs=1M", "conv=fsync", "status=none"])
        if have("fatlabel"):
            if priv_ok(["fatlabel", part, "UEFI_NTFS"]):
                L.raw("    部屋の 名前を UEFI_NTFS に したよ")
            else:
                L.warn("UEFI:NTFS の 部屋の 名前を 変えられなかったよ (起動には 関係ないよ)")
        return
    if not step("UEFI:NTFS 用の FAT を 作る", ["mkfs.vfat", "-F", "16", "-n", "UEFI_NTFS", part], must=False):
        step("UEFI:NTFS 用の FAT を 作る (FAT12)", ["mkfs.vfat", "-n", "UEFI_NTFS", part])
    uuid = out_of(["blkid", "-o", "value", "-s", "UUID", ntfs_part], priv=True)
    cfg, efi = wpath("chain_grub.cfg"), wpath("chain_bootx64.efi")
    with open(cfg, "w") as f:
        f.write(f"""# 🌸 ODAME × AI-Claude君: NTFS の 中身へ バトンタッチ する 係
insmod part_gpt
insmod part_msdos
insmod ntfs
insmod chain
search --no-floppy --set=root --fs-uuid {uuid}
chainloader ($root)/efi/boot/bootx64.efi
boot
""")
    step("GRUB の UEFI:NTFS 代わりを 作る", ["grub-mkstandalone", "--format=x86_64-efi", f"--output={efi}",
                                         "--modules=part_gpt part_msdos ntfs ntfscomp fat chain search search_fs_uuid",
                                         "--locales=", "--fonts=", "--themes=", f"boot/grub/grub.cfg={cfg}"])
    priv_quiet(["mmd", "-i", part, "::/EFI", "::/EFI/BOOT"])
    step("UEFI:NTFS 代わりを 入れる", ["mcopy", "-o", "-i", part, efi, "::/EFI/BOOT/BOOTX64.EFI"])


def install_bios_bootmgr(dev, mnt, fs):
    """BIOS から Windows の インストーラー (bootmgr) を 起動する GRUB を 入れる"""
    step("BIOS 用の GRUB を 入れる (MBR)", ["grub-install", "--target=i386-pc", f"--boot-directory={mnt}/boot", "--no-floppy", "--force", dev])
    cfg = f"""# 🌸 ODAME × AI-Claude君: BIOS から Windows の インストーラー (bootmgr) を 起動するよ
set timeout=0
insmod part_msdos
insmod {fs}
insmod ntldr
search --no-floppy --set=root --file /bootmgr
menuentry "Windows Setup" {{
    ntldr /bootmgr
}}
"""
    tmp = wpath("win_bios_grub.cfg")
    with open(tmp, "w") as f:
        f.write(cfg)
    step("BIOS 用 GRUB の 設定を 書く", ["install", "-D", "-m", "0644", tmp, f"{mnt}/boot/grub/grub.cfg"])


def check_uefi_part(p):
    if "BOOTX64" not in sh(["mdir", "-i", p, "::/EFI/BOOT"], priv=True, check_stop=False)[1].upper():
        L.error("UEFI:NTFS パーティションに BOOTX64.EFI が 見つからないよ")
        raise WriteFail("UEFI:NTFS の 確認")


# ==============================================================================
# 🪟 Windows ・ NTFS方式 (NTFS + UEFI:NTFS)
# ==============================================================================
def write_win_ntfs(dev):
    prepare_uefi_ntfs()
    wipe_usb(dev)
    stage("🎨 ③ パーティション作成 ＆ フォーマット")
    end_mb = st.usb_bytes // 1048576 - 1 - st.uefi_ntfs_mb
    if st.scheme == "gpt":
        step("パーティション表を 作る (GPT)", ["parted", "-s", dev, "mklabel", "gpt"])
        step("Main Data Partition (NTFS) を 作る", ["parted", "-s", dev, "unit", "MiB", "mkpart", "Main", "ntfs", "1", str(end_mb)])
        step(f"UEFI:NTFS Partition を 作る ({st.uefi_ntfs_mb}MB)", ["parted", "-s", dev, "unit", "MiB", "mkpart", "UEFI_NTFS", "fat16", str(end_mb), str(end_mb + st.uefi_ntfs_mb)])
        step("種類を 設定 (NTFS = Windows の データ / UEFI:NTFS = EFI システム)", ["parted", "-s", dev, "set", "1", "msftdata", "on"], must=False)
        priv_quiet(["parted", "-s", dev, "set", "2", "esp", "on"])
    else:
        step("パーティション表を 作る (MBR)", ["parted", "-s", dev, "mklabel", "msdos"])
        step("Main Data Partition (NTFS・起動フラグ) を 作る", ["parted", "-s", dev, "unit", "MiB", "mkpart", "primary", "ntfs", "1", str(end_mb)])
        step(f"UEFI:NTFS Partition を 作る ({st.uefi_ntfs_mb}MB)", ["parted", "-s", dev, "unit", "MiB", "mkpart", "primary", "fat16", str(end_mb), str(end_mb + st.uefi_ntfs_mb)])
        step("起動フラグを 付ける (0x80)", ["parted", "-s", dev, "set", "1", "boot", "on"], must=False)
        priv_quiet(["sfdisk", "--part-type", dev, "2", "ef"])
    refresh_parts(dev, 2)
    p1, p2 = part_path(dev, 1), part_path(dev, 2)
    label = make_label("ntfs", "WINSETUP")
    step(f"NTFS で フォーマット (ラベル: {label})", ["mkfs.ntfs", "-Q", "-F", "-L", label, p1])
    fill_uefi_ntfs(p2, p1)
    iso = mount_to(st.iso_path, "iso")
    usb = mount_to(p1, "usb", "ntfs")
    copy_files(iso, usb)
    compare_counts(iso, usb, 0)
    if st.scheme == "mbr":
        try:
            install_bios_bootmgr(dev, usb, "ntfs")
        except WriteFail:
            L.warn("BIOS 用の GRUB が 入らなかったよ (UEFI では 起動 できるよ)")
    stage("🔍 ⑤ 確認")
    verify_windows(usb)
    check_uefi_part(p2)


# ==============================================================================
# 🪟 Windows ・ FAT32方式 (install.wim が 4GB を 超える 時は 分けて 入れるよ)
# ==============================================================================
def write_win_fat32(dev):
    wipe_usb(dev)
    stage("🎨 ③ パーティション作成 ＆ フォーマット")
    if st.scheme == "gpt":
        step("パーティション表を 作る (GPT)", ["parted", "-s", dev, "mklabel", "gpt"])
        step("FAT32 パーティションを 作る", ["parted", "-s", dev, "unit", "MiB", "mkpart", "Main", "fat32", "1", "100%"])
        priv_quiet(["parted", "-s", dev, "set", "1", "msftdata", "on"])
    else:
        step("パーティション表を 作る (MBR)", ["parted", "-s", dev, "mklabel", "msdos"])
        step("FAT32 パーティションを 作る (起動フラグ)", ["parted", "-s", dev, "unit", "MiB", "mkpart", "primary", "fat32", "1", "100%"])
        priv_quiet(["parted", "-s", dev, "set", "1", "boot", "on"])
    refresh_parts(dev, 1)
    p1 = part_path(dev, 1)
    label = make_label("fat", "WINSETUP")
    step(f"FAT32 で フォーマット (ラベル: {label})", ["mkfs.vfat", "-F", "32", "-n", label, p1])
    iso = mount_to(st.iso_path, "iso")
    usb = mount_to(p1, "usb")
    wim = find_nocase(iso, "sources/install.wim") or find_nocase(iso, "sources/install.esd")
    wim_bytes = 0
    if wim:
        o = out_of(["stat", "-c", "%s", wim], priv=True)
        wim_bytes = int(o) if o.isdigit() else 0
    skip = 0
    if wim_bytes > 4294967295:
        rel = wim[len(iso) + 1:]
        if rel.lower().endswith(".esd"):
            L.error("install.esd が 4GB を 超えて いるので、FAT32 方式では 分割 できないよ。NTFS方式を 選んでね")
            raise WriteFail("install.esd が 大きい")
        copy_files(iso, usb, [rel])
        priv_quiet(["mkdir", "-p", os.path.join(usb, os.path.dirname(rel))])
        P.phase(60, 95)
        step_live(f"install.wim を {WIM_SPLIT_MB}MB ずつに 分割 (install.swm)",
                  ["wimlib-imagex", "split", wim, os.path.join(usb, os.path.dirname(rel), "install.swm"), str(WIM_SPLIT_MB)])
        skip = 1
    else:
        copy_files(iso, usb)
    compare_counts(iso, usb, skip)
    if st.scheme == "mbr":
        try:
            install_bios_bootmgr(dev, usb, "fat")
        except WriteFail:
            L.warn("BIOS 用の GRUB が 入らなかったよ (UEFI では 起動 できるよ)")
    stage("🔍 ⑤ 確認")
    verify_windows(usb)


def verify_windows(mnt):
    L.section("🔍 起動に 必要な ファイルの 確認 (Windows)")
    ok = True
    if find_nocase(mnt, "efi/boot/bootx64.efi"):
        L.raw("    efi/boot/bootx64.efi : あり")
    else:
        L.error("efi/boot/bootx64.efi が 無いよ (UEFI で 起動 できない)")
        ok = False
    if find_nocase(mnt, "bootmgr"):
        L.raw("    bootmgr              : あり")
    else:
        L.warn("bootmgr が 無いよ (BIOS では 起動 できないかも)")
    if find_nocase(mnt, "sources/boot.wim"):
        L.raw("    sources/boot.wim     : あり")
    else:
        L.error("sources/boot.wim が 無いよ")
        ok = False
    if find_nocase(mnt, "sources/install.wim") or find_nocase(mnt, "sources/install.esd") or find_nocase(mnt, "sources/install.swm"):
        L.raw("    sources/install.*    : あり")
    elif st.iso_winrec:
        L.raw("    sources/install.*    : なし (🩺 修復ディスク なので 無くて OK)")
    else:
        L.error("sources/install.wim / esd / swm が 無いよ")
        ok = False
    if not ok:
        raise WriteFail("Windows の 確認")


# ==============================================================================
# 🐧 Linux ・ ふんわり標準方式
#   ふつうの ISO … [FAT32] (+ 保存領域)  /  4GB 超えの ファイル入り … [NTFS] (+ 保存領域) + [UEFI:NTFS]
#   🪟 Windows の 部屋: 並び (前から) [本体] [🪟 部屋…] [保存領域] [UEFI:NTFS]
#      MBR で 表が 4 つを こえる 時は、部屋を 拡張パーティションの 中 (5・6 番) に 入れるよ
# ==============================================================================
def write_linux(dev):
    total_mb = st.usb_bytes // 1048576
    ntfs = st.linux_fs == "ntfs"
    fs_name = "NTFS" if ntfs else "FAT32"
    if ntfs:
        prepare_uefi_ntfs()
    wipe_usb(dev)
    stage("🎨 ③ パーティション作成 ＆ フォーマット")
    persist_end = total_mb - 1 - (st.uefi_ntfs_mb if ntfs else 0)
    rooms_end = persist_end - st.persist_mb if st.persist_mb > 0 else persist_end
    main_end = rooms_end - st.win_rooms_mb
    if main_end <= st.iso_bytes // 1048576 + 64:
        L.error(f"USB が 小さすぎて、Linux の 本体が 入らないよ (本体の 部屋 {main_end}MB / ISO {st.iso_bytes // 1048576}MB)")
        raise WriteFail("USB が 小さい")
    starts, ends, rs = [], [], main_end
    for r in st.win_rooms:
        starts.append(rs)
        ends.append(rs + r[2])
        rs += r[2]
    nroom = len(st.win_rooms)
    total_parts = 1 + nroom + (1 if st.persist_mb > 0 else 0) + (1 if ntfs else 0)
    p_rooms, p_persist, p_uefi, n_uefi = [], "", "", 0
    use_ext = st.scheme != "gpt" and total_parts > 4
    if use_ext:
        p_rooms = [part_path(dev, 5 + i) for i in range(nroom)]
        nparts = 2
        maxnum = 4 + nroom
    else:
        nparts = 1
        for _ in range(nroom):
            nparts += 1
            p_rooms.append(part_path(dev, nparts))
        maxnum = None
    if st.persist_mb > 0:
        nparts += 1
        p_persist = part_path(dev, nparts)
    if ntfs:
        nparts += 1
        n_uefi = nparts
        p_uefi = part_path(dev, nparts)
    if maxnum is None:
        maxnum = nparts
    p_main = part_path(dev, 1)
    fstype = "ntfs" if ntfs else "fat32"
    if st.scheme == "gpt":
        step("パーティション表を 作る (GPT)", ["parted", "-s", dev, "mklabel", "gpt"])
        step(f"Main Data Partition ({fs_name}) を 作る", ["parted", "-s", dev, "unit", "MiB", "mkpart", "Main", fstype, "1", str(main_end)])
        priv_quiet(["parted", "-s", dev, "set", "1", "msftdata", "on"])
        for i, r in enumerate(st.win_rooms):
            step(f"🪟 Windows の 部屋 {r[0]} を 作る", ["parted", "-s", dev, "unit", "MiB", "mkpart", r[0], "ntfs", str(starts[i]), str(ends[i])])
        if p_persist:
            step(f"Linux Persistence Partition を 作る ({st.persist_gb}GB)", ["parted", "-s", dev, "unit", "MiB", "mkpart", "Persistence", "ext4", str(rooms_end), str(persist_end)])
        if p_uefi:
            step(f"UEFI:NTFS Partition を 作る ({st.uefi_ntfs_mb}MB)", ["parted", "-s", dev, "unit", "MiB", "mkpart", "UEFI_NTFS", "fat16", str(persist_end), str(persist_end + st.uefi_ntfs_mb)])
            priv_quiet(["parted", "-s", dev, "set", str(n_uefi), "esp", "on"])
    else:
        step("パーティション表を 作る (MBR)", ["parted", "-s", dev, "mklabel", "msdos"])
        step(f"Main Data Partition ({fs_name}{'' if ntfs else ' LBA'}) を 作る", ["parted", "-s", dev, "unit", "MiB", "mkpart", "primary", fstype, "1", str(main_end)])
        if use_ext:
            step("🪟 Windows の 部屋を 入れる 拡張パーティションを 作る", ["parted", "-s", dev, "unit", "MiB", "mkpart", "extended", str(main_end), str(rooms_end)])
            for i, r in enumerate(st.win_rooms):      # 拡張の 中の 部屋は、前に 目次 (EBR) の 場所が いるので 1MB あけるよ
                step(f"🪟 Windows の 部屋 {r[0]} を 作る (拡張の 中)", ["parted", "-s", dev, "unit", "MiB", "mkpart", "logical", "ntfs", str(starts[i] + 1), str(ends[i])])
        else:
            for i, r in enumerate(st.win_rooms):
                step(f"🪟 Windows の 部屋 {r[0]} を 作る", ["parted", "-s", dev, "unit", "MiB", "mkpart", "primary", "ntfs", str(starts[i]), str(ends[i])])
        if p_persist:
            step(f"Linux Persistence Partition を 作る ({st.persist_gb}GB)", ["parted", "-s", dev, "unit", "MiB", "mkpart", "primary", "ext4", str(rooms_end), str(persist_end)])
        if p_uefi:
            step(f"UEFI:NTFS Partition を 作る ({st.uefi_ntfs_mb}MB)", ["parted", "-s", dev, "unit", "MiB", "mkpart", "primary", "fat16", str(persist_end), str(persist_end + st.uefi_ntfs_mb)])
            priv_quiet(["sfdisk", "--part-type", dev, str(n_uefi), "ef"])
        step("起動フラグを 付ける (0x80)", ["parted", "-s", dev, "set", "1", "boot", "on"], must=False)
        if not ntfs:
            priv_quiet(["parted", "-s", dev, "set", "1", "lba", "on"])
    refresh_parts(dev, maxnum)
    if ntfs:
        label = make_label("ntfs", "LIVEUSB")
        step(f"NTFS で フォーマット (ラベル: {label})", ["mkfs.ntfs", "-Q", "-F", "-L", label, p_main])
    else:
        label = make_label("fat", "LIVEUSB")
        step(f"FAT32 で フォーマット (ラベル: {label})", ["mkfs.vfat", "-F", "32", "-n", label, p_main])
    for i, r in enumerate(st.win_rooms):
        step(f"🪟 Windows の 部屋を NTFS で フォーマット (ラベル: {r[0]})", ["mkfs.ntfs", "-Q", "-F", "-L", r[0], p_rooms[i]])
    if p_persist:
        plabel = "persistence" if st.live_type == "live" else "casper-rw"
        step(f"保存領域を ext4 で フォーマット (ラベル: {plabel})", ["mkfs.ext4", "-F", "-q", "-L", plabel, p_persist])
        hide_persist_part(p_persist)
    if p_uefi:
        fill_uefi_ntfs(p_uefi, p_main)
    iso = mount_to(st.iso_path, "iso")
    usb = mount_to(p_main, "usb", "ntfs" if ntfs else "")
    copy_files(iso, usb)
    compare_counts(iso, usb, 0)
    if not ntfs:
        merge_iso_efi_image(iso, usb)
    if p_persist:
        add_persistence_option(usb)
        if st.live_type == "live":
            pm = mount_to(p_persist, "persist")
            priv_write(os.path.join(pm, "persistence.conf"), "/ union\n", "0644")
    if st.scheme == "mbr":
        try:
            install_linux_bios(dev, p_main, usb)
        except WriteFail:
            L.warn("BIOS 用の 起動の 準備が できなかったよ (UEFI では 起動 できるよ)")
    if nroom:
        step_pct, ps = 40 // nroom, 50
        for i, r in enumerate(st.win_rooms):
            fill_win_room(p_rooms[i], r, ps, ps + step_pct)
            ps += step_pct
    stage("🔍 ⑤ 確認")
    verify_linux(usb)
    if p_uefi:
        check_uefi_part(p_uefi)


def write_win11_autounattend():
    lines = ['<?xml version="1.0" encoding="utf-8"?>', '<unattend xmlns="urn:schemas-microsoft-com:unattend">',
             '  <settings pass="windowsPE">',
             '    <component name="Microsoft-Windows-Setup" processorArchitecture="amd64" publicKeyToken="31bf3856ad364e35" language="neutral" versionScope="nonSxS" xmlns:wcm="http://schemas.microsoft.com/WMIConfig/2002/State">',
             '      <RunSynchronous>']
    for i, k in enumerate(("BypassTPMCheck", "BypassSecureBootCheck", "BypassCPUCheck", "BypassRAMCheck", "BypassStorageCheck"), 1):
        lines.append(f'        <RunSynchronousCommand wcm:action="add"><Order>{i}</Order><Path>reg add HKLM\\SYSTEM\\Setup\\LabConfig /v {k} /t REG_DWORD /d 1 /f</Path></RunSynchronousCommand>')
    lines += ['      </RunSynchronous>', '    </component>', '  </settings>', '</unattend>']
    return "\r\n".join(lines) + "\r\n"


def fill_win_room(part, room, ps, pe):
    lab, iso_path, _, name = room
    k = lab.lower()
    stage(f"🪟 ④ {name} を 部屋 {lab} に 入れる")
    iso = mount_to(iso_path, f"{k}_iso")
    usb = mount_to(part, f"{k}_usb", "ntfs")
    P.phase(ps, pe)
    step_live(f"{name} の 中身を 部屋 {lab} へ コピー",
              ["rsync", "-rt", "--copy-links", "--modify-window=2", "--info=progress2", "--stats", "--no-inc-recursive", iso + "/", usb + "/"],
              total=os.path.getsize(iso_path))
    compare_counts(iso, usb, 0)
    if lab == "CUTE_WIN11" and st.win11_bypass:
        tmp = wpath("autounattend.xml")
        with open(tmp, "w", newline="") as f:
            f.write(write_win11_autounattend())
        step("Windows 11 の チェックを とばす 設定 (autounattend.xml) を 入れる", ["install", "-m", "0644", tmp, f"{usb}/autounattend.xml"])
    if not (ptest(f"{usb}/efi/boot/bootx64.efi") or ptest(f"{usb}/efi/microsoft/boot/bootmgfw.efi")):
        L.warn(f"{lab} に Windows の UEFI の 起動係 (efi/boot/bootx64.efi) が 見つからないよ")
    priv_quiet(["sync"])
    umount(usb)
    umount(iso)


def add_persistence_option(mnt):
    """起動設定に persistent (Debian 系は persistence) を 足す・書きかえた ぶん md5sum.txt も 直す"""
    st.changed_files = []
    if st.live_type == "live":
        opt, key = "persistence", "boot=live"
    else:
        opt, key = "persistent", "boot=casper"
    L.section(f"💾 保存領域の 起動オプション ({opt}) を 足す")
    rc, o = sh(["find", mnt, "-maxdepth", "3", "-type", "f", "(", "-iname", "*.cfg", "-o", "-iname", "grub.cfg", ")"], priv=True, check_stop=False)
    total = 0
    for f in [x for x in o.splitlines() if x.strip()]:
        txt = priv_read(f)
        if key not in txt:
            continue
        n = 0
        out = []
        for line in txt.split("\n"):
            if key in line and not re.search(r"(^|\s)" + re.escape(opt) + r"(\s|$)", line):
                line = line.replace(key, f"{key} {opt}", 1)
                n += 1
            out.append(line)
        if n:
            priv_write(f, "\n".join(out))
            st.changed_files.append(f)
            L.raw(f"    {f[len(mnt) + 1:]} : {n} か所に {opt} を 足した")
            total += n
    if total:
        update_md5sum(mnt)
    else:
        L.warn(f"起動設定に {key} が 見つからなかった (または もう 付いて いた) ので、{opt} は 足さなかったよ")


def update_md5sum(mnt):
    lst = find_nocase(mnt, "md5sum.txt")
    if not lst:
        L.raw("    md5sum.txt が 無い ISO なので、直す ものは ないよ")
        return
    lines = priv_read(lst).split("\n")
    n = 0
    for f in st.changed_files:
        rel = "./" + f[len(mnt) + 1:]
        o = out_of(["md5sum", f], priv=True)
        if not o:
            continue
        s = o.split()[0]
        for i, line in enumerate(lines):
            if re.sub(r"^[0-9a-fA-F]+[ \t]+", "", line) == rel:
                lines[i] = f"{s}  {rel}"
                n += 1
                L.raw(f"    md5sum.txt を 更新: {rel}")
    if n:
        tmp = wpath("md5sum.txt")
        with open(tmp, "w") as fw:
            fw.write("\n".join(lines))
        step(f"md5sum.txt を 更新 ({n}個)", ["install", "-m", "0644", tmp, lst], must=False)
        os.remove(tmp)


def merge_iso_efi_image(iso_mnt, usb_mnt):
    """ISO の 中の「小さな 起動用の 部屋 (efi.img)」から、足りない ファイル だけ 足す
       (本当の 起動メニュー boot/grub/grub.cfg は 上書き しないよ)"""
    img = ""
    for cand in ("boot/grub/efi.img", "EFI/efiboot.img", "images/efiboot.img", "isolinux/efiboot.img", "efi.img"):
        img = find_nocase(iso_mnt, cand)
        if img:
            break
    if not img:
        o = out_of(["sfdisk", "-d", st.iso_path])
        for line in o.splitlines():
            if re.search(r"type= *(ef|C12A7328-F81F-11D2-BA4B-00A0C93EC93B)", line, re.I):
                s = re.search(r"start= *(\d+)", line)
                z = re.search(r"size= *(\d+)", line)
                if s and z and int(z.group(1)) > 0:
                    img = wpath("iso_efi.img")
                    if sh(["dd", f"if={st.iso_path}", f"of={img}", "bs=512", f"skip={s.group(1)}", f"count={z.group(1)}", "status=none"])[0] != 0:
                        img = ""
                break
    if not img or sh(["mdir", "-i", img, "::"], priv=True, check_stop=False)[0] != 0:
        L.raw("    ISO の 中に EFI の FAT イメージが 見つからなかったので、足す ものは ないよ")
        return
    L.raw(f"    EFI の FAT イメージ: {img[len(WORK_DIR) + 1:] if img.startswith(WORK_DIR) else img}")
    added, skipped = [], 0
    o = sh(["mdir", "-/", "-b", "-i", img, "::"], priv=True, check_stop=False)[1]
    for p in o.splitlines():
        p = p.strip()
        if not p or p.endswith("/"):
            continue
        rel = p[3:] if p.startswith("::/") else p
        if find_nocase(usb_mnt, rel):
            skipped += 1
            continue
        priv_quiet(["mkdir", "-p", os.path.join(usb_mnt, os.path.dirname(rel))])
        if priv_ok(["mcopy", "-n", "-i", img, p, os.path.join(usb_mnt, rel)]):
            added.append(rel)
    try:
        os.remove(wpath("iso_efi.img"))
    except OSError:
        pass
    L.raw(f"    足した ファイル: {' '.join(added) or '(なし)'}", f"    もう あったので そのままに した ファイル: {skipped} 個")


def install_linux_bios(dev, part, mnt):
    """Linux を BIOS で 起動 できる ように する (Syslinux が 1 番・だめなら GRUB)"""
    isodir = find_nocase(mnt, "isolinux")
    mods = "/usr/lib/syslinux/modules/bios"
    mbrbin = "/usr/lib/syslinux/mbr/mbr.bin" if os.path.isfile("/usr/lib/syslinux/mbr/mbr.bin") else "/usr/lib/SYSLINUX/mbr.bin"
    fstype = out_of(["blkid", "-o", "value", "-s", "TYPE", part], priv=True)
    if fstype == "ntfs":            # NTFS は Syslinux が 入らないので、はじめから GRUB
        L.raw("  BIOS: 本体が NTFS なので、Syslinux は とばして GRUB を 入れるよ")
        isodir = ""
    if isodir and ptest(f"{isodir}/isolinux.cfg") and os.path.isdir(mods) and os.path.isfile(mbrbin):
        L.section("🕰️ BIOS 用の Syslinux を 入れる")
        sdir = f"{mnt}/syslinux"
        step("ISO の isolinux を /syslinux へ 写す", ["cp", "-a", isodir + "/.", sdir + "/"])
        priv_quiet(["rm", "-f", f"{sdir}/isolinux.bin", f"{sdir}/boot.cat", f"{sdir}/ldlinux.sys"])
        step("syslinux.cfg を 置く (= ISO の isolinux.cfg)", ["cp", "-f", f"{sdir}/isolinux.cfg", f"{sdir}/syslinux.cfg"])
        rc, o = sh(["find", sdir, "-maxdepth", "1", "-name", "*.c32"], priv=True, check_stop=False)
        for f in o.split():
            if os.path.isfile(os.path.join(mods, os.path.basename(f))):
                priv_quiet(["cp", "-f", os.path.join(mods, os.path.basename(f)), f])
        for f in ("ldlinux.c32", "libcom32.c32", "libutil.c32", "vesamenu.c32", "menu.c32"):
            if os.path.isfile(os.path.join(mods, f)):
                priv_quiet(["cp", "-f", os.path.join(mods, f), f"{sdir}/{f}"])
        L.raw("    部品 (.c32) を この パソコンの Syslinux の 版に そろえたよ")
        flush_with_progress()
        umount(mnt)
        ok = False
        if fstype == "vfat":
            ok = step("Syslinux を 入れる (FAT32)", ["syslinux", "--install", "--directory", "/syslinux", part], must=False)
        mount_to(part, "usb")
        if ok:
            step("Syslinux の MBR を 書く", ["dd", f"if={mbrbin}", f"of={dev}", "bs=440", "count=1", "conv=notrunc", "status=none"])
            return
        L.warn("Syslinux を 入れられなかったので、GRUB で 入れるよ")
    if ptest(f"{mnt}/boot/grub/grub.cfg"):
        flush_with_progress()
        if step("BIOS 用の GRUB を 入れる (ISO の grub.cfg を 使うよ)",
                ["grub-install", "--target=i386-pc", f"--boot-directory={mnt}/boot", "--no-floppy", "--force", dev], must=False):
            keep = [e for e in L.errors if "Syslinux" not in e]
            if len(keep) != len(L.errors):
                L.errors = keep
                L.warn("Syslinux は 入らなかった けど、GRUB に 切りかえて BIOS の 起動の 準備が できたよ (エラーでは ないよ)")
            return
    raise WriteFail("BIOS の 起動の 準備")


def verify_linux(mnt):
    L.section("🔍 起動に 必要な ファイルの 確認 (Linux)")
    ok = True
    if find_nocase(mnt, "efi/boot/bootx64.efi"):
        L.raw("    efi/boot/bootx64.efi : あり")
    elif st.iso_efi:
        L.error("efi/boot/bootx64.efi (64ビットの UEFI 起動係) が 無いよ (UEFI で 起動 できない)")
        ok = False
    else:
        L.warn("efi/boot/bootx64.efi が 無いよ (この ISO は UEFI で 起動しない 形だよ)")
    if st.live_type:
        rc, o = sh(["find", f"{mnt}/{st.live_type}", "-maxdepth", "1", "-iname", "vmlinuz*"], priv=True, check_stop=False)
        if find_nocase(mnt, f"{st.live_type}/vmlinuz") or o.strip():
            L.raw(f"    {st.live_type}/vmlinuz      : あり")
        else:
            L.error(f"{st.live_type}/vmlinuz が 無いよ")
            ok = False
    if not ok:
        raise WriteFail("Linux の 確認")

# ==============================================================================
# 📦 データの 部屋 (形は 選べる) と 🛡️ 守り神 (exFAT の 時)
# ==============================================================================
def give_data_ownership(part, fs):
    """持ち主の しくみが ある 形 (ext4 など) は、いちばん 上の フォルダーを ユーザー (自分) の ものに するよ"""
    if fs not in ("ext4", "ext3", "ext2", "btrfs", "xfs", "f2fs", "jfs", "nilfs2"):
        return
    try:
        import grp
        g = grp.getgrgid(pwd.getpwnam(REAL_USER).pw_gid).gr_name
    except (KeyError, ImportError):
        return
    mp = out_of(["findmnt", "-rn", "-S", part, "-o", "TARGET"]).split("\n")[0]
    tmp = ""
    if not mp:
        tmp = wpath("own_" + os.path.basename(part))
        priv_quiet(["mkdir", "-p", tmp])
        if not priv_ok(["mount", part, tmp]):
            L.warn("データの 部屋の 持ち主を ユーザーに できなかったよ (マウント できなかった・フォーマットは 成功)")
            return
        mp = tmp
    ok = priv_ok(["chown", f"{REAL_USER}:{g}", mp])
    priv_quiet(["sync"])
    if tmp:
        umount(tmp)
        priv_quiet(["rmdir", tmp])
    if ok:
        L.raw(f"  データの 部屋 {part} ({fs}) の 持ち主を {REAL_USER}:{g} に したよ")
    else:
        L.warn("データの 部屋の 持ち主を ユーザーに できなかったよ (フォーマットは 成功)")


GUARD_TXT = """🛡️ 守り神 (USBガード) について

exFAT は「取り出し」を せずに 抜くと 壊れやすい 形式です。
守り神は、exFAT を 取り出さずに 抜いて しまっても、次に 差した ときに 自動で チェックして 直す 常駐ソフトです。
(USB だけでなく、SD カードや 内蔵ディスクの exFAT も 守ります)

■ 入れ方 (Linux Mint / Ubuntu の PC で)
  1. この「守り神」フォルダーの usb-guard-install.py を、ふつうの 場所 (ホーム など) に コピーする
  2. ダブルクリック (実行可能に しておく)・または 端末で   python3 usb-guard-install.py   (sudo は 付けない)
  3. 質問に 答えて、最後に パスワードを 1 回 入れる

■ メモ
  ・自動ログインの PC には 入れられません
  ・説明書は、インストーラーを 実行すると README.md として 出てきます
  ・やめる とき:  python3 usb-guard-install.py --uninstall
  ・ODAME × AI-Claude君 共同制作
"""


def guard_exfat(part):
    """exFAT の データの 部屋に 守り神 (USBガード) の インストーラーを 入れておくよ"""
    d = wpath("mamorigami")
    os.makedirs(d, exist_ok=True)
    src = os.path.join(APP_DIR, "usb-guard-install.py")
    dst = os.path.join(d, "usb-guard-install.py")
    if os.path.isfile(src):
        shutil.copyfile(src, dst)
        L.raw("  守り神: アプリの フォルダーの usb-guard-install.py を 使う")
    else:
        with open(dst, "w", encoding="utf-8") as f:
            f.write(USB_GUARD_PY)
        L.raw("  守り神: アプリに 入って いる usb-guard-install.py を 使う")
    os.chmod(dst, 0o755)
    with open(os.path.join(d, "使い方.txt"), "w", encoding="utf-8") as f:
        f.write(GUARD_TXT)
    mp = wpath("data")
    priv_quiet(["mkdir", "-p", mp])
    unmount_dev(part)
    step("🛡️ 守り神: データの 部屋を マウント", ["mount", part, mp])
    if step("🛡️ 守り神: インストーラーを 入れる", ["cp", "-rf", d, f"{mp}/守り神"], must=False):
        priv_quiet(["sync"])
    step("🛡️ 守り神: マウントを 外す", ["umount", mp])


def format_data_fs(fs, part, label, tag):
    nm, lab = data_fs_name(fs), data_fs_label(fs, label)
    if fs == "ntfs":
        step(f"{tag} を NTFS で フォーマット (ラベル: {lab})", ["mkfs.ntfs", "-Q", "-F", "-L", lab, part])
    elif fs == "exfat":
        opt = "-L" if "-L" in sh(["mkfs.exfat", "--help"], priv=True, check_stop=False)[1] else "-n"
        step(f"{tag} を exFAT で フォーマット (ラベル: {lab})", ["mkfs.exfat", opt, lab, part])
        try:
            guard_exfat(part)
        except WriteFail:
            L.warn("守り神の インストーラーを 置けなかったよ (exFAT 自体は 使えるよ)")
    elif fs == "fat32":
        step(f"{tag} を FAT32 で フォーマット (ラベル: {lab})", ["mkfs.vfat", "-F", "32", "-n", lab, part])
    elif fs in ("ext4", "ext3", "ext2"):
        step(f"{tag} を {nm} で フォーマット (ラベル: {lab})", [f"mkfs.{fs}", "-F", "-q", "-m", "0", "-L", lab, part])
    elif fs == "btrfs":
        step(f"{tag} を btrfs で フォーマット (ラベル: {lab})", ["mkfs.btrfs", "-f", "-L", lab, part])
    elif fs == "xfs":
        step(f"{tag} を XFS で フォーマット (ラベル: {lab})", ["mkfs.xfs", "-f", "-L", lab, part])
    elif fs == "f2fs":
        step(f"{tag} を F2FS で フォーマット (ラベル: {lab})", ["mkfs.f2fs", "-f", "-l", lab, part])
    elif fs == "jfs":
        step(f"{tag} を JFS で フォーマット (ラベル: {lab})", ["mkfs.jfs", "-q", "-L", lab, part])
    elif fs == "nilfs2":
        step(f"{tag} を NILFS2 で フォーマット (ラベル: {lab})", ["mkfs.nilfs2", "-f", "-L", lab, part])
    else:
        L.error(f"知らない データの 形だよ: {fs}")
        raise WriteFail("データの 形")
    give_data_ownership(part, fs)


def fs_hint(dfs):
    return "ntfs" if dfs in ("ntfs", "exfat") else ("fat32" if dfs == "fat32" else "ext4")


def set_data_type_gpt(dev, n, dfs):
    if dfs in ("ntfs", "exfat", "fat32"):
        priv_quiet(["parted", "-s", dev, "set", str(n), "msftdata", "on"])     # Windows の データ
    else:
        priv_quiet(["sgdisk", "-t", f"{n}:8300", dev])                         # Linux の データ


def boot_files_in_cfg(files):
    """起動メニューに 書いて ある「GRUB が 読む ファイル」(linux / initrd の 行) を 全部 出す"""
    res = set()
    for f in files:
        for line in priv_read(f).splitlines():
            w = line.split()
            if not w:
                continue
            if re.fullmatch(r"linux|linuxefi|linux16", w[0]) and len(w) > 1 and w[1].startswith(("/", "(")):
                res.add(re.sub(r"^\([^)]*\)", "", w[1]))
            elif re.fullmatch(r"initrd|initrdefi|initrd16", w[0]):
                for x in w[1:]:
                    if x.startswith(("/", "(")):
                        res.add(re.sub(r"^\([^)]*\)", "", x))
    return sorted(x for x in res if x.startswith("/"))


# ==============================================================================
# 🌟 Linux ・ ext4 方式 (odame 考案・今は 計画ファイルから だけ 使うよ)
#   ① FAT32 起動の 部屋 (EFI・GRUB・起動メニュー・カーネル・initrd)  ② ext4 本体
#   ③ データの 部屋 (形は 選べる)  ④ ext4 保存領域
# ==============================================================================
def write_linux_ext4(dev):
    dfs = st.ext4_data_fs or "ntfs"
    if not ensure_data_fs_tool(dfs):
        raise WriteFail("データの 道具")
    total_mb = st.usb_bytes // 1048576
    iso_mb = st.iso_bytes // 1048576
    iso = mount_to(st.iso_path, "iso")
    bootfiles = boot_files_in_cfg([f"{iso}/boot/grub/grub.cfg", f"{iso}/boot/grub/loopback.cfg"])
    o = sh(["du", "-sk", f"{iso}/boot", f"{iso}/EFI", f"{iso}/.disk"], priv=True, check_stop=False)[1]
    need_kb = sum(int(x.split()[0]) for x in o.splitlines() if x.split() and x.split()[0].isdigit())
    for f in bootfiles:
        o = out_of(["du", "-sk", iso + f], priv=True)
        need_kb += int(o.split()[0]) if o and o.split()[0].isdigit() else 0
    esp_mb = max(EXT4_ESP_MIN_MB, (need_kb // 1024 + 160 + 63) // 64 * 64)
    L.raw(f"  ① の 大きさ: {esp_mb}MB (入れる もの 約 {need_kb // 1024}MB)", f"  起動メニューから 読む ファイル: {' '.join(bootfiles) or '(見つからなかった)'}")
    if not bootfiles:
        L.warn("起動メニューに linux / initrd の 行が 見つからなかったよ (この ISO は 起動しないかも)")
    main_mb = iso_mb * 108 // 100 + 256
    main_end = 1 + esp_mb + main_mb
    persist_start = total_mb - 1 - st.persist_mb if st.persist_mb > 0 else total_mb - 1
    if main_end >= persist_start:
        L.error(f"USB の 大きさが 足りないよ (本体に 約 {main_mb // 1024 + 1}GB、保存領域に {st.persist_gb}GB 必要)")
        raise WriteFail("USB が 小さい")
    umount(iso)
    wipe_usb(dev)
    stage("🎨 ③ パーティション作成 ＆ フォーマット")
    gpt = st.scheme == "gpt"
    step(f"パーティション表を 作る ({'GPT' if gpt else 'MBR'})", ["parted", "-s", dev, "mklabel", "gpt" if gpt else "msdos"])
    n = 1
    step(f"① FAT32 起動の 部屋を 作る ({esp_mb}MB・いちばん 前)", ["parted", "-s", dev, "unit", "MiB", "mkpart", "UEFI_BOOT" if gpt else "primary", "fat32", "1", str(1 + esp_mb)])
    p_esp = part_path(dev, n)
    if gpt:
        priv_quiet(["parted", "-s", dev, "set", str(n), "esp", "on"])
    else:
        priv_quiet(["sfdisk", "--part-type", dev, str(n), "c"])
        step("① に 起動フラグを 付ける (0x80)", ["parted", "-s", dev, "set", str(n), "boot", "on"], must=False)
    n += 1
    step(f"② ext4 本体を 作る (約 {main_mb // 1024 + 1}GB)", ["parted", "-s", dev, "unit", "MiB", "mkpart", "Linux" if gpt else "primary", "ext4", str(1 + esp_mb), str(main_end)])
    p_main = part_path(dev, n)
    n += 1
    p_data = p_persist = ""
    if persist_start - main_end >= 512:
        step(f"③ {data_fs_name(dfs)} データ領域を 作る (約 {(persist_start - main_end) // 1024}GB)",
             ["parted", "-s", dev, "unit", "MiB", "mkpart", "DATA" if gpt else "primary", fs_hint(dfs), str(main_end), str(persist_start)])
        if gpt:
            set_data_type_gpt(dev, n, dfs)
        p_data = part_path(dev, n)
        n += 1
    else:
        L.warn("残りが 少ないので、データ領域は 作らないよ")
        persist_start = main_end
    if st.persist_mb > 0:
        step(f"④ 保存領域を 作る ({st.persist_gb}GB)", ["parted", "-s", dev, "unit", "MiB", "mkpart", "Persistence" if gpt else "primary", "ext4", str(persist_start), str(total_mb - 1)])
        p_persist = part_path(dev, n)
        n += 1
    refresh_parts(dev, n - 1)
    step("① を FAT32 で フォーマット (UEFI_BOOT)", ["mkfs.vfat", "-F", "32"] + (["-s", "1"] if esp_mb < 512 else []) + ["-n", "UEFI_BOOT", p_esp])
    label = re.sub(r"[^A-Za-z0-9_-]", "", make_label("ntfs", "LIVEUSB"))[:16] or "LIVEUSB"
    step(f"② を ext4 で フォーマット (ラベル: {label})", ["mkfs.ext4", "-F", "-q", "-m", "0", "-L", label, p_main])
    if p_data:
        format_data_fs(dfs, p_data, data_label(dev), "③")
    if p_persist:
        plabel = "persistence" if st.live_type == "live" else "casper-rw"
        step(f"④ を ext4 で フォーマット (ラベル: {plabel})", ["mkfs.ext4", "-F", "-q", "-L", plabel, p_persist])
        hide_persist_part(p_persist)
    iso = mount_to(st.iso_path, "iso")
    usb = mount_to(p_main, "usb")
    stage("📂 ④ 書き込み (ISO の 中身を ② ext4 本体へ コピー)")
    P.phase(10, 90)
    step_live("ISO の 中身を ② ext4 本体へ コピー", ["rsync", "-a", "--info=progress2", "--stats", "--no-inc-recursive", iso + "/", usb + "/"])
    compare_counts(iso, usb, 0)
    if p_persist:
        add_persistence_option(usb)
    stage("🧩 ① FAT32 起動の 部屋に、起動に 使う ものを 入れる")
    esp = wpath("esp")
    priv_quiet(["mkdir", "-p", esp])
    step("① を マウント", ["mount", p_esp, esp])
    step("① に boot/ を 入れる (GRUB の 部品と 起動メニュー)", ["rsync", "-rt", "--copy-links", "--modify-window=2", f"{iso}/boot/", f"{esp}/boot/"])
    e = find_nocase(iso, "EFI")
    if e:
        step("① に EFI/ を 入れる (UEFI の 入り口)", ["rsync", "-rt", "--copy-links", "--modify-window=2", e + "/", f"{esp}/EFI/"])
    merge_iso_efi_image(iso, esp)
    if ptest(f"{iso}/.disk", "-d"):
        priv_quiet(["rsync", "-rt", "--modify-window=2", f"{iso}/.disk/", f"{esp}/.disk/"])
    copied = 0
    for f in bootfiles:
        rel = f.lstrip("/")
        if ptest(f"{iso}/{rel}"):
            priv_quiet(["mkdir", "-p", os.path.dirname(f"{esp}/{rel}")])
            if priv_ok(["cp", "-f", f"{iso}/{rel}", f"{esp}/{rel}"]):
                copied += 1
    L.raw(f"    ① に 入れた カーネル・initrd ({copied} 個): {' '.join(bootfiles)}")
    if p_persist:
        add_persistence_option(esp)
    priv_quiet(["sync"])
    if not gpt:
        if not step("BIOS 用の GRUB を 入れる (部品は ① FAT32 の 中)", ["grub-install", "--target=i386-pc", f"--boot-directory={esp}/boot", "--no-floppy", "--force", dev], must=False):
            L.warn("BIOS 用の GRUB が 入らなかったよ (UEFI では 起動 できるよ)")
    stage("🔍 ⑤ 確認")
    L.section("🔍 起動に 必要な ファイルの 確認 (ext4 方式)")
    ok = True
    if find_nocase(esp, "efi/boot/bootx64.efi"):
        L.raw("    ① EFI/boot/bootx64.efi : あり")
    else:
        L.error("① に EFI/boot/bootx64.efi が 無いよ (UEFI で 起動 できない)")
        ok = False
    if re.search(r"(?m)^\s*linux", priv_read(f"{esp}/boot/grub/grub.cfg")):
        L.raw("    ① boot/grub/grub.cfg : 本当の 起動メニュー (OK)")
    else:
        L.error("① の 起動メニューが 本物 じゃ ないよ")
        ok = False
    for f in bootfiles:
        if ptest(f"{esp}/{f.lstrip('/')}"):
            L.raw(f"    ① {f.lstrip('/')} : あり")
        else:
            L.error(f"① に {f.lstrip('/')} が 無いよ")
            ok = False
    if not gpt and not ptest(f"{esp}/boot/grub/i386-pc/normal.mod"):
        L.warn("① に GRUB の 部品 (i386-pc/normal.mod) が 見つからないよ (BIOS では 起動しないかも)")
    verify_linux(usb)
    L.kv("作ったもの", f"①FAT32 {p_esp} / ②ext4 {p_main}" + (f" / ③{data_fs_name(dfs)} {p_data}" if p_data else "") + (f" / ④ext4 {p_persist}" if p_persist else ""))
    if not ok:
        raise WriteFail("ext4 方式の 確認")


# ==============================================================================
# 🧸 ISO まるごと置き方式 (ISO を ばらさず、ファイル 1 個の まま ② に 置いて GRUB に 開いて もらう)
#   ① FAT32 起動の 部屋 (256MB)  ② ext4 ISO 置き場 (CUTE_ISO)  ③ データ (形は 選べる)  ④ 保存領域
#   MBR … ③ ④ は 拡張の 中の 論理 (5・6 番)  /  GPT … UEFI だけ
# ==============================================================================
def make_isofile_grub_cfg(src_text, uuid, isorel):
    if st.live_type == "live":
        key, pers = "findiso", ("persistence" if st.persist_mb > 0 else "")
    else:
        key, pers = "iso-scan/filename", ("persistent" if st.persist_mb > 0 else "")
    head = f"""# ==============================================================
# 🧸 cute-USB-write {TOOL_VER} ・ ISO まるごと置き方式
#   ② (ext4・CUTE_ISO) の {isorel} を 開いて 起動するよ
#   ISO を 入れかえた 時は、下の cute_iso の 名前も 同じに してね
#   (ODAME × AI-Claude君 共同制作)
# ==============================================================
insmod part_msdos
insmod part_gpt
insmod fat
insmod ext2
insmod iso9660
insmod loopback
# ISO の 起動メニューに 待ち時間が 無い 時 (Mint など) は、10 秒で 1 番目を 起動するよ
set timeout=10
set default=0
set cute_iso="{isorel}"
export cute_iso
search --no-floppy --fs-uuid --set=cutedata {uuid}
if [ -z "$cutedata" ]; then
    search --no-floppy --label --set=cutedata CUTE_ISO
fi
if ! loopback loop ($cutedata)$cute_iso; then
    echo "ISO ファイルが 見つからないよ: $cute_iso (CUTE_ISO の 部屋)"
    echo "ISO file not found: $cute_iso"
    sleep 10
fi
set root=(loop)
set iso_path="$cute_iso"
export iso_path
# ---------- ここから 下は ISO の 起動メニューを 写した もの ----------
"""
    out = []
    for line in src_text.split("\n"):
        if re.match(r"^\s*search\s", line) or re.match(r"^\s*set\s+root=", line):
            continue          # ② では なく ① や ほかの 部屋を 見に 行って しまう ため
        if re.match(r"^\s*(linux|linuxefi|linux16)\s", line) and re.search(r"(casper|live)/", line):
            if pers and not re.search(r"\s" + pers + r"(\s|$)", line):
                m = re.search(r"\s---?(\s|$)", line)
                line = line[:m.start()] + " " + pers + line[m.start():] if m else line + " " + pers
            if (key + "=") not in line:
                m = re.search(r"(linux|linuxefi|linux16)\s+\S+", line)
                line = line[:m.end()] + f" {key}=${{cute_iso}}" + line[m.end():]
        out.append(line)
    return head + "\n".join(out)


def write_linux_isofile(dev):
    dfs = st.ext4_data_fs or "ntfs"
    if not ensure_data_fs_tool(dfs):
        raise WriteFail("データの 道具")
    total_mb = st.usb_bytes // 1048576
    iso_mb = (st.iso_bytes + 1048575) // 1048576
    esp_mb = ISOFILE_ESP_MB
    isoname = re.sub(r"[^A-Za-z0-9._-]", "_", os.path.basename(st.iso_path))
    if not isoname.lower().endswith(".iso"):
        isoname += ".iso"
    isorel = f"/{ISOFILE_DIR}/{isoname}"
    persist_start = total_mb - 1 - st.persist_mb if st.persist_mb > 0 else total_mb - 1
    place_mb = iso_mb * 125 // 100 + 512
    if 1 + esp_mb + place_mb >= persist_start:
        place_mb = iso_mb * 103 // 100 + 128
    place_end = 1 + esp_mb + place_mb
    if place_end >= persist_start:
        L.error(f"USB の 大きさが 足りないよ (ISO 置き場に 約 {place_mb // 1024 + 1}GB、保存領域に {st.persist_gb}GB 必要)")
        raise WriteFail("USB が 小さい")
    L.raw(f"  ① の 大きさ: {esp_mb}MB / ② ISO 置き場: {place_mb}MB / ISO: {iso_mb}MB", f"  ISO の 置き場所: {isorel}")
    iso = mount_to(st.iso_path, "iso")
    cfg_src = priv_read(f"{iso}/boot/grub/grub.cfg")
    umount(iso)
    if not cfg_src.strip():
        L.error("ISO の 起動メニュー (boot/grub/grub.cfg) が 無いよ (この ISO は ISO まるごと置き方式に できない)")
        raise WriteFail("ISO の 起動メニュー")
    if not re.search(r"(?m)^\s*(linux|linuxefi)\s", cfg_src):
        L.warn("ISO の 起動メニューに linux の 行が 見つからないよ (起動しないかも)")
    wipe_usb(dev)
    stage("🎨 ③ パーティション作成 ＆ フォーマット")
    has_data = persist_start - place_end >= 512
    p_data = p_persist = ""
    if st.scheme == "gpt":
        step("パーティション表を 作る (GPT)", ["parted", "-s", dev, "mklabel", "gpt"])
        step(f"① FAT32 起動の 部屋を 作る ({esp_mb}MB・EFI システム)", ["parted", "-s", dev, "unit", "MiB", "mkpart", "CUTE_BOOT", "fat32", "1", str(1 + esp_mb)])
        priv_quiet(["parted", "-s", dev, "set", "1", "esp", "on"])
        step(f"② ext4 ISO 置き場を 作る (約 {place_mb // 1024 + 1}GB)", ["parted", "-s", dev, "unit", "MiB", "mkpart", "CUTE_ISO", "ext4", str(1 + esp_mb), str(place_end)])
        n = 3
        if has_data:
            step(f"③ {data_fs_name(dfs)} データ領域を 作る (約 {(persist_start - place_end) // 1024}GB)",
                 ["parted", "-s", dev, "unit", "MiB", "mkpart", "DATA", fs_hint(dfs), str(place_end), str(persist_start)])
            set_data_type_gpt(dev, n, dfs)
            p_data = part_path(dev, n)
            n += 1
        else:
            L.warn("残りが 少ないので、データ領域は 作らないよ")
            persist_start = place_end
        if st.persist_mb > 0:
            step(f"④ 保存領域を 作る ({st.persist_gb}GB)", ["parted", "-s", dev, "unit", "MiB", "mkpart", "Persistence", "ext4", str(persist_start), str(total_mb - 1)])
            p_persist = part_path(dev, n)
            n += 1
        refresh_parts(dev, n - 1)
    else:
        step("パーティション表を 作る (MBR)", ["parted", "-s", dev, "mklabel", "msdos"])
        step(f"① FAT32 起動の 部屋を 作る ({esp_mb}MB・いちばん 前)", ["parted", "-s", dev, "unit", "MiB", "mkpart", "primary", "fat32", "1", str(1 + esp_mb)])
        priv_quiet(["sfdisk", "--part-type", dev, "1", "c"])
        step("① に 起動フラグを 付ける (0x80)", ["parted", "-s", dev, "set", "1", "boot", "on"], must=False)
        step(f"② ext4 ISO 置き場を 作る (約 {place_mb // 1024 + 1}GB)", ["parted", "-s", dev, "unit", "MiB", "mkpart", "primary", "ext4", str(1 + esp_mb), str(place_end)])
        if not has_data:
            L.warn("残りが 少ないので、データ領域は 作らないよ")
            persist_start = place_end
        if has_data or st.persist_mb > 0:
            step("③ 拡張パーティションを 作る (この 中に 論理の 部屋を 入れるよ)", ["parted", "-s", dev, "unit", "MiB", "mkpart", "extended", str(place_end), str(total_mb - 1)])
            n = 5
            logical = []
            if has_data:
                step(f"⑤ {data_fs_name(dfs)} データ領域を 作る (拡張の 中・約 {(persist_start - place_end) // 1024}GB)",
                     ["parted", "-s", dev, "unit", "MiB", "mkpart", "logical", fs_hint(dfs), str(place_end + 1), str(persist_start)])
                p_data = part_path(dev, n)
                logical.append(p_data)
                n += 1
            if st.persist_mb > 0:
                step(f"⑥ 保存領域を 作る (拡張の 中・{st.persist_gb}GB)", ["parted", "-s", dev, "unit", "MiB", "mkpart", "logical", "ext4", str(persist_start + 1), str(total_mb - 1)])
                p_persist = part_path(dev, n)
                logical.append(p_persist)
            refresh_parts(dev, 3)
            for lp in logical:
                if not wait_part(lp, dev):
                    L.error(f"パーティション {lp} が 現れなかったよ")
                    raise WriteFail("パーティションが 現れない")
            unmount_dev(dev)
        else:
            refresh_parts(dev, 2)
    p_esp, p_place = part_path(dev, 1), part_path(dev, 2)
    step("① を FAT32 で フォーマット (CUTE_BOOT)", ["mkfs.vfat", "-F", "32", "-s", "1", "-n", "CUTE_BOOT", p_esp])
    step("② を ext4 で フォーマット (ラベル: CUTE_ISO)", ["mkfs.ext4", "-F", "-q", "-m", "0", "-T", "largefile", "-L", "CUTE_ISO", p_place])
    if p_data:
        format_data_fs(dfs, p_data, data_label(dev), "③")
    if p_persist:
        plabel = "persistence" if st.live_type == "live" else "casper-rw"
        step(f"保存領域を ext4 で フォーマット (ラベル: {plabel})", ["mkfs.ext4", "-F", "-q", "-L", plabel, p_persist])
        hide_persist_part(p_persist)
        if st.live_type == "live":
            pm = mount_to(p_persist, "pers")
            priv_write(f"{pm}/persistence.conf", "/ union\n", "0644")
            umount(pm)
    uuid = out_of(["blkid", "-o", "value", "-s", "UUID", p_place], priv=True)
    L.kv("② の UUID", uuid or "(わからない・ラベル CUTE_ISO で さがすよ)")
    usb = mount_to(p_place, "usb")
    stage("📂 ④ 書き込み (ISO ファイルを ② ISO 置き場へ そのまま コピー)")
    priv_quiet(["mkdir", "-p", f"{usb}/{ISOFILE_DIR}"])
    P.phase(10, 80)
    step_live(f"ISO ファイルを ② へ コピー ({isoname})", ["rsync", "--info=progress2", "--inplace", st.iso_path, usb + isorel])
    priv_quiet(["sync"])
    priv_quiet(["sh", "-c", "echo 1 > /proc/sys/vm/drop_caches"])      # くらべる 時は USB から 読み直す
    P.phase(80, 92)
    if have("pv"):
        ok = step_live("コピーした ISO を 元と くらべる (cmp)",
                       ["bash", "-c", 'set -o pipefail; pv -n -s "$2" "$1" | cmp - "$3"', "_", usb + isorel, str(st.iso_bytes), st.iso_path], must=False)
    else:
        ok = step_live("コピーした ISO を 元と くらべる (cmp)", ["cmp", st.iso_path, usb + isorel], must=False)
    if not ok:
        L.error("コピーした ISO が 元と ちがうよ (USB が 弱って いるかも)")
        raise WriteFail("ISO の くらべ")
    stage("🧩 ① FAT32 起動の 部屋に、起動に 使う ものを 入れる")
    iso = mount_to(st.iso_path, "iso")
    esp = wpath("esp")
    priv_quiet(["mkdir", "-p", esp])
    step("① を マウント", ["mount", p_esp, esp])
    e = find_nocase(iso, "EFI")
    if e:
        step("① に EFI/ を 入れる (UEFI の 入り口・署名つき)", ["rsync", "-rt", "--copy-links", "--modify-window=2", e + "/", f"{esp}/EFI/"])
    merge_iso_efi_image(iso, esp)
    if ptest(f"{iso}/.disk", "-d"):
        priv_quiet(["rsync", "-rt", "--modify-window=2", f"{iso}/.disk/", f"{esp}/.disk/"])
    if ptest(f"{iso}/boot/grub/fonts", "-d"):
        priv_quiet(["rsync", "-rt", "--modify-window=2", f"{iso}/boot/grub/fonts/", f"{esp}/boot/grub/fonts/"])
    priv_quiet(["mkdir", "-p", f"{esp}/boot/grub"])
    cfg = make_isofile_grub_cfg(cfg_src, uuid, isorel)
    tmp = wpath("cute-grub.cfg")
    with open(tmp, "w") as f:
        f.write(cfg)
    step("① に Cute の 起動メニューを 入れる (ISO を 開く 係)", ["install", "-m", "0644", tmp, f"{esp}/boot/grub/grub.cfg"])
    L.section("📝 Cute の 起動メニュー (① boot/grub/grub.cfg)")
    for ln in cfg.split("\n"):
        L.raw("    " + ln)
    umount(iso)
    priv_quiet(["sync"])
    if st.scheme == "mbr":
        if not step("BIOS 用の GRUB を 入れる (部品は ① FAT32 の 中)", ["grub-install", "--target=i386-pc", f"--boot-directory={esp}/boot", "--no-floppy", "--force", dev], must=False):
            L.warn("BIOS 用の GRUB が 入らなかったよ (UEFI では 起動 できるよ)")
    stage("🔍 ⑤ 確認")
    L.section("🔍 起動に 必要な ファイルの 確認 (ISO まるごと置き方式)")
    ok = True
    if find_nocase(esp, "efi/boot/bootx64.efi"):
        L.raw("    ① EFI/boot/bootx64.efi : あり")
    else:
        L.error("① に EFI/boot/bootx64.efi が 無いよ (UEFI で 起動 できない)")
        ok = False
    if re.search(r"(iso-scan/filename|findiso)=", priv_read(f"{esp}/boot/grub/grub.cfg")):
        L.raw("    ① boot/grub/grub.cfg : ISO を 開く 起動メニュー (OK)")
    else:
        L.error("① の 起動メニューに ISO の 場所が 入って いないよ")
        ok = False
    if st.scheme == "mbr" and not ptest(f"{esp}/boot/grub/i386-pc/normal.mod"):
        L.warn("① に GRUB の 部品 (i386-pc/normal.mod) が 見つからないよ (BIOS では 起動しないかも)")
    if ptest(usb + isorel):
        sz = out_of(["stat", "-c", "%s", usb + isorel], priv=True)
        L.raw(f"    ② {isorel.lstrip('/')} : あり ({gb_text(sz)})")
    else:
        L.error("② に ISO ファイルが 無いよ")
        ok = False
    L.kv("作ったもの", f"{'GPT' if st.scheme == 'gpt' else 'MBR'}: ①FAT32 {p_esp} / ②ext4 {p_place} (ISO 置き場)" +
         (f" / データ {data_fs_name(dfs)} {p_data}" if p_data else "") + (f" / 保存領域 ext4 {p_persist}" if p_persist else ""))
    if not ok:
        raise WriteFail("ISO まるごと置き方式の 確認")


# ==============================================================================
# 📂 その他 ・ ESPコピー (そのまま 書いても 起動しない 形の ISO 用の 予備)
# ==============================================================================
def check_bootx64(usb):
    if not find_nocase(usb, "efi/boot/bootx64.efi"):
        L.warn("efi/boot/bootx64.efi が 無いので、UEFI で 起動しないかも しれないよ")


def write_esp(dev):
    wipe_usb(dev)
    stage("🎨 ③ パーティション作成 ＆ フォーマット")
    step("パーティション表を 作る (GPT)", ["parted", "-s", dev, "mklabel", "gpt"])
    step("EFI システムパーティション (FAT32・名前 ESP) を 作る", ["parted", "-s", dev, "unit", "MiB", "mkpart", "ESP", "fat32", "1", "100%"])
    step("EFI システムの 印を 付ける", ["parted", "-s", dev, "set", "1", "esp", "on"], must=False)
    refresh_parts(dev, 1)
    p1 = part_path(dev, 1)
    label = make_label("fat", "BOOTUSB")
    step(f"FAT32 で フォーマット (ラベル: {label})", ["mkfs.vfat", "-F", "32", "-n", label, p1])
    iso = mount_to(st.iso_path, "iso")
    usb = mount_to(p1, "usb")
    copy_files(iso, usb)
    compare_counts(iso, usb, 0)
    merge_iso_efi_image(iso, usb)
    check_bootx64(usb)


# ==============================================================================
# 📂 Acronis など ・ 普通の書き方 (FAT32 ＋ 拡張・論理で データ)
#   MBR: 1) FAT32 (起動フラグ・ISO の 中身)  2) 拡張 → 5) 論理 (残り 全部・DATA)
# ==============================================================================
def format_simple_data(fs, part, label="DATA"):
    if fs == "ntfs":
        step(f"データ領域を NTFS で フォーマット ({label})", ["mkfs.ntfs", "-Q", "-F", "-L", label, part])
    elif fs == "fat32":
        step(f"データ領域を FAT32 で フォーマット ({label})", ["mkfs.vfat", "-F", "32", "-n", label, part])
    elif fs == "exfat":
        step(f"データ領域を exFAT で フォーマット ({label})", ["mkfs.exfat", "-n", label, part])
    elif fs == "ext4":
        step(f"データ領域を ext4 で フォーマット ({label})", ["mkfs.ext4", "-F", "-q", "-L", label, part])
    give_data_ownership(part, fs)


def write_fat_data(dev):
    total_mb = st.usb_bytes // 1048576
    fat_mb = max(256, st.iso_bytes // 1048576 * 11 // 10 + 64)
    if st.data_fs != "none" and total_mb - fat_mb - 4 <= 100:
        L.warn("残りが 100MB より 少ないので、データ領域は 作らないよ")
        st.data_fs = "none"
    wipe_usb(dev)
    stage("🎨 ③ パーティション作成 ＆ フォーマット")
    step("パーティション表を 作る (MBR)", ["parted", "-s", dev, "mklabel", "msdos"])
    if st.data_fs == "none":
        step("FAT32 の 部屋を 作る (残り 全部)", ["parted", "-s", dev, "unit", "MiB", "mkpart", "primary", "fat32", "1", "100%"])
    else:
        step(f"FAT32 の 部屋を 作る ({fat_mb}MB)", ["parted", "-s", dev, "unit", "MiB", "mkpart", "primary", "fat32", "1", str(fat_mb + 1)])
    step("起動フラグを 付ける", ["parted", "-s", dev, "set", "1", "boot", "on"], must=False)
    if st.data_fs != "none":
        dtype = {"ntfs": "7", "exfat": "7", "fat32": "c"}.get(st.data_fs, "83")
        start = (fat_mb + 1) * 2048 + 2048
        dd_add_mbr_logical(dev, start, st.usb_bytes // 512 - start - 2048, dtype, "DATA")
    refresh_parts(dev, 1)
    p1 = part_path(dev, 1)
    label = make_label("fat", "BOOTUSB")
    step(f"FAT32 で フォーマット (ラベル: {label})", ["mkfs.vfat", "-F", "32", "-n", label, p1])
    p5 = ""
    if st.data_fs != "none":
        p5 = part_path(dev, 5)
        if not wait_part(p5, dev):
            L.error(f"データ領域 ({p5}) が 現れなかったよ")
            raise WriteFail("データ領域が 現れない")
        unmount_dev(dev)
        format_simple_data(st.data_fs, p5)
    iso = mount_to(st.iso_path, "iso")
    usb = mount_to(p1, "usb")
    copy_files(iso, usb)
    compare_counts(iso, usb, 0)
    merge_iso_efi_image(iso, usb)
    check_bootx64(usb)
    install_bios_acronis(dev, usb)


def install_bios_acronis(dev, mnt):
    """BIOS 起動用 … 1CuteOS と 同じ やり方で、GRUB が dat2.dat (カーネル) と dat3 / dat4 (initrd) を 読むよ"""
    st.acronis_bios_ok = False
    for f in ("dat2.dat", "dat3.dat", "dat4.dat"):
        if not find_nocase(mnt, f):
            L.warn(f"{f} が 無いので、BIOS 用の 起動は 入れないよ (UEFI で 起動してね)")
            return
    if not step("BIOS 用の GRUB を 入れる (MBR・1CuteOS と 同じ やり方)",
                ["grub-install", "--target=i386-pc", f"--boot-directory={mnt}/cuteboot", "--no-floppy", "--force", dev], must=False):
        L.warn("BIOS 用の GRUB を 入れられなかったよ (UEFI で 起動してね)")
        return
    tmp = wpath("acronis_bios_grub.cfg")
    with open(tmp, "w") as f:
        f.write("""# 🌸 ODAME × AI-Claude君: BIOS から Acronis を 起動するよ (1CuteOS と 同じ やり方)
set timeout=5
set default=0
insmod part_msdos
insmod fat
insmod all_video
insmod gzio
search --no-floppy --set=root --file /dat2.dat
menuentry "Acronis (BIOS)" {
    set gfxpayload=1024x768,auto
    linux  /dat2.dat nouveau=off quiet force_modules=usbhid
    initrd /dat3.dat /dat4.dat
}
""")
    if step("BIOS 用 GRUB の 設定を 書く (dat2 / dat3 / dat4)", ["install", "-D", "-m", "0644", tmp, f"{mnt}/cuteboot/grub/grub.cfg"], must=False):
        if b"GRUB" in dev_read(dev, 0, 512):
            st.acronis_bios_ok = True
        else:
            L.warn("MBR に GRUB が 見つからないよ (BIOS では 起動しないかも・UEFI で 起動してね)")
    else:
        L.warn("BIOS 用 GRUB の 設定を 書けなかったよ (UEFI で 起動してね)")


# ==============================================================================
# 💽 DD モード (ISO を そのまま 書いて、1 バイトずつ くらべて 確かめるよ)
# ==============================================================================
def sfdisk_parts(dev, priv=True):
    """sfdisk -d の 部屋の 一覧 → [(名前, 始まり, 大きさ, 種類)]"""
    o = out_of(["sfdisk", "-d", dev], priv=priv)
    res = []
    for line in o.splitlines():
        if " : " not in line:
            continue
        s = re.search(r"start=\s*(\d+)", line)
        z = re.search(r"size=\s*(\d+)", line)
        t = re.search(r"type=\s*([0-9A-Fa-f-]+)", line)
        if s and z:
            res.append((line.split()[0], int(s.group(1)), int(z.group(1)), (t.group(1) if t else "").upper()))
    return res


def le32(v):
    return struct.pack("<I", v & 0xFFFFFFFF)


def dd_gpt_iso_to_mbr(dev):
    """GPT だけの 形の ISO (Ubuntu 24.04 から) を、DD の あとに MBR の 形に 書きかえる (古い BIOS の ため)"""
    if not DD_GPT_TO_MBR:
        return
    head = dev_read(dev, 0, 1024)
    if len(head) < 1024 or head[450] != 0xEE or head[512:520] != b"EFI PART":
        return
    if st.iso_kind == "rescue" or head[466] != 0:
        L.raw("  💽 GPT ＋ MBR (ハイブリッド) の ISO なので、表は そのまま に したよ")
        return
    iso_s = iso_z = efi_s = efi_z = 0
    for _, s, z, t in sfdisk_parts(dev):
        if t == "C12A7328-F81F-11D2-BA4B-00A0C93EC93B":
            efi_s, efi_z = s, z
        elif iso_z == 0 or s < iso_s:
            iso_s, iso_z = s, z
    if iso_z <= 0:
        L.warn("GPT の 形の ISO だけど、部屋の 一覧を 読めなかったので、MBR には しなかったよ")
        return
    alt = struct.unpack("<Q", head[512 + 32:512 + 40])[0]
    ent = b"\x80\xfe\xff\xff\x00\xfe\xff\xff" + le32(iso_s) + le32(iso_z)
    ent += (b"\x00\xfe\xff\xff\xef\xfe\xff\xff" + le32(efi_s) + le32(efi_z)) if efi_z > 0 else b"\x00" * 16
    ent += b"\x00" * 32
    tmp = wpath("mbr-entries.bin")
    with open(tmp, "wb") as f:
        f.write(ent)
    step("先頭の 表を MBR の 形に する (ISO の 部屋 ＋ EFI の 部屋・古い BIOS で はじかれない ように)",
         ["dd", f"if={tmp}", f"of={dev}", "bs=1", "seek=446", "count=64", "conv=notrunc,fsync", "status=none"])
    step("GPT の 本体を 消す (2 つの 表が ずれない ように)", ["dd", "if=/dev/zero", f"of={dev}", "bs=512", "seek=1", "count=33", "conv=notrunc,fsync", "status=none"])
    if 33 < alt < st.usb_bytes // 512:
        step("GPT の 控えを 消す", ["dd", "if=/dev/zero", f"of={dev}", "bs=512", f"seek={alt - 32}", "count=33", "conv=notrunc,fsync", "status=none"], must=False)
    os.remove(tmp)
    priv_quiet(["blockdev", "--rereadpt", dev])
    priv_quiet(["udevadm", "settle"])
    if out_of(["blkid", "-p", "-o", "value", "-s", "PTTYPE", dev], priv=True) == "dos":
        L.raw(f"  💽 GPT → MBR: ISO の 部屋 {iso_s}+{iso_z} / EFI の 部屋 {efi_s}+{efi_z} (控え {alt})")
    else:
        L.warn("先頭の 表を MBR の 形に できたか 確かめられなかったよ")


def mbr_append(dev, spec):
    """MBR の 表に 部屋を 1 つ 足す (sfdisk・起動の しくみと ISO の 中身には さわらない)"""
    return ["bash", "-c", 'printf "%s\\n" "$1" | sfdisk --append --no-reread --wipe never --wipe-partitions never "$2"', "_", spec, dev]


def dd_add_mbr_logical(dev, logical_start, size, fs_type, label):
    """ISO の 後ろに 拡張パーティションを 作って、その 中に 論理パーティションを 置く"""
    total_s = st.usb_bytes // 512
    if size <= 2048:
        L.error("論理パーティションの 大きさが 足りないよ")
        raise WriteFail("論理の 大きさ")
    parts = sfdisk_parts(dev)
    has_ext = any(t in ("5", "F", "05", "0F", "85") for _, _, _, t in parts)
    last_logical_end = 0
    for name, s, z, _ in parts:
        m = re.search(r"(\d+)$", name)
        if m and int(m.group(1)) >= 5:
            last_logical_end = max(last_logical_end, s + z)
    if last_logical_end > 0 and logical_start < last_logical_end + 2048:
        logical_start = (last_logical_end + 4095) // 2048 * 2048
    if label in ("DATA", "DATE"):
        size = total_s - logical_start - 2048
    logical_end = logical_start + size - 1
    ext_end = total_s - 2048
    if logical_end > ext_end:
        L.error("USB の 空き領域が 足りず、論理パーティションを 作れないよ")
        raise WriteFail("空きが 足りない")
    if not has_ext:
        ext_start = logical_start - 2048
        if ext_start < 2048:
            L.error("拡張パーティションの 開始位置が 不正だよ")
            raise WriteFail("拡張の 位置")
        step("MBR の 拡張パーティションを 作る (ISO の 後ろ)", mbr_append(dev, f"start={ext_start}, size={ext_end - ext_start + 1}, type=5"))
    step(f"拡張パーティション内に 論理パーティションを 作る ({label})", mbr_append(dev, f"start={logical_start}, size={logical_end - logical_start + 1}, type={fs_type}"))
    num = ""
    for name, s, _, _ in sfdisk_parts(dev):
        if s == logical_start:
            m = re.search(r"(\d+)$", name)
            num = m.group(1) if m else ""
            break
    st.dd_new_part = part_path(dev, num) if num else ""
    for _ in range(15):
        priv_quiet(["partx", "-a", dev])
        if num:
            priv_quiet(["partx", "-a", "--nr", num, dev])
        priv_quiet(["udevadm", "settle"])
        if st.dd_new_part and os.path.exists(st.dd_new_part):
            break
        time.sleep(1)
    L.raw(f"  足した 論理パーティション: {st.dd_new_part or '見つからない'} (始まり {logical_start})")


def dd_drop_gpt(dev):
    """MBR と GPT の 2 つの 表を 持つ ISO なら、GPT の 表を 外すよ (2 つの 表が ずれない ように)"""
    if out_of(["blkid", "-p", "-o", "value", "-s", "PTTYPE", dev], priv=True) != "dos":
        return
    if dev_read(dev, 512, 8) != b"EFI PART":
        return

    def gone():
        return dev_read(dev, 512, 8).rstrip(b"\0") != b"EFI PART" and \
            out_of(["blkid", "-p", "-o", "value", "-s", "PTTYPE", dev], priv=True) == "dos"
    step("GPT の 表を 外して、MBR の 表 だけに する (2 つの 表が ずれない ように)", ["sgdisk", "-z", dev], ok_check=gone)
    priv_quiet(["partprobe", dev])
    priv_quiet(["udevadm", "settle"])


def dd_safe_start(dev):
    """足す パーティションの 始まり … 表の いちばん 後ろ と ISO の 終わり の、後ろに ある 方より 先 (1MiB 区切り)"""
    last = max([s + z for _, s, z, _ in sfdisk_parts(dev)] + [0])
    last = max(last, (st.iso_bytes + 511) // 512)
    return (last + 2047) // 2048 * 2048


def dd_check_after_iso(part):
    try:
        s = int(open(f"/sys/class/block/{os.path.basename(part)}/start").read().strip())
    except (OSError, ValueError):
        s = -1
    L.kv("ISO の終わり", f"{(st.iso_bytes + 511) // 512} セクター ({gb_text(st.iso_bytes)})")
    L.kv("足した部屋の始まり", f"{s if s >= 0 else '(不明)'} セクター")
    if s < 0 or s * 512 < st.iso_bytes:
        L.error(f"足した パーティション ({part}) が ISO の 中身と 重なって いるので、ISO を 守る ために 止めるよ")
        raise WriteFail("ISO と 重なる")


def find_new_part(dev, pt):
    part = st.dd_new_part if pt == "dos" and st.dd_new_part and os.path.exists(st.dd_new_part) else ""
    if not part:
        for line in out_of(["lsblk", "-lnpbo", "NAME,TYPE,SIZE", dev]).splitlines():
            w = line.split()
            if len(w) == 3 and w[1] == "part" and w[2].isdigit() and int(w[2]) > 1048576:
                part = w[0]
    return part


def add_dd_data(dev):
    dlabel = "DATE" if st.iso_kind == "img" else "DATA"
    dd_drop_gpt(dev)
    priv_quiet(["partx", "-u", dev])
    priv_quiet(["udevadm", "settle"])
    pt = out_of(["blkid", "-p", "-o", "value", "-s", "PTTYPE", dev], priv=True)
    total_s = st.usb_bytes // 512
    mbr_type, gpt_type = {"ntfs": ("7", "0700"), "exfat": ("7", "0700"), "fat32": ("c", "0700")}.get(st.data_fs, ("83", "8300"))
    if pt == "gpt":
        step("GPT の 控えを USB の 最後へ 移す", ["sgdisk", "-e", dev])
        step("データ領域の パーティションを 足す (GPT・残り 全部)", ["sgdisk", "-n", f"0:{dd_safe_start(dev)}:0", "-t", f"0:{gpt_type}", "-c", f"0:{dlabel}", dev])
    elif pt == "dos":
        start = (((st.iso_bytes + 511) // 512 + 2047) // 2048 * 2048) + 2048
        size = total_s - start - 2048
        if size <= 204800:
            L.warn("残りが 100MB より 少ないので、データ領域は 作らないよ")
            return
        dd_add_mbr_logical(dev, start, size, mbr_type, dlabel)
    else:
        L.warn("ISO に パーティション表が 無いので、データ領域は 作れないよ")
        return
    for c in (["partx", "-a", dev], ["partx", "-u", dev], ["udevadm", "settle"]):
        priv_quiet(c)
    time.sleep(1)
    part = find_new_part(dev, pt)
    if not part or not os.path.exists(part):
        L.error("足した データ領域が 見つからないよ")
        raise WriteFail("データ領域が 無い")
    dd_check_after_iso(part)
    unmount_dev(dev)
    format_simple_data(st.data_fs, part, dlabel if st.data_fs == "ext4" else "DATA")


def add_dd_persistence(dev):
    label = "persistence" if st.live_type == "live" else "writable"
    if st.iso_kind == "img":
        label = "DATE"
    dd_drop_gpt(dev)
    priv_quiet(["partx", "-u", dev])
    priv_quiet(["udevadm", "settle"])
    pt = out_of(["blkid", "-p", "-o", "value", "-s", "PTTYPE", dev], priv=True)
    L.section(f"💾 {persist_word()}を 足す (DDモード・{label} / {st.persist_gb}GB)")
    if pt == "gpt":
        step("GPT の 控えを USB の 最後へ 移す", ["sgdisk", "-e", dev])
        step(f"{persist_word()}の パーティションを 足す (GPT)", ["sgdisk", "-n", f"0:{dd_safe_start(dev)}:+{st.persist_mb}M", "-t", "0:8300", "-c", f"0:{label}", dev])
    elif pt == "dos":
        start = (((st.iso_bytes + 511) // 512 + 2047) // 2048 * 2048) + 2048
        dd_add_mbr_logical(dev, start, st.persist_mb * 2048, "83", label)
    else:
        L.error("ISO に パーティション表が 無いので、保存領域を 足せないよ")
        raise WriteFail("表が 無い")
    for c in (["partx", "-a", dev], ["partx", "-u", dev], ["udevadm", "settle"]):
        priv_quiet(c)
    time.sleep(1)
    part = find_new_part(dev, pt)
    if not part or not os.path.exists(part):
        L.error("足した パーティションが 見つからないよ")
        raise WriteFail("保存領域が 無い")
    dd_check_after_iso(part)
    unmount_dev(dev)
    step(f"{persist_word()}を ext4 で フォーマット (ラベル: {label})", ["mkfs.ext4", "-F", "-q", "-L", label, part])
    if st.iso_kind != "img":
        hide_persist_part(part)
    if st.live_type == "live":
        pm = mount_to(part, "persist")
        priv_write(f"{pm}/persistence.conf", "/ union\n", "0644")
    if st.iso_kind != "img" and not st.iso_has_persistent:
        L.warn("この ISO の 起動メニューには persistent が 無いよ。起動メニューで e を 押して boot=casper の 後ろに persistent を 足してね")


def dd_protect_iso_part(dev):
    """ISO 本体の 部屋 (種類 0x00) を 0x96 (ISO 9660 の 印) に して、Windows などで「空き」と まちがわれない ように"""
    mbr = dev_read(dev, 0, 512)
    if len(mbr) < 512 or mbr[510:512] != b"\x55\xaa":
        return
    has_gpt = dev_read(dev, 512, 8) == b"EFI PART"
    for i in range(4):
        off = 446 + 16 * i
        typ = mbr[off + 4]
        sz = struct.unpack("<I", mbr[off + 12:off + 16])[0]
        if typ != 0 or sz == 0:
            continue
        if has_gpt:
            tmp = wpath("t96.bin")
            with open(tmp, "wb") as f:
                f.write(b"\x96")
            priv_quiet(["dd", f"if={tmp}", f"of={dev}", "bs=1", f"seek={off + 4}", "count=1", "conv=notrunc,fsync", "status=none"])
            os.remove(tmp)
        else:
            step(f"ISO 本体の 部屋を 保護する ({i + 1}番目・種類 0x00 → 0x96)", ["sfdisk", "--part-type", "--no-reread", dev, str(i + 1), "96"], must=False)
        priv_quiet(["sync"])
        priv_quiet(["blockdev", "--flushbufs", dev])
        if dev_read(dev, off + 4, 1) == b"\x96":
            L.raw(f"  🛡️ ISO 本体の 部屋 ({i + 1}番目) の 種類を 0x00 → 0x96 (ISO 9660) に したよ (大きさ {sz} セクター)")
        else:
            L.warn(f"ISO 本体の 部屋 ({i + 1}番目) の 保護が USB に 書けなかったよ (使うのには 困らないよ)")


def dd_protect_iso_gap(dev):
    """ISO の 中身なのに どの 部屋にも 入って いない 所 (Acronis など) を、保護の 部屋 (0xDA) で 包むよ"""
    if out_of(["blkid", "-p", "-o", "value", "-s", "PTTYPE", dev], priv=True) != "dos":
        return
    if dev_read(dev, 512, 8) == b"EFI PART":
        return
    iso_end = (st.iso_bytes + 511) // 512
    parts = sfdisk_parts(dev)
    maxend = 0
    for _, s, z, t in parts:
        if t.lstrip("0") in ("5", "F", "85"):
            continue
        if s < iso_end and s + z > maxend:
            maxend = s + z
    nprim = len([1 for name, _, _, _ in parts if re.search(r"[^0-9][1-4]$", name)])
    gap = iso_end - maxend
    if maxend <= 0 or gap < 2048:
        return
    if nprim >= 4:
        L.warn("ISO の 中身の 一部が「空き」に 見えるけど、MBR の 部屋の 数が いっぱいなので 保護 できなかったよ")
        return
    if not step(f"ISO の 中身を 保護の 部屋で 包む (種類 0xDA・{gap // 2048}MB)", mbr_append(dev, f"start={maxend}, size={gap}, type=da"), must=False):
        L.warn("ISO の 中身の 保護の 部屋を 作れなかったよ (使うのには 困らないよ)")


def cmp_step(desc, src, target, nbytes):
    if have("pv"):
        step_live(desc, ["bash", "-c", 'set -o pipefail; pv -n -s "$2" "$1" | cmp -n "$2" - "$3"', "_", src, str(nbytes), target])
    else:
        step_live(desc, ["cmp", "-n", str(nbytes), src, target])


def reread_and_log(dev):
    unmount_dev(dev)
    priv_quiet(["blockdev", "--rereadpt", dev])
    priv_quiet(["udevadm", "settle"])
    unmount_dev(dev)
    for ln in out_of(["lsblk", "-o", "NAME,SIZE,FSTYPE,LABEL", dev]).splitlines():
        L.raw("    " + ln)


def write_dd(dev):
    wipe_usb(dev)
    stage("💽 ③ 書き込み (ISO を そのまま 書く)")
    P.phase(5, 55)
    step_live("ISO を そのまま 書き込む (dd)", ["dd", f"if={st.iso_path}", f"of={dev}", "bs=4M", "conv=fsync", "oflag=direct", "status=progress"])
    priv_quiet(["blockdev", "--flushbufs", dev])
    P.phase(55, 95)
    cmp_step("書き込んだ 中身を ISO と くらべる (cmp)", st.iso_path, dev, st.iso_bytes)
    priv_quiet(["partprobe", dev])
    if st.iso_kind != "img":
        dd_gpt_iso_to_mbr(dev)
    if st.dd_only:
        stage("🔍 確認")
        reread_and_log(dev)
        return
    if st.dd_persist and st.persist_mb > 0:
        stage("💾 ④ 保存領域を 足す")
        add_dd_persistence(dev)
    if st.data_fs != "none":
        stage(f"📦 ⑤ 残りを データ領域に する ({st.data_fs})")
        add_dd_data(dev)
    stage("🔍 確認")
    if st.iso_kind != "img":
        dd_protect_iso_part(dev)
        dd_protect_iso_gap(dev)
    reread_and_log(dev)


def write_img_wrap(dev):
    """📦 表の ない img (中身が そのまま 1 つの 部屋) を 部屋に 入れて 書く"""
    img_mb = (st.iso_bytes + 1048575) // 1048576
    total_mb = st.usb_bytes // 1048576
    if img_mb + 2 > total_mb:
        L.error(f"USB が img より 小さいよ ({gb_text(st.usb_bytes)} < {gb_text(st.iso_bytes)})")
        raise WriteFail("USB が 小さい")
    pfs = {"vfat": "fat32", "ntfs": "ntfs", "exfat": "ntfs", "ext2": "ext4", "ext3": "ext4", "ext4": "ext4", "btrfs": "ext4", "xfs": "ext4"}.get(st.img_fs, "")
    wipe_usb(dev)
    stage("🎨 ③ 表と 部屋を 作る")
    pd = ""
    if st.scheme == "gpt":
        step("パーティション表を 作る (GPT)", ["parted", "-s", dev, "mklabel", "gpt"])
        step(f"① img の 部屋を 作る ({img_mb}MB)", ["parted", "-s", dev, "unit", "MiB", "mkpart", st.img_fslabel or "IMG"] + ([pfs] if pfs else []) + ["1", str(img_mb + 1)])
        dn = 1
        if st.dd_persist and st.persist_mb > 0:
            end = min(img_mb + 2 + st.persist_mb, total_mb - 1)
            step("② 保存場所の 部屋を 作る (DATE)", ["parted", "-s", dev, "unit", "MiB", "mkpart", "DATE", "ext4", str(img_mb + 2), str(end)])
            dn = 2
        refresh_parts(dev, dn)
        if dn == 2:
            pd = part_path(dev, 2)
    else:
        step("パーティション表を 作る (MBR)", ["parted", "-s", dev, "mklabel", "msdos"])
        step(f"① img の 部屋を 作る ({img_mb}MB)", ["parted", "-s", dev, "unit", "MiB", "mkpart", "primary"] + ([pfs] if pfs else []) + ["1", str(img_mb + 1)])
        step("起動フラグを 付ける", ["parted", "-s", dev, "set", "1", "boot", "on"], must=False)
        if total_mb - img_mb - 4 > 100:
            dd_add_mbr_logical(dev, (img_mb + 1) * 2048 + 2048, st.usb_bytes // 512 - (img_mb + 1) * 2048 - 4096, "83", "DATE")
            refresh_parts(dev, 1)
            pd = part_path(dev, 5)
            if not wait_part(pd, dev):
                L.error(f"データ (DATE) の 部屋 ({pd}) が 現れなかったよ")
                raise WriteFail("DATE が 現れない")
        else:
            L.warn("残りが 100MB より 少ないので、データ (DATE) は 作らないよ")
            refresh_parts(dev, 1)
    p1 = part_path(dev, 1)
    unmount_dev(dev)
    stage("📦 ④ img を ① の 部屋に 書く")
    P.phase(10, 55)
    step_live("img を ① の 部屋に そのまま 書く (dd)", ["dd", f"if={st.iso_path}", f"of={p1}", "bs=4M", "conv=fsync", "oflag=direct", "status=progress"])
    priv_quiet(["blockdev", "--flushbufs", p1])
    P.phase(55, 90)
    cmp_step("書き込んだ 中身を img と くらべる (cmp)", st.iso_path, p1, st.iso_bytes)
    rmp = wpath("rescue_boot")
    priv_quiet(["mkdir", "-p", rmp])
    if priv_ok(["mount", "-t", "vfat", p1, rmp]):
        boot = ptest(f"{rmp}/.cute_rescue_boot")
        if not boot and st.img_fslabel == "CUTE_RESCUE":
            L.warn("古い CUTE_RESCUE.img (起動の 部品 なし) なので、この USB だけでは 起動 しないよ。handmade (5.11.166 から) の [2] → [4] で 作り直してね")
            st.old_rescue_img = True
        if boot and st.scheme == "mbr":
            if have("grub-install") and os.path.isdir("/usr/lib/grub/i386-pc"):
                if not step("🕰️ BIOS 用の GRUB を 入れる (CUTE_RESCUE)", ["grub-install", "--target=i386-pc", f"--boot-directory={rmp}/boot", "--no-floppy", "--force", dev], must=False):
                    L.warn("BIOS 用の GRUB を 入れられなかったよ (UEFI では 起動 できるよ)")
            else:
                L.warn("grub-pc-bin が 無いので BIOS 用の GRUB は 入れないよ (UEFI では 起動 できるよ)")
        priv_quiet(["sync"])
        umount(rmp)
    if pd:
        stage("💾 ⑤ DATE (ext4) を 作る")
        unmount_dev(dev)
        step("データの 部屋を ext4 で フォーマット (DATE)", ["mkfs.ext4", "-F", "-q", "-L", "DATE", pd])
        give_data_ownership(pd, "ext4")
    stage("🔍 確認")
    reread_and_log(dev)

# ==============================================================================
# 🖥️ QEMU で 起動テスト (USB / img は「読むだけ」で つなぐ ・ ISO は CD として)
#   ・QEMU は root では なく、今の あなたとして 動かすよ (画面が 出ない 問題を 防ぐ ため)
#   ・USB を 読む ための 許可 (setfacl) は、テストの 間 だけ 付けて、終わったら 必ず 外すよ
# ==============================================================================
def qemu_firmware_args(mode):
    if mode != "UEFI":
        return []
    for f in ("/usr/share/ovmf/OVMF.fd", "/usr/share/OVMF/OVMF.fd"):
        if os.path.isfile(f):
            return ["-bios", f]
    for code_n, vars_n in (("OVMF_CODE_4M.fd", "OVMF_VARS_4M.fd"), ("OVMF_CODE.fd", "OVMF_VARS.fd")):
        code, var = f"/usr/share/OVMF/{code_n}", f"/usr/share/OVMF/{vars_n}"
        if os.path.isfile(code) and os.path.isfile(var):
            shutil.copyfile(var, wpath("ovmf_vars.fd"))
            return ["-machine", "q35", "-drive", f"if=pflash,format=raw,readonly=on,file={code}",
                    "-drive", f"if=pflash,format=raw,file={wpath('ovmf_vars.fd')}"]
    return None


def qemu_mem_mb():
    try:
        total = int(re.search(r"MemTotal:\s+(\d+)", open("/proc/meminfo").read()).group(1)) // 1024
    except (OSError, AttributeError, ValueError):
        total = 4096
    return max(1024, min(QEMU_MAX_MB, total // 2))


def qemu_grant(dev):
    if os.access(dev, os.R_OK):
        return True
    if not have("setfacl") or not priv_ok(["setfacl", "-m", f"u:{REAL_USER}:r", dev]):
        return False
    st.qemu_acl_dev = dev
    return True


def qemu_revoke():
    if st.qemu_acl_dev:
        priv_quiet(["setfacl", "-x", f"u:{REAL_USER}", st.qemu_acl_dev])
        st.qemu_acl_dev = ""


def qemu_display_args(mode):
    lst = sh(["qemu-system-x86_64", "-display", "help"], check_stop=False)[1].split()
    size = CFG["QEMU_SIZE"]
    if size != "full":
        a = ["-display", "gtk,zoom-to-fit=on"] if "gtk" in lst else (["-display", "sdl"] if "sdl" in lst else [])
        if mode != "UEFI":
            w, h = size.split("x")
            a += ["-global", f"VGA.xres={w}", "-global", f"VGA.yres={h}"]
        return a
    if "gtk" in lst:
        return ["-display", "gtk,full-screen=on,zoom-to-fit=on"]
    if "sdl" in lst:
        return ["-display", "sdl", "-full-screen"]
    return ["-full-screen"]


def qemu_win_place(name, w, h, qp):
    """QEMU の 窓を えらんだ 大きさに して、画面の まん中に 出す (xdotool が ある 時 だけ)"""
    if not have("xdotool"):
        return
    wid = ""
    for _ in range(30):
        if qp.poll() is not None:
            return
        wid = out_of(["xdotool", "search", "--name", "--", name]).split("\n")[0]
        if wid:
            break
        time.sleep(0.5)
    if not wid:
        return
    time.sleep(0.5)
    g = out_of(["xdotool", "getdisplaygeometry"]).split()
    if len(g) == 2 and g[0].isdigit():
        sw, sh_ = int(g[0]), int(g[1])
        if w > sw * 9 // 10:
            h, w = h * sw * 9 // 10 // w, sw * 9 // 10
        if h > sh_ * 9 // 10:
            w, h = w * sh_ * 9 // 10 // h, sh_ * 9 // 10
        out_of(["xdotool", "windowsize", wid, str(w), str(h)])
        out_of(["xdotool", "windowmove", wid, str((sw - w) // 2), str((sh_ - h) // 2)])


def qemu_key_watch(qp, name, as_root, flag):
    """全画面の 時: ESC か BackSpace で 起動テストを 終わる 見張り係 (xinput で すべての キーを 見る)"""
    if not (have("xinput") and os.environ.get("DISPLAY")):
        return
    x = subprocess.Popen(["stdbuf", "-oL", "xinput", "test-xi2", "--root"], stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, text=True)
    press = False
    try:
        while qp.poll() is None:
            r, _, _ = select.select([x.stdout], [], [], 0.5)
            if not r:
                continue
            line = x.stdout.readline()
            if not line:
                break
            if "RawKeyPress" in line:
                press = True
            elif "detail:" in line:
                d = line.split("detail:")[-1].strip()
                if press and d in ("9", "22"):            # 9 = ESC / 22 = BackSpace
                    win = out_of(["xdotool", "getactivewindow", "getwindowname"])
                    if not win or name in win or "QEMU" in win or qemu_is_fullscreen(name):
                        L.raw(f"    ⌨️ ESC / BackSpace を 押した (いちばん 前の 窓: {win or 'わからない'}) → QEMU を 閉じるよ")
                        flag.append(1)
                        if as_root:
                            priv_quiet(["pkill", "-TERM", "-f", "--", name])
                        else:
                            qp.terminate()
                press = False
    finally:
        x.terminate()


def qemu_is_fullscreen(name):
    if not have("xdotool"):
        return False
    g = out_of(["xdotool", "getdisplaygeometry"]).split()
    for wid in out_of(["xdotool", "search", "--name", "--", name]).split():
        if have("xprop") and "_NET_WM_STATE_FULLSCREEN" in out_of(["xprop", "-id", wid, "_NET_WM_STATE"]):
            return True
        geo = re.search(r"Geometry:\s*(\d+)x(\d+)", out_of(["xdotool", "getwindowgeometry", wid]))
        if geo and len(g) == 2 and geo.groups() == tuple(g):
            return True
    return False


def qemu_run(kind, target, mode):
    if not have("qemu-system-x86_64"):
        gui_msg("error", mk(P_RED, "❌ QEMU が 入って いないよ", "large") + "\nsudo apt install qemu-system-x86")
        return
    fw = qemu_firmware_args(mode)
    if fw is None:
        gui_msg("error", mk(P_RED, "❌ UEFI の 部品 (OVMF) が 見つからないよ", "large") + "\nsudo apt install ovmf")
        return
    work_dir()
    mem = qemu_mem_mb()
    qname = f"cute-USB-write {TOOL_VER} - {mode} 起動テスト"
    kvm = os.access("/dev/kvm", os.R_OK | os.W_OK)
    is_img = target.lower().endswith(".img")
    if mode == "UEFI":
        args = ["-name", qname, "-m", str(mem)] + fw + qemu_display_args(mode)
        if kvm:
            args.append("-enable-kvm")
        if kind == "usb" or is_img:
            args += ["-device", "qemu-xhci", "-device", "usb-tablet"]
    else:
        args = ["-name", qname, "-m", str(mem), "-smp", "2", "-device", "qemu-xhci", "-device", "usb-tablet", "-vga", "std"] + fw + qemu_display_args(mode)
        if kvm:
            args += ["-enable-kvm", "-cpu", "host"]
    as_root = False
    if kind == "usb":
        unmount_dev(target)
        args += ["-drive", f"file={target},format=raw,if=none,id=ubtusb,snapshot=on,cache=none", "-device", "usb-storage,drive=ubtusb,bootindex=0"]
        if not qemu_grant(target):
            as_root = True
    elif is_img:
        args += ["-drive", f"file={target},format=raw,if=none,id=ubtimg,snapshot=on", "-device", "usb-storage,drive=ubtimg,bootindex=0"]
    elif mode == "UEFI":
        args += ["-cdrom", target]
    else:
        args += ["-drive", f"file={target},format=raw,media=cdrom,readonly=on,if=none,id=ubtcd", "-device", "ide-cd,drive=ubtcd,bootindex=0"]
    L.raw("", f"  🖥️ QEMU 起動テスト: {kind} {target} / {mode} / メモリ {mem}MB", "    $ qemu-system-x86_64 " + " ".join(args))
    env = dict(os.environ, TMPDIR=WORK_DIR)
    if as_root:
        cmd = ["sudo", "-n", "env", f"TMPDIR={WORK_DIR}", f"DISPLAY={os.environ.get('DISPLAY', '')}",
               f"XAUTHORITY={os.environ.get('XAUTHORITY', os.path.join(REAL_HOME, '.Xauthority'))}", "qemu-system-x86_64"] + args
    else:
        cmd = ["qemu-system-x86_64"] + args
    t0 = time.time()
    log_out = open(wpath("qemu.txt"), "w")
    qp = subprocess.Popen(cmd, stdout=log_out, stderr=subprocess.STDOUT, env=env)
    flag = []
    if CFG["QEMU_SIZE"] == "full":
        th = threading.Thread(target=qemu_key_watch, args=(qp, qname, as_root, flag), daemon=True)
    else:
        w, h = (int(x) for x in CFG["QEMU_SIZE"].split("x"))
        th = threading.Thread(target=qemu_win_place, args=(qname, w, h, qp), daemon=True)
    th.start()
    rc = qp.wait()
    log_out.close()
    qemu_revoke()
    dt = time.time() - t0
    if flag:
        rc = 0
    if rc != 0 and dt < 5:
        txt = open(wpath("qemu.txt"), errors="replace").read().splitlines()[-20:]
        for ln in txt:
            L.raw("    | " + ln)
        L.raw(f"    => ❌ QEMU を 起動 できなかった (終了コード {rc})")
        gui_msg("error", mk(P_RED, "❌ QEMU を 起動 できなかったよ", "large") + "\n" + esc("\n".join(txt[-5:])))
        return
    L.raw(f"    => QEMU を 閉じた ({int(dt)}秒 動かした)")


def qemu_menu(kind, target):
    while True:
        full = CFG["QEMU_SIZE"] == "full"
        k = ask_menu("どれで起動テストする？", mk(P_BLUE, "🖥️ どれで 起動テスト する？", "large") + "\n" +
                     mk(P_GRAY, "読む だけで つなぐ から、USB / ISO には 書き込まないよ。" +
                        ("全画面で 開いて、ESC か BackSpace で、また ここに 戻るよ" if full else f"窓 ({CFG['QEMU_SIZE']}) で 開いて、✕ で 閉じると また ここに 戻るよ")),
                     "q_bios", [("q_bios", "🖥️ QEMU ・ 🕰️ BIOS", "古い パソコン / レガシー (ハイブリッド式)"),
                                ("q_uefi", "🖥️ QEMU ・ ⚡ UEFI", "今どきの パソコン"),
                                ("q_size", "📐 窓の 大きさ", "今は " + ("全画面" if full else CFG["QEMU_SIZE"]))])
        if k is None:
            return
        if k == "q_size":
            r = ask_menu("窓の大きさ", mk(P_BLUE, "📐 起動テストの 窓の 大きさを えらんでね", "large"), CFG["QEMU_SIZE"], [
                ("1024x768", "🔹 1024 × 768", "小さめ・ノートパソコン 向け"), ("1280x800", "🔸 1280 × 800", "⭐ おすすめ"),
                ("1600x900", "🔶 1600 × 900", "大きめ"), ("1920x1080", "🟧 1920 × 1080", "フル HD"),
                ("full", "🖥️ 全画面", "ESC か BackSpace で 戻る")])
            if r:
                CFG["QEMU_SIZE"] = r
                save_settings()
            continue
        qemu_run(kind, target, "UEFI" if k == "q_uefi" else "BIOS")


# ==============================================================================
# 🚀 最終確認 → 書き込み → 結果
# ==============================================================================
def method_text():
    sch = "GPT / UEFI" if st.scheme == "gpt" else "MBR / BIOS+UEFI"
    m = st.method
    if m == "win_ntfs":
        return f"Windows・NTFS方式 ({sch}): [NTFS] + [UEFI:NTFS]"
    if m == "win_fat32":
        return f"Windows・FAT32方式 ({sch}): [FAT32] (install.wim 自動分割)"
    if m == "linux_copy":
        t = ("🌸 Cute オリジナル ・ " if st.cute_original else "") + f"Linux・ふんわり標準方式 ({sch}): [{'NTFS' if st.linux_fs == 'ntfs' else 'FAT32'}]"
        if st.persist_mb > 0:
            t += f" + [保存領域 {st.persist_gb}GB]"
        if st.linux_fs == "ntfs":
            t += " + [UEFI:NTFS]"
        if st.win_rooms:
            t += " + [🪟 " + "/".join(r[3] for r in st.win_rooms) + "]"
        return t
    if m == "linux_isofile":
        inner = f"[{data_fs_name(st.ext4_data_fs)} Disk/USB(容量)]" + (f" + [保存領域 {st.persist_gb}GB]" if st.persist_mb > 0 else "")
        return f"Linux・ISO まるごと置き方式 ({sch}): [FAT32 起動の部屋] + [ext4 ISO 置き場] + " + (f"[拡張: {inner}]" if st.scheme == "mbr" else inner)
    if m == "linux_ext4":
        return f"Linux・ext4方式 ({sch}): [FAT32 起動の部屋] + [ext4 本体] + [{data_fs_name(st.ext4_data_fs)} Disk/USB(容量)]" + (f" + [保存領域 {st.persist_gb}GB]" if st.persist_mb > 0 else "")
    if m == "esp_copy":
        return "ESPコピー (GPT / UEFI): [FAT32 EFIシステム]"
    if m == "fat_data":
        return "普通の書き方 (MBR / BIOS+UEFI): [FAT32 ISO の中身]" + (f" + [拡張 → 論理: データ {st.data_fs}]" if st.data_fs != "none" else "")
    if m == "img_wrap":
        t = f"表の ない img を 部屋に 入れる ({'GPT' if st.scheme == 'gpt' else 'MBR'}): [① img の 部屋 {st.img_fs}]"
        if st.scheme == "gpt" and st.persist_mb > 0:
            t += f" + [保存場所 {st.persist_gb}GB DATE]"
        if st.scheme == "mbr":
            t += " + [拡張: データ ext4 DATE 残り全部]"
        return t
    src = "img" if st.iso_kind == "img" else "ISO"
    if st.dd_only:
        return f"DD だけ: {src} を そのまま 書く (何も 足さない)"
    t = f"DD: {src} を そのまま 書く"
    if st.dd_persist and st.persist_mb > 0:
        t += f" + [{persist_word()} {st.persist_gb}GB]"
    if st.data_fs != "none":
        t += f" + [データ {st.data_fs}]"
    return t


def show_layout():
    """できあがる USB の 中身と、起動の しかた (最終確認で 見せる)"""
    m, out = st.method, []
    table = "MBR" if st.scheme == "mbr" else "GPT"
    if m == "dd":
        table = "img のまま" if st.iso_kind == "img" else "ISO のまま"
    out.append(f"📋 できあがる USB の 中身 (パーティション表: {table})")
    dname = data_fs_name(st.ext4_data_fs)
    win_ok = " (Windows でも 使えるよ)" if st.ext4_data_fs in ("ntfs", "exfat", "fat32") else " (Linux 用)"
    plab = "persistence" if st.live_type == "live" else "casper-rw"
    mbr_flag = " (起動フラグ)" if st.scheme == "mbr" else ""
    if m == "win_ntfs":
        out += [f"  1) NTFS … Windows の インストーラーの 中身{mbr_flag}", "  2) UEFI:NTFS 1MB … UEFI の パソコンで 起動する ための 係"]
    elif m == "win_fat32":
        out.append("  1) FAT32 … Windows の インストーラーの 中身 (install.wim は 分けて 入れるよ)")
    elif m == "linux_copy":
        n = 1
        out.append(f"  {n}) {'NTFS' if st.linux_fs == 'ntfs' else 'FAT32'} … Linux の 中身{mbr_flag}")
        for cx in st.cute_extras:
            out.append(f"        └ 🛡️ {cx} (本体の 中・Cute の 起動メニューに 出るよ)")
        for r in st.win_rooms:
            n += 1
            out.append(f"  {n}) NTFS … 🪟 {r[3]} の 部屋 ({r[0]}・{r[2]}MB)")
        if st.persist_mb > 0:
            n += 1
            out.append(f"  {n}) {st.persist_gb}GB … 保存領域 (casper-rw)")
        if st.linux_fs == "ntfs":
            out.append(f"  {n + 1}) UEFI:NTFS 1MB … UEFI の パソコンで 起動する ための 係")
    elif m == "linux_isofile":
        out.append("  1) FAT32 (256MB) … 起動の 部屋 (EFI・GRUB・Cute の 起動メニュー)" + mbr_flag)
        out.append("  2) ext4 … ISO の 置き場 (cute-iso/ に ISO ファイルを そのまま 1 個)")
        if st.scheme == "gpt":
            out.append(f"  3) {dname} … 残り 全部の データ置き場{win_ok}")
            if st.persist_mb > 0:
                out.append(f"  4) {st.persist_gb}GB … 保存領域 ({plab})")
        else:
            out.append("  3) 拡張 … 下の 論理の 部屋を 入れる 箱")
            out.append(f"     5) {dname} … 残り 全部の データ置き場 (論理){win_ok}")
            if st.persist_mb > 0:
                out.append(f"     6) {st.persist_gb}GB … 保存領域 (論理・{plab})")
    elif m == "linux_ext4":
        out += [f"  1) FAT32 (256MB〜) … 起動の 部屋 (EFI・GRUB・起動メニュー・カーネル・initrd){mbr_flag}",
                "  2) ext4 … Linux の 中身 まるごと (本体・squashfs)", f"  3) {dname} … 残り 全部の データ置き場{win_ok}"]
        if st.persist_mb > 0:
            out.append(f"  4) {st.persist_gb}GB … 保存領域 ({plab})")
    elif m == "esp_copy":
        out.append("  1) FAT32 (EFI システム) … ISO の 中身")
    elif m == "fat_data":
        out.append("  1) FAT32 … ISO の 中身 (起動フラグ)")
        if st.data_fs != "none":
            out.append(f"  2) 拡張 → 5) {st.data_fs} 残り 全部 … データ領域 (DATA)")
    elif m == "img_wrap":
        out.append(f"  1) {st.img_fs or '?'} ({gb_text(st.iso_bytes)}) … img の 中身 ({st.img_fslabel or '名前なし'}){mbr_flag}")
        if st.scheme == "mbr":
            out += ["  2) 拡張 … 下の 論理の 部屋を 入れる 箱", "     5) ext4 残り 全部 … データ (DATE)"]
        elif st.persist_mb > 0:
            out.append(f"  2) {st.persist_gb}GB … 保存場所 (ext4・DATE)")
    elif m == "dd":
        out.append("  ・ISO を そのまま (Linux なら ① iso9660 本体 ＋ ② 5M の EFI の 部屋 が 入るよ)")
        if st.dd_persist and st.persist_mb > 0:
            out.append(f"  ＋ {st.persist_gb}GB … {persist_word()} ({'DATE' if st.iso_kind == 'img' else ('persistence' if st.live_type == 'live' else 'writable')})")
        if st.data_fs != "none":
            out.append(f"  ＋ {st.data_fs} 残り 全部 … データ領域 (DATA)")
    out.append("⚡ 起動の しかた")
    if m == "dd":
        out.append("  ISO に 入って いる 起動の しくみを、そのまま 使うよ")
        return "\n".join(out)
    if m == "img_wrap":
        out.append("  ① の 部屋に 入って いる 起動の しくみを、そのまま 使うよ (img の 中身 しだい)")
        return "\n".join(out)
    if st.scheme == "mbr":
        out.append({"win_ntfs": "  🕰️ BIOS … GRUB が Windows の bootmgr を 呼び出すよ", "win_fat32": "  🕰️ BIOS … GRUB が Windows の bootmgr を 呼び出すよ",
                    "linux_isofile": "  🕰️ BIOS … GRUB が 1) の 起動メニューを 読んで、2) の ISO ファイルを 開くよ",
                    "linux_ext4": "  🕰️ BIOS … GRUB は 1) の 中 だけを 読むよ (古い BIOS でも 読めるよ)",
                    "linux_copy": "  🕰️ BIOS … Syslinux が 1) の 中の 起動メニュー (isolinux) を 読むよ",
                    "fat_data": "  🕰️ BIOS … GRUB が 1) の dat2.dat / dat3.dat / dat4.dat を 読むよ (1CuteOS と 同じ やり方)"}.get(m, "  🕰️ BIOS … GRUB が 1) の 中の 起動メニュー (grub.cfg) を 読むよ"))
    else:
        out.append("  🕰️ BIOS … 使わないよ (GPT は UEFI の パソコン用)")
    if m == "linux_isofile":
        out += ["  ⚡ UEFI … 1) の EFI (ISO の 署名つきの 入り口) から 入って、同じ 起動メニューを 読むよ",
                "  🐧 起動した あとは、Linux が 自分で 2) の ISO ファイルを 見つけて 開くよ" + (" (保存領域も)" if st.persist_mb > 0 else "")]
    elif m == "linux_ext4":
        out += ["  ⚡ UEFI … 1) の EFI から 入って、1) の 起動メニューを 読むよ",
                "  🐧 起動した あとは、Linux が 自分で 2) の 本体" + ("と 4) の 保存領域" if st.persist_mb > 0 else "") + "を 見つけるよ"]
    elif m == "win_ntfs" or (m == "linux_copy" and st.linux_fs == "ntfs"):
        out.append("  ⚡ UEFI … いちばん 後ろの UEFI:NTFS が 1) の NTFS を 読める ように してから 起動するよ")
    else:
        out.append("  ⚡ UEFI … 1) の 中の EFI/BOOT/BOOTX64.EFI から、そのまま 起動するよ")
    return "\n".join(out)


def final_confirm():
    """⑤ 最終確認: 中身を 見せる → ログインの パスワード (3 回 ちがったら キャンセル)"""
    layout = show_layout()
    t = (mk(P_RED, "⚠️ 最終確認", "x-large") + "\n\n" +
         mk(P_PINK, "💿 ISO") + "      " + esc(os.path.basename(st.iso_path)) + "\n" +
         mk(P_PINK, "💾 USB") + "      " + esc(f"{st.usb_dev} ({gb_text(st.usb_bytes)}) {dev_field(st.usb_dev, 'MODEL')}") + "\n" +
         mk(P_PINK, "🎀 作り方") + "  " + esc(method_text()) + "\n" + esc(layout) + "\n\n" +
         mk(P_RED, "USB の 中身は、ぜんぶ 消えるよ！", "large"))
    st.menu_action = "back"
    r = ui(ui_question, t, ["🏠 最初の画面へ", "一つ前へ", "🔐 パスワードを 入れに 進む"], 720)
    if r == "🏠 最初の画面へ":
        st.menu_action = "home"
        L.raw("  最終確認: 最初の 画面へ")
        return False
    if r != "🔐 パスワードを 入れに 進む":
        L.raw("  最終確認: 一つ前へ 戻る")
        return False
    # sudo に パスワードが いらない パソコン (ライブ起動 など) は、Y の 入力で 確かめるよ
    if os.geteuid() == 0 or subprocess.run(["sudo", "-k", "-n", "true"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
        L.raw("  最終確認: sudo に パスワードが いらない 設定 → Y の 入力で 確認")
        return confirm_by_y()
    for tries in (1, 2, 3):
        pw = ui(ui_entry, f"🔐 cute-USB-write ・ 最終確認 ({tries}/3)",
                mk(P_RED, "🔐 本当に 書き込むなら、ログインの パスワードを 入れてね", "large") + "\n" +
                mk(P_GRAY, f"USB の 中身は、ぜんぶ 消えるよ ({st.usb_dev})"), True, "💥 書き込む", "やめる", 640)
        if pw is None:
            L.raw("  最終確認: キャンセル (パスワードの 窓)")
            return False
        if sudo_validate(pw, forget=True):
            st.pw = pw
            pw = ""
            L.raw("  最終確認: パスワード OK")
            return True
        pw = ""
        L.raw(f"  最終確認: パスワードが ちがった ({tries} 回目)")
        if tries >= 3:
            gui_msg("info", mk(P_LAV, "🍵 3 回 ちがったので、安全の ため キャンセル したよ", "large"))
            return False
        gui_msg("warning", mk(P_GOLD, "🔐 パスワードが ちがう みたい…", "large") + f"\nもう 一度 入れてね (あと {3 - tries} 回)")
    return False


def confirm_by_y():
    for tries in range(1, 6):
        ans = ui(ui_entry, "💖 cute-USB-write ・ 最終確認", mk(P_RED, "🔥 本当に 書き込むなら  Y  と 入力してね", "large") + "\n" +
                 mk(P_GRAY, "(y / Ｙ / yes でも OK)"), False, "💥 書き込む", "やめる", 520)
        if ans is None:
            L.raw("  最終確認: キャンセル")
            return False
        w = normalize_word(ans)
        if w in ("Y", "YES"):
            L.raw(f"  最終確認: Y (入力: {ans})")
            return True
        if w in ("B", "Q", "NO", "N"):
            L.raw(f"  最終確認: キャンセル (入力: {ans})")
            return False
        L.raw(f"  最終確認: 入力が Y では なかった (入力: {ans or '(空)'})")
        if tries >= 5:
            gui_msg("info", mk(P_LAV, "🍵 5 回 ちがったので、安全の ため キャンセル したよ"))
            return False
        gui_msg("warning", mk(P_GOLD, f"⚠️「{ans or '(空っぽ)'}」だと 書き込めないよ") + "\nY と 入力してね (やめる 時は [やめる])")
    return False


WRITERS = {}


def do_write():
    dev = st.usb_dev
    L.section("💾 書き込み先の USB (書き込む 前)")
    L.kv("USB", f"{dev} ({gb_text(st.usb_bytes)}) {dev_field(dev, 'MODEL')}")
    L.kv("つなぎ方", f"{dev_field(dev, 'TRAN')} / リムーバブル={dev_field(dev, 'RM')}")
    for ln in out_of(["lsblk", "-o", "NAME,SIZE,FSTYPE,LABEL,MOUNTPOINT", dev]).splitlines():
        L.raw("    " + ln)
    L.section("🎀 作り方")
    L.kv("作り方", method_text())
    L.section("🚀 書き込みの 記録")
    work_dir()
    st.current_dev, st.writing, st.stop_req = dev, True, False
    st.old_rescue_img = False
    t0 = time.time()
    P.reset(5 if st.method == "dd" else 10)
    P.on = True
    work_open("書き込み中", "🚀 書き込みを はじめるよ")
    ok = True
    try:
        WRITERS[st.method](dev)
    except WriteFail as e:
        ok = False
        dbg("WriteFail", e)
    except Stopped:
        raise                   # お片付けと ログ (中断) は goodbye が するよ
    work_say("🧹 仕上げ中 … USB に 書き込んで いるよ")
    flush_with_progress()
    clean_workspace()
    unmount_dev(dev)
    priv_quiet(["blockdev", "--flushbufs", dev])
    st.writing = False
    L.section("💾 書き込み先の USB (書き込んだ あと)")
    priv_quiet(["partprobe", dev])
    for ln in out_of(["lsblk", "-o", "NAME,SIZE,FSTYPE,LABEL", dev]).splitlines():
        L.raw("    " + ln)
    for ln in out_of(["sfdisk", "-l", dev], priv=True).splitlines():
        L.raw("    " + ln)
    dt = int(time.time() - t0)
    errs = list(L.errors)
    L.finish(f"成功 🎉 ({dt // 60}分{dt % 60}秒)" if ok else "失敗 ❌")
    if ok:
        P.send(100)
    P.on = False
    work_close()
    st.pw = ""
    if getattr(st, "unattended", False):
        return ok
    if ok:
        t = (mk(P_MINT, "🎉 起動 できる USB が できたよ！", "x-large") + "\n\n" +
             mk(P_PINK, "⏱️ かかった 時間") + f"  {dt // 60}分{dt % 60}秒\n" +
             mk(P_PINK, "⏏️") + "  アンマウント 済み だから、抜いても OK だよ")
        if st.method == "fat_data":
            t += "\n" + (mk(P_MINT, "🕰️ BIOS 用の 起動 (GRUB → dat2 / dat3 / dat4) も 入れたよ") if st.acronis_bios_ok
                         else mk(P_RED, "⚠️ BIOS 用の 起動は 入らなかったよ (UEFI で 起動してね)"))
        if st.old_rescue_img:
            t += "\n" + mk(P_GOLD, "⚠️ 古い CUTE_RESCUE.img だったよ。起動の 部品が 入って いないので、この USB だけでは 起動 しないよ")
        t += "\n" + mk(P_GRAY, "📝 ログ: " + L.shown())
        gui_msg("info", t)
    else:
        t = mk(P_RED, "💧 うまく 作れなかったよ…", "x-large") + "\n\n" + "".join("・" + esc(e) + "\n" for e in errs)
        t += "\n" + mk(P_GRAY, "📝 ログ: " + L.shown()) + "\n" + mk(P_GRAY, "困った 時は、この ログを 見せてね")
        gui_msg("error", t, 640)
    return ok


def after_menu():
    if gui_ask(mk(P_BLUE, "🖥️ できたての USB を 起動テスト して みる？", "large") + "\n" +
               mk(P_GRAY, "QEMU で、USB を 読む だけで つなぐよ (書き込まないよ)"), "見てみる 🖥️", "最初の画面へ"):
        qemu_menu("usb", st.usb_dev)


def menu_qemu_usb():
    st.reset_iso()
    work_dir()
    L.start()
    L.section("🖥️ できあがった USB を QEMU で 起動テスト")
    if not pick_usb_loop("起動テストする USB を えらんでね (読む だけ・書き込まないよ)"):
        L.finish("キャンセル (USB を 選ばなかった)")
        return
    L.kv("USB", f"{st.usb_dev} ({gb_text(st.usb_bytes)}) {dev_field(st.usb_dev, 'MODEL')}")
    st.current_dev = st.usb_dev
    qemu_menu("usb", st.usb_dev)
    st.current_dev = ""
    L.finish("QEMU 起動テスト おしまい")
    clean_workspace()


def menu_qemu_iso():
    work_dir()
    if not pick_iso():
        if st.pick_canceled:
            return
        return
    L.start()
    L.section("💿 ISO を QEMU で 下見")
    analyze_iso(st.iso_path)
    log_iso_info()
    qemu_menu("iso", st.iso_path)
    L.finish("ISO の 下見 おしまい")
    clean_workspace()


# ==============================================================================
# 📌 メニュー / デスクトップに 登録 ・ 下の パネルに 置く (使う 人が 選んだ 時 だけ)
#   置いた 起動ボタンには 目印 X-Cute-USB-Write=1 を 付けて、外す 時は 目印の ある もの だけ 消すよ
# ==============================================================================
def desktop_quote(s):
    return s.replace("\\", "\\\\\\\\").replace('"', '\\\\"').replace("`", "\\\\`").replace("$", "\\\\$")


def launcher_text():
    ex = f'"{desktop_quote(SELF)}"' if IS_APPIMAGE else f'{sys.executable} "{desktop_quote(SELF)}"'
    return "\n".join(["[Desktop Entry]", "Type=Application", "Version=1.0", "Name=cute-USB-write", "Name[ja]=cute-USB-write 💿",
                      "GenericName=Bootable USB Writer", "GenericName[ja]=起動 USB つくり屋さん",
                      "Comment=ISO・img から、パソコンを 起動 できる USB を 作るよ (ODAME × AI-Claude君 共同制作)",
                      "Keywords=USB;ISO;boot;write;起動;書き込み;cute;", f"Exec={ex}", f"Path={APP_DIR}"] +
                     ([f"Icon={APP_ICON}"] if APP_ICON else []) +
                     ["Terminal=false", "StartupNotify=true", "Categories=Utility;", "X-Cute-USB-Write=1", ""])


def menu_launcher_path():
    return os.path.join(REAL_HOME, ".local/share/applications/cute-USB-write.desktop")


def desktop_launcher_path():
    d = out_of(["xdg-user-dir", "DESKTOP"]) if have("xdg-user-dir") else ""
    if not d or d == REAL_HOME or not os.path.isdir(d):
        d = next((x for x in (os.path.join(REAL_HOME, "デスクトップ"), os.path.join(REAL_HOME, "Desktop")) if os.path.isdir(x)), "")
    return os.path.join(d, "cute-USB-write.desktop") if d else ""


def put_launcher(f, outside=True):
    new = launcher_text()
    try:
        if os.path.isfile(f):
            old = open(f, encoding="utf-8", errors="replace").read()
            if old == new:
                return True
            if outside and "X-Cute-USB-Write=1" not in old:
                L.warn(f"同じ 名前の ほかの ボタンが あったので、上書き しなかったよ: {f}")
                return False
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f + ".tmp", "w", encoding="utf-8") as w:
            w.write(new)
        os.replace(f + ".tmp", f)
        os.chmod(f, 0o755)
    except OSError:
        return False
    if have("gio"):
        out_of(["gio", "set", f, "metadata::trusted", "true"])
    return True


def remove_launcher(f):
    try:
        if f and os.path.isfile(f) and "X-Cute-USB-Write=1" in open(f, encoding="utf-8", errors="replace").read():
            os.remove(f)
    except OSError:
        pass


def apply_register():
    ok = True
    mf, df = menu_launcher_path(), desktop_launcher_path()
    if CFG["REGISTER"] in ("menu", "both"):
        ok &= put_launcher(mf)
    else:
        remove_launcher(mf)
    if CFG["REGISTER"] in ("desktop", "both"):
        ok &= bool(df) and put_launcher(df)
    elif df:
        remove_launcher(df)
    if os.path.isfile(os.path.join(REAL_HOME, ".local/share/applications/mimeinfo.cache")):
        out_of(["update-desktop-database", os.path.join(REAL_HOME, ".local/share/applications")])
    return ok


def register_name():
    return {"menu": "登録中 (📋 メニュー)", "desktop": "登録中 (🖥️ デスクトップ)", "both": "登録中 (🌈 メニューと デスクトップ)"}.get(
        CFG["REGISTER"], "まだ 登録して いないよ (スタートメニューや デスクトップに 出せるよ)")


def register_menu_screen():
    items = [("menu", "📋 メニュー だけ", "スタートメニューと 検索に 出るよ  ⭐ おすすめ"),
             ("desktop", "🖥️ デスクトップ だけ", "デスクトップに アイコンが 出るよ"),
             ("both", "🌈 メニューと デスクトップ", "両方に 出るよ")]
    if CFG["REGISTER"] != "none":
        items.append(("none", "🧹 登録を 外す", "置いた ボタンを 全部 消して、元どおりに するよ"))
    r = ask_menu("メニューに登録", mk(P_PINK, "📌 cute-USB-write を どこに 登録 する？", "large") + "\n" +
                 mk(P_GRAY, "置くのは 猫ちゃん アイコンの 起動ボタン 1 つずつ だけ。いつでも「🧹 登録を 外す」で 元どおりに できるよ") + "\n" +
                 mk(P_GOLD, "⚠️ フォルダーごと 消す 時は、先に「🧹 登録を 外す」を してね") + "\n" + mk(P_LAV, "今: " + register_name()),
                 "menu" if CFG["REGISTER"] == "none" else CFG["REGISTER"], items)
    if r is None:
        return
    CFG["REGISTER"] = r
    save_settings()
    if apply_register():
        if r == "none":
            gui_msg("info", mk(P_LAV, "🧹 登録を 外したよ", "large") + "\nメニューと デスクトップは、元どおり だよ")
        else:
            gui_msg("info", mk(P_MINT, "📌 登録したよ！", "large") + "\n" + esc(register_name()) + "\n" +
                    mk(P_GRAY, "メニューでは「cute」や「USB」で 検索 しても 出てくるよ") + "\n" +
                    mk(P_GRAY, "デスクトップの ボタンは、最初の 1 回 だけ「信頼して 起動する」と 聞かれる ことが あるよ"))
    else:
        gui_msg("warning", mk(P_GOLD, "⚠️ 登録 できない ところが あったよ", "large") + "\nデスクトップの フォルダーが 見つからなかったかも。メニュー だけなら 登録 できるよ")


def panel_tool(act):
    """0 = できた・ある / 1 = 無い / 2 = パネルが 見つからない (Cinnamon の ピン留め / GNOME の お気に入り)"""
    import json
    app = "cute-USB-write.desktop"
    found = has = False
    for f in sorted(glob.glob(os.path.join(REAL_HOME, ".config/cinnamon/spices/grouped-window-list@cinnamon.org/*.json"))):
        try:
            d = json.load(open(f, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        pa = d.get("pinned-apps")
        if not isinstance(pa, dict):
            continue
        found = True
        v = pa.get("value")
        if not isinstance(v, list):
            v = list(pa.get("default") or [])
        has = has or app in v
        nv = v + [app] if act == "add" and app not in v else ([x for x in v if x != app] if act == "remove" else v)
        if nv != v:
            pa["value"] = nv
            fd, tmp = tempfile.mkstemp(dir=os.path.dirname(f), prefix=".cute-panel-")
            with os.fdopen(fd, "w", encoding="utf-8") as w:
                json.dump(d, w, ensure_ascii=False, indent=4)
            os.chmod(tmp, os.stat(f).st_mode & 0o777)
            os.replace(tmp, f)
    if "GNOME" in os.environ.get("XDG_CURRENT_DESKTOP", "").upper():
        r = subprocess.run(["gsettings", "get", "org.gnome.shell", "favorite-apps"], capture_output=True, text=True)
        if r.returncode == 0:
            try:
                favs = ast.literal_eval(r.stdout.strip().replace("@as ", "", 1))
                found = True
                has = has or app in favs
                nf = favs + [app] if act == "add" and app not in favs else ([x for x in favs if x != app] if act == "remove" else favs)
                if nf != favs:
                    subprocess.run(["gsettings", "set", "org.gnome.shell", "favorite-apps", str(nf)])
            except (ValueError, SyntaxError):
                pass
    if not found:
        return 2
    if act == "check":
        return 0 if has else 1
    return 0


def panel_name():
    return {0: "パネルに 置いて あるよ (押すと 外す)", 2: "パネルが 見つからないよ (Cinnamon・GNOME で 使えるよ)"}.get(
        panel_tool("check"), "画面 下の パネルに 猫ちゃんの ボタンを ピン留め")


def panel_screen():
    s = panel_tool("check")
    if s == 2:
        gui_msg("warning", mk(P_GOLD, "⚠️ 下の パネルが 見つからないよ", "large") + "\nCinnamon (グループ化 ウィンドウ一覧) か GNOME の 時に 使えるよ\n" +
                mk(P_GRAY, "かわりに「📌 メニューに 登録」から メニューや デスクトップに 出せるよ"))
        return
    if s == 0:
        if not gui_ask(mk(P_PINK, "📌 下の パネルから 外す？", "large") + "\n" + mk(P_GRAY, "メニューの 登録は そのまま 残すよ"), "🧹 外す", "もどる"):
            return
        if panel_tool("remove") == 0:
            gui_msg("info", mk(P_LAV, "🧹 下の パネルから 外したよ", "large"))
        else:
            gui_msg("warning", mk(P_GOLD, "⚠️ 外せなかったよ", "large") + "\nパネルを 右クリック →「ピン留めを 外す」でも 外せるよ")
        return
    CFG["REGISTER"] = {"none": "menu", "desktop": "both"}.get(CFG["REGISTER"], CFG["REGISTER"])
    save_settings()
    if not apply_register() or not os.path.isfile(menu_launcher_path()):
        gui_msg("warning", mk(P_GOLD, "⚠️ メニューの 起動ボタンを 置けなかったよ", "large") + "\nパネルに 置くには メニューの 起動ボタンが 要るよ")
        return
    time.sleep(1)
    if panel_tool("add") == 0 and panel_tool("check") == 0:
        gui_msg("info", mk(P_MINT, "📌 下の パネルに 置いたよ！", "large") + "\n画面 下の パネルに 猫ちゃんの ボタンが 出るよ\n" +
                mk(P_GRAY, "出ない 時は、いちど ログアウト して 入り直してね"))
    else:
        gui_msg("warning", mk(P_GOLD, "⚠️ パネルに 置けなかったよ", "large") + "\nメニューで「cute」と 検索して、出た ボタンを 右クリック →「パネルに 追加」でも 置けるよ")


# ==============================================================================
# 🤝 Cute-handmade-Linux から 使う「計画 だけ」と「計画の 通りに 書く」
#   計画ファイルは bash でも 読める 形 (名前='値') のまま だよ (前の 版の 計画も 読めるよ)
# ==============================================================================
PLAN_VARS = ["USB_SERIAL", "USB_MODEL", "USB_BYTES", "METHOD", "SCHEME", "LINUX_FS", "DD_PERSIST", "DD_ONLY", "PERSIST_MB",
             "PERSIST_GB", "PERSIST_FS", "DATA_FS", "EXT4_DATA_FS", "WIN_ROOMS_STR", "WIN11_BYPASS", "CUTE_ORIGINAL", "CUTE_EXTRAS_STR"]
ARGS = {"plan_out": "", "plan_in": "", "plan_iso": "", "plan_size": 0, "auto_make": False}


def plan_mode():
    import shlex
    if not os.path.isfile(ARGS["plan_iso"]):
        return 1
    work_dir()
    st.iso_path = os.path.realpath(ARGS["plan_iso"])
    L.start()
    L.section("🗓️ 計画 だけ 作るよ (Cute-handmade-Linux から)")
    analyze_iso(st.iso_path)
    if ARGS["plan_size"] > st.iso_bytes:
        st.iso_bytes = ARGS["plan_size"]
    L.kv("計算に使う ISO の大きさ", f"{gb_text(st.iso_bytes)} (目安)")
    if not pick_usb_loop():
        L.finish("計画: キャンセル (USB を 選ばなかった)")
        return 1
    if not choose_plan():
        L.finish("計画: キャンセル (作り方)")
        return 1
    if not final_confirm():
        L.finish("計画: キャンセル (最終確認)")
        st.pw = ""
        return 1
    st.pw = ""
    vals = {"USB_SERIAL": dev_field(st.usb_dev, "SERIAL").replace(" ", ""), "USB_MODEL": dev_field(st.usb_dev, "MODEL"),
            "USB_BYTES": st.usb_bytes, "METHOD": st.method, "SCHEME": st.scheme, "LINUX_FS": st.linux_fs,
            "DD_PERSIST": int(st.dd_persist), "DD_ONLY": int(st.dd_only), "PERSIST_MB": st.persist_mb, "PERSIST_GB": st.persist_gb,
            "PERSIST_FS": "ext4", "DATA_FS": st.data_fs, "EXT4_DATA_FS": st.ext4_data_fs,
            "WIN_ROOMS_STR": "\n".join("|".join(str(x) for x in r) for r in st.win_rooms),
            "WIN11_BYPASS": int(st.win11_bypass), "CUTE_ORIGINAL": int(st.cute_original), "CUTE_EXTRAS_STR": "\n".join(st.cute_extras)}
    with open(ARGS["plan_out"], "w", encoding="utf-8") as f:
        f.write(f"# cute-USB-write {TOOL_VER} の 計画 ({time.strftime('%Y-%m-%d %H:%M')})\n")
        for k in PLAN_VARS:
            f.write(f"{k}={shlex.quote(str(vals[k]))}\n")
    L.kv("計画", f"USB={st.usb_dev} ({vals['USB_MODEL']} / SERIAL={vals['USB_SERIAL'] or 'なし'} / {gb_text(st.usb_bytes)}) 作り方={method_text()}")
    L.finish("計画を 保存したよ")
    return 0


def read_plan(path):
    """計画ファイルを bash に 読んで もらって、値を 受け取る (前の 版の $'…' の 形も 読めるよ)"""
    script = '. "$1" || exit 1; for v in ' + " ".join(PLAN_VARS) + '; do printf "%s\\0%s\\0" "$v" "${!v}"; done'
    r = subprocess.run(["bash", "-c", script, "_", path], capture_output=True)
    if r.returncode != 0:
        return None
    parts = r.stdout.split(b"\0")
    return {parts[i].decode(): parts[i + 1].decode(errors="replace") for i in range(0, len(parts) - 1, 2)}


def run_plan_mode():
    if not os.path.isfile(ARGS["plan_in"]) or not os.path.isfile(st.preset_iso):
        return 1
    v = read_plan(ARGS["plan_in"])
    if v is None:
        return 1
    st.unattended = True                 # 寝て いる 間 なので、お知らせの 窓は 出さないよ (作業ダイアログ だけ)

    def num(k):
        return int(v.get(k) or 0) if (v.get(k) or "0").isdigit() else 0
    st.method, st.scheme, st.linux_fs = v.get("METHOD", ""), v.get("SCHEME", ""), v.get("LINUX_FS") or "fat"
    st.dd_persist, st.dd_only = num("DD_PERSIST") == 1, num("DD_ONLY") == 1
    st.persist_mb, st.persist_gb = num("PERSIST_MB"), num("PERSIST_GB")
    st.data_fs, st.ext4_data_fs = v.get("DATA_FS") or "none", v.get("EXT4_DATA_FS") or "ntfs"
    st.win11_bypass, st.cute_original = num("WIN11_BYPASS") == 1, num("CUTE_ORIGINAL") == 1
    st.win_rooms = []
    for line in (v.get("WIN_ROOMS_STR") or "").splitlines():
        p = line.split("|")
        if len(p) >= 4 and p[2].isdigit():
            st.win_rooms.append((p[0], p[1], int(p[2]), p[3]))
    st.win_rooms_mb = sum(r[2] for r in st.win_rooms)
    st.cute_extras = [x for x in (v.get("CUTE_EXTRAS_STR") or "").splitlines() if x]
    want_serial, want_bytes, want_model = v.get("USB_SERIAL", ""), num("USB_BYTES"), v.get("USB_MODEL", "")
    work_dir()
    st.iso_path = os.path.realpath(st.preset_iso)
    L.start()
    L.section("🌙 計画の 通りに 書くよ (Cute-handmade-Linux から・質問 なし)")
    found = ""
    names = out_of(["lsblk", "-dpno", "NAME"]).split()
    for d in names + [t for t in TEST_DEVS if t not in names]:
        if (d not in TEST_DEVS and dev_field(d, "TYPE") != "disk") or dev_bytes(d) != want_bytes:
            continue
        if want_serial:
            if dev_field(d, "SERIAL").replace(" ", "") != want_serial:
                continue
        elif dev_field(d, "MODEL") != want_model:
            continue
        found = d
        break
    if not found:
        L.error(f"計画の USB が 見つからないよ ({want_model} / SERIAL={want_serial or 'なし'} / {gb_text(want_bytes)})。書かないで 止めるね")
        L.finish("中止 (USB が 見つからない)")
        return 3
    if found in system_disks():
        L.error(f"見つけた USB ({found}) は、今 動いて いる システムが 使って いるよ。書かないで 止めるね")
        L.finish("中止 (システムの USB)")
        return 3
    st.usb_dev, st.usb_bytes = found, dev_bytes(found)
    analyze_iso(st.iso_path)
    L.kv("見つけた USB", f"{found} ({want_model} / {gb_text(st.usb_bytes)})")
    if st.method == "linux_copy" and st.iso_maxfile > 4294967295 and st.linux_fs != "ntfs":
        st.linux_fs = "ntfs"
        L.kv("自動で変えたよ", f"4GB を こえる ファイル ({st.iso_maxname}) が あるので NTFS の 書き方に")
    if st.persist_mb > 0:
        room = (st.usb_bytes - st.iso_bytes) // 1048576 - 1024
        if room < st.persist_mb:
            room = max(0, room)
            L.kv("自動で変えたよ", f"保存領域 {st.persist_mb}MB → {room}MB (ISO が 目安より 大きかった ため)")
            st.persist_mb, st.persist_gb = room, room // 1024
    if st.usb_bytes <= st.iso_bytes:
        L.error(f"USB が ISO より 小さいよ ({gb_text(st.usb_bytes)} < {gb_text(st.iso_bytes)})")
        L.finish("中止 (USB が 小さい)")
        return 1
    return 0 if do_write() else 1

# ==============================================================================
# 📖 取扱説明書 (管理室の manual/ に、無い 時 か 古い 時 だけ 作るよ)
# ==============================================================================
MANUAL = """================================================================================
  💿 cute-USB-write @VER@  取扱説明書   〜 起動 USB つくり屋さん 〜
  ODAME × AI-Claude君 共同制作 (odameとClaudeの共同作品)
================================================================================

  ISO / img ファイルから、パソコンを 起動 できる USB メモリを 作る Linux の アプリだよ。
  install は いらない ポータブル式。好きな 場所に 置いて、ダブルクリック するだけ。
  @VER@ から ぜんぶ Python ＋ GTK の 窓に なったよ (ターミナルは 出ないよ)。


--------------------------------------------------------------------------------
 0. 画面の しくみ
--------------------------------------------------------------------------------

  🎀 選ぶ 窓
       行を 選んで [決定 🌸] か Enter (ダブルクリックでも 決定)。⭐ が おすすめで、
       最初から 選ばれて いるよ
       [↩️ 一つ前へ] で 1 つ 前に 戻る / [🏠 最初の画面へ] で 最初の 画面へ
       [☕ おわる] と 窓の × は、すぐに お片付け して 終わるよ
  📊 作業ダイアログ (書き込み中)
       いま 何を して いるか だけを 大きく 出すよ
       ゲージは 0% → 100% まで 伸びるよ (戻らないよ)
       その 下に 今の 作業の %・残り時間・速さ (最初の 数秒は「計算中…」)
       ⛔ 止める (と 窓の ×) で すぐ 止まるよ (USB は 作り直しに なるよ)
  💻 窓の 大きさ
       ノートパソコン (1366 × 768) を 基準に 決めて あるよ。
       どの 窓も 画面の 使える 広さに 自動で 収まるよ
       手で 大きさを 変えると 覚えるよ (次から その 大きさ)
       最初の 画面の「🔍 ウィンドウの 大きさ」で 0.9 / 1.0 / 1.25 倍も 選べるよ


--------------------------------------------------------------------------------
 1. 使い方
--------------------------------------------------------------------------------

  📜 cute-USB-write.py を ダブルクリック (実行 できる ように して おいてね)
     端末からなら   python3 cute-USB-write.py
     設定・説明書・作業場所は 管理室 ~/.Cute-Management-Office/cute-USB-write にできるよ
     ログ (管理室の logs) は、エラーが あった 時 だけ できるよ
     足りない 道具は、はじめての 時に 自動で 入れるよ (パスワードを 聞かれる ことが あるよ)
     📌 最初の 画面の「📌 メニューに 登録」で、スタートメニューや デスクトップにも 出せるよ
        ⚠️ フォルダーごと 消す 時は、先に「🧹 登録を 外す」を してね

  1) 最初の 画面で  💿 ISO / img から USB を 作る
  2) ISO を 選ぶ (この フォルダーの いちばん 新しい ISO / ファイルを 選ぶ 窓)
  3) 判別 結果 (🐧 Linux / 🪟 Windows / 🛡️ Acronis など)
       UEFI起動・BIOS起動・DD書込み が できるか・4GB 超えの ファイル も 見せるよ
  4) USB を 選ぶ
       🔒 は 選べないよ (システムが 使って いる ディスク / ISO が 入って いる ディスク)
       USB を 挿したら [🔄 一覧を 更新]
       ※ 選んだ 時点で、自動マウントは すぐに 外すよ (中身が 消えるのは パスワードの あと だけ)
  5) 作り方を 選ぶ (下の「2. 作り方の 種類」)
       必要な 時 だけ、保存領域の 大きさ / データ置き場の 形 も 聞くよ
  6) 最終確認
       できあがる USB の 中身と 起動の しかたを 見て [🔐 パスワードを 入れに 進む]
       ログインの パスワードを 入れると、書き込み スタート (3 回 ちがったら キャンセル)
       ※ 鍵束に パスワードが 入って いても、ここ だけは 必ず 手で 入れてね (うっかり 防止)
       ※ sudo に パスワードが いらない パソコンでは、Y の 入力で 確認するよ
  7) 書き込み (作業ダイアログ)
       ① アンマウント → ② 初期化 → ③ パーティション作成 ＆ フォーマット
       → ④ 書き込み → ⑤ 確認 → 仕上げ (USB に 送りきる)
  8) 結果の 窓 (🎉 / 💧)。その あと 起動テストも できるよ
  9) 最初の 画面に 戻るよ。続けて 何本でも 作れるよ


--------------------------------------------------------------------------------
 2. 作り方の 種類
--------------------------------------------------------------------------------

  🪟 Windows
    🪟 NTFS方式・GPT (UEFI)          [NTFS] + [UEFI:NTFS 1MB]   ⭐ Windows 11 の おすすめ
    🪟 NTFS方式・MBR (BIOS + UEFI)   [NTFS] + [UEFI:NTFS 1MB]   古い パソコンでも
    🎀 FAT32方式・GPT (UEFI)         [FAT32]  install.wim は 自動で 分割
    🎀 FAT32方式・MBR (BIOS + UEFI)  [FAT32]  install.wim は 自動で 分割
    ・NTFS は 4GB より 大きい ファイルも そのまま 入るよ。パソコンの UEFI は NTFS を
      直接 読めないので、「UEFI:NTFS」という 小さな 係の パーティションを 付けるよ
      (署名つきの ものを 取ってくるよ。取れない 時は GRUB で 代わりを 作るよ)
    ・MBR でも UEFI:NTFS を 付けるから、BIOS と UEFI の 両方で 起動 できるよ

  🐧 Linux (Linux Mint / Ubuntu / Debian など)
    🌸 ふんわり標準方式・MBR (BIOS + UEFI) / GPT (UEFI)
       ふつうの ISO          : [FAT32] (+ [保存領域])
       4GB 超えの ファイル入り : [NTFS] (+ [保存領域]) + [UEFI:NTFS]
       ・BIOS は Syslinux (ISO の isolinux の 起動メニュー)、UEFI は ISO の 中の GRUB で 起動するよ
    💽 DD だけ (ISO を そのまま) / 💽 DD (＋データ)
       ・ISO を そのまま 書いて、残りに データ置き場を 足すよ
    🧸 ISO まるごと置き方式・MBR (BIOS + UEFI) / GPT (UEFI)
       ① FAT32 起動の 部屋 ② ext4 ISO 置き場 (ISO を ファイル 1 個の まま) ③ データ ④ 保存領域
       ・新しい Ubuntu (3枚重ねの ISO) に おすすめ
    💾 保存領域 … ライブ起動で 変えた こと (設定・ファイル) を 残す 場所だよ
        大きさは 作らない / 2・4・8GB … / 残り 全部 / 自分で 決める (スライダー)
        Ubuntu / Mint 系 : ラベル casper-rw (DD の 時は writable)・persistent を 自動で 足すよ
        Debian 系        : ラベル persistence・persistence.conf も 自動で 作るよ

  🌸 Cute オリジナル (Cute-handmade-Linux から 来た 時の おすすめ)
    🐧 Cute ＋ 🪟 Windows 10 / 11 (それぞれ 自分の 部屋に) ＋ 🛡️ Acronis など ＋ 💻 This PC

  🛡️ Acronis など (その他の ISO)
    💽 DD (＋データ) ⭐ / 💽 DD だけ / 📂 普通の書き方 (FAT32 ＋ データ・挑戦用)
    📂 ESPコピー … そのまま 書いても 起動しない 形の ISO の 時 だけ、自動で これに なるよ

  📦 データ置き場の 形
    🌈 exFAT ⭐ / 🎀 FAT32 / 🪟 NTFS / 🐧 ext4 / ⬜ 作らない
    🛡️ exFAT の 時は、データの 部屋に「守り神」フォルダー (usb-guard-install.py) が 入るよ
       守り神 = 取り出さずに 抜いた exFAT を、次に 差した 時に 自動で 直す 常駐ソフト
       使いたい Linux の PC で  python3 usb-guard-install.py  (sudo は 付けない)

  💾 img (ディスクイメージ)
    表の 形 (MBR / GPT) で 作り方が 決まるよ: DD だけ / DD ＋ データ (DATE) / DD ＋ 保存場所
    表の ない img (CUTE_RESCUE.img など) は、USB に 表を 作って ① の 部屋に 入れるよ


--------------------------------------------------------------------------------
 3. 🖥️ QEMU で 完成チェック
--------------------------------------------------------------------------------

  🖥️ できあがった USB を 起動テスト … USB を 選ぶ → QEMU・UEFI / BIOS
  👀 ISO を 下見                    … 書き込む 前に、ISO が 起動するか 見られるよ
  ・本物の USB を「読む だけ」で つなぐから、USB の 中身は 変わらないよ
  ・QEMU は 窓 (はじめは 1280 × 800) で 開くよ。おわったら 窓の ✕ で 閉じてね
    「📐 窓の 大きさ」で 1024x768 / 1280x800 / 1600x900 / 1920x1080 / 全画面 から えらべるよ
    ノートパソコンでは 1024x768 か 1280x800 が 見やすいよ
  ・全画面の 時は ESC か BackSpace で すぐに 元の 画面に 戻るよ
  ・マウスが 窓から 戻らない 時は  Ctrl + Alt + G


--------------------------------------------------------------------------------
 4. ログ と お掃除
--------------------------------------------------------------------------------

  ・ログは エラー・失敗・中断の 時 だけ、管理室の logs/ に
      cute_usb_write_<ISO の 名前>_<sdX>_<日時>.log
    という 名前で 作るよ (新しい 10 個を 残すよ)
  ・ログには「ISO を 調べた 結果」「USB の 様子 (前と 後)」「作り方」
    「ステップごとの コマンドと 結果」「❌ エラーの まとめ」が 書いて あるよ
  ・作業に 使った フォルダー (管理室の work_番号) は、成功・失敗・止める・×・Ctrl+C
    どれでも、マウントを 外して ピカピカに お掃除するよ
  ・強制終了 (電源が 切れた など) の 時は、次に 起動した 時に 自動で 片付けるよ


--------------------------------------------------------------------------------
 5. 🎛️ 設定.conf (管理室・手で 書きかえても OK)
--------------------------------------------------------------------------------

  SNAP_BLOCK=ask      … ask = 最初に 聞く / yes = Snap を 消して ブロック / no = 何も しない
  UI_SCALE=1.0        … 窓と 文字の 大きさ 0.9 / 1.0 / 1.25
  UI_THEME=blue       … 色 blue / lavender / mint / sakura / cream / peach / soda / wakaba / milktea / gray
  REGISTER=none       … 📌 メニュー登録 none / menu / desktop / both
  QEMU_SIZE=1280x800  … 起動テストの 窓
  SHOW_GOODBYE=off    … 終わる 時の「またね」の 窓 on / off
  MENU_W / MENU_H / DIALOG_W / DIALOG_H … 窓の 大きさ (手で 変えると 自動で 覚えるよ)


--------------------------------------------------------------------------------
 6. うまく いかない 時
--------------------------------------------------------------------------------

  ・「4GB を 超える ファイルが ある」… FAT32 には 入らないよ。Windows なら NTFS方式、
    Linux なら ふんわり標準方式 (自動で NTFS)・DD・ISO まるごと置き方式 を 選んでね
  ・UEFI で 起動しない (Windows の NTFS方式) … Secure Boot を 確認してね。
    それでも だめなら FAT32方式を 試してね
  ・BIOS で 起動しない … パソコンの 設定で「Legacy / CSM」を 有効に してね
  ・困った 時は、logs/ の ログを 見せてね。どこで 止まったか すぐ 分かるよ

================================================================================
  ＼(^o^)／  ODAME × AI-Claude君 共同制作
================================================================================
"""


def write_manual():
    os.makedirs(MANUAL_DIR, exist_ok=True)
    f = os.path.join(MANUAL_DIR, "cute-USB-write_取扱説明書.txt")
    if os.path.isfile(f):
        try:
            if f"cute-USB-write {TOOL_VER} " in open(f, encoding="utf-8", errors="replace").read(400):
                return f
            os.replace(f, f + ".bak")
        except OSError:
            pass
    try:
        with open(f, "w", encoding="utf-8") as w:
            w.write(MANUAL.replace("@VER@", TOOL_VER))
    except OSError:
        pass
    return f


# ==============================================================================
# 🤖 思いがけない エラーの 時 (CLAUDE_API_KEY が ある 時 だけ、原因と 直し方の 説明を もらって 見せるよ)
#   ディスクに 書き込む 道具なので、自分で 書きかえて 動かし直す ことは しないよ
# ==============================================================================
def claude_explain(tb_text):
    key = os.environ.get("CLAUDE_API_KEY", "")
    if not key:
        return ""
    import json
    import urllib.request
    m = re.findall(r'line (\d+)', tb_text)
    code = ""
    if m:
        try:
            lines = open(SELF, encoding="utf-8").read().splitlines()
            n = int(m[-1])
            code = "\n".join(lines[max(0, n - 60):n + 60])
        except OSError:
            pass
    prompt = ("以下の Python プログラム (USB 書き込みツール) で エラーが 起きました。原因と 直し方を、"
              "初心者にも わかる ように 日本語で やさしく 説明して ください。\n\n【エラー】\n" + tb_text + "\n\n【エラー付近】\n" + code)
    body = json.dumps({"model": os.environ.get("CLAUDE_MODEL", "claude-sonnet-5"), "max_tokens": 4000,
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=body, headers={
        "Content-Type": "application/json", "x-api-key": key, "anthropic-version": "2023-06-01"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            d = json.loads(r.read().decode())
        return d.get("content", [{}])[0].get("text", "")
    except Exception as e:                  # noqa: BLE001
        return f"(Claude に つながらなかったよ: {e})"


# ==============================================================================
# 🧹 ピカピカ大掃除 (成功・失敗・止める・×・Ctrl+C どれでも 通るよ)
# ==============================================================================
EXIT_CODE = [0]


def goodbye(show=True):
    if st.cleaned:
        return
    st.cleaned = True
    stop_children()
    if st.writing:
        L.error("⛔ 止める / Ctrl+C で、書き込みの 途中で 止まりました")
        L.finish("中断 (⛔ 止める / Ctrl+C)")
    elif L.pending:
        L.finish("終了 (途中で 閉じた)")
    try:
        if HAVE_GTK:
            ui(WW.close)
    except Exception:                       # noqa: BLE001
        pass
    qemu_revoke()
    clean_workspace()
    if st.current_dev:
        unmount_dev(st.current_dev)
    subprocess.run(["sync"])
    st.pw = ""
    if show and HAVE_GTK and CFG["SHOW_GOODBYE"] == "on" and not (ARGS["plan_in"] or ARGS["plan_out"]):
        try:
            ui(ui_question, mk(P_LAV, "( ∩'ω'∩) ✨ ODAME & AI-Claude君 ✨ (∩'ω'∩)", "large") + "\n\n" +
               mk(P_PINK, "～ 作業場所を ピカピカに して 終了 したお！ ～") + "\n" +
               mk(P_MINT, "★* Have a Wonderful Linux Day! *★ (ฅ^･ω･^ฅ) ニュッ♪"), ["またね 🌸"], 460)
        except Exception:                   # noqa: BLE001
            pass


# ==============================================================================
# 🎬 はじまり と 最初の 画面
# ==============================================================================
def title_screen():
    goodbye_item = (("goodbye", "☑ 終わる 時に「またね」画面を 出す", "今は 出す 設定 (選んで 決定で 外すと 出なく なるよ)")
                    if CFG["SHOW_GOODBYE"] == "on" else
                    ("goodbye", "☐ 終わる 時に「またね」画面を 出す", "チェック なし (選んで 決定で ☑ に すると 出すよ)"))
    return ask_menu("なにをする？",
                    mk(P_PINK, f"💿 cute-USB-write {TOOL_VER}", "x-large") + "\n" +
                    mk(P_LAV, "💖 ODAME × AI-Claude君 共同制作 (odameとClaudeの共同作品)") + "\n" +
                    mk(P_GRAY, "ISO・img から、パソコンを 起動 できる USB を 作るよ"), "make", [
                        ("make", "💿 ISO / img から USB を 作る", "ISO・img を 選ぶ → 判別 → USB → 作り方 → 書き込み"),
                        ("usbtest", "🖥️ できあがった USB を 起動テスト", "QEMU・読む だけ・安全"),
                        ("isotest", "👀 ISO を 下見", "QEMU・書き込む 前の チェック"),
                        ("manual", "📖 説明書を 読む", "使い方・作り方の 種類・困った 時"),
                        ("logs", "📝 ログフォルダーを 開く", "管理室の logs (エラーの 時 だけ できるよ)"),
                        ("fontsize", "🔍 ウィンドウの 大きさ", "今は " + scale_name()),
                        ("theme", "🎨 ウィンドウの 色", "今は " + theme_name()),
                        ("register", "📌 メニューに 登録", register_name()),
                        ("panel", "📌 下の パネルに 置く", panel_name()),
                        goodbye_item], back="☕ おわる", home=False)


def make_flow():
    """💿 ISO から USB を 作る 流れ (一つ前へ / 最初の画面へ で 行ったり 来たり できるよ)"""
    work_dir()
    step_name = "iso"
    while step_name != "home":
        if step_name == "iso":
            st.menu_action = "home"
            if pick_iso():
                L.start()
                work_open("調べ中", "🔎 ISO を 調べて いるよ (中身の 一覧・起動の しくみ)", can_stop=False, real_bar=False)
                try:
                    analyze_iso(st.iso_path)
                finally:
                    work_close()
                log_iso_info()
                step_name = "info"
            elif st.pick_canceled:
                raise QuitApp()
            else:
                step_name = "home"
        elif step_name == "info":
            if iso_info_dialog():
                step_name = "usb"
            else:
                if L.file:
                    L.finish("ISO 判別画面から 移動")
                if st.iso_from_preset and st.menu_action != "home":
                    raise QuitApp()
                step_name = "home" if st.menu_action == "home" else "iso"
        elif step_name == "usb":
            st.menu_action = "back"
            if pick_usb_loop():
                step_name = "plan"
            else:
                step_name = "home" if st.menu_action == "home" else "info"
        elif step_name == "plan":
            st.menu_action = "back"
            if choose_plan():
                step_name = "confirm"
            else:
                if st.plan_err:
                    L.finish("中止 (この USB / ISO の 組み合わせでは 作れない)")
                step_name = "home" if st.menu_action == "home" else "usb"
        elif step_name == "confirm":
            if final_confirm():
                step_name = "write"
            else:
                if L.file:
                    L.finish("キャンセル (最終確認)")
                step_name = "home" if st.menu_action == "home" else "plan"
        elif step_name == "write":
            try:
                if do_write():
                    after_menu()
            finally:
                st.pw = ""
                st.current_dev = ""
            step_name = "home"


def open_path(p):
    return subprocess.run(["xdg-open", p], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def main_loop():
    while True:
        if ARGS["auto_make"]:
            ARGS["auto_make"] = False
            top = "make"
        else:
            top = title_screen()
            if top is None:
                continue
        if top == "goodbye":
            CFG["SHOW_GOODBYE"] = "off" if CFG["SHOW_GOODBYE"] == "on" else "on"
            save_settings()
        elif top == "register":
            register_menu_screen()
        elif top == "panel":
            panel_screen()
        elif top == "theme":
            r = ask_menu("ウィンドウの色", mk(P_BLUE, "🎨 好きな パステルカラーを えらんでね", "large") + "\n" +
                         mk(P_GRAY, "すぐに 色が 変わるよ。OS 全体の 設定は 変えないよ"), CFG["UI_THEME"],
                         [(k, v[0], v[1]) for k, v in THEMES.items()])
            if r:
                CFG["UI_THEME"] = r
                save_settings()
                ui(apply_css)
        elif top == "fontsize":
            r = ask_menu("ウィンドウの大きさ", mk(P_PINK, "🔍 ウィンドウの 大きさを えらんでね", "large") + "\n" +
                         mk(P_GRAY, "文字と 窓の 大きさが、いっしょに 変わるよ。どれでも 画面に 収まる ように 自動で 合わせるよ"),
                         CFG["UI_SCALE"], [("0.9", "🔹 小さめ", "0.9 倍 (画面が 小さい 時に)"),
                                           ("1.0", "🔸 ふつう", "1.0 倍  ⭐ ノートパソコンの おすすめ"),
                                           ("1.25", "🔶 大きめ", "1.25 倍 (大きい 画面で 字を 大きく)")])
            if r:
                CFG["UI_SCALE"] = r
                save_settings()
                ui(apply_css)
        elif top == "usbtest":
            menu_qemu_usb()
        elif top == "isotest":
            menu_qemu_iso()
        elif top == "manual":
            f = write_manual()
            if not (os.path.isfile(f) and open_path(f)):
                ui(ui_text, "📖 cute-USB-write 取扱説明書", MANUAL.replace("@VER@", TOOL_VER))
        elif top == "logs":
            if os.path.isdir(LOG_DIR):
                open_path(LOG_DIR)
            else:
                gui_msg("info", mk(P_PINK, "📝 ログは まだ 無いよ", "large") + "\nログは「エラーが あった 時 だけ」作るよ。\nエラーが 無かったので、ログフォルダーも まだ 無いよ 🌸")
        elif top == "make":
            make_flow()


def flow_main():
    """作業スレッドの 入り口"""
    code = 0
    try:
        work_dir()
        if not get_sudo():
            gui_msg("error", mk(P_RED, "❌ 管理者の 許可が もらえなかったので、ここで 終わるね"))
            code = 1
            return
        threading.Thread(target=sudo_keeper, daemon=True).start()
        if ARGS["plan_in"]:
            code = run_plan_mode()
            return
        check_update()
        block_snap()
        write_manual()
        if CFG["REGISTER"] != "none" and not ARGS["plan_out"]:
            apply_register()
        if not check_tools():
            code = 1
            return
        clean_workspace()
        work_dir()
        if ARGS["plan_out"]:
            code = plan_mode()
            return
        main_loop()
    except QuitApp:
        pass
    except Stopped:
        code = 1
        try:
            goodbye(show=False)
            gui_msg("warning", mk(P_GOLD, "⛔ 書き込みの 途中で 止めたよ", "large") + "\nUSB は 作り直しが 必要だよ\n" + mk(P_GRAY, "📝 ログ: " + L.shown()))
        except Exception:                   # noqa: BLE001
            pass
    except Exception:                       # noqa: BLE001 (思いがけない エラー)
        import traceback
        tb = traceback.format_exc()
        code = 1
        L.raw("", "  ❌ 思いがけない エラー:", *["    " + x for x in tb.splitlines()])
        L.errors.append("思いがけない エラー (くわしくは ログの 最後)")
        try:
            goodbye(show=False)
            gui_msg("error", mk(P_RED, "💧 思いがけない エラーで 止まったよ…", "large") + "\n" + esc(tb.strip().splitlines()[-1]) +
                    "\n" + mk(P_GRAY, "📝 ログ: " + L.shown()) + "\n" + mk(P_GRAY, "困った 時は、この ログを 見せてね"), 640)
            ex = claude_explain(tb)
            if ex:
                ui(ui_text, "🤖 Claude の 説明 (プログラムは 書きかえないよ)", ex)
        except Exception:                   # noqa: BLE001
            pass
    finally:
        try:
            goodbye()
        finally:
            EXIT_CODE[0] = code
            GLib.idle_add(Gtk.main_quit)


def on_signal(*_):
    """Ctrl+C・ログアウト など … 動いている 道具を 止めて、お片付け してから 終わる"""
    st.stop_req = True
    try:
        goodbye(show=False)
    finally:
        os._exit(130)
    return False


def gtk_python():
    """GTK (gi) を 読める python を さがす (python3 が 別の 版に 切りかえられて いる パソコンも あるため)"""
    cands = ["/usr/bin/python3"] + sorted(glob.glob("/usr/bin/python3.[0-9]*"), reverse=True)
    for py in cands:
        if py.endswith("-config") or not os.access(py, os.X_OK) or os.path.realpath(py) == os.path.realpath(sys.executable):
            continue
        if subprocess.run([py, "-c", "import gi; gi.require_version('Gtk', '3.0'); from gi.repository import Gtk"],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
            return py
    return ""


def bootstrap_gtk():
    """GTK (python3-gi) が 使えない 時: ① 使える python で 起動し直す ② 無ければ 自動で 入れて 起動し直す"""
    if os.environ.get("CUTE_USBW_REEXEC") == "1":
        print("💦 画面の 部品 (python3-gi) を 使えなかったよ。sudo apt install python3-gi gir1.2-gtk-3.0 を 試してね", file=sys.stderr)
        sys.exit(1)
    os.environ["CUTE_USBW_REEXEC"] = "1"
    py = gtk_python()
    if not py:
        print("🔧 画面の 部品 (python3-gi) が 無いので 自動で 入れるよ", file=sys.stderr)
        cmd = ["sh", "-c", "export DEBIAN_FRONTEND=noninteractive; apt-get install -y python3-gi gir1.2-gtk-3.0 || "
                           "{ apt-get update && apt-get install -y python3-gi gir1.2-gtk-3.0; }"]
        if os.geteuid() == 0:
            subprocess.run(cmd)
        elif shutil.which("pkexec") and (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
            subprocess.run(["pkexec"] + cmd)
        else:
            subprocess.run(["sudo"] + cmd)
        py = gtk_python() or "/usr/bin/python3"
    os.execv(py, [py, SELF] + sys.argv[1:])


def parse_args(argv):
    i = 0
    while i < len(argv):
        a = argv[i]
        nxt = argv[i + 1] if i + 1 < len(argv) else ""
        if a == "--iso":
            st.preset_iso, ARGS["auto_make"] = nxt, True
            i += 2
        elif a == "--plan-out":
            ARGS["plan_out"] = nxt
            i += 2
        elif a == "--plan-iso":
            ARGS["plan_iso"] = nxt
            i += 2
        elif a == "--plan-size":
            ARGS["plan_size"] = int(nxt) if nxt.isdigit() else 0
            i += 2
        elif a == "--plan-in":
            ARGS["plan_in"] = nxt
            i += 2
        elif a == "--win-iso":
            st.win_isos.append(nxt)
            i += 2
        elif a == "--win11-bypass":
            st.win11_bypass = True
            i += 1
        elif a == "--from-cute":
            st.from_cute = True
            i += 1
        elif a == "--cute-extra":
            st.cute_extras.append(nxt)
            i += 2
        else:
            i += 1


WRITERS.update({"win_ntfs": write_win_ntfs, "win_fat32": write_win_fat32, "linux_copy": write_linux,
                "linux_ext4": write_linux_ext4, "linux_isofile": write_linux_isofile, "esp_copy": write_esp,
                "fat_data": write_fat_data, "dd": write_dd, "img_wrap": write_img_wrap})


def main():
    if not HAVE_GTK:
        bootstrap_gtk()
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        print("❌ 画面 (デスクトップ) の 中で 動かしてね", file=sys.stderr)
        sys.exit(1)
    load_settings()
    os.makedirs(OFFICE, exist_ok=True)
    parse_args(sys.argv[1:])
    GLib.set_prgname("cute-USB-write")
    Gtk.init([])
    apply_css()
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        GLib.unix_signal_add(GLib.PRIORITY_HIGH, sig, on_signal)
    threading.Thread(target=flow_main, daemon=True).start()
    Gtk.main()
    sys.exit(EXIT_CODE[0])


# ==============================================================================
# 🛡️ 守り神 (USBガード) の インストーラー 本体 (usb-guard-install.py ver.0.3.0 と 同じ もの・Python)
#   exFAT の データの 部屋を 作る 時に「守り神」フォルダーへ 入れるよ
#   アプリの フォルダーに usb-guard-install.py が あれば、そっち (新しい 版) を 使うよ
# ==============================================================================
USB_GUARD_PY = r"""#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ==============================================================================
# 🛡️ USBガード インストーラー ver.0.3.0 (Python 版)   (Linux Mint / Ubuntu 系)
#   💖 ODAME × AI-Claude君 共同制作 (odameとClaudeの共同作品)
#
#   USB を Windows 風に 扱う 常駐ソフト:
#     ・新しい USB を パスワードなしで 自動マウント
#     ・ext4 の USB も 書き込める ように する (一番 上の フォルダーの 持ち主だけを その人に)
#     ・USB の 認識の 遅さや エラーを 見張り、エラーが 出たら 管理室の ログに 記録を 作る
#     ・守り神: exFAT を「取り出し」を せずに 抜いて しまっても、次に 差した ときに
#               自動で チェックして 直す。使って いる 間は 5 秒ごとに 書き込みを 終わらせる
#
#   ver.0.3.0 (2026-12-28・ご本人「中身も Python に」)
#     ・🐍 インストーラーも 中身 (見張り役・書き込み係・守り神・usb-guard コマンド) も ぜんぶ Python に
#     ・🎀 質問は GTK の 窓 (zenity は 使わない)・画面が 無い 時は 端末で 聞くよ
#     ・cute-USB-write が 開いて いる 間も お休み するよ
#   ver.0.2.x までの bash 版と 同じ 場所・同じ 名前で 入るので、上書き インストール できるよ
#
#   インストール:     python3 usb-guard-install.py              (sudo は 付けない)
#   アンインストール: python3 usb-guard-install.py --uninstall  (ログは 残します)
#   説明書を 取り出す: python3 usb-guard-install.py --readme
#   ・パスワードは、インストールの ときに 1 回、アンインストールの ときに 1 回 だけ 聞きます
#   ・対象: ログインに パスワードを 使い、自分で PC を 管理 できる 人。自動ログインの PC には 入れられません
# ==============================================================================
import glob
import json
import os
import pwd
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

USB_GUARD_VERSION = "0.3.0"
SELF = os.path.realpath(__file__)
USER = pwd.getpwuid(os.getuid()).pw_name
HOME = os.path.expanduser("~")
SELF_CMD = os.environ.get("CUTE_FM_CMD") or f"python3 {SELF}"
README_DIR = os.environ.get("CUTE_FM_DIR") or os.path.dirname(SELF)
README_NAME = "USBガード_説明書.md" if os.environ.get("CUTE_FM_DIR") else "README.md"
OFFICE = os.path.join(HOME, ".Cute-Management-Office", "usb-guard")
if (README_DIR + "/").startswith(os.path.join(HOME, ".local/share/nemo/scripts") + "/"):
    README_DIR = OFFICE

LIB_DIR = "/usr/local/lib/usb-guard"
BIN = "/usr/local/bin/usb-guard"
PKLA = f"/etc/polkit-1/localauthority/50-local.d/50-usb-guard-{USER}.pkla"
PKRULES = f"/etc/polkit-1/rules.d/50-usb-guard-{USER}.rules"
AUTOSTART = os.path.join(HOME, ".config/autostart/usb-guard-watch.desktop")
NEMO_SCRIPTS = os.path.join(HOME, ".local/share/nemo/scripts")
APPS = os.path.join(HOME, ".local/share/applications")
LOG_DIR = os.path.join(OFFICE, "logs")
POLKIT_MARK = os.path.join(OFFICE, "polkit-set")
RULE_BACKUP_ROOT = "/var/lib/usb-guard/backup"

# ======================================================================
# 説明書 (README.md と 同じ 中身)
# ======================================================================
README_TEXT = r'''# USBガード ver.0.3.0 (Python 版)

> **プロトタイプ版です。** 正式版では、使ってよい条件 (ライセンス) などを決めて書き直す予定です。
> ODAME × AI-Claude君 共同制作

Linux Mint / Ubuntu で、USB を Windows のように気軽に使えるようにする常駐ソフトです。
ふだんは裏で静かに動き、ログも作りません。通知やデスクトップのショートカットも作りません。
エラーのときだけ、管理室の `~/.Cute-Management-Office/usb-guard/logs` フォルダーにエラーの記録を作ります。

## できること

| 働き | 内容 |
|---|---|
| 自動マウント | USB を差すと、パスワードなしで自動で開けるようにします |
| 書き込めるようにする | ext4 の USB でも書き込めるように、一番上のフォルダーの持ち主を使う人にします (中身は変えません) |
| 見張り役 | USB の認識が遅いときや、エラーが出たときに、ログフォルダーにエラーの記録を作ります |
| 守り神 (exFAT) | 「取り出し」をせずに抜いてしまった exFAT を、次に差したときに自動でチェックして直します。使っている間は 5 秒ごとに書き込みを終わらせます |

USB だけでなく、SD カードや内蔵ディスクの exFAT も守ります。

## 対象の人

- **ログインにパスワードを使い、自分で PC を管理できる人向けです。**
- **自動ログインの PC には入れられません。** 電源を入れた人が誰でもディスクを開けてしまうためです。インストーラーが自動ログインを見つけると、何も変更せずに止まります。
- 大事なデータのバックアップは、ご自分でも取ってください。守り神はどんな傷でも直せるわけではありません。

## 動く環境

- Linux Mint 21 / 22、Ubuntu 22.04 / 24.04 など (Debian 系、systemd)
- `python3` と `pkexec` (Mint と Ubuntu には最初から入っています)。画面の質問には `python3-gi` を使います
- 守り神で傷を直すには `exfatprogs` が必要です (インストールのときに、入れるか聞きます)

## インストール

1. `usb-guard-install.py` を好きな場所に置きます。この説明書も、インストーラーの中に入っています。
2. ダブルクリック (実行できるようにしておく)、または端末で `python3 usb-guard-install.py` (`sudo` は付けません)
3. いくつか質問されます (古い udev ルールを外すか・パスワードなしでマウントするか・exfatprogs を入れるか)
4. 最後に **パスワードを 1 回だけ** 聞かれます。結果の画面が出たら完了です。

## 使い方

| したいこと | やり方 (パスワードは要りません) |
|---|---|
| ON / OFF を切り替える | Nemo の右クリック →「スクリプト」→「USBガード ON-OFF 切り替え」、または `usb-guard toggle` |
| ログを見る | Nemo の右クリック →「スクリプト」→「USBガード ログを見る」、または `usb-guard log` |
| 今の状態を見る | 端末で `usb-guard status` |
| 守り神だけを止める / 戻す | 端末で `usb-guard mamorigami off` / `usb-guard mamorigami on` |
| この説明書を読む | Nemo の右クリック →「スクリプト」→「USBガード 説明書」、または `usb-guard help` |

## ISO の書き込みやディスク作業の間は、自動でお休みします

- **書き込みソフトが動いている**: cute-USB-write、USBイメージライター、balenaEtcher、Ventoy、「ディスク」アプリ、GParted、`dd of=/dev/…` など
- **マウントしていない USB ディスクに書き込みがある**: ソフトの名前に関係なく気づきます

書き込みが終わって 20 秒たつと、自動で元に戻ります。

## 守り神について

- 対象は **exFAT** だけです。「使用中」の印が残っているか、前回取り出しをせずに抜いた記録があると、いったん取り外して `fsck.exfat` で直し、マウントし直します。
- 直しきれなかったときは、ログフォルダーにエラーの記録を作ります。傷を直したときだけ `/var/log/usb-guard-fsck-日付.log` を残します。

## PC に加える変更

| 場所 | 内容 |
|---|---|
| `/usr/local/lib/usb-guard/` | 本体 (見張り役、書き込み係・守り神) |
| `/usr/local/bin/usb-guard` | ON/OFF などのコマンド |
| `/usr/local/share/doc/usb-guard/README.md` | この説明書 |
| `/etc/systemd/system/usb-guard-root.service` | 書き込み係・守り神を PC の起動時に始める |
| `/etc/usb-guard.conf` | 使う人の一覧 |
| `/etc/polkit-1/…/50-usb-guard-ユーザー名.*` | パスワードなしでマウントする設定 (選んだときだけ) |
| `/var/log/usb-guard.log` | 書き込み係・守り神のエラーの記録 |
| `/var/lib/usb-guard/` | 外した古いルールのバックアップ、取り出しをせずに抜いた記録 |
| `~/.config/autostart/usb-guard-watch.desktop` | ログイン時に見張り役を始める |
| `~/.local/share/nemo/scripts/USBガード …` | Nemo のスクリプト |
| `~/.Cute-Management-Office/usb-guard/logs/` | エラーのときだけ作られる、エラーの記録 |

## アンインストール

```
python3 usb-guard-install.py --uninstall
```

あなたの分を外します。ほかに使っている人がいなければ、本体も外します。エラーの記録とバックアップは残ります。

## 注意

このソフトは無保証です。ご自分の判断で使ってください。
'''

# ======================================================================
# 見張り役 (ユーザーの 権限で 常駐する)
# ======================================================================
WATCH_PY = r'''#!/usr/bin/env python3
# USBガード 見張り役 (ユーザーの 権限で 動く) ver.0.3.0  ODAME × AI-Claude君 共同制作
#   ・USB の 認識の 遅さと エラーを 見張る。エラーなら 記録を 作る (通知も ショートカットも 作らない)
#   ・新しい USB を パスワードなしで 自動マウント
#   ・~/.Cute-Management-Office/usb-guard/off が あれば OFF (何も しない)
import fcntl, os, queue, re, signal, subprocess, sys, threading, time
HOME = os.path.expanduser("~")
USER = os.environ.get("USER") or os.path.basename(HOME)
CONF_DIR = os.path.join(HOME, ".Cute-Management-Office", "usb-guard")
LOG_DIR = os.path.join(CONF_DIR, "logs")
RUN_DIR = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
os.makedirs(CONF_DIR, exist_ok=True)
try:
    os.setpgrp()                              # 自分専用の グループ (止まる 時、子も まとめて 止める)
except OSError:
    pass
LOCK = open(os.path.join(RUN_DIR, f"usb-guard-watch-{USER}.lock"), "w")
try:
    fcntl.flock(LOCK, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError:
    sys.exit(0)                               # もう 動いて いれば 何も しない
CHILDREN = []


def bye(*_):
    for p in CHILDREN:
        try:
            p.terminate()
        except OSError:
            pass
    os._exit(0)


signal.signal(signal.SIGTERM, bye)
signal.signal(signal.SIGINT, bye)
SLOW = float(os.environ.get("USB_GUARD_SLOW", "10"))     # これより 長く 準備に かかったら「遅い」(秒)
RECENT = os.path.join(RUN_DIR, f"usb-guard-recent-{USER}.txt")
ROOT_LOG = "/var/log/usb-guard.log"
ERR = re.compile(r"error -71|error -110|error -62|device descriptor read|device not accepting address|unable to enumerate|"
                 r"reset (low|full|high|super|SuperSpeed)[ -]?speed|over-current|disabled by hub|Maybe the USB cable is bad|"
                 r"not properly unmounted|uas_eh|I/O error|ntfs3?.*(dirty|corrupt)|FAT-fs.*error|xhci.*(halted|dying)", re.I)
WRITER = re.compile(r"mintstick|raw_write\.py|raw_format\.py|balena-?etcher|[Ee]tcher|popsicle|usb-creator|[Vv]entoy|woeusb|"
                    r"unetbootin|rpi-imager|impression|caligula|isoimagewriter|mkusb|gnome-disks|gparted|partitionmanager|"
                    r"[Dd]isk-format\.sh|disk_format\.sh|cute-USB-write|(^|/)dd .*of=/dev/")
BUSY_STAMP = os.path.join(RUN_DIR, f"usb-guard-busy-{USER}")


def is_on():
    return not os.path.exists(os.path.join(CONF_DIR, "off"))


def guard_off():
    return os.path.exists(os.path.join(CONF_DIR, "mamorigami-off"))


def writer_running():
    me = os.getpid()
    for d in os.listdir("/proc"):
        if not d.isdigit() or int(d) == me:
            continue
        try:
            cmd = open(f"/proc/{d}/cmdline", "rb").read().replace(b"\0", b" ").decode(errors="replace").strip()
        except OSError:
            continue
        if cmd and WRITER.search(cmd):
            return True
    return False


def stamp_now():
    try:
        with open(BUSY_STAMP, "w") as f:
            f.write(str(int(time.time())))
    except OSError:
        pass


def busy_now():
    # ISO の 書き込みや ディスク作業の 間 (と 終わってから 20 秒) は お休み
    if writer_running():
        stamp_now()
        return True
    try:
        return time.time() - int(open(BUSY_STAMP).read().strip() or 0) < 20
    except (OSError, ValueError):
        return False


def disk_in_use(n):
    try:
        if any(line.startswith(f"/dev/{n}") for line in open("/proc/mounts")):
            return True
    except OSError:
        pass
    import glob
    return bool(glob.glob(f"/sys/block/{n}/holders/*") or glob.glob(f"/sys/block/{n}/{n}*/holders/*"))


def raw_write_monitor():
    # マウントして いない USB ディスクへの 書き込みを 1 秒ごとに 見る (どんな 書き込み方でも 気づける)
    import glob
    prev = {}
    while True:
        for d in glob.glob("/sys/block/sd*"):
            if "/usb" not in os.path.realpath(d):
                continue
            n = os.path.basename(d)
            try:
                w = int(open(f"{d}/stat").read().split()[6])
            except (OSError, IndexError, ValueError):
                continue
            if n in prev and w > prev[n] and not disk_in_use(n):
                stamp_now()
            prev[n] = w
        time.sleep(1)


def hint_for(line):
    l = line.lower()
    if any(k in l for k in ("error -71", "error -110", "error -62", "descriptor", "not accepting address", "enumerate", "cable is bad")):
        return "ケーブル・差し込み口・ハブの 接触や 電力不足が 多いです。別の 差し込み口に 直接 差して みてください。"
    if "reset" in l:
        return "USB の 接続が やり直されて います。別の 差し込み口で 試して ください。"
    if "over-current" in l:
        return "電流が 流れすぎて います。電源付きの ハブを 使うか、機器を 減らして ください。"
    if "not properly unmounted" in l or "dirty" in l:
        return "前回、取り出しを せずに 抜いた ようです。抜く 前に ファイルマネージャーで「取り出し」を して ください。"
    if "i/o error" in l or "fat-fs" in l:
        return "読み書きの エラーです。取り出さずに 抜いた、または USB の 故障かも しれません。大事な データは 早めに コピーして ください。"
    return ""


LAST_ERR = {}


def report_error(title, detail):
    now = time.time()
    if now - LAST_ERR.get(title, 0) < 60:
        return                                # 同じ エラーは 1 分に 1 回まで
    LAST_ERR[title] = now
    os.makedirs(LOG_DIR, exist_ok=True)
    f = os.path.join(LOG_DIR, time.strftime("エラー-%Y%m%d_%H%M%S.log"))
    try:
        recent = open(RECENT, encoding="utf-8", errors="replace").read().splitlines()[-80:]
    except OSError:
        recent = []
    lsblk = subprocess.run(["lsblk", "-o", "NAME,TRAN,SIZE,FSTYPE,LABEL,MOUNTPOINT"], capture_output=True, text=True).stdout
    with open(f, "w", encoding="utf-8") as w:
        w.write(f"USBガード エラー記録 ({time.strftime('%F %T')})\n\n■ {title}\n{detail}\n\n■ 直前の 出来事 (最後の 80 行)\n" +
                "\n".join(recent) + f"\n\n■ ドライブの 一覧\n{lsblk}")


def mounted(dev):
    return subprocess.run(["findmnt", "-rn", "-S", dev], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def automount(dev, label):
    time.sleep(3)                             # ファイルマネージャーが 先に する ことも 多い
    if busy_now() or mounted(dev):
        return
    r = subprocess.run(["udisksctl", "mount", "-b", dev, "--no-user-interaction"], capture_output=True, text=True)
    if r.returncode == 0 or mounted(dev):
        return
    out = (r.stdout + r.stderr).strip()
    if "not a mountable filesystem" in out:
        return
    report_error("自動マウント できませんでした", f"{dev} ({label or 'ラベルなし'}): {out}")


KT, REPORTED = {}, set()
UDEV_RE = re.compile(r"^(KERNEL|UDEV)\s*\[([0-9.]+)\]\s+([a-z]+)\s+(\S+)\s+\(([a-z]+)\)")


def handle_udev(line):
    if busy_now():
        return
    m = UDEV_RE.match(line)
    if not m:
        return
    src, ts, act, path, sub = m.group(1), float(m.group(2)), m.group(3), m.group(4), m.group(5)
    name = path.rsplit("/", 1)[-1]
    if act == "remove":
        REPORTED.discard(name)
        KT.pop(path, None)
        return
    if act != "add":
        return
    if src == "KERNEL":
        KT[path] = ts
        return
    delay = ts - KT.pop(path) if path in KT else None
    if sub != "block":
        return
    dev = f"/dev/{name}"
    props = {}
    for ln in subprocess.run(["udevadm", "info", "-q", "property", "-n", dev], capture_output=True, text=True).stdout.splitlines():
        if "=" in ln:
            k, v = ln.split("=", 1)
            props[k] = v
    if props.get("ID_BUS") != "usb":
        return
    if delay is not None and name not in REPORTED and delay > SLOW:
        REPORTED.add(name)
        report_error("USBの 認識が 遅い", f"{dev} ({props.get('ID_MODEL', '?')}) の 準備に {delay:.1f} 秒 かかりました (目安は {SLOW:g} 秒 以内)。"
                     "udev の ルールや PC の 混み具合が 原因の ことが 多いです。")
    if props.get("ID_FS_USAGE") == "filesystem" and (props.get("DEVTYPE") != "disk" or "ID_PART_TABLE_TYPE" not in props):
        threading.Thread(target=automount, args=(dev, props.get("ID_FS_LABEL", "")), daemon=True).start()


def handle_kernel(line):
    if ERR.search(line) and not busy_now():
        report_error("USBの エラー", line + "\n" + hint_for(line))


def handle_root(line):
    msg = line.split(" ", 2)[2] if line.count(" ") >= 2 else line
    if msg.startswith("MOUNT_REQUEST "):
        w = msg.split()
        who = w[2] if len(w) > 2 else ""
        if not who or who == USER:
            def later(d=w[1]):
                time.sleep(1)
                subprocess.run(["udisksctl", "mount", "-b", d, "--no-user-interaction"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            threading.Thread(target=later, daemon=True).start()
        return
    if "守り神" in msg and guard_off():
        return
    if "❌" in msg and "守り神" in msg:
        report_error("守り神: 直せませんでした", msg.split("守り神: ", 1)[-1])


def unesc(s):
    return re.sub(r"\\x([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1), 16)), s)


def keeper():
    # 守り神: exFAT の ディスクの 書き込みを 5 秒ごとに 終わらせる (記録は 作らない)
    while True:
        time.sleep(5)
        if busy_now() or not is_on() or guard_off():
            continue
        out = subprocess.run(["findmnt", "-rn", "-t", "exfat", "-o", "SOURCE,TARGET"], capture_output=True, text=True).stdout
        for line in out.splitlines():
            w = line.split(" ", 1)
            if len(w) == 2 and unesc(w[1]).startswith(f"/media/{USER}/"):
                subprocess.run(["sync", "-f", unesc(w[1])], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def reader(cmd, tag, q):
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
    except OSError:
        return
    CHILDREN.append(p)
    for line in p.stdout:
        q.put((tag, line.rstrip("\n")))
    q.put((tag, None))


def watch_once():
    open(RECENT, "w").close()
    q = queue.Queue()
    srcs = [(["stdbuf", "-oL", "udevadm", "monitor", "--kernel", "--udev", "-s", "block", "-s", "usb"], "U"),
            (["stdbuf", "-oL", "journalctl", "-k", "-f", "-n", "0", "-o", "cat"], "K")]
    if os.access(ROOT_LOG, os.R_OK):
        srcs.append((["tail", "-n", "0", "-F", ROOT_LOG], "R"))
    for cmd, tag in srcs:
        threading.Thread(target=reader, args=(cmd, tag, q), daemon=True).start()
    n, alive = 0, len(srcs)
    while alive:
        tag, line = q.get()
        if line is None:
            alive -= 1
            continue
        with open(RECENT, "a", encoding="utf-8") as f:
            f.write(time.strftime("%T ") + line + "\n")
        n += 1
        if n >= 500:                          # 直前の 出来事は 300 行 だけ 持って おく
            try:
                keep = open(RECENT, encoding="utf-8", errors="replace").read().splitlines()[-300:]
                open(RECENT, "w", encoding="utf-8").write("\n".join(keep) + "\n")
            except OSError:
                pass
            n = 0
        if not is_on():
            continue
        if tag == "U":
            handle_udev(line)
        elif tag == "K":
            handle_kernel(line)
        else:
            handle_root(line)


threading.Thread(target=keeper, daemon=True).start()
threading.Thread(target=raw_write_monitor, daemon=True).start()
while True:
    watch_once()
    time.sleep(5)                             # 何かで 止まったら、少し 待って やり直す
'''

# ======================================================================
# 書き込み係 + 守り神 (root で 常駐する)
# ======================================================================
ROOT_PY = r'''#!/usr/bin/env python3
# USBガード 書き込み係 + 守り神 (root で 動く) ver.0.3.0  ODAME × AI-Claude君 共同制作
#   書き込み係: ext4 などの USB が /media/<ユーザー>/ に マウント されたら、
#               一番 上の フォルダーの 持ち主 だけを その ユーザーに する (中身は 変えない)
#   守り神:     exFAT を 差した とき、「使用中」の 印が 残って いるか、前回 取り出しを せずに 抜かれて いたら、
#               いったん 取り外して fsck.exfat で 自動で 直し、マウントし直して もらう
import glob, os, pwd, re, shutil, subprocess, threading, time
LOG = "/var/log/usb-guard.log"
UNCLEAN = "/var/lib/usb-guard/unclean"
BUSY_STAMP = "/run/usb-guard-busy"
os.makedirs(UNCLEAN, exist_ok=True)
open(LOG, "a").close()
os.chmod(LOG, 0o644)
WRITER = re.compile(r"mintstick|raw_write\.py|raw_format\.py|balena-?etcher|[Ee]tcher|popsicle|usb-creator|[Vv]entoy|woeusb|"
                    r"unetbootin|rpi-imager|impression|caligula|isoimagewriter|mkusb|gnome-disks|gparted|partitionmanager|"
                    r"[Dd]isk-format\.sh|disk_format\.sh|cute-USB-write|(^|/)dd .*of=/dev/")
LOCK = threading.Lock()


def users():
    try:
        txt = open("/etc/usb-guard.conf").read()
    except OSError:
        return []
    m = re.search(r'USB_GUARD_USERS="([^"]*)"', txt) or re.search(r'USB_GUARD_USER="([^"]*)"', txt)
    return m.group(1).split() if m else []


def log(msg):
    with LOCK, open(LOG, "a", encoding="utf-8") as f:
        f.write(time.strftime("%F %T ") + msg + "\n")


def home_of(u):
    try:
        return pwd.getpwnam(u).pw_dir
    except KeyError:
        return ""


def user_on(u):
    h = home_of(u)
    return bool(h) and not os.path.exists(f"{h}/.Cute-Management-Office/usb-guard/off")


def guard_on(u):
    return user_on(u) and not os.path.exists(f"{home_of(u)}/.Cute-Management-Office/usb-guard/mamorigami-off")


def stamp_now():
    try:
        open(BUSY_STAMP, "w").write(str(int(time.time())))
    except OSError:
        pass


def busy():
    for d in os.listdir("/proc"):
        if not d.isdigit() or int(d) == os.getpid():
            continue
        try:
            cmd = open(f"/proc/{d}/cmdline", "rb").read().replace(b"\0", b" ").decode(errors="replace").strip()
        except OSError:
            continue
        if cmd and WRITER.search(cmd):
            stamp_now()
            return True
    try:
        return time.time() - int(open(BUSY_STAMP).read().strip() or 0) < 20
    except (OSError, ValueError):
        return False


def disk_in_use(n):
    try:
        if any(line.startswith(f"/dev/{n}") for line in open("/proc/mounts")):
            return True
    except OSError:
        pass
    return bool(glob.glob(f"/sys/block/{n}/holders/*") or glob.glob(f"/sys/block/{n}/{n}*/holders/*"))


def raw_write_monitor():
    prev = {}
    while True:
        for d in glob.glob("/sys/block/sd*"):
            if "/usb" not in os.path.realpath(d):
                continue
            n = os.path.basename(d)
            try:
                w = int(open(f"{d}/stat").read().split()[6])
            except (OSError, IndexError, ValueError):
                continue
            if n in prev and w > prev[n] and not disk_in_use(n):
                stamp_now()
            prev[n] = w
        time.sleep(1)


def unesc(s):
    return re.sub(r"\\x([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1), 16)), s)


def owner_loop():
    # 書き込み係
    p = subprocess.Popen(["findmnt", "--poll=mount", "-r", "-n", "-o", "ACTION,TARGET,SOURCE,FSTYPE"], stdout=subprocess.PIPE, text=True)
    for line in p.stdout:
        w = line.split()
        if len(w) < 4:
            continue
        target, source, fstype = unesc(w[1]), unesc(w[2]), w[3]
        if fstype not in ("ext2", "ext3", "ext4", "btrfs", "xfs", "f2fs"):
            continue
        parts = target.split("/")
        if len(parts) < 4 or parts[1] != "media":
            continue
        u = parts[2]
        if u not in users() or not user_on(u):
            continue
        tran = subprocess.run(["lsblk", "-nso", "TRAN", source], capture_output=True, text=True).stdout.split()
        if "usb" not in tran or os.path.exists(f"{target}/etc/passwd"):
            continue                          # USB の もの だけ・Linux が 入った ディスクには 触らない
        try:
            pw = pwd.getpwnam(u)
            st = os.stat(target)
            if st.st_uid == pw.pw_uid:
                continue
            os.chown(target, pw.pw_uid, pw.pw_gid)
            os.chmod(target, st.st_mode | 0o700)
        except OSError:
            log(f"失敗: {target} ({source}) の 持ち主を 変えられませんでした")


def exfat_dirty(dev):
    # exFAT の「使用中」の 印 (VolumeFlags の VolumeDirty)
    try:
        with open(dev, "rb") as f:
            f.seek(106)
            b = f.read(2)
        return len(b) == 2 and (int.from_bytes(b, "little") & 2) != 0
    except OSError:
        return False


def guard_check(dev, uuid, label):
    name = f"{label or 'ラベルなし'} ({dev})"
    if busy():
        return
    reason = []
    if exfat_dirty(dev):
        reason.append("使用中の 印が 残って いた")
    if uuid and os.path.exists(f"{UNCLEAN}/{uuid}"):
        reason.append("前回、取り出しを せずに 抜かれた")
    if not reason:
        return
    if not shutil.which("fsck.exfat"):
        log(f"❌ 守り神: {name} を 直す 道具 (fsck.exfat) が ありません。sudo apt install exfatprogs で 入れて ください")
        return
    time.sleep(3)                             # 自動マウント されるのを 少し 待ってから、いったん 取り外す
    if busy():
        return
    mp = subprocess.run(["findmnt", "-rn", "-S", dev, "-o", "TARGET"], capture_output=True, text=True).stdout.split("\n")[0]
    mnt_user = ""
    if mp:
        mp = unesc(mp)
        p = mp.split("/")
        if len(p) >= 4 and p[1] == "media":
            mnt_user = p[2]
        if subprocess.run(["umount", dev]).returncode != 0:
            log(f"❌ 守り神: {name} は 使用中 なので 取り外せず、直せませんでした。開いて いる ファイルを 閉じてから、取り出し → 差し直して ください")
            return
    r = subprocess.run(["fsck.exfat", "-y", dev], capture_output=True, text=True)
    keep = ""
    if r.returncode != 0:                     # 傷が あった とき だけ、くわしい 記録を 残す
        keep = time.strftime("/var/log/usb-guard-fsck-%Y%m%d_%H%M%S.log")
        with open(keep, "w") as f:
            f.write(r.stdout + r.stderr)
        os.chmod(keep, 0o644)
    if r.returncode == 1:
        log(f"🛠️ 守り神: {name} の 傷を 直しました (くわしく: {keep})")
    elif r.returncode > 1:
        log(f"❌ 守り神: {name} の 傷を 直しきれませんでした (終了コード {r.returncode}。くわしく: {keep})。大事な データは 早めに コピーして ください")
    if r.returncode <= 1 and uuid:
        try:
            os.remove(f"{UNCLEAN}/{uuid}")
        except OSError:
            pass
    log(f"MOUNT_REQUEST {dev} {mnt_user}".rstrip())


def guard_loop():
    # 守り神
    p = subprocess.Popen(["udevadm", "monitor", "--udev", "--property", "-s", "block"], stdout=subprocess.PIPE, text=True)
    ev = {}
    for line in p.stdout:
        line = line.rstrip("\n")
        if line.startswith("UDEV"):
            ev = {}
        elif "=" in line:
            k, v = line.split("=", 1)
            ev[k] = v
        elif not line:
            if ev.get("ID_FS_TYPE") != "exfat" or not ev.get("DEVNAME"):
                continue
            if not any(guard_on(u) for u in users()):
                continue
            dev, uuid = ev["DEVNAME"], re.sub(r"[^A-Za-z0-9-]", "", ev.get("ID_FS_UUID", ""))
            label = ev.get("ID_FS_LABEL", "")
            if ev.get("ACTION") == "add":
                threading.Thread(target=guard_check, args=(dev, uuid, label), daemon=True).start()
            elif ev.get("ACTION") == "remove" and not busy():
                if any(ln.startswith(dev + " ") for ln in open("/proc/mounts")):
                    if uuid:
                        open(f"{UNCLEAN}/{uuid}", "w").close()
                    log(f"⚠️ 守り神: {label or dev} が 取り出しを せずに 抜かれました。次に 差した ときに チェックして 直します")


threading.Thread(target=owner_loop, daemon=True).start()
threading.Thread(target=raw_write_monitor, daemon=True).start()
guard_loop()
'''

# ======================================================================
# usb-guard コマンド (ON/OFF など。パスワードは 要らない)
# ======================================================================
CMD_PY = r'''#!/usr/bin/env python3
# usb-guard on | off | toggle | status | log | help | mamorigami on|off   (ODAME × AI-Claude君 共同制作)
import os, shutil, subprocess, sys
HOME = os.path.expanduser("~")
USER = os.environ.get("USER") or os.path.basename(HOME)
CONF_DIR = os.path.join(HOME, ".Cute-Management-Office", "usb-guard")
LOG_DIR = os.path.join(CONF_DIR, "logs")
WATCH = "/usr/local/lib/usb-guard/usb-guard-watch"
os.makedirs(CONF_DIR, exist_ok=True)


def note(icon, msg):
    print(msg)
    if shutil.which("notify-send"):
        subprocess.run(["notify-send", "-a", "USBガード", "-i", icon, "USBガード", msg], stderr=subprocess.DEVNULL)


def watch_running():
    return subprocess.run(["pgrep", "-u", USER, "-f", WATCH], stdout=subprocess.DEVNULL).returncode == 0


def touch(p):
    open(p, "a").close()


def rm(p):
    try:
        os.remove(p)
    except OSError:
        pass


a = sys.argv[1:] + ["", ""]
if a[0] == "on":
    rm(os.path.join(CONF_DIR, "off"))
    if not watch_running():
        subprocess.Popen([WATCH], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    note("drive-removable-media", "ON に しました (自動マウント・書き込み・見張り)")
elif a[0] == "off":
    touch(os.path.join(CONF_DIR, "off"))
    note("media-eject", "OFF に しました (何も しません)")
elif a[0] == "toggle":
    os.execv(sys.executable, [sys.executable, os.path.realpath(__file__), "on" if os.path.exists(os.path.join(CONF_DIR, "off")) else "off"])
elif a[0] == "mamorigami":
    if a[1] == "on":
        rm(os.path.join(CONF_DIR, "mamorigami-off"))
        note("drive-harddisk", "守り神を ON に しました (exFAT を 守ります)")
    elif a[1] == "off":
        touch(os.path.join(CONF_DIR, "mamorigami-off"))
        note("drive-harddisk", "守り神を OFF に しました")
    else:
        print("使い方: usb-guard mamorigami on | off")
elif a[0] == "status":
    print("状態: OFF" if os.path.exists(os.path.join(CONF_DIR, "off")) else "状態: ON")
    print("見張り役: 動いて います" if watch_running() else "見張り役: 止まって います (usb-guard on で 始まります)")
    r = subprocess.run(["systemctl", "is-active", "usb-guard-root"], capture_output=True, text=True).stdout.strip()
    print(f"書き込み係・守り神 (root): {r or '不明'}")
    print("守り神 (exFAT): OFF" if os.path.exists(os.path.join(CONF_DIR, "mamorigami-off")) else "守り神 (exFAT): ON")
    if not shutil.which("fsck.exfat"):
        print("⚠️ exFAT を 直す 道具が ありません (sudo apt install exfatprogs)")
    pk = os.path.exists(os.path.join(CONF_DIR, "polkit-set")) or os.path.exists(f"/etc/polkit-1/rules.d/50-usb-guard-{USER}.rules")
    print("パスワードなしの マウント (①): " + ("設定済み" if pk else "未設定"))
    g = subprocess.run(["id", "-nG"], capture_output=True, text=True).stdout.split()
    if "adm" not in g and "systemd-journal" not in g:
        print("⚠️ カーネルの ログを 読めないので、USB の エラーは 見張れません (adm グループに 入ると 読めます)")
    print(f"エラーの 記録: {LOG_DIR} (エラーの とき だけ 作られます)")
elif a[0] == "log":
    if os.path.isdir(LOG_DIR) and os.listdir(LOG_DIR):
        subprocess.Popen(["xdg-open", LOG_DIR], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        note("drive-removable-media", "エラーの 記録は まだ ありません")
elif a[0] in ("help", "readme"):
    doc = "/usr/local/share/doc/usb-guard/README.md"
    if (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")) and not sys.stdout.isatty():
        subprocess.Popen(["xdg-open", doc], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        print(open(doc, encoding="utf-8").read())
else:
    print("使い方: usb-guard on | off | toggle | status | log | help | mamorigami on|off")
'''

# ======================================================================
# root の 作業 (仕様は JSON ファイルで 渡すよ)
# ======================================================================
INSTALL_JOB = r'''import json, os, shutil, subprocess, sys, time
os.umask(0o022)
S = json.load(open(sys.argv[1], encoding="utf-8"))
U = S["user"]
reload_udev = False
for f in S["rules"]:
    b = time.strftime("/var/lib/usb-guard/backup/%Y%m%d_%H%M%S_") + str(time.time_ns() % 1000000000)
    os.makedirs(b, mode=0o700, exist_ok=True)
    shutil.move(f, b + "/")
    print(f"✅ 古い ルールを 外しました: {f}")
    print(f"   元に 戻す とき: sudo mv '{b}/{os.path.basename(f)}' /etc/udev/rules.d/ && sudo udevadm control --reload")
    reload_udev = True
if reload_udev:
    subprocess.run(["udevadm", "control", "--reload"])
if S["do_polkit"]:
    os.makedirs(os.path.dirname(S["pkfile"]), exist_ok=True)
    open(S["pkfile"], "w", encoding="utf-8").write(S["pkcontent"] + "\n")
    os.chmod(S["pkfile"], 0o644)
    print(f"✅ ① {U} だけ、パスワードなしで マウント できる ように しました: {S['pkfile']}")
if S["do_exfat"]:
    env = dict(os.environ, DEBIAN_FRONTEND="noninteractive")
    r = subprocess.run(["apt-get", "install", "-y", "exfatprogs"], capture_output=True, text=True, env=env)
    out = r.stdout + r.stderr
    if r.returncode != 0:
        r2 = subprocess.run(["sh", "-c", "apt-get update && apt-get install -y exfatprogs"], capture_output=True, text=True, env=env)
        out += r2.stdout + r2.stderr
        ok = r2.returncode == 0
    else:
        ok = True
    if ok:
        print("✅ 守り神の 道具 (exfatprogs) を 入れました")
    else:
        keep = time.strftime("/var/log/usb-guard-apt-%Y%m%d_%H%M%S.log")
        open(keep, "w").write(out)
        print(f"⚠️ exfatprogs を 入れられませんでした (くわしく: {keep})。守り神は 傷を 直せません")
os.makedirs("/usr/local/lib/usb-guard", exist_ok=True)
os.makedirs("/var/lib/usb-guard/unclean", exist_ok=True)
for path, key in (("/usr/local/lib/usb-guard/usb-guard-watch", "watch"), ("/usr/local/lib/usb-guard/usb-guard-root", "root"), ("/usr/local/bin/usb-guard", "cmd")):
    open(path, "w", encoding="utf-8").write(S[key])
    os.chmod(path, 0o755)
os.makedirs("/usr/local/share/doc/usb-guard", exist_ok=True)
open("/usr/local/share/doc/usb-guard/README.md", "w", encoding="utf-8").write(S["readme"])
open("/etc/systemd/system/usb-guard-root.service", "w").write(
    "[Unit]\nDescription=USBガード 書き込み係・守り神 (root)\nAfter=local-fs.target\n\n[Service]\n"
    "ExecStart=/usr/bin/python3 /usr/local/lib/usb-guard/usb-guard-root\nRestart=on-failure\nRestartSec=5\n\n[Install]\nWantedBy=multi-user.target\n")
import re
cur = []
try:
    t = open("/etc/usb-guard.conf").read()
    m = re.search(r'USB_GUARD_USERS="([^"]*)"', t) or re.search(r'USB_GUARD_USER="([^"]*)"', t)
    cur = m.group(1).split() if m else []
except OSError:
    pass
new = " ".join(sorted(set(cur + [U])))
open("/etc/usb-guard.conf", "w").write(f'USB_GUARD_USERS="{new}"\n')
open("/var/log/usb-guard.log", "a").close()
os.chmod("/var/log/usb-guard.log", 0o644)
print(f"✅ 本体を 入れました (使う 人: {new})")
ok = all(subprocess.run(c, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0 for c in (
    ["systemctl", "daemon-reload"], ["systemctl", "enable", "usb-guard-root.service"], ["systemctl", "restart", "usb-guard-root.service"]))
print("✅ 書き込み係・守り神 (root) を 起動 しました (次からは PC の 起動時に 自動で 始まります)" if ok else
      "⚠️ 書き込み係・守り神 (root) を 起動 できませんでした (systemd が 使えない 環境かも しれません)")
'''

UNINSTALL_JOB = r'''import json, os, re, shutil, subprocess, sys
S = json.load(open(sys.argv[1], encoding="utf-8"))
U = S["user"]
cur = []
try:
    t = open("/etc/usb-guard.conf").read()
    m = re.search(r'USB_GUARD_USERS="([^"]*)"', t) or re.search(r'USB_GUARD_USER="([^"]*)"', t)
    cur = m.group(1).split() if m else []
except OSError:
    pass
new = [x for x in cur if x != U]
if new:
    open("/etc/usb-guard.conf", "w").write('USB_GUARD_USERS="' + " ".join(new) + '"\n')
    subprocess.run(["systemctl", "restart", "usb-guard-root.service"], stderr=subprocess.DEVNULL)
    print(f"✅ {U} の 分を 外しました (ほかに 使って いる 人: {' '.join(new)} の 分は そのまま です)")
else:
    subprocess.run(["systemctl", "disable", "--now", "usb-guard-root.service"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for f in ("/etc/systemd/system/usb-guard-root.service", "/usr/local/bin/usb-guard", "/etc/usb-guard.conf"):
        try:
            os.remove(f)
        except OSError:
            pass
    shutil.rmtree("/usr/local/lib/usb-guard", ignore_errors=True)
    shutil.rmtree("/usr/local/share/doc/usb-guard", ignore_errors=True)
    subprocess.run(["systemctl", "daemon-reload"], stderr=subprocess.DEVNULL)
    print("✅ 常駐ソフトを 外しました")
if S["rm_polkit"]:
    for f in (S["pkla"], S["pkrules"]):
        try:
            os.remove(f)
        except OSError:
            pass
    print("✅ ① (パスワードなしの マウント) の 設定を 外しました")
'''

# ======================================================================
# 🎀 質問の しかた (画面が あれば GTK の 窓、なければ 端末)
# ======================================================================
GUI = False
Gtk = None
if os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"):
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk  # noqa: F811
        GUI = shutil.which("pkexec") is not None
    except (ImportError, ValueError):
        GUI = False
        # python3 が 別の 版に 切りかえられて いる パソコンでは、GTK を 読める python で 起動し直すよ
        if os.environ.get("USB_GUARD_REEXEC") != "1":
            for _py in ["/usr/bin/python3"] + sorted(glob.glob("/usr/bin/python3.[0-9]*"), reverse=True):
                if _py.endswith("-config") or os.path.realpath(_py) == os.path.realpath(sys.executable):
                    continue
                if subprocess.run([_py, "-c", "import gi; gi.require_version('Gtk', '3.0')"], stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL).returncode == 0:
                    os.environ["USB_GUARD_REEXEC"] = "1"
                    os.execv(_py, [_py, SELF] + sys.argv[1:])
if GUI:
    CSS = b'''
window, dialog { background-color: #e3f2ff; color: #0f2c45; font-size: 13px; }
label { color: #0f2c45; }
textview, textview text { background-color: #fbfdff; color: #0f2c45; font-family: monospace; }
button { background-image: none; background-color: #fbfdff; color: #0f2c45; border: 2px solid #3e8fd0;
         border-radius: 12px; padding: 6px 14px; font-weight: bold; }
button:hover { background-color: #cbe6ff; }
progressbar progress { background-color: #6cb6f3; min-height: 18px; border-radius: 9px; }
progressbar trough { min-height: 18px; border-radius: 9px; }
'''
    _p = Gtk.CssProvider()
    _p.load_from_data(CSS)
    from gi.repository import Gdk
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), _p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def _fit(w, h):
    # ノートパソコン (1366×768) でも はみ出さない 大きさ
    try:
        from gi.repository import Gdk
        d = Gdk.Display.get_default()
        r = (d.get_primary_monitor() or d.get_monitor(0)).get_workarea()
        return min(w, int(r.width * 0.92)), min(h, int(r.height * 0.92))
    except Exception:                         # noqa: BLE001
        return min(w, 1250), min(h, 660)


def _dialog(text, buttons, width=560):
    d = Gtk.Dialog(title="🛡️ USBガード")
    d.set_position(Gtk.WindowPosition.CENTER)
    d.set_default_size(*_fit(width, -1)[:1], -1)
    area = d.get_content_area()
    area.set_border_width(14)
    lb = Gtk.Label(label=text)
    lb.set_line_wrap(True)
    lb.set_xalign(0)
    lb.set_max_width_chars(70)
    sw = Gtk.ScrolledWindow()
    sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    sw.set_propagate_natural_height(True)
    sw.set_max_content_height(_fit(10, 520)[1])
    sw.add(lb)
    area.pack_start(sw, True, True, 0)
    for i, b in enumerate(buttons):
        d.add_button(b, i + 1)
    d.set_default_response(len(buttons))
    d.show_all()
    r = d.run()
    d.destroy()
    while Gtk.events_pending():
        Gtk.main_iteration()
    return buttons[r - 1] if 1 <= r <= len(buttons) else None


def ask(text):
    if GUI:
        return _dialog(text, ["いいえ", "はい 🌸"]) == "はい 🌸"
    print("\n" + text)
    return input("[y/N]: ").strip().lower().startswith("y")


def info(text):
    if GUI:
        _dialog(text, ["OK 🌸"], 520)
    else:
        print("\n" + text)


def show_text(title, text):
    if not GUI:
        print(text)
        return
    d = Gtk.Dialog(title=title)
    d.set_position(Gtk.WindowPosition.CENTER)
    d.set_default_size(*_fit(800, 560))
    tv = Gtk.TextView()
    tv.set_editable(False)
    tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
    tv.get_buffer().set_text(text)
    sw = Gtk.ScrolledWindow()
    sw.add(tv)
    d.get_content_area().pack_start(sw, True, True, 0)
    d.add_button("とじる 🌸", 1)
    d.show_all()
    d.run()
    d.destroy()
    while Gtk.events_pending():
        Gtk.main_iteration()


def run_as_root(job, spec):
    # root の 作業を まとめて 1 回で 実行する (パスワードは 1 回 だけ)。戻り値 (うまく いったか, 出力)
    tmpd = tempfile.mkdtemp(prefix="usb-guard-")
    jf, sf = os.path.join(tmpd, "job.py"), os.path.join(tmpd, "spec.json")
    open(jf, "w", encoding="utf-8").write(job)
    json.dump(spec, open(sf, "w", encoding="utf-8"), ensure_ascii=False)
    os.chmod(tmpd, 0o755)
    for f in (jf, sf):
        os.chmod(f, 0o644)
    cmd = (["pkexec"] if GUI else ["sudo"]) + ["/usr/bin/python3", jf, sf]
    res = {}
    if GUI:
        w = Gtk.Window(title="🛡️ USBガード")
        w.set_position(Gtk.WindowPosition.CENTER)
        w.set_border_width(16)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.pack_start(Gtk.Label(label="作業中 です … (パスワードの 画面が 出たら 入力して ください)"), False, False, 0)
        bar = Gtk.ProgressBar()
        box.pack_start(bar, False, False, 0)
        w.add(box)
        w.set_default_size(460, -1)
        w.show_all()

        def work():
            r = subprocess.run(cmd, capture_output=True, text=True)
            res["rc"], res["out"] = r.returncode, r.stdout + r.stderr
        th = threading.Thread(target=work, daemon=True)
        th.start()
        while th.is_alive():
            bar.pulse()
            while Gtk.events_pending():
                Gtk.main_iteration()
            time.sleep(0.12)
        w.destroy()
        while Gtk.events_pending():
            Gtk.main_iteration()
    else:
        print("🔑 root の 作業を まとめて 行います (パスワードを 1 回 だけ 聞きます)")
        r = subprocess.run(cmd, capture_output=True, text=True)
        res["rc"], res["out"] = r.returncode, r.stdout + r.stderr
    shutil.rmtree(tmpd, ignore_errors=True)
    if res["rc"] in (126, 127) and GUI:
        res["out"] = "❌ パスワードが 入力 されなかったので、何も 変更して いません。"
    return res["rc"] == 0, res["out"].strip()


def autologin_users():
    # 自動ログインが 有効に なって いる ユーザー (LightDM / GDM / SDDM)
    found = set()
    for f in ["/etc/lightdm/lightdm.conf"] + glob.glob("/etc/lightdm/lightdm.conf.d/*.conf"):
        try:
            for line in open(f, errors="replace"):
                m = re.match(r"^\s*autologin-user\s*=\s*(\S+)", line)
                if m:
                    found.add(m.group(1).strip('"'))
        except OSError:
            pass
    for f in ("/etc/gdm3/custom.conf", "/etc/gdm/custom.conf"):
        try:
            t = open(f, errors="replace").read()
        except OSError:
            continue
        if re.search(r"(?mi)^\s*AutomaticLoginEnable\s*=\s*true", t):
            found.update(m.strip().strip('"') for m in re.findall(r"(?m)^\s*AutomaticLogin\s*=\s*(\S+)", t))
    for f in ["/etc/sddm.conf"] + glob.glob("/etc/sddm.conf.d/*.conf"):
        try:
            sec = ""
            for line in open(f, errors="replace"):
                s = line.strip()
                if s.startswith("["):
                    sec = s
                elif sec == "[Autologin]" and re.match(r"User\s*=", s):
                    found.add(s.split("=", 1)[1].strip().strip('"'))
        except OSError:
            pass
    return sorted(x for x in found if x)


def save_error_log(text):
    os.makedirs(LOG_DIR, exist_ok=True)
    f = os.path.join(LOG_DIR, time.strftime("インストールエラー-%Y%m%d_%H%M%S.log"))
    open(f, "w", encoding="utf-8").write(text)
    return f


def migrate_old():
    # 前の 場所 (~/.config/usb-guard と ~/usb-guard-logs) から 管理室へ 引っ越すよ
    for old, new in ((os.path.join(HOME, ".config/usb-guard"), OFFICE), (os.path.join(HOME, "usb-guard-logs"), LOG_DIR)):
        if os.path.isdir(old) and not os.path.islink(old):
            os.makedirs(new, exist_ok=True)
            try:
                shutil.copytree(old, new, dirs_exist_ok=True)
                shutil.rmtree(old)
            except OSError:
                pass


def uninstall():
    if not ask(f"USBガード を アンインストール します。\n\n・あなた ({USER}) の 分の 見張り役・Nemo の スクリプトを 外します\n"
               f"・ほかに 使って いる 人が いなければ、常駐ソフトの 本体も 外します\n・エラーの 記録 ({LOG_DIR}) は 残します\n\n"
               "パスワードを 1 回 だけ 聞きます。続けますか？"):
        return 0
    rm_polkit = False
    if os.path.exists(POLKIT_MARK) or os.path.exists(PKRULES) or os.path.exists(PKLA) or not os.access("/etc/polkit-1/localauthority/50-local.d", os.R_OK):
        rm_polkit = ask("① (パスワードなしの マウント) の 設定も 外しますか？\n\n外すと、内蔵ディスクを 開く ときに、また パスワードを 聞かれる ように なります。")
    ok, out = run_as_root(UNINSTALL_JOB, {"user": USER, "rm_polkit": rm_polkit, "pkla": PKLA, "pkrules": PKRULES})
    if ok:
        subprocess.run(["pkill", "-u", USER, "-f", f"{LIB_DIR}/usb-guard-watch"], stderr=subprocess.DEVNULL)
        for f in (AUTOSTART, f"{APPS}/usb-guard-toggle.desktop", f"{APPS}/usb-guard-log.desktop", f"{APPS}/usb-guard-help.desktop",
                  f"{NEMO_SCRIPTS}/USBガード ON-OFF 切り替え", f"{NEMO_SCRIPTS}/USBガード ログを見る", f"{NEMO_SCRIPTS}/USBガード 説明書"):
            try:
                os.remove(f)
            except OSError:
                pass
        if rm_polkit:
            try:
                os.remove(POLKIT_MARK)
            except OSError:
                pass
        info(f"アンインストール しました。\n\n{out}\n\nエラーの 記録 ({LOG_DIR}) と、外した 古い ルールの バックアップ ({RULE_BACKUP_ROOT}) は 残して います。")
    else:
        info(f"アンインストール できませんでした。何も 変更して いません。\n\n{out}")
    return 0


def install():
    work_log = [f"USBガード ver.{USB_GUARD_VERSION} インストール ({time.strftime('%F %T')}  ユーザー: {USER})"]
    auto = autologin_users()
    if auto:
        work_log.append("自動ログインが 有効なので 中止: " + " ".join(auto))
        save_error_log("\n".join(work_log))
        info(f"USBガードは、自動ログインが 有効な PC には 入れられません。(自動ログイン: {' '.join(auto)})\n\n"
             "USBガードは、ログインした 人が パスワードなしで ディスクを 開ける ように します。\n"
             "自動ログインだと、PC の 電源を 入れた 人が 誰でも ディスクを 開けて しまう ためです。\n\n"
             "ログイン画面の 設定 (Mint なら「ログインウィンドウ」→「ユーザー」) で 自動ログインを 切ってから、もう 一度 実行して ください。何も 変更して いません。")
        return 1
    intro = (f"USBガード ver.{USB_GUARD_VERSION} を インストール します。\n\n"
             "・見張り役 (あなたの 権限・ログイン時に 自動で 起動)\n   USB の 遅さと エラーを 見張り、新しい USB を パスワードなしで 自動マウント します\n"
             "・書き込み係 (root で 常駐)\n   ext4 の USB の 一番 上の フォルダーの 持ち主を、使う 人に します (中身は 変えません)\n"
             "・守り神 (root で 常駐)\n   exFAT を「取り出し」を せずに 抜いて しまったら、次に 差した ときに 自動で チェックして 直します\n"
             "・ON/OFF は Nemo の 右クリック →「スクリプト」から (パスワード 不要)\n"
             "・エラーの ときは、ログフォルダー (~/.Cute-Management-Office/usb-guard/logs) に 記録を 作ります\n\n"
             "この 先 いくつか 質問してから、最後に パスワードを 1 回 だけ 聞きます。")
    while True:
        if GUI:
            r = _dialog(intro, ["やめる", "説明書を 読む", "インストール する 🌸"], 600)
            if r == "説明書を 読む":
                show_text("🛡️ USBガード 説明書", README_TEXT)
                continue
            if r != "インストール する 🌸":
                return 0
        elif not ask(intro + f"\nインストール しますか？ (説明書は {SELF_CMD} --readme で 取り出せます)"):
            return 0
        break
    bad = re.compile(r'RUN.*((chmod|chown|chgrp|setfacl)[^"]* -[a-zA-Z]*R|(chmod|chown|chgrp|setfacl|find|rm|mv|cp|rsync)[^"]*(/media|/mnt|/home))')
    rules = []
    for f in sorted(glob.glob("/etc/udev/rules.d/*.rules")):
        try:
            t = open(f, errors="replace").read()
        except OSError:
            continue
        if not any(bad.search(line) for line in t.splitlines() if not line.lstrip().startswith("#")):
            continue
        if ask(f"⚠️ USB を 差す たびに、たくさんの ファイルを 書き換える ルールが あります (USB が 遅く なる 原因です)。\n\n{f}\n{t[:600]}\n\n"
               "USBガードが あれば、この ルールは 要りません。\n外しますか？ (消さずに バックアップ します)"):
            rules.append(f)
            work_log.append(f"古い ルールを 外す: {f}")
    do_polkit, pkfile, pkcontent = False, "", ""
    if os.path.exists(POLKIT_MARK) or os.path.exists(PKRULES):
        work_log.append("① は もう 設定済み")
    elif ask(f"① {USER} だけ、PC の 前で ログイン して いる ときに、パスワードなしで 次を できる ように しますか？\n\n"
             "・内蔵ディスクの マウント\n・外付け USB の マウント\n・ほかの 人が マウントした ディスクの 取り外し\n\n"
             "(フォーマット・パーティションの 変更・sudo などは、これまで どおり パスワードが 要ります)"):
        do_polkit = True
        actions = ["org.freedesktop.udisks2.filesystem-mount-system", "org.freedesktop.udisks2.filesystem-mount",
                   "org.freedesktop.udisks2.filesystem-unmount-others"]
        ver = re.search(r"[0-9]+(\.[0-9]+)?", subprocess.run(["pkaction", "--version"], capture_output=True, text=True).stdout or "")
        old_pk = os.path.isdir("/etc/polkit-1/localauthority") and float(ver.group(0) if ver else "0.105") < 0.106
        if old_pk:
            pkfile = PKLA
            pkcontent = (f"[USBガード: {USER} だけ、パスワードなしで マウント]\nIdentity=unix-user:{USER}\nAction={';'.join(actions)}\n"
                         "ResultActive=yes\nResultInactive=no\nResultAny=no")
        else:
            pkfile = PKRULES
            ids = ", ".join(f'"{a}"' for a in actions)
            pkcontent = (f"// USBガード: {USER} だけ、PC の 前で ログイン して いる ときに、パスワードなしで マウント\n"
                         "polkit.addRule(function(action, subject) {\n"
                         f"    var ids = [{ids}];\n"
                         f'    if (subject.user == "{USER}" && subject.local && subject.active && ids.indexOf(action.id) >= 0) {{\n'
                         "        return polkit.Result.YES;\n    }\n});")
        work_log.append(f"① を 設定する: {pkfile}")
    do_exfat = False
    if not shutil.which("fsck.exfat"):
        do_exfat = ask("守り神が exFAT の 傷を 直す ための 道具 (exfatprogs) が 入って いません。\n一緒に 入れますか？ (入れないと、守り神は 傷を 見つけても 直せません)")
    spec = {"user": USER, "rules": rules, "do_polkit": do_polkit, "pkfile": pkfile or "/nonexistent", "pkcontent": pkcontent,
            "do_exfat": do_exfat, "watch": WATCH_PY, "root": ROOT_PY, "cmd": CMD_PY, "readme": README_TEXT}
    ok, out = run_as_root(INSTALL_JOB, spec)
    if not ok:
        f = save_error_log("\n".join(work_log + ["", out]))
        show_text("🛡️ USBガード", f"❌ インストール できませんでした。\n\n{out}\n\n記録: {f}")
        return 1
    if do_polkit:
        os.makedirs(OFFICE, exist_ok=True)
        open(POLKIT_MARK, "w").write(pkfile + "\n")
    for d in (os.path.dirname(AUTOSTART), APPS, NEMO_SCRIPTS):
        os.makedirs(d, exist_ok=True)
    open(AUTOSTART, "w", encoding="utf-8").write(
        "[Desktop Entry]\nType=Application\nName=USBガード 見張り役\nComment=USB の 自動マウントと 見張り\n"
        f"Exec=/usr/bin/python3 {LIB_DIR}/usb-guard-watch\nIcon=drive-removable-media\nX-GNOME-Autostart-enabled=true\nNoDisplay=true\n")
    for f in ("usb-guard-toggle.desktop", "usb-guard-log.desktop", "usb-guard-help.desktop"):
        try:
            os.remove(os.path.join(APPS, f))
        except OSError:
            pass
    for name, sub, note in (("USBガード ON-OFF 切り替え", "toggle", "ON/OFF を 切り替える"), ("USBガード ログを見る", "log", "ログフォルダーを 開く"),
                            ("USBガード 説明書", "help", "説明書を 開く")):
        p = os.path.join(NEMO_SCRIPTS, name)
        open(p, "w", encoding="utf-8").write(f'#!/usr/bin/env python3\n# USBガードの {note}\nimport os\nos.execv("/usr/bin/python3", ["/usr/bin/python3", "{BIN}", "{sub}"])\n')
        os.chmod(p, 0o755)
    subprocess.run(["pkill", "-u", USER, "-f", f"{LIB_DIR}/usb-guard-watch"], stderr=subprocess.DEVNULL)
    time.sleep(1)
    subprocess.run(["/usr/bin/python3", BIN, "on"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    status = subprocess.run(["/usr/bin/python3", BIN, "status"], capture_output=True, text=True).stdout
    show_text("🛡️ USBガード", f"🎉 USBガード ver.{USB_GUARD_VERSION} を インストール しました\n\n{out}\n✅ ログイン時の 自動起動を 設定 しました\n"
              "✅ Nemo の 右クリック →「スクリプト」に「USBガード ON-OFF 切り替え」「USBガード ログを見る」「USBガード 説明書」を 入れました\n\n"
              f"==================== 今の 状態 ====================\n{status}\n守り神 だけを 止める とき: usb-guard mamorigami off\n"
              f"アンインストール:       {SELF_CMD} --uninstall\n\nODAME × AI-Claude君 共同制作")
    return 0


def main():
    if os.geteuid() == 0:
        print(f"❌ sudo を 付けずに、自分の ユーザーで 実行して ください:  {SELF_CMD}")
        print("   (root が 必要な 作業は、最後に まとめて パスワードを 1 回 だけ 聞きます)")
        return 1
    if not GUI and not sys.stdin.isatty():
        if shutil.which("notify-send"):
            subprocess.run(["notify-send", "USBガード", f"質問を 出す 方法が ありません。端末で {SELF_CMD} を 実行して ください"])
        return 1
    migrate_old()
    for d in (subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True).stdout.strip() if shutil.which("xdg-user-dir") else "",
              os.path.join(HOME, "Desktop")):
        if d and os.path.islink(os.path.join(d, "USBエラーログ")):
            os.remove(os.path.join(d, "USBエラーログ"))
    out = os.path.join(README_DIR, README_NAME)
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if arg != "--readme" and not os.path.exists(out) and os.access(os.path.dirname(out) or ".", os.W_OK):
        try:
            open(out, "w", encoding="utf-8").write(README_TEXT)
        except OSError:
            pass
    if arg == "--readme":
        if os.path.exists(out) and not ask(f"{out} は もう あります。新しい 説明書で 上書き しますか？"):
            return 0
        os.makedirs(os.path.dirname(out), exist_ok=True)
        open(out, "w", encoding="utf-8").write(README_TEXT)
        info(f"説明書を 出しました:\n{out}")
        return 0
    if arg == "--uninstall":
        return uninstall()
    return install()


if __name__ == "__main__":
    sys.exit(main())
"""


if __name__ == "__main__":
    main()

# 🌸 (๑˃̵ᴗ˂̵)و ✨ ここまで 読んで くれて ありがとう！ ODAME × AI-Claude君 共同制作 💖
