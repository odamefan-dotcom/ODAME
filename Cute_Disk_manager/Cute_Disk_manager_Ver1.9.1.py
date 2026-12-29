#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ==============================================================================
#   💽 Cute_Disk_manager  Ver.1.9.1
#   odameとAI-Claude君の共同制作
#
#   ゆめかわメディアライター Ver.8 から 生まれた 単独版 (1 つの .py)
#   ・この ファイル 1 つで 動くよ: GTK の 画面 ＋ 中に 入れた エンジン (bash)
#   ・起動の たびに エンジンを ~/.Cute-Management-Office/Cute_Disk_manager/engine/ に 取り出すよ (自分 だけ 読める 700)
#   ・設定・ログも ~/.Cute-Management-Office/Cute_Disk_manager/ (Cute シリーズの 置き場)
#   ・聞く ことは ダイアログ・作業は ターミナル (いつもの 形)
#   ・右クリック (ランチャー Ver70 から) も この Cute_Disk_manager (道具箱の Cute_Disk_manager.sh / .py)
#
#   使い方:  python3 Cute_Disk_manager.py
#
#   Ver.1.0 (2026-12-18)
#     ・💽 名前を Cute_Disk_manager に・単独で 動く 1 つの .py に
#     ・🔌 新しい カード「起動できる USB を ISO に」(USB は 読む だけ・BIOS ＋ UEFI・UDF・md5 / sha256)
#   Ver.1.9.1 (2026-12-29) GitHub に 出す 形 (コメントの 名前を「ご本人」に・動きは 同じ)
#   Ver.1.9 (2026-12-28)
#     ・🪟 2 つ目からの 画面も 前に 出る (パネルで 光る だけ だった・根こそぎ Ver.3.9.1 と 同じ 直し)
#   Ver.1.8 (2026-12-27)
#     ・🔌「起動できる USB を ISO に」を メニュー・カードから 外した (もっと 深く 調べてから・中の 係は 残す)
#   Ver.1.7 (2026-12-21)
#     ・🎀 ダイアログも GTK の 窓に (共通の ダイアログ係を 中に 入れて engine に 取り出す・色は テーマと おそろい)
#   Ver.1.6 (2026-12-19)
#     ・シャットダウンが on の 時は 成功の ダイアログが 15 秒で 閉じる
#   Ver.1.5 (2026-12-19)
#     ・設定が 保存 されて いなかったのを 直した・大きさを 変えたら すぐ 窓も 変わる
#   Ver.1.4 (2026-12-19)
#     ・ノートでも 窓が 画面に おさまる ように (つめた・ボタンの 所は スクロール)
#   Ver.1.3 (2026-12-19)
#     ・USB を ISO に: schily の mkisofs でも 組み立てられる ように
#   Ver.1.2 (2026-12-18)
#     ・🔁 ベリファイの 読み直し (エンジン)
#   Ver.1.1 (2026-12-18)
#     ・⏻ おわったら シャットダウン (スイッチ ＋ 秒数・成功した 時 だけ・カウントダウン中は やめられる)
# ==============================================================================
import os
import subprocess
import sys

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

APP_VER = "1.9.1"
APP_NAME = "Cute_Disk_manager"
SELF = os.path.abspath(__file__)
DM_HOME = os.path.join(os.path.expanduser("~"), ".Cute-Management-Office", "Cute_Disk_manager")
MW = os.path.join(DM_HOME, "engine", "disk_manager.sh")
CONF = os.path.join(DM_HOME, "settings.conf")
LOG_DIR = os.path.join(DM_HOME, "logs")

DLG = os.path.join(DM_HOME, "engine", "cute_gtk_dialog.py")
DLG_CSS = os.path.join(DM_HOME, "dialog.css")

