#!/usr/bin/env python3
"""The listing post (esp/hifi_net.c) takes no stack from internal RAM, and
writes no flash (run by make -C firmware/test). A source check: a 6 KB internal
stack per post halved a Bluetooth build's free internal RAM every five minutes,
and IDF asserts on a flash write from a PSRAM stack."""
import os
import re
import sys

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "components", "hifi", "esp", "hifi_net.c")
fails = []
with open(SRC, encoding="utf-8") as f:
    text = f.read()
text = re.sub(r"/\*.*?\*/|//[^\n]*", " ", text, flags=re.S)
find = text[text.index("#define FIND_EVERY_MS"):]


def check(cond, what):
    if not cond:
        fails.append(what)


check(not re.search(r"\bxTaskCreate(PinnedToCore)?\s*\(", find), "the find task's stack comes from internal RAM")
check(re.search(r"\*stack = heap_caps_malloc\(FIND_STACK, MALLOC_CAP_SPIRAM\b", find), "the find task's stack isn't asked for in PSRAM")
check(re.search(r"xTaskCreateStatic\(find_main,[^;]*\bstack, tcb\)", find), "find_main doesn't run on that stack")
m = re.search(r"\b(nvs_\w+|config_set_\w+|config_alloc_get_default|esp_ota_\w+|esp_partition_(?:write|erase)\w*|spi_flash_\w+)\s*\(", find)
check(not m, "%s() in the find code: no flash from a PSRAM stack" % (m and m.group(1)))

for f in fails:
    print("test_find_stack: " + f, file=sys.stderr)
print("test_find_stack: %s" % ("ok" if not fails else "%d failed" % len(fails)))
sys.exit(1 if fails else 0)
