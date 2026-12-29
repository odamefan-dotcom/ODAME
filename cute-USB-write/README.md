# cute-USB-write

Make a bootable USB stick from an ISO or img file, on Linux Mint / Ubuntu.
Portable: no install. Put the `.py` anywhere and run it. Pure Python and GTK.

ISO や img から 起動 できる USB を 作る 道具です。インストール いらずで 動きます。

## Use

```bash
python3 cute-USB-write_V85.1.1.py
```

Settings and logs: `~/.Cute-Management-Office/`
Needs: python3-gi, gir1.2-gtk-3.0 (offered to install if missing).

Writing erases the chosen USB stick.

Optional: if the environment variable `CLAUDE_API_KEY` is set, an unexpected error message and the nearby
program lines are sent to the Anthropic API to get a plain explanation. Without the key nothing is sent.

---
odame × AI-Claude · GPL-2.0