# 🔧 中に 入れた エンジン (bash)・merge で 入るよ (src から 直接 動かす 時は 横の disk_manager.sh)
ENGINE = r"""#!/usr/bin/env bash
# ==============================================================================
#   💽 Cute_Disk_manager  Ver.1.7  (エンジン)
#   🎀 odameとAI-Claude君の共同制作 🎀
#
#   ゆめかわメディアライター Ver.8 から 生まれた 単独版
#   (右クリックの 道具箱 (ランチャー Ver70 から) も ゆめかわ では なく この Cute_Disk_manager)
#   ・Cute_Disk_manager.py の 中に 入って いて、起動の たびに
#     ~/.Cute-Management-Office/Cute_Disk_manager/engine/ に 取り出されるよ
#   ・設定・ログは ~/.Cute-Management-Office/Cute_Disk_manager/ (Cute シリーズの 置き場)
#
#   Ver.1.7 (2026-12-21)
#     ・🎀 ダイアログを GTK の 窓に (Cute シリーズ 共通の ダイアログ係・書き方は zenity と 同じ)
#       色は 画面の テーマと おそろい (管理室の dialog.css)・GTK が 使えない 時 だけ zenity
#   Ver.1.6 (2026-12-19)
#     ・シャットダウンが on の 時は 成功の ダイアログを 15 秒で 閉じる (OK 待ちで シャットダウン しなかった)
#   Ver.1.5 (2026-12-19)
#     ・設定 (テーマ・大きさ・ターミナル) が 保存 されて いなかったのを 直した
#   Ver.1.4 (2026-12-19)
#     ・ノートでも 窓が 画面に おさまる ように
#     ・USB を ISO に: genisoimage が schily の mkisofs の PC でも 組み立てられる ように
#   Ver.1.2 (2026-12-18)
#     ・🔁 ベリファイは 32 MB ずつ・合わない 所は 少し 待って 4 回まで 読み直す (焼いた すぐ あとの 読み まちがいで 失敗に しない)
#
#   Ver.1.0 (2026-12-18・ご本人「右クリックメニューに なっているけど 単独も」)
#     ・💽 名前を Cute_Disk_manager に・1 つの .py に (GTK の 画面 ＋ この エンジン)
#     ・🔌 新しい しごと「起動できる USB を ISO に」(--mode usb2iso)
#       USB は 読む だけ・CUTE_RESCUE / Windows / Linux (GRUB) / ISO を そのまま 書いた USB を 見分ける
#       UDF ＋ ISO9660 レベル 3 ＋ El Torito (BIOS ・ UEFI)・md5 / sha256 も 作る
#
# ------------------------------------------------------------------------------
#   ここから 下は ゆめかわメディアライター Ver.8 の 説明
# ------------------------------------------------------------------------------
#
#   できること
#     1) 📁 フォルダーから ISO を作る (4GB を超えるファイルも OK・レベル3)
#     2) 💿 ディスクの吸い出し (ddrescue で生イメージ・傷に強い)
#     3) 🚀 ISO を USB メモリ / SD カードに書き込む (かんたん版・ベリファイ付き)
#     4) 💿 ISO を DVD / BD ディスクに焼く (ベリファイ付き)
#     5) 🎨 テーマとダイアログの大きさを変える
#     6) 🖥️ ドライブに入れた ディスクを QEMU で 起動して 見る (読む だけ・UEFI / BIOS)
#     7) 🧽 書き換えできる ディスク (BD-RE・DVD-RW・DVD+RW・CD-RW) を 消す (フォーマット)
#     8) 📂 ディスクに ファイルを 足す (追記・R でも 閉じて いなければ OK・データ用)
#
#   Nemo の右クリックから (見本は Nemo アクション管理室で登録してね・Ver.4 から 項目は 1 つ)
#     Exec … media_writer.sh --mode auto --here %P --path %F
#     ・フォルダーの背景 … メニューが開くよ
#     ・フォルダー       … そのフォルダーから ISO を作るよ
#     ・ISO ファイル     … そのISOを DVD / BD に焼くよ
#
#   Ver.8 の変更点 (2026-12-16・ご本人「linux K3b に 近く したいな」)
#     ・⏳ 進み具合は GTK の 画面で、溜まって いく ゲージ (左右に 動かない)・速さ・残り時間・ドライブの ためこみ
#       (GTK が 使えない 時は zenity の ゲージ・こちらも 溜まって いく だけ)
#     ・💿 焼く 画面を 1 つに (ISO・ドライブ・速さ・ベリファイ・枚数)
#     ・🧽 書きこみ済みの RW は、先に 消す 手順を はっきり 分けてから 焼く
#     ・⏏️ 使えない ディスク (書きこみ済みの R・入りきらない・焼けなかった・ベリファイ 失敗) は トレイを 開ける
#     ・🧲 「ディスクを ISO に」: ディスクの 名前で 保存・進み具合と 残り時間・読み取りを 速く
#     ・💾 USB みたいに 使える ディスク (UDF): BD-RE・DVD-RAM・DVD±RW に Nemo で コピー＆ペースト
#
#   Ver.5 の変更点 (2026-12-16)
#     ・🎀 メニューは GTK の はじめの 画面 (media_writer_gtk.py) に (ご本人「ゆめかわ 改造で GTK 形式で 初期画面が ほしい」)
#       カードを 押すと その 仕事 だけを する (--mode usb / rescue / qemu / erase / add / settings)・作業中は ボタンを お休み
#       画面や python3-gi が 無い 時は 前の ダイアログの メニュー (CUTE_MEDIA_NO_GTK=1 でも)
#     ・📌 右クリックは 今まで どおり (フォルダー → ISO・ISO → 焼く) ＋ img → USB に 書く
#     ・⚙️ 設定 だけの 時は パスワードを 聞かない・ターミナルも 開かない
#
#   Ver.4 の変更点 (2026-12-16)
#     ・🧽 書きこみ済みの ディスクを 消せる (ご本人「書きこみ して ある ものは 消去 (フォーマット) できる ように」)
#       かんたん消去 (速い) と しっかり フォーマット (全部・時間が かかる) から えらぶ・消す 前に 1 回 確かめるよ
#       書き換えできない ディスク (BD-R・DVD-R・CD-R) は 消せないので、そう 知らせるよ
#     ・💿 焼く 時に R / RW を 自動で 見分けて、書きこめる 状態に してから 焼く (ご本人「自動で R/RW 認識して 書き込み可能化」)
#       RW … 書きこみ済みは 自動で 消す (1 回 だけ 確かめる)・フォーマット前の BD-RE は 自動で フォーマット
#       R  … まっさら なら そのまま 焼く・書きこみ済みは ISO は 焼けない (起動 しない ため) と 知らせる
#     ・📂 ディスクに ファイルを 足す (追記) (ご本人「R でも 書きこみ 可能な 状態なら」)
#       閉じて いない R や RW に、前の 中身を 残した まま ファイル・フォルダーを 足す (また 足せる)・空きも 確かめる
#     ・📏 大きさは ディスクの 箱と 同じ 単位 (1GB = 1000MB・BD 25GB は 25.0GB)・焼く 前に ISO が 入りきるか 確かめる
#     ・⚡ 最高速: BD / DVD-RAM は ドライブの 「焼きながら 確かめ」 を 止めて 最高速・吸い出しも ドライブを 最高速に
#     ・🔍 ベリファイを 全部に: 吸い出し (もう一度 読んで くらべる)・ファイルを 足す (MD5)・フォルダーから ISO (中身を 元と くらべる)
#     ・📝 エラーログを くわしく: ドライブ・ディスクの ようす・大きさ・作業ごとの 時間・ホームの 場所は ~ に (持ち主の 名前を 出さない)
#       ターミナルの 表示用の 色や 書き直しの 文字は 取り除いて 読みやすく・消した あとの ディスクの ようすも 残す
#     ・🫧 完全消去を 作り直し (ご本人「完全消去を 選んでも 全部は 消去して いないかも」)
#       前は DVD+RW / BD-RE / DVD-RAM で -format full (形を 作り直す だけで、前の 中身が 残る ことが あった)
#       今は 0 で 最初から 最後まで 全部 上書きして、全部 読み直して 0 か 確かめる
#       CD-RW・DVD-RW は ドライブの 全部 消去 (-blank all / deformat) の あと、まっさらに なったか 確かめる
#     ・🔑 ターミナルが 無い 時に 焼く 作業で「sudo: パスワードが必要です」に なる ことが あった → 見えない ターミナルで 動かす
#     ・💿 「Cannot open busy device」(ドライブ 使用中) で 焼けなかった → 自動で マウントされた ディスクを 外して、待って やり直す
#       ディスクが 読めない 時は 焼かずに 止まって、使用中 か ディスク 無し かを 知らせる (前は 読めなくても 焼き始めて いた)
#       まっさらな ディスクは 大きさ 0 で 「無い」と 思って 20 秒 待って いた → xorriso で 見て すぐ 進む
#     ・⚙️ 設定に「🖥️ ターミナル on / off」と「📝 ログの 場所を 開く」を 追加 (ご本人)
#     ・📌 右クリックの 項目を 1 つに まとめた (ご本人「3 つ 別れて いるけど 1 つに」)
#       背景 → メニュー・フォルダー → ISO を 作る・ISO → 焼く (--mode auto で 自動で 決める)
#     ・⏳ 焼く・消す・足す・ベリファイの 進み具合を 「何 MB / 何 %・速さ」で 画面と ターミナルに 出す
#       (ご本人「消去 始まっても なかなか 終わらない・書き込みも 始まらない」・前は 何も 出なかった)
#     ・⚙️ メニューに いつも 見える「⚙️ 設定」ボタン (一覧の 下に かくれて 見えなかった)
#     ・💿 焼いた あと トレイが 出た まま「ディスクを 認識できなかった」→ まず 出し入れ しないで 読む・
#       自動で 閉じられない ドライブ (ノート PC) は「押して 閉じてね」と 聞いて 待つ
#
#   Ver.3 の変更点 (2026-12-15)
#     ・🖥️ ドライブに入れた DVD / BD を そのまま QEMU で 起動して 見られる (ご本人)
#       焼いた ディスクが 起動 するか、PC を 再起動 しないで 確かめられるよ
#       ディスクは 読む だけ (QEMU には 読み専用の CD として 渡す)・QEMU は 窓で 開くよ
#       UEFI / BIOS を えらべる・閉じたら えらぶ 画面に 戻るよ・QEMU が 無い 時は 入れるよ
#       (セキュアブートは 見ない・ふつうの UEFI で 起動するよ)
#
#   Ver.2 の変更点
#     ・📦 cute-odame_toolbox (Nemo右クリック統合) に仲間入り。右クリック3か所に対応
#     ・📂 ISO や吸い出したイメージは「作業した場所」(右クリックしたフォルダー) が最初の保存先に
#     ・📝 ログはエラーの時だけ ~/.Cute-Management-Office/cute-Right-Handmenu/logs に作るよ (前の ~/.config/cute_media_writer.log は片付けるよ)
#     ・⏹️ 進み具合の画面で「キャンセル」すると、裏の dd / ddrescue / xorriso もちゃんと止まるように
#     ・🛡️ ISO が入っている USB 自身は、書き込み先に選べないように (書きながら自分を壊すのを防ぐよ)
#     ・🖥️ ターミナルの目印をこのツール専用 (CUTE_MEDIA_IN_TERM) に。ターミナルで実況もするよ
#     ・🌙 Ctrl+C の時もお見送りとお掃除をするよ
#     ・📐 ダイアログの大きさ (小・中・大) を設定で変えられるように
#     ・🔒 プロテクト (CSS / AACS) を外す機能は入れないよ。吸い出しは ddrescue の生コピーだけ
#       (暗号化されたディスクは、暗号化されたまま写るよ)
#
#   使い方
#     bash media_writer.sh                          … メニューから選ぶ
#     bash media_writer.sh --mode iso  --path フォルダー
#     bash media_writer.sh --mode burn --path ファイル.iso
# ==============================================================================


# ------------------------------------------------------------------------------
# 🎛️ スイッチ
# ------------------------------------------------------------------------------
TERMINAL_AUTO_START=1          # 1: ダブルクリック・右クリックの時にターミナルを開く (実況係) / 0: 開かない
TERM_SIZE="90x26"              # ターミナルの大きさ (横x縦)
ERR_LOG_ON=1                   # 1: エラーの時だけログを残す / 0: エラーでも残さない
APP_VER="1.9.1"
APP_NAME="Cute_Disk_manager"
DM_HOME="$HOME/.Cute-Management-Office/Cute_Disk_manager"

# 🎀 [GTK] ダイアログは GTK の 窓 (cute_gtk_dialog.py)・使えない 時 だけ 今まで どおり zenity
#   探す 順: 環境変数 CUTE_GTK_DIALOG → 道具箱 /usr/local/bin/cute-odame_toolbox/cute_gtk_dialog.py
#   CUTE_GTK_OFF=1 で 前の zenity に できるよ・書き方は zenity と 同じ (答えの 番号も 同じ)
cute_gtk_dialog_pick() {
    local _f _py
    for _f in "${CUTE_GTK_DIALOG:-}" /usr/local/bin/cute-odame_toolbox/cute_gtk_dialog.py; do
        [ -n "$_f" ] && [ -r "$_f" ] || continue
        for _py in /usr/bin/python3 python3; do
            if "$_py" -c 'import gi; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk' >/dev/null 2>&1; then
                CUTE_GTK_PY="$_py"; CUTE_GTK_DIALOG="$_f"; return 0
            fi
        done
        return 1
    done
    return 1
}
if [ -z "${CUTE_GTK_OFF:-}" ] && cute_gtk_dialog_pick; then
    export CUTE_GTK_DIALOG
    zenity() { "$CUTE_GTK_PY" "$CUTE_GTK_DIALOG" "$@"; }
fi
# 🎨 [1.7] ダイアログの 色は 画面の テーマと おそろい (画面が 作る dialog.css)
if [ -z "${CUTE_GTK_CSS:-}" ] && [ -r "$DM_HOME/dialog.css" ]; then export CUTE_GTK_CSS="$DM_HOME/dialog.css"; fi


# ------------------------------------------------------------------------------
# 📨 引数の読み取り
#   --here <フォルダー>  作業した場所 (保存先の最初の場所)
#   --mode menu|iso|burn  何をするか
#   --path <パス>         右クリックで選んだフォルダー / ISO
# ------------------------------------------------------------------------------
_START_PWD="$(pwd -P)"
HERE_ARG=""
MODE_ARG="menu"
PATH_ARG=""
while [ $# -gt 0 ]; do
    case "$1" in
        --here) shift; HERE_ARG="${1:-}"; [ $# -gt 0 ] && shift ;;
        --mode) shift; MODE_ARG="${1:-menu}"; [ $# -gt 0 ] && shift ;;
        --path) shift; PATH_ARG="${1:-}"; [ $# -gt 0 ] && shift ;;
        -*)     shift ;;
        *)      [ -z "$PATH_ARG" ] && PATH_ARG="$1"; shift ;;
    esac
done

# Nemo の「スクリプト」から起動された時は、選んだものが入っているよ
if [ -z "$PATH_ARG" ] && [ -n "${NEMO_SCRIPT_SELECTED_FILE_PATHS:-}" ]; then
    PATH_ARG="${NEMO_SCRIPT_SELECTED_FILE_PATHS%%$'\n'*}"
fi
# 名前だけの時は、起動したフォルダーを基準にフルパスへ
if [ -n "$PATH_ARG" ] && [ "${PATH_ARG:0:1}" != "/" ]; then
    PATH_ARG="$_START_PWD/$PATH_ARG"
fi

# 📂 作業した場所: ① --here → ② 選んだものの親フォルダー → ③ いまいるフォルダー
if [ -n "$HERE_ARG" ] && [ -d "$HERE_ARG" ]; then
    WORK_HERE="$(cd -- "$HERE_ARG" && pwd -P)"
elif [ -n "$PATH_ARG" ] && [ -d "$(dirname -- "$PATH_ARG")" ]; then
    WORK_HERE="$(cd -- "$(dirname -- "$PATH_ARG")" && pwd -P)"
else
    WORK_HERE="$_START_PWD"
fi
# 書き込めない場所 (道具箱など) の時は、ホームにするよ
[ -w "$WORK_HERE" ] || WORK_HERE="$HOME"

# [Ver.4] auto: 右クリックの 項目 1 つで、選んだ ものを 見て 決めるよ (フォルダー → ISO 作成・ISO → 焼く・ほか → メニュー)
if [ "$MODE_ARG" = auto ]; then
    # 🐛 [Ver.5] 背景を 右クリック した 時、Nemo は %F に「今の フォルダー」を 入れて くる → ISO 作成と まちがえて いた
    #   (ご本人「ターミナルが 先に 開く」) → %P (今の フォルダー) と 同じ なら 何も 選んで いない (メニュー)
    if [ -n "$PATH_ARG" ] && [ -n "$HERE_ARG" ] && [ -d "$PATH_ARG" ] \
        && [ "$(readlink -f -- "$PATH_ARG")" = "$(readlink -f -- "$HERE_ARG")" ]; then
        PATH_ARG=""
    fi
    if [ -n "$PATH_ARG" ] && [ -d "$PATH_ARG" ]; then MODE_ARG=iso
    elif [ -n "$PATH_ARG" ] && [ -f "$PATH_ARG" ] && case "$PATH_ARG" in *.iso|*.ISO) true ;; *) false ;; esac; then MODE_ARG=burn
    elif [ -n "$PATH_ARG" ] && [ -f "$PATH_ARG" ] && case "$PATH_ARG" in *.img|*.IMG) true ;; *) false ;; esac; then MODE_ARG=usb   # [Ver.5] img → USB に 書く
    else MODE_ARG=menu
    fi
fi
# [Ver.5] GTK の はじめの 画面の ボタンから 来る 仕事 (usb・rescue・qemu・erase・add・settings) も 受けるよ
case "$MODE_ARG" in menu|iso|burn|usb|rescue|qemu|erase|add|udf|settings) ;; *) MODE_ARG="menu" ;; esac     # 🔌 [1.8] usb2iso は 外した (メニューに 戻る)

# 🎀 [Ver.5] メニューの 時は GTK の はじめの 画面を 出すよ (ご本人「GTK 形式で 初期画面が ほしい」)
#   画面が 無い・python3-gi が 無い 時は、今まで どおりの ダイアログの メニュー
#   (CUTE_MEDIA_NO_GTK=1 で 前の メニューに できるよ)
#   python は /usr/bin/python3 (システムの もの・gi が 入って いる) を 先に 使うよ (PATH の 別の python には gi が 無い ことが ある)
CUTE_GTK_WHY=""
if [ "$MODE_ARG" = menu ] && [ -z "${CUTE_MEDIA_NO_GTK:-}" ] && [ -z "${CUTE_MEDIA_FROM_GTK:-}" ]; then
    _gtk="${CUTE_DM_GTK:-$(dirname -- "$(readlink -f -- "$0")")/Cute_Disk_manager.py}"
    if [ -z "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then CUTE_GTK_WHY="画面 (DISPLAY) が 無い"
    elif [ ! -f "$_gtk" ]; then CUTE_GTK_WHY="Cute_Disk_manager.py が 見つからない"
    else
        for _py in /usr/bin/python3 python3; do
            if "$_py" -c 'import gi; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk' >/dev/null 2>&1; then
                exec "$_py" "$_gtk" --here "$WORK_HERE"
            fi
        done
        CUTE_GTK_WHY="python3-gi (GTK) が 使えない"
    fi
fi


# ------------------------------------------------------------------------------
# 🖥️ ターミナル自動起動 (このツール専用の目印 CUTE_MEDIA_IN_TERM を使うよ)
# ------------------------------------------------------------------------------
# [Ver.4] 設定 (🎨 設定 → 🖥️ ターミナル) で 決めた on / off を、ここで 先に 読むよ
if [ -f "$DM_HOME/settings.conf" ]; then
    case "$(sed -n 's/^TERMINAL_AUTO_START="\{0,1\}\([01]\)"\{0,1\}$/\1/p' "$DM_HOME/settings.conf" 2>/dev/null | tail -n 1)" in
        0) TERMINAL_AUTO_START=0 ;;
        1) TERMINAL_AUTO_START=1 ;;
    esac
fi
if [ "$TERMINAL_AUTO_START" -eq 1 ] && [ -z "${CUTE_MEDIA_IN_TERM:-}" ] && [ ! -t 0 ] && [ "$MODE_ARG" != settings ] \
    && command -v gnome-terminal >/dev/null 2>&1; then
    export CUTE_MEDIA_IN_TERM=1
    _pass=(--here "$WORK_HERE" --mode "$MODE_ARG")
    [ -n "$PATH_ARG" ] && _pass+=(--path "$PATH_ARG")
    # [Ver.5] --wait: GTK の 画面が 「終わった」を 知る ため (ターミナルが 閉じるまで 待つ)
    exec gnome-terminal --wait --geometry="$TERM_SIZE" --working-directory="$WORK_HERE" -- bash "$0" "${_pass[@]}"
fi
# 🖥️ [Ver.4] それでも ターミナルが 無い 時は、見えない ターミナル (script) の 中で 動かすよ
#   sudo の 合格は ターミナルごとに 覚えるので、ターミナルが 無いと 裏で 動く 作業 (焼く・消す など) で
#   「sudo: パスワードが必要です」に なる ことが あった (ご本人の ログ 2026-12-16)
#   パスワードは ダイアログで 1 回 だけ 聞くよ (見えない ターミナルには 聞かない)
if [ -z "${CUTE_MEDIA_PTY:-}" ] && [ ! -t 0 ] && command -v script >/dev/null 2>&1; then
    export CUTE_MEDIA_PTY=1
    _pass=(--here "$WORK_HERE" --mode "$MODE_ARG")
    [ -n "$PATH_ARG" ] && _pass+=(--path "$PATH_ARG")
    _fifo="$(mktemp -u "${TMPDIR:-/tmp}/cute-media-pty.XXXXXXXX")"
    if mkfifo -m 600 "$_fifo" 2>/dev/null; then
        exec 0<>"$_fifo"                 # 何も 来ない・終わらない 入り口 (script が すぐ 終わらない ように)
        rm -f -- "$_fifo"
        exec script -qec "$(printf '%q ' bash "$0" "${_pass[@]}")" /dev/null
    fi
fi
cd -- "$WORK_HERE" 2>/dev/null || cd -- "$HOME" || exit 1


# ------------------------------------------------------------------------------
# 🎨 パステルカラー (太字は使わないよ)
# ------------------------------------------------------------------------------
PINK=$'\033[38;5;218m'
LAVENDER=$'\033[38;5;183m'
MINT=$'\033[38;5;158m'
SKY=$'\033[38;5;153m'
LEMON=$'\033[38;5;229m'
PEACH=$'\033[38;5;223m'
GRAY=$'\033[38;5;250m'
NC=$'\033[0m'

say() { echo -e "$*" >&2; }     # ターミナルの実況 (進み具合の画面とまざらないように、エラー出力の方へ出すよ)


# ------------------------------------------------------------------------------
# 🧹 後片付け・お見送り・Ctrl+C
# ------------------------------------------------------------------------------
JOB_LOG="$(mktemp "${TMPDIR:-/tmp}/cute-media-job.XXXXXXXX")"   # 作業中だけの一時ログ (終わったら消すよ)
KEEPALIVE_PID=""
JOB_PID=""
JOB_FIFO=""
RC_FILE=""
ERR_LOG_DIR="$DM_HOME/logs"
ERR_SAVED=""

# 子どもの子どもまで、まとめて止めるよ (sudo で動かした dd も、sudo が止めてくれるよ)
kill_tree() {
    local p="$1" c
    for c in $(pgrep -P "$p" 2>/dev/null); do kill_tree "$c"; done
    kill -TERM "$p" 2>/dev/null
}

cleanup() {
    [ -n "$JOB_PID" ] && kill -0 "$JOB_PID" 2>/dev/null && kill_tree "$JOB_PID"
    [ -n "$KEEPALIVE_PID" ] && kill "$KEEPALIVE_PID" 2>/dev/null
    declare -F u2i_cleanup >/dev/null && [ -n "${U2I_W:-}${U2I_MOUNTS[*]:-}" ] && u2i_cleanup
    rm -f -- "$JOB_LOG" "$JOB_FIFO" "$RC_FILE" 2>/dev/null
}

goodbye() {
    say ""
    say "${PINK}  ╭──────────────────────────────────────────╮${NC}"
    say "${PINK}  │  💽 Cute_Disk_manager おしまい🌙           │${NC}"
    say "${PINK}  │  🧹 作業場所はお掃除したよ                 │${NC}"
    say "${LAVENDER}  │     🎀 ODAME × Claude 共同制作 🎀        │${NC}"
    say "${PINK}  ╰──────────────────────────────────────────╯${NC}"
    if [ -n "$ERR_SAVED" ]; then
        say "${LEMON}  📝 エラーのログ: ${ERR_SAVED}${NC}"
    fi
    # 自動で開いたターミナルの時だけ、Enter を待つよ (すぐ閉じて見えないのを防ぐため)
    if [ -n "${CUTE_MEDIA_IN_TERM:-}" ] && [ -t 0 ]; then
        # 🐛 [Ver.1.6] シャットダウンが on の 時は 15 秒で 自分で 閉じる (Enter 待ちで GTK の カウントダウンが 始まらなかった)
        if declare -F dm_shutdown_on >/dev/null && dm_shutdown_on; then
            read -r -t 15 -p "👉 シャットダウンが on なので 15 秒で 閉じるよ (Enter で すぐ)..." _ || true
        else
            read -r -p "👉 Enter キーを押すと閉じるよ..." _ || true
        fi
    fi
}

on_exit() {
    cleanup
    goodbye
}

on_ctrl_c() {
    trap - INT
    say "\n${LAVENDER}  🌙 Ctrl+C で止めたよ。動いていた作業も止めて、お掃除しておくね${NC}"
    exit 130
}

trap on_exit EXIT
trap on_ctrl_c INT
trap 'exit 143' TERM HUP


# ------------------------------------------------------------------------------
# 📝 エラーの時だけ、ログを1つ残すよ
#   使い方: save_error_log "何が起きたか"
# ------------------------------------------------------------------------------
save_error_log() {
    [ "$ERR_LOG_ON" = "1" ] || return 0
    [ -n "$ERR_SAVED" ] && return 0                     # 1回の実行で1つだけ
    mkdir -p -- "$ERR_LOG_DIR" 2>/dev/null || return 0
    ls -1t "$ERR_LOG_DIR"/*.log 2>/dev/null | tail -n +2 | while IFS= read -r _o; do rm -f -- "$_o"; done   # エラーログは 2 つまで (今から作る 1 つ ＋ 前の 1 つ)
    local f
    f="$ERR_LOG_DIR/Cute_Disk_manager_$(date +%Y%m%d_%H%M%S).log"
    {
        echo "════════════════════════════════════════════════════"
        echo "  💽 Cute_Disk_manager Ver.${APP_VER} エラーログ"
        echo "════════════════════════════════════════════════════"
        echo "  日時         : $(date '+%F %T')"
        echo "  何が起きたか : $1"
        echo "  モード       : ${MODE_ARG} / メニュー: ${CHOICE:-ー}"
        echo "  作業した場所 : ${WORK_HERE}"
        echo "  選んだもの   : ${PATH_ARG:-ー}"
        echo "  パソコン     : $(. /etc/os-release 2>/dev/null; echo "${PRETTY_NAME:-不明}") / Linux $(uname -r)"
        echo "  ターミナル   : $(ps -o tty= -p $$ 2>/dev/null | tr -d ' ')$( [ -n "${CUTE_MEDIA_PTY:-}" ] && echo ' (見えない ターミナル)')"
        log_media_info
        echo ""
        echo "──── 作業の記録 ────────────────────────────"
        cat -- "$JOB_LOG" 2>/dev/null
        echo "════════════════════════════════════════════════════"
        echo "  🎀 ODAME × Claude 共同制作 🎀"
    } 2>/dev/null | log_clean > "$f" 2>/dev/null || return 0
    ERR_SAVED="$f"
}

# 📝 [Ver.4] エラーログを 読みやすく するよ
#   ・ddrescue や xorriso の 書き直し (\r) は 行に 分けて、色の 文字は 取り除く・同じ 行が 続く 時は 1 つに
#   ・ホームの 場所は ~ に (持ち主の 名前を ログに 出さない)
log_clean() {
    local h="${HOME%/}"
    sed -e 's/\r/\n/g' | sed -e 's/\x1b\[[0-9;?]*[A-Za-z]//g' \
        | awk -v h="$h" 'h != "" && h != "/" { while ((i = index($0, h)) > 0) $0 = substr($0, 1, i - 1) "~" substr($0, i + length(h)) } $0 != prev { print } { prev = $0 }'
}

# 📝 [Ver.4] エラーログに ドライブと ディスクの ようすを 書くよ (読む だけ)
log_media_info() {
    local dev="${TARGET:-${DISC_DEV:-}}" f
    echo ""
    echo "──── ドライブ・ディスク ────────────────────"
    if [ -n "$dev" ]; then
        echo "  書きこみ先 / 読み元 : $dev"
        if [ -b "$dev" ]; then
            echo "  ドライブ     : $(lsblk -dn -o VENDOR,MODEL,REV "$dev" 2>/dev/null | sed 's/  */ /g;s/^ //')"
        fi
    fi
    [ -n "${DISC_TYPE:-}" ] && echo "  ディスク     : ${DISC_TYPE} / ${DISC_STATUS:-ー} (書き換え ${DISC_RW:-ー}・追記 ${DISC_APPEND:-ー})"
    [ -n "${DISC_CAP:-}" ] && echo "  大きさ       : $(disc_size "$DISC_CAP") (空き $(disc_size "${DISC_FREE:-0}"))"
    for f in "${ISO_FILE:-}" "${ISO_OUT:-}" "${OUT_ISO:-}"; do
        [ -n "$f" ] && [ -f "$f" ] && echo "  ファイル     : $f ($(disc_size "$(stat -c '%s' "$f" 2>/dev/null)")・$(stat -c '%s' "$f" 2>/dev/null) バイト)"
    done
    [ -n "${MAP_OUT:-}" ] && [ -f "$MAP_OUT" ] && echo "  マップ       : $MAP_OUT (読めなかった $(rescue_bad_bytes "$MAP_OUT") バイト)"
    return 0
}

# 作業の記録 (一時ログ) に書くよ
jlog() { printf '[%s] %s\n' "$(date '+%F %T')" "$*" >> "$JOB_LOG" 2>/dev/null; }


# ------------------------------------------------------------------------------
# 🎀 オープニング
# ------------------------------------------------------------------------------
clear 2>/dev/null
say ""
say "${PINK}  ╭──────────────────────────────────────────╮${NC}"
say "${PINK}  │     💽  Cute_Disk_manager Ver.${APP_VER}  💽       │${NC}"
say "${PINK}  │    ISO作成・吸い出し・USB/ディスク書き込み   │${NC}"
say "${LAVENDER}  │      🎀 ODAME × Claude 共同制作 🎀       │${NC}"
say "${PINK}  ╰──────────────────────────────────────────╯${NC}"
say "${GRAY}  📂 作業した場所: ${WORK_HERE}${NC}"
say "${GRAY}  えらぶのはダイアログ、ターミナルは実況係だよ ☕${NC}"
say ""

command -v zenity >/dev/null 2>&1 || {
    say "${PEACH}💦 ダイアログ (GTK・zenity) が 使えないので、画面を出せないよ。sudo apt install python3-gi zenity で入れてね${NC}"
    jlog "zenity が見つかりません"
    save_error_log "zenity が見つかりません"
    exit 1
}


# ------------------------------------------------------------------------------
# 🔑 sudo の準備 (鍵束 → ターミナル → ダイアログ の順に試すよ)
# ------------------------------------------------------------------------------
cute_sudo_unlock() {
    sudo -n true 2>/dev/null && return 0
    local pw=""
    if command -v secret-tool >/dev/null 2>&1; then
        pw="$(secret-tool lookup service cute-sudo-password user "$USER" 2>/dev/null)"
    fi
    if [ -n "$pw" ]; then
        printf '%s\n' "$pw" | sudo -S -p '' -v 2>/dev/null
    fi
    pw=""                                                   # すぐに忘れるよ
    sudo -n true 2>/dev/null && return 0
    if [ -t 0 ] && [ -z "${CUTE_MEDIA_PTY:-}" ]; then
        say "${SKY}🔑 管理者のパスワードを入れてね (入力中の文字は見えないよ)${NC}"
        sudo -v && return 0
    else
        # ターミナルが無い時は、ダイアログで聞くよ
        zenity --password --title="🔑 sudo のパスワード" 2>/dev/null | sudo -S -p '' -v 2>/dev/null
    fi
    sudo -n true 2>/dev/null
}

cute_sudo_keepalive() {
    ( while kill -0 "$$" 2>/dev/null; do sudo -n true 2>/dev/null; sleep 50; done ) &
    KEEPALIVE_PID=$!
}

say "${SKY}🔑 sudo の準備をしているよ...${NC}"
if [ "$MODE_ARG" != settings ] && ! cute_sudo_unlock; then      # [Ver.5] 設定 だけの 時は パスワードを 聞かない
    say "${PEACH}❌ sudo の認証に失敗したよ${NC}"
    zenity --error --title="🔑 sudo" --text="sudo の認証に失敗しました。" --width=320 2>/dev/null
    jlog "sudo の認証に失敗"
    save_error_log "sudo の認証に失敗しました"
    exit 1
fi
[ "$MODE_ARG" = settings ] || cute_sudo_keepalive
say "${MINT}   ✅ OK${NC}"


# ------------------------------------------------------------------------------
# 📦 必要なツールの確認・導入 (足りない時だけ入れるよ)
#   xorriso … ISO作成・ディスク書き込み / gddrescue … 吸い出し / eject … トレイの出し入れ
# ------------------------------------------------------------------------------
pkg_installed() {
    dpkg-query -W -f='${Status}' "$1" 2>/dev/null | grep -q '^install ok installed'
}

NEED_PKGS=()
[ "$MODE_ARG" = settings ] || for p in xorriso gddrescue eject pv $( [ "$MODE_ARG" = udf ] && echo udftools ) $( [ "$MODE_ARG" = usb2iso ] && echo genisoimage wimtools dosfstools mtools grub-common grub-pc-bin ); do     # pv … [Ver.4] ベリファイの 進み具合 (無くても 動くよ)・udftools … [Ver.8] USB みたいな ディスク
    pkg_installed "$p" || NEED_PKGS+=("$p")
done
if [ "${#NEED_PKGS[@]}" -gt 0 ]; then
    say "${LEMON}📦 足りない道具を入れるね: ${NEED_PKGS[*]}${NC}"
    sudo -n apt-get update >>"$JOB_LOG" 2>&1 || say "${PEACH}   ⚠️ apt update に失敗したよ (続けるね)${NC}"
    sudo -n apt-get install -y "${NEED_PKGS[@]}" >>"$JOB_LOG" 2>&1 || say "${PEACH}   ⚠️ 入らなかった道具があるよ${NC}"
    for p in xorriso gddrescue; do
        if ! pkg_installed "$p"; then
            say "${PEACH}❌ 必要な道具 $p を入れられなかったよ${NC}"
            jlog "必須パッケージ $p を導入できませんでした"
            save_error_log "必要な道具 ($p) を入れられませんでした"
            zenity --error --text="必要な道具 ($p) を入れられませんでした。" --width=340 2>/dev/null
            exit 1
        fi
    done
    say "${MINT}   ✅ そろったよ${NC}"
fi


# ------------------------------------------------------------------------------
# ⚙️ 設定 (テーマとダイアログの大きさだけ。設定を保存した時だけファイルができるよ)
# ------------------------------------------------------------------------------
CONFIG_FILE="$DM_HOME/settings.conf"

THEME_NAME="🎀 ゆめかわベリー"
DIALOG_SIZE="中"

# 設定ファイルは source せず、1行ずつ確かめながら読むよ (中身が実行されないように)
load_config() {
    [ -f "$CONFIG_FILE" ] || return 0
    local k v
    while IFS='=' read -r k v || [ -n "$k" ]; do
        v="${v%\"}"; v="${v#\"}"
        case "$k" in
            THEME_NAME)  [ -n "$v" ] && THEME_NAME="$v" ;;
            DIALOG_SIZE) case "$v" in 小|中|大) DIALOG_SIZE="$v" ;; esac ;;
            TERMINAL_AUTO_START) case "$v" in 0|1) TERMINAL_AUTO_START="$v" ;; esac ;;
        esac
    done < "$CONFIG_FILE"
}

# [Ver.4] 設定を 全部 まとめて 保存するよ
save_config() {
    mkdir -p "$(dirname -- "$CONFIG_FILE")"
    {
        printf 'THEME_NAME="%s"\n' "$THEME_NAME"
        printf 'DIALOG_SIZE="%s"\n' "$DIALOG_SIZE"
        printf 'TERMINAL_AUTO_START="%s"\n' "$TERMINAL_AUTO_START"
        # 🐛 [Ver.1.5] シャットダウンの 行が 無いと grep が「無い」(1) を 返して 下の mv が 動かず、保存 されて いなかった
        #   (ご本人 2026-12-19「設定が うまく いかない・保存 されない」・Ver.1.1 から)
        grep -E '^SHUTDOWN_(ENABLED|SECONDS)=' "$CONFIG_FILE" 2>/dev/null || true     # ⏻ GTK の 画面の シャットダウンの 設定は 残す
    } > "$CONFIG_FILE.new" && mv -f -- "$CONFIG_FILE.new" "$CONFIG_FILE"
}

# [Ver.4] 🖥️ ターミナル (実況係) の on / off
do_terminal_setting() {
    local now pick
    [ "$TERMINAL_AUTO_START" = 1 ] && now="on (開く)" || now="off (開かない)"
    pick=$(zenity --list --radiolist --title="🖥️ ターミナル (実況係)" --no-markup \
        --text="右クリックや ダブルクリックで 起動した 時に、ターミナル (実況係) を 開くか えらんでね。
いま: ${now}
(off でも 作業は 同じ・パスワードは ダイアログで 1 回 だけ 聞くよ。次の 起動から 変わるよ)" \
        --column="えらぶ" --column="ID" --column="ターミナル" --hide-column=2 \
        "$( [ "$TERMINAL_AUTO_START" = 1 ] && echo TRUE || echo FALSE)" 1 "🖥️ on (開く・何を しているか 見える)" \
        "$( [ "$TERMINAL_AUTO_START" = 1 ] && echo FALSE || echo TRUE)" 0 "🌙 off (開かない・ダイアログ だけ)" \
        --width="$(W 480)" --height="$(W 300)" 2>/dev/null) || return 0
    case "$pick" in 0|1) TERMINAL_AUTO_START="$pick" ;; *) return 0 ;; esac
    save_config
    zenity --info --no-markup --title="✨ 完了" --width="$(W 320)" 2>/dev/null \
        --text="ターミナルを $( [ "$pick" = 1 ] && echo on || echo off) に したよ！ 次の 起動から 使われるよ 🎀"
}

# [Ver.4] 📝 ログの 場所を 開くよ (エラーの 時だけ 作る ログの フォルダー)
do_open_logs() {
    mkdir -p -- "$ERR_LOG_DIR" 2>/dev/null
    local n
    n=$(find "$ERR_LOG_DIR" -maxdepth 1 -type f -name '*.log' 2>/dev/null | wc -l)
    say "${SKY}   📝 ログの 場所: ${ERR_LOG_DIR} (${n} 個)${NC}"
    if command -v nemo >/dev/null 2>&1; then
        setsid nemo -- "$ERR_LOG_DIR" >/dev/null 2>&1 &
    else
        setsid xdg-open "$ERR_LOG_DIR" >/dev/null 2>&1 &
    fi
}
load_config

case "$THEME_NAME" in
    "🎀 ゆめかわベリー")     THEME_EMOJI="🍓🎀" ;;
    "🌌 まどろみラベンダー") THEME_EMOJI="🌌🔮" ;;
    "❄️ しろくまアイス")     THEME_EMOJI="❄️🐻‍❄️" ;;
    "🍫 チョコミント")       THEME_EMOJI="🍫🌿" ;;
    *)                       THEME_EMOJI="🐧✨" ;;
esac

# 📐 ダイアログの大きさ (W 幅 / H 高さ を、ふつうの大きさにかけるよ)
case "$DIALOG_SIZE" in
    小) SC=85 ;;
    大) SC=130 ;;
    *)  SC=100 ;;
esac
W() { echo $(( $1 * SC / 100 )); }

# ファイルやフォルダーを選ぶダイアログの前は、少し待つよ (いきなり出ると驚くので)
pick_wait() { sleep 2; }


# ------------------------------------------------------------------------------
# 🧰 共通の部品
# ------------------------------------------------------------------------------
# 進み具合の文 (進み具合の画面には "# " を付けて出すよ。ターミナルにも実況するよ)
write_safe_log() {
    local msg="$1"
    jlog "$msg"
    say "${SKY}   🧁 ${msg}${NC}"
    if [ "${PROGRESS_MODE:-0}" = "1" ]; then
        echo "# $msg"
    fi
}

# 進み具合の画面つきで関数を動かして、終わった時の番号を JOB_RC に入れるよ
#   使い方: run_job "タイトル" "説明" 関数名
#   ・キャンセルした時は、裏で動いている作業 (dd など) も止めて JOB_RC=255 にするよ
run_job() {
    local title="$1" text="$2"
    shift 2
    RC_FILE="$(mktemp "${TMPDIR:-/tmp}/cute-media-rc.XXXXXXXX")"
    JOB_FIFO="$(mktemp -u "${TMPDIR:-/tmp}/cute-media-fifo.XXXXXXXX")"
    mkfifo "$JOB_FIFO" || { JOB_RC=1; jlog "mkfifo に失敗"; return; }
    local t0=$SECONDS
    jlog "▶️ はじめ: $title ($*)"

    # ⏳ [Ver.8] 左右に 動く (pulsate) のを やめて、溜まって いく ゲージに (ご本人「左右に 動いて いると 目ざわり」)
    #   画面が 先に 閉じても (やめる) 作業が 勝手に 落ちない ように PIPE は 無視 → 下で ちゃんと 止める
    #   作業の 最後に PROG_END を 出す → 100 % で 閉じる・それ 以外の 数は 99 まで・前より 大きい 時だけ 進める
    ( trap '' PIPE; PROGRESS_MODE=1; PH_LO=0; PH_HI=100; "$@"; echo $? > "$RC_FILE"; echo PROG_END ) > "$JOB_FIFO" &
    JOB_PID=$!
    gtk_py_find
    if [ -n "$GTK_PY" ]; then
        "$GTK_PY" "$GTK_FILE" --progress "$title" "$text" < <(prog_filter 1 < "$JOB_FIFO") 2>>"$JOB_LOG"
    else
        zenity --progress --title="$title" --text="$text" --auto-close \
            --width="$(W 480)" < <(prog_filter 0 < "$JOB_FIFO") 2>/dev/null
    fi

    if [ ! -s "$RC_FILE" ] && kill -0 "$JOB_PID" 2>/dev/null; then
        # まだ動いているのに画面が閉じた = キャンセル → 作業を止めるよ
        say "${LEMON}   ⏹️ キャンセルされたので、作業を止めているよ...${NC}"
        jlog "キャンセル: 作業を止めました"
        kill_tree "$JOB_PID"
        wait "$JOB_PID" 2>/dev/null
        JOB_RC=255
    else
        wait "$JOB_PID" 2>/dev/null
        JOB_RC="$(cat "$RC_FILE" 2>/dev/null)"
        case "$JOB_RC" in ''|*[!0-9]*) JOB_RC=255 ;; esac
    fi
    JOB_PID=""
    jlog "⏹️ おわり: 結果 ${JOB_RC} (0 = 成功)・かかった 時間 $(( (SECONDS - t0) / 60 )) 分 $(( (SECONDS - t0) % 60 )) 秒"
    rm -f -- "$RC_FILE" "$JOB_FIFO"
    RC_FILE=""; JOB_FIFO=""
}

# ⏳ [Ver.8] すぐ 読む awk (Mint の awk = mawk は 入って くる 文を ためこんで から 読むので、ゲージや 実況が 遅れて いた)
#   mawk の 時は -W interactive (1 行 ずつ すぐ 読む・すぐ 出す)
if awk -W version 2>&1 | head -n 1 | grep -qi mawk; then LAWK=(awk -W interactive); else LAWK=(awk); fi
lawk() { "${LAWK[@]}" "$@"; }

# ⏳ [Ver.8] ゲージの 数を 整える 係 (戻らない・100 は 終わった 時だけ)・@ の 行は GTK の 画面 だけに 渡す
prog_filter() {
    lawk -v gtk="$1" '
        /^PROG_END$/ { print "100"; fflush(); next }
        /^#/ { print; fflush(); next }
        /^@/ { if (gtk == 1) { print; fflush() } next }
        /^[0-9]+(\.[0-9]+)?$/ { v = $0 + 0; if (v > 99) v = 99
            if (v > last + 0.04) { last = v; if (gtk == 1) printf "%.1f\n", v; else if (int(v) > li) { li = int(v); print li }; fflush() }
            next }'
}

# ⏳ [Ver.8] GTK の 画面 (media_writer_gtk.py) が 使えるか 1 回だけ 調べるよ
GTK_PY=""; GTK_FILE=""; GTK_CHECKED=0
gtk_py_find() {
    [ "$GTK_CHECKED" = 1 ] && return 0
    GTK_CHECKED=1
    [ -n "${CUTE_MEDIA_NO_GTK:-}" ] && return 0
    [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] || return 0
    GTK_FILE="${CUTE_DM_GTK:-$(dirname -- "$(readlink -f -- "$0")")/Cute_Disk_manager.py}"
    [ -f "$GTK_FILE" ] || return 0
    local py
    for py in /usr/bin/python3 python3; do
        if "$py" -c 'import gi; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk' >/dev/null 2>&1; then
            GTK_PY="$py"; return 0
        fi
    done
}

# ⏳ [Ver.8] ゲージの 区切り: phase 始め 終わり → この あとの % は 始め〜終わり の 間に 入るよ
phase() {
    PH_LO="$1"; PH_HI="$2"
    [ "${PROGRESS_MODE:-0}" = 1 ] && echo "$1"
    return 0
}

# ⏏️ [Ver.8] 使えない ディスクは トレイを 開けるよ (ご本人「だめな ディスクは トレイを あけて」)
eject_bad() {
    jlog "⏏️ 使えない ディスク なので トレイを 開けました (${1:-})"
    sudo -n eject "$1" >>"$JOB_LOG" 2>&1 || eject "$1" >>"$JOB_LOG" 2>&1 || true
}

show_job_error() {
    local detail
    set -- "${1//\\n/$'\n'}"
    save_error_log "$1"
    detail="$(tail -n 6 "$JOB_LOG" 2>/dev/null | tr -d '\r' | cut -c1-160)"
    say "${PEACH}💦 $1${NC}"
    zenity --error --no-markup --title="💦 エラー" \
        --text="$1"$'\n\n'"$detail"$'\n\n'"📝 ログ: ${ERR_SAVED:-（残していません）}" --width="$(W 520)" 2>/dev/null
}

show_cancelled() {
    set -- "${1//\\n/$'\n'}"
    say "${LEMON}⏹️ $1${NC}"
    zenity --warning --no-markup --title="⏹️ 中断" --text="$1" --width="$(W 380)" 2>/dev/null
}

# ⏻ [Ver.1.6] おわったら シャットダウン が on か (GTK の 画面の スイッチ・作業中に 変えても その 時の 値を 見る)
dm_shutdown_on() { grep -qE '^SHUTDOWN_ENABLED="?true"?$' "$CONFIG_FILE" 2>/dev/null; }
show_ok() {
    set -- "${1//\\n/$'\n'}"
    say "${MINT}✨ $1${NC}"
    # 🐛 [Ver.1.6] シャットダウンが on の 時は 15 秒で 自分で 閉じる (ご本人 2026-12-19「最後に 完成の ダイアログが 出るから シャットダウンに ならない」)
    #   前は OK を 押すまで 待って いたので、GTK の 画面の カウントダウンが 始まらなかった
    if dm_shutdown_on; then
        zenity --info --no-markup --title="✨ 成功" --timeout=15 --width="$(W 420)" 2>/dev/null \
            --text="$1"$'\n\n'"⏻ おわったら シャットダウン が on なので、15 秒で 閉じて シャットダウンの カウントダウンに 進むよ"$'\n\n'"🎀 ODAME × Claude 共同制作 🎀" || true
        return 0
    fi
    zenity --info --no-markup --title="✨ 成功" --text="$1"$'\n\n'"🎀 ODAME × Claude 共同制作 🎀" --width="$(W 420)" 2>/dev/null
}

# 読める光学ドライブを選ぶよ (1台なら自動で決めるよ)
pick_optical_drive() {
    local name model args=() count=0 only=""
    while read -r name; do
        [ -n "$name" ] || continue
        model="$(lsblk -dn -o MODEL "/dev/$name" 2>/dev/null | sed 's/^ *//;s/ *$//')"
        args+=("/dev/$name" "${model:-光学ドライブ}")
        count=$((count + 1)); only="/dev/$name"
    done < <(lsblk -dn -o NAME,TYPE 2>/dev/null | awk '$2=="rom"{print $1}')

    if [ "$count" -eq 0 ]; then
        zenity --error --text="光学ドライブが見つかりませんでした。" --width="$(W 320)" 2>/dev/null
        return 1
    fi
    if [ "$count" -eq 1 ]; then
        echo "$only"
        return 0
    fi
    zenity --list --title="💿 光学ドライブの選択" --column="デバイス" --column="モデル" \
        "${args[@]}" --width="$(W 450)" --height="$(W 260)" 2>/dev/null
}

# システムが載っているディスクか (マウントポイントで判定)
is_system_disk() {
    local m
    while read -r m; do
        case "$m" in
            /|/boot|/boot/efi|/home|/usr|/var|"[SWAP]") return 0 ;;
        esac
    done < <(lsblk -nr -o MOUNTPOINT "$1" 2>/dev/null)
    return 1
}

# ファイルが置いてあるディスク (例: /dev/sdb) を調べるよ
disk_of_file() {
    local src pk
    src="$(df --output=source -- "$1" 2>/dev/null | tail -n 1)"
    [ -b "$src" ] || return 0
    pk="$(lsblk -no PKNAME "$src" 2>/dev/null | head -n 1 | tr -d ' ')"
    if [ -n "$pk" ]; then echo "/dev/$pk"; else echo "$src"; fi
}

# USB メモリ / SD カードだけを候補にするよ (内蔵ディスクと、ISO が入っているディスクは出さないよ)
pick_usb_target() {
    local name tran removable size model args=() iso_disk="$1"
    while read -r name; do
        [ -n "$name" ] || continue
        tran="$(lsblk -dn -o TRAN "/dev/$name" 2>/dev/null | tr -d ' ')"
        removable="$(lsblk -dn -o RM "/dev/$name" 2>/dev/null | tr -d ' ')"
        case "$tran:$removable:$name" in
            usb:*|*:1:*|*:*:mmcblk*) ;;
            *) continue ;;
        esac
        is_system_disk "/dev/$name" && continue
        [ "/dev/$name" = "$iso_disk" ] && continue           # 🛡️ ISO が入っている USB 自身は選べないよ
        size="$(lsblk -dn -o SIZE "/dev/$name" 2>/dev/null | tr -d ' ')"
        model="$(lsblk -dn -o MODEL "/dev/$name" 2>/dev/null | sed 's/^ *//;s/ *$//')"
        args+=("/dev/$name" "$size  (${model:-モデル不明})")
    done < <(lsblk -dn -o NAME,TYPE 2>/dev/null | awk '$2=="disk"{print $1}')

    if [ "${#args[@]}" -eq 0 ]; then
        zenity --error --width="$(W 420)" 2>/dev/null \
            --text="書き込み先にできる USB メモリ / SD カードが見つかりませんでした。\n(システムのディスクと、ISO が入っているディスクは、安全のため出さないよ)"
        return 1
    fi
    zenity --list --title="🚀 USB書き込み先の選択" \
        --text="⚠️ 注意: 選んだドライブのデータは、すべて消えます！" \
        --column="デバイス" --column="容量・モデル" \
        "${args[@]}" --width="$(W 450)" --height="$(W 280)" 2>/dev/null
}

# デバイスの中のパーティションを、ぜんぶ外すよ
unmount_device() {
    local p
    while read -r p; do
        [ -n "$p" ] || continue
        if findmnt -rn -S "$p" >/dev/null 2>&1; then
            sudo -n umount "$p" >>"$JOB_LOG" 2>&1 || return 1
        fi
    done < <(lsblk -nr -o PATH "$1" 2>/dev/null)
    return 0
}

# ⏳ [Ver.4] 進み具合を 見せる 係 (ご本人「消去 始まっても なかなか 終わらない・書き込みも 始まらない」)
#   前は 長い 作業の 間 何も 出なくて、動いて いるのか 分からなかった
#   xorriso の 「何 % / 何 MB」を 拾って、進み具合の 画面 (# の 行) と ターミナルに 出すよ
#   ログには 10 % ごとに 1 行 だけ 残すよ (ふくらまない ように)
#   ⏳ [Ver.8] ゲージ用の 数 (phase の 区切りの 中) と、速さ (@sp)・ためこみ (@buf)・残り (@eta) も 出すよ
#     xorriso (焼く・消す・ISO 作成) / dd status=progress (PH_TOTAL バイト) / ddrescue (pct rescued) を 読むよ
live_filter() {
    stdbuf -o0 tr '\r' '\n' | lawk -v w="$1" -v logf="$JOB_LOG" -v lo="${PH_LO:-0}" -v hi="${PH_HI:-100}" -v tot="${PH_TOTAL:-0}" '
        { gsub(/\033\[[0-9;]*[A-Za-z]/, "") }
        function show(t) { print "# " t; fflush(); printf "   ⏳ %s\n", t > "/dev/stderr"; fflush("/dev/stderr") }
        function gauge(p) { if (p > 100) p = 100; printf "%.1f\n", lo + p * (hi - lo) / 100; fflush() }
        function extra(  b) {
            if (match($0, /[0-9.]+x[A-Z.]/)) { print "@sp " substr($0, RSTART, RLENGTH - 1); fflush() }
            if (match($0, /buf +[0-9]+%/)) { b = substr($0, RSTART, RLENGTH - 1); sub(/buf +/, "", b); print "@buf " b; fflush() } }
        / [0-9]+ of +[0-9]+ MB written/ {
            match($0, /[0-9]+ of *[0-9]+ MB/); split(substr($0, RSTART, RLENGTH), a, / of */)
            d = a[1] + 0; t = a[2] + 0; sp = ""
            if (match($0, /[0-9.]+x\./)) sp = "・" substr($0, RSTART, RLENGTH - 1)
            p = (t > 0) ? d * 100 / t : 0; gauge(p); extra()
            if (int(p) != lp) { lp = int(p); show(w " " d " / " t " MB (" lp "%)" sp); if (lp % 10 == 0) print "  " $0 >> logf }
            next }
        /(Blanking|Formatting|Writing|Closing|Fixating).*[0-9.]+%/ {
            match($0, /[0-9.]+%/); p = substr($0, RSTART, RLENGTH - 1) + 0; k = $0; sub(/^.*UPDATE : /, "", k)
            ph = (k ~ /^Formatting/) ? "形を 作っている" : (k ~ /^Blanking/) ? "消している" : (k ~ /^(Closing|Fixating)/) ? "しめくくり" : w
            if (ph == w) gauge(p); extra()
            if (int(p) != lp || ph != lph) { lp = int(p); lph = ph; show(ph " " lp "%"); if (lp % 10 == 0) print "  " $0 >> logf }
            next }
        /[0-9.]+% done/ {
            match($0, /[0-9.]+% done/); p = substr($0, RSTART, RLENGTH - 6) + 0; gauge(p)
            if (int(p) != lp) { lp = int(p); show(w " " lp "%"); if (lp % 10 == 0) print "  " $0 >> logf }
            next }
        /^[0-9]+ bytes .* copied/ {
            p = (tot > 0) ? ($1 + 0) * 100 / tot : 0; gauge(p)
            if (match($0, /[0-9.,]+ [kMG]B\/s/)) { print "@sp " substr($0, RSTART, RLENGTH); fflush() }
            if (int(p) != lp) { lp = int(p); show(w " " int($1 / 1048576) " MB (" lp "%)"); if (lp % 10 == 0) print "  " $0 >> logf }
            next }
        /pct rescued: *[0-9.]+%/ {
            match($0, /pct rescued: *[0-9.]+%/); r = substr($0, RSTART, RLENGTH - 1); sub(/^pct rescued: */, "", r); p = r + 0; gauge(p)
            if (match($0, /remaining time: *[^,]+/)) { e = substr($0, RSTART, RLENGTH); sub(/^remaining time: */, "", e); if (e != "n/a") { print "@eta " e; fflush() } }
            if (int(p) != lp) { lp = int(p); show(w " " lp "%"); if (lp % 10 == 0) print "  " $0 >> logf }
            next }
        /(current|average) rate: *[0-9.]+ [kMG]?B\/s/ {
            match($0, /average rate: *[0-9.]+ [kMG]?B\/s/); if (RLENGTH > 0) { r = substr($0, RSTART, RLENGTH); sub(/^average rate: */, "", r); print "@sp " r; fflush() }
            next }
        /^ *(ipos|opos|non-tried|rescued|non-trimmed|non-scraped|bad-sector|bad areas|read errors|run time|time since last successful read|errsize|errors):/ { next }
        $0 != "" && $0 != pl { pl = $0; print $0 >> logf; fflush(logf) }'
}

# 使い方: run_live "説明" コマンド...   (コマンドの 結果を そのまま 返すよ)
run_live() {
    local what="$1"; shift
    "$@" 2>&1 | live_filter "$what"
    return "${PIPESTATUS[0]}"
}

# 🔍 [Ver.4] 進み具合つきで くらべるよ   使い方: verify_cmp 大きさ くらべる元 ディスク 説明
#   pv が あれば 読んだ 量を % で 出す・無い 時は 今までどおり cmp だけ
#   🔬 [Ver.7] ディスク (ブロック デバイス) は OS の 読み置き (キャッシュ) を 通さずに 直接 読むよ (dd iflag=direct)
#     (ご本人 2026-12-16: BD-RE で 2 回 焼いても 70 MB あたりで ちがい・同じ ディスクを ImgBurn で 確かめると OK
#      → 焼く 前の 古い 中身が OS に 残って いて、それを 読んで いた かも。ImgBurn も ドライブから 直接 読む)
verify_cmp() {
    local size="$1" ref="$2" dev="$3" what="$4"
    # 🔁 [Ver.1.2] 32 MB ずつ くらべて、ちがった 所は 少し 待って 4 回まで 読み直す (ご本人 2026-12-18・BD-RE)
    #   焼いた すぐ あとは ドライブが 一瞬 ちがう データを 返す ことが ある
    #   (0 MB・4 MB で「ちがう」→ その 場で 直接 読み直すと ちがいは 0 個 だった)
    #   ずっと ちがう 時 だけ 失敗 (ちがった バイトの 場所を ログに 書く)
    local ch=$(( 32 * 1048576 )) off=0 len try n p lp=-1 fb retried=0 rc=0
    local -a rd
    while [ "$off" -lt "$size" ]; do
        len=$(( size - off )); [ "$len" -gt "$ch" ] && len="$ch"
        for try in 1 2 3 4; do
            if [ -b "$dev" ]; then rd=(sudo -n dd if="$dev" bs=1M iflag=direct,skip_bytes,count_bytes skip="$off" count="$len" status=none)
            else rd=(sudo -n dd if="$dev" bs=1M iflag=skip_bytes,count_bytes skip="$off" count="$len" status=none); fi
            fb="$(LC_ALL=C cmp <(dd if="$ref" bs=1M iflag=skip_bytes,count_bytes skip="$off" count="$len" status=none 2>/dev/null) \
                                <("${rd[@]}" 2>>"$JOB_LOG") 2>&1 | head -n 1)"
            [ -z "$fb" ] && break
            jlog "  🔁 $(( off / 1048576 )) MB 〜 $(( (off + len) / 1048576 )) MB が 合わない (${try} 回目): ${fb##*: }"
            [ "$try" -lt 4 ] && { retried=$(( retried + 1 )); sleep 3; }
        done
        if [ -n "$fb" ]; then
            n="$(grep -oE '(byte|char) [0-9]+' <<<"$fb" | head -n 1 | grep -oE '[0-9]+')"
            if [ -n "$n" ]; then echo "$ref - 異なります: バイト $(( off + n ))" >> "$JOB_LOG"
            else echo "$ref - 読めなかった: バイト $(( off + 1 )) ($fb)" >> "$JOB_LOG"; fi
            rc=1; break
        fi
        off=$(( off + len ))
        p=$(( off * 100 / size ))
        if [ "$p" != "$lp" ]; then
            lp="$p"
            awk -v lo="${PH_LO:-0}" -v hi="${PH_HI:-100}" -v p="$p" 'BEGIN{ printf "%.1f\n", lo + p * (hi - lo) / 100 }'
            echo "# ${what} ${p}%"; printf '   ⏳ %s %d%%\n' "$what" "$p" >&2
        fi
    done
    if [ "$rc" = 0 ]; then
        jlog "  🔬 読み方: dd (直接・32 MB ずつ)$( [ "$retried" -gt 0 ] && echo "・読み直して 合った 所: ${retried} 回")"
    fi
    return "$rc"
}

# 🔬 [Ver.7] ちがいが あった 所の まわり 1 MB を 直接 読んで、どれくらい ちがうか ログに 書くよ (原因 さがし 用)
verify_diff_info() {
    local ref="$1" dev="$2" off="$3" mb n z
    mb=$(( (off - 1) / 1048576 ))
    n="$(cmp -l <(dd if="$ref" bs=1M skip="$mb" count=1 status=none) \
              <(sudo -n dd if="$dev" bs=1M skip="$mb" count=1 iflag=direct status=none) 2>/dev/null | wc -l)"
    z="$(sudo -n dd if="$dev" bs=1M skip="$mb" count=1 iflag=direct status=none 2>/dev/null | tr -d '\0' | wc -c)"
    jlog "  🔬 ${mb} MB 〜 $(( mb + 1 )) MB の 中で ちがう バイト: ${n:-?} 個・ディスク側の 0 で ない バイト: ${z:-?} 個 (もう 一度 直接 読んだ 結果)"
}

# ISO と書き込み先の先頭を見くらべるよ (ベリファイ)
verify_image() {
    local size
    size=$(stat -c '%s' "$1")
    write_safe_log "🔍 データを見くらべているよ (ベリファイ)..."
    if verify_cmp "$size" "$1" "$2" "🔍 ベリファイ"; then
        write_safe_log "✨🎉 ベリファイ成功！ 完璧に書き込めたよ！"
        return 0
    fi
    local off
    off="$(tail -n 40 "$JOB_LOG" 2>/dev/null | grep -oE '(バイト|byte|char) [0-9]+' | tail -n 1 | grep -oE '[0-9]+')"
    if [ -n "$off" ]; then
        write_safe_log "❌ ベリファイ失敗：$(( (off - 1) / 1048576 )) MB あたり (セクタ $(( (off - 1) / 2048 ))) に ちがいが あったよ"
        verify_diff_info "$1" "$2" "$off"
    else
        write_safe_log "❌ ベリファイ失敗：データにちがいがあったよ"
    fi
    return 2
}

drop_caches() {
    sudo -n sh -c 'sync; echo 3 > /proc/sys/vm/drop_caches' >>"$JOB_LOG" 2>&1
}

# 💿 [Ver.4] 焼いた あと、ディスクを 読み直して もらうよ (ベリファイの 前)
#   使い方: reload_media ドライブ 読めて ほしい バイト数
#   ① まず 出し入れ しないで 待つ (多くの ドライブは これで 読める)
#   ② だめなら トレイを 出して、自動で 閉じる
#   ③ ノート PC の うすい ドライブは 自動で 閉じられない ので、「押して 閉じてね」と 聞いて 待つ (2 回 まで)
#   (ご本人 2026-12-16: BU40N で トレイが 出た まま「ディスクを 認識できなかった」に なった)
media_has() {
    local sz
    sz="$(sudo -n blockdev --getsize64 "$1" 2>/dev/null || echo 0)"
    [ "${sz:-0}" -ge "$2" ]
}
reload_media() {
    local i n
    write_safe_log "💿 ドライブが ディスクを 読み直すのを 待っているよ..."
    for i in 1 2 3 4 5; do media_has "$1" "$2" && return 0; sleep 2; done
    write_safe_log "💿 トレイを 出し入れして、読み直して もらうよ..."
    sudo -n eject "$1" >>"$JOB_LOG" 2>&1; sleep 3
    if sudo -n eject -t "$1" >>"$JOB_LOG" 2>&1; then
        wait_for_media "$1" 40 && media_has "$1" "$2" && return 0
    else
        jlog "トレイを 自動で 閉じられない ドライブ (ノート PC の うすい ドライブ など)"
    fi
    for n in 1 2; do
        write_safe_log "👆 トレイを 押して 閉じてね (閉じたら OK)..."
        zenity --info --no-markup --title="💿 トレイを 閉じてね" --width="$(W 420)" 2>/dev/null \
            --text="焼き終わったので、確かめる (ベリファイ) ために ディスクを 読み直すよ。

トレイが 出て いたら、押して 閉じてから「OK」を 押してね。"
        wait_for_media "$1" 40 && media_has "$1" "$2" && return 0
    done
    write_safe_log "⚠️ ディスクを 認識できなかったよ"
    return 1
}

# メディアが認識されるまで待つよ (最大 $2 秒)
wait_for_media() {
    local i=0 sz
    while [ "$i" -lt "$2" ]; do
        sz="$(sudo -n blockdev --getsize64 "$1" 2>/dev/null || echo 0)"
        [ "${sz:-0}" -gt 0 ] && return 0
        sleep 2; i=$((i + 2))
    done
    return 1
}

# 光学メディアの種類 (BD / DVD / CD / NONE)
detect_media() {
    local props size
    props="$(udevadm info --query=property --name="$1" 2>/dev/null)"
    if grep -q '^ID_CDROM_MEDIA_BD' <<<"$props"; then echo BD; return; fi
    if grep -q '^ID_CDROM_MEDIA_DVD' <<<"$props"; then echo DVD; return; fi
    if grep -q '^ID_CDROM_MEDIA_CD' <<<"$props"; then echo CD; return; fi
    size="$(blockdev --getsize64 "$1" 2>/dev/null || echo 0)"
    if [ "${size:-0}" -gt 15000000000 ]; then echo BD
    elif [ "${size:-0}" -gt 0 ]; then echo DVD
    else echo NONE; fi
}

# 💿 [Ver.4] ディスクの ようす (xorriso で 読む だけ)
#   DISC_TYPE … BD-RE / DVD-RW / CD-R など・DISC_STATUS … blank (まっさら) / written (書きこみ済み) / none (入って いない)
#   DISC_RW … 1 = 書き換えできる (消せる)
disc_status() {
    local out st
    out="$(sudo -n xorriso -outdev "$1" -toc 2>&1)"
    DISC_TYPE="$(sed -n 's/^Media current: *//p' <<<"$out" | head -n 1)"
    st="$(sed -n 's/^Media status : *//p' <<<"$out" | head -n 1)"
    DISC_APPEND=0     # 📂 1 = まだ 足せる (まっさら か 閉じて いない)
    # 📏 Media blocks : 読める , 書ける , 全部 (1 ブロック = 2048 バイト)
    DISC_FREE="$(sed -n 's/^Media blocks *:.*, *\([0-9]*\) writable.*/\1/p' <<<"$out" | head -n 1)"
    DISC_CAP="$(sed -n 's/^Media blocks *:.*, *\([0-9]*\) overall.*/\1/p' <<<"$out" | head -n 1)"
    DISC_FREE=$(( ${DISC_FREE:-0} * 2048 )); DISC_CAP=$(( ${DISC_CAP:-0} * 2048 ))
    case "$st" in *blank*|*appendable*) DISC_APPEND=1 ;; esac
    case "$st" in
        *blank*) DISC_STATUS=blank ;;
        *written*|*appendable*|*closed*) DISC_STATUS=written ;;
        *) DISC_STATUS=none ;;
    esac
    case "$DISC_TYPE" in
        ""|*"is not present"*|*none*) DISC_STATUS=none; DISC_RW=0 ;;
        *-RW*|*+RW*|*-RE*|*RAM*) DISC_RW=1 ;;
        *) DISC_RW=0 ;;
    esac
    jlog "ディスクの ようす: ${1} 種類=${DISC_TYPE:-?} 状態=${st:-?} → ${DISC_STATUS} 書き換え=${DISC_RW}"
    # 📝 [Ver.4] 読めなかった 時は、xorriso の 言い分も 残すよ (使用中・ディスク 無し など)
    DISC_ERR=""
    if [ "$DISC_STATUS" = none ]; then
        DISC_ERR="$(grep -E 'SORRY|FAILURE|not present|No media' <<<"$out" | head -n 3)"
        [ -n "$DISC_ERR" ] && jlog "  xorriso: ${DISC_ERR//$'\n'/ / }"
    fi
    return 0
}

# 💿 [Ver.4] ディスクが 使える ように なるまで 待つよ (最大 $2 秒)
#   ・デスクトップが 自動で マウントした ディスクは 外すよ (マウント中は「使用中 (busy)」で 焼けない・消せない)
#   ・まっさらな ディスクは 大きさが 0 なので、xorriso で ようすを 見て 判断するよ
#   (ご本人の ログ 2026-12-16「Cannot open busy device '/dev/sr0'」)
disc_ready() {
    local i=0
    while :; do
        unmount_device "$1" || jlog "$1 の アンマウントに 失敗 (使っている アプリが あるかも)"
        disc_status "$1"
        [ "$DISC_STATUS" != none ] && return 0
        [ "$i" -ge "$2" ] && return 1
        sleep 3; i=$((i + 3))
    done
}

# ディスクが 読めなかった 時の 知らせ (使用中 と ディスク 無し を 分けて 出す)
show_no_disc() {
    local msg
    if grep -qi 'busy' <<<"${DISC_ERR:-}"; then
        msg="ドライブが ほかの アプリに 使われて いて、さわれなかったよ。
ディスクを 開いて いる 窓や、焼く ソフトを 閉じてから、もう一度 やってね。
(それでも だめな 時は、ディスクを 1 回 出して 入れ直してね)"
    else
        msg="ディスクが 見つからなかったよ。
入れてから 少し 待って、もう一度 やってね。"
    fi
    jlog "ディスクが 使えない: ${DISC_ERR:-ディスク 無し}"
    save_error_log "ディスクが 使えませんでした"
    zenity --error --no-markup --width="$(W 460)" 2>/dev/null --text="${msg}

📝 ログ: ${ERR_SAVED:-（残していません）}"
}

# 📏 [Ver.4] 大きさを ディスクの 箱に 書いて ある 単位 (1GB = 1000MB) で 出す
disc_size() {
    awk -v b="${1:-0}" 'BEGIN { if (b >= 1e9) printf "%.1fGB", b / 1e9; else if (b >= 1e6) printf "%.0fMB", b / 1e6; else printf "%.0fKB", b / 1e3 }'
}

# ddrescue のマップファイルから「読めなかったバイト数」を数えるよ
rescue_bad_bytes() {
    local pos size st first=1 total=0
    [ -f "$1" ] || { echo 0; return; }
    while read -r pos size st; do
        case "$pos" in \#*|"") continue ;; esac
        if [ "$first" -eq 1 ]; then first=0; continue; fi   # 先頭の行は「いまの位置」
        [ "$st" = "+" ] || total=$((total + size))
    done < "$1"
    echo "$total"
}

# ISO の名前 (ボリュームラベル) を、フォルダー名から作るよ (英数字と _ で 32 文字まで)
make_label() {
    local l
    l="$(basename -- "$1" | tr '[:lower:]' '[:upper:]' | tr -c 'A-Z0-9_' '_' | cut -c1-32)"
    l="${l%_}"
    case "$l" in ''|_*) l="CUTE_DATA_DISC" ;; esac
    echo "$l"
}


# ==============================================================================
# 📁 モード1: フォルダーから ISO を作る
# ==============================================================================
job_make_iso() {
    write_safe_log "🌟 フォルダーから ISO を作るよ: $SRC_DIR"
    phase 0 80
    run_live "📁 ISO を 作っている" xorriso -as mkisofs -V "$ISO_LABEL" -J -joliet-long -R -iso-level 3 \
        -o "$OUT_ISO" "$SRC_DIR" || return 1
    phase 80 99
    # 🔍 [Ver.4] ベリファイ: できた ISO の 中身を、元の フォルダーと 1 つずつ くらべるよ
    local out
    write_safe_log "🔍 ISO の 中身を 元の フォルダーと くらべているよ (ベリファイ)..."
    out="$(xorriso -indev "$OUT_ISO" -compare_r "$SRC_DIR" / 2>&1)"
    printf '%s\n' "$out" | grep -v ' : NOTE : ' >>"$JOB_LOG"
    if printf '%s\n' "$out" | grep -q 'match as far as expectable' && ! printf '%s\n' "$out" | grep -q 'Differences detected'; then
        write_safe_log "✨🎉 ISO ができて、ベリファイも 成功したよ: $OUT_ISO"
        return 0
    fi
    write_safe_log "❌💦 ベリファイ失敗：ISO の 中身が 元と ちがうよ"
    return 2
}

do_make_iso() {
    SRC_DIR="${1:-}"
    if [ -z "$SRC_DIR" ] || [ ! -d "$SRC_DIR" ]; then
        pick_wait
        SRC_DIR=$(zenity --file-selection --directory --title="📂 ISO にするフォルダーを選んでね" \
            --filename="$WORK_HERE/" --width="$(W 800)" --height="$(W 560)" 2>/dev/null)
        [ -z "$SRC_DIR" ] && return 0
    fi
    SRC_DIR="$(readlink -f -- "$SRC_DIR")"

    # 保存先の最初の場所 = 作業した場所 (選んだフォルダーの中だと、作りかけの ISO まで入るので、その時は1つ上)
    local def_dir="$WORK_HERE"
    case "$def_dir/" in "$SRC_DIR"/*) def_dir="$(dirname -- "$SRC_DIR")" ;; esac
    [ -w "$def_dir" ] || def_dir="$HOME"

    pick_wait
    OUT_ISO=$(zenity --file-selection --save --confirm-overwrite --title="🎯 ISO の保存場所と名前を決めてね" \
        --filename="$def_dir/$(basename -- "$SRC_DIR").iso" --width="$(W 800)" --height="$(W 560)" 2>/dev/null)
    [ -z "$OUT_ISO" ] && return 0
    case "$OUT_ISO" in *.iso|*.ISO) ;; *) OUT_ISO="$OUT_ISO.iso" ;; esac

    local out_real
    out_real="$(readlink -f -- "$OUT_ISO")"
    case "$out_real" in
        "$SRC_DIR"/*)
            zenity --error --text="ISO の保存先が、元のフォルダーの中になっているよ。\n別の場所にしてね。" --width="$(W 360)" 2>/dev/null
            return 0 ;;
    esac

    ISO_LABEL="$(make_label "$SRC_DIR")"
    jlog "ISO作成: $SRC_DIR → $OUT_ISO (ラベル $ISO_LABEL)"
    run_job "$THEME_EMOJI ISO作成中..." "ISO を作って、ベリファイしているよ。少し待ってね..." job_make_iso

    if [ "$JOB_RC" -eq 0 ]; then
        show_ok "ISO ができて、ベリファイも 終わったよ！\n$OUT_ISO"
    elif [ "$JOB_RC" -eq 255 ]; then
        rm -f -- "$OUT_ISO"
        show_cancelled "止めたよ。作りかけの ISO は消したよ。"
    elif [ "$JOB_RC" -eq 2 ]; then
        show_job_error "ISO は できたけど、ベリファイに 失敗したよ。中身が 元の フォルダーと ちがうよ。\n作っている 間に ファイルが 変わったか、保存先の ディスクが 不安定かも。\n$OUT_ISO"
    else
        rm -f -- "$OUT_ISO"
        show_job_error "ISO を作れなかったよ。"
    fi
}


# ==============================================================================
# 💿 モード2: ディスクの吸い出し (ddrescue の生イメージ)
#   ・ディスクをそのまま 1 セクタずつ写すよ (傷があっても、読めるところを全部拾うよ)
#   ・暗号化 (CSS / AACS) されたディスクは、暗号化されたまま写るよ (外す機能は入れないよ)
# ==============================================================================
job_rescue() {
    local size bad
    # ⚡ [Ver.4] ドライブを 最高速に するよ (静か設定で 遅く なって いる ドライブが あるので・できない ドライブは そのまま)
    eject -x 0 "$DISC_DEV" >>"$JOB_LOG" 2>&1 || true
    write_safe_log "🧲 最高速で 読み取っているよ (傷があると時間がかかるよ)..."
    # 光学メディアは 2048 バイト/セクタ。マップファイルは出力ファイルごとに作るよ
    # ⚡ [Ver.8] 1 回に 読む かたまりを 大きく (-c 512 = 1 MB)・傷の 所は あとで ていねいに (-r 3)
    #   進み具合 (pct rescued)・速さ・残り時間を ゲージに 出す・細かい 状態の 行は ログに 入れない
    phase 0 75
    run_live "🧲 読み取っている" ddrescue -b 2048 -c 512 -d -r 3 "$DISC_DEV" "$ISO_OUT" "$MAP_OUT" || return 1
    # 読めない 所が ある 時は、くらべても 合わないので ベリファイは しないよ (あとで 知らせる)
    bad="$(rescue_bad_bytes "$MAP_OUT")"
    [ "${bad:-0}" -gt 0 ] && return 0
    # 🔍 [Ver.4] ベリファイ: ディスクを もう一度 読んで、できた イメージと 1 バイトずつ くらべるよ
    #    (OS の 覚えている 分を 消してから 読むので、本当に ディスクから 読み直すよ)
    size=$(stat -c '%s' "$ISO_OUT")
    drop_caches
    phase 75 99
    write_safe_log "🔍 ディスクを 読み直して、イメージと くらべているよ (ベリファイ)..."
    if verify_cmp "$size" "$ISO_OUT" "$DISC_DEV" "🔍 読み直して くらべている"; then
        write_safe_log "✨🎉 ベリファイ成功！ ディスクと イメージは 同じだよ"
        return 0
    fi
    write_safe_log "❌💦 ベリファイ失敗：読み直したら ちがいが あったよ"
    return 2
}

do_rescue() {
    DISC_DEV="$(pick_optical_drive)" || return 0
    [ -n "$DISC_DEV" ] || return 0

    if [ ! -r "$DISC_DEV" ]; then
        zenity --error --no-markup --width="$(W 440)" 2>/dev/null --text="$DISC_DEV を読む権限がないよ。
次を実行して、ログインし直してね:
sudo usermod -aG cdrom $USER"
        return 0
    fi

    local media
    media="$(detect_media "$DISC_DEV")"
    if [ "$media" = "NONE" ]; then
        zenity --error --text="ディスクが入っていないか、読み取れないよ。" --width="$(W 340)" 2>/dev/null
        return 0
    fi

    # 🏷️ [Ver.8] ディスクの 名前 (ラベル) を ファイル名に 使うよ (無い 時は disc_backup)
    local label
    label="$(blkid -o value -s LABEL "$DISC_DEV" 2>/dev/null || sudo -n blkid -o value -s LABEL "$DISC_DEV" 2>/dev/null)"
    label="$(printf '%s' "$label" | head -n 1 | tr -c 'A-Za-z0-9_.-' '_' | cut -c1-40)"
    label="${label%_}"; label="${label#_}"
    [ -n "$label" ] || label="disc_backup"

    zenity --question --title="💿 ディスクを ISO に" --no-markup --width="$(W 480)" 2>/dev/null --text="見つけたメディア: $media
🏷️ ディスクの 名前: $label

ディスクを そのまま ISO に 写すよ (傷に強いよ)。
※ 暗号化されたディスクは、暗号化されたまま写るよ。
始めていい？" || return 0

    pick_wait
    local out_dir
    out_dir=$(zenity --file-selection --directory --title="🎯 吸い出したイメージの保存先フォルダーを選んでね" \
        --filename="$WORK_HERE/" --width="$(W 800)" --height="$(W 560)" 2>/dev/null)
    [ -z "$out_dir" ] && return 0

    ISO_OUT="$out_dir/${label}.iso"
    [ -e "$ISO_OUT" ] && ISO_OUT="$out_dir/${label}_$(date +%Y%m%d_%H%M%S).iso"
    MAP_OUT="$ISO_OUT.map"

    write_safe_log "🤖 ドライブ ($DISC_DEV) / メディア: $media"
    run_job "$THEME_EMOJI ディスクを ISO に..." "ディスクを 読み取って、ベリファイしているよ (傷があると時間がかかるよ)..." job_rescue

    if [ "$JOB_RC" -eq 255 ]; then
        show_cancelled "止めたよ。途中までのイメージとマップは残してあるよ (同じ場所でやり直すと、続きから読めるよ)。\n$ISO_OUT"
    elif [ "$JOB_RC" -eq 2 ]; then
        show_job_error "ベリファイに 失敗したよ。読むたびに 中身が ちがうので、ディスクか ドライブが 不安定かも。\nイメージは 残してあるけど、信用しないでね。\n$ISO_OUT"
    elif [ "$JOB_RC" -ne 0 ]; then
        show_job_error "読み取りの 途中で エラーが 出たよ。"
    else
        local bad
        bad="$(rescue_bad_bytes "$MAP_OUT")"
        if [ "${bad:-0}" -gt 0 ]; then
            jlog "読めなかったバイト数: $bad"
            save_error_log "一部 (${bad} バイト) が読めませんでした"
            zenity --warning --no-markup --title="⚠️ 一部読めなかったよ" --width="$(W 480)" 2>/dev/null \
                --text="イメージは保存したけど、${bad} バイトが読めなかったよ。
マップ (.map) を残してあるので、同じ場所でもう一度やると、続きを読みに行くよ。
$ISO_OUT

📝 ログ: ${ERR_SAVED:-（残していません）}"
        else
            rm -f -- "$MAP_OUT"            # 全部読めた時は、マップはいらないので片付けるよ
            show_ok "ディスクを ISO に できて、ベリファイも 終わったよ！\nディスクと 同じ ISO が できたよ 🎉\n$ISO_OUT"
        fi
    fi
}


# ==============================================================================
# 🚀💿 モード3 & 4: USB / DVD / BD に書き込む ＋ ベリファイ
# ==============================================================================
job_write_usb() {
    write_safe_log "🚀 $TARGET へ書き込みを始めるよ..."
    phase 0 60
    PH_TOTAL=$(stat -c '%s' "$ISO_FILE") run_live "🚀 書いている" sudo -n dd if="$ISO_FILE" of="$TARGET" bs=16M oflag=direct conv=fsync status=progress \
        || { write_safe_log "❌ 書き込みに失敗したよ"; return 1; }
    phase 60 99
    write_safe_log "🧹 OS のキャッシュをきれいにしているよ..."
    drop_caches
    verify_image "$ISO_FILE" "$TARGET" || return 2
    sudo -n blockdev --rereadpt "$TARGET" >/dev/null 2>&1 || true
    return 0
}

# ⚡ [Ver.4] BD-R は ドライブの 「焼きながら 確かめ」 を 止めて 最高速で 焼くよ
#    (止めないと 速さが 半分になる・確かめは あとの ベリファイで 1 ブロックずつ ちゃんと やる)
# 🛡️ [Ver.6] 書き換え できる BD-RE と DVD-RAM は 止めないよ (傷よけ あり = ImgBurn と 同じ)
#    (ご本人 2026-12-16: 最高速モードの BD-RE で ベリファイ 失敗・同じ ディスクを ImgBurn で 焼くと OK)
fast_opt() {
    [ "${DISC_RW:-0}" = 1 ] && return 0
    case "$DISC_TYPE" in
        *BD*) printf '%s' "$1" ;;
    esac
}

job_write_disc() {
    local sr
    sr=$(fast_opt stream_recording=on)
    # 🧽 [Ver.8] 書きこみ済みの RW は、先に 消す 手順を 分けて やるよ (ご本人「書き込まれて いたら 消去 してから 始まる」)
    if [ "$DISC_RW" = 1 ] && [ "$DISC_STATUS" = written ]; then
        phase 0 10
        write_safe_log "🧽 前の 中身を 消しているよ (かんたん消去)..."
        run_live "🧽 消している" sudo -n xorriso -outdev "$TARGET" -blank as_needed \
            || { write_safe_log "❌ 消せなかったよ"; return 4; }
        disc_ready "$TARGET" 60 || return 3
        write_safe_log "✨ 消し終わったよ。続けて 焼くよ"
        phase 10 65
    else
        phase 0 65
    fi
    write_safe_log "🚀 $TARGET へ $( [ "${BURN_SPEED:-max}" = max ] && echo 最高速 || echo "${BURN_SPEED} 倍速" )で 焼き始めるよ...${sr:+ (BD-R 最高速モード)}"
    burn_once "$sr" || return 1
    if [ "${BURN_VERIFY:-1}" != 1 ]; then
        write_safe_log "✨ 焼き終わったよ (ベリファイは しない 設定)"
        return 0
    fi
    write_safe_log "🧹 OS のキャッシュをきれいにしているよ..."
    drop_caches
    phase 65 97
    reload_media "$TARGET" "$(stat -c %s "$ISO_FILE")" || return 3
    verify_image "$ISO_FILE" "$TARGET" && return 0
    # 🔁 [Ver.6] まず 読み直しだけ もう 1 回 (読む 時の つまずき かも)
    write_safe_log "🔁 読み直して もう 1 回 くらべるよ..."
    phase 97 98
    drop_caches
    reload_media "$TARGET" "$(stat -c %s "$ISO_FILE")" || return 3
    verify_image "$ISO_FILE" "$TARGET" && { write_safe_log "✨ 読み直したら 合っていたよ"; return 0; }
    # 🔁 [Ver.6] 書き換え できる ディスク なら、1 回だけ 焼き直すよ
    if [ "$DISC_RW" = 1 ]; then
        write_safe_log "🔁 もう 1 回 焼き直すよ..."
        phase 98 99
        BURN_BLANK="blank=as_needed"
        disc_ready "$TARGET" 60 || return 3
        burn_once "" || return 1
        drop_caches
        reload_media "$TARGET" "$(stat -c %s "$ISO_FILE")" || return 3
        if verify_image "$ISO_FILE" "$TARGET"; then
            write_safe_log "✨ 焼き直したら うまく いったよ"
            return 0
        fi
    fi
    return 2
}

# 💿 1 回 焼くよ (引数: stream_recording=on か 空)
burn_once() {
    local sr="$1" try=1 mark
    # 🔁 [Ver.4] ドライブが「使用中」の 時は、マウントを 外して 3 回まで やり直すよ (まだ 何も 書いて いないので 安全)
    while :; do
        unmount_device "$TARGET" || true
        mark=$(wc -c < "$JOB_LOG" 2>/dev/null || echo 0)
        if run_live "💿 焼いている" sudo -n xorriso -as cdrecord -v speed="$(burn_speed)" ${sr:+"$sr"} ${BURN_BLANK:+"$BURN_BLANK"} dev="$TARGET" "$ISO_FILE"; then
            return 0
        fi
        if [ "$try" -lt 3 ] && tail -c +"$((mark + 1))" "$JOB_LOG" | grep -q 'Cannot open busy device\|Cannot acquire drive'; then
            write_safe_log "⏳ ドライブが 使用中 だったので、少し 待って やり直すよ ($try/3)..."
            sleep 5; try=$((try + 1)); continue
        fi
        write_safe_log "❌ 書き込みに失敗したよ"; return 1
    done
}

# 🚀 [Ver.8] 速さ (焼く 画面で えらぶ)・数 だけの 時は ディスクの 種類の 倍速に するよ (BD は b・DVD は d・CD は c)
burn_speed() {
    case "${BURN_SPEED:-max}" in
        max|"") printf 'max' ;;
        *) case "$DISC_TYPE" in *BD*) printf '%sb' "$BURN_SPEED" ;; *DVD*) printf '%sd' "$BURN_SPEED" ;; *) printf '%sc' "$BURN_SPEED" ;; esac ;;
    esac
}

pick_iso() {
    # 右クリックで ISO が渡されていれば、それを使うよ
    ISO_FILE="${1:-}"
    if [ -z "$ISO_FILE" ] || [ ! -f "$ISO_FILE" ]; then
        pick_wait
        if [ "${PICK_IMG:-0}" = 1 ]; then _flt="ISO・img | *.iso *.ISO *.img *.IMG"; else _flt="ISO | *.iso *.ISO"; fi
        ISO_FILE=$(zenity --file-selection --title="📂 書き込む ISO$( [ "${PICK_IMG:-0}" = 1 ] && echo '・img') を選んでね" --filename="$WORK_HERE/" \
            --file-filter="$_flt" --file-filter="すべて | *" \
            --width="$(W 800)" --height="$(W 560)" 2>/dev/null)
    fi
    [ -n "$ISO_FILE" ] && [ -f "$ISO_FILE" ]
}

after_write() {
    case "$JOB_RC" in
        0)   show_ok "書き込みとベリファイが終わったよ！\n完璧に書き込めているよ 🎉" ;;
        2)   [ "${AFTER_DISC:-0}" = 1 ] && eject_bad "$TARGET"
             show_job_error "ベリファイに失敗したよ。データにちがいがあるよ。\nメディアを替えて、やり直してね。" ;;
        4)   eject_bad "$TARGET"
             show_job_error "前の 中身を 消せなかったよ。\nほかの ディスクを 入れて、やり直してね。" ;;
        3)   jlog "書き込み後にディスクを認識できず"
             save_error_log "書き込み後にディスクを認識できませんでした"
             zenity --warning --no-markup --title="⚠️ ベリファイできなかったよ" --width="$(W 440)" 2>/dev/null \
                 --text="書き込んだあと、ディスクを認識できなかったよ。
書き込み自体は終わっているかもしれないよ。
トレイを閉じてから、もう一度確かめてね。

📝 ログ: ${ERR_SAVED:-（残していません）}" ;;
        255) show_cancelled "止めたよ。書き込み先のデータは、途中までの状態だよ。" ;;
        *)   [ "${AFTER_DISC:-0}" = 1 ] && eject_bad "$TARGET"
             show_job_error "書き込みに失敗したよ。" ;;
    esac
}

do_write_usb() {
    PICK_IMG=1 pick_iso "${1:-}" || return 0      # [Ver.5] img (CUTE_RESCUE_dd.img など) も USB に 書けるよ
    local iso_bytes dev_bytes iso_disk
    iso_bytes=$(stat -c '%s' "$ISO_FILE")
    iso_disk="$(disk_of_file "$ISO_FILE")"

    TARGET="$(pick_usb_target "$iso_disk")" || return 0
    [ -n "$TARGET" ] || return 0

    dev_bytes="$(sudo -n blockdev --getsize64 "$TARGET" 2>/dev/null || echo 0)"
    if [ "${dev_bytes:-0}" -gt 0 ] && [ "$iso_bytes" -gt "$dev_bytes" ]; then
        zenity --error --text="ISO が書き込み先より大きいので、書き込めないよ。" --width="$(W 380)" 2>/dev/null
        return 0
    fi

    zenity --question --title="⚠️ 本当に書き込む？" --no-markup --width="$(W 420)" 2>/dev/null --text="【注意】
${TARGET} のデータは、ぜんぶ消えるよ。

📀 ISO: $(basename -- "$ISO_FILE")
書き込んでいい？" || return 0

    if ! unmount_device "$TARGET"; then
        jlog "$TARGET のアンマウントに失敗"
        save_error_log "$TARGET を外せませんでした"
        zenity --error --text="${TARGET} を外せなかったよ。\n使っているアプリを閉じてから、やり直してね。" --width="$(W 400)" 2>/dev/null
        return 0
    fi

    run_job "$THEME_EMOJI 書き込み中..." "書き込みとベリファイをしているよ (閉じないでね)..." job_write_usb
    after_write
}

# 💿 [Ver.8] 焼く 画面 (GTK) を 1 つに: ISO・ドライブ・速さ・ベリファイ・枚数
#   GTK が 使えない 時は 今まで どおり 1 つずつ 聞くよ
burn_form() {
    local name model drives=() out k v
    while read -r name; do
        [ -n "$name" ] || continue
        model="$(lsblk -dn -o MODEL "/dev/$name" 2>/dev/null | sed 's/^ *//;s/ *$//')"
        drives+=("/dev/$name|${model}")
    done < <(lsblk -dn -o NAME,TYPE 2>/dev/null | awk '$2=="rom"{print $1}')
    if [ "${#drives[@]}" -eq 0 ]; then
        zenity --error --text="光学ドライブが見つかりませんでした。" --width="$(W 320)" 2>/dev/null
        return 1
    fi
    out="$("$GTK_PY" "$GTK_FILE" --burn-form "${1:-}" "$WORK_HERE" "${drives[@]}" 2>>"$JOB_LOG")" || return 1
    while IFS='=' read -r k v; do
        case "$k" in
            ISO) ISO_FILE="$v" ;;
            DEV) TARGET="$v" ;;
            SPEED) case "$v" in max|[0-9]|[0-9][0-9]) BURN_SPEED="$v" ;; esac ;;
            VERIFY) case "$v" in 0|1) BURN_VERIFY="$v" ;; esac ;;
            COPIES) case "$v" in [1-9]|10) BURN_COPIES="$v" ;; esac ;;
        esac
    done <<<"$out"
    [ -f "$ISO_FILE" ] && [ -b "$TARGET" ]
}

do_burn_disc() {
    local n
    BURN_SPEED=max; BURN_VERIFY=1; BURN_COPIES=1
    gtk_py_find
    if [ -n "$GTK_PY" ]; then
        burn_form "${1:-}" || return 0
    else
        pick_iso "${1:-}" || return 0
        TARGET="$(pick_optical_drive)" || return 0
        [ -n "$TARGET" ] || return 0
        zenity --question --title="💿 ディスクに焼く？" --no-markup --width="$(W 420)" 2>/dev/null --text="📀 ISO: $(basename -- "$ISO_FILE")
💿 ドライブ: ${TARGET}

書き込める DVD / BD を入れてから「はい」を押してね。" || return 0
    fi
    jlog "焼く: $(basename -- "$ISO_FILE") → ${TARGET} 速さ=${BURN_SPEED} ベリファイ=${BURN_VERIFY} 枚数=${BURN_COPIES}"
    for n in $(seq 1 "$BURN_COPIES"); do
        if [ "$n" -gt 1 ]; then
            sudo -n eject "$TARGET" >>"$JOB_LOG" 2>&1 || true
            zenity --question --title="📚 ${n} 枚目" --no-markup --width="$(W 420)" 2>/dev/null \
                --text="${n} 枚目 / ${BURN_COPIES} 枚: 次の ディスクを 入れて、トレイを 閉じてから「はい」を 押してね。" || return 0
            sudo -n eject -t "$TARGET" >>"$JOB_LOG" 2>&1 || true
        fi
        burn_one_disc "$n" || return 0
    done
}

# 💿 1 枚 焼くよ (戻り 1 = そこで 止める)
burn_one_disc() {
    local nth="$1"
    # 🧽 [Ver.4] R / RW を 自動で 見分けて、書きこめる 状態に する (ご本人「自動で R/RW 認識して 書き込み可能化」)
    #   RW … いつも blank=as_needed (書きこみ済みは 消す・フォーマット前の BD-RE は フォーマット・まっさらは そのまま)
    #   R  … まっさら なら そのまま・書きこみ済みは 使えない
    BURN_BLANK=""
    disc_ready "$TARGET" 30 || { show_no_disc; return 1; }
    [ "$DISC_RW" = 1 ] && BURN_BLANK="blank=as_needed"
    # 📏 [Ver.4] ISO が 入りきるか (RW は 消した あとの 全部・R は 空き)
    local room iso_b
    iso_b=$(stat -c %s "$ISO_FILE" 2>/dev/null || echo 0)
    if [ "$DISC_RW" = 1 ]; then room="$DISC_CAP"; else room="$DISC_FREE"; fi
    say "${MINT}   📏 ISO: $(disc_size "$iso_b") / ディスク: $(disc_size "$room")${NC}"
    if [ "${room:-0}" -gt 0 ] && [ "$iso_b" -gt "$room" ] && { [ "$DISC_STATUS" != written ] || [ "$DISC_RW" = 1 ]; }; then
        eject_bad "$TARGET"
        zenity --error --no-markup --width="$(W 440)" 2>/dev/null --text="ISO が ディスクに 入りきらないよ。

📀 ISO: $(disc_size "$iso_b")
💿 ディスク (${DISC_TYPE}): $(disc_size "$room")

もっと 大きい ディスク (DVD → BD など) を 使ってね。"
        return 1
    fi
    say "${MINT}   💿 ディスク: ${DISC_TYPE:-?} ($( [ "$DISC_RW" = 1 ] && echo 書き換えできる || echo 1 回 だけ))・${DISC_STATUS}${NC}"
    if [ "$DISC_STATUS" = written ]; then
        if [ "$DISC_RW" = 1 ]; then
            zenity --question --title="🧽 書きこみ済みの ディスクだよ" --no-markup --width="$(W 440)" 2>/dev/null --text="このディスク (${DISC_TYPE}) は 書き換えできる 種類で、もう 何か 書きこまれて いるよ。

先に 消して (かんたん消去)、それから 焼くよ。
(今の 中身は 全部 消えるよ) いい？" || return 1
        else
            eject_bad "$TARGET"
            zenity --error --no-markup --width="$(W 460)" 2>/dev/null --text="このディスク (${DISC_TYPE}) は 書き換えできない 種類で、もう 書きこまれて いるよ。
$( [ "$DISC_APPEND" = 1 ] && printf '%s' "
まだ 閉じて いないので、ファイルを 足す ことは できるよ (メニューの「📂 ファイルを 足す」)。
でも ISO を 後ろに 足すと 起動 しない ので、ISO は 焼けないよ。" || printf '%s' "
もう 閉じて いるので、これ 以上は 書きこめないよ。")

起動 ディスクを 作る 時は、新しい ディスクか、書き換えできる ディスク (BD-RE・DVD-RW など) を 入れてね。"
            return 1
        fi
    fi

    run_job "$THEME_EMOJI 書き込み中$( [ "$BURN_COPIES" -gt 1 ] && echo " (${nth} / ${BURN_COPIES} 枚目)")..." \
        "ディスクに焼いて$( [ "$BURN_VERIFY" = 1 ] && echo "、ベリファイ")しているよ (閉じないでね)..." job_write_disc
    if [ "$JOB_RC" = 0 ] && [ "$BURN_COPIES" -gt 1 ] && [ "$nth" -lt "$BURN_COPIES" ]; then
        say "${MINT}✨ ${nth} 枚目 できたよ${NC}"
        return 0
    fi
    AFTER_DISC=1 after_write
    [ "$JOB_RC" = 0 ]
}


# ==============================================================================
# 🧽 モード7: 書き換えできる ディスクを 消す (Ver.4・ご本人 2026-12-16)
#   かんたん消去 … xorriso -blank as_needed (速い・中身を 読めなく する)
#   完全消去 (ご本人「完全消去を 選んでも 全部は 消えて いないかも」で 作り直し)
#     CD-RW・DVD-RW (ふつうの 形) … -blank all   (ドライブが ディスク 全部を 消す)
#     DVD-RW (上書き できる 形)   … -blank deformat (全部 消して ふつうの 形に 戻す)
#     DVD+RW・BD-RE・DVD-RAM      … 0 で 最初から 最後まで 全部 上書き (-format full は 形を 作り直す だけで、
#                                     前の 中身が 残る ことが あった)・あと で 全部 読んで 0 か 確かめる
# ==============================================================================
job_erase_disc() {
    local size sr
    write_safe_log "🧽 ${TARGET} を 消しているよ (${ERASE_HOW})..."
    case "$ERASE_HOW" in
        quick)
            run_live "🧽 消している" sudo -n xorriso -outdev "$TARGET" -blank as_needed \
                || { write_safe_log "❌ 消せなかったよ"; return 1; } ;;
        blank_all|deformat)
            [ "$ERASE_HOW" = blank_all ] && set -- all || set -- deformat
            write_safe_log "🫧 ドライブが ディスク 全部を 消しているよ (時間が かかるよ)..."
            run_live "🫧 消している" sudo -n xorriso -outdev "$TARGET" -blank "$1" \
                || { write_safe_log "❌ 消せなかったよ"; return 1; }
            # 🔍 ベリファイ: 全部 消えたら ディスクは まっさら (blank) に なるよ
            disc_status "$TARGET"
            if [ "$DISC_STATUS" != blank ]; then
                write_safe_log "❌💦 ベリファイ失敗：消した あとも まっさらに なって いないよ (${DISC_TYPE}: ${DISC_STATUS})"
                return 2
            fi ;;
        zero)
            # 形が まだ 無い (新品の) ディスクは 先に 形を 作って、目印を 消してから 大きさを 調べるよ
            phase 0 5
            run_live "🧽 準備している" sudo -n xorriso -outdev "$TARGET" -format as_needed -blank as_needed \
                || { write_safe_log "❌ 消す 準備が できなかったよ"; return 1; }
            disc_status "$TARGET"
            # 大きさは ディスク 全体 (overall) を 使うよ (いちばん 大きい BDXL でも 128GB まで・それ より 大きいのは おかしいので 止める)
            size="${DISC_CAP:-0}"; [ "$size" -gt 0 ] || size="${DISC_FREE:-0}"
            if [ "$size" -le 0 ] || [ "$size" -gt 128000000000 ]; then
                write_safe_log "❌ ディスクの 大きさが おかしいので 止めたよ ($(disc_size "$size"))"
                return 1
            fi
            sr=$(fast_opt stream_recording=on)
            phase 5 55
            write_safe_log "🫧 最初から 最後まで 0 で 上書きしているよ ($(disc_size "$size")・時間が かかるよ)..."
            head -c "$size" /dev/zero | run_live "🫧 0 で 上書きしている" sudo -n xorriso -as cdrecord -v dev="$TARGET" speed=max ${sr:+"$sr"} -nopad tsize="$size" - \
                || { write_safe_log "❌ 上書きに 失敗したよ"; return 1; }
            # 🔍 ベリファイ: ディスクを 読み直して、全部 0 に なって いるか 確かめるよ
            drop_caches
            phase 55 99
            reload_media "$TARGET" "$size" || return 3
            write_safe_log "🔍 全部 読み直して、0 に なって いるか 確かめているよ (ベリファイ)..."
            if ! verify_cmp "$size" /dev/zero "$TARGET" "🔍 0 か 確かめている"; then
                write_safe_log "❌💦 ベリファイ失敗：0 に なって いない 所が あったよ"
                return 2
            fi
            write_safe_log "✨🎉 ベリファイ成功！ 全部 0 に なったよ" ;;
        *) return 1 ;;
    esac
    # 📝 [Ver.4] 消した あとの ようすを 記録に 残すよ (読む だけ)
    disc_status "$TARGET"
    jlog "消した あと: ${DISC_TYPE:-ー} / ${DISC_STATUS:-ー} / 空き $(disc_size "${DISC_FREE:-0}")"
    write_safe_log "✨ 消し終わったよ (${DISC_TYPE:-ディスク}: ${DISC_STATUS:-ー})"
    return 0
}

do_erase_disc() {
    local how
    TARGET="$(pick_optical_drive)" || return 0
    [ -n "$TARGET" ] || return 0
    zenity --question --title="🧽 ディスクを 消す" --no-markup --width="$(W 420)" 2>/dev/null --text="💿 ドライブ: ${TARGET}

消したい ディスク (BD-RE・DVD-RW・CD-RW など) を 入れてから「はい」を 押してね。" || return 0
    disc_ready "$TARGET" 30 || { show_no_disc; return 0; }
    if [ "$DISC_RW" != 1 ]; then
        eject_bad "$TARGET"
        zenity --info --no-markup --width="$(W 440)" 2>/dev/null --text="このディスク (${DISC_TYPE}) は 書き換えできない 種類なので、消せないよ。$( [ "$DISC_STATUS" = blank ] && printf '\n(まっさら なので、そのまま 焼けるよ)')$( [ "$DISC_STATUS" = written ] && [ "$DISC_APPEND" = 1 ] && printf '\n(閉じて いないので、ファイルを 足す ことは できるよ)')"
        return 0
    fi
    how=$(zenity --list --title="🧽 消し方を えらんでね" --text="💿 ${DISC_TYPE}  ($( [ "$DISC_STATUS" = blank ] && echo まっさら || echo 書きこみ済み))" \
        --column="ID" --column="消し方" --hide-column=1 \
        quick "🧽 かんたん消去 (速い・すぐ 焼き直す 時は これで OK)" \
        full  "🫧 完全消去 (全部 消して ベリファイ・BD は 1 時間 以上 かかる ことも)" \
        --width="$(W 560)" --height="$(W 260)" 2>/dev/null) || return 0
    case "$how" in
        quick) ERASE_HOW=quick ;;
        full)
            case "$DISC_TYPE" in
                CD-RW*|*DVD-RW*equential*) ERASE_HOW=blank_all ;;
                *DVD-RW*estricted*)        ERASE_HOW=deformat ;;
                *)                         ERASE_HOW=zero ;;
            esac ;;
        *) return 0 ;;
    esac
    zenity --question --title="⚠️ 本当に 消す？" --no-markup --width="$(W 420)" 2>/dev/null --text="【注意】
${TARGET} の ディスク (${DISC_TYPE}) の 中身は、全部 消えて 戻らないよ。

消していい？" || return 0
    run_job "$THEME_EMOJI 消している 最中..." "ディスクを 消しているよ (閉じないでね)..." job_erase_disc
    case "$JOB_RC" in
        0)   if [ "$ERASE_HOW" = quick ]; then show_ok "ディスクを 消したよ！\nそのまま 焼けるよ 🎉"
             else show_ok "完全消去と ベリファイが 終わったよ！\n前の 中身は 全部 消えたよ。そのまま 焼けるよ 🎉"; fi ;;
        2)   show_job_error "完全消去の ベリファイに 失敗したよ。消えて いない 所が あるかも。\nもう一度 やるか、ディスクを 替えてね。" ;;
        3)   show_job_error "消した あと、ディスクを 認識できなかったよ。トレイを 閉じて、もう一度 確かめてね。" ;;
        255) show_cancelled "止めたよ。ディスクは 途中までの 状態だよ (もう一度 消してね)。" ;;
        *)   show_job_error "ディスクを 消せなかったよ。" ;;
    esac
}

# ==============================================================================
# 📂 モード8: R / RW に ファイルを 足す (追記・Ver.4・ご本人「R でも 書きこみ 可能な 状態なら」)
#   前の 中身は そのまま・新しい セッションで 足す (閉じない ので また 足せる)
#   同じ 名前が もう ある 時は、新しい 方に なる (前の ものは 見えなく なる)・起動 ディスクには ならない (データ用)
# ==============================================================================
job_add_files() {
    write_safe_log "📂 ${TARGET} に ファイルを 足しているよ..."
    local sr
    sr=$(fast_opt on)
    phase 0 85
    run_live "📂 足している" sudo -n xorriso -dev "$TARGET" -speed max ${sr:+-stream_recording "$sr"} -md5 on -joliet on -rockridge on "${ADD_MAP[@]}" -commit \
        || { write_safe_log "❌ 足せなかったよ"; return 1; }
    # 🔍 [Ver.4] ベリファイ: 足した ファイルを ディスクから 読み直して、焼く 時の 指紋 (MD5) と くらべるよ
    #    (前から 入っていた ファイルは 指紋が ないので そのまま・ちがいが あれば 失敗)
    phase 85 99
    write_safe_log "🔍 足した ファイルを 読み直して くらべているよ (ベリファイ)..."
    if sudo -n xorriso -md5 on -indev "$TARGET" -check_md5_r FAILURE / -- >>"$JOB_LOG" 2>&1; then
        write_safe_log "✨🎉 ベリファイ成功！"
        return 0
    fi
    write_safe_log "❌💦 ベリファイ失敗：データにちがいがあったよ"
    return 2
}

do_add_files() {
    local kind list p total=0 free blocks names=""
    TARGET="$(pick_optical_drive)" || return 0
    [ -n "$TARGET" ] || return 0
    zenity --question --title="📂 ファイルを 足す" --no-markup --width="$(W 420)" 2>/dev/null --text="💿 ドライブ: ${TARGET}

ファイルを 足したい ディスクを 入れてから「はい」を 押してね。" || return 0
    disc_ready "$TARGET" 30 || { show_no_disc; return 0; }
    if [ "$DISC_APPEND" != 1 ] && [ "$DISC_RW" != 1 ]; then
        eject_bad "$TARGET"
        zenity --error --no-markup --width="$(W 440)" 2>/dev/null --text="このディスク (${DISC_TYPE}) は もう 閉じて いるので、足せないよ。"
        return 0
    fi
    kind=$(zenity --list --title="📂 何を 足す？" --text="💿 ${DISC_TYPE}  ($( [ "$DISC_STATUS" = blank ] && echo まっさら || echo 書きこみ済み・追記できる))" \
        --column="ID" --column="足す もの" --hide-column=1 \
        files "📄 ファイル (いくつでも)" folder "📁 フォルダー (中身ごと)" \
        --width="$(W 480)" --height="$(W 240)" 2>/dev/null) || return 0
    pick_wait
    if [ "$kind" = folder ]; then
        list=$(zenity --file-selection --directory --title="📁 足す フォルダーを えらんでね" --filename="$WORK_HERE/" \
            --width="$(W 800)" --height="$(W 560)" 2>/dev/null) || return 0
    else
        list=$(zenity --file-selection --multiple --separator=$'\n' --title="📄 足す ファイルを えらんでね (いくつでも)" --filename="$WORK_HERE/" \
            --width="$(W 800)" --height="$(W 560)" 2>/dev/null) || return 0
    fi
    ADD_MAP=()
    while IFS= read -r p; do
        [ -n "$p" ] && [ -e "$p" ] || continue
        ADD_MAP+=(-map "$p" "/$(basename -- "$p")")
        # 📏 ディスクの 中では ファイル ごとに 2048 バイトの 区切りで 使う (フォルダーの 分も 少し)
        total=$(( total + $(find "$p" \( -type f -printf '%s\n' \) -o \( -type d -printf '2048\n' \) 2>/dev/null \
            | awk '{ n += int(($1 + 2047) / 2048) * 2048 } END { print n + 0 }') ))
        names+="・$(basename -- "$p")"$'\n'
    done <<<"$list"
    [ "${#ADD_MAP[@]}" -gt 0 ] || return 0
    total=$(( total + total / 100 + 1048576 ))     # 📏 名前の 表などの ぶん (1% ＋ 1MB)
    blocks="$(sudo -n xorriso -outdev "$TARGET" -tell_media_space 2>/dev/null | sed -n 's/^Media space *: *\([0-9]*\)s.*/\1/p' | head -n 1)"
    free=$(( ${blocks:-0} * 2048 ))
    if [ "$free" -gt 0 ] && [ "$total" -gt "$free" ]; then
        zenity --error --no-markup --width="$(W 440)" 2>/dev/null --text="空きが 足りないよ。
足す もの: 約 $(disc_size "$total")
ディスクの 空き: $(disc_size "$free")"
        return 0
    fi
    zenity --question --title="📂 足して いい？" --no-markup --width="$(W 460)" 2>/dev/null --text="💿 ${DISC_TYPE} に 足すよ (前の 中身は そのまま)
${names}
大きさ: 約 $(disc_size "$total")$( [ "$free" -gt 0 ] && echo " / 空き: $(disc_size "$free") (足した あと 約 $(disc_size $(( free - total ))))")
同じ 名前が もう ある 時は、新しい 方に なるよ。" || return 0
    run_job "$THEME_EMOJI 足している 最中..." "ディスクに ファイルを 足して、ベリファイしているよ (閉じないでね)..." job_add_files
    case "$JOB_RC" in
        0)   show_ok "ファイルを 足して、ベリファイも 終わったよ！\nディスクは 閉じて いないので、また 足せるよ 🎉" ;;
        2)   show_job_error "足した ファイルの ベリファイに 失敗したよ。データに ちがいが あるよ。\nメディアを 替えて、やり直してね。" ;;
        255) show_cancelled "止めたよ。足す 途中だったので、ディスクを 確かめてね。" ;;
        *)   show_job_error "ファイルを 足せなかったよ。" ;;
    esac
}

# ==============================================================================
# 💾 モード9: USB みたいに 使える ディスク (UDF・Ver.8・ご本人「USB 感覚の ような コピー ペーストが できる Disk」)
#   BD-RE・DVD-RAM・DVD+RW・DVD-RW を UDF の 形に して、Nemo で コピー＆ペースト できる ように するよ
#   ・CD-RW と 1 回 だけの ディスク (R) は できないよ (トレイを 開ける)
#   ・作る 時は 中身が 全部 消える・あとは ふつうの フォルダー みたいに 足したり 消したり できる
#   ・外す 時は Nemo の ⏏️ (取り出す) を 押してね (書きこみ 途中で 抜かない ように)
# ==============================================================================
udf_kind() {
    case "$DISC_TYPE" in
        *BD-RE*)      echo hd ;;
        *DVD-RAM*)    echo dvdram ;;
        *DVD+RW*)     echo dvdrw ;;
        *DVD-RW*)     echo dvdrw ;;
        *)            echo "" ;;
    esac
}

job_make_udf() {
    local mp opts
    phase 0 40
    write_safe_log "🧽 ディスクを 書き換え できる 形に しているよ (新品の BD-RE・DVD-RW は 時間が かかるよ)..."
    run_live "🧽 形を 作っている" sudo -n xorriso -outdev "$TARGET" -format as_needed -blank as_needed \
        || { write_safe_log "❌ 形を 作れなかったよ"; return 1; }
    case "$DISC_TYPE" in
        *DVD-RW*) case "$DISC_TYPE" in *estricted*) ;; *)
            run_live "🧽 上書き できる 形に している" sudo -n xorriso -outdev "$TARGET" -format full \
                || { write_safe_log "❌ 上書き できる 形に できなかったよ"; return 1; } ;; esac ;;
    esac
    phase 40 80
    sudo -n blockdev --flushbufs "$TARGET" >>"$JOB_LOG" 2>&1 || true
    wait_for_media "$TARGET" 40 || { write_safe_log "⚠️ ディスクを 認識できなかったよ"; return 3; }
    write_safe_log "💾 UDF の 形を 書きこんでいるよ..."
    sudo -n mkudffs --utf8 --media-type="$UDF_MEDIA" --blocksize=2048 --udfrev=0x0201 \
        --label="$UDF_LABEL" "$TARGET" >>"$JOB_LOG" 2>&1 || { write_safe_log "❌ UDF を 作れなかったよ"; return 1; }
    phase 80 99
    write_safe_log "📂 つないでいるよ (マウント)..."
    sudo -n blockdev --rereadpt "$TARGET" >/dev/null 2>&1 || true
    sleep 2
    udisksctl mount -b "$TARGET" >>"$JOB_LOG" 2>&1 || true
    mp="$(findmnt -rn -S "$TARGET" -o TARGET 2>/dev/null | head -n 1)"
    opts="$(findmnt -rn -S "$TARGET" -o OPTIONS 2>/dev/null | head -n 1)"
    jlog "UDF: つないだ 場所 ${mp/#$HOME/\~} (${opts:-?})"
    [ -n "$mp" ] || { write_safe_log "⚠️ つなげなかったよ (ディスクを 入れ直すと つながる ことが あるよ)"; return 5; }
    case ",$opts," in *,rw,*) ;; *) write_safe_log "⚠️ 読む だけで つながったよ"; return 6 ;; esac
    UDF_MP="$mp"
    write_safe_log "✨ できたよ: ${mp/#$HOME/\~}"
    return 0
}

do_udf_disc() {
    if ! command -v mkudffs >/dev/null 2>&1; then
        say "${LEMON}📦 足りない道具を入れるね: udftools${NC}"
        sudo -n apt-get install -y udftools >>"$JOB_LOG" 2>&1
        if ! command -v mkudffs >/dev/null 2>&1; then
            save_error_log "必要な道具 (udftools) を入れられませんでした"
            zenity --error --text="必要な道具 (udftools) を入れられませんでした。" --width="$(W 360)" 2>/dev/null
            return 0
        fi
    fi
    TARGET="$(pick_optical_drive)" || return 0
    [ -n "$TARGET" ] || return 0
    zenity --question --title="💾 USB みたいに 使える ディスク" --no-markup --width="$(W 480)" 2>/dev/null --text="💿 ドライブ: ${TARGET}

BD-RE・DVD-RAM・DVD+RW・DVD-RW を 入れてから「はい」を 押してね。
Nemo で コピー＆ペースト できる ディスク (UDF) に するよ。
(CD-RW と 1 回 だけの ディスク (R) は できないよ)" || return 0
    disc_ready "$TARGET" 30 || { show_no_disc; return 0; }
    UDF_MEDIA="$(udf_kind)"
    if [ -z "$UDF_MEDIA" ]; then
        eject_bad "$TARGET"
        zenity --error --no-markup --width="$(W 460)" 2>/dev/null --text="このディスク (${DISC_TYPE:-?}) は USB みたいには 使えないよ。

使える ディスク: BD-RE・DVD-RAM・DVD+RW・DVD-RW
(1 回 だけの ディスク には「📂 ファイルを 足す」が 使えるよ)"
        return 0
    fi
    UDF_LABEL="$(zenity --entry --title="🏷️ ディスクの 名前" --text="ディスクの 名前を 決めてね (英数字)" \
        --entry-text="CUTE_DISC" --width="$(W 400)" 2>/dev/null)" || return 0
    UDF_LABEL="$(printf '%s' "$UDF_LABEL" | tr -c 'A-Za-z0-9_-' '_' | cut -c1-30)"
    UDF_LABEL="${UDF_LABEL%_}"; [ -n "$UDF_LABEL" ] || UDF_LABEL="CUTE_DISC"
    zenity --question --title="⚠️ 本当に 作る？" --no-markup --width="$(W 440)" 2>/dev/null --text="【注意】
${TARGET} の ディスク (${DISC_TYPE}) の 中身は、全部 消えて 戻らないよ。

🏷️ 名前: ${UDF_LABEL}
作って いい？" || return 0
    unmount_device "$TARGET" || true
    UDF_MP=""
    run_job "$THEME_EMOJI USB みたいな ディスクを 作っている 最中..." "ディスクを UDF に しているよ (閉じないでね)..." job_make_udf
    case "$JOB_RC" in
        0)   if command -v nemo >/dev/null 2>&1; then nemo -- "$UDF_MP" >/dev/null 2>&1 & disown; fi
             show_ok "USB みたいに 使える ディスクが できたよ！ 🎉\nNemo で コピー＆ペースト してね。\n外す 時は Nemo の ⏏️ (取り出す) を 押してね。" ;;
        3)   show_job_error "形を 作った あと、ディスクを 認識できなかったよ。トレイを 閉じて、もう一度 やってね。" ;;
        5)   show_job_error "UDF は できたけど、つなげなかったよ。\nディスクを 1 回 出して 入れ直すと、Nemo に 出て くるよ。" ;;
        6)   show_job_error "UDF は できたけど、読む だけで つながったよ。\nこの ドライブか ディスクは、Linux から 直接 書きこめない みたい。" ;;
        255) show_cancelled "止めたよ。ディスクは 途中までの 状態だよ (もう一度 作ってね)。" ;;
        *)   show_job_error "USB みたいな ディスクを 作れなかったよ。" ;;
    esac
}

# ==============================================================================
# 🖥️ モード6: ドライブに入れた ディスクを QEMU で 起動して 見る (Ver.3・読む だけ)
#   ・QEMU は ふつうの ユーザーで 動かすよ (root だと 画面が 出ない ことが あるので)
#   ・ディスクは -cdrom で 渡す (読み専用)・どこにも 書きこまないよ
# ==============================================================================
qemu_ready() {
    command -v qemu-system-x86_64 >/dev/null 2>&1 && { [ -d /usr/share/ovmf ] || [ -d /usr/share/OVMF ]; } && return 0
    say "${LEMON}📦 QEMU の 道具を 入れるね: qemu-system-x86 qemu-system-gui ovmf${NC}"
    sudo -n apt-get install -y qemu-system-x86 qemu-system-gui ovmf >>"$JOB_LOG" 2>&1 || true
    command -v qemu-system-x86_64 >/dev/null 2>&1
}

do_qemu_disc() {
    DISC_DEV="$(pick_optical_drive)" || return 0
    [ -n "$DISC_DEV" ] || return 0
    if [ ! -r "$DISC_DEV" ]; then
        zenity --error --no-markup --width="$(W 440)" 2>/dev/null --text="$DISC_DEV を読む権限がないよ。
次を実行して、ログインし直してね:
sudo usermod -aG cdrom $USER"
        return 0
    fi
    local media
    media="$(detect_media "$DISC_DEV")"
    if [ "$media" = "NONE" ]; then
        zenity --error --text="ディスクが入っていないか、読み取れないよ。" --width="$(W 340)" 2>/dev/null
        return 0
    fi
    if ! qemu_ready; then
        jlog "QEMU を入れられませんでした"
        show_job_error "QEMU を 入れられなかったよ。"
        return 0
    fi

    qemu_cd_loop "$DISC_DEV" "$media"
}



# 🖥️ CD として QEMU で 起動して 見る 係 (ディスクの ドライブ・ISO ファイル)   使い方: qemu_cd_loop 道 説明
qemu_cd_loop() {
    local cd="$1" what="$2"
    local mode mem fw code vars vcopy rc qerr
    mem=2048
    [ "$(awk '/MemTotal/{print int($2/1024)}' /proc/meminfo 2>/dev/null || echo 0)" -ge 8000 ] && mem=4096
    while :; do
        mode=$(zenity --list --title="🖥️ ディスクを QEMU で 見る" --no-markup \
            --text="💿 ${cd} (${what}) を 起動して 見るよ (読む だけ)
閉じると この 画面に 戻るよ。やめる 時は「キャンセル」" \
            --column="ID" --column="起動の 形" \
            UEFI "⚡ UEFI で 起動 (今の PC の ふつう)" \
            BIOS "🕰️ BIOS で 起動 (古い 形)" \
            --hide-column=1 --width="$(W 480)" --height="$(W 260)" 2>/dev/null) || return 0
        [ -n "$mode" ] || return 0

        local args=(-name "Cute_Disk_manager ディスク確認 (${mode})" -m "$mem" -cdrom "$cd" -boot d)
        [ -r /dev/kvm ] && [ -w /dev/kvm ] && args+=(-enable-kvm)
        vcopy=""
        if [ "$mode" = "UEFI" ]; then
            fw=""
            for f in /usr/share/ovmf/OVMF.fd /usr/share/OVMF/OVMF.fd; do [ -f "$f" ] && { fw="$f"; break; }; done
            if [ -n "$fw" ]; then
                args+=(-bios "$fw")
            else
                code=""
                for pair in OVMF_CODE_4M.fd:OVMF_VARS_4M.fd OVMF_CODE.fd:OVMF_VARS.fd; do
                    code="/usr/share/OVMF/${pair%%:*}"; vars="/usr/share/OVMF/${pair##*:}"
                    [ -f "$code" ] && [ -f "$vars" ] && break
                    code=""
                done
                if [ -z "$code" ]; then
                    jlog "UEFI の部品 (OVMF) が見つかりません"
                    show_job_error "UEFI の 部品 (OVMF) が 見つからないよ。sudo apt install ovmf を 試してね。"
                    continue
                fi
                vcopy="$(mktemp "${TMPDIR:-/tmp}/cute-media-ovmf.XXXXXXXX")"
                cp -- "$vars" "$vcopy"
                args+=(-machine q35 -drive "if=pflash,format=raw,readonly=on,file=${code}" -drive "if=pflash,format=raw,file=${vcopy}")
            fi
        fi
        say "${SKY}🖥️ QEMU を 窓で 開くよ (${mode}・${cd}・読む だけ)。おわったら 窓の ✕ で 閉じてね${NC}"
        say "${GRAY}   (マウスが 戻らない 時は Ctrl+Alt+G)${NC}"
        jlog "QEMU: qemu-system-x86_64 ${args[*]}"
        qerr="$(mktemp "${TMPDIR:-/tmp}/cute-media-qemu.XXXXXXXX")"
        rc=0
        qemu-system-x86_64 "${args[@]}" 2>"$qerr" || rc=$?
        cat -- "$qerr" >> "$JOB_LOG" 2>/dev/null
        rm -f -- "$qerr"
        [ -n "$vcopy" ] && rm -f -- "$vcopy"
        if [ "$rc" -ne 0 ]; then
            show_job_error "QEMU が エラーで 終わったよ (終わりの 番号 ${rc})。"
        else
            say "${MINT}   ✅ QEMU を 閉じたよ (ディスクには 何も 書いていないよ)${NC}"
        fi
    done
}

# ==============================================================================
# 🎨 モード5: 設定 (テーマとダイアログの大きさ)
# ==============================================================================
do_settings() {
    local what
    what=$(zenity --list --title="⚙️ Cute_Disk_manager 設定" --no-markup \
        --text="変えたい ものを えらんでね。" \
        --column="ID" --column="設定" --hide-column=1 \
        look "🎨 テーマと ダイアログの 大きさ" \
        term "🖥️ ターミナル (実況係) on / off  (いま: $( [ "$TERMINAL_AUTO_START" = 1 ] && echo on || echo off))" \
        logs "📝 ログの 場所を 開く (エラーの 時だけ 作るよ)" \
        --width="$(W 520)" --height="$(W 280)" 2>/dev/null) || return 0
    case "$what" in
        look) do_look_settings ;;
        term) do_terminal_setting ;;
        logs) do_open_logs ;;
    esac
}

do_look_settings() {
    local result new_theme new_size
    result=$(zenity --forms --title="🎨 ⚙️ Cute_Disk_manager 設定" \
        --text="お気に入りのテーマと、ダイアログの大きさを選んでね 📐\n(ログはエラーの時だけ作るよ)" \
        --add-combo="🎨 テーマ" --combo-values="🎀 ゆめかわベリー|🌌 まどろみラベンダー|❄️ しろくまアイス|🍫 チョコミント" \
        --add-combo="📐 ダイアログの大きさ" --combo-values="小|中|大" \
        --separator="," --width="$(W 460)" 2>/dev/null) || return 0

    new_theme="$(cut -d',' -f1 <<<"$result")"
    new_size="$(cut -d',' -f2 <<<"$result")"
    case "$new_theme" in
        "🎀 ゆめかわベリー"|"🌌 まどろみラベンダー"|"❄️ しろくまアイス"|"🍫 チョコミント") THEME_NAME="$new_theme" ;;
    esac
    case "$new_size" in 小|中|大) DIALOG_SIZE="$new_size" ;; esac

    save_config
    zenity --info --title="✨ 完了" --text="設定を保存したよ！ 次から使われるよ 🎀" --width="$(W 300)" 2>/dev/null
}


# ==============================================================================
# 🎀 はじまり
# ==============================================================================
CHOICE=""
# 🌉 橋渡し係を 作る 係 (handmade 5.11.305 から・CUTE_RESCUE の USB を ISO に する 時)
u2i_cdboot_build() {
    local out="$1" t d crt="" lds="" f rc=0
    for f in gcc:gcc objcopy:binutils; do
        command -v "${f%%:*}" >/dev/null 2>&1 || sudo -n env DEBIAN_FRONTEND=noninteractive apt-get install -y -q "${f#*:}" >> "$JOB_LOG" 2>&1
    done
    [ -f /usr/include/efi/efi.h ] || sudo -n env DEBIAN_FRONTEND=noninteractive apt-get install -y -q gnu-efi >> "$JOB_LOG" 2>&1
    for d in /usr/lib /usr/lib64 /usr/lib/gnuefi /usr/lib/x86_64-linux-gnu; do
        [ -f "$d/crt0-efi-x86_64.o" ] && [ -f "$d/elf_x86_64_efi.lds" ] && { crt="$d/crt0-efi-x86_64.o"; lds="$d/elf_x86_64_efi.lds"; break; }
    done
    command -v gcc >/dev/null 2>&1 && command -v objcopy >/dev/null 2>&1 && [ -n "$crt" ] && [ -f /usr/include/efi/efi.h ] \
        || { jlog "🌉 橋渡し係: 作る 道具 (gcc・gnu-efi) が そろわない"; return 1; }
    t="$(mktemp -d /tmp/cute_cdboot_XXXXXX)" || return 1
    cat > "$t/cdboot.c" << 'CDBOOT_EOF'
/* 🌉 cute_cdboot.efi (odameとAI-Claude君の共同制作)
 * GRUB から 呼ばれて、ディスクの 起動の 入口 (El Torito の 部屋) に 置いた Windows の 起動係を 呼ぶ
 * Windows の 起動係は El Torito の 部屋から 呼ばれると「ディスクから 起動した」と 分かり、ディスクの UDF を 読める
 * (GRUB から 直接 呼ぶと ディスク まるごとを 渡すので「error: unknown error.」で 戻って いた) */
#include <efi.h>
#include <efilib.h>
static CHAR16 *WIN = L"\\EFI\\BOOT\\cute_winx64.efi";
static CHAR16 *MARK = L"\\cute_win.mark";
static BOOLEAN has_cdrom(EFI_DEVICE_PATH *dp) {
    for (; dp && !IsDevicePathEnd(dp); dp = NextDevicePathNode(dp))
        if (DevicePathType(dp) == MEDIA_DEVICE_PATH && DevicePathSubType(dp) == MEDIA_CDROM_DP) return TRUE;
    return FALSE;
}
static BOOLEAN file_ok(EFI_HANDLE h, CHAR16 *p) {
    EFI_FILE_IO_INTERFACE *fs; EFI_FILE *root, *f;
    if (EFI_ERROR(uefi_call_wrapper(BS->HandleProtocol, 3, h, &FileSystemProtocol, (void **)&fs))) return FALSE;
    if (EFI_ERROR(uefi_call_wrapper(fs->OpenVolume, 2, fs, &root))) return FALSE;
    if (EFI_ERROR(uefi_call_wrapper(root->Open, 5, root, &f, p, EFI_FILE_MODE_READ, 0))) {
        uefi_call_wrapper(root->Close, 1, root); return FALSE;
    }
    uefi_call_wrapper(f->Close, 1, f); uefi_call_wrapper(root->Close, 1, root);
    return TRUE;
}
EFI_STATUS efi_main(EFI_HANDLE image, EFI_SYSTEM_TABLE *systab) {
    EFI_LOADED_IMAGE *li = NULL; EFI_DEVICE_PATH *me = NULL, *dp; EFI_HANDLE *hs = NULL, img;
    UINTN n = 0, i, msz = 0; int pass; EFI_STATUS st;
    InitializeLib(image, systab);
    if (!EFI_ERROR(uefi_call_wrapper(BS->HandleProtocol, 3, image, &LoadedImageProtocol, (void **)&li)) && li)
        me = DevicePathFromHandle(li->DeviceHandle);
    if (me) msz = DevicePathSize(me) - sizeof(EFI_DEVICE_PATH);
    if (EFI_ERROR(LibLocateHandle(ByProtocol, &FileSystemProtocol, NULL, &n, &hs))) n = 0;
    for (pass = 0; pass < 2; pass++) {          /* 0: GRUB が 読んだ ディスクの 入口だけ・1: ほかの ディスクも */
        for (i = 0; i < n; i++) {
            dp = DevicePathFromHandle(hs[i]);
            if (!has_cdrom(dp)) continue;
            if (pass == 0 && (!me || msz == 0 || DevicePathSize(dp) <= msz || CompareMem(dp, me, msz) != 0)) continue;
            if (!file_ok(hs[i], MARK) || !file_ok(hs[i], WIN)) continue;
            Print(L"Cute: Windows repair from the disc (El Torito)\n");
            st = uefi_call_wrapper(BS->LoadImage, 6, FALSE, image, FileDevicePath(hs[i], WIN), NULL, 0, &img);
            if (EFI_ERROR(st)) { Print(L"Cute: LoadImage %r\n", st); continue; }
            st = uefi_call_wrapper(BS->StartImage, 3, img, NULL, NULL);
            Print(L"Cute: Windows boot manager returned %r\n", st);
            return st;
        }
    }
    Print(L"Cute: El Torito room with Windows files is not found\n");
    return EFI_NOT_FOUND;
}
CDBOOT_EOF
    gcc -I/usr/include/efi -I/usr/include/efi/x86_64 -fpic -ffreestanding -fno-stack-protector -fno-stack-check \
        -fshort-wchar -mno-red-zone -maccumulate-outgoing-args -O2 -c "$t/cdboot.c" -o "$t/cdboot.o" >> "$JOB_LOG" 2>&1 \
      && ld -shared -Bsymbolic -nostdlib -T "$lds" "$crt" "$t/cdboot.o" -o "$t/cdboot.so" -L"${crt%/*}" -L/usr/lib -lefi -lgnuefi >> "$JOB_LOG" 2>&1 \
      && objcopy -j .text -j .sdata -j .data -j .rodata -j .dynamic -j .dynsym -j .rel -j .rela -j '.rel.*' -j '.rela.*' -j .reloc \
           --target efi-app-x86_64 --subsystem=10 "$t/cdboot.so" "$out" >> "$JOB_LOG" 2>&1 \
      || rc=1
    rm -rf "$t"
    [ "$rc" = 0 ] && [ -s "$out" ] || { jlog "🌉 橋渡し係を 作れなかった (ログ)"; rm -f "$out"; return 1; }
    jlog "🌉 橋渡し係 (cute_cdboot.efi) を 作った: $(stat -c %s "$out") バイト"
    return 0
}

# ==============================================================================
# 🔌 モード10: 起動できる USB を ISO に (Cute_Disk_manager Ver.1.0・ご本人 2026-12-18)
#   ・USB は 読む だけ (書きこまない・形も 変えない)
#   ・見分ける もの
#       iso     … ISO を そのまま 書いた USB (Ubuntu・Mint など) → 元の ISO と 同じ 大きさ だけ 写す (いちばん 確か)
#       rescue  … CUTE_RESCUE の USB → handmade の ディスク用 ISO と 同じ 作り方 (UDF・橋渡し係)
#       windows … Windows の インストール / 修復 USB → Windows の ディスクと 同じ 形 (UDF・etfsboot・efisys)
#       grub    … Linux (GRUB / isolinux) の USB → GRUB の El Torito (BIOS) ＋ EFI の 部屋 (UEFI)
#       data    … 起動の しくみが 分からない → 中身 だけの ISO (起動は しない)
#   ・ISO は UDF ＋ ISO9660 レベル 3 (4GB を 超える ファイルも OK)・md5 / sha256 も 作る
#   ・できた あと 中身を USB と 1 つずつ くらべる (ベリファイ)
# ==============================================================================
U2I_WIN_PARTS="Windows/Boot/Resources:boot/resources,efi/microsoft/boot/resources Windows/Boot/EFI/bootmgr.efi:bootmgr.efi Windows/Boot/EFI/memtest.efi:efi/microsoft/boot/memtest.efi Windows/Boot/PCAT/memtest.exe:boot/memtest.exe"
U2I_W=""; U2I_MOUNTS=(); U2I_DEV=""; U2I_KIND=""; U2I_ROOT=""; U2I_LABEL=""; U2I_ISOSIZE=0; U2I_PART=""
U2I_KINDNAME=""; U2I_OUT=""; U2I_QEMU=""; U2I_NOTE=""

# 🧹 つないだ 部屋を 外して、作業場所を 消すよ
u2i_cleanup() {
    local m
    for m in "${U2I_MOUNTS[@]}"; do
        sudo -n umount "$m" >/dev/null 2>&1 || sudo -n umount -l "$m" >/dev/null 2>&1
    done
    U2I_MOUNTS=()
    if [ -n "$U2I_W" ] && [ -d "$U2I_W" ]; then
        sudo -n rm -rf -- "${U2I_W:?}" 2>/dev/null || rm -rf -- "${U2I_W:?}" 2>/dev/null
    fi
    U2I_W=""
}

# 🔤 大文字 小文字を 気に しないで さがすよ   使い方: u2i_ci 部屋 a/b/c → 見つかった 本当の 道 (部屋からの)
u2i_ci() {
    local base="$1" rel="$2" cur="" part hit
    local IFS=/
    for part in $rel; do
        [ -n "$part" ] || continue
        hit="$(sudo -n find "$base${cur:+/$cur}" -mindepth 1 -maxdepth 1 -iname "$part" -printf '%f\n' 2>/dev/null | head -n 1)"
        [ -n "$hit" ] || return 1
        cur="${cur:+$cur/}$hit"
    done
    printf '%s\n' "$cur"
}

# 📛 ISO の 名前 (ラベル) に 使える 形に するよ (英数字 と _ - . ・32 文字 まで)
u2i_label() {
    local l
    l="$(printf '%s' "$1" | head -n 1 | tr -c 'A-Za-z0-9_.-' '_' | cut -c1-32)"
    l="${l%_}"; l="${l#_}"
    printf '%s\n' "${l:-CUTE_USB_ISO}"
}

# 🔌 元に する USB を えらぶよ (システムの ディスクは 出さない)
u2i_pick_source() {
    local name tran rm size model labs args=()
    while read -r name; do
        [ -n "$name" ] || continue
        tran="$(lsblk -dn -o TRAN "/dev/$name" 2>/dev/null | tr -d ' ')"
        rm="$(lsblk -dn -o RM "/dev/$name" 2>/dev/null | tr -d ' ')"
        case "$tran:$rm:$name" in usb:*|*:1:*|*:*:mmcblk*) ;; *) continue ;; esac
        is_system_disk "/dev/$name" && continue
        size="$(lsblk -dn -o SIZE "/dev/$name" 2>/dev/null | tr -d ' ')"
        [ -n "$size" ] && [ "$size" != 0B ] || continue
        model="$(lsblk -dn -o MODEL "/dev/$name" 2>/dev/null | sed 's/^ *//;s/ *$//')"
        labs="$(lsblk -nr -o LABEL "/dev/$name" 2>/dev/null | sed '/^$/d' | head -n 3 | sed 's/\\x20/ /g' | paste -sd ',' -)"
        args+=("/dev/$name" "$size  (${model:-モデル不明})" "${labs:-ー}")
    done < <(lsblk -dn -o NAME,TYPE 2>/dev/null | awk '$2=="disk"{print $1}')
    if [ "${#args[@]}" -eq 0 ]; then
        zenity --error --no-markup --width="$(W 440)" 2>/dev/null \
            --text="元に できる USB メモリ / SD カードが 見つからなかったよ。
(システムの ディスクは 安全の ため 出さないよ)"
        return 1
    fi
    zenity --list --title="🔌 ISO に する USB を えらんでね" --no-markup \
        --text="えらんだ USB は 読む だけ だよ (何も 書きこまないよ)。" \
        --column="デバイス" --column="容量・モデル" --column="部屋の 名前" \
        "${args[@]}" --width="$(W 600)" --height="$(W 300)" 2>/dev/null
}

# 🔍 USB の 中を 見て 形を 見分けるよ (部屋は 読む だけで つなぐ)
u2i_detect() {
    local dev="$1" t p fs mp n=0 opts root="" kind="" lab="" k
    U2I_KIND=""; U2I_ROOT=""; U2I_LABEL=""; U2I_ISOSIZE=0; U2I_PART=""
    U2I_W="$(mktemp -d "${TMPDIR:-/tmp}/cute-u2i.XXXXXXXX")" || return 1
    # ① ISO を そのまま 書いた USB (ディスク まるごとが iso9660)
    #   UDF つきの ISO (CUTE_RESCUE_Disk.iso など) は blkid が udf と 言う ので、16 番目の セクタの 印 (CD001) で 見る
    t="$(sudo -n dd if="$dev" bs=2048 skip=16 count=1 status=none 2>/dev/null | head -c 6 | tail -c 5)"
    if [ "$t" = CD001 ]; then
        local vs bs
        vs="$(sudo -n dd if="$dev" bs=2048 skip=16 count=1 status=none 2>/dev/null | od -An -t u4 -j 80 -N 4 | tr -d ' ')"
        bs="$(sudo -n dd if="$dev" bs=2048 skip=16 count=1 status=none 2>/dev/null | od -An -t u2 -j 128 -N 2 | tr -d ' ')"
        if [ "${vs:-0}" -gt 0 ] && [ "${bs:-0}" -gt 0 ]; then
            U2I_KIND=iso; U2I_ISOSIZE=$(( vs * bs ))
            U2I_LABEL="$(u2i_label "$(sudo -n blkid -p -o value -s LABEL "$dev" 2>/dev/null)")"
            jlog "🔍 ISO を そのまま 書いた USB: ${U2I_ISOSIZE} バイト (ラベル ${U2I_LABEL})"
            return 0
        fi
    fi
    # ② 部屋 ごとに 読む だけで つないで 中を 見る
    while read -r p; do
        [ -n "$p" ] || continue
        fs="$(sudo -n blkid -o value -s TYPE "$p" 2>/dev/null)"
        case "$fs" in vfat|exfat|ntfs|ext2|ext3|ext4|iso9660|udf|btrfs|xfs) ;; *) continue ;; esac
        mp="$(findmnt -rn -o TARGET -S "$p" 2>/dev/null | head -n 1)"
        if [ -z "$mp" ]; then
            n=$(( n + 1 )); mp="$U2I_W/m$n"; mkdir -p "$mp"
            opts=ro
            case "$fs" in vfat) opts=ro,utf8,shortname=mixed ;; ext3|ext4) opts=ro,noload ;; esac
            if ! sudo -n mount -o "$opts" "$p" "$mp" >>"$JOB_LOG" 2>&1; then
                sudo -n mount -o ro "$p" "$mp" >>"$JOB_LOG" 2>&1 || { jlog "🔍 $p ($fs) を つなげなかった"; continue; }
            fi
            U2I_MOUNTS+=("$mp")
        fi
        jlog "🔍 部屋 $p ($fs) → $mp"
        if sudo -n test -f "$mp/.cute_rescue_boot"; then k=rescue
        elif u2i_ci "$mp" bootmgr >/dev/null && u2i_ci "$mp" sources/boot.wim >/dev/null; then k=windows
        elif u2i_ci "$mp" boot/grub/grub.cfg >/dev/null || u2i_ci "$mp" EFI/BOOT/grub.cfg >/dev/null \
             || u2i_ci "$mp" isolinux/isolinux.bin >/dev/null || u2i_ci "$mp" grub/grub.cfg >/dev/null; then k=grub
        else k=data
        fi
        # えらぶ 順: rescue > windows > grub > data (data は いちばん 大きい 部屋)
        case "$kind:$k" in
            :*|data:rescue|data:windows|data:grub|grub:rescue|grub:windows|windows:rescue) kind="$k"; root="$mp"; U2I_PART="$p" ;;
            data:data)
                [ "$(sudo -n du -sb "$mp" 2>/dev/null | cut -f1)" -gt "$(sudo -n du -sb "$root" 2>/dev/null | cut -f1)" ] 2>/dev/null \
                    && { root="$mp"; U2I_PART="$p"; } ;;
        esac
    done < <(lsblk -nr -o PATH,TYPE "$dev" 2>/dev/null | awk '$2=="part"{print $1}')
    [ -n "$kind" ] || return 1
    U2I_KIND="$kind"; U2I_ROOT="$root"
    lab="$(sudo -n blkid -o value -s LABEL "$U2I_PART" 2>/dev/null)"
    [ "$kind" = rescue ] && lab=CUTE_RESCUE
    U2I_LABEL="$(u2i_label "$lab")"
    jlog "🔍 見分けた 形: $kind (部屋 $U2I_PART・ラベル $U2I_LABEL)"
    return 0
}

# 💾 小さい FAT の 部屋 (El Torito の UEFI の 入口) を 作るよ   使い方: u2i_fat 出口 KB
u2i_fat() {
    rm -f -- "$1"
    mkfs.vfat -C -n CUTE_EFI "$1" "$2" >/dev/null 2>&1
}

# ⚡ UEFI の 入口の 中に 置く grub.cfg (この ISO だけの 目印で さがして、ISO の 中の メニューへ)
u2i_efi_cfg() {
    local mark="$1" cfg="$2" out="$3"
    {
        echo "search --no-floppy --file --set=root /$mark"
        echo 'set prefix=($root)/boot/grub'
        echo "configfile (\$root)/$cfg"
    } > "$out"
}

# 🖼️ boot.wim から 部品を 1 つ 取り出すよ   使い方: u2i_wimget boot.wim 中の道 出口フォルダー → 取り出した ファイルの 道
u2i_wimget() {
    local wim="$1" in="$2" dest="$3" idx
    command -v wimextract >/dev/null 2>&1 || return 1
    idx="$(sudo -n wiminfo "$wim" 2>/dev/null | sed -n 's/^Boot Index:[[:space:]]*//p' | head -n 1)"
    [ -n "$idx" ] && [ "$idx" != 0 ] || idx=1
    mkdir -p "$dest"
    sudo -n env WIMLIB_IMAGEX_IGNORE_CASE=1 wimextract "$wim" "$idx" "/$in" --dest-dir="$dest" --no-acls >>"$JOB_LOG" 2>&1 || return 1
    sudo -n test -e "$dest/${in##*/}" || return 1
    sudo -n chown -R "$(id -u):$(id -g)" "$dest" 2>/dev/null
    printf '%s\n' "$dest/${in##*/}"
}

# ------------------------------------------------------------------------------
# 💿 組み立て (run_job の 中で 動くよ)
#   U2I_GRAFT … 入れかえる / 足す もの (ISO の 道=ファイル)
#   U2I_SKIP  … くらべる 時に 飛ばす ISO の 道 (入れかえた もの)
# ------------------------------------------------------------------------------
job_usb2iso() {
    local W="$U2I_W/b" root="$U2I_ROOT" out="$U2I_OUT" mark rc=0 cfg="" f
    local -a boot=() graft=() ex=() skip=()
    exec </dev/null                 # mtools などが 何か 聞いて 止まらない ように (入力は 何も 来ない)
    mkdir -p "$W"
    if [ "$U2I_KIND" = iso ]; then
        write_safe_log "🔌 ISO を そのまま 書いた USB だよ → 元の ISO と 同じ ${U2I_ISOSIZE} バイトを 写すよ"
        phase 0 55
        PH_TOTAL="$U2I_ISOSIZE" run_live "🔌 USB から 写している" sudo -n dd if="$U2I_DEV" of="$out.part" bs=4M \
            iflag=direct,count_bytes count="$U2I_ISOSIZE" status=progress || return 1
        sudo -n chown "$(id -u):$(id -g)" "$out.part" 2>/dev/null
        phase 55 99
        write_safe_log "🔍 USB を 読み直して くらべているよ (ベリファイ)..."
        drop_caches
        verify_cmp "$U2I_ISOSIZE" "$out.part" "$U2I_DEV" "🔍 読み直して くらべている" || { write_safe_log "❌ ベリファイ失敗"; return 2; }
        mv -f -- "$out.part" "$out" || return 1
        u2i_sums "$out"
        write_safe_log "✨🎉 できたよ: $out"
        return 0
    fi

    mark=".cute_u2i_$(date +%Y%m%d%H%M%S)"
    echo "Cute_Disk_manager USB to ISO $(date '+%F %T')" > "$W/mark"
    graft+=("/$mark=$W/mark")
    skip+=("$mark")
    ex+=(-m "System Volume Information" -m '$RECYCLE.BIN' -m lost+found)

    case "$U2I_KIND" in
    windows)
        # 🪟 Windows の ディスクと 同じ 形: BIOS = boot/etfsboot.com (8 セクタ)・UEFI = efi/microsoft/boot/efisys.bin
        local wim etfs efis bx
        wim="$root/$(u2i_ci "$root" sources/boot.wim)"
        etfs="$(u2i_ci "$root" boot/etfsboot.com)"
        if [ -z "$etfs" ]; then
            f="$(u2i_wimget "$wim" Windows/Boot/DVD/PCAT/etfsboot.com "$W/w1")" \
                && { graft+=("/boot/etfsboot.com=$f"); etfs=boot/etfsboot.com; skip+=(boot/etfsboot.com); jlog "🪟 etfsboot.com を boot.wim から 出した"; }
        fi
        efis="$(u2i_ci "$root" efi/microsoft/boot/efisys.bin)"
        if [ -z "$efis" ]; then
            f="$(u2i_wimget "$wim" Windows/Boot/DVD/EFI/en-US/efisys.bin "$W/w2")" \
                && { graft+=("/efi/microsoft/boot/efisys.bin=$f"); efis=efi/microsoft/boot/efisys.bin; skip+=(efi/microsoft/boot/efisys.bin); jlog "🪟 efisys.bin を boot.wim から 出した"; }
        fi
        if [ -z "$efis" ] && bx="$(u2i_ci "$root" efi/boot/bootx64.efi)"; then
            # 🌉 efisys.bin が どこにも 無い 時: USB の 起動係 (bootx64.efi) を 入れた 小さい FAT の 入口
            #   (El Torito の 入口から 呼ばれると「ディスクから 起動した」と 分かって ディスクの 中を 読む・5.11.305 で 確かめた 形)
            u2i_fat "$W/cute_efi.img" 8192 \
                && MTOOLS_SKIP_CHECK=1 mmd -i "$W/cute_efi.img" ::/EFI ::/EFI/BOOT \
                && sudo -n cat "$root/$bx" > "$W/bootx64.efi" \
                && MTOOLS_SKIP_CHECK=1 mcopy -i "$W/cute_efi.img" "$W/bootx64.efi" ::/EFI/BOOT/BOOTX64.EFI \
                && { graft+=("/boot/cute_efi.img=$W/cute_efi.img"); efis=boot/cute_efi.img; skip+=(boot/cute_efi.img); jlog "🪟 efisys.bin が 無いので USB の bootx64.efi で 入口を 作った"; }
        fi
        [ -n "$etfs" ] && boot+=(-b "$etfs" -no-emul-boot -boot-load-size 8 -c boot.catalog -hide boot.catalog -hide-joliet boot.catalog)
        [ -n "$etfs" ] || U2I_NOTE="BIOS の 起動の 部品 (etfsboot.com) が 見つからなかった → UEFI だけ"
        if [ -n "$efis" ]; then
            [ -n "$etfs" ] && boot+=(-eltorito-alt-boot) || boot+=(-c boot.catalog -hide boot.catalog -hide-joliet boot.catalog)
            boot+=(-e "$efis" -no-emul-boot)
        else
            U2I_NOTE="${U2I_NOTE:+$U2I_NOTE・}UEFI の 起動の 部品 (efisys.bin) が 見つからなかった → BIOS だけ"
        fi
        [ -n "$etfs$efis" ] || { write_safe_log "❌ Windows の 起動の 部品が 見つからなかったよ"; return 3; }
        ;;
    rescue|grub)
        local iso_bios=0
        # 📄 メニュー (grub.cfg) の 場所
        for f in boot/grub/grub.cfg EFI/BOOT/grub.cfg EFI/ubuntu/grub.cfg grub/grub.cfg; do
            cfg="$(u2i_ci "$root" "$f")" && break
        done
        # 🖼️ [5.11.307 と 同じ] UEFI の 署名つき GRUB には tga が 無い → 部品が ある 時だけ 読む (写しだけ 直す)
        if [ -n "$cfg" ] && sudo -n grep -q '^insmod tga$' "$root/$cfg" 2>/dev/null; then
            sudo -n cat "$root/$cfg" | sed 's|^insmod tga$|if [ -e "$prefix/${grub_cpu}-${grub_platform}/tga.mod" ]; then insmod tga; fi|' > "$W/main.cfg"
            graft+=("/$cfg=$W/main.cfg"); ex+=(-x "$root/$cfg"); skip+=("$cfg")
        fi
        # 🕰️ BIOS: GRUB の El Torito (この PC の GRUB の 部品で 作る・/boot/grub の メニューを 読む)
        if [ -n "$cfg" ] && [ -d /usr/lib/grub/i386-pc ] && command -v grub-mkimage >/dev/null 2>&1; then
            mkdir -p "$W/i386pc"
            cp -r /usr/lib/grub/i386-pc/. "$W/i386pc/" 2>>"$JOB_LOG"
            if grub-mkimage -O i386-pc-eltorito -p /boot/grub -o "$W/i386pc/eltorito.img" \
                biosdisk iso9660 udf part_msdos part_gpt fat search search_fs_file search_fs_uuid search_label configfile normal >>"$JOB_LOG" 2>&1; then
                f="$(u2i_ci "$root" boot/grub/i386-pc)" && ex+=(-x "$root/$f")
                graft+=("/boot/grub/i386-pc/=$W/i386pc/"); skip+=(boot/grub/i386-pc)
                # メニューが /boot/grub に 無い 時は、そこに 「本当の メニューへ」の 紙を 置く
                if [ "${cfg,,}" != boot/grub/grub.cfg ]; then
                    printf 'configfile /%s\n' "$cfg" > "$W/bios.cfg"
                    graft+=("/boot/grub/grub.cfg=$W/bios.cfg"); skip+=(boot/grub/grub.cfg)
                fi
                boot+=(-b boot/grub/i386-pc/eltorito.img -no-emul-boot -boot-load-size 4 -boot-info-table)
                iso_bios=1
            fi
        fi
        # 🐧 isolinux だけの USB (古い 形)
        if [ "$iso_bios" = 0 ] && f="$(u2i_ci "$root" isolinux/isolinux.bin)"; then
            sudo -n cat "$root/$f" > "$W/isolinux.bin"         # 起動の 表 (boot-info-table) は 写しに 書く (USB は さわらない)
            graft+=("/$f=$W/isolinux.bin"); ex+=(-x "$root/$f"); skip+=("$f")
            boot+=(-b "$f" -no-emul-boot -boot-load-size 4 -boot-info-table)
            iso_bios=1
        fi
        [ "$iso_bios" = 1 ] && boot+=(-c boot.catalog -hide boot.catalog -hide-joliet boot.catalog) || U2I_NOTE="BIOS の 起動は 作れなかった"
        # ⚡ UEFI: USB の EFI の 部屋を 写した 小さい FAT ＋ この ISO を さがす grub.cfg
        local efidir shim="" gcd="" mm="" useh=0
        efidir="$(u2i_ci "$root" EFI)"
        for f in /usr/lib/shim/shimx64.efi.signed.latest /usr/lib/shim/shimx64.efi.signed; do [ -s "$f" ] && { shim="$f"; break; }; done
        [ -s /usr/lib/grub/x86_64-efi-signed/gcdx64.efi.signed ] && gcd=/usr/lib/grub/x86_64-efi-signed/gcdx64.efi.signed
        [ -s /usr/lib/shim/mmx64.efi ] && mm=/usr/lib/shim/mmx64.efi
        # CUTE_RESCUE は handmade と 同じ (この PC の shim ＋ CD 用 GRUB)・ほかは USB の もの (無ければ この PC の もの)
        if [ -n "$shim" ] && [ -n "$gcd" ] && { [ "$U2I_KIND" = rescue ] || [ -z "$efidir" ]; }; then useh=1; fi
        if [ -n "$cfg" ] && { [ -n "$efidir" ] || [ "$useh" = 1 ]; }; then
            local kb=16384
            [ -n "$efidir" ] && [ "$useh" = 0 ] && kb=$(( $(sudo -n du -sk "$root/$efidir" 2>/dev/null | cut -f1) + 4096 ))
            [ "$kb" -lt 16384 ] && kb=16384
            u2i_efi_cfg "$mark" "$cfg" "$W/efi.cfg"
            mkdir -p "$W/efisrc"
            if u2i_fat "$W/cute_efi.img" "$kb"; then
                if [ "$useh" = 1 ]; then
                    MTOOLS_SKIP_CHECK=1 mmd -i "$W/cute_efi.img" ::/EFI ::/EFI/BOOT \
                    && MTOOLS_SKIP_CHECK=1 mcopy -i "$W/cute_efi.img" "$shim" ::/EFI/BOOT/BOOTX64.EFI \
                    && MTOOLS_SKIP_CHECK=1 mcopy -i "$W/cute_efi.img" "$gcd" ::/EFI/BOOT/grubx64.efi || rc=1
                    [ -n "$mm" ] && MTOOLS_SKIP_CHECK=1 mcopy -i "$W/cute_efi.img" "$mm" ::/EFI/BOOT/mmx64.efi 2>/dev/null
                else
                    sudo -n cp -r "$root/$efidir" "$W/efisrc/EFI" 2>>"$JOB_LOG" && sudo -n chown -R "$(id -u):$(id -g)" "$W/efisrc" \
                    && MTOOLS_SKIP_CHECK=1 mcopy -s -D o -i "$W/cute_efi.img" "$W/efisrc/EFI" ::/ >>"$JOB_LOG" 2>&1 || rc=1
                    MTOOLS_SKIP_CHECK=1 mmd -D s -i "$W/cute_efi.img" ::/EFI/BOOT 2>/dev/null
                fi
                MTOOLS_SKIP_CHECK=1 mmd -D s -i "$W/cute_efi.img" ::/EFI/ubuntu ::/boot ::/boot/grub 2>/dev/null
                for f in ::/EFI/BOOT/grub.cfg ::/EFI/ubuntu/grub.cfg ::/boot/grub/grub.cfg; do
                    MTOOLS_SKIP_CHECK=1 mcopy -o -i "$W/cute_efi.img" "$W/efi.cfg" "$f" || rc=1
                done
            else
                rc=1
            fi
            # 🧭 USB の GRUB に 書きこまれた「最初に 見る 場所」(例 /EFI/ubuntu) は ディスクでは ISO の 中を 見る
            #   → その 場所に メニューが 無い 時は、ISO の 中にも 案内の 紙 (efi.cfg) を 置く (QEMU で grub> に なった ため)
            if [ "$rc" = 0 ] && [ "$useh" = 0 ] && [ -d "$W/efisrc/EFI" ]; then
                local gp gx
                while IFS= read -r gx; do
                    for gp in $(strings -n 6 "$gx" 2>/dev/null | grep -E '^/(EFI|efi)/[A-Za-z0-9_.-]+$' | sort -u); do
                        u2i_ci "$root" "${gp#/}/grub.cfg" >/dev/null && continue
                        case " ${graft[*]} " in *" $gp/grub.cfg="*) continue ;; esac
                        graft+=("$gp/grub.cfg=$W/efi.cfg"); skip+=("${gp#/}/grub.cfg")
                        jlog "🧭 GRUB の 最初に 見る 場所 ${gp} に 案内の 紙を 置いた"
                    done
                done < <(find "$W/efisrc/EFI" -type f -iname '*.efi' 2>/dev/null)
            fi
            if [ "$rc" = 0 ]; then
                graft+=("/boot/cute_efi.img=$W/cute_efi.img"); skip+=(boot/cute_efi.img)
                [ "$iso_bios" = 1 ] && boot+=(-eltorito-alt-boot) || boot+=(-c boot.catalog -hide boot.catalog -hide-joliet boot.catalog)
                boot+=(-e boot/cute_efi.img -no-emul-boot)
            else
                write_safe_log "⚠️ UEFI の 入口を 作れなかった"
                U2I_NOTE="${U2I_NOTE:+$U2I_NOTE・}UEFI の 起動は 作れなかった"; rc=0
            fi
        else
            U2I_NOTE="${U2I_NOTE:+$U2I_NOTE・}UEFI の 起動は 作れなかった (EFI の 部屋が 無い)"
        fi
        # 🧲 CUTE_RESCUE だけの 直し (handmade 5.11.299〜305 と 同じ・USB は さわらず 写しだけ)
        if [ "$U2I_KIND" = rescue ] && sudo -n test -f "$root/cute-room.cfg"; then
            local cfix=0
            sudo -n cat "$root/cute-room.cfg" > "$W/cute-room.cfg"
            if grep -q '^set cutewinfat=""' "$W/cute-room.cfg" && ! grep -q '^insmod regexp' "$W/cute-room.cfg"; then
                sed -i 's/^set cutewinfat=""$/insmod regexp\nset cutewinfat=""/' "$W/cute-room.cfg" && cfix=1
            fi
            if grep -q 'chainloader /efi/boot/cute_winx64.efi' "$W/cute-room.cfg" && ! grep -q 'chainloader /bootmgr.efi' "$W/cute-room.cfg"; then
                sed -i 's|^\([[:space:]]*\)chainloader /efi/boot/cute_winx64.efi$|&\n\1if [ -f /bootmgr.efi ]; then boot; echo "Cute: try /bootmgr.efi"; chainloader /bootmgr.efi; fi|' "$W/cute-room.cfg" && cfix=1
            fi
            if sudo -n test -f "$root/bootmgr" -o -f "$root/BOOTMGR"; then
                # 🖼️ 足りない Windows の 起動の 部品を boot.wim から
                local it us uds ud usp un=0 umiss wimr
                wimr="$(u2i_ci "$root" sources/boot.wim)"
                for it in $U2I_WIN_PARTS; do
                    [ -n "$wimr" ] || break
                    us="${it%%:*}"; uds="${it#*:}"; un=$(( un + 1 )); umiss=""
                    for ud in ${uds//,/ }; do sudo -n test -e "$root/$ud" || umiss="$umiss $ud"; done
                    [ -n "$umiss" ] || continue
                    usp="$(u2i_wimget "$root/$wimr" "$us" "$W/up$un")" || continue
                    for ud in $umiss; do
                        if [ -d "$usp" ]; then graft+=("/$ud/=$usp/"); else graft+=("/$ud=$usp"); fi
                        skip+=("$ud")
                    done
                done
                # 🌉 橋渡し係 (UEFI の Windows 修復を El Torito の 入口から)
                if [ -f "$W/cute_efi.img" ] && sudo -n test -f "$root/efi/boot/cute_winx64.efi" \
                   && grep -q 'chainloader /efi/boot/cute_winx64.efi' "$W/cute-room.cfg" && u2i_cdboot_build "$W/cute_cdboot.efi"; then
                    echo "CUTE_RESCUE El Torito room with Windows boot manager $(date '+%F %T')" > "$W/cdmark"
                    sudo -n cat "$root/efi/boot/cute_winx64.efi" > "$W/cute_winx64.efi"
                    if MTOOLS_SKIP_CHECK=1 mcopy -o -i "$W/cute_efi.img" "$W/cdmark" ::/cute_win.mark \
                       && MTOOLS_SKIP_CHECK=1 mcopy -o -i "$W/cute_efi.img" "$W/cute_winx64.efi" ::/EFI/BOOT/cute_winx64.efi; then
                        sed -i 's|^\([[:space:]]*\)chainloader /efi/boot/cute_winx64.efi$|\1if [ -f /efi/boot/cute_cdboot.efi ]; then chainloader /efi/boot/cute_cdboot.efi; boot; echo "Cute: try the old way"; fi\n&|' "$W/cute-room.cfg"
                        cfix=1
                        graft+=("/efi/boot/cute_cdboot.efi=$W/cute_cdboot.efi"); skip+=(efi/boot/cute_cdboot.efi)
                        jlog "🌉 橋渡し係を 入れた"
                    fi
                fi
            fi
            [ "$cfix" = 1 ] && { graft+=("/cute-room.cfg=$W/cute-room.cfg"); ex+=(-x "$root/cute-room.cfg"); skip+=(cute-room.cfg); }
        fi
        [ "${#boot[@]}" -gt 0 ] || { write_safe_log "❌ 起動の 入口を 作れなかったよ"; return 3; }
        ;;
    data)
        U2I_NOTE="起動の しくみが 分からないので、中身 だけの ISO (起動は しない)"
        ;;
    esac

    [ -n "$U2I_NOTE" ] && jlog "📝 メモ: $U2I_NOTE"

    # 💿 組み立て (UDF ＋ ISO9660 レベル 3 ＋ El Torito)・genisoimage の「何 % done」を ゲージに
    local est
    est="$(sudo -n du -sb "$root" 2>/dev/null | cut -f1)"
    write_safe_log "💿 ISO を 組み立てるよ (${U2I_KINDNAME}・中身 約 $(( ${est:-0} / 1048576 )) MB)"
    jlog "💿 genisoimage ${boot[*]} ${ex[*]} ${graft[*]}"
    # 🐛 [Ver.1.3] genisoimage が schily の mkisofs の PC では -allow-limited-size と -e を 知らずに 止まる
    #   (handmade で 見つかった・ご本人 2026-12-19「Bad Option '-allow-limited-size'」)
    #   → 知って いる 時 だけ 付ける・UEFI の 入口は -eltorito-platform efi -b で 同じ 意味に する
    local -a ulim=() b2=() ; local gh i
    gh="$(genisoimage -help 2>&1)"
    if grep -q -- '-allow-limited-size' <<<"$gh"; then
        ulim=(-allow-limited-size)
    elif grep -q -- '-eltorito-platform' <<<"$gh"; then
        for (( i=0; i<${#boot[@]}; i++ )); do
            if [ "${boot[i]}" = -e ]; then b2+=(-eltorito-platform efi -b "${boot[i+1]}"); i=$((i+1)); else b2+=("${boot[i]}"); fi
        done
        boot=("${b2[@]}")
    fi
    jlog "💿 道具: $(genisoimage -version 2>&1 | head -n 1)"
    phase 0 60
    run_live "💿 ISO を 組み立てている" sudo -n genisoimage -input-charset utf-8 -iso-level 3 -udf "${ulim[@]}" \
        -r -J -joliet-long -V "$U2I_LABEL" "${boot[@]}" "${ex[@]}" -o "$out.part" \
        -graft-points "/=$root" "${graft[@]}" || { sudo -n rm -f -- "$out.part"; return 1; }
    sudo -n chown "$(id -u):$(id -g)" "$out.part" 2>/dev/null

    # 🔍 ベリファイ: できた ISO を 読む だけで つないで、USB の ファイルと 1 つずつ くらべる
    phase 60 99
    write_safe_log "🔍 ISO の 中身を USB と くらべているよ (ベリファイ)..."
    local vm="$U2I_W/v" tot done=0 rel bad=0 cnt=0 sz p lp=-1 s
    mkdir -p "$vm"
    if ! sudo -n mount -o loop,ro -t iso9660 "$out.part" "$vm" >>"$JOB_LOG" 2>&1; then
        # つなげない 時は xorriso で くらべる (中身の ちがい と 無い ファイル だけを 見る)
        jlog "🔍 ISO を つなげなかったので xorriso で くらべるよ"
        echo "# 🔍 xorriso で くらべている"
        local xl q="'"
        xl="$(sudo -n xorriso -indev "$out.part" -compare_r "$root" / 2>&1 | grep -E ": CONTENT +:|cannot find this file in ISO")"     # ISO に だけ ある もの (足した 案内) は 数えない
        while IFS= read -r xl; do
            [ -n "$xl" ] || continue
            rel="${xl#*"$q"}"; rel="${rel%%"$q"*}"
            case "$rel" in "$root"/*) rel="${rel#"$root"/}" ;; /*) rel="${rel#/}" ;; esac
            for s in "${skip[@]}"; do case "${rel,,}" in "${s,,}"|"${s,,}"/*) continue 2 ;; esac; case "${s,,}" in "${rel,,}"/*) continue 2 ;; esac; done
            case "$rel" in "System Volume Information"|"System Volume Information"/*|'$RECYCLE.BIN'|'$RECYCLE.BIN'/*|lost+found|lost+found/*) continue ;; esac
            bad=$(( bad + 1 )); jlog "  ❌ ちがう / 無い: $rel"
        done <<< "$xl"
        cnt="$(sudo -n find "$root" -type f 2>/dev/null | wc -l)"
    else
    tot="${est:-1}"; [ "$tot" -gt 0 ] || tot=1
    while IFS= read -r -d '' rel; do
        for s in "${skip[@]}"; do case "${rel,,}" in "${s,,}"|"${s,,}"/*) continue 2 ;; esac; done
        case "$rel" in "System Volume Information"/*|'$RECYCLE.BIN'/*|lost+found/*) continue ;; esac
        sz="$(sudo -n stat -c %s "$root/$rel" 2>/dev/null || echo 0)"
        if ! sudo -n cmp -s "$root/$rel" "$vm/$rel"; then
            bad=$(( bad + 1 )); jlog "  ❌ ちがう / 無い: $rel"
            [ "$bad" -ge 20 ] && break
        fi
        cnt=$(( cnt + 1 )); done=$(( done + sz )); p=$(( done * 100 / tot ))
        [ "$p" -gt 100 ] && p=100
        if [ "$p" != "$lp" ]; then
            lp="$p"
            awk -v lo="${PH_LO:-0}" -v hi="${PH_HI:-100}" -v p="$p" 'BEGIN { printf "%.1f\n", lo + p * (hi - lo) / 100 }'
            echo "# 🔍 くらべている ${p}% (${cnt} 個)"
        fi
    done < <(sudo -n find "$root" -type f -printf '%P\0' 2>/dev/null)
    sudo -n umount "$vm" >/dev/null 2>&1 || sudo -n umount -l "$vm" >/dev/null 2>&1
    fi
    if [ "$bad" -gt 0 ]; then
        write_safe_log "❌ ベリファイ失敗: ${bad} 個の ファイルが ちがうよ"
        return 2
    fi
    jlog "🔍 くらべた ファイル: ${cnt} 個 (入れかえた 起動の 部品 ${#skip[@]} 個は 飛ばした)"
    mv -f -- "$out.part" "$out" || return 1
    u2i_sums "$out"
    write_safe_log "✨🎉 ISO が できて、ベリファイも 成功したよ: $out"
    return 0
}

# 🔢 md5 / sha256 を 横に 置くよ
u2i_sums() {
    ( cd "$(dirname -- "$1")" && md5sum -- "$(basename -- "$1")" > "$(basename -- "$1").md5" \
        && sha256sum -- "$(basename -- "$1")" > "$(basename -- "$1").sha256" ) 2>>"$JOB_LOG"
}

do_usb2iso() {
    U2I_DEV="$(u2i_pick_source)" || return 0
    [ -n "$U2I_DEV" ] && [ -b "$U2I_DEV" ] || return 0
    say "${SKY}🔍 ${U2I_DEV} の 中を 見ているよ (読む だけ)...${NC}"
    U2I_NOTE=""
    if ! u2i_detect "$U2I_DEV"; then
        u2i_cleanup
        show_job_error "USB の 中を 読めなかったよ (部屋が 見つからない か、つなげない)。"
        return 0
    fi
    case "$U2I_KIND" in
        iso)     U2I_KINDNAME="ISO を そのまま 書いた USB (元の ISO を そのまま 取り出す)" ;;
        rescue)  U2I_KINDNAME="CUTE_RESCUE の USB (ディスク用 ISO・Windows の 修復も)" ;;
        windows) U2I_KINDNAME="Windows の USB (Windows の ディスクと 同じ 形)" ;;
        grub)    U2I_KINDNAME="Linux (GRUB) の USB" ;;
        *)       U2I_KINDNAME="起動の しくみが 分からない USB (中身 だけの ISO・起動は しない)" ;;
    esac

    # 📏 大きさと 保存先の あき
    local need name def_dir out_dir avail
    if [ "$U2I_KIND" = iso ]; then need="$U2I_ISOSIZE"; else need="$(sudo -n du -sb "$U2I_ROOT" 2>/dev/null | cut -f1)"; fi
    need=$(( ${need:-0} + ${need:-0} / 20 + 67108864 ))
    name="$U2I_LABEL"
    [ "$U2I_KIND" = rescue ] && name="CUTE_RESCUE_from_USB"

    # ❓ 聞く ことは 最初に まとめて (保存先・QEMU で 見るか)
    local pick
    pick=$(zenity --list --checklist --title="🔌 USB を ISO に" --no-markup --width="$(W 560)" --height="$(W 340)" \
        --text="🔌 ${U2I_DEV}
🔍 見分けた 形: ${U2I_KINDNAME}
🏷️ ISO の 名前: ${U2I_LABEL}
📏 いる あき: 約 $(( need / 1048576 )) MB

USB は 読む だけ だよ。始めていい？ (つぎに 保存先を えらぶよ)" \
        --column="えらぶ" --column="ID" --column="できた あと" --hide-column=2 \
        FALSE qemu "🖥️ できたら QEMU で 起動を 見る" 2>/dev/null) || { u2i_cleanup; return 0; }
    U2I_QEMU=""; case "$pick" in *qemu*) U2I_QEMU=1 ;; esac

    def_dir="$WORK_HERE"; [ -w "$def_dir" ] || def_dir="$HOME"
    pick_wait
    U2I_OUT=$(zenity --file-selection --save --confirm-overwrite --title="🎯 ISO の 保存場所と 名前を 決めてね" \
        --filename="$def_dir/${name}.iso" --width="$(W 800)" --height="$(W 560)" 2>/dev/null)
    [ -n "$U2I_OUT" ] || { u2i_cleanup; return 0; }
    case "$U2I_OUT" in *.iso|*.ISO) ;; *) U2I_OUT="$U2I_OUT.iso" ;; esac
    out_dir="$(dirname -- "$U2I_OUT")"
    case "$(readlink -f -- "$out_dir")/" in
        "$(readlink -f -- "${U2I_ROOT:-/nonexistent}")"/*)
            u2i_cleanup
            zenity --error --no-markup --text="保存先が USB の 中に なっているよ。USB は 読む だけ なので、別の 場所に してね。" --width="$(W 400)" 2>/dev/null
            return 0 ;;
    esac
    avail="$(df --output=avail -B1 -- "$out_dir" 2>/dev/null | tail -n 1 | tr -dc 0-9)"
    if [ -n "$avail" ] && [ "$avail" -lt "$need" ]; then
        u2i_cleanup
        zenity --error --no-markup --width="$(W 420)" 2>/dev/null \
            --text="保存先の あきが 足りないよ。
いる: 約 $(( need / 1048576 )) MB / あき: $(( avail / 1048576 )) MB"
        return 0
    fi

    jlog "🔌 USB を ISO に: ${U2I_DEV} (${U2I_KIND}) → ${U2I_OUT}"
    run_job "$THEME_EMOJI USB を ISO に..." "USB から ISO を 作って、ベリファイしているよ (USB は 読む だけ)..." job_usb2iso
    # job は 別の 入れもの (サブシェル) で 動くので、メモ (U2I_NOTE) は ログから 拾うよ
    local note
    note="$(sed -n 's/^.*📝 メモ: //p' "$JOB_LOG" 2>/dev/null | tail -n 1)"
    u2i_cleanup
    if [ "$JOB_RC" -eq 0 ]; then
        show_ok "ISO が できて、ベリファイも 終わったよ！
${U2I_OUT}
🔢 md5・sha256 も 横に 置いたよ${note:+
📝 $note}
💿 ディスク (CD・DVD・BD) と VM 用 だよ"
        [ "$U2I_QEMU" = 1 ] && qemu_ready && qemu_cd_loop "$U2I_OUT" "ISO ファイル"
    elif [ "$JOB_RC" -eq 255 ]; then
        rm -f -- "$U2I_OUT.part" 2>/dev/null || sudo -n rm -f -- "$U2I_OUT.part"
        show_cancelled "止めたよ。作りかけの ISO は 消したよ。USB は そのまま だよ。"
    elif [ "$JOB_RC" -eq 2 ]; then
        rm -f -- "$U2I_OUT.part" 2>/dev/null
        show_job_error "ISO は できたけど、ベリファイに 失敗したよ。\nUSB の 読み取りが 不安定 かも。もう 一度 ためしてね。"
    else
        rm -f -- "$U2I_OUT.part" 2>/dev/null || sudo -n rm -f -- "$U2I_OUT.part" 2>/dev/null
        show_job_error "ISO を 作れなかったよ。"
    fi
}

# ⏻ [1.0] 作業の 結果を GTK の 画面に 知らせる (成功 = 0 の 時だけ シャットダウン して よい)
DM_RESULT="$DM_HOME/last_result"
dm_done() {
    mkdir -p -- "$DM_HOME" 2>/dev/null
    if [ "${JOB_RC:-x}" = 0 ] && [ -z "$ERR_SAVED" ]; then echo 0 > "$DM_RESULT"; else echo "${JOB_RC:-cancel}" > "$DM_RESULT"; fi 2>/dev/null
    exit 0
}

case "$MODE_ARG" in
    iso)
        # 📁 フォルダーを右クリックした時
        CHOICE=1
        do_make_iso "$PATH_ARG"
        dm_done ;;
    burn)
        # 📀 ISO を右クリックした時
        CHOICE=4
        do_burn_disc "$PATH_ARG"
        dm_done ;;
    # [Ver.5] img を 右クリック・GTK の 画面の ボタン
    usb)      CHOICE=3; do_write_usb "$PATH_ARG"; dm_done ;;
    rescue)   CHOICE=2; do_rescue; dm_done ;;
    qemu)     CHOICE=6; do_qemu_disc; exit 0 ;;
    erase)    CHOICE=7; do_erase_disc; dm_done ;;
    add)      CHOICE=8; do_add_files; dm_done ;;
    udf)      CHOICE=9; do_udf_disc; dm_done ;;
    settings) CHOICE=5; do_settings; exit 0 ;;
esac

# 🔁 メニュー (終わったらメニューに戻るよ。やめる時は「キャンセル」)
[ -n "$CUTE_GTK_WHY" ] && { say "${LEMON}  🎀 GTK の 画面を 出せなかったので、ダイアログの メニューに するよ (${CUTE_GTK_WHY})${NC}"; jlog "GTK の 画面 なし: ${CUTE_GTK_WHY}"; }
while :; do
    CHOICE=$(zenity --list --title="$THEME_EMOJI Cute_Disk_manager Ver.${APP_VER} $THEME_EMOJI" \
        --text="テーマ: [ $THEME_NAME ]   📂 作業した場所: $WORK_HERE\n🎀 ODAME × Claude 共同制作 🎀" \
        --column="ID" --column="メニュー" \
        1 "📁 フォルダーから ISO を作る (4GB超えもOK・レベル3)" \
        2 "🧲 ディスクを ISO に (ディスクの 名前で 保存・傷に強い)" \
        3 "🚀 ISO を USB メモリに書き込む (かんたん版・ベリファイ付き)" \
        4 "💿 ISO を DVD / BD ディスクに焼く (ベリファイ付き)" \
        6 "🖥️ ドライブの ディスクを QEMU で 起動して 見る (読む だけ・UEFI / BIOS)" \
        7 "🧽 ディスクを 消す (フォーマット・BD-RE / DVD-RW / CD-RW)" \
        8 "📂 ディスクに ファイルを 足す (追記・R でも 閉じて いなければ OK)" \
        9 "💾 USB みたいに 使える ディスク (UDF・コピー＆ペースト)" \
        5 "⚙️ 設定 (テーマ・大きさ・ターミナル on/off・ログの場所を開く)" \
        --extra-button="⚙️ 設定" \
        --width="$(W 640)" --height="$(W 600)" --hide-column=1 2>/dev/null)
    _rc=$?
    # [Ver.4] 一覧の 下に かくれて 見えない ことが あったので、いつも 見える「⚙️ 設定」ボタンも 付けたよ
    if [ "$CHOICE" = "⚙️ 設定" ]; then CHOICE=5
    elif [ "$_rc" -ne 0 ]; then break
    fi

    case "$CHOICE" in
        1) do_make_iso "" ;;
        2) do_rescue ;;
        3) do_write_usb "" ;;
        4) do_burn_disc "" ;;
        5) do_settings
           exec_again=1 ;;
        6) do_qemu_disc ;;
        7) do_erase_disc ;;
        8) do_add_files ;;
        9) do_udf_disc ;;
        *) break ;;
    esac
    : > "$JOB_LOG"                       # 次の作業のために、一時ログを空にするよ
    ERR_SAVED_LAST="$ERR_SAVED"; ERR_SAVED=""
    if [ "${exec_again:-0}" = 1 ]; then
        # 設定を変えた時は、新しいテーマと大きさで読み直すよ
        exec_again=0
        load_config
        case "$DIALOG_SIZE" in 小) SC=85 ;; 大) SC=130 ;; *) SC=100 ;; esac
        case "$THEME_NAME" in
            "🎀 ゆめかわベリー")     THEME_EMOJI="🍓🎀" ;;
            "🌌 まどろみラベンダー") THEME_EMOJI="🌌🔮" ;;
            "❄️ しろくまアイス")     THEME_EMOJI="❄️🐻‍❄️" ;;
            "🍫 チョコミント")       THEME_EMOJI="🍫🌿" ;;
        esac
    fi
done
ERR_SAVED="${ERR_SAVED:-${ERR_SAVED_LAST:-}}"
exit 0
"""
# 🎀 [1.7] 中に 入れた ダイアログ係 (共通の cute_gtk_dialog.py)・merge で 入るよ
DIALOG = r"""#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# 🎀 Cute シリーズ 共通の GTK の ダイアログ係  Ver.1.0
#    odameとAI-Claude君の共同制作
#    ・cute-USB-write V81 の ダイアログ係が もと。前の zenity と 同じ 書き方で 呼べるよ
#    ・道具箱 (/usr/local/bin/cute-odame_toolbox/cute_gtk_dialog.py) ・ 管理室 ・ cute-USB-write で 同じ もの を 使うよ
#    ・Ver.1.0 (2026-12-21): --forms (--add-entry --add-password --add-combo --combo-values)・
#                            --file-selection の --save --confirm-overwrite --multiple を 足した
#    ・色は 管理室の テーマの CSS (環境変数 CUTE_GTK_CSS) を 読むよ (この PC の ~/.themes は 使わない)
#    ・終わりの 番号: 0 = OK / 1 = キャンセル・閉じた・追加の ボタン (ボタンの 名前を 出す) / 5 = 時間切れ
#    ・できる こと: --question --info --warning --error --entry --password --list (--checklist --radiolist)
#                   --file-selection (--directory --save --multiple) --progress --text-info --scale --forms
#                   ＋ --extra-button (いくつでも)
import os
import sys
import threading

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk, Pango  # noqa: E402

KINDS = ("question", "info", "warning", "error", "entry", "password", "list", "file-selection",
         "progress", "text-info", "scale", "forms")
FLAGS = ("checklist", "radiolist", "directory", "hide-text", "no-cancel", "auto-close", "auto-scroll",
         "pulsate", "no-markup", "multiple", "save", "confirm-overwrite")
VALUES = ("title", "text", "width", "height", "window-icon", "ok-label", "cancel-label", "column",
          "hide-column", "print-column", "separator", "filename", "file-filter", "percentage", "font",
          "timeout", "entry-text", "extra-button", "min-value", "max-value", "value", "step",
          "add-entry", "add-password", "add-combo", "combo-values")


def parse(argv):
    o = {"kind": None, "column": [], "file-filter": [], "extra-button": [], "rows": [], "fields": []}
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
                if name in ("column", "file-filter", "extra-button"):
                    o[name].append(val)
                elif name in ("add-entry", "add-password", "add-combo"):
                    o["fields"].append([name, val, ""])       # 📝 forms の 欄 (出て きた 順)
                elif name == "combo-values":
                    if o["fields"] and o["fields"][-1][0] == "add-combo":
                        o["fields"][-1][2] = val
                else:
                    o[name] = val
            # 知らない オプションは 気にしない
        else:
            o["rows"].append(a)
        i += 1
    return o


def load_css():
    # 🎨 管理室の テーマ (CUTE_GTK_CSS) を 読む
    p = os.environ.get("CUTE_GTK_CSS", "")
    if not p or not os.path.isfile(p):
        return
    try:
        prov = Gtk.CssProvider()
        prov.load_from_path(p)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    except Exception:
        pass


EXTRA_BASE = 100


def add_extras(d, o):
    # ➕ 追加の ボタン (押すと 名前を 出して 1 で 終わる・zenity と 同じ)
    for i, name in enumerate(o["extra-button"]):
        d.add_button(name, EXTRA_BASE + i)


def check_extra(r, o):
    i = int(r) - EXTRA_BASE
    if 0 <= i < len(o["extra-button"]):
        finish(1, o["extra-button"][i])


def to_int(v, d):
    try:
        return int(v)
    except (TypeError, ValueError):
        return d


def workarea():
    try:
        disp = Gdk.Display.get_default()
        mon = disp.get_primary_monitor() or disp.get_monitor(0)
        a = mon.get_workarea()
        return a.width, a.height
    except Exception:
        return 1366, 768


def fit(win, o, dw=480, dh=-1):
    sw, sh = workarea()
    w = min(to_int(o.get("width"), dw), int(sw * 0.95))
    h = to_int(o.get("height"), dh)
    if h > 0:
        h = min(h, int(sh * 0.90))
    win.set_default_size(w, h)


def make_label(text, o, sel=True):
    lb = Gtk.Label(xalign=0, wrap=True, selectable=sel)
    lb.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    # 📏 折り返しの 文が 細く 計算されて 窓が 縦長に ならない ように (窓の 横幅に 合わせた 字数)
    lb.set_width_chars(max(20, min(70, to_int(o.get("width"), 480) // 15)))
    lb.set_max_width_chars(90)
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


def bring_front(win):
    # 🪟 [2026-12-28] 2 つ目からの 画面が パネルで 光る だけで 前に 出ない のを 直す (根こそぎ Ver.3.9.1 で 実機 OK)
    #   パネルから 起動した 時の「起動の しるし」は 最初の 画面 だけ → 今の 時刻 (X の 時計) を 付けて 前に 出して もらう
    def now(w):
        try:
            gi.require_version("GdkX11", "3.0")
            from gi.repository import GdkX11
            return GdkX11.x11_get_server_time(w.get_window())
        except Exception:
            return Gtk.get_current_event_time() or 0

    def on_realize(w):
        try:
            w.get_window().set_user_time(now(w))
        except Exception:
            pass

    def on_map(w, *a):
        try:
            w.present_with_time(now(w))
        except Exception:
            pass
        return False
    win.connect("realize", on_realize)
    win.connect("map-event", on_map)


def base_dialog(o, title_default="🌸"):
    d = Gtk.Dialog(title=o.get("title") or title_default)
    d.set_position(Gtk.WindowPosition.CENTER)
    d.set_keep_above(True)
    bring_front(d)
    icon = o.get("window-icon")
    if icon and os.path.isfile(icon):
        try:
            d.set_icon_from_file(icon)
        except GLib.Error:
            pass
    box = d.get_content_area()
    box.set_spacing(8)
    box.set_border_width(12)
    return d, box


def add_timeout(d, o, res):
    t = to_int(o.get("timeout"), 0)
    if t > 0:
        def done():
            res["timeout"] = True
            d.response(Gtk.ResponseType.DELETE_EVENT)
            return False
        GLib.timeout_add_seconds(t, done)


def scroll_label(lb, maxh):
    # 📏 短い 文は そのまま (折り返しの 文を スクロールに 入れると 高さが 足りず 下が 切れる 事が ある)
    #    長い 文 だけ スクロール (高さは 決まった 大きさ)
    txt = lb.get_text() or ""
    lines = txt.count("\n") + 1 + len(txt) // 60
    if lines * 22 <= maxh:
        return lb
    sw = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vscrollbar_policy=Gtk.PolicyType.AUTOMATIC)
    sw.set_min_content_height(maxh)
    sw.add(lb)
    return sw


def finish(code, out=None):
    if out is not None:
        sys.stdout.write(out + "\n")
        sys.stdout.flush()
    sys.exit(code)


# 💬 はい / いいえ ・ お知らせ
def do_message(o):
    kind = o["kind"]
    emo = {"question": "🎀", "info": "🌸", "warning": "🥺", "error": "💔"}[kind]
    d, box = base_dialog(o, emo)
    _sw, sh = workarea()
    row = Gtk.Box(spacing=12)
    e = Gtk.Label(label=emo)
    e.get_style_context().add_class("title")
    attrs = Pango.AttrList()
    attrs.insert(Pango.attr_scale_new(2.0))
    e.set_attributes(attrs)
    e.set_valign(Gtk.Align.START)
    row.pack_start(e, False, False, 0)
    row.pack_start(scroll_label(make_label(o.get("text", ""), o), int(sh * 0.6)), True, True, 0)
    box.pack_start(row, True, True, 0)
    if kind == "question":
        d.add_button(o.get("cancel-label") or "いいえ", Gtk.ResponseType.CANCEL)
        add_extras(d, o)
        d.add_button(o.get("ok-label") or "はい", Gtk.ResponseType.OK)
    else:
        d.add_button(o.get("ok-label") or "OK", Gtk.ResponseType.OK)
    d.set_default_response(Gtk.ResponseType.OK)
    fit(d, o, 480)
    res = {}
    add_timeout(d, o, res)
    d.show_all()
    r = d.run()
    if res.get("timeout"):
        finish(5)
    check_extra(r, o)
    finish(0 if r == Gtk.ResponseType.OK else 1)


# ⌨️ 入力 ・ 🔐 パスワード (パスワードは 標準出力に 出す だけ・ファイルには 書かない)
def do_entry(o):
    d, box = base_dialog(o, "🌷")
    if o.get("text"):
        box.pack_start(make_label(o["text"], o), False, False, 0)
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
    d.add_button(o.get("ok-label") or "OK", Gtk.ResponseType.OK)
    d.set_default_response(Gtk.ResponseType.OK)
    fit(d, o, 460)
    d.show_all()
    en.grab_focus()
    r = d.run()
    txt = en.get_text()
    en.set_text("")
    if r != Gtk.ResponseType.OK:
        finish(1)
    finish(0, txt)


def col_set(spec):
    out = set()
    for x in (spec or "").split(","):
        if x.strip().isdigit():
            out.add(int(x) - 1)
    return out


# 📋 一覧 (1 つ 選ぶ / ✔ で いくつも / ◉ で 1 つ)
def do_list(o):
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
    if o.get("text"):
        _sw, sh = workarea()
        box.pack_start(scroll_label(make_label(o["text"], o), int(sh * 0.25)), False, False, 0)
    view = Gtk.TreeView(model=store)
    view.set_enable_search(True)
    hide = col_set(o.get("hide-column"))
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
            col = Gtk.TreeViewColumn(name, cr, text=j)
            col.set_resizable(True)
            col.set_expand(j == n - 1)
        col.set_visible(j not in hide)
        view.append_column(col)
    sw = Gtk.ScrolledWindow()
    sw.set_min_content_height(160)
    sw.add(view)
    box.pack_start(sw, True, True, 0)
    d.add_button(o.get("cancel-label") or "キャンセル", Gtk.ResponseType.CANCEL)
    add_extras(d, o)
    d.add_button(o.get("ok-label") or "OK", Gtk.ResponseType.OK)
    d.set_default_response(Gtk.ResponseType.OK)
    if not check:
        view.connect("row-activated", lambda *_: d.response(Gtk.ResponseType.OK))
        if len(store):
            view.get_selection().select_path(Gtk.TreePath.new_first())
    else:
        # ✔ の 一覧は 行を ダブルクリック / Enter でも ✔ を 切りかえる
        def act(_v, path, _c):
            it = store.get_iter(path)
            if o.get("radiolist"):
                for row in store:
                    row[0] = False
                store[it][0] = True
            else:
                store[it][0] = not store[it][0]
        view.connect("row-activated", act)
    fit(d, o, 640, 480)
    d.show_all()
    view.grab_focus()
    r = d.run()
    check_extra(r, o)
    if r != Gtk.ResponseType.OK:
        finish(1)
    pc = o.get("print-column") or "1"
    sep = o.get("separator", "|")
    if pc.upper() == "ALL":
        pick = list(range(n))
    else:
        pick = [j for j in sorted(col_set(pc)) if j < n] or [0]

    def fmt(row):
        return sep.join(str(row[j]) for j in pick)
    if check:
        out = [fmt(row) for row in store if row[0]]
    else:
        m, it = view.get_selection().get_selected()
        out = [fmt(m[it])] if it else []
    if not out and not check:
        finish(1)
    finish(0, sep.join(out))


# 📁 ファイル ・ フォルダーを 選ぶ
def do_file(o):
    isdir = bool(o.get("directory"))
    save = bool(o.get("save"))
    if isdir:
        act = Gtk.FileChooserAction.SELECT_FOLDER
    elif save:
        act = Gtk.FileChooserAction.SAVE
    else:
        act = Gtk.FileChooserAction.OPEN
    d = Gtk.FileChooserDialog(title=o.get("title") or "📁 えらんでね", action=act)
    d.add_button(o.get("cancel-label") or "キャンセル", Gtk.ResponseType.CANCEL)
    d.add_button(o.get("ok-label") or ("保存" if save else "えらぶ"), Gtk.ResponseType.OK)
    if save:
        d.set_do_overwrite_confirmation(bool(o.get("confirm-overwrite")))
    multi = bool(o.get("multiple")) and not save
    d.set_select_multiple(multi)
    d.set_default_response(Gtk.ResponseType.OK)
    d.set_keep_above(True)
    bring_front(d)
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
            if save:
                d.set_current_name(os.path.basename(start))
        elif save:
            d.set_current_name(os.path.basename(start))
    for spec in o["file-filter"]:
        name, bar, pats = spec.partition("|")
        if not bar:
            name, pats = spec, spec
        ff = Gtk.FileFilter()
        ff.set_name(name.strip() or pats.strip())
        for p in pats.split():
            ff.add_pattern(p)
        d.add_filter(ff)
    sw, sh = workarea()
    d.set_default_size(min(900, int(sw * 0.9)), min(600, int(sh * 0.85)))
    r = d.run()
    if multi:
        paths = d.get_filenames() or []
        sep = o.get("separator") or "|"
        if r != Gtk.ResponseType.OK or not paths:
            finish(1)
        finish(0, sep.join(paths))
    path = d.get_filename() or ""
    if r != Gtk.ResponseType.OK or not path:
        finish(1)
    finish(0, path)


# 📝 いくつかの 欄を 1 つの 窓で (zenity --forms と 同じ・答えは --separator で つなぐ・ふつうは「|」)
def do_forms(o):
    d, box = base_dialog(o, "📝")
    if o.get("text"):
        box.pack_start(make_label(o["text"], o), False, False, 0)
    grid = Gtk.Grid(column_spacing=10, row_spacing=8)
    getters = []
    for i, (kind, label, vals) in enumerate(o["fields"]):
        grid.attach(Gtk.Label(label=label, xalign=0), 0, i, 1, 1)
        if kind == "add-combo":
            cb = Gtk.ComboBoxText(hexpand=True)
            for v in vals.split("|") if vals else []:
                cb.append_text(v)
            grid.attach(cb, 1, i, 1, 1)
            getters.append(lambda cb=cb: cb.get_active_text() or "")
        else:
            en = Gtk.Entry(hexpand=True, activates_default=True)
            if kind == "add-password":
                en.set_visibility(False)
                en.set_invisible_char("●")
                en.set_input_purpose(Gtk.InputPurpose.PASSWORD)
            grid.attach(en, 1, i, 1, 1)
            getters.append(lambda en=en: en.get_text())
    box.pack_start(grid, False, False, 0)
    d.add_button(o.get("cancel-label") or "キャンセル", Gtk.ResponseType.CANCEL)
    d.add_button(o.get("ok-label") or "OK", Gtk.ResponseType.OK)
    d.set_default_response(Gtk.ResponseType.OK)
    fit(d, o, 460)
    d.show_all()
    r = d.run()
    vals = [g() for g in getters]
    if r != Gtk.ResponseType.OK:
        finish(1)
    finish(0, (o.get("separator") or "|").join(vals))


# ⏳ ゲージ (標準入力:「数字」で 進む・「# 文」で 文が 変わる)
def do_progress(o):
    d, box = base_dialog(o, "⏳")
    lb = make_label(o.get("text", ""), o, sel=False)
    box.pack_start(lb, False, False, 0)
    bar = Gtk.ProgressBar(show_text=True)
    bar.set_fraction(min(max(to_int(o.get("percentage"), 0), 0), 100) / 100)
    bar.set_text(f"{to_int(o.get('percentage'), 0)}%")
    box.pack_start(bar, False, False, 0)
    if not o.get("no-cancel"):
        d.add_button(o.get("cancel-label") or "キャンセル", Gtk.ResponseType.CANCEL)
    okb = d.add_button(o.get("ok-label") or "OK", Gtk.ResponseType.OK)
    okb.set_sensitive(False)
    fit(d, o, 560)
    st = {"pulse": bool(o.get("pulsate"))}

    def handle(line):
        line = line.rstrip("\n")
        if line.startswith("#"):
            txt = line[1:].strip()
            try:
                Pango.parse_markup(txt, -1, "\0")
                lb.set_markup(txt)
            except GLib.Error:
                lb.set_text(txt)
        else:
            try:
                v = float(line.strip())
            except ValueError:
                return False
            v = max(0.0, min(100.0, v))
            st["pulse"] = False
            bar.set_fraction(v / 100)
            bar.set_text(f"{int(v)}%")
            if v >= 100:
                if o.get("auto-close"):
                    d.response(Gtk.ResponseType.OK)
                else:
                    okb.set_sensitive(True)
        return False

    def reader():
        for line in sys.stdin:
            GLib.idle_add(handle, line)
        GLib.idle_add(lambda: (okb.set_sensitive(True), False)[1])
        if o.get("auto-close"):
            GLib.idle_add(lambda: (d.response(Gtk.ResponseType.OK), False)[1])

    def pulse():
        if st["pulse"]:
            bar.pulse()
        return True
    GLib.timeout_add(150, pulse)
    threading.Thread(target=reader, daemon=True).start()
    d.connect("delete-event", lambda *_: o.get("no-cancel") is True)     # ✕ も「止める」と 同じ (止められない 時は 閉じない)
    d.show_all()
    r = d.run()
    finish(0 if r == Gtk.ResponseType.OK else 1)


# 🪟 文の 窓 (ファイル・標準入力から 流れて くる ようす)
def do_text(o):
    d, box = base_dialog(o, "🩵")
    if o.get("text") and not o.get("filename"):
        pass
    tv = Gtk.TextView(editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD_CHAR)
    tv.set_left_margin(6)
    if o.get("font"):
        try:
            tv.override_font(Pango.FontDescription(o["font"]))
        except Exception:
            pass
    buf = tv.get_buffer()
    sw = Gtk.ScrolledWindow()
    sw.add(tv)
    box.pack_start(sw, True, True, 0)
    if o.get("cancel-label"):
        d.add_button(o["cancel-label"], Gtk.ResponseType.CANCEL)
    add_extras(d, o)
    d.add_button(o.get("ok-label") or "とじる", Gtk.ResponseType.OK)
    fit(d, o, 640, 480)
    auto = bool(o.get("auto-scroll"))

    def add(txt):
        buf.insert(buf.get_end_iter(), txt)
        if auto:
            tv.scroll_to_mark(buf.get_insert(), 0.0, False, 0, 0)
            buf.place_cursor(buf.get_end_iter())
        return False

    fn = o.get("filename")
    if fn:
        try:
            with open(fn, encoding="utf-8", errors="replace") as f:
                add(f.read())
        except OSError as e:
            add(f"読めなかったよ: {e}")
    else:
        def reader():
            import codecs
            dec = codecs.getincrementaldecoder("utf-8")(errors="replace")
            fd = sys.stdin.fileno()
            while True:
                try:
                    chunk = os.read(fd, 65536)
                except OSError:
                    break
                if not chunk:
                    break
                GLib.idle_add(add, dec.decode(chunk))
        threading.Thread(target=reader, daemon=True).start()
    d.show_all()
    r = d.run()
    check_extra(r, o)
    finish(0 if r == Gtk.ResponseType.OK else 1)


# 🔢 数を えらぶ (保存領域の 大きさ など)
def do_scale(o):
    d, box = base_dialog(o, "🔢")
    if o.get("text"):
        box.pack_start(make_label(o["text"], o), False, False, 0)
    lo, hi = to_int(o.get("min-value"), 0), to_int(o.get("max-value"), 100)
    step = max(1, to_int(o.get("step"), 1))
    adj = Gtk.Adjustment(value=min(max(to_int(o.get("value"), lo), lo), hi), lower=lo, upper=hi,
                         step_increment=step, page_increment=step * 10)
    row = Gtk.Box(spacing=10)
    sc = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=adj, digits=0)
    sc.set_hexpand(True)
    sp = Gtk.SpinButton(adjustment=adj, digits=0, activates_default=True)
    row.pack_start(sc, True, True, 0)
    row.pack_start(sp, False, False, 0)
    box.pack_start(row, False, False, 0)
    d.add_button(o.get("cancel-label") or "キャンセル", Gtk.ResponseType.CANCEL)
    d.add_button(o.get("ok-label") or "OK", Gtk.ResponseType.OK)
    d.set_default_response(Gtk.ResponseType.OK)
    fit(d, o, 520)
    d.show_all()
    r = d.run()
    sp.update()
    if r != Gtk.ResponseType.OK:
        finish(1)
    finish(0, str(int(adj.get_value())))


def main():
    o = parse(sys.argv[1:])
    load_css()
    k = o["kind"]
    if k in ("question", "info", "warning", "error"):
        do_message(o)
    elif k in ("entry", "password"):
        do_entry(o)
    elif k == "list":
        do_list(o)
    elif k == "file-selection":
        do_file(o)
    elif k == "progress":
        do_progress(o)
    elif k == "text-info":
        do_text(o)
    elif k == "scale":
        do_scale(o)
    elif k == "forms":
        do_forms(o)
    else:
        sys.stderr.write("cute_gtk_dialog: 知らない 種類\n")
        sys.exit(2)


if __name__ == "__main__":
    main()
"""


