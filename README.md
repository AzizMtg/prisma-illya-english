# Fate/kaleid liner Prisma Illya (3DS): English patch

An unofficial English translation patch for the Japanese Nintendo 3DS game, title ID `00040000000FA700`.
The translation was made with AI (Claude) and has not been fully playtested yet.

**This repository contains no game files.** You need your own copy of the game. The patch is made from it.

## Status

| Part | State |
|---|---|
| Story (4,825 different messages) | Translated |
| Menus, cards, characters, maps, tutorial (626 texts) and labels built into the program | Translated |
| Text drawn inside images (63: title logo, screen titles, buttons, map menu, day counter, character names) | Redrawn in English |
| Voices and videos | Japanese, no subtitles |
| Full playthrough | Not done |
| Real 3DS | Not tested, only the Azahar emulator |

## Play it in English

1. Download `prisma-illya-english-patcher.html` from the Releases page and open it in your browser.
2. Choose your own decrypted copy of the game (`.3ds`, `.cci`, `.cxi` or `.cia`).
3. The page saves a zip. Unpack it where the page tells you, for Azahar or for a 3DS with Luma3DS.

The page works offline and uploads nothing. Your game file is not changed. To go back to Japanese, delete the
unpacked files.

## Build the patch yourself

You need Python 3.10 or newer with `pip install numpy pillow opencv-python`, a shell such as Git Bash, and the files of your own decrypted game.

```sh
cd tools
python extract_rom.py "<your game>.3ds" extracted
sh build.sh extracted/romfs build
python check.py extracted/romfs build
```

`build/` then holds `romfs/` and `code.ips`. Copy both into the folder for the title ID:

- **Azahar:** right-click the game, "Open Mods Location"
- **3DS with Luma3DS:** `/luma/titles/00040000000FA700/` on the SD card, with "Enable game patching" turned on

To make the patcher page for players from it, and test it with your game (needs Node.js 20 or newer):

```sh
python make_patcher.py extracted build dist/prisma-illya-english-patcher.html 0.9-beta
node patcher/test.js "<your game>.3ds" dist/prisma-illya-english-patcher.html build
```

## Correct a line

The translation is in `tools/translation/`: `story.tsv` and `menus.tsv`. Each line is a key and its English text.
The key is a hash of the original, so no Japanese text from the game is stored here. Search for the English
sentence, change it and build again. The build puts the text on the lines of the box, and ` | ` in the story forces a
line break. See [GLOSSARY.md](GLOSSARY.md) for names and terms.

## Tools

| File | Use |
|---|---|
| `extract_rom.py` | Takes the files out of your game |
| `luac52.py` | Reads and writes the game's compiled Lua scripts |
| `bcfnt.py` | Measures text with the game's font |
| `story.py`, `menus.py` | Number, check and insert the translation |
| `images.py` | Draws the English lettering into the images; add a file name at the end for a before/after picture |
| `bclim.py` | Reads and writes the game's image files |
| `patch_engine.py`, `patch_code.py` | Small changes that English text needs |
| `check.py` | Checks a finished patch against the original |
| `make_patcher.py`, `patcher/` | Make and test the one-page patcher for players |
| `play.py`, `play.ps1` | Send keys to Azahar and take screenshots (Windows) |

The lettering uses M PLUS Rounded 1c (SIL Open Font License, see `tools/fonts/OFL.txt`).

## Licence and fan work notice

This is an unofficial fan project. It is not connected to or approved by the owners of the game or of
Fate/kaleid liner Prisma Illya, and it claims no rights in them. What this project added is under the
[MIT License](LICENSE). That licence can't give permission for the original game or its story: see [NOTICE.md](NOTICE.md).
