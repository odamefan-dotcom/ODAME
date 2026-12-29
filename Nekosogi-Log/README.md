# 完全根こそぎログ (Nekosogi-Log)

Read-only inspection tool. It looks deep inside ISO files, disks, archives and `.deb` packages
and writes detailed logs (`.log` and `.html`). One `.py` file, pure Python and GTK.

ISO・ディスク・圧縮ファイル・.deb を 読む だけで 調べて、くわしい ログを 残す 道具です。

## Use

```bash
python3 完全根こそぎログ_V4.0.3.py
```

Safety:

- Whole physical disks are never mounted automatically as an extract target.
- Output goes to the folder you choose. Existing files are not overwritten.
- `sudo` is used only for the mounts that need it.
- Extracted files belong to you, not root.

Needs: python3-gi, gir1.2-gtk-3.0.

---
odame × AI-Claude · GPL-2.0