def put_private(path, src, mode):
    """中身が ちがう 時 だけ 書く (自分 だけ)"""
    try:
        with open(path, encoding="utf-8") as f:
            if f.read() == src:
                os.chmod(path, mode)
                return
    except OSError:
        pass
    tmp = path + ".new"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(src)
    os.replace(tmp, path)


def engine_ready():
    """エンジンを 取り出すよ (中身が 同じ 時は 書かない)・自分 だけ 読める 形 (700)"""
    src = ENGINE
    if src is None:
        side = os.path.join(os.path.dirname(SELF), "disk_manager.sh")
        with open(side, encoding="utf-8") as f:
            src = f.read()
    d = os.path.dirname(MW)
    os.makedirs(d, mode=0o700, exist_ok=True)
    os.chmod(DM_HOME, 0o700)
    os.chmod(d, 0o700)
    put_private(MW, src, 0o700)
    dsrc = DIALOG
    if dsrc is None:
        side = os.path.join(os.path.dirname(SELF), "..", "..", "gtk-dialog", "cute_gtk_dialog.py")
        try:
            with open(side, encoding="utf-8") as f:
                dsrc = f.read()
        except OSError:
            dsrc = None
    if dsrc is not None:
        put_private(DLG, dsrc, 0o600)

# テーマ: (背景, カード, 強い色, 文字, 絵文字)
THEMES = {
    "🎀 ゆめかわベリー":     ("#fff0f5", "#ffe1ec", "#ff8fb1", "#6b3a4a", "🍓🎀"),
    "🌌 まどろみラベンダー": ("#f4effc", "#e8defa", "#b39ddb", "#4a3b6b", "🌌🔮"),
    "❄️ しろくまアイス":     ("#f1f8fd", "#e0f0fb", "#8ec5e8", "#34506b", "❄️🐻‍❄️"),
    "🍫 チョコミント":       ("#eefaf4", "#d9f2e6", "#7cc9a5", "#5a3d2e", "🍫🌿"),
}
SIZES = {"小": 0.9, "中": 1.0, "大": 1.2}


