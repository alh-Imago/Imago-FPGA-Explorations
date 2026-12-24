#!/bin/sh
# stub_arduino_test_v1.sh (build wfsens5): compiles the ESP32 sketch on the PC with a tiny stand-in for Arduino.h, runs it for 40 frames and compares its bytes with the Python version of the same frame rule (esp_frame in card/wfmb_bridge_v1.py). Run from the build folder: sh esp32/stub_arduino_test_v1.sh
set -e
D=$(mktemp -d); H=$(cd "$(dirname "$0")" && pwd)
cat > $D/Arduino.h <<'EOT'
#pragma once
#include <stdint.h>
#include <stdio.h>
#include <stddef.h>
struct SerialStub { void begin(int) {} void write(const uint8_t *p, size_t n) { for (size_t i = 0; i < n; i++) printf("%02x", p[i]); printf("\n"); } void flush() {} } Serial;
static void delay(unsigned) {}
EOT
cat > $D/main.cpp <<EOT
#include "Arduino.h"
#include "$H/modbus_fake_sensor_v1/modbus_fake_sensor_v1.ino"
int main() { setup(); for (int i = 0; i < 40; i++) loop(); return 0; }
EOT
g++ -I$D -o $D/stub $D/main.cpp
$D/stub > $D/sketch_out.txt
python3 -I - "$H/../card" "$D/sketch_out.txt" <<'EOT'
import sys; sys.path.insert(0, sys.argv[1]); import wfmb_bridge_v1 as B
got = open(sys.argv[2]).read().split(); want = [B.esp_frame(n).hex() for n in range(40)]
d = sum(1 for a, b in zip(got, want) if a != b) + abs(len(got) - len(want))
print('sketch (compiled with a stub) vs Python frame rule: %d frames, %d differences' % (len(want), d)); sys.exit(1 if d else 0)
EOT
rm -rf $D
