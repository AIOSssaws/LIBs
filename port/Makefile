CC ?= cc
CFLAGS ?= -std=c11 -Wall -Wextra -O2

test_port: test_port.c nexus_lib.c nexus_lib.h
	$(CC) $(CFLAGS) -o $@ test_port.c nexus_lib.c

test: test_port
	./test_port ../MUSIC.LIB ../PICTURE.LIB ../AUDIBLE.LIB

clean:
	rm -f test_port *.o

.PHONY: test clean
