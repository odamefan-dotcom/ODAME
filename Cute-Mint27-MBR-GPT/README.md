# Cute-Mint27-MBR-GPT

Make a Linux Mint 27 ISO that installs with **MBR on BIOS computers** and **GPT on UEFI computers**.

## Why

The Linux Mint 27 installer (live-installer) creates a **GPT** partition table on every computer, BIOS or UEFI.
Some older BIOS computers cannot boot from a GPT disk at all — the disk is simply skipped and nothing appears on the screen.

This tool takes the **official** Linux Mint 27 ISO and changes only the installer's automatic partitioning:

| Computer | Partition table | Partitions |
|---|---|---|
| BIOS | MBR (msdos) | ① EFI 513 MB (type 0xEF) ② Linux ext4, active (boot) flag |
| BIOS, disk 2 TiB or larger | GPT (as official) | BIOS boot 1 MB, EFI, Linux |
| UEFI | GPT (as official) | EFI, Linux |

Everything else stays official: the same packages, the same boot structure (BIOS / UEFI / Secure Boot / hybrid USB), the same volume name.

## What is changed

Only two files in `/usr/lib/live-installer/` inside `casper/filesystem.squashfs`:

- `partitioning.py` — chooses `msdos` instead of `gpt` on BIOS computers (unless the disk is 2 TiB or larger), creates primary partitions, sets the ESP type and the active flag.
- `installer.py` — partition numbering matches (no BIOS boot partition on an MBR disk).

Every change is marked with `# CUTE-MBR-GPT`. `md5sum.txt` and `casper/filesystem.size` are updated.

## Usage

1. Download the official Linux Mint 27 ISO.
2. Run `python3 Cute-Mint27-MBR-GPT_v0.1.1.py` (or double-click it).
3. Choose the ISO. A new ISO `<name>-mbrgpt.iso` is made in the same folder (15–20 minutes in a terminal).
4. Write it to a USB stick as usual, boot, and choose **Automatic installation**.

- Needs: `python3-gi` (GTK 3), `squashfs-tools`, `xorriso` (the tool offers to install missing ones).
- Free space: about 5 × the ISO size (removed after the work).
- The password is asked once by `pkexec`. It is never written to a file or a log.
- Log: `~/.Cute-Management-Office/Cute-Mint27-MBR-GPT/`

Manual partitioning is unchanged: the installer keeps the table that is already on the disk. If you prepare an MBR (msdos) table with GParted first, a manual install on a BIOS computer stays MBR too.

## Tested

| Computer | Result |
|---|---|
| ✅ BIOS computer | Automatic installation → **MBR** (① EFI fat32 ② ext4, boot flag) → boots |
| ✅ UEFI computer (laptop, 128 GB SSD) | Automatic installation → **GPT** (① EFI System Partition 513 MB vfat ② Linux ext4) → boots |

Both were checked on real computers. The partition tables were read directly from the disk after installation
(UEFI: protective MBR 0xEE + GPT header + backup GPT found, `label: gpt`).

## License

GPL-2.0-or-later (the same as the Linux Mint live-installer it patches). See [LICENSE](LICENSE).

This project only distributes the program. It does **not** distribute a modified Linux Mint ISO:
each user downloads the official ISO and builds their own copy. "Linux Mint" is a trademark of its owners;
this project is not affiliated with or endorsed by Linux Mint.

---

## 日本語

純正の Linux Mint 27 の ISO から、**BIOS 機は MBR・UEFI 機は GPT** で 入る ISO を 作ります。

- Mint 27 の インストーラーは、BIOS 機でも GPT で 作ります。古い BIOS は GPT の ディスクから 起動 できない ことが あります。
- 直すのは インストーラーの 2 ファイル だけ。中身も 起動の しくみも 純正の ままです。
- 使い方: ISO を えらぶ → 端末で 作る (15〜20 分) → USB に 書いて「自動インストール」。
- 実機で 確かめ ました: BIOS 機 → MBR で 起動 OK。UEFI 機 → GPT で 起動 OK。

- 決まり (ライセンス): GPL-2.0-or-later (直す 相手の live-installer と 同じ)。配るのは プログラム だけで、直した ISO は 配りません。

odameとAI-Claude君の共同制作
