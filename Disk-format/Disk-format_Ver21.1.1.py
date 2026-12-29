#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ==============================================================================
#   💾 ぴかぴか Disk-format  Ver.21.1.1  (GTK 版)
#   odameとAI-Claude君の共同制作
#
#   ・この ファイル 1 つで 動くよ: GTK の 画面 ＋ 中に 入れた エンジン (bash)
#   ・起動の たびに エンジンを ~/.Cute-Management-Office/Disk-format/engine/ に 取り出すよ (自分 だけ 読める 700)
#   ・設定も ~/.Cute-Management-Office/Disk-format/ (Cute シリーズの 置き場)
#   ・ディスクは この 画面で 選ぶよ・細かい ことは 今までの ダイアログで 聞くよ
#   ・最後の 確認は ログインの パスワード (合った 時 だけ 書き込む)
#
#   使い方:  python3 Disk-format.py
#            python3 Disk-format.py --device /dev/sdX   (はじめから その ディスクを 選んだ 状態で 開く)
#            python3 Disk-format.py --make-launcher     (起動ボタン .desktop を 作る)
#
#   Ver.21.1.1 (2026-12-29) GitHub に 出す 形 (コメントの 名前を「ご本人」に・動きは 同じ)
#   Ver.21.1 (2026-12-23)
#     ・🎨 色を 濃く: 文字・枠・ボタンの ふちを 濃く・小さい ボタンは 太字 (ご本人「色 濃くして」)
#
#   Ver.21.0 (2026-12-19)
#     ・🎀 GTK の 画面に (ディスクの 一覧と やる ことの ボタンが 1 つの 画面に)
#     ・🔐 最後の 確認を yes の 入力から ログインの パスワードに
#     ・📏 テーマと 大きさの 設定・ノートでも 画面に おさまる
# ==============================================================================
import os
import subprocess
import sys
import threading

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

APP_VER = "21.1.1"
APP_NAME = "ぴかぴか Disk-format"
SELF = os.path.abspath(__file__)
DF_HOME = os.path.join(os.path.expanduser("~"), ".Cute-Management-Office", "Disk-format")
ENG = os.path.join(DF_HOME, "engine", "disk_format.sh")
CONF = os.path.join(DF_HOME, "settings.conf")

