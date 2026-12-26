/*
 * nexus_lib.h -- portable C core of the Nexus OS library engine.
 *
 * Parses Conrain media-player .LIB database files (see docs/FORMAT.md)
 * on any host or embedded target.  No heap, no endianness assumptions:
 * multi-byte fields are assembled byte by byte.
 */
#ifndef NEXUS_LIB_H
#define NEXUS_LIB_H

#include <stddef.h>
#include <stdint.h>

#define NEXUS_SECTOR 512
#define NEXUS_BLOCK 65536

/* Header sector (512 bytes) at the start of block 0 (and block 1). */
typedef struct {
    char db_name[17];        /* e.g. "MUSIC"                        */
    uint8_t byte10;          /* observed 0x01 in all stock headers  */
    char tables[4][29];      /* ALLSONG/ALBUM/ARTIST/GENRE slots    */
    int signature_ok;        /* 0x55AA at +510                      */
} nexus_header_t;

/* Returns 1 if the sector is a valid .LIB header sector. */
int nexus_parse_header(const uint8_t *sector, nexus_header_t *out);

/* PICTURE filename record at block*65536 + 512. */
typedef struct {
    char filename[75];       /* UTF-16LE name narrowed to ASCII     */
    char format_tag[5];      /* e.g. "JPG"                          */
    uint32_t field_152;
    uint32_t size_a;         /* file size field (of 2 copies)       */
    uint32_t width_a;
    uint16_t field_164_lo;
    uint16_t field_164_hi;
    uint32_t field_168;
    uint32_t height;
    uint32_t size_b;
    uint32_t width_b;
    uint32_t active_flag;    /* offset +240, observed 1 = indexed   */
} nexus_picture_t;

/* Returns 1 if a picture record exists at that block offset. */
int nexus_parse_picture(const uint8_t *data, size_t len, int block,
                        nexus_picture_t *out);

/* MUSIC/AUDIBLE 8-byte index record: {u8 type, u16 pad, u16 BE id, u24 pad}. */
typedef struct {
    uint8_t type;
    uint16_t id_be;          /* big-endian id at +3 (1001, 2002, ...) */
    int pad_zero;            /* 1 when bytes 1,2,5,6,7 are all zero   */
} nexus_index8_t;

int nexus_parse_index8(const uint8_t *rec, nexus_index8_t *out);

/* Whole-buffer scan helpers (host-side convenience wrappers). */
int nexus_count_picture_records(const uint8_t *data, size_t len);
int nexus_is_valid_lib(const uint8_t *data, size_t len);

#endif /* NEXUS_LIB_H */