# 🎨 [1.7] ダイアログ (GTK の 窓) の 色を 画面と おそろいに (管理室の dialog.css)
def write_dialog_css(bg, card, acc, fg):
    css = (f"dialog, window, .background {{ background-color: {bg}; color: {fg}; }}\n"
           f"label {{ color: {fg}; }}\n"
           f"button {{ background-image: none; background-color: {card}; border: 1px solid {acc};"
           f" border-radius: 10px; color: {fg}; padding: 4px 12px; }}\n"
           f"button:hover {{ background-color: {acc}; }}\n"
           f"progressbar progress {{ background-image: none; background-color: {acc}; }}\n")
    try:
        os.makedirs(DM_HOME, mode=0o700, exist_ok=True)
        put_private(DLG_CSS, css, 0o600)
    except OSError:
        pass


# 📏 [1.4] 窓は 画面 (パネルを 除いた 所) に おさまる 大きさに する (ご本人「ノートだと 中でも 大きい」)
def fit_screen(w, h):
    try:
        disp = Gdk.Display.get_default()
        mon = disp.get_primary_monitor() or disp.get_monitor(0)
        a = mon.get_workarea()
        return min(w, int(a.width * 0.95)), min(h, int(a.height * 0.92))
    except Exception:
        return w, h

# (モード, 絵文字, 名前, 説明)
CARDS = [
    ("iso",    "📁", "フォルダーから ISO を 作る", "4GB 超えも OK・中身を 元と くらべる"),
    ("burn",   "💿", "ISO を DVD / BD に 焼く",    "速さ・枚数も 1 つの 画面で・ベリファイ付き"),
    ("usb",    "🚀", "ISO・img を USB に 書く",     "かんたん版・ベリファイ付き"),
    ("rescue", "🧲", "ディスクを ISO に",            "ディスクの 名前で 保存・傷に 強い・読み直して くらべる"),
    # 🔌 [1.8] 「起動できる USB を ISO に」は 外した (ご本人 2026-12-27「もっと 深く 調べないと ダメ」)
    ("udf",    "💾", "USB みたいに 使える ディスク", "BD-RE・DVD-RAM・DVD±RW に コピー＆ペースト"),
    ("erase",  "🧽", "ディスクを 消す",              "かんたん消去 / 完全消去 (0 で 上書き)"),
    ("add",    "📂", "ディスクに ファイルを 足す",   "閉じて いない R・RW に 追記"),
    ("qemu",   "🖥️", "ディスクを QEMU で 起動して 見る", "読む だけ・UEFI / BIOS"),
]