# 🔧 中に 入れた エンジン (bash)・merge で 入るよ (src から 直接 動かす 時は 横の disk_format.sh)
ENGINE = r"""#!/usr/bin/env bash
# ==============================================================================
# 💾 ぴかぴか Disk-format  Ver.21.0  エンジン  (ODAME × Claude 共同制作)
#
#   ・[Ver.21.0] GTK の 画面 (Disk-format.py) から 呼ばれる エンジンに なったよ
#       --list                 選べる ディスクの 一覧を 出す (GTK の 画面 用・sudo は 使わない)
#       --gtk-mode 番号 --device /dev/sdX   その 作業 だけ する (1 作る / 2 消す / 3 MBR⇔GPT / 4 守り神 / 5 大きさ)
#   ・[Ver.21.0] 最後の 確認は yes の 入力を やめて、ログインの パスワードに したよ
#       パスワードは GTK の 画面の 中で 確かめて すぐ 忘れるよ (ファイル・ログ・引数には 出さない)
#
#   ・このファイル1つだけで動くよ (Nemo右クリック統合や core_lib.sh は いらないよ)
#   ・足りない道具 (parted / gdisk / mkfs 各種 / exfatprogs …) は、自動でインストールするよ
#   ・ダブルクリックで起動できるよ (ターミナルは開かないで、ダイアログだけで動くよ)
#   ・[Ver.20.3] 作業中は「レベルゲージ (%)」で、どこまで進んだか見えるよ
#
#   ★ はじめの準備 (1回だけ) ★
#     ① ファイルを右クリック → 「プロパティ」→「アクセス権」→「プログラムとして実行を許可する」
#     ② ダブルクリックで「実行」が選べない時は、次のどちらか
#          ・Nemo の 編集 → 設定 → 動作 → 「実行可能なテキストファイル」を「実行する」に
#          ・ターミナルで   bash Disk-format.sh --make-launcher
#            → 同じフォルダーに「Disk-format.desktop」(起動ボタン) と、
#              スタートメニューの項目を作るよ。これをダブルクリックすると、ターミナルなしで開くよ
#
#   ★ できること ★
#     🧩 パーティション作成＋フォーマット (FAT32 / NTFS / exFAT / ext4 / btrfs / xfs / f2fs / JFS / ReiserFS / swap)
#     🧹 このディスクをすべて消去する (保存領域 casper-rw / writable ごと、まるごと消すよ)
#     ↔️ パーティションの大きさを変える (Ver.20・データはそのまま・終わりの位置だけ動かすよ)
#     🔁 MBR ⇔ GPT 変換
#     🛡️ 守り神: exFAT をチェックして直す (データはそのまま)
#     ・システムが使っているディスクは、一覧に出さないよ (うっかり防止)
#     ・消す前の最終確認は、ログインのパスワードが合った時だけ進むよ (Ver.21.0)
#
#   オプション:  --make-launcher   起動ボタン (.desktop) を作る
#               --device /dev/sdX  はじめから このディスクを えらんだ 状態で 開く (Cute File Manager の My-PC から 使うよ)
# ==============================================================================
export PATH="$PATH:/usr/sbin:/sbin"

# 🈁 日本語ロケールが入っている時だけ使うよ
if locale -a 2>/dev/null | grep -qiE '^ja_JP\.utf-?8$'; then
    export LC_ALL=ja_JP.UTF-8 LANG=ja_JP.UTF-8
else
    export LC_ALL=C.UTF-8 LANG=C.UTF-8
fi

SELF="$(readlink -f "$0")"

# 🚀 起動ボタン (.desktop) を作る (--make-launcher)
if [ "${1:-}" = "--make-launcher" ]; then
    _body="[Desktop Entry]
Type=Application
Version=1.0
Name=Disk-format
Name[ja]=ぴかぴか Disk-format 💾
Comment=ディスクのパーティション作成・フォーマット・消去
Exec=${CUTE_FM_CMD:-bash \"${SELF}\"}
Path=${CUTE_FM_DIR:-$(dirname "$SELF")}
Icon=drive-harddisk
Terminal=false
StartupNotify=true
Categories=Utility;System;
Keywords=format;disk;usb;フォーマット;
X-Disk-Format=1"
    _here="${CUTE_FM_DIR:-$(dirname "$SELF")}"
    # 📂 [Ver.20.1] Nemo の スクリプトの 場所には 置かない (右クリックに 出ちゃうから)
    _dirs=("$_here" "${HOME}/.local/share/applications")
    # 🚫 [Ver.20.2] Nemo の スクリプトの 場所に 置いた 時は、ショートカットを 作らないよ (Nemo の 右クリックで 動くため)
    case "$_here/" in "${HOME}/.local/share/nemo/scripts/"*)
        echo "🚫 Nemo の スクリプトの 場所に あるので、起動ボタン (ショートカット) は 作らないよ"; exit 0 ;; esac
    for _d in "${_dirs[@]}"; do
        mkdir -p "$_d" 2>/dev/null || continue
        printf '%s\n' "$_body" > "${_d}/Disk-format.desktop" && chmod +x "${_d}/Disk-format.desktop"
        gio set "${_d}/Disk-format.desktop" metadata::trusted true >/dev/null 2>&1 || true
        echo "✅ 起動ボタンを作ったよ: ${_d}/Disk-format.desktop"
    done
    exit 0
fi

# 🎨 色 (ターミナルで動かした時と、結果の記録用)
PASTEL_PINK=$'\033[38;5;218m'; PASTEL_ROSE=$'\033[38;5;206m'; PASTEL_LAVENDER=$'\033[38;5;147m'
PASTEL_CYAN=$'\033[38;5;159m'; PASTEL_MINT=$'\033[38;5;121m'; PASTEL_YELLOW=$'\033[38;5;229m'
PASTEL_PEACH=$'\033[38;5;217m'; PASTEL_BLUE=$'\033[38;5;153m'; GOLD=$'\033[38;5;220m'
RED=$'\033[38;5;203m'; NC=$'\033[0m'

TITLE="💾 ぴかぴか Disk-format (Ver.21.0)"
# 🎯 [Ver.20] --device /dev/sdX … はじめから そのディスクを えらぶ (1 回目 だけ)
PRESET_DEV=""; GTK_MODE=""; DF_LIST=0
# 🧷 [Ver.21.0] GTK の 画面から 来る 引数
while [ $# -gt 0 ]; do
    case "$1" in
        --device)   [ -b "${2:-}" ] && PRESET_DEV="$2"; shift 2 || shift ;;
        --gtk-mode) [[ "${2:-}" =~ ^[1-5]$ ]] && GTK_MODE="$2"; shift 2 || shift ;;
        --list)     DF_LIST=1; shift ;;
        *)          shift ;;
    esac
done
REAL_USER="${SUDO_USER:-$(id -un)}"
REAL_HOME="$(getent passwd "$REAL_USER" 2>/dev/null | cut -d: -f6)"; REAL_HOME="${REAL_HOME:-$HOME}"

# 🧹 作業場所 ＆ お掃除
if [ "$DF_LIST" = 1 ]; then WORKDIR=""; else WORKDIR="$(mktemp -d /tmp/odame_diskformat_XXXXXX)" || exit 1; fi
KEEPER_PID=""
CLEANED=0
cleanup_and_exit() {
    local rc="${1:-0}"
    [ "$CLEANED" = "1" ] && exit "$rc"
    CLEANED=1
    [ -n "$KEEPER_PID" ] && kill "$KEEPER_PID" 2>/dev/null
    sync
    [ -n "$WORKDIR" ] && rm -rf "${WORKDIR:?}" 2>/dev/null
    exit "$rc"
}
trap 'cleanup_and_exit 130' INT TERM HUP
trap 'cleanup_and_exit $?' EXIT

# 🖥️ 画面が無いと、ダイアログが出せないよ
if [ "$DF_LIST" != 1 ] && [ -z "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
    echo "画面 (デスクトップ) が見つからないので、動かせないよ。デスクトップのターミナルで動かしてね" >&2
    exit 1
fi

# 📦 ダイアログの道具 (zenity) が無い時だけ、先に入れるよ (自動)
if [ "$DF_LIST" != 1 ] && ! command -v zenity >/dev/null 2>&1; then
    echo "📦 ダイアログの道具 (zenity) を入れるよ..."
    if [ "$(id -u)" -eq 0 ]; then
        apt-get update -qq; DEBIAN_FRONTEND=noninteractive apt-get install -y zenity
    elif [ -t 0 ]; then
        sudo apt-get update -qq; sudo DEBIAN_FRONTEND=noninteractive apt-get install -y zenity
    elif command -v pkexec >/dev/null 2>&1; then
        pkexec env DEBIAN_FRONTEND=noninteractive bash -c 'apt-get update -qq; apt-get install -y zenity'
    fi
    command -v zenity >/dev/null 2>&1 || {
        command -v notify-send >/dev/null 2>&1 && notify-send "Disk-format" "zenity を入れられなかったよ。ターミナルで  sudo apt install zenity  をしてね"
        echo "zenity を入れられなかったよ: sudo apt install zenity" >&2
        exit 1
    }
fi

# ------------------------------------------------------------------------------
# 🔑 sudo の準備
#   順番: ① もう sudo が通っている → ② ログインの鍵束 (secret-tool) → ③ 聞く (ターミナル / ダイアログ)
#   パスワードは sudo を通す時に1回だけ使って、すぐ忘れるよ。長い作業でも切れないように見守り係が延長するよ
# ------------------------------------------------------------------------------
sudo_keepalive() {
    [ -n "$KEEPER_PID" ] && kill -0 "$KEEPER_PID" 2>/dev/null && return 0
    ( while kill -0 "$$" 2>/dev/null; do sudo -n -v 2>/dev/null; sleep 50; done ) >/dev/null 2>&1 &
    KEEPER_PID=$!
}
sudo_unlock() {
    [ "$(id -u)" -eq 0 ] && return 0
    if sudo -n true 2>/dev/null; then sudo_keepalive; return 0; fi
    local _pw="" _try
    command -v secret-tool >/dev/null 2>&1 && _pw="$(secret-tool lookup service cute-sudo-password user "$REAL_USER" 2>/dev/null || true)"
    [ -n "$_pw" ] && printf '%s\n' "$_pw" | sudo -S -p '' -v >/dev/null 2>&1
    _pw=""
    if ! sudo -n true 2>/dev/null; then
        if [ -t 0 ]; then
            sudo -v
        else
            for _try in 1 2 3; do
                _pw="$(zenity --entry --hide-text --width=480 --title="🔐 パスワード" \
                    --text="ディスクを操作するために、ログインのパスワードを入れてね" 2>/dev/null)" || break
                if printf '%s\n' "$_pw" | sudo -S -p '' -v >/dev/null 2>&1; then break; fi
                zenity --warning --no-markup --text="パスワードがちがうみたい…" 2>/dev/null || true
            done
            _pw=""
        fi
    fi
    sudo -n true 2>/dev/null && sudo_keepalive
    return 0
}
run_sudo() {
    sudo -n true 2>/dev/null || sudo_unlock
    if sudo -n true 2>/dev/null; then sudo -n "$@"; else sudo "$@"; fi
}

# 💾 ディスク判定の部品
odame_dev_field() {
    lsblk -dno "$2" "$1" 2>/dev/null | head -n 1 | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//'
}

odame_parent_disks() {
    local src="$1"
    src="${src%%\[*}"                 # btrfs の /dev/sda2[/@] の [/@] を外す
    [ -b "$src" ] || return 0
    lsblk -snlpo NAME,TYPE "$src" 2>/dev/null | awk '$2 == "disk" { print $1 }'
}

odame_system_disks() {
    local mp src
    {
        for mp in / /boot /boot/efi /home /usr /var; do
            src="$(findmnt -no SOURCE "$mp" 2>/dev/null | head -n 1)"
            [ -n "$src" ] && odame_parent_disks "$src"
        done
        awk 'NR > 1 && $1 ~ /^\/dev\// { print $1 }' /proc/swaps 2>/dev/null | while read -r src; do
            odame_parent_disks "$src"
        done
    } | sort -u
}

odame_swapoff_dev() {
    local part
    while read -r part; do
        [ -n "$part" ] || continue
        if awk 'NR > 1 { print $1 }' /proc/swaps 2>/dev/null | grep -qxF "$part"; then
            run_sudo swapoff "$part" >/dev/null 2>&1 || true
        fi
    done < <(lsblk -lnpo NAME "$1" 2>/dev/null)
}

# 📋 [Ver.21.0] --list … GTK の 画面 用の 一覧 (タブ 区切り・sudo は 使わない)
#   ok   デバイス  usb|internal  大きさ  名前
#   lock デバイス  -             大きさ  名前   (いま 動いて いる システムの ディスク)
if [ "$DF_LIST" = 1 ]; then
    mapfile -t _sys < <(odame_system_disks)
    while read -r d; do
        [[ -n "$d" ]] || continue
        [[ "$(basename "$d")" =~ ^(loop|sr|zram|ram|fd) ]] && continue
        [[ "$(odame_dev_field "$d" TYPE)" == "disk" ]] || continue
        _size="$(odame_dev_field "$d" SIZE)"; _model="$(odame_dev_field "$d" MODEL)"; _model="${_model//$'\t'/ }"
        if printf '%s\n' "${_sys[@]}" | grep -qxF "$d"; then
            printf 'lock\t%s\t-\t%s\t%s\n' "$d" "$_size" "$_model"; continue
        fi
        _tran="$(odame_dev_field "$d" TRAN)"; _rm="$(odame_dev_field "$d" RM)"
        if [[ "$_tran" == "usb" || "$_rm" == "1" ]]; then _k=usb; else _k=internal; fi
        printf 'ok\t%s\t%s\t%s\t%s\n' "$d" "$_k" "$_size" "$_model"
    done < <(lsblk -dnpo NAME 2>/dev/null)
    exit 0
fi

sudo_unlock
if [ "$(id -u)" -ne 0 ] && ! sudo -n true 2>/dev/null; then
    zenity --error --no-markup --width=440 --title="$TITLE" --text="パスワードが通らなかったので、終了するね" 2>/dev/null
    exit 1
fi

# 特権実行(sudo -n は stdin を壊さない。キャッシュ切れの時だけ core_lib の run_sudo にフォールバック)
priv() {
    if [ "$(id -u)" -eq 0 ]; then "$@"
    elif sudo -n true 2>/dev/null; then sudo -n "$@"
    else run_sudo "$@"; fi
}

# ------------------------------------------------------------------------------
# ⏳ [Ver.20.3] 作業を動かして、そのあいだ「レベルゲージ (%)」を出すよ
#   使い方: run_op "タイトル" 関数 引数…   (作業の文字は OP_OUT に入るよ)
#   作業の中では  gauge 今の% [次の区切りの%]  で目盛りを進めるよ
#     ・次の区切りを書いておくと、長い作業の間も、その手前まで少しずつ進むよ (止まって見えないように)
#     ・目盛りは戻らないよ。終わったら 100% になるよ
#   ※ 作業そのものは、この道具と同じところで動かすよ (管理者の許可が切れないように)
# ------------------------------------------------------------------------------
OP_OUT=""; OP_PCT=""
gauge() { [ -n "$OP_PCT" ] && printf '%s %s\n' "$1" "${2:-$1}" > "$OP_PCT"; return 0; }
run_op() {
    local title="$1" rc zpid flag
    shift
    OP_OUT="$WORKDIR/op.txt"; : > "$OP_OUT"
    OP_PCT="$WORKDIR/op.pct"; echo "0 5" > "$OP_PCT"
    flag="$WORKDIR/op.running"; : > "$flag"
    ( shown=0; t0=$(date +%s); tick=0
      while [ -f "$flag" ]; do
          read -r now ceil < "$OP_PCT" 2>/dev/null
          [[ "$now" =~ ^[0-9]+$ ]] || now=$shown
          [[ "$ceil" =~ ^[0-9]+$ ]] || ceil=$now
          (( now > shown )) && shown=$now
          tick=$(( tick + 1 ))
          if (( tick % 4 == 0 && shown < ceil - 1 )); then shown=$(( shown + 1 )); fi    # 長い作業の間は、少しずつ
          (( shown > 99 )) && shown=99
          l="$(sed -e 's/\x1b\[[0-9;]*m//g' "$OP_OUT" 2>/dev/null | tr '\r\b' '\n\n' | grep -v '^[[:space:]]*$' | tail -n 1)"
          el=$(( $(date +%s) - t0 ))
          echo "$shown"
          echo "# ${shown}%  (${el}秒)   ${l:-はじめているよ…}"
          sleep 0.5
      done; echo 100; echo "# 100%  おわったよ" ) \
        | zenity --progress --percentage=0 --auto-close --no-cancel --no-markup --width=620 --title="$title" --text="はじめているよ…" 2>/dev/null &
    zpid=$!
    "$@" >> "$OP_OUT" 2>&1
    rc=$?
    rm -f "$flag"
    wait "$zpid" 2>/dev/null
    OP_PCT=""
    cat "$OP_OUT"            # エラーの時のログ用に、記録にも残すよ
    return "$rc"
}

# 🎉 結果の画面
show_op_result() {
    local rc="$1" dev="$2" title
    {
        sed -e 's/\x1b\[[0-9;]*m//g' "$OP_OUT"
        echo
        echo "──── いまのディスク ────"
        lsblk -o NAME,SIZE,FSTYPE,LABEL "$dev" 2>/dev/null
    } > "$WORKDIR/result.txt"
    if [ "$rc" = 0 ]; then title="🌟 すべての作業がバッチリ完了したよ！"; else title="❌ うまくいかなかったよ"; fi
    zenity --text-info --no-markup --width=640 --height=480 --title="$title" --filename="$WORKDIR/result.txt" \
        --ok-label="$( [ -n "$GTK_MODE" ] && echo "とじる" || echo "最初の画面へ")" 2>/dev/null || true
}

# ------------------------------------------------------------------------------
# 📦 必要な道具の確認 ＆ 自動インストール (聞かずに、進み具合の画面を出しながら入れるよ)
#   ・かならず要る道具が無い時は、毎回入れるよ
#   ・btrfs / xfs / f2fs / jfs / reiserfs の道具は、はじめの1回だけ入れてみるよ (配られていない版もあるため)
# ------------------------------------------------------------------------------
core_tools=(lsblk parted sfdisk sgdisk partprobe partx blkid wipefs blockdev udevadm
            mkfs.vfat mkfs.ntfs mkfs.exfat mkfs.ext4 mkswap fsck.exfat
            resize2fs e2fsck ntfsresize fatresize)      # ↔️ [Ver.20] 大きさを 変える 道具
extra_tools=(mkfs.btrfs mkfs.xfs mkfs.f2fs mkfs.jfs mkfs.reiserfs)
TOOLS_MARK="${REAL_HOME}/.Cute-Management-Office/Disk-format/tools_tried"   # 🏠 [Ver.20.2] 管理室に まとめたよ
# 🚚 前の 場所 (~/.config/cute-disk-format) から 引っ越すよ
if [ -f "${REAL_HOME}/.config/cute-disk-format/tools_tried" ] && [ ! -f "$TOOLS_MARK" ]; then
    mkdir -p "$(dirname "$TOOLS_MARK")" 2>/dev/null && mv -f "${REAL_HOME}/.config/cute-disk-format/tools_tried" "$TOOLS_MARK" 2>/dev/null
    rmdir "${REAL_HOME}/.config/cute-disk-format" 2>/dev/null
    chown -R "$REAL_USER:" "${REAL_HOME}/.Cute-Management-Office" 2>/dev/null || true
fi
needs_install=0
for tool in "${core_tools[@]}"; do
    command -v "$tool" >/dev/null 2>&1 || { needs_install=1; break; }
done
if [ ! -f "$TOOLS_MARK" ]; then
    for tool in "${extra_tools[@]}"; do
        command -v "$tool" >/dev/null 2>&1 || { needs_install=1; break; }
    done
fi
install_tools() {
    echo "🔍 足りない道具をインストールするね"
    gauge 5 30
    priv apt-get -o DPkg::Lock::Timeout=180 update -qq || true
    gauge 30 45
    # 配られていない道具 (Mint 22 の reiserfsprogs など) があると、ほかも入らなくなるので、あるものだけ入れるよ
    local -a avail=()
    local pkg
    for pkg in parted gdisk fdisk util-linux dosfstools ntfs-3g exfatprogs e2fsprogs fatresize \
               btrfs-progs xfsprogs f2fs-tools jfsutils reiserfsprogs; do
        apt-cache show "$pkg" >/dev/null 2>&1 && avail+=("$pkg")
    done
    gauge 45 95
    priv env DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=180 install -y "${avail[@]}" || true
    gauge 100
    mkdir -p "$(dirname "$TOOLS_MARK")" 2>/dev/null && : > "$TOOLS_MARK"
    chown -R "$REAL_USER:" "$(dirname "$TOOLS_MARK")" 2>/dev/null || true
    echo "✨ 道具箱の準備が完了したよ！"
}
if (( needs_install )); then
    run_op "📦 足りない道具を自動で入れているよ" install_tools
fi
missing=""
for tool in "${core_tools[@]}"; do
    command -v "$tool" >/dev/null 2>&1 || missing+="  ${tool}"$'\n'
done
if [[ -n "$missing" ]]; then
    zenity --error --no-markup --width=520 --title="$TITLE" \
        --text="どうしても入らなかった道具があるよ (ネットにつながっているか確かめてね):
${missing}" 2>/dev/null || true
    exit 1
fi

# ------------------------------------------------------------------------------
# 🛡️ 守り神 (exFAT)
#   ・「使用中」の印 … exFAT の頭の 106 バイト目の 0x02。取り出しをせずに抜くと残るよ
#   ・fsck.exfat の答え: 0 = きれい / 1 = 直した / それ以外 = 直しきれなかった・調べられなかった
# ------------------------------------------------------------------------------
exfat_dirty() {   # 使用中の印が残っていたら 0
    local b
    b="$(priv dd if="$1" bs=1 skip=106 count=1 status=none 2>/dev/null | od -An -tu1 | tr -d ' ')"
    [[ -n "$b" ]] && (( (b & 2) != 0 ))
}

mamorigami_check() {   # 使い方: mamorigami_check <パーティション> [check=見るだけ / fix=直す]
    local dev="$1" mode="${2:-fix}" rc out
    if ! command -v fsck.exfat >/dev/null 2>&1; then
        echo -e "  ${RED}❌ 🛡️ 守り神: exFAT を調べる道具 (fsck.exfat) が無いよ。exfatprogs を入れてね${NC}"
        return 8
    fi
    if exfat_dirty "$dev"; then
        echo -e "  ${PASTEL_PEACH}🛡️ 守り神: ${dev} に「使用中」の印が残っているよ (取り出しをせずに抜いた跡かも)${NC}"
    fi
    if [[ "$mode" == check ]]; then
        out="$(priv fsck.exfat -n "$dev" 2>&1)"; rc=$?
    else
        out="$(priv fsck.exfat -y "$dev" 2>&1)"; rc=$?
    fi
    case "$rc" in
        0) echo -e "  ${PASTEL_MINT}🛡️ 守り神: ${dev} はきれいだよ ✨${NC}" ;;
        1) echo -e "  ${PASTEL_MINT}🛡️ 守り神: ${dev} の傷を直したよ 🩹${NC}" ;;
        *) echo -e "  ${RED}❌ 🛡️ 守り神: ${dev} を直しきれなかったよ (答え: ${rc})。大事なデータは早めにコピーしてね${NC}"
           printf '%s\n' "$out" | tail -n 8 | sed 's/^/     /' ;;
    esac
    (( rc <= 1 ))
}

# /dev/sdb + 1 -> /dev/sdb1 ,  /dev/loop0 + 1 -> /dev/loop0p1 (nvme等も対応)
part_path() {
    if [[ "$1" =~ [0-9]$ ]]; then echo "${1}p${2}"; else echo "${1}${2}"; fi
}

# デバイスの全パーティションをアンマウント(ビジーな時は -l で強制) + スワップも止める
unmount_all() {
    local part
    odame_swapoff_dev "$1"
    while read -r part; do
        [[ -n "$part" ]] || continue
        priv umount "$part" >/dev/null 2>&1 || priv umount -l "$part" >/dev/null 2>&1 || true
    done < <(lsblk -lnpo NAME "$1" 2>/dev/null | tail -n +2)
}

# パーティションのデバイスファイルが現れるまで待つ
wait_for_block() {
    local _n
    for _n in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
        [[ -b "$1" ]] && return 0
        priv udevadm settle >/dev/null 2>&1 || true
        sleep 1
    done
    return 1
}

# 🧯 [Ver.18] デスクトップの自動マウントに邪魔されないための部品
#   新しいパーティションの中に、前の中身 (昔の ext4 / NTFS など) の署名が残っていると、
#   デスクトップがそれを見つけて勝手にマウントしてしまい、mkfs が「使用中」で失敗することがあったよ
#   (最初に1回だけアンマウントしても、パーティションを作ったあとに、また自動マウントされるため)
#   使い方: release_part <パーティション>   … マウントとスワップを外す (何回かくり返すよ)
release_part() {
    local part="$1" _n
    for _n in 1 2 3; do
        findmnt -rn -S "$part" >/dev/null 2>&1 || break
        priv umount "$part" >/dev/null 2>&1 || priv umount -l "$part" >/dev/null 2>&1 || true
        sleep 1
    done
    odame_swapoff_dev "$part"
    return 0
}

# 💥 [Ver.19] ディスクを、パーティション表ごと本当に消す (「すべて消去」と「フォーマット」の最初で共通)
#   casper-rw / writable などの保存領域 (ext4) や、DD で書いた ISO の中身があると、
#   wipefs と sgdisk だけでは、パーティションが残って見えることがあったよ
#   → 中の各パーティションの先頭をゼロで消す / ディスクの先頭・最後もゼロで消す /
#     カーネルの持っているパーティションの記録も消して読み直す / 3回までやり直す
#   戻り値: 0 = パーティションが無くなった / 1 = まだ残っている
hard_wipe_disk() {
    local dev="$1" part total_mb _t left bytes
    bytes="$(lsblk -bdno SIZE "$dev" 2>/dev/null | tr -d ' ' | head -n 1)"
    [[ "$bytes" =~ ^[0-9]+$ ]] || bytes=0
    total_mb=$(( bytes / 1048576 ))
    for _t in 1 2 3; do
        unmount_all "$dev"
        # ① 中のパーティション (論理・保存領域も) を、番号の大きい方から: 署名を消して、先頭 8MiB をゼロに
        while read -r part; do
            [[ -n "$part" ]] || continue
            priv wipefs -a -f "$part" >/dev/null 2>&1 || true
            priv dd if=/dev/zero of="$part" bs=1M count=8 conv=notrunc status=none >/dev/null 2>&1 || true
        done < <(lsblk -lnpo NAME,TYPE "$dev" 2>/dev/null | awk '$2=="part"{print $1}' | sort -r)
        # ② ディスク本体: 署名 → 先頭 8MiB (MBR・GPT・ISO の頭) → 最後 16MiB (GPT の控え) → GPT/MBR
        priv wipefs -a -f "$dev" >/dev/null 2>&1 || true
        priv dd if=/dev/zero of="$dev" bs=1M count=8 conv=notrunc status=none >/dev/null 2>&1 || true
        if (( total_mb > 32 )); then
            priv dd if=/dev/zero of="$dev" bs=1M seek=$(( total_mb - 8 )) count=16 conv=notrunc status=none >/dev/null 2>&1 || true
        fi
        priv sgdisk -Z "$dev" >/dev/null 2>&1 || true
        sync
        # ③ カーネルの記録を消して、読み直す
        priv partx -d --nr 1-128 "$dev" >/dev/null 2>&1 || true
        priv blockdev --rereadpt "$dev" >/dev/null 2>&1 || true
        priv partprobe "$dev" >/dev/null 2>&1 || true
        priv udevadm settle >/dev/null 2>&1 || true
        sleep 1
        left="$(lsblk -lnpo NAME,TYPE "$dev" 2>/dev/null | awk '$2=="part"' | wc -l)"
        (( left == 0 )) && return 0
        echo -e "  ${PASTEL_PEACH}⚠️ ${dev}: パーティションが ${left} 個まだ見えているよ (${_t}回目)。もう一度消すね...${NC}"
        sleep 2
    done
    return 1
}

# 🔨 [Ver.18] mkfs を動かす (失敗したら、原因の行を画面とログに残して、最大3回やり直すよ)
#   前は mkfs の出力を捨てていたので、失敗しても理由が分からなかったよ
#   使い方: run_mkfs <パーティション> <ラベル (空でもOK)>   (build_mkfs_cmd を先に呼んでおくこと)
run_mkfs() {
    local part="$1" label="${2:-}" try out rc=1
    if ! command -v "${MKFS_CMD[0]}" >/dev/null 2>&1; then
        echo -e "  ${RED}❌ ${part}: この形式の道具 (${MKFS_CMD[0]}) が入っていないよ。apt でパッケージを入れてね${NC}"
        return 1
    fi
    for try in 1 2 3; do
        release_part "$part"
        priv udevadm settle >/dev/null 2>&1 || true
        if [[ -n "$label" ]]; then
            out="$(priv "${MKFS_CMD[@]}" "$LABEL_FLAG" "$label" "$part" 2>&1)"; rc=$?
        else
            out="$(priv "${MKFS_CMD[@]}" "$part" 2>&1)"; rc=$?
        fi
        (( rc == 0 )) && return 0
        echo -e "  ${PASTEL_PEACH}⚠️ ${part}: フォーマットに失敗 (${try}回目 / 終了コード ${rc})${NC}"
        printf '%s\n' "$out" | tail -n 4 | sed 's/^/     /'
        priv wipefs -a "$part" >/dev/null 2>&1 || true
        sleep 2
    done
    return 1
}

# 👤 [Ver.17] フォーマットしたパーティションの「いちばん上のフォルダー」を、ユーザー (自分) のものにするよ
#   mkfs の直後は、いちばん上のフォルダーの持ち主が root になっていて、ふつうのユーザーは書き込めないよ。
#   ・持ち主の仕組みがある形式 (ext4 / btrfs / xfs / f2fs / jfs / reiserfs) だけが対象だよ
#   ・FAT32 / NTFS / exFAT は、マウントする時に持ち主が決まるので、何もしないよ (スワップ・しない も何もしないよ)
#   ・変えるのは、いちばん上のフォルダー 1つだけ (chown -R はしないよ)。lost+found などは root のままだよ
#   ・もうデスクトップが自動でマウントしていたら、そこをそのまま使うよ。されていなければ、一時的にマウントして、すぐ外すよ
#   使い方: give_user_ownership <パーティション> <形式>   (戻り値 0 = 成功か対象外 / 1 = 変えられなかった)
give_user_ownership() {
    local part="$1" fs="$2" me="${REAL_USER:-$USER}" grp mp tmp="" mounted=0 rc=0
    case "$fs" in
        ext4|btrfs|xfs|f2fs|jfs|reiserfs) ;;
        *) return 0 ;;
    esac
    grp="$(id -gn "$me" 2>/dev/null)"
    [[ -n "$grp" ]] || return 1

    mp="$(findmnt -rn -S "$part" -o TARGET 2>/dev/null | head -n 1)"
    if [[ -z "$mp" ]]; then
        tmp="$WORKDIR/own_$(basename "$part")"
        mkdir -p "$tmp" || return 1
        if ! priv mount "$part" "$tmp" >/dev/null 2>&1; then
            rmdir "$tmp" 2>/dev/null || true
            return 1
        fi
        mp="$tmp"; mounted=1
    fi

    priv chown "${me}:${grp}" "$mp" >/dev/null 2>&1 || rc=1
    sync
    if (( mounted )); then
        priv umount "$tmp" >/dev/null 2>&1 || priv umount -l "$tmp" >/dev/null 2>&1 || rc=1
        rmdir "$tmp" 2>/dev/null || true
    fi
    if (( rc == 0 )); then
        echo -e "  ${PASTEL_MINT}👤 ${part}: 持ち主をユーザー (${me}) にしたよ${NC}"
    fi
    return "$rc"
}

# ------------------------------------------------------------------------------
# 📋 ディスクの一覧から1台選んでもらう (最初の画面)
#    戻り値: 0 = 選んだ(SEL_DEV) / 1 = おわる / 2 = 一覧を更新
# ------------------------------------------------------------------------------
SEL_DEV=""
SEL_IS_INTERNAL=0

pick_device() {
    local d name size tran model rm type pick locked=""
    # 🎯 [Ver.20] --device で 来た 時は、1 回目 だけ そのディスクを えらぶ (システムの ディスクは だめ)
    if [[ -n "$PRESET_DEV" ]]; then
        d="$PRESET_DEV"; PRESET_DEV=""
        if odame_system_disks | grep -qxF "$d"; then
            zenity --warning --no-markup --width=460 --title="$TITLE" \
                --text="🔒 ${d} は、いま動いているシステムが使っているので、えらべないよ" 2>/dev/null || true
        elif [[ "$(odame_dev_field "$d" TYPE)" == "disk" ]]; then
            SEL_DEV="$d"; SEL_IS_INTERNAL=0
            tran="$(odame_dev_field "$d" TRAN)"; rm="$(odame_dev_field "$d" RM)"
            if [[ "$tran" != "usb" && "$rm" != "1" ]]; then
                SEL_IS_INTERNAL=1
                zenity --question --no-markup --width=520 --title="⚠️ 本体ディスクだよ！" \
                    --ok-label="わかって選ぶ" --cancel-label="選び直す" \
                    --text="⚠️ ${d} は、パソコン本体のディスクだよ！
本当にこのディスクでいい？ (中身を消すと、元に戻せないよ)" 2>/dev/null || return 2
            fi
            return 0
        fi
    fi
    [ -n "$GTK_MODE" ] && return 1      # [Ver.21.0] GTK の 時は 一覧を 出さない (画面で 選び直してね)
    local -a rows=() sys_disks=()
    declare -gA DEV_KIND=()
    mapfile -t sys_disks < <(odame_system_disks)

    while read -r d; do
        [[ -n "$d" ]] || continue
        name="$(basename "$d")"
        [[ "$name" =~ ^(loop|sr|zram|ram|fd) ]] && continue
        type="$(odame_dev_field "$d" TYPE)"
        [[ "$type" == "disk" ]] || continue
        size="$(odame_dev_field "$d" SIZE)"; model="$(odame_dev_field "$d" MODEL)"
        if printf '%s\n' "${sys_disks[@]}" | grep -qxF "$d"; then
            locked+="  🔒 $d (${size}) ${model}"$'\n'
            continue
        fi
        tran="$(odame_dev_field "$d" TRAN)"; rm="$(odame_dev_field "$d" RM)"
        if [[ "$tran" == "usb" || "$rm" == "1" ]]; then
            rows+=("$d" "🍀 USB" "$d" "$size" "${model:-(名前なし)}"); DEV_KIND[$d]=usb
        else
            rows+=("$d" "💻 本体ディスク" "$d" "$size" "${model:-(名前なし)}"); DEV_KIND[$d]=internal
        fi
    done < <(lsblk -dnpo NAME 2>/dev/null)

    local text="フォーマットするディスクを選んでね。
💻 本体ディスク は、うっかり消さないように気をつけてね。USB を挿したら「🔄 更新」を押してね。"
    [[ -n "$locked" ]] && text+="

いま動いているシステムが使っているので、出していないディスク:
${locked}"
    (( ${#rows[@]} )) || text+="

(選べるディスクが見つからなかったよ)"

    pick="$(zenity --list --no-markup --title="$TITLE" --width=680 --height=440 --text="$text" \
        --column="DEV" --column="種類" --column="デバイス" --column="大きさ" --column="名前" \
        --hide-column=1 --print-column=1 --ok-label="えらぶ 🌸" --cancel-label="おわる" \
        --extra-button="🔄 更新" "${rows[@]}" 2>/dev/null)"
    local rc=$?
    [[ "$pick" == "🔄 更新" ]] && return 2
    [[ $rc -ne 0 || -z "$pick" ]] && return 1
    pick="${pick%%|*}"
    if [[ ! -b "$pick" ]]; then
        zenity --warning --no-markup --width=440 --title="$TITLE" --text="💧 そのディスクが見つからなくなったよ (抜いた？)" 2>/dev/null || true
        return 2
    fi
    SEL_DEV="$pick"
    SEL_IS_INTERNAL=0
    if [[ "${DEV_KIND[$pick]}" == internal ]]; then
        SEL_IS_INTERNAL=1
        zenity --question --no-markup --width=520 --title="⚠️ 本体ディスクだよ！" \
            --ok-label="わかって選ぶ" --cancel-label="選び直す" \
            --text="⚠️ ${pick} は、パソコン本体のディスクだよ！
本当にこのディスクでいい？ (中身を消すと、元に戻せないよ)" 2>/dev/null || return 2
    fi
    return 0
}

# ------------------------------------------------------------------------------
# 💫 ファイルシステムの選択 (選んだ結果は FS_TYPE に入るよ)
# ------------------------------------------------------------------------------
FS_TYPE=""
pick_filesystem() {
    local def="${1:-ext4}" k pick
    local -a opts=(
        fat32    "🎀 FAT32"     "いろんな機器で使えるけど、4GB以上のファイルは苦手"
        ntfs     "🪟 NTFS"      "Windowsで大活躍！"
        exfat    "🍎 exFAT"     "WindowsもMacも仲良し・大きなファイルもOK！"
        ext4     "🐧 ext4"      "Linux専用・バリバリ使う定番！"
        btrfs    "🌳 btrfs"     "Linux用・スナップショットが得意な新しめの形式"
        xfs      "📦 xfs"       "Linux用・大きなファイルや業務用途向け"
        f2fs     "⚡ f2fs"      "Linux用・SSD/USBメモリ向けに速い形式"
        jfs      "📀 JFS"       "Linux用・むかしからある形式"
        reiserfs "📼 ReiserFS"  "Linux用・今はあまり使われない古い形式"
        swap     "💤 スワップ"  "メモリの補助領域。ファイルは置けないよ"
        none     "⬜ しない"    "フォーマットしない (パーティションだけ作るよ)"
    )
    local -a rows=()
    for (( k = 0; k < ${#opts[@]}; k += 3 )); do
        rows+=("$([[ ${opts[k]} == "$def" ]] && echo TRUE || echo FALSE)" "${opts[k]}" "${opts[k+1]}" "${opts[k+2]}")
    done
    pick="$(zenity --list --radiolist --no-markup --title="$TITLE" --width=640 --height=520 \
        --text="${2:-}💫 ファイルシステム (形式) を選んでね" \
        --column="選ぶ" --column="KEY" --column="形式" --column="せつめい" \
        --hide-column=2 --print-column=2 --ok-label="これにする 🌸" --cancel-label="戻る" "${rows[@]}" 2>/dev/null)" || return 1
    [[ -n "$pick" ]] || return 1
    FS_TYPE="$pick"
    return 0
}

# fstype → mkfsコマンド一式(配列)と、ラベル指定オプションを組み立てるよ
declare -a MKFS_CMD=()
LABEL_FLAG=""
build_mkfs_cmd() {
    case "$1" in
        fat32)    MKFS_CMD=(mkfs.vfat -F32);        LABEL_FLAG="-n" ;;
        ntfs)     MKFS_CMD=(mkfs.ntfs -f);           LABEL_FLAG="-L" ;;
        exfat)    MKFS_CMD=(mkfs.exfat);             LABEL_FLAG="-n" ;;
        ext4)     MKFS_CMD=(mkfs.ext4 -F);           LABEL_FLAG="-L" ;;
        btrfs)    MKFS_CMD=(mkfs.btrfs -f);          LABEL_FLAG="-L" ;;
        xfs)      MKFS_CMD=(mkfs.xfs -f);            LABEL_FLAG="-L" ;;
        f2fs)     MKFS_CMD=(mkfs.f2fs -f -q);        LABEL_FLAG="-l" ;;
        jfs)      MKFS_CMD=(mkfs.jfs -q);            LABEL_FLAG="-L" ;;
        reiserfs) MKFS_CMD=(mkfs.reiserfs -f -q);    LABEL_FLAG="-l" ;;
        swap)     MKFS_CMD=(mkswap -f);              LABEL_FLAG="-L" ;;
        none)     MKFS_CMD=();                       LABEL_FLAG="" ;;
    esac
}

# fstype → パーティションの種類コード(MBRは16進2桁 / GPTはsgdiskの4桁ショートコード)
mbr_type_code() {
    case "$1" in
        fat32) echo "0c" ;;
        ntfs|exfat) echo "07" ;;
        swap) echo "82" ;;
        *) echo "83" ;;
    esac
}
gpt_type_code() {
    case "$1" in
        fat32|ntfs|exfat) echo "0700" ;;
        swap) echo "8200" ;;
        *) echo "8300" ;;
    esac
}

# 🔥 最終確認 [Ver.21.0] (ご本人「yes で 書き込み なんだけど パスワードに して」)
#   ログインの パスワードが 合った 時 だけ 0
#   ・GTK の 画面 (Disk-format.py --confirm) が 聞いて、その 中で 確かめて すぐ 忘れるよ
#   ・このエンジンには パスワードは 来ないよ (答えは 0 か 1 だけ)
#   ・GTK が 無い 時 だけ zenity で 聞いて、パイプで sudo に 渡して 確かめるよ
confirm_yes() {
    local ok=1 _pw _try
    if [ -n "${CUTE_DF_GTK:-}" ] && [ -f "$CUTE_DF_GTK" ] && command -v python3 >/dev/null 2>&1; then
        python3 "$CUTE_DF_GTK" --confirm "$1" </dev/null && ok=0
    elif [ "$(id -u)" -ne 0 ] && zenity --question --no-markup --width=560 --title="🔥 最終確認" \
            --ok-label="パスワードを 入れる" --cancel-label="やめる" --text="$1" 2>/dev/null; then
        for _try in 1 2 3; do
            _pw="$(zenity --password --title="🔥 最終確認: ログインの パスワード" 2>/dev/null)" || break
            if printf '%s\n' "$_pw" | sudo -k -S -p '' -v >/dev/null 2>&1; then ok=0; break; fi
            zenity --warning --no-markup --text="パスワードがちがうみたい…" 2>/dev/null || true
        done
        _pw=""
    fi
    [ "$ok" = 0 ] && return 0
    zenity --info --no-markup --width=420 --title="$TITLE" --text="🍵 よかった、安全のためキャンセルしたよ！$( [ -n "$GTK_MODE" ] || echo 最初の画面に戻るね。)" 2>/dev/null || true
    return 1
}

# ==============================================================================
# 🧩 パーティション作成 ＆ フォーマット
#   ui_partition_format … ダイアログで予定を決める → 最終確認 → exec_partition_format
#   exec_partition_format … 実際に作る (前の版と同じ手順だよ)
# ==============================================================================
part_type=""; max_parts=0; total_mib=0; remain_gib=0; part_count=0
declare -a PLAN_SIZE=() PLAN_FS=() PLAN_LABEL=()

plan_text() {   # いまの予定を文字にするよ (仮決定のぶん ＋ 今回ぶん)
    local q out=""
    for (( q = 1; q < $1; q++ )); do
        out+="  パーティション${q} : ${PLAN_SIZE[q]}GB / ${PLAN_FS[q]} (ラベル: ${PLAN_LABEL[q]:-なし})"$'\n'
    done
    printf '%s' "$out"
}

ui_partition_format() {
    local target_dev="$1" scheme total_bytes total_gib partnum size_gib fs_for_this label_this
    PLAN_SIZE=(); PLAN_FS=(); PLAN_LABEL=()

    scheme="$(zenity --list --radiolist --no-markup --title="$TITLE" --width=560 --height=280 \
        --text="📐 パーティションの形式を選んでね (${target_dev})" \
        --column="選ぶ" --column="KEY" --column="形式" --column="せつめい" --hide-column=2 --print-column=2 \
        FALSE msdos "🕰️ MBR" "パーティションは最大4つまで・古い機器向け" \
        TRUE  gpt   "🚀 GPT" "今どきのパソコン・大容量向け！" \
        --ok-label="これにする 🌸" --cancel-label="戻る" 2>/dev/null)" || return 1
    case "$scheme" in
        msdos) part_type="msdos"; max_parts=4 ;;
        gpt)   part_type="gpt";   max_parts=32 ;;
        *) return 1 ;;
    esac

    total_bytes="$(lsblk -bdno SIZE "$target_dev" 2>/dev/null | tr -d ' ')"
    [[ "$total_bytes" =~ ^[0-9]+$ ]] || total_bytes=0
    total_mib=$(( total_bytes / 1048576 ))
    total_gib=$(( (total_mib - 2) / 1024 ))          # 先頭と末尾(GPTの控え)の 1MiB ずつを引いておくよ
    if (( total_gib < 1 )); then
        zenity --error --no-markup --width=440 --title="$TITLE" --text="💧 このディスクは小さすぎて、GB単位で切り分けられないよ" 2>/dev/null || true
        return 1
    fi

    remain_gib=$total_gib
    partnum=1
    while (( partnum <= max_parts )); do
        # ① 大きさ (スライダー)
        if (( remain_gib >= 2 )); then
            size_gib="$(zenity --scale --title="$TITLE" --width=560 \
                --text="🧩 パーティション ${partnum} の大きさ (GB) を決めてね
$(plan_text "$partnum")残り: ${remain_gib} GB  (いちばん右 = 残り全部)" \
                --min-value=1 --max-value="$remain_gib" --value="$remain_gib" --step=1 2>/dev/null)" || {
                zenity --question --no-markup --width=420 --title="$TITLE" --ok-label="やめる" --cancel-label="続ける" \
                    --text="パーティション作りをやめて、最初の画面に戻る？" 2>/dev/null && return 1
                continue
            }
        else
            size_gib=$remain_gib
        fi
        [[ "$size_gib" =~ ^[0-9]+$ ]] && (( size_gib >= 1 && size_gib <= remain_gib )) || continue

        # ② 形式
        pick_filesystem ext4 "🧩 パーティション ${partnum} : ${size_gib} GB
" || continue
        fs_for_this="$FS_TYPE"

        # ③ 名前 (ラベル)
        label_this=""
        if [[ "$fs_for_this" != "none" ]]; then
            label_this="$(zenity --entry --no-markup --title="$TITLE" --width=480 \
                --text="🏷️ パーティション ${partnum} に名前 (ラベル) をつける？
半角英数がおすすめ。空欄でもOKだよ" 2>/dev/null)" || label_this=""
            # FAT32 のラベルは大文字・11文字までなので、合わせておくよ
            [[ "$fs_for_this" == "fat32" && -n "$label_this" ]] && label_this="$(printf '%s' "${label_this^^}" | cut -c1-11)"
        fi

        # ④ 仮決定
        zenity --question --no-markup --width=560 --title="$TITLE" --ok-label="✅ 仮決定" --cancel-label="やり直す" \
            --text="📋 今の予定 (仮決定)
$(plan_text "$partnum")  パーティション${partnum} : ${size_gib}GB / ${fs_for_this} (ラベル: ${label_this:-なし})  ★今回ぶん
  残り : $(( remain_gib - size_gib )) GB

パーティション${partnum}は、この内容でいい？" 2>/dev/null || continue

        PLAN_SIZE[partnum]=$size_gib
        PLAN_FS[partnum]="$fs_for_this"
        PLAN_LABEL[partnum]="$label_this"
        remain_gib=$(( remain_gib - size_gib ))
        partnum=$(( partnum + 1 ))

        (( remain_gib <= 0 )) && break
        (( partnum > max_parts )) && break
        zenity --question --no-markup --width=460 --title="$TITLE" --ok-label="➕ もう1つ作る" --cancel-label="これで決定" \
            --text="残り ${remain_gib} GB あるよ。もう1つパーティションを作る？" 2>/dev/null || break
    done

    part_count=$(( partnum - 1 ))
    (( part_count > 0 )) || return 1

    confirm_yes "⚠️ ━━━━━━━━━━━ 最終確認 ━━━━━━━━━━━ ⚠️
  対象デバイス    : ${target_dev}$( (( SEL_IS_INTERNAL )) && echo "  (💻 本体ディスク！)")
  パーティション表: ${part_type^^} (ぜんぶ消去して作り直すよ！)
$(plan_text "$partnum")$( (( remain_gib > 0 )) && echo "  使わない残り    : 約 ${remain_gib} GB (あとでまた作れるよ)")

中身はぜんぶ消えちゃうよ！" || return 1

    run_op "✨ パーティションを作って、フォーマットしているよ" exec_partition_format "$target_dev"
    show_op_result $? "$target_dev"
}

exec_partition_format() {
    local target_dev="$1" p start_mib end_mib end_arg size_mib all_ok part_dev fmt_ok ok_count=0 ng_count=0
    local _t label_ok zs zp

    gauge 2 5
    echo -e "${PASTEL_CYAN}🧹 マウント解除中...${NC}"
    unmount_all "$target_dev"
    sleep 1

    gauge 5 15
    echo -e "${PASTEL_CYAN}🧹 パーティションテーブルをまっさらに初期化中...${NC}"
    if ! hard_wipe_disk "$target_dev"; then      # [Ver.19] 保存領域 (casper-rw など) が残らないように、しっかり消すよ
        echo -e "${RED}❌ 前のパーティションを消しきれませんでした (使用中かも)。USB を挿し直して、もう一度やってね${NC}"
        return 1
    fi
    # [Ver.18] 使用中 (自動マウントなど) で失敗することがあるので、外し直して最大3回やり直すよ
    label_ok=0
    for _t in 1 2 3; do
        unmount_all "$target_dev"
        if priv parted -s "$target_dev" mklabel "$part_type"; then label_ok=1; break; fi
        echo -e "${PASTEL_PEACH}⚠️ パーティションテーブルの作成に失敗 (${_t}回目)。少し待ってやり直すよ...${NC}"
        sleep 2
    done
    if (( ! label_ok )); then
        echo -e "${RED}❌ パーティションテーブルの作成に失敗しました (ファイルマネージャーなどで、このディスクを開いていたら閉じてね)${NC}"
        return 1
    fi
    sleep 1
    gauge 18 20

    # [Ver.18] 新しい各パーティションの先頭 2MiB を、先にゼロで消すよ
    #   (前の中身の署名が残っていると、パーティションを作った瞬間にデスクトップが自動マウントして、mkfs の邪魔になるため)
    zs=1
    for (( zp = 1; zp <= part_count; zp++ )); do
        priv dd if=/dev/zero of="$target_dev" bs=1M seek="$zs" count=2 conv=notrunc status=none >/dev/null 2>&1 || true
        zs=$(( zs + PLAN_SIZE[zp] * 1024 ))
    done

    echo -e "${PASTEL_CYAN}✨ パーティションを${part_count}個、順番に作成中...${NC}"
    gauge 20 30
    start_mib=1
    all_ok=1
    for (( p = 1; p <= part_count; p++ )); do
        size_mib=$(( PLAN_SIZE[p] * 1024 ))
        end_mib=$(( start_mib + size_mib ))
        # 最後のパーティションで、残りが無い時(または終わりをはみ出しそうな時)は「ディスクの終わりまで」にするよ
        if (( p == part_count )) && { (( remain_gib == 0 )) || (( end_mib > total_mib - 1 )); }; then
            end_arg="100%"
        else
            end_arg="${end_mib}MiB"
        fi
        if ! priv parted -s "$target_dev" mkpart primary "${start_mib}MiB" "$end_arg"; then
            echo -e "${RED}❌ パーティション${p}の作成に失敗しました${NC}"
            all_ok=0
            break
        fi
        start_mib=$end_mib
        gauge $(( 20 + 10 * p / part_count ))
    done
    (( all_ok )) || return 1

    sync
    priv partprobe "$target_dev" >/dev/null 2>&1 || true
    priv partx -u "$target_dev" >/dev/null 2>&1 || true      # partprobe だけでは新しいパーティションが見えない時のため
    priv udevadm settle >/dev/null 2>&1 || true
    sleep 1
    unmount_all "$target_dev"       # [Ver.18] 作ったばかりのパーティションが自動マウントされていたら、外すよ

    echo -e "${PASTEL_CYAN}🎨 フォーマット中...${NC}"
    for (( p = 1; p <= part_count; p++ )); do
        # 🎚️ フォーマットは 35%〜95% を、パーティションの数で分けるよ
        gauge $(( 35 + 60 * (p - 1) / part_count )) $(( 35 + 60 * p / part_count ))
        part_dev="$(part_path "$target_dev" "$p")"
        if ! wait_for_block "$part_dev"; then
            echo -e "${RED}❌ パーティションのデバイスが現れません: $part_dev${NC}"
            ng_count=$(( ng_count + 1 ))
            continue
        fi

        # パーティションの種類コードを設定(見た目・互換性のためのおまけ。失敗しても続けるよ)
        if [[ "$part_type" == "msdos" ]]; then
            priv sfdisk --part-type "$target_dev" "$p" "$(mbr_type_code "${PLAN_FS[p]}")" >/dev/null 2>&1 || true
        else
            priv sgdisk --typecode="${p}:$(gpt_type_code "${PLAN_FS[p]}")" "$target_dev" >/dev/null 2>&1 || true
        fi

        # 前に使っていた時の古い署名が残らないように、お掃除してから作るよ
        release_part "$part_dev"        # [Ver.18] 自動マウントされていたら先に外すよ
        priv wipefs -a "$part_dev" >/dev/null 2>&1 || true

        build_mkfs_cmd "${PLAN_FS[p]}"
        if [[ "${PLAN_FS[p]}" == "none" ]]; then
            echo -e "  ${PASTEL_PEACH}⬜ ${part_dev}: フォーマットせずそのままにしたよ${NC}"
            ok_count=$(( ok_count + 1 ))
            continue
        fi

        echo -e "${PASTEL_CYAN}🎨 ${part_dev} を ${PLAN_FS[p]} にしているよ...${NC}"
        fmt_ok=1
        run_mkfs "$part_dev" "${PLAN_LABEL[p]:-}" || fmt_ok=0       # [Ver.18] 失敗の理由を残して、最大3回やり直すよ

        if (( fmt_ok )) && [[ "${PLAN_FS[p]}" == "exfat" ]]; then
            # 🛡️ 守り神: できたばかりの exFAT が、きれいか確かめるよ
            #   [Ver.18] デスクトップが、できたての exFAT を自動マウントしていると、マウント中のものを調べて
            #            「失敗」になってしまっていたので、先に外してから調べるよ (だめなら、もう1回だけやり直すよ)
            release_part "$part_dev"
            priv udevadm settle >/dev/null 2>&1 || true
            mamorigami_check "$part_dev" check || { sleep 2; release_part "$part_dev"; mamorigami_check "$part_dev" check; } || fmt_ok=0
        fi
        if (( fmt_ok )); then
            echo -e "  ${PASTEL_MINT}✅ ${part_dev} = ${PLAN_FS[p]}${NC}"
            # 👤 [Ver.17] ext4 などは、フォーマット直後は持ち主が root なので、ユーザー (自分) のものにするよ
            #    (うまくいかなくても、フォーマット自体は成功しているので、失敗あつかいにはしないよ)
            if ! give_user_ownership "$part_dev" "${PLAN_FS[p]}"; then
                echo -e "  ${PASTEL_PEACH}⚠️ ${part_dev}: 持ち主をユーザーにできなかったよ (フォーマットは成功)。右クリックの「ユーザー権限にする」で直せるよ${NC}"
            fi
            ok_count=$(( ok_count + 1 ))
        else
            echo -e "  ${RED}❌ ${part_dev} のフォーマットに失敗しました (${PLAN_FS[p]})${NC}"
            ng_count=$(( ng_count + 1 ))
        fi
    done
    gauge 97
    sync
    sleep 1
    gauge 100
    (( ng_count == 0 ))
}

# ==============================================================================
# 🧹 このディスクをすべて消去する
# ==============================================================================
do_wipe_all() {
    local target_dev="$1"
    confirm_yes "⚠️ ━━━━━━━━━━━ 最終確認 ━━━━━━━━━━━ ⚠️
  対象デバイス : ${target_dev}$( (( SEL_IS_INTERNAL )) && echo "  (💻 本体ディスク！)")
  内容         : パーティションもデータも、まるごと消えるよ" || return 1
    run_op "🧹 ディスクを消去しているよ" exec_wipe_all "$target_dev"
    show_op_result $? "$target_dev"
}

exec_wipe_all() {
    local target_dev="$1"
    gauge 5 15
    echo -e "${PASTEL_CYAN}🧹 マウント解除中...${NC}"
    unmount_all "$target_dev"
    sleep 1

    gauge 20 90
    echo -e "${PASTEL_CYAN}🧹 パーティション情報 (保存領域 casper-rw なども) をまっさらに消去中...${NC}"
    if ! hard_wipe_disk "$target_dev" \
       || [[ -n "$(priv blkid -p -o value -s PTTYPE "$target_dev" 2>/dev/null)" ]]; then
        echo -e "${RED}❌ ${target_dev} のパーティション情報が、まだ残っているよ (使用中かも)。USB を挿し直して、もう一度やってみてね${NC}"
        return 1
    fi

    gauge 100
    echo -e "${PASTEL_MINT}✅ ${target_dev} をまっさらに消去したよ${NC}"
    return 0
}

# ==============================================================================
# 🔁 MBR ⇔ GPT 変換ツール
#    ・パーティションの中身(データ)はそのまま、表の形式だけ変換するよ
#    ・GPT → MBR は、パーティションが5個以上あったり 2TiB を超えるものがあると、正しく変換できないよ
# ==============================================================================
CONV_CUR=""; CONV_NEW=""
do_convert_table() {
    local target_dev="$1" part_nums note=""
    CONV_CUR="$(lsblk -dno PTTYPE "$target_dev" 2>/dev/null | tr -d ' ')"
    [[ -n "$CONV_CUR" ]] || CONV_CUR="$(priv blkid -p -o value -s PTTYPE "$target_dev" 2>/dev/null || true)"

    if [[ "$CONV_CUR" == "dos" ]]; then
        CONV_NEW="GPT"
    elif [[ "$CONV_CUR" == "gpt" ]]; then
        CONV_NEW="MBR"
        part_nums="$(lsblk -lnpo NAME,TYPE "$target_dev" 2>/dev/null | awk '$2=="part"{print $1}' | wc -l)"
        if (( part_nums > 4 )); then
            note="
⚠️ パーティションが5個以上あるよ。MBRには最大4個までしか変換できないから、
   5個目以降は変換後に見えなくなるよ (データが消えるわけではないけど、注意してね)"
        fi
    else
        echo -e "${RED}❌ 今の形式が分からなかったので、変換できないよ${NC}"
        zenity --error --no-markup --width=480 --title="$TITLE" \
            --text="❌ 今の形式が分からなかった (未フォーマット、または対応外) ので、変換できないよ" 2>/dev/null || true
        return 1
    fi

    confirm_yes "⚠️ ━━━━━━━━━━━ 最終確認 ━━━━━━━━━━━ ⚠️
  対象デバイス : ${target_dev}$( (( SEL_IS_INTERNAL )) && echo "  (💻 本体ディスク！)")
  変換内容     : ${CONV_CUR^^} → ${CONV_NEW}${note}" || return 1
    run_op "🔁 ${CONV_CUR^^} → ${CONV_NEW} に変換しているよ" exec_convert_table "$target_dev"
    show_op_result $? "$target_dev"
}

exec_convert_table() {
    local target_dev="$1" keep_nums convert_ok=1
    gauge 5 20
    echo -e "${PASTEL_CYAN}🧹 マウント解除中...${NC}"
    unmount_all "$target_dev"
    sleep 1
    gauge 25 80

    echo -e "${PASTEL_CYAN}🔁 ${CONV_CUR^^} → ${CONV_NEW} に変換中...${NC}"
    if [[ "$CONV_NEW" == "GPT" ]]; then
        priv sgdisk -g "$target_dev" >/dev/null 2>&1 || convert_ok=0
    else
        keep_nums="$(lsblk -lnpo NAME,TYPE "$target_dev" 2>/dev/null | awk '$2=="part"{print $1}' | sed -E 's#.*[^0-9]([0-9]+)$#\1#' | head -n 4 | paste -sd: -)"
        [[ -n "$keep_nums" ]] || keep_nums="1:2:3:4"
        priv sgdisk -m "$keep_nums" "$target_dev" >/dev/null 2>&1 || convert_ok=0
    fi
    gauge 85 95
    priv partprobe "$target_dev" >/dev/null 2>&1 || true
    sync
    sleep 1
    gauge 100

    if (( convert_ok )); then
        echo -e "${PASTEL_MINT}✅ ${CONV_NEW} への変換が終わったよ${NC}"
    else
        echo -e "${RED}❌ 変換に失敗したよ。ディスクの状態を確認してね${NC}"
    fi
    (( convert_ok ))
}

# ==============================================================================
# 🛡️ 守り神: exFAT をチェックして直す (データはそのまま)
#    取り外す → fsck.exfat で直す → 使っていた時はマウントし直す
# ==============================================================================
MAMORI_PARTS=()
do_mamorigami() {
    local target_dev="$1" part fs label size mp state pick
    local -a rows=()
    local line re='NAME="([^"]*)" FSTYPE="([^"]*)" LABEL="([^"]*)" SIZE="([^"]*)"'
    while IFS= read -r line; do
        [[ "$line" =~ $re ]] || continue
        part="${BASH_REMATCH[1]}" fs="${BASH_REMATCH[2]}" label="${BASH_REMATCH[3]}" size="${BASH_REMATCH[4]}"   # 名前に空白があっても大丈夫なように
        [[ "$fs" == exfat ]] || continue
        if exfat_dirty "$part"; then state="⚠️ 使用中の印あり (直した方がいいよ)"; else state="✅ 印なし"; fi
        mp="$(findmnt -rn -S "$part" -o TARGET 2>/dev/null | head -n 1)"
        rows+=(TRUE "$part" "${label:--}" "$size" "${mp:-(マウントしていない)}" "$state")
    done < <(lsblk -lnpPo NAME,FSTYPE,LABEL,SIZE "$target_dev" 2>/dev/null)
    if (( ${#rows[@]} == 0 )); then
        zenity --info --no-markup --width=460 --title="$TITLE" \
            --text="🛡️ ${target_dev} には、exFAT のパーティションが無いよ" 2>/dev/null || true
        return 0
    fi
    pick="$(zenity --list --checklist --no-markup --title="$TITLE — 🛡️ 守り神" --width=820 --height=380 \
        --text="🛡️ exFAT をチェックして、傷があれば直すよ (データは消さないよ)。
使っている時は、いったん取り外して、終わったらマウントし直すよ。
コピーなどの途中の時は、終わってからにしてね。" \
        --column="直す" --column="パーティション" --column="名前" --column="大きさ" --column="いまの場所" --column="使用中の印" \
        --separator=$'\n' --ok-label="🛡️ チェックして直す" --cancel-label="↩️ 戻る" "${rows[@]}" 2>/dev/null)" || return 0
    [[ -n "$pick" ]] || return 0
    mapfile -t MAMORI_PARTS <<< "$pick"
    priv true >/dev/null 2>&1       # 先に許可をもらっておくよ (パスワードの画面と、進み具合の画面が重ならないように)
    run_op "🛡️ 守り神が exFAT を見ているよ" exec_mamorigami
    show_op_result $? "$target_dev"
}

exec_mamorigami() {
    local part mp ng=0 out i=0 n=${#MAMORI_PARTS[@]}
    (( n == 0 )) && n=1
    for part in "${MAMORI_PARTS[@]}"; do
        gauge $(( 100 * i / n )) $(( 100 * (i + 1) / n )); i=$(( i + 1 ))
        [[ -b "$part" ]] || continue
        mp="$(findmnt -rn -S "$part" -o TARGET 2>/dev/null | head -n 1)"
        echo -e "${PASTEL_CYAN}🛡️ ${part} を見ているよ...${NC}"
        if [[ -n "$mp" ]]; then
            sync
            if ! priv umount "$part" >/dev/null 2>&1; then
                echo -e "  ${RED}❌ ${part} を取り外せなかったよ (使っているファイルを閉じてから、もう一度やってね)${NC}"
                ng=1; continue
            fi
        fi
        mamorigami_check "$part" fix || ng=1
        if [[ -n "$mp" ]]; then
            if out="$(udisksctl mount -b "$part" 2>&1)"; then
                echo -e "  ${PASTEL_MINT}📂 マウントし直したよ: ${out}${NC}"
            else
                echo -e "  ${PASTEL_PEACH}📂 マウントし直せなかったよ。ファイルマネージャーでクリックすると開くよ${NC}"
            fi
        fi
    done
    gauge 100
    (( ng == 0 ))
}

# ==============================================================================
# ↔️ [Ver.20] パーティションの大きさを変える (データはそのまま)
#   ・動かすのは「終わりの位置」だけ。始まりの位置は変えないよ (中身の場所が変わらないので安全)
#   ・大きくする … すぐ後ろの空き (次のパーティションの手前・ディスクの終わり) まで
#   ・小さくする … 中身が入る いちばん小さい大きさ ＋ ゆとり まで
#   ・できる形式:
#       ext2 / ext3 / ext4 … 大きく・小さく   (resize2fs)
#       NTFS               … 大きく・小さく   (ntfsresize)
#       btrfs              … 大きく・小さく   (btrfs filesystem resize・一時的に マウントするよ)
#       FAT32 / FAT16      … 大きく・小さく   (fatresize)
#       xfs / f2fs         … 大きく だけ      (小さくする 道具が 無いよ)
#       スワップ           … 大きく・小さく   (作り直す・名前と UUID は そのまま)
#       exFAT など          … できないよ (大きさを変える 道具が 無いよ)
#   ・MBR の 論理パーティション (5 番から 先) と 拡張パーティションは 動かさないよ
#   ・作業の前に「取り外し」と「点検 (fsck)」をするよ
# ==============================================================================
RZ_DISK=""; RZ_PART=""; RZ_NUM=""; RZ_FS=""; RZ_SS=512; RZ_START=0; RZ_CUR=0; RZ_MIN=0; RZ_MAX=0; RZ_NEW=0

rz_human() {   # バイト → 見やすい 大きさ
    numfmt --to=iec-i --suffix=B --format="%.1f" "$1" 2>/dev/null || echo "$1 B"
}

# パーティションの 番号・始まり・今の大きさ・後ろの空きまでの 最大 (どれも バイト) を 調べる
rz_geometry() {
    local disk="$1" part="$2" dump ss lastlba lab next=0 st sz line pstart
    dump="$(priv sfdisk -d "$disk" 2>/dev/null)" || return 1
    lab="$(awk -F': *' '/^label:/{print $2}' <<< "$dump")"
    ss="$(awk -F': *' '/^sector-size:/{print $2}' <<< "$dump")"; [[ "$ss" =~ ^[0-9]+$ ]] || ss="$(priv blockdev --getss "$disk" 2>/dev/null || echo 512)"
    lastlba="$(awk -F': *' '/^last-lba:/{print $2}' <<< "$dump")"
    if ! [[ "$lastlba" =~ ^[0-9]+$ ]]; then
        lastlba=$(( $(priv blockdev --getsize64 "$disk") / ss - 1 ))
    fi
    line="$(grep -E "^${part} *:" <<< "$dump")" || return 1
    st="$(sed -E 's/.*start= *([0-9]+).*/\1/' <<< "$line")"; sz="$(sed -E 's/.*size= *([0-9]+).*/\1/' <<< "$line")"
    RZ_NUM="$(lsblk -no PARTN "$part" 2>/dev/null | tr -d ' ')"
    [[ -n "$RZ_NUM" ]] || RZ_NUM="$(sed -E 's/.*[^0-9]([0-9]+)$/\1/' <<< "$part")"
    if [[ "$lab" == "dos" ]] && (( RZ_NUM > 4 )); then echo "logical"; return 2; fi
    grep -qiE 'type= *(5|f|85)(,|$)' <<< "$line" && { echo "extended"; return 2; }
    # 後ろで いちばん 近い パーティションの 始まり
    while read -r pstart; do
        (( pstart > st )) && { (( next == 0 || pstart < next )) && next=$pstart; }
    done < <(sed -nE 's/^[^:]+: *start= *([0-9]+).*/\1/p' <<< "$dump")
    local maxend=$lastlba
    (( next > 0 )) && maxend=$(( next - 1 ))
    RZ_SS=$ss; RZ_START=$(( st * ss )); RZ_CUR=$(( sz * ss ))
    RZ_MAX=$(( (maxend - st + 1) * ss ))
    RZ_MAX=$(( RZ_MAX / 1048576 * 1048576 ))            # 1MiB に そろえる
    return 0
}

# 中身が 入る いちばん小さい 大きさ (バイト・ゆとり 込み)。小さくできない 形式は 今の大きさ
rz_min_size() {
    local part="$1" fs="$2" out bs blocks mp
    case "$fs" in
        ext2|ext3|ext4)
            priv e2fsck -f -y "$part" >/dev/null 2>&1
            blocks="$(priv resize2fs -P "$part" 2>/dev/null | sed -nE 's/.*: *([0-9]+)$/\1/p' | tail -n 1)"
            bs="$(priv dumpe2fs -h "$part" 2>/dev/null | sed -nE 's/^Block size: *([0-9]+)/\1/p')"
            [[ "$blocks" =~ ^[0-9]+$ && "$bs" =~ ^[0-9]+$ ]] || return 1
            echo $(( blocks * bs * 110 / 100 + 64 * 1048576 )) ;;
        ntfs)
            out="$(priv ntfsresize -f -i "$part" 2>/dev/null | sed -nE 's/.*resize at ([0-9]+) bytes.*/\1/p' | head -n 1)"
            [[ "$out" =~ ^[0-9]+$ ]] || return 1
            echo $(( out * 105 / 100 + 64 * 1048576 )) ;;
        vfat|fat32|fat16)
            out="$(priv fatresize -i "$part" 2>/dev/null | sed -nE 's/^Min size: *([0-9]+).*/\1/p')"
            [[ "$out" =~ ^[0-9]+$ ]] || return 1
            echo $(( out + 16 * 1048576 )) ;;
        btrfs)
            mp="$WORKDIR/rz_mnt"; mkdir -p "$mp"
            priv mount "$part" "$mp" >/dev/null 2>&1 || return 1
            out="$(priv btrfs inspect-internal min-dev-size "$mp" 2>/dev/null | awk '{print $1}')"
            priv umount "$mp" >/dev/null 2>&1
            [[ "$out" =~ ^[0-9]+$ ]] || return 1
            echo $(( out + 256 * 1048576 )) ;;
        swap) echo $(( 40 * 1048576 )) ;;
        *) echo "$RZ_CUR" ;;                                # xfs・f2fs は 小さくできない
    esac
}

# パーティション表の 大きさを 変える (始まりは そのまま)
rz_set_part_size() {
    local bytes="$1" sectors
    sectors=$(( bytes / RZ_SS ))
    printf ',%s\n' "$sectors" | priv sfdisk -q --no-reread --no-tell-kernel -N "$RZ_NUM" "$RZ_DISK" >/dev/null 2>&1 || {
        echo -e "  ${RED}❌ パーティション表を 書きかえられなかったよ${NC}"; return 1; }
    sync
    priv partx -u "$RZ_DISK" >/dev/null 2>&1 || priv partprobe "$RZ_DISK" >/dev/null 2>&1 || true
    priv udevadm settle >/dev/null 2>&1 || true
    sleep 1
    release_part "$RZ_PART"                                 # 自動で マウントされたら 外す
    echo -e "  ${PASTEL_MINT}📐 パーティション表: $(rz_human "$bytes") に したよ${NC}"
}

ui_resize() {
    local target_dev="$1" line re='NAME="([^"]*)" FSTYPE="([^"]*)" LABEL="([^"]*)" SIZE="([^"]*)"'
    local part fs label size pick rc kind unit maxu minu curu val
    local -a rows=()
    while IFS= read -r line; do
        [[ "$line" =~ $re ]] || continue
        part="${BASH_REMATCH[1]}" fs="${BASH_REMATCH[2]}" label="${BASH_REMATCH[3]}" size="${BASH_REMATCH[4]}"
        [[ "$part" == "$target_dev" ]] && continue
        case "$fs" in
            ext2|ext3|ext4|ntfs|btrfs|vfat|swap) kind="大きく・小さく" ;;
            xfs|f2fs) kind="大きく だけ" ;;
            *) kind="できない (${fs:-形式なし})" ;;
        esac
        rows+=("$part" "$part" "${label:--}" "$size" "${fs:--}" "$kind")
    done < <(lsblk -lnpPo NAME,FSTYPE,LABEL,SIZE "$target_dev" 2>/dev/null)
    if (( ${#rows[@]} == 0 )); then
        zenity --info --no-markup --width=440 --title="$TITLE" --text="${target_dev} には パーティションが 無いよ" 2>/dev/null || true
        return 0
    fi
    pick="$(zenity --list --no-markup --title="$TITLE — ↔️ 大きさを変える" --width=760 --height=380 \
        --text="↔️ 大きさを変える パーティションを えらんでね (データは そのまま)
終わりの位置だけ 動かすよ。大きくする時は、すぐ後ろの 空きの ところまで 使えるよ。" \
        --column="KEY" --column="パーティション" --column="名前" --column="大きさ" --column="形式" --column="できること" \
        --hide-column=1 --print-column=1 --ok-label="えらぶ 🌸" --cancel-label="↩️ 戻る" "${rows[@]}" 2>/dev/null)" || return 0
    RZ_PART="${pick%%|*}"; RZ_DISK="$target_dev"
    [[ -b "$RZ_PART" ]] || return 0
    RZ_FS="$(lsblk -no FSTYPE "$RZ_PART" 2>/dev/null | head -n 1 | tr -d ' ')"
    case "$RZ_FS" in
        ext2|ext3|ext4|ntfs|btrfs|vfat|swap|xfs|f2fs) ;;
        *) zenity --info --no-markup --width=480 --title="$TITLE" \
               --text="💧 ${RZ_PART} (${RZ_FS:-形式なし}) は、大きさを 変える 道具が 無いので できないよ
(exFAT の 時は、中身を コピーして → フォーマットし直して → 戻す のが 安全だよ)" 2>/dev/null || true
           return 0 ;;
    esac

    # 取り外して 点検してから 調べるよ (マウント中だと 正しく 測れないため)
    priv true >/dev/null 2>&1
    release_part "$RZ_PART"
    if findmnt -rn -S "$RZ_PART" >/dev/null 2>&1; then
        zenity --error --no-markup --width=460 --title="$TITLE" --text="❌ ${RZ_PART} を 取り外せなかったよ (使っている ファイルを 閉じてね)" 2>/dev/null || true
        return 0
    fi
    rz_geometry "$RZ_DISK" "$RZ_PART" >/dev/null; rc=$?
    if (( rc == 2 )); then
        zenity --info --no-markup --width=480 --title="$TITLE" --text="💧 MBR の 論理パーティション・拡張パーティションは、安全のため 動かさないよ" 2>/dev/null || true
        return 0
    elif (( rc != 0 )); then
        zenity --error --no-markup --width=460 --title="$TITLE" --text="❌ パーティションの 場所を 調べられなかったよ" 2>/dev/null || true
        return 0
    fi
    RZ_MIN="$(rz_min_size "$RZ_PART" "$RZ_FS")" || {
        zenity --error --no-markup --width=480 --title="$TITLE" \
            --text="❌ ${RZ_PART} の 中身の 大きさを 調べられなかったよ (傷が あるかも。先に 点検してね)" 2>/dev/null || true
        return 0; }
    (( RZ_MIN > RZ_CUR )) && RZ_MIN=$RZ_CUR
    (( RZ_MAX < RZ_CUR )) && RZ_MAX=$RZ_CUR
    if (( RZ_MIN >= RZ_CUR && RZ_MAX <= RZ_CUR + 1048576 )); then
        zenity --info --no-markup --width=480 --title="$TITLE" \
            --text="💧 ${RZ_PART} は、今は 大きさを 変えられないよ
(後ろに 空きが 無くて、$( [[ "$RZ_FS" =~ ^(xfs|f2fs)$ ]] && echo "${RZ_FS} は 小さくできないため" || echo "中身で いっぱいのため"))" 2>/dev/null || true
        return 0
    fi

    # 大きさを えらぶ (2GiB 以上 なら GB、小さい 時は MB で)
    if (( RZ_MAX >= 2 * 1073741824 )); then unit=1073741824; else unit=1048576; fi
    minu=$(( (RZ_MIN + unit - 1) / unit )); maxu=$(( RZ_MAX / unit )); curu=$(( RZ_CUR / unit ))
    (( minu < 1 )) && minu=1; (( maxu < minu )) && maxu=$minu
    (( curu < minu )) && curu=$minu; (( curu > maxu )) && curu=$maxu
    val="$(zenity --scale --title="$TITLE — ↔️ ${RZ_PART}" --width=600 \
        --text="↔️ ${RZ_PART} (${RZ_FS}) の 新しい 大きさを 決めてね  [ $( (( unit == 1073741824 )) && echo GB || echo MB) ]
今: $(rz_human "$RZ_CUR")   いちばん小さく: $(rz_human "$RZ_MIN")   いちばん大きく: $(rz_human "$RZ_MAX")" \
        --min-value="$minu" --max-value="$maxu" --value="$curu" --step=1 2>/dev/null)" || return 0
    [[ "$val" =~ ^[0-9]+$ ]] || return 0
    RZ_NEW=$(( val * unit ))
    (( RZ_NEW > RZ_MAX )) && RZ_NEW=$RZ_MAX
    (( RZ_NEW < RZ_MIN )) && RZ_NEW=$(( (RZ_MIN + 1048575) / 1048576 * 1048576 ))
    if (( RZ_NEW == RZ_CUR )); then
        zenity --info --no-markup --width=380 --title="$TITLE" --text="同じ 大きさ なので、何も しないよ" 2>/dev/null || true
        return 0
    fi

    confirm_yes "⚠️ ━━━━━━━━━━━ 最終確認 ━━━━━━━━━━━ ⚠️
  対象            : ${RZ_PART} (${RZ_FS})$( (( SEL_IS_INTERNAL )) && echo "  (💻 本体ディスク！)")
  大きさ          : $(rz_human "$RZ_CUR")  →  $(rz_human "$RZ_NEW")  ($( (( RZ_NEW > RZ_CUR )) && echo 大きくする || echo 小さくする))
  データ          : そのまま (始まりの 位置は 動かさないよ)

  途中で 電源を 切ったり、USB を 抜いたり しないでね。
  大事な データは、先に バックアップ しておくと 安心だよ" || return 1
    run_op "↔️ ${RZ_PART} の 大きさを 変えているよ" exec_resize
    show_op_result $? "$RZ_DISK"
}

exec_resize() {
    local mp="$WORKDIR/rz_mnt" uuid label grow=0 kib
    (( RZ_NEW > RZ_CUR )) && grow=1
    kib=$(( RZ_NEW / 1024 ))
    gauge 3 10
    echo -e "${PASTEL_CYAN}🧹 取り外して いるよ...${NC}"
    release_part "$RZ_PART"
    gauge 10 95
    findmnt -rn -S "$RZ_PART" >/dev/null 2>&1 && { echo -e "${RED}❌ 取り外せなかったよ${NC}"; return 1; }
    case "$RZ_FS" in
        ext2|ext3|ext4)
            echo -e "${PASTEL_CYAN}🩺 点検 (e2fsck) しているよ...${NC}"
            priv e2fsck -f -y "$RZ_PART" || (( $? <= 1 )) || { echo -e "${RED}❌ 点検で 直しきれない 傷が あったよ${NC}"; return 1; }
            if (( grow )); then
                rz_set_part_size "$RZ_NEW" || return 1
                priv e2fsck -f -y "$RZ_PART" >/dev/null 2>&1
                priv resize2fs "$RZ_PART" || return 1
            else
                priv resize2fs "$RZ_PART" "${kib}K" || return 1
                rz_set_part_size "$RZ_NEW" || return 1
                priv e2fsck -f -y "$RZ_PART" >/dev/null 2>&1
                priv resize2fs "$RZ_PART" >/dev/null 2>&1          # 端数を ぴったりに
            fi
            priv e2fsck -f -n "$RZ_PART" >/dev/null 2>&1 || { echo -e "${RED}❌ 最後の 点検で 問題が 見つかったよ${NC}"; return 1; } ;;
        ntfs)
            echo -e "${PASTEL_CYAN}🩺 点検 (ntfsresize --check) しているよ...${NC}"
            priv ntfsresize -f -c "$RZ_PART" || { echo -e "${RED}❌ NTFS に 傷が あるよ。Windows で chkdsk を してから もう一度 やってね${NC}"; return 1; }
            if (( grow )); then
                rz_set_part_size "$RZ_NEW" || return 1
                printf 'y\n' | priv ntfsresize -f "$RZ_PART" || return 1
            else
                printf 'y\n' | priv ntfsresize -f -s "$(( RZ_NEW - 1048576 ))" "$RZ_PART" || return 1
                rz_set_part_size "$RZ_NEW" || return 1
            fi
            echo -e "  ${PASTEL_PEACH}🪟 次に Windows を 起動した時に、点検 (chkdsk) が 動くことが あるよ (ふつうの ことだよ)${NC}" ;;
        vfat)
            echo -e "${PASTEL_CYAN}📐 FAT の 大きさを 変えているよ (fatresize)...${NC}"
            priv fsck.vfat -a "$RZ_PART" >/dev/null 2>&1 || true
            # fatresize は パーティション表も いっしょに 変えるけど、1MiB に そろえる 時に 中身より 小さく なる ことが
            # あったので、中身は 2MiB 小さめに して、パーティション表は あとで ぴったりに 直すよ (中身 ＜ 入れ物 に する)
            priv fatresize -f -s "$(( RZ_NEW - 2 * 1048576 ))" "$RZ_PART" || return 1
            priv partx -u "$RZ_DISK" >/dev/null 2>&1 || priv partprobe "$RZ_DISK" >/dev/null 2>&1 || true
            priv udevadm settle >/dev/null 2>&1 || true
            release_part "$RZ_PART"
            rz_set_part_size "$RZ_NEW" || return 1
            priv fsck.vfat -a "$RZ_PART" >/dev/null 2>&1 || true        # fatresize の 後に 残る「使用中」の 印を 消す
            priv fsck.vfat -n "$RZ_PART" >/dev/null 2>&1 || echo -e "  ${PASTEL_PEACH}⚠️ 最後の 点検で 小さな 印が 見つかったよ (データは そのまま)${NC}"
            [[ "$(priv fatresize -i "$RZ_PART" 2>/dev/null | sed -nE 's/^FAT: *//p')" == fat16 ]] && \
                echo -e "  ${PASTEL_PEACH}ℹ️ 小さく したので、形式が FAT16 に なったよ (Windows でも そのまま 使えるよ)${NC}" ;;
        btrfs)
            mkdir -p "$mp"
            if (( grow )); then
                rz_set_part_size "$RZ_NEW" || return 1
                priv mount "$RZ_PART" "$mp" || return 1
                priv btrfs filesystem resize max "$mp"; local r=$?
                priv umount "$mp"; (( r == 0 )) || return 1
            else
                priv mount "$RZ_PART" "$mp" || return 1
                priv btrfs filesystem resize "$(( RZ_NEW - 1048576 ))" "$mp"; local r=$?
                priv umount "$mp"; (( r == 0 )) || return 1
                rz_set_part_size "$RZ_NEW" || return 1
            fi ;;
        xfs)
            (( grow )) || { echo -e "${RED}❌ xfs は 小さくできないよ${NC}"; return 1; }
            rz_set_part_size "$RZ_NEW" || return 1
            mkdir -p "$mp"; priv mount "$RZ_PART" "$mp" || return 1
            priv xfs_growfs "$mp"; local r=$?
            priv umount "$mp"; (( r == 0 )) || return 1 ;;
        f2fs)
            (( grow )) || { echo -e "${RED}❌ f2fs は 小さくできないよ${NC}"; return 1; }
            rz_set_part_size "$RZ_NEW" || return 1
            priv resize.f2fs "$RZ_PART" || return 1 ;;
        swap)
            uuid="$(lsblk -no UUID "$RZ_PART" | head -n 1)"; label="$(lsblk -no LABEL "$RZ_PART" | head -n 1)"
            rz_set_part_size "$RZ_NEW" || return 1
            priv mkswap -f ${uuid:+-U "$uuid"} ${label:+-L "$label"} "$RZ_PART" >/dev/null || return 1
            echo -e "  ${PASTEL_MINT}💤 スワップを 作り直したよ (名前と UUID は そのまま)${NC}" ;;
        *) echo -e "${RED}❌ この 形式は できないよ${NC}"; return 1 ;;
    esac
    sync
    gauge 100
    echo -e "${PASTEL_MINT}✅ ${RZ_PART} を $(rz_human "$RZ_NEW") に したよ (データは そのまま)${NC}"
    return 0
}

# ==============================================================================
# 🔁 メインループ (作業が終わったら、最初の画面「ディスクを選ぶ」に戻るよ)
# ==============================================================================
# 🎀 [Ver.21.0] GTK の 画面から 来た 時は、その 作業を 1 回 だけ して 終わるよ (ディスクは 画面で 選んだ もの)
if [ -n "$GTK_MODE" ]; then
    [ -n "$PRESET_DEV" ] || { zenity --error --no-markup --width=420 --title="$TITLE" --text="💧 ディスクが 見つからなかったよ (抜いた？)" 2>/dev/null; exit 1; }
    pick_device || exit 1
    target_dev="$SEL_DEV"
    case "$GTK_MODE" in
        1) ui_partition_format "$target_dev" ;;
        2) do_wipe_all "$target_dev" ;;
        3) do_convert_table "$target_dev" ;;
        4) do_mamorigami "$target_dev" ;;
        5) ui_resize "$target_dev" ;;
    esac
    cleanup_and_exit $?
fi

while true; do
    pick_device
    rc=$?
    (( rc == 1 )) && break          # おわる
    (( rc == 2 )) && continue       # 一覧を更新 / 選び直す
    target_dev="$SEL_DEV"

    lsblk -o NAME,SIZE,FSTYPE,LABEL,MOUNTPOINT "$target_dev" > "$WORKDIR/now.txt" 2>/dev/null
    main_choice="$(zenity --list --no-markup --title="$TITLE" --width=640 --height=420 \
        --text="💬 ${target_dev} に何をする？

$(cat "$WORKDIR/now.txt")" \
        --column="KEY" --column="やること" --hide-column=1 --print-column=1 \
        1 "🧩 パーティションを作ってフォーマットする" \
        2 "🧹 このディスクをすべて消去する (まっさらにする)" \
        5 "↔️ パーティションの大きさを変える (データはそのまま)" \
        3 "🔁 MBR ⇔ GPT 変換ツール" \
        4 "🛡️ 守り神: exFAT をチェックして直す (データはそのまま)" \
        --ok-label="えらぶ 🌸" --cancel-label="↩️ 最初の画面へ" 2>/dev/null)" || continue

    case "${main_choice%%|*}" in
        1) ui_partition_format "$target_dev" ;;
        2) do_wipe_all "$target_dev" ;;
        3) do_convert_table "$target_dev" ;;
        4) do_mamorigami "$target_dev" ;;
        5) ui_resize "$target_dev" ;;
        *) continue ;;
    esac
done
cleanup_and_exit
"""

