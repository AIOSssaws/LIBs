/* Host test: reads the stock .LIB files given on the command line. */
#include "nexus_lib.h"

#include <stdio.h>
#include <stdlib.h>

static uint8_t *slurp(const char *path, size_t *len_out) {
    FILE *f = fopen(path, "rb");
    if (!f) { perror(path); return NULL; }
    fseek(f, 0, SEEK_END);
    long n = ftell(f);
    fseek(f, 0, SEEK_SET);
    uint8_t *buf = malloc((size_t)n);
    if (fread(buf, 1, (size_t)n, f) != (size_t)n) { fclose(f); free(buf); return NULL; }
    fclose(f);
    *len_out = (size_t)n;
    return buf;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: %s FILE.LIB [FILE.LIB ...]\n", argv[0]);
        return 2;
    }
    int rc = 0;
    for (int a = 1; a < argc; a++) {
        size_t len = 0;
        uint8_t *data = slurp(argv[a], &len);
        if (!data) return 1;
        nexus_header_t hdr;
        if (!nexus_parse_header(data, &hdr)) {
            printf("%s: NOT a valid .LIB header sector\n", argv[a]);
            free(data);
            rc = 1;
            continue;
        }
        printf("%s: db=%s tables=[%s][%s][%s][%s]\n", argv[a], hdr.db_name,
               hdr.tables[0], hdr.tables[1], hdr.tables[2], hdr.tables[3]);
        nexus_picture_t pic;
        for (int blk = 0; blk * NEXUS_BLOCK < (int)len; blk++) {
            if (nexus_parse_picture(data, len, blk, &pic)) {
                printf("  picture blk%d: %s [%s] size=%u %ux%u active=%u\n",
                       blk, pic.filename, pic.format_tag, pic.size_a,
                       pic.width_a, pic.height, pic.active_flag);
            }
        }
        if (hdr.db_name[0] == 'M' && hdr.db_name[1] == 'U') { /* MUSIC */
            nexus_index8_t rec;
            const uint8_t *p = data + NEXUS_BLOCK + NEXUS_SECTOR;
            nexus_parse_index8(p, &rec);
            printf("  music first index8 @%zu: type=%u id=%u pad_zero=%d\n",
                   (size_t)(p - data), rec.type, rec.id_be, rec.pad_zero);
        }
        free(data);
    }
    return rc;
}
