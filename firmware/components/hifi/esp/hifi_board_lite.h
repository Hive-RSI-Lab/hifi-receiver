/*
 * lite-main's pins and parts, from boards/lite/README.md (the board's own
 * pin map; agreed with its designer). Squeezelite-esp32 owns the codec's
 * I2S, the buttons, IR and the LED through the Kconfig defaults in
 * firmware/patches; this component owns the power path and the amp.
 */
#pragma once

#define HIFI_MODEL "hifi-lite"
#define HIFI_BOARD "lite-main"
#define HIFI_ZONES 1
#define HIFI_FW_VERSION "0.1.0"
#define HIFI_UPSTREAM "squeezelite-esp32 master-v4.3 ee1720c"

#define PIN_PD_PG 4      /* CH224A PG, open drain, low = contract good */
#define PIN_PVDD_EN 18   /* high closes the PVDD switch (ANDed with PG in hardware) */
#define PIN_AMP_SDZ 21   /* TPA3118 SDZ through R54 10k, high = run */
#define PIN_AMP_FAULTZ 23 /* TPA3118 FAULTZ, open drain, low = fault */
/* the volume buttons, low = held (squeezelite's buttons own them: the
 * Kconfig default in patch 0001; read here only for the − + combo) */
#define PIN_BTN_VOLUP 13
#define PIN_BTN_VOLDN 36
/* The ESP32's I2S outputs (squeezelite sets them up from DAC_CONFIG): only named
 * here to slow their edges, see hifi_bsp_init */
#define PIN_I2S_BCLK 27
#define PIN_I2S_LRCK 25
#define PIN_I2S_DOUT 26
#define ADC_VBUS ADC1_CHANNEL_6 /* GPIO34, VBUS / 11 (100k over 10k) */
#define VBUS_DIVIDER 11.0f
#define ADC_PVDD ADC1_CHANNEL_3 /* GPIO39 (SENSOR_VN), PVDD_SENSE: PVDD / 11 (R17 100k over R18 10k) */
#define PVDD_DIVIDER 11.0f
/* what a LAN page's cfg-hw-* setting may not point squeezelite at (L8,
 * hifi_gate.h): the power path, the amp and the two sense inputs. The codec's
 * I2S and I2C pins stay allowed: the UI's DAC form sends them back. */
#define HIFI_LAN_RESERVED_PINS                                                                          \
	(1ULL << PIN_PD_PG | 1ULL << PIN_PVDD_EN | 1ULL << PIN_AMP_SDZ | 1ULL << PIN_AMP_FAULTZ | 1ULL << 34 | \
	 1ULL << 39)

#define I2C_PORT 0       /* shared with squeezelite's codec driver */
#define I2C_SDA 33
#define I2C_SCL 32
#define ES8388_ADDR 0x10

/* ES8388 registers this component touches (datasheet rev 5.0) */
#define ES8388_ADCPOWER 0x03 /* bit7/6 power down the analog inputs */
#define ES8388_DACPOWER 0x04 /* bits 5..2: LOUT1 ROUT1 LOUT2 ROUT2 on */
#define ES8388_DACCONTROL3 0x19  /* bit2 mutes the DAC (soft ramp: squeezelite's controlset sets bit5) */
#define ES8388_DAC_MUTE 0x04
#define ES8388_DACCONTROL17 0x27 /* left mixer: bit7 DAC, bit6 LIN, bits5:3 LIN gain */
#define ES8388_DACCONTROL20 0x2A /* right mixer, same layout */
#define ES8388_LOUT1VOL 0x2E /* speaker amp L: same scale as LOUT2 */
#define ES8388_ROUT1VOL 0x2F
/* the speaker outputs' highest code: 27 = -4.5 dB. The first-spin board review
 * (task 261029-020622, docs/review-2/firmware-requirements.md) caps LOUT1/ROUT1
 * at -4.5 dB and the line-in bypass at -3 dB: 0 dB overdrives the amp */
#define ES8388_OUT1_FULL 27
#define ES8388_MIX_LIN_M3DB 0x18 /* DACCONTROL17/20 bits 5:3 = 011: LIN at -3 dB */
#define ES8388_LOUT2VOL 0x30 /* sub out L: 0 = -45 dB, 30 = 0 dB, 33 = +4.5 dB */
#define ES8388_ROUT2VOL 0x31

#define TONE_RATE 48000

/* what this board's firmware does besides the shared parts */
#define HIFI_HAS_CHANNEL 1 /* left/right/mono (core/hifi_chan.h) */
#define HIFI_HAS_SUB_HIGH 1 /* the sub outs' ceiling moves from -9 to -6 dB on request (board_lite.c) */
#define HIFI_HAS_BOOST 1   /* Boost and a heat cap above the default (hifi_boost.c, hifi_gov.c) */
#define HIFI_HAS_CAPTURE 1 /* the ES8388's ADC: line in and the loopback taps */

/* ES8388 ADC, for the captures (docs/remote.md). Values from the datasheet;
 * checked on Lite 2 (2026-11-17): with CHIPPOWER below, a -6 dBFS tone reads
 * about 0.13 fs on each loopback tap and the floor about 0.0002 fs. */
#define ES8388_ADCCONTROL1 0x09  /* PGA gain, 0 = 0 dB */
#define ES8388_ADCCONTROL2 0x0A  /* bits 7:6 LINSEL, 5:4 RINSEL: 00 = input 1, 01 = input 2 */
#define ES8388_ADCCONTROL4 0x0C  /* I2S, 16 bit */
#define ES8388_ADCCONTROL5 0x0D  /* MCLK/LRCK 256 */
#define ES8388_ADCCONTROL8 0x10  /* left ADC digital volume, 0 = 0 dB */
#define ES8388_ADCCONTROL9 0x11
#define ES8388_ADCCONTROL10 0x12 /* bits 7:6 ALC: 00 = off */
#define ES8388_ADCPOWER_CAPTURE 0x08 /* inputs and ADCs on, mic bias off */
/* CHIPPOWER: bits 7/5/3/1 hold the ADC's digital part, state machine, DLL
 * and Vref down, bits 6/4/2/0 the DAC's. squeezelite's init leaves 0xAA
 * (ADC down, DAC up), so a capture powers the ADC up and puts the value back. */
#define ES8388_CHIPPOWER 0x02
#define ES8388_CHIPPOWER_ADC_DOWN 0xAA
#define ES8388_CHIPPOWER_ADC_RESET 0xA0 /* digital part and state machine held, DLL and Vref up */

/* The loopback taps: each speaker's + leg through 100k over 10k into LIN2/RIN2.
 * The board the review-2 ECO built (and every one since) has them: R66-R69,
 * C81-C84. "hifi_taps"=0 in NVS turns them off for a board without. */
#ifndef HIFI_HAS_TAPS
#define HIFI_HAS_TAPS 1
#endif
/* 100k over 10k, loaded by the ES8388's LIN2/RIN2 input: 0.0625 of the
 * speaker leg (firmware requirement L6, review-2 AUDIO-13) */
#define TAP_DIVIDER 16.0f
#define ADC_FS_PEAK_V 1.27f    /* ES8388 ADC full scale at 0 dB PGA, about 0.9 Vrms: calibrate at bring-up */
#define LINE_DIVIDER 2.5f      /* the line in's 15k over 10k (R30/R31, review-2 AUDIO-7) */