THEMES = {
    # 🎨 Ver.21.1: 文字と 枠を 濃く (ご本人「色 濃くして」)
    #   (背景, カード, 押す 前に 光る 色, 枠, 文字, 絵文字)
    "🎀 ゆめかわベリー":     ("#ffeaf2", "#ffdbe8", "#ffa8c6", "#d43d7a", "#3f1626", "🍓🎀"),
    "🌌 まどろみラベンダー": ("#efe8fb", "#e2d6f8", "#c7b4ea", "#7a55c4", "#2a1c45", "🌌🔮"),
    "❄️ しろくまアイス":     ("#eaf4fc", "#d8ebf9", "#a9d3ef", "#3e8fd0", "#13314c", "❄️🐻‍❄️"),
    "🍫 チョコミント":       ("#e7f7ef", "#d1eee0", "#9fd9be", "#2f9478", "#3a2418", "🍫🌿"),
}
SIZES = {"小": 0.9, "中": 1.0, "大": 1.2}

# (番号, 絵文字, 名前, 説明)
CARDS = [
    ("1", "🧩", "パーティションを 作って フォーマット", "FAT32・NTFS・exFAT・ext4 など"),
    ("2", "🧹", "ディスクを すべて 消す",               "まっさらに する (保存領域ごと)"),
    ("5", "↔️", "パーティションの 大きさを 変える",     "データは そのまま"),
    ("3", "🔁", "MBR ⇔ GPT 変換",                       "データは そのまま・表の 形 だけ"),
    ("4", "🛡️", "守り神: exFAT を チェックして 直す",   "データは そのまま"),
]


