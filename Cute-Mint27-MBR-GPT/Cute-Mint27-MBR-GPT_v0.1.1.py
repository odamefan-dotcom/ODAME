#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 odame & AI-Claude
# This program is free software; you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation; either version 2 of the
# License, or (at your option) any later version. See the LICENSE file.
# 💽 Cute-Mint27-MBR-GPT   odameとAI-Claude君の共同制作
#   純正の Linux Mint 27 の ISO から「BIOS 機 = MBR・UEFI 機 = GPT」で 入れる ISO を 作る (handmade と 同じ 考え)
#   直すのは インストーラー (live-installer) の 2 ファイル だけ: partitioning.py・installer.py
#   Mint 27 の インストーラーは どの PC でも GPT で 作る → 古い BIOS は GPT から 起動 できない (ご本人の BIOS 機で 確かめた)
#   BIOS 機: MBR (① EFI 513MB 0xEF ② Linux 起動の 印つき)・2 TiB 以上の ディスクは GPT の まま
#   UEFI 機: 純正と 同じ (GPT)
#   ver.0.1.1 (2026-12-27) 📜 GPL-2.0-or-later に した (直す 相手の live-installer と 同じ 決まり)・中身の 動きは 0.1 と 同じ
#   ver.0.1 (2026-12-27) はじめて
#   使い方: ダブルクリック (または python3 Cute-Mint27-MBR-GPT_v0.1.1.py) → ISO を えらぶ → 端末で 作る
#   パスワードは pkexec が 1 回 聞く だけ (この ファイルにも ログにも 残らない)
#   ログ: ~/.Cute-Management-Office/Cute-Mint27-MBR-GPT/
APP_VERSION = "0.1.1"
import os, sys, re, shutil, subprocess, time, shlex

# ---------- 🔧 インストーラーの 直し (Mint 27 の live-installer) ----------
# Mint 27 live-installer patch (MBR on BIOS / GPT on UEFI) — shared core, embedded in the tool
MARK = "# CUTE-MBR-GPT"

def auto_label_src():
    return '''
''' + MARK + ''': BIOS = MBR (old BIOS cannot boot GPT) / UEFI or 2 TiB+ = GPT
def cute_auto_label(device_path, gptonefi):
    if gptonefi:
        return "gpt"
    try:
        if parted.getDevice(device_path).getLength('B') >= 2 * 1024 ** 4:
            return "gpt"
    except Exception:
        pass
    return "msdos"

'''

def patch_partitioning(t):
    if MARK in t:
        return t, "already"
    a = 'def full_disk_format(device, create_boot=False):'
    if t.count(a) != 1:
        raise ValueError("full_disk_format not found")
    t = t.replace(a, auto_label_src().lstrip("\n") + a, 1)
    old = 'return_code = os.system("parted -s %s mklabel gpt" % device.path)'
    if t.count(old) != 1:
        raise ValueError("mklabel gpt not found")
    t = t.replace(old, 'cute_label = cute_auto_label(device.path, installer.setup.gptonefi)  ' + MARK + '\n'
                  '    return_code = os.system("parted -s %s mklabel %s" % (device.path, cute_label))', 1)
    old = '(not installer.setup.gptonefi, None, None, None, 1),'
    if t.count(old) != 1:
        raise ValueError("bios boot row not found")
    t = t.replace(old, '(not installer.setup.gptonefi and cute_label == "gpt", None, None, None, 1),  ' + MARK, 1)
    old = '''            mkpart_cmd = f"mkpart \\"'{part_name}'\\" {start_mib}MiB {end}"'''
    if t.count(old) != 1:
        raise ValueError("mkpart line not found")
    t = t.replace(old, old + '''
            if cute_label == "msdos":  ''' + MARK + ''': an MBR table has no names, only primary partitions
                mkpart_cmd = f"mkpart primary {start_mib}MiB {end}"''', 1)
    old = "    run_parted('set %d boot on' % esp_number)\n"
    if t.count(old) != 1:
        raise ValueError("set boot line not found")
    t = t.replace(old, '''    if cute_label == "msdos":  ''' + MARK + ''': ESP type 0xEF, the root partition is the active one (old BIOS look for it)
        run_parted('set %d esp on' % esp_number)
        run_parted('set %d boot on' % partition_number)
    else:
        run_parted('set %d boot on' % esp_number)
''', 1)
    return t, "patched"

