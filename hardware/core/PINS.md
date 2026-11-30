# Core card: the 67 contacts

Made by `hardware/tools/core/pinlist.py` from `circuit.py`. Do not edit by hand.

"Dir" is seen from the card. Odd contacts are on the card's top face (away from the face board), even ones
underneath. Contact n sits 20.5 - n/4 mm from the long edge by contact 75.

Four ground contacts, 7, 11, 15, 19, are ground on the face board only: the card does not join them to anything,
so the face board must. They lie between the audio contacts and screen them from each other.

## Short part (contacts 1 to 23): analogue audio on top, quiet lines underneath

| Contact | Face | Name | Dir | Level, peak current | Chip | Its pin | Notes |
|---|---|---|---|---|---|---|---|
| 1 | top | GND | | | | | |
| 2 | under | GND | | | | | |
| 3 | top | GND | | | | | |
| 4 | under | GND | | | | | |
| 5 | top | LINE_IN_L | in | 1 V rms | P4 | codec LIN1 | Ground on both sides |
| 6 | under | SPARE | both | 0 to 3.3 V | RP2350 | GPIO26 | The one free pin. Can read an analogue level |
| 7 | top | GND | | | | | **Ground on the face board only.** Not joined on the card: the face board must ground it |
| 8 | under | ADC_IN | in | 0 to 3.3 V | RP2350 | GPIO27 | Battery level, later |
| 9 | top | LINE_IN_R | in | 1 V rms | P4 | codec RIN1 | Ground on both sides |
| 10 | under | KEY_INT | in | 3.3 V | RP2350 | GPIO18 | The key expander pulls it low. 10k pull-up on the card |
| 11 | top | GND | | | | | **Ground on the face board only.** Not joined on the card: the face board must ground it |
| 12 | under | ENC_B | in | 3.3 V | RP2350 | GPIO17 |  |
| 13 | top | HP_DETECT | in | 3.3 V | P4 | GPIO46 | The jack's tip switch. Filter and pull-up on the card |
| 14 | under | ENC_A | in | 3.3 V | RP2350 | GPIO16 |  |
| 15 | top | GND | | | | | **Ground on the face board only.** Not joined on the card: the face board must ground it |
| 16 | under | RESET | in | 3.3 V | RP2350 | RUN | RESET: a button to ground. Also the screen's reset |
| 17 | top | HP_OUT_L | out | 1 V rms, 90 mA into 16 ohm | P4 | codec LOUT1 | After the 100 uF capacitor and 22 ohm on the card |
| 18 | under | SWDIO | both | 3.3 V | RP2350 | SWDIO | Debug. Bench use |
| 19 | top | GND | | | | | **Ground on the face board only.** Not joined on the card: the face board must ground it |
| 20 | under | SWCLK | in | 3.3 V | RP2350 | SWCLK | Debug. Bench use |
| 21 | top | HP_OUT_R | out | 1 V rms, 90 mA | P4 | codec ROUT1 |  |
| 22 | under | BOOT | in | 3.3 V | RP2350 | BOOTSEL (QSPI_SS) | A button to ground: the RP2350's USB loader |
| 23 | top | GND | | | | | |

## Long part, by the key (32 to 39): the speaker, and 5 V for the audio

| Contact | Face | Name | Dir | Level, peak current | Chip | Its pin | Notes |
|---|---|---|---|---|---|---|---|
| 32 | under | SPK_N | out | as SPK_P | P4 | amp |  |
| 33 | top | SPK_N | out | as SPK_P | P4 | amp |  |
| 34 | under | SPK_P | out | 5 V switching, 0.6 A peak over two contacts | P4 | amp | After the bead on the card |
| 35 | top | SPK_P | out | 5 V switching, 0.6 A peak over two contacts | P4 | amp | After the bead on the card |
| 36 | under | 5V_AUDIO | power in | 4.5 to 5.25 V, 0.6 A peak over two contacts |  |  | 5 V for the amp and the codec's regulator only. On the face board: join it to 5 V at the USB socket, not at the card |
| 37 | top | 5V_AUDIO | power in | 4.5 to 5.25 V, 0.6 A peak over two contacts |  |  | 5 V for the amp and the codec's regulator only. On the face board: join it to 5 V at the USB socket, not at the card |
| 38 | under | GND | | | | | |
| 39 | top | GND | | | | | |

## Long part, middle (40 to 67): digital. Screen bus and I2C on top; LEDs, USB, serial and the card underneath

