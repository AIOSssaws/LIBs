# port/ — Nexus OS C core

`nexus_lib.c/.h` is the portable C implementation of the Conrain
`.LIB` parser (header sectors, PICTURE filename records, MUSIC /
AUDIBLE 8-byte index records), written for the future on-device port
(see `../docs/HARDWARE.md`). It has no dependencies beyond the C
standard library, assumes no host endianness, and allocates no heap.

## Host test

```sh
make -C port test     # builds test_port and runs it on ../*.LIB
```

Expected output includes:

```
../MUSIC.LIB: db=MUSIC tables=[ALLSONG][ALBUM][ARTIST][GENRE]
  music first index8 @66048: type=1 id=3003 pad_zero=1
../PICTURE.LIB: db=PICTURE tables=[ALLFILE][][][]
  picture blk0: www.YTS.LT.jpg [JPG] size=15613 128x992 active=1
  picture blk1: Jason_and_Lucia_Robbery_po [JPG] size=78 160x640 active=1
```

## On-device integration notes

* Feed the parser from the SDK's file API (sector reads of 512 B are
  enough for headers; picture records need bytes 512–768 of a block).
* `nexus_parse_picture()` narrows UTF-16LE filenames to ASCII ('?');
  a device UI with a CJK font should keep the raw UTF-16LE instead.
* Anything marked *unknown semantics* in `../docs/FORMAT.md` is
  returned raw here on purpose — decide meanings only once a populated
  library from a real card is available to diff against.
