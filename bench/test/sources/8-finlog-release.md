# Finlog 4.2.0

Released on 2025-09-16. Finlog is a dive log for the command line. It needs Python 3.11 or newer.

## What changed

- Importing 10,000 dives takes 3.1 seconds. Version 4.1.3 needed 9.8 seconds for the same file.
- The program uses 160 MB of memory at most, down from 410 MB.
- `finlog export` can write GPX files. CSV and UDDF work as before.
- The option `--fast` is gone. It did nothing since version 3.0.
- The default page size is 50 dives. It was 20.

## Bugs

This release closes 37 issues. The most serious one was number 812: dives that started before midnight and ended after it were counted twice. Thanks to Yara Lindt, who found it, and to Piotr Savas, who wrote the test.

## Before you update

The database gets a new format, version 9. Finlog 4.1 can not read it. The program makes a copy of the old file, which needs as much space as the file itself. The next version, 4.3, is planned for January 2026. It will drop support for Windows 10.