| Contact | Face | Name | Dir | Level, peak current | Chip | Its pin | Notes |
|---|---|---|---|---|---|---|---|
| 40 | under | LED_DATA | out | 3.3 V | RP2350 | GPIO14 | Level shifter and 10k pull-down on the face board |
| 41 | top | I2C_SCL | out | 3.3 V | RP2350 | GPIO13 | The face board's own bus (key expander at 0x20). 4.7k pull-ups on the card |
| 42 | under | LCD_BL | out | 3.3 V | RP2350 | GPIO15 | Backlight brightness |
| 43 | top | I2C_SDA | both | 3.3 V | RP2350 | GPIO12 |  |
| 44 | under | USB_DM | both | USB | RP2350 | USB D- | 27 ohm on the card |
| 45 | top | LCD_CS | out | 3.3 V | RP2350 | GPIO11 | 10k pull-up on the card |
| 46 | under | USB_DP | both | USB | RP2350 | USB D+ |  |
| 47 | top | LCD_DC | out | 3.3 V | RP2350 | GPIO10 |  |
| 48 | under | UART_RX | in | 3.3 V | RP2350 | GPIO29 | Spare serial pair (MIDI one day) |
| 49 | top | LCD_WR | out | 3.3 V | RP2350 | GPIO9 | 22 ohm in series on the card |
| 50 | under | UART_TX | out | 3.3 V | RP2350 | GPIO28 |  |
| 51 | top | LCD_TE | in | 3.3 V | RP2350 | GPIO8 |  |
| 52 | under | SD_CMD | both | 3.3 V | P4 | GPIO44 | 47k pull-up and a series resistor place (0 ohm) on the FACE board, at the socket |
| 53 | top | LCD_D7 | out | 3.3 V | RP2350 | GPIO7 | 22 ohm in series on the card |
| 54 | under | GND | | | | | |
| 55 | top | LCD_D6 | out | 3.3 V | RP2350 | GPIO6 | 22 ohm in series on the card |
| 56 | under | SD_CLK | out | 3.3 V | P4 | GPIO43 | 33 ohm on the card. Ground on both sides |
| 57 | top | LCD_D5 | out | 3.3 V | RP2350 | GPIO5 | 22 ohm in series on the card |
| 58 | under | GND | | | | | |
| 59 | top | LCD_D4 | out | 3.3 V | RP2350 | GPIO4 | 22 ohm in series on the card |
| 60 | under | SD_D3 | both | 3.3 V | P4 | GPIO42 | 47k pull-up and a series resistor place (0 ohm) on the FACE board, at the socket |
| 61 | top | LCD_D3 | out | 3.3 V | RP2350 | GPIO3 | 22 ohm in series on the card |
| 62 | under | SD_D2 | both | 3.3 V | P4 | GPIO41 | 47k pull-up and a series resistor place (0 ohm) on the FACE board, at the socket |
| 63 | top | LCD_D2 | out | 3.3 V | RP2350 | GPIO2 | 22 ohm in series on the card |
| 64 | under | SD_D1 | both | 3.3 V | P4 | GPIO40 | 47k pull-up and a series resistor place (0 ohm) on the FACE board, at the socket |
| 65 | top | LCD_D1 | out | 3.3 V | RP2350 | GPIO1 | 22 ohm in series on the card |
| 66 | under | SD_D0 | both | 3.3 V | P4 | GPIO39 | 47k pull-up and a series resistor place (0 ohm) on the FACE board, at the socket |
| 67 | top | LCD_D0 | out | 3.3 V | RP2350 | GPIO0 | 22 ohm in series on the card |

## Long part, far end (68 to 75): power for the logic

| Contact | Face | Name | Dir | Level, peak current | Chip | Its pin | Notes |
|---|---|---|---|---|---|---|---|
| 68 | under | 3V3_OUT | power out | 3.3 V, 0.3 A over two contacts |  |  | For the screen, the card socket, the expander |
| 69 | top | 3V3_OUT | power out | 3.3 V, 0.3 A over two contacts |  |  | For the screen, the card socket, the expander |
| 70 | under | GND | | | | | |
| 71 | top | GND | | | | | |
| 72 | under | 5V_IN | power in | 4.5 to 5.25 V, 1 A over two contacts |  |  | 5 V for the logic |
| 73 | top | 5V_IN | power in | 4.5 to 5.25 V, 1 A over two contacts |  |  | 5 V for the logic |
| 74 | under | GND | | | | | |
| 75 | top | GND | | | | | |

Count: 44 signals, 6 power, 17 ground.
