# Quillpad 12.1

Quillpad 12.1 came out on 2026-02-03. It is a text editor for Linux, macOS and Windows.

## New

- The editor starts in 180 milliseconds. Version 12.0 took 640.
- Files up to 4 GB open without a delay. The old limit was 512 MB.
- Search and replace works across folders. Press Ctrl+Shift+F.
- Themes are now plain text files in the folder `themes`.

## Changed

Plugins run in a process of their own, so a broken plugin can not crash the editor. Plugins written for version 11 must be built again. The team tested the 200 most used plugins, and 187 of them work without a change.

Spell checking is off by default for files longer than 100,000 lines.

## Fixed

We fixed 64 bugs. In version 12.0 the undo history was lost when a file was saved over a slow network. Dina Kolar found the cause after two weeks. Marek Olin reported a crash with Arabic text, which is gone as well.

## Next

Version 12.2 is planned for May. It will need glibc 2.34 or newer. Quillpad 11 gets security updates until 31 December 2026.
