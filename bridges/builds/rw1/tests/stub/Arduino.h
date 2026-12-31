// stand-in for the Arduino core, only what the sketch of build rw1 uses; the serial ports are played by loop_main_v1.cpp
#pragma once
#include <cstdint>
#include <cstdio>
#include <cstdarg>
#include <cstring>
#include <cstdlib>
#define SERIAL_8N1 0
struct SimUsb { void begin(int) {} void printf(const char *f, ...); };
struct SimLine { void begin(int baud, int, int rx, int tx); void write(const uint8_t *p, size_t n); int available(); int read(); };
extern SimUsb Serial; extern SimLine Serial2; uint32_t millis(); void delay(uint32_t ms);