def engine_ready():
    """エンジンを 取り出すよ (中身が 同じ 時は 書かない)・自分 だけ 読める 形 (700)"""
    src = ENGINE
    if src is None:
        with open(os.path.join(os.path.dirname(SELF), "disk_format.sh"), encoding="utf-8") as f:
            src = f.read()
    d = os.path.dirname(ENG)
    os.makedirs(d, mode=0o700, exist_ok=True)
    os.chmod(DF_HOME, 0o700)
    os.chmod(d, 0o700)
    try:
        with open(ENG, encoding="utf-8") as f:
            if f.read() == src:
                os.chmod(ENG, 0o700)
                return
    except OSError:
        pass
    tmp = ENG + ".new"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o700)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(src)
    os.replace(tmp, ENG)


def read_conf():
    c = {"THEME_NAME": "🎀 ゆめかわベリー", "DIALOG_SIZE": "中"}
    try:
        with open(CONF, encoding="utf-8") as f:
            for line in f:
                if "=" in line:
                    k, v = line.rstrip("\n").split("=", 1)
                    c[k.strip()] = v.strip().strip('"')
    except OSError:
        pass
    return c


def write_conf(c):
    os.makedirs(DF_HOME, mode=0o700, exist_ok=True)
    tmp = CONF + ".new"
    with open(tmp, "w", encoding="utf-8") as f:
        for k in ("THEME_NAME", "DIALOG_SIZE"):
            f.write(f'{k}="{c.get(k, "")}"\n')
    os.replace(tmp, CONF)


