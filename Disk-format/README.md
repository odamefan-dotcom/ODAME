# Disk-format

Format a USB stick or disk on Linux Mint / Ubuntu. One `.py` file with a GTK screen.
The last confirmation asks for your login password, and nothing is written before that.

USB や ディスクを フォーマット する 道具です。最後の 確認は ログインの パスワードです。

## Use

```bash
python3 Disk-format_Ver21.1.1.py
```

```bash
python3 Disk-format_Ver21.1.1.py --device /dev/sdX
```

```bash
python3 Disk-format_Ver21.1.1.py --make-launcher
```

Settings: `~/.Cute-Management-Office/Disk-format/`
Needs: python3-gi, gir1.2-gtk-3.0, zenity.

Formatting erases everything on the chosen disk.

---
odame × AI-Claude · GPL-2.0
