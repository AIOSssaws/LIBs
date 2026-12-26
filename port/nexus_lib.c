/* nexus_lib.c -- see nexus_lib.h and docs/FORMAT.md */
#include "nexus_lib.h"

#include <string.h>

static uint16_t rd_be16(const uint8_t *p) {
    return (uint16_t)(((uint16_t)p[0] << 8) | p[1]);
}
static uint16_t rd_le16(const uint8_t *p) {
    return (uint16_t)((uint16_t)p[0] | ((uint16_t)p[1] << 8));
}
static uint32_t rd_le32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

int nexus_parse_header(const uint8_t *sector, nexus_header_t *out) {
    if (!sector || !out) return 0;
    memset(out, 0, sizeof(*out));
    out->signature_ok = (sector[510] == 0x55 && sector[511] == 0xAA);
    if (!out->signature_ok) return 0;
    size_t n = 0;
    while (n < 16 && sector[n] != 0) {
        out->db_name[n] = (char)sector[n];
        n++;
    }
    out->db_name[n] = '\0';
    if (n == 0) return 0;
    out->byte10 = sector[10];
    for (int slot = 0; slot < 4; slot++) {
        const uint8_t *p = sector + 16 + 28 * slot;
        size_t m = 0;
        while (m < 28 && p[m] != 0) {
            out->tables[slot][m] = (char)p[m];
            m++;
        }
        out->tables[slot][m] = '\0';
    }
    return 1;
}

int nexus_parse_picture(const uint8_t *data, size_t len, int block,
                        nexus_picture_t *out) {
    if (!data || !out || block < 0) return 0;
    size_t base = (size_t)block * NEXUS_BLOCK + NEXUS_SECTOR;
    if (base + 256 > len) return 0;
    const uint8_t *rec = data + base;
    if (rec[0] != 0xFF || rec[1] != 0xFE) return 0;  /* UTF-16LE BOM */
    memset(out, 0, sizeof(*out));
    /* Filename: UTF-16LE in a 148-byte field; narrow to ASCII ('?'). */
    for (size_t i = 2, o = 0; i + 1 < 148 && o < sizeof(out->filename) - 1; i += 2) {
        uint16_t ch = rd_le16(rec + i);
        if (ch == 0) break;
        out->filename[o++] = (ch < 128) ? (char)ch : '?';
        out->filename[o] = '\0';
    }
    if (out->filename[0] == '\0') return 0;
    size_t t = 0;
    while (t < 4 && rec[148 + t] != 0) {
        out->format_tag[t] = (char)rec[148 + t];
        t++;
    }
    out->format_tag[t] = '\0';
    out->field_152 = rd_le32(rec + 152);
    out->size_a = rd_le32(rec + 156);
    out->width_a = rd_le32(rec + 160);
    out->field_164_lo = rd_le16(rec + 164);
    out->field_164_hi = rd_le16(rec + 166);
    out->field_168 = rd_le32(rec + 168);
    out->height = rd_le32(rec + 172);
    out->size_b = rd_le32(rec + 176);
    out->width_b = rd_le32(rec + 180);
    out->active_flag = rd_le32(rec + 240);
    return 1;
}

int nexus_parse_index8(const uint8_t *rec, nexus_index8_t *out) {
    if (!rec || !out) return 0;
    memset(out, 0, sizeof(*out));
    out->type = rec[0];
    out->id_be = rd_be16(rec + 3);
    out->pad_zero = (rec[1] == 0 && rec[2] == 0 && rec[5] == 0 &&
                     rec[6] == 0 && rec[7] == 0);
    return 1;
}

int nexus_count_picture_records(const uint8_t *data, size_t len) {
    int count = 0;
    nexus_picture_t pic;
    for (int blk = 0; blk * NEXUS_BLOCK < (int)len; blk++) {
        if (nexus_parse_picture(data, len, blk, &pic)) count++;
    }
    return count;
}

int nexus_is_valid_lib(const uint8_t *data, size_t len) {
    nexus_header_t hdr;
    if (!data || len < NEXUS_SECTOR) return 0;
    return nexus_parse_header(data, &hdr);
}