def theme_css(sc=None):
    c = read_conf()
    bg, card, acc, bd, fg, emo = THEMES.get(c.get("THEME_NAME"), THEMES["🎀 ゆめかわベリー"])
    if sc is None:
        sc = SIZES.get(c.get("DIALOG_SIZE"), 1.0)
    css = f"""
        window, dialog, .df-bg {{ background-color: {bg}; color: {fg}; }}
        .df-title {{ font-size: {int(20 * sc)}px; font-weight: bold; color: {fg}; }}
        .df-sub {{ font-size: {int(12 * sc)}px; color: {fg}; }}
        .df-card {{ background-image: none; background-color: {card}; border: 2px solid {bd};
                    border-radius: 14px; padding: {int(6 * sc)}px {int(10 * sc)}px; color: {fg}; }}
        .df-card:hover {{ background-color: {acc}; }}
        .df-card:disabled {{ opacity: 0.45; }}
        .df-name {{ font-size: {int(14 * sc)}px; font-weight: bold; }}
        .df-desc {{ font-size: {int(11 * sc)}px; }}
        .df-emoji {{ font-size: {int(24 * sc)}px; }}
        .df-small:hover {{ background-color: {acc}; }}
        .df-small {{ background-image: none; background-color: {card}; border: 2px solid {bd};
                     border-radius: 10px; padding: 5px 12px; color: {fg}; font-weight: bold; font-size: {int(12 * sc)}px; }}
        .df-list, .df-list treeview {{ font-size: {int(13 * sc)}px; }}
        .df-warn {{ color: #a01e10; font-weight: bold; font-size: {int(12 * sc)}px; }}
        .df-plan {{ font-family: monospace; font-size: {int(12 * sc)}px; background-color: {card};
                    border: 2px solid {bd}; border-radius: 8px; padding: 8px; color: {fg}; }}
    """
    return css, emo, c, sc