def patch_installer(t):
    if MARK in t:
        return t, "already"
    old = '''        number = 0
        if not self.setup.gptonefi:
            number += 1
'''
    if t.count(old) != 1:
        raise ValueError("partition numbering not found")
    t = t.replace(old, '''        number = 0
        if not self.setup.gptonefi and partitioning.cute_auto_label(self.setup.disk, False) == "gpt":  ''' + MARK + '''
            number += 1
''', 1)
    return t, "patched"

OFFICE = os.path.join(os.path.expanduser("~"), ".Cute-Management-Office", "Cute-Mint27-MBR-GPT")
NEED = [("unsquashfs", "squashfs-tools"), ("mksquashfs", "squashfs-tools"), ("xorriso", "xorriso")]
LI = "usr/lib/live-installer"


# ======================= 🛠️ 作業係 (root・端末の 中) =======================
def say(m):
    print(m, flush=True)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(time.strftime("%H:%M:%S ") + m + "\n")
    except Exception:
        pass


def run(cmd, **k):
    say("  $ " + " ".join(shlex.quote(c) for c in cmd))
    return subprocess.run(cmd, **k)


def sq_info(path):
    out = subprocess.run(["unsquashfs", "-s", path], capture_output=True, text=True).stdout
    comp = re.search(r"Compression (\w+)", out)
    bs = re.search(r"Block size (\d+)", out)
    return (comp.group(1) if comp else "xz"), (bs.group(1) if bs else "1048576")


