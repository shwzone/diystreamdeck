CFLAGS = -std=c11 -Wall -Wextra -Werror -g -fsanitize=address,undefined -Icore
CORE = core/protocol.c core/device.c core/protocol.h core/device.h

all: test build/deck_host

test: build/test_core
	./build/test_core

build/test_core: tests/test_core.c $(CORE)
	mkdir -p build
	$(CC) $(CFLAGS) $(filter %.c,$^) -o $@

build/deck_host: host/main.c $(CORE)
	mkdir -p build
	$(CC) $(CFLAGS) $(filter %.c,$^) -o $@

.PHONY: all test
