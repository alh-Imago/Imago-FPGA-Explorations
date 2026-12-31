// stand-in for the Arduino core, only what the sketch of build rw4 uses; the serial ports are played by both_main_v1.cpp
#pragma once
#include <cstdint>
#include <cstdio>
#include <cstdarg>
#include <cstring>
#include <cstdlib>
#define SERIAL_8N1 0
struct SimUsb { void begin(int) {} void printf(const char *f, ...); };
struct SimLine { void begin(int baud, int, int rx, int tx); void write(const uint8_t *p, size_t n); int available(); int read(); void flush(); void setTxBufferSize(int) {} };
extern SimUsb Serial; extern SimLine Serial1, Serial2; uint32_t millis(); void delay(uint32_t ms);
#define HIGH 1
#define LOW 0
#define OUTPUT 1
void pinMode(int p, int m); void digitalWrite(int p, int v); void delayMicroseconds(uint32_t us);