def work(iso, out, uid, gid):
    t0 = time.time()
    say(f"💽 Cute-Mint27-MBR-GPT ver.{APP_VERSION}")
    say(f"  もと: {iso}")
    say(f"  でき: {out}")
    wd = os.path.join(os.path.dirname(out), f".cute-mbrgpt-{os.getpid()}")
    mnt, root, new = os.path.join(wd, "iso"), os.path.join(wd, "root"), os.path.join(wd, "filesystem.squashfs")
    ok = False
    try:
        os.makedirs(mnt)
        need = os.path.getsize(iso) * 5
        free = shutil.disk_usage(os.path.dirname(out)).free
        if free < need:
            say(f"❌ 置き場所の 空きが 足りません (いる 目安 {need // 2**30} GB / 空き {free // 2**30} GB)")
            return 1
        # ISO は つながず (mount しない)、いる ファイル だけ 取り出す
        for src in ("/casper/filesystem.squashfs", "/casper/filesystem.size", "/md5sum.txt", "/.disk/info"):
            dst = mnt + src
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            subprocess.run(["xorriso", "-osirrox", "on", "-indev", iso, "-extract", src, dst],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        sq = os.path.join(mnt, "casper", "filesystem.squashfs")
        if not os.path.isfile(sq):
            say("❌ casper/filesystem.squashfs が ありません (Mint の ISO では ない ?)")
            return 1
        info = open(os.path.join(mnt, ".disk", "info"), errors="replace").read().strip() if os.path.exists(os.path.join(mnt, ".disk", "info")) else "?"
        say(f"  ISO の 名前: {info}")
        comp, bs = sq_info(sq)
        say(f"  圧縮: {comp}・かたまり {bs}")
        say("📦 1/4 中身を 広げる (数分)")
        if run(["unsquashfs", "-q", "-d", root, sq]).returncode != 0:
            say("❌ 広げられません")
            return 1
        say("🔧 2/4 インストーラーを 直す (MBR / GPT を 自動で)")
        for name, fn in (("partitioning.py", patch_partitioning), ("installer.py", patch_installer)):
            p = os.path.join(root, LI, name)
            if not os.path.isfile(p):
                say(f"❌ {LI}/{name} が ありません (この ISO は live-installer では ない)")
                return 1
            t, st = fn(open(p, encoding="utf-8").read())
            open(p, "w", encoding="utf-8").write(t)
            r = subprocess.run(["python3", "-I", "-m", "py_compile", p], capture_output=True, text=True)
            if r.returncode != 0:
                say(f"❌ 直した {name} が 動きません: {r.stderr.strip()}")
                return 1
            say(f"  ✅ {name}: {'直した' if st == 'patched' else 'もう 直って いた'}")
        for c in subprocess.run(["find", os.path.join(root, LI), "-name", "__pycache__", "-type", "d"], capture_output=True, text=True).stdout.split():
            shutil.rmtree(c, ignore_errors=True)
        say("📦 3/4 中身を まとめ直す (10 分 くらい)")
        cmd = ["mksquashfs", root, new, "-noappend", "-comp", comp, "-b", bs]
        if comp == "xz":
            cmd += ["-Xbcj", "x86"]
        if run(cmd, stdout=subprocess.DEVNULL).returncode != 0:
            say("❌ まとめられません")
            return 1
        maps = ["-map", new, "/casper/filesystem.squashfs"]
        size_f = os.path.join(mnt, "casper", "filesystem.size")
        if os.path.exists(size_f):
            s = subprocess.run(["du", "-sx", "--block-size=1", root], capture_output=True, text=True).stdout.split()[0]
            open(os.path.join(wd, "filesystem.size"), "w").write(s + "\n")
            maps += ["-map", os.path.join(wd, "filesystem.size"), "/casper/filesystem.size"]
        md5_f = os.path.join(mnt, "md5sum.txt")
        if os.path.exists(md5_f):
            h = subprocess.run(["md5sum", new], capture_output=True, text=True).stdout.split()[0]
            lines = []
            for ln in open(md5_f, errors="replace").read().splitlines():
                if ln.endswith("./casper/filesystem.squashfs"):
                    ln = f"{h}  ./casper/filesystem.squashfs"
                elif ln.endswith("./casper/filesystem.size") and os.path.exists(os.path.join(wd, "filesystem.size")):
                    h2 = subprocess.run(["md5sum", os.path.join(wd, "filesystem.size")], capture_output=True, text=True).stdout.split()[0]
                    ln = f"{h2}  ./casper/filesystem.size"
                lines.append(ln)
            open(os.path.join(wd, "md5sum.txt"), "w").write("\n".join(lines) + "\n")
            maps += ["-map", os.path.join(wd, "md5sum.txt"), "/md5sum.txt"]
        say("💿 4/4 ISO に する (起動の しくみは 純正の まま)")
        if os.path.exists(out):
            os.remove(out)
        r = run(["xorriso", "-indev", iso, "-outdev", out] + maps + ["-boot_image", "any", "replay"],
                stderr=subprocess.PIPE, text=True)
        shutil.rmtree(mnt, ignore_errors=True)
        if r.returncode != 0:
            say("❌ ISO に できません: " + (r.stderr or "")[-600:])
            return 1
        os.chown(out, uid, gid)
        ok = True
        say("")
        say(f"🎉 できました ({int(time.time() - t0) // 60} 分): {out}")
        say(f"   大きさ {os.path.getsize(out) / 2**30:.2f} GB")
        say("   BIOS 機 → MBR・UEFI 機 → GPT で 入ります (「自動インストール」の 時)")
        return 0
    finally:
        try:
            os.chown(LOG, uid, gid)                                 # ログは ご本人の 物に
        except OSError:
            pass
        shutil.rmtree(wd, ignore_errors=True)
        if not ok and os.path.exists(out):
            try:
                os.remove(out)
            except OSError:
                pass


# ======================= 🎀 画面 (GTK・ふつうの ユーザー) =======================
def gui():
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk, GLib
    css = Gtk.CssProvider()
    css.load_from_data(b"window{background:#fff5f8;} .t{font-weight:bold;font-size:15pt;color:#7a3050;} .n{color:#7a3050;}")
    from gi.repository import Gdk
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, 800)

    def msg(text, kind=Gtk.MessageType.INFO, q=False):
        d = Gtk.MessageDialog(message_type=kind, buttons=Gtk.ButtonsType.OK_CANCEL if q else Gtk.ButtonsType.OK, text=text)
        d.set_title("Cute-Mint27-MBR-GPT")
        r = d.run()
        d.destroy()
        return r == Gtk.ResponseType.OK

    miss = sorted({p for c, p in NEED if not shutil.which(c)})
    if miss:
        if not msg("足りない 道具が あります:\n  " + " ".join(miss) + "\n\n入れますか？ (パスワードを 1 回 聞きます)", q=True):
            return 0
        subprocess.run(["pkexec", "apt-get", "install", "-y"] + miss)
        if any(not shutil.which(c) for c, _ in NEED):
            msg("道具を 入れられませんでした", Gtk.MessageType.ERROR)
            return 1

    d = Gtk.FileChooserDialog(title="💽 純正の Linux Mint 27 の ISO を えらんで ください", action=Gtk.FileChooserAction.OPEN)
    d.add_buttons("やめる", Gtk.ResponseType.CANCEL, "えらぶ", Gtk.ResponseType.OK)
    f = Gtk.FileFilter(); f.set_name("ISO"); f.add_pattern("*.iso"); f.add_pattern("*.ISO"); d.add_filter(f)
    d.set_default_size(760, 460)
    d.connect("show", lambda w: GLib.idle_add(lambda: (w.resize(760, 460), False)[1]))              # ノートパソコン (1366x768) に 収まる 大きさ
    dl = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD)
    if dl and os.path.isdir(dl):
        d.set_current_folder(dl)                                  # ISO は たいてい ダウンロード に ある
    r = d.run(); iso = d.get_filename(); d.destroy()
    if r != Gtk.ResponseType.OK or not iso:
        return 0
    stem = os.path.splitext(os.path.basename(iso))[0]
    out = os.path.join(os.path.dirname(iso), stem + "-mbrgpt.iso")
    if not msg("この ISO を 作ります:\n\n"
               f"  もと: {os.path.basename(iso)}\n  でき: {os.path.basename(out)}\n  場所: {os.path.dirname(iso)}\n\n"
               "  ・BIOS 機 → MBR、UEFI 機 → GPT で 入る ように なります\n"
               "  ・直すのは インストーラー だけ (中身は 純正の まま)\n"
               "  ・ISO の 約 5 倍の 空きが いります (作業の あと 消します)\n"
               "  ・15〜20 分 くらい かかります\n\n"
               "端末で 作ります。パスワードは 1 回 だけ 聞きます。", q=True):
        return 0
    os.makedirs(OFFICE, exist_ok=True)
    log = os.path.join(OFFICE, f"mbrgpt_{time.strftime('%Y%m%d_%H%M%S')}.log")
    inner = ["pkexec", "python3", "-I", os.path.abspath(__file__), "--work", iso, out, str(os.getuid()), str(os.getgid()), log]
    sh = " ".join(shlex.quote(c) for c in inner) + "; echo; read -r -p 'Enter で 閉じます ' _"
    for term in (["gnome-terminal", "--wait", "--"], ["x-terminal-emulator", "-e"]):
        if shutil.which(term[0]):
            subprocess.run(term + ["bash", "-c", sh])
            break
    else:
        msg("端末が 見つかりません", Gtk.MessageType.ERROR)
        return 1
    return 0


if __name__ == "__main__":
    if len(sys.argv) >= 7 and sys.argv[1] == "--work":
        if os.geteuid() != 0:
            print("root で 動かして ください"); sys.exit(1)
        LOG = sys.argv[6]
        sys.exit(work(sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5])))
    LOG = os.devnull
    sys.exit(gui())