def fit_screen(w, h):
    try:
        disp = Gdk.Display.get_default()
        mon = disp.get_primary_monitor() or disp.get_monitor(0)
        a = mon.get_workarea()
        return min(w, int(a.width * 0.95)), min(h, int(a.height * 0.92))
    except Exception:
        return w, h


def install_css():
    prov = Gtk.CssProvider()
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                             Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    return prov


# ==============================================================================
# 🔐 パスワードを 確かめる (ログインの パスワード)
#   ① sudo が パスワードを 聞く 設定なら … sudo -k -S -v に 標準入力で 渡す (引数・ログには 出さない)
#   ② sudo が パスワードを 聞かない 設定 (NOPASSWD) なら … unix_chkpwd (自分の パスワードを 確かめる 係) に 標準入力で
#   ③ どちらも できない 時は 通さない (安全の ため)
# ==============================================================================
def sudo_needs_password():
    try:
        r = subprocess.run(["sudo", "-k", "-n", "-v"], stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
        return r.returncode != 0
    except (OSError, subprocess.SubprocessError):
        return True


def check_password(pw):
    """0 = 合った / 1 = ちがう / 2 = 確かめられない"""
    if not pw:
        return 1
    if sudo_needs_password():
        try:
            r = subprocess.run(["sudo", "-k", "-S", "-p", "", "-v"], input=(pw + "\n").encode("utf-8"),
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
            return 0 if r.returncode == 0 else 1
        except (OSError, subprocess.SubprocessError):
            pass
    import pwd
    user = pwd.getpwuid(os.getuid()).pw_name
    for chk in ("/usr/sbin/unix_chkpwd", "/sbin/unix_chkpwd"):
        if os.access(chk, os.X_OK):
            try:
                r = subprocess.run([chk, user, "nullok"], input=pw.encode("utf-8") + b"\0",
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
                return 0 if r.returncode == 0 else 1
            except (OSError, subprocess.SubprocessError):
                return 2
    return 2


def confirm_dialog(text):
    """🔥 最終確認: 予定を 見せて、ログインの パスワードを 入れて もらう (3 回 まで)"""
    css, emo, _c, sc = theme_css()
    install_css().load_from_data(css.encode("utf-8"))
    win = Gtk.Window(title="🔥 最終確認")
    win.set_position(Gtk.WindowPosition.CENTER)
    win.set_keep_above(True)
    win.set_modal(True)
    res = {"ok": False, "tries": 0, "busy": False}
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    box.set_border_width(14)
    box.get_style_context().add_class("df-bg")
    win.add(box)
    t = Gtk.Label(label=f"{emo} 最後の 確認だよ {emo}", xalign=0.5)
    t.get_style_context().add_class("df-title")
    box.pack_start(t, False, False, 0)
    plan = Gtk.Label(label=text, xalign=0, selectable=False, wrap=True)
    plan.get_style_context().add_class("df-plan")
    sw = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vscrollbar_policy=Gtk.PolicyType.AUTOMATIC)
    sw.set_propagate_natural_height(True)
    sw.set_max_content_height(int(360 * sc))
    sw.add(plan)
    box.pack_start(sw, True, True, 0)
    ask = Gtk.Label(label="🔐 本当に 実行する なら、ログインの パスワードを 入れてね", xalign=0)
    ask.get_style_context().add_class("df-sub")
    box.pack_start(ask, False, False, 0)
    entry = Gtk.Entry(visibility=False, input_purpose=Gtk.InputPurpose.PASSWORD)
    entry.set_invisible_char("●")
    box.pack_start(entry, False, False, 0)
    msg = Gtk.Label(label="", xalign=0)
    msg.get_style_context().add_class("df-warn")
    box.pack_start(msg, False, False, 0)
    row = Gtk.Box(spacing=8, halign=Gtk.Align.END)
    b_no = Gtk.Button(label="🍵 やめる")
    b_ok = Gtk.Button(label="🔥 実行する")
    for b in (b_no, b_ok):
        b.get_style_context().add_class("df-small")
        row.pack_start(b, False, False, 0)
    box.pack_start(row, False, False, 0)

    def done(ok):
        res["ok"] = ok
        win.destroy()

    def finish_check(r):
        res["busy"] = False
        if r == 0:
            done(True)
            return False
        entry.set_text("")
        for w in (entry, b_ok, b_no):
            w.set_sensitive(True)
        if r == 2:
            msg.set_text("💦 パスワードを 確かめる 道具が 使えなかったよ (安全の ため やめるね)")
            GLib.timeout_add(2500, lambda: done(False))
            return False
        res["tries"] += 1
        if res["tries"] >= 3:
            msg.set_text("💦 3 回 ちがったので やめるね")
            GLib.timeout_add(1500, lambda: done(False))
            return False
        msg.set_text(f"💦 パスワードが ちがうみたい… (あと {3 - res['tries']} 回)")
        entry.grab_focus()
        return False

    def on_ok(*_a):
        if res["busy"]:
            return
        pw = entry.get_text()
        if not pw:
            msg.set_text("💬 パスワードを 入れてね")
            return
        res["busy"] = True
        entry.set_text("")      # 画面からは すぐ 消す
        for w in (entry, b_ok, b_no):
            w.set_sensitive(False)
        msg.set_text("⏳ 確かめて いるよ…")

        def work(p):
            r = check_password(p)
            GLib.idle_add(finish_check, r)
        threading.Thread(target=work, args=(pw,), daemon=True).start()
        pw = None

    b_ok.connect("clicked", on_ok)
    entry.connect("activate", on_ok)
    b_no.connect("clicked", lambda *_: done(False))
    win.connect("delete-event", lambda *_: res["busy"])
    win.connect("destroy", lambda *_: Gtk.main_quit())
    win.set_default_size(*fit_screen(int(620 * sc), -1))
    win.show_all()
    entry.grab_focus()
    Gtk.main()
    return res["ok"]


# ==============================================================================
# 🖼️ メインの 画面
# ==============================================================================
class DiskFormatWindow(Gtk.Window):
    def __init__(self, preset):
        super().__init__(title=f"💾 {APP_NAME}")
        self.proc = None
        self.preset = preset
        self.last_list = None
        self.cards = []
        self.css = install_css()
        self.connect("destroy", Gtk.main_quit)
        self.build()
        self.refresh()
        GLib.timeout_add_seconds(3, self.auto_refresh)

    def apply_theme(self):
        css, emo, c, sc = theme_css()
        self.css.load_from_data(css.encode("utf-8"))
        self.title_lbl.set_text(f"{emo} {APP_NAME} Ver.{APP_VER} {emo}")
        self.sub_lbl.set_text(f"テーマ: {c.get('THEME_NAME')}   📐 {c.get('DIALOG_SIZE')}")
        size = fit_screen(int(720 * sc), int(600 * sc))
        self.set_default_size(*size)
        if self.get_realized():
            self.resize(*size)

    def build(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.set_border_width(10)
        box.get_style_context().add_class("df-bg")
        self.add(box)
        self.title_lbl = Gtk.Label(xalign=0.5)
        self.title_lbl.get_style_context().add_class("df-title")
        box.pack_start(self.title_lbl, False, False, 0)
        self.sub_lbl = Gtk.Label(xalign=0.5)
        self.sub_lbl.get_style_context().add_class("df-sub")
        box.pack_start(self.sub_lbl, False, False, 0)

        # 💽 ディスクの 一覧 (システムの ディスクは 出さない)
        head = Gtk.Box(spacing=8)
        hl = Gtk.Label(label="① ディスクを 選んでね (USB を 挿すと 自動で 出るよ)", xalign=0)
        hl.get_style_context().add_class("df-sub")
        head.pack_start(hl, True, True, 0)
        rb = Gtk.Button(label="🔄 更新")
        rb.get_style_context().add_class("df-small")
        rb.connect("clicked", lambda *_: self.refresh(force=True))
        head.pack_end(rb, False, False, 0)
        box.pack_start(head, False, False, 0)

        self.store = Gtk.ListStore(str, str, str, str, str)     # dev, 種類, デバイス, 大きさ, 名前
        self.view = Gtk.TreeView(model=self.store)
        self.view.get_style_context().add_class("df-list")
        for i, name in ((1, "種類"), (2, "デバイス"), (3, "大きさ"), (4, "名前")):
            col = Gtk.TreeViewColumn(name, Gtk.CellRendererText(), text=i)
            col.set_resizable(True)
            self.view.append_column(col)
        self.view.get_selection().connect("changed", self.on_select)
        sw = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.AUTOMATIC, vscrollbar_policy=Gtk.PolicyType.AUTOMATIC)
        sw.set_min_content_height(110)
        sw.add(self.view)
        box.pack_start(sw, True, True, 0)
        self.lock_lbl = Gtk.Label(xalign=0, wrap=True)
        self.lock_lbl.get_style_context().add_class("df-sub")
        box.pack_start(self.lock_lbl, False, False, 0)

        # 🎀 やる こと
        al = Gtk.Label(label="② やる ことを 押してね", xalign=0)
        al.get_style_context().add_class("df-sub")
        box.pack_start(al, False, False, 0)
        grid = Gtk.Grid(column_spacing=8, row_spacing=6, column_homogeneous=True)
        for i, (mode, emo, name, desc) in enumerate(CARDS):
            b = Gtk.Button()
            b.get_style_context().add_class("df-card")
            h = Gtk.Box(spacing=8)
            e = Gtk.Label(label=emo)
            e.get_style_context().add_class("df-emoji")
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            n = Gtk.Label(label=name, xalign=0, wrap=True)
            n.get_style_context().add_class("df-name")
            d = Gtk.Label(label=desc, xalign=0, wrap=True)
            d.get_style_context().add_class("df-desc")
            v.pack_start(n, False, False, 0)
            v.pack_start(d, False, False, 0)
            h.pack_start(e, False, False, 0)
            h.pack_start(v, True, True, 0)
            b.add(h)
            b.connect("clicked", self.on_card, mode, name)
            grid.attach(b, i % 2, i // 2, 1, 1)
            self.cards.append(b)
        box.pack_start(grid, False, False, 0)

        self.status = Gtk.Label(label="🎀 ディスクを 選んでね", xalign=0.5, wrap=True)
        self.status.get_style_context().add_class("df-sub")
        box.pack_start(self.status, False, False, 0)

        bottom = Gtk.Box(spacing=8)
        self.set_btn = Gtk.Button(label="⚙️ 設定 (テーマ・大きさ)")
        self.set_btn.connect("clicked", self.on_settings)
        cb = Gtk.Button(label="🌙 閉じる")
        cb.connect("clicked", lambda *_: self.destroy())
        for b in (self.set_btn, cb):
            b.get_style_context().add_class("df-small")
            bottom.pack_start(b, False, False, 0)
        foot = Gtk.Label(label="🎀 ODAME × Claude 共同制作 🎀", xalign=1)
        foot.get_style_context().add_class("df-sub")
        bottom.pack_end(foot, False, False, 0)
        box.pack_end(bottom, False, False, 0)
        box.show_all()
        self.apply_theme()

    # 📋 一覧 (エンジンの --list・sudo は 使わない)
    def list_disks(self):
        try:
            engine_ready()
            r = subprocess.run(["bash", ENG, "--list"], stdin=subprocess.DEVNULL, capture_output=True,
                               text=True, timeout=20)
            return r.stdout
        except (OSError, subprocess.SubprocessError):
            return None

    def refresh(self, force=False):
        out = self.list_disks()
        if out is None:
            self.status.set_text("💦 ディスクの 一覧を 読めなかったよ")
            return
        if out == self.last_list and not force:
            return
        self.last_list = out
        keep = self.selected() or self.preset
        self.store.clear()
        locked = []
        for ln in out.splitlines():
            f = ln.split("\t")
            if len(f) < 5:
                continue
            st, dev, kind, size, model = f[:5]
            if st == "lock":
                locked.append(f"🔒 {dev} ({size}) {model}".rstrip())
                continue
            self.store.append([dev, "🍀 USB" if kind == "usb" else "💻 本体ディスク", dev, size, model or "(名前なし)"])
        self.lock_lbl.set_text(("いま 動いて いる システムの ディスクは 出して いないよ: " + "  ".join(locked)) if locked else "")
        if len(self.store) == 0:
            self.status.set_text("🔍 選べる ディスクが 見つからないよ (USB を 挿してね)")
        sel = self.view.get_selection()
        for row in self.store:
            if row[0] == keep:
                sel.select_iter(row.iter)
                break
        self.on_select()
        if self.preset and keep == self.preset:
            if not self.selected():
                self.status.set_text(f"🔒 {self.preset} は 選べないよ (システムの ディスク・または 見つからない)")
            self.preset = None

    def auto_refresh(self):
        if self.proc is None:
            self.refresh()
        return True

    def selected(self):
        m, it = self.view.get_selection().get_selected()
        return m[it][0] if it else None

    def on_select(self, *_a):
        dev = self.selected()
        for b in self.cards:
            b.set_sensitive(dev is not None and self.proc is None)
        if dev and self.proc is None:
            m, it = self.view.get_selection().get_selected()
            extra = "  ⚠️ パソコン本体の ディスクだよ！" if m[it][1].startswith("💻") else ""
            self.status.set_text(f"💬 {dev} ({m[it][3]}) に 何を する？{extra}")
        elif self.proc is None and len(self.store):
            self.status.set_text("🎀 ディスクを 選んでね")

    # 🚀 エンジンに その 作業 だけを たのむよ (終わるまで ボタンは お休み)
    def on_card(self, _b, mode, name):
        dev = self.selected()
        if self.proc is not None or not dev:
            return
        try:
            engine_ready()
            env = dict(os.environ, CUTE_DF_GTK=SELF)
            self.proc = subprocess.Popen(["bash", ENG, "--gtk-mode", mode, "--device", dev],
                                         env=env, stdin=subprocess.DEVNULL)
        except OSError as e:
            self.status.set_text(f"💦 起動できなかったよ: {e}")
            self.proc = None
            return
        for b in self.cards + [self.set_btn]:
            b.set_sensitive(False)
        self.view.set_sensitive(False)
        self.status.set_text(f"⏳ {dev}: {name} … ダイアログを 見てね (終わると また 押せるよ)")
        GLib.child_watch_add(GLib.PRIORITY_DEFAULT, self.proc.pid, self.on_done, name)

    def on_done(self, _pid, _status, name):
        self.proc = None
        self.view.set_sensitive(True)
        self.set_btn.set_sensitive(True)
        self.refresh(force=True)
        self.status.set_text(f"✨ {name} … おわったよ")

    # ⚙️ 設定 (テーマ・大きさ) … 小さな 画面 1 つ
    def on_settings(self, _b):
        c = read_conf()
        d = Gtk.Dialog(title="⚙️ 設定", transient_for=self, modal=True)
        d.add_buttons("やめる", Gtk.ResponseType.CANCEL, "保存", Gtk.ResponseType.OK)
        g = Gtk.Grid(column_spacing=10, row_spacing=8)
        g.set_border_width(12)
        th = Gtk.ComboBoxText()
        for k in THEMES:
            th.append(k, k)
        th.set_active_id(c.get("THEME_NAME") if c.get("THEME_NAME") in THEMES else "🎀 ゆめかわベリー")
        sz = Gtk.ComboBoxText()
        for k in SIZES:
            sz.append(k, k)
        sz.set_active_id(c.get("DIALOG_SIZE") if c.get("DIALOG_SIZE") in SIZES else "中")
        g.attach(Gtk.Label(label="🎨 テーマ", xalign=0), 0, 0, 1, 1)
        g.attach(th, 1, 0, 1, 1)
        g.attach(Gtk.Label(label="📐 大きさ", xalign=0), 0, 1, 1, 1)
        g.attach(sz, 1, 1, 1, 1)
        d.get_content_area().add(g)
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            c["THEME_NAME"] = th.get_active_id()
            c["DIALOG_SIZE"] = sz.get_active_id()
            try:
                write_conf(c)
                self.status.set_text("💾 設定を 保存したよ")
            except OSError as e:
                self.status.set_text(f"💦 保存 できなかったよ: {e}")
            self.apply_theme()
        d.destroy()


# 🚀 起動ボタン (.desktop) を 作る (--make-launcher)・前の 版と 同じ 場所
def make_launcher():
    here = os.environ.get("CUTE_FM_DIR") or os.path.dirname(SELF)
    home = os.path.expanduser("~")
    if (here + "/").startswith(os.path.join(home, ".local/share/nemo/scripts") + "/"):
        print("🚫 Nemo の スクリプトの 場所に あるので、起動ボタン (ショートカット) は 作らないよ")
        return 0
    cmd = os.environ.get("CUTE_FM_CMD") or f'python3 "{SELF}"'
    body = f"""[Desktop Entry]
Type=Application
Version=1.0
Name=Disk-format
Name[ja]=ぴかぴか Disk-format 💾
Comment=ディスクのパーティション作成・フォーマット・消去
Exec={cmd}
Path={here}
Icon=drive-harddisk
Terminal=false
StartupNotify=true
Categories=Utility;System;
Keywords=format;disk;usb;フォーマット;
X-Disk-Format=1
"""
    for d in (here, os.path.join(home, ".local/share/applications")):
        try:
            os.makedirs(d, exist_ok=True)
            p = os.path.join(d, "Disk-format.desktop")
            with open(p, "w", encoding="utf-8") as f:
                f.write(body)
            os.chmod(p, 0o755)
            subprocess.run(["gio", "set", p, "metadata::trusted", "true"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print(f"✅ 起動ボタンを作ったよ: ~{p[len(home):]}" if p.startswith(home + "/") else f"✅ 起動ボタンを作ったよ: {p}")
        except OSError:
            continue
    return 0


def main():
    args = sys.argv[1:]
    if args[:1] == ["--make-launcher"]:
        sys.exit(make_launcher())
    if args[:1] == ["--confirm"]:
        sys.exit(0 if confirm_dialog(args[1] if len(args) > 1 else "") else 1)
    if os.geteuid() == 0:
        d = Gtk.MessageDialog(message_type=Gtk.MessageType.INFO, buttons=Gtk.ButtonsType.OK,
                              text="💾 ふつうの ユーザーで 開いてね")
        d.format_secondary_text("sudo を 付けずに 開いてね。パスワードは 必要な 時に 聞くよ。")
        d.run()
        sys.exit(1)
    preset = None
    if len(args) >= 2 and args[0] == "--device":
        preset = args[1]
    DiskFormatWindow(preset).show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
