CFLAGS = -std=c11 -Wall -Wextra -Werror -g -fsanitize=address,undefined -Icore

test: build/test_core
	./build/test_core

build/test_core: tests/test_core.c core/protocol.c core/device.c core/protocol.h core/device.h
	mkdir -p build
	$(CC) $(CFLAGS) tests/test_core.c core/protocol.c core/device.c -o $@

.PHONY: test