RESULT = os.path.join(DM_HOME, "last_result")
NO_SHUTDOWN_MODES = ("settings", "qemu")


def write_conf_keys(new):
    """設定ファイルの 一部 だけ 書きかえる (ほかの 行は そのまま)"""
    lines = []
    try:
        with open(CONF, encoding="utf-8") as f:
            lines = [ln.rstrip("\n") for ln in f]
    except OSError:
        pass
    done = set()
    for i, ln in enumerate(lines):
        k = ln.split("=", 1)[0].strip()
        if k in new:
            lines[i] = f'{k}="{new[k]}"'
            done.add(k)
    lines += [f'{k}="{v}"' for k, v in new.items() if k not in done]
    os.makedirs(DM_HOME, mode=0o700, exist_ok=True)
    tmp = CONF + ".new"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    os.replace(tmp, CONF)


def fmt_duration(sec):
    sec = int(sec)
    if sec < 60:
        return f"{sec} 秒"
    if sec < 3600:
        return f"{sec // 60} 分" + (f" {sec % 60} 秒" if sec % 60 else "")
    return f"{sec // 3600} 時間" + (f" {sec % 3600 // 60} 分" if sec % 3600 // 60 else "")


def read_conf():
    c = {"THEME_NAME": "🎀 ゆめかわベリー", "DIALOG_SIZE": "中", "TERMINAL_AUTO_START": "1",
         "SHUTDOWN_ENABLED": "false", "SHUTDOWN_SECONDS": "60"}
    try:
        with open(CONF, encoding="utf-8") as f:
            for line in f:
                if "=" in line:
                    k, v = line.rstrip("\n").split("=", 1)
                    c[k.strip()] = v.strip().strip('"')
    except OSError:
        pass
    return c


class MediaWriterWindow(Gtk.Window):
    def __init__(self, here):
        super().__init__(title="💽 Cute_Disk_manager")
        self.here = here
        self.proc = None
        self.buttons = []
        self.css = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), self.css,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.connect("destroy", Gtk.main_quit)
        self.build()

    # 🎨 テーマと 大きさを 設定ファイルから 読んで 色を ぬるよ
    def apply_theme(self):
        c = read_conf()
        bg, card, acc, fg, emo = THEMES.get(c.get("THEME_NAME"), THEMES["🎀 ゆめかわベリー"])
        sc = SIZES.get(c.get("DIALOG_SIZE"), 1.0)
        self.term_on = c.get("TERMINAL_AUTO_START", "1") == "1"
        self.css.load_from_data(f"""
            window, .mw-bg {{ background-color: {bg}; color: {fg}; }}
            .mw-title {{ font-size: {int(20 * sc)}px; font-weight: bold; color: {fg}; }}
            .mw-sub {{ font-size: {int(12 * sc)}px; color: {fg}; }}
            .mw-card {{ background-image: none; background-color: {card}; border: 2px solid {acc};
                        border-radius: 14px; padding: {int(7 * sc)}px {int(10 * sc)}px; color: {fg}; }}
            .mw-card:hover {{ background-color: {acc}; }}
            .mw-card:disabled {{ opacity: 0.5; }}
            .mw-name {{ font-size: {int(15 * sc)}px; font-weight: bold; }}
            .mw-desc {{ font-size: {int(11 * sc)}px; }}
            .mw-emoji {{ font-size: {int(28 * sc)}px; }}
            .mw-small {{ background-image: none; background-color: {card}; border: 1px solid {acc};
                         border-radius: 10px; padding: 6px 12px; color: {fg}; font-size: {int(12 * sc)}px; }}
            .mw-status {{ font-size: {int(12 * sc)}px; color: {fg}; }}
        """.encode("utf-8"))
        self.title_lbl.set_text(f"{emo} Cute_Disk_manager Ver.{APP_VER} {emo}")
        write_dialog_css(bg, card, acc, fg)
        self.theme_lbl.set_text(f"📂 {self.shown_here}   テーマ: {c.get('THEME_NAME')}   📐 {c.get('DIALOG_SIZE')}   "
                                f"🖥️ ターミナル {'on' if self.term_on else 'off'}")
        # 📏 [1.4] 高さは 中身 くらい (前は 640 で 空きが あった)・画面より 高い 時は 画面に おさめる (ボタンの 所は スクロール)
        self.set_default_size(*fit_screen(int(760 * sc), int(530 * sc)))
        if self.get_realized():
            self.resize(*fit_screen(int(760 * sc), int(530 * sc)))     # 🐛 [1.5] 設定で 大きさを 変えたら すぐ 窓も

    def build(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)     # 📏 [1.4] つめた (ノートでも 下まで 見える ように)
        box.set_border_width(10)
        box.get_style_context().add_class("mw-bg")
        self.add(box)

        self.title_lbl = Gtk.Label(xalign=0.5)
        self.title_lbl.get_style_context().add_class("mw-title")
        box.pack_start(self.title_lbl, False, False, 0)
        home = os.path.expanduser("~")
        shown = "~" + self.here[len(home):] if self.here == home or self.here.startswith(home + "/") else self.here
        self.shown_here = shown     # 持ち主の 名前は 出さない (~)
        self.theme_lbl = Gtk.Label(xalign=0.5, wrap=True)     # 📏 [1.4] 作業した 場所と テーマを 1 行に
        self.theme_lbl.get_style_context().add_class("mw-sub")
        box.pack_start(self.theme_lbl, False, False, 0)

        grid = Gtk.Grid(column_spacing=10, row_spacing=8, column_homogeneous=True)
        for i, (mode, emo, name, desc) in enumerate(CARDS):
            b = Gtk.Button()
            b.get_style_context().add_class("mw-card")
            h = Gtk.Box(spacing=10)
            e = Gtk.Label(label=emo)
            e.get_style_context().add_class("mw-emoji")
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            n = Gtk.Label(label=name, xalign=0, wrap=True)
            n.get_style_context().add_class("mw-name")
            d = Gtk.Label(label=desc, xalign=0, wrap=True)
            d.get_style_context().add_class("mw-desc")
            v.pack_start(n, False, False, 0)
            v.pack_start(d, False, False, 0)
            h.pack_start(e, False, False, 0)
            h.pack_start(v, True, True, 0)
            b.add(h)
            b.connect("clicked", self.on_card, mode, name)
            grid.attach(b, i % 2, i // 2, 1, 1)
            self.buttons.append(b)
        # 📏 [1.4] 画面が 低い (ノート) 時は ボタンの 所 だけ スクロール (下の シャットダウンと ボタンは いつも 見える)
        sw = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vscrollbar_policy=Gtk.PolicyType.AUTOMATIC)
        sw.set_propagate_natural_height(True)
        sw.add(grid)
        box.pack_start(sw, True, True, 0)

        # ⏻ [1.0] おわったら シャットダウン (ご本人「シャットダウンの スイッチと 時間」・handmade と 同じ 形)
        #   成功した 時 だけ・カウントダウンの 間は「やめる」で 止められる
        c = read_conf()
        sdrow = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        sdl = Gtk.Label(label="⏻ おわったら シャットダウン")
        sdl.get_style_context().add_class("mw-sub")
        self.sd_switch = Gtk.Switch(active=c.get("SHUTDOWN_ENABLED") == "true", valign=Gtk.Align.CENTER)
        try:
            secs = int(c.get("SHUTDOWN_SECONDS", "60"))
        except ValueError:
            secs = 60
        self.sd_spin = Gtk.SpinButton.new_with_range(5, 86400, 5)
        self.sd_spin.set_value(min(max(secs, 5), 86400))
        self.sd_lbl = Gtk.Label()
        self.sd_lbl.get_style_context().add_class("mw-sub")
        for w in (sdl, self.sd_switch, Gtk.Label(label="秒数"), self.sd_spin, self.sd_lbl):
            sdrow.pack_start(w, False, False, 0)
        self.sd_switch.connect("notify::active", self.on_sd_change)
        self.sd_spin.connect("value-changed", self.on_sd_change)
        self.sd_lbl.set_text(f"({fmt_duration(self.sd_spin.get_value())} 後)")
        bottom = Gtk.Box(spacing=8)
        for label, cb in (("⚙️ 設定 (テーマ・大きさ・ターミナル)", self.on_settings),
                          ("📝 ログの 場所を 開く", self.on_logs),
                          ("🌙 閉じる", lambda *_: self.destroy())):     # 📏 [1.4] 共同制作の 行は 下の ボタンの 横に
            b = Gtk.Button(label=label)
            b.get_style_context().add_class("mw-small")
            b.connect("clicked", cb)
            bottom.pack_start(b, False, False, 0)
            if label.startswith("⚙️"):
                self.buttons.append(b)
        foot = Gtk.Label(label="🎀 ODAME × Claude 共同制作 🎀", xalign=1)
        foot.get_style_context().add_class("mw-sub")
        bottom.pack_end(foot, False, False, 0)
        box.pack_end(bottom, False, False, 0)
        box.pack_end(sdrow, False, False, 0)

        self.status = Gtk.Label(label="🎀 やりたい ことを 押してね", xalign=0.5)
        self.status.get_style_context().add_class("mw-status")
        box.pack_end(self.status, False, False, 0)
        box.show_all()     # 📏 [1.4] 先に 見える 形に して から 高さを はかる
        self.apply_theme()

    # 🚀 media_writer.sh に その 仕事 だけを たのむよ (終わるまで ボタンは お休み)
    def run_mode(self, mode, name):
        if self.proc is not None:
            return
        self.mode = mode
        try:
            os.unlink(RESULT)
        except OSError:
            pass
        try:
            engine_ready()
        except OSError as e:
            self.status.set_text(f"💦 エンジンを 用意 できなかったよ: {e}")
            return
        env = dict(os.environ, CUTE_MEDIA_FROM_GTK="1", CUTE_DM_GTK=SELF)
        if os.path.isfile(DLG):
            env["CUTE_GTK_DIALOG"] = DLG          # 🎀 [1.7] ダイアログは GTK
        if os.path.isfile(DLG_CSS):
            env["CUTE_GTK_CSS"] = DLG_CSS
        try:
            self.proc = subprocess.Popen(["bash", MW, "--mode", mode, "--here", self.here],
                                         cwd=self.here, env=env, stdin=subprocess.DEVNULL)
        except OSError as e:
            self.status.set_text(f"💦 起動できなかったよ: {e}")
            self.proc = None
            return
        for b in self.buttons:
            b.set_sensitive(False)
        self.status.set_text(f"⏳ {name} … ダイアログと ターミナルを 見てね (終わると また 押せるよ)")
        GLib.child_watch_add(GLib.PRIORITY_DEFAULT, self.proc.pid, self.on_done, name)

    def on_done(self, pid, status, name):
        self.proc = None
        for b in self.buttons:
            b.set_sensitive(True)
        self.apply_theme()
        self.status.set_text(f"✨ {name} … おわったよ")
        ok = False
        try:
            with open(RESULT, encoding="utf-8") as f:
                ok = f.read().strip() == "0"
        except OSError:
            pass
        if ok and self.sd_switch.get_active() and getattr(self, "mode", "") not in NO_SHUTDOWN_MODES:
            self.shutdown_countdown(int(self.sd_spin.get_value()))

    # ⏻ スイッチと 秒数は すぐ 覚える
    def on_sd_change(self, *_a):
        self.sd_lbl.set_text(f"({fmt_duration(self.sd_spin.get_value())} 後)")
        try:
            write_conf_keys({"SHUTDOWN_ENABLED": "true" if self.sd_switch.get_active() else "false",
                             "SHUTDOWN_SECONDS": str(int(self.sd_spin.get_value()))})
        except OSError:
            pass

    # ⏻ カウントダウン (やめる / 今すぐ)
    def shutdown_countdown(self, secs):
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.WARNING,
                              buttons=Gtk.ButtonsType.NONE, text="⏻ シャットダウン するよ")
        d.add_buttons("やめる", Gtk.ResponseType.CANCEL, "今すぐ", Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.CANCEL)
        left = {"n": secs}

        def tick():
            if left["n"] <= 0:
                d.response(Gtk.ResponseType.OK)
                return False
            d.format_secondary_text(f"作業が おわったので、あと {fmt_duration(left['n'])} で シャットダウン するよ。\n"
                                    "やめる 時は「やめる」を 押してね。")
            left["n"] -= 1
            return True
        tick()
        tid = GLib.timeout_add_seconds(1, tick)
        r = d.run()
        if left["n"] > 0:
            GLib.source_remove(tid)
        d.destroy()
        if r != Gtk.ResponseType.OK:
            self.status.set_text("⏻ シャットダウンは やめたよ")
            return
        self.status.set_text("⏻ シャットダウン するよ…")
        for cmd in (["systemctl", "poweroff"], ["loginctl", "poweroff"]):
            if GLib.find_program_in_path(cmd[0]) and subprocess.run(cmd, stdout=subprocess.DEVNULL,
                                                                     stderr=subprocess.DEVNULL).returncode == 0:
                return
        self.status.set_text("💦 シャットダウン できなかったよ (手で 終わらせてね)")

    def on_card(self, _b, mode, name):
        self.run_mode(mode, name)

    def on_settings(self, _b):
        self.run_mode("settings", "⚙️ 設定")

    def on_logs(self, _b):
        os.makedirs(LOG_DIR, exist_ok=True)
        opener = ["nemo", "--", LOG_DIR] if GLib.find_program_in_path("nemo") else ["xdg-open", LOG_DIR]
        subprocess.Popen(opener, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        self.status.set_text("📝 ログの 場所: ~" + LOG_DIR[len(os.path.expanduser("~")):])   # 持ち主の 名前は 出さない


# ==============================================================================
# ⏳ [Ver.8] 進み具合の 画面 (ご本人「左右に 動くのは 目ざわり・どんどん 溜まって いく ゲージで」「GTK の 画面で」)
#   media_writer.sh から 1 行ずつ 受け取るよ
#     # 文        … 今 やって いる こと
#     数 (0〜100) … ゲージ (戻らない・溜まって いく だけ)
#     @sp 8.0x    … 速さ       @buf 95 … ドライブの ためこみ (バッファ)     @eta 2m … 残り (ddrescue)
#   ⏹️ やめる / ✕ で 閉じると 終わりの 番号 1 (media_writer.sh が 裏の 作業も 止めるよ)
# ==============================================================================
class ProgressWindow(Gtk.Window):
    def __init__(self, title, text):
        super().__init__(title=title)
        self.rc = 1
        self.frac = 0.0
        self.t0 = GLib.get_monotonic_time()
        self.extra = {}
        self.buf = b""
        c = read_conf()
        bg, card, acc, fg, emo = THEMES.get(c.get("THEME_NAME"), THEMES["🎀 ゆめかわベリー"])
        sc = SIZES.get(c.get("DIALOG_SIZE"), 1.0)
        css = Gtk.CssProvider()
        css.load_from_data(f"""
            window {{ background-color: {bg}; color: {fg}; }}
            .pg-title {{ font-size: {int(16 * sc)}px; font-weight: bold; }}
            .pg-now {{ font-size: {int(13 * sc)}px; }}
            .pg-info {{ font-size: {int(12 * sc)}px; }}
            progressbar.pg-main trough {{ min-height: {int(26 * sc)}px; border-radius: 13px; background-color: {card}; }}
            progressbar.pg-main progress {{ min-height: {int(26 * sc)}px; border-radius: 13px; background-color: {acc}; }}
            progressbar.pg-main text {{ color: {fg}; font-size: {int(13 * sc)}px; }}
            progressbar.pg-buf trough {{ min-height: {int(8 * sc)}px; border-radius: 4px; background-color: {card}; }}
            progressbar.pg-buf progress {{ min-height: {int(8 * sc)}px; border-radius: 4px; background-color: {acc}; }}
            button {{ background-image: none; background-color: {card}; border: 1px solid {acc};
                      border-radius: 10px; padding: 6px 14px; color: {fg}; }}
        """.encode("utf-8"))
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.set_border_width(18)
        self.add(box)
        t = Gtk.Label(label=f"{emo} {text}", xalign=0, wrap=True)
        t.get_style_context().add_class("pg-title")
        box.pack_start(t, False, False, 0)
        self.now = Gtk.Label(label="⏳ じゅんび しているよ...", xalign=0, wrap=True)
        self.now.get_style_context().add_class("pg-now")
        box.pack_start(self.now, False, False, 0)
        self.bar = Gtk.ProgressBar(show_text=True)
        self.bar.set_text("0 %")
        self.bar.get_style_context().add_class("pg-main")
        box.pack_start(self.bar, False, False, 4)
        self.info = Gtk.Label(label="", xalign=0)
        self.info.get_style_context().add_class("pg-info")
        box.pack_start(self.info, False, False, 0)
        hb = Gtk.Box(spacing=8)
        self.buf_lbl = Gtk.Label(label="💾 ドライブの ためこみ", xalign=0)
        self.buf_lbl.get_style_context().add_class("pg-info")
        self.buf_bar = Gtk.ProgressBar()
        self.buf_bar.get_style_context().add_class("pg-buf")
        self.buf_bar.set_valign(Gtk.Align.CENTER)
        hb.pack_start(self.buf_lbl, False, False, 0)
        hb.pack_start(self.buf_bar, True, True, 0)
        self.buf_box = hb
        box.pack_start(hb, False, False, 0)
        bb = Gtk.Box()
        stop = Gtk.Button(label="⏹️ やめる")
        stop.connect("clicked", lambda *_: self.finish(1))
        bb.pack_end(stop, False, False, 0)
        box.pack_end(bb, False, False, 0)
        self.set_default_size(int(560 * sc), -1)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.connect("delete-event", lambda *_: (self.finish(1), True)[1])
        os.set_blocking(0, False)
        GLib.io_add_watch(0, GLib.PRIORITY_DEFAULT, GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, self.on_input)
        GLib.timeout_add(1000, self.tick)

    def finish(self, rc):
        self.rc = rc
        Gtk.main_quit()

    def on_input(self, _fd, cond):
        try:
            data = os.read(0, 65536)
        except BlockingIOError:
            return True
        except OSError:
            data = b""
        if not data:
            self.finish(0)
            return False
        self.buf += data
        *lines, self.buf = self.buf.split(b"\n")
        for raw in lines:
            self.handle(raw.decode("utf-8", "replace").strip())
        return True

    def handle(self, ln):
        if not ln:
            return
        if ln.startswith("#"):
            self.now.set_text(ln[1:].strip())
        elif ln.startswith("@"):
            k, _, v = ln[1:].partition(" ")
            if k == "buf":
                try:
                    self.buf_bar.set_fraction(max(0.0, min(1.0, float(v) / 100)))
                    self.buf_lbl.set_text(f"💾 ドライブの ためこみ {int(float(v))} %")
                    self.buf_box.show()
                except ValueError:
                    pass
            else:
                self.extra[k] = v.strip()
            self.show_info()
        else:
            try:
                f = float(ln) / 100
            except ValueError:
                return
            if f >= 1.0:
                self.frac = 1.0
                self.bar.set_fraction(1.0)
                self.bar.set_text("100 %")
                GLib.timeout_add(400, lambda: self.finish(0))
                return
            if f > self.frac:              # 溜まって いく だけ (戻らない)
                self.frac = f
                self.bar.set_fraction(f)
                self.bar.set_text(f"{f * 100:.0f} %")
                self.show_info()

    def tick(self):
        self.show_info()
        return True

    def show_info(self):
        el = (GLib.get_monotonic_time() - self.t0) / 1e6
        parts = [f"⏱️ {self.hms(el)}"]
        if self.extra.get("eta"):
            parts.append(f"⌛ のこり {self.extra['eta']}")
        elif 0.03 < self.frac < 1.0 and el > 20:
            parts.append(f"⌛ のこり 約 {self.hms(el * (1 - self.frac) / self.frac)}")
        if self.extra.get("sp"):
            parts.append(f"🚀 {self.extra['sp']}")
        self.info.set_text("   ".join(parts))

    @staticmethod
    def hms(s):
        s = int(s)
        return f"{s // 3600} 時間 {s % 3600 // 60} 分" if s >= 3600 else f"{s // 60} 分 {s % 60:02d} 秒"


def run_progress(title, text):
    w = ProgressWindow(title, text)
    w.show_all()
    w.buf_box.hide()          # ためこみは 焼く 時だけ 出すよ
    Gtk.main()
    sys.exit(w.rc)


# ==============================================================================
# 💿 [Ver.8] 焼く 画面を 1 つに (ご本人「焼く画面を 1 つに」)
#   ISO・ドライブ・速さ・ベリファイ・枚数を 1 つの 画面で 決めるよ
#   決めた ものは 1 行ずつ 出す (ISO= / DEV= / SPEED= / VERIFY= / COPIES=)・やめたら 番号 1
# ==============================================================================
def run_burn_form(iso, drives, here):
    c = read_conf()
    bg, card, acc, fg, emo = THEMES.get(c.get("THEME_NAME"), THEMES["🎀 ゆめかわベリー"])
    sc = SIZES.get(c.get("DIALOG_SIZE"), 1.0)
    css = Gtk.CssProvider()
    css.load_from_data(f"""
        window {{ background-color: {bg}; color: {fg}; }}
        .bf-title {{ font-size: {int(17 * sc)}px; font-weight: bold; }}
        .bf-key {{ font-size: {int(13 * sc)}px; }}
        .bf-note {{ font-size: {int(11 * sc)}px; }}
        button {{ background-image: none; background-color: {card}; border: 1px solid {acc};
                  border-radius: 10px; padding: 6px 14px; color: {fg}; }}
        button.bf-go {{ background-color: {acc}; }}
    """.encode("utf-8"))
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    win = Gtk.Window(title="💿 ディスクに 焼く")
    win.set_position(Gtk.WindowPosition.CENTER)
    res = {"ok": False}
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    box.set_border_width(18)
    win.add(box)
    t = Gtk.Label(label=f"{emo} ISO を DVD / BD に 焼く", xalign=0)
    t.get_style_context().add_class("bf-title")
    box.pack_start(t, False, False, 0)
    g = Gtk.Grid(column_spacing=12, row_spacing=10)
    box.pack_start(g, False, False, 0)

    def key(text, row):
        k = Gtk.Label(label=text, xalign=0)
        k.get_style_context().add_class("bf-key")
        g.attach(k, 0, row, 1, 1)

    key("📀 ISO", 0)
    fc = Gtk.FileChooserButton(title="📂 焼く ISO を えらんでね", action=Gtk.FileChooserAction.OPEN)
    flt = Gtk.FileFilter()
    flt.set_name("ISO")
    flt.add_pattern("*.iso")
    flt.add_pattern("*.ISO")
    fc.add_filter(flt)
    fc.set_hexpand(True)
    if iso and os.path.isfile(iso):
        fc.set_filename(iso)
    elif os.path.isdir(here):
        fc.set_current_folder(here)
    g.attach(fc, 1, 0, 1, 1)

    key("💿 ドライブ", 1)
    dv = Gtk.ComboBoxText()
    for d in drives:
        dev, _, model = d.partition("|")
        dv.append(dev, f"{dev}  ({model or '光学ドライブ'})")
    dv.set_active(0)
    g.attach(dv, 1, 1, 1, 1)

    key("🚀 速さ", 2)
    sp = Gtk.ComboBoxText()
    for i, lab in (("max", "最高速 (おすすめ)"), ("8", "8 倍速"), ("6", "6 倍速"), ("4", "4 倍速 (ゆっくり・ていねい)"), ("2", "2 倍速")):
        sp.append(i, lab)
    sp.set_active(0)
    g.attach(sp, 1, 2, 1, 1)

    key("🔍 ベリファイ", 3)
    vf = Gtk.CheckButton(label="焼いた あと 1 バイトずつ くらべる (おすすめ)")
    vf.set_active(True)
    g.attach(vf, 1, 3, 1, 1)

    key("📚 枚数", 4)
    cp = Gtk.SpinButton.new_with_range(1, 10, 1)
    cp.set_value(1)
    cp.set_halign(Gtk.Align.START)
    g.attach(cp, 1, 4, 1, 1)

    note = Gtk.Label(label="💡 書きこみ済みの RW は 先に 消してから 焼くよ・使えない ディスクは トレイを 開けるよ\n💡 2 枚 以上の 時は 1 枚 焼く ごとに トレイが 開くので 入れ替えてね",
                     xalign=0, wrap=True)
    note.get_style_context().add_class("bf-note")
    box.pack_start(note, False, False, 0)
    warn = Gtk.Label(label="", xalign=0)
    box.pack_start(warn, False, False, 0)

    bb = Gtk.Box(spacing=8)
    go = Gtk.Button(label="💿 焼く")
    go.get_style_context().add_class("bf-go")
    no = Gtk.Button(label="🌙 やめる")
    bb.pack_end(go, False, False, 0)
    bb.pack_end(no, False, False, 0)
    box.pack_end(bb, False, False, 0)

    def on_go(_b):
        f = fc.get_filename()
        if not f or not os.path.isfile(f):
            warn.set_text("💦 ISO を えらんでね")
            return
        res.update(ok=True, iso=f, dev=dv.get_active_id() or "", speed=sp.get_active_id() or "max",
                   verify="1" if vf.get_active() else "0", copies=str(int(cp.get_value())))
        Gtk.main_quit()

    go.connect("clicked", on_go)
    no.connect("clicked", lambda *_: Gtk.main_quit())
    win.connect("delete-event", lambda *_: (Gtk.main_quit(), False)[1])
    win.set_default_size(int(560 * sc), -1)
    win.show_all()
    Gtk.main()
    if not res["ok"]:
        sys.exit(1)
    for k in ("iso", "dev", "speed", "verify", "copies"):
        print(f"{k.upper()}={res[k]}")
    sys.exit(0)


def main():
    here = os.getcwd()
    args = sys.argv[1:]
    if args[:1] == ["--progress"]:
        run_progress(args[1] if len(args) > 1 else "⏳", args[2] if len(args) > 2 else "")
    if args[:1] == ["--burn-form"]:
        run_burn_form(args[1] if len(args) > 1 else "", args[3:], args[2] if len(args) > 2 else here)
    if "--here" in args:
        i = args.index("--here")
        if i + 1 < len(args) and os.path.isdir(args[i + 1]):
            here = os.path.abspath(args[i + 1])
    if not os.access(here, os.W_OK):
        here = os.path.expanduser("~")
    win = MediaWriterWindow(here)
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
