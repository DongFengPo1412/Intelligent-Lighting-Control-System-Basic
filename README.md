# Intelligent Lighting Control System — Basic

A lighting interaction prototype using ASRPRO offline speech, a 16×16 WS2812B matrix, and HM-10 Bluetooth.

[简体中文](README_ZH.md) · **English** · [日本語](README_JA.md)

**Explore:** [Features and source](docs/technical-notes.en.md#source-map) · [Graphics and algorithms](docs/technical-notes.en.md#graphics) · [Implementation scope](docs/technical-notes.en.md#implementation-status) · [Setup and operation](docs/setup.en.md)

Developed for UESTC's introductory comprehensive curriculum design course, Basic explores preset speech commands, lighting and facial patterns, music clips accompanied by random light effects, and a phone-controlled Snake game on a shared LED platform. Development combines Tianwen Block configuration with C/C++ application programming.

This is the first stage of **Basic → Mid → Pro**. Basic establishes offline commands, matrix display, and serial interaction. See [Mid](https://github.com/DongFengPo1412/Intelligent-Lighting-Control-System-Mid) and [Pro](https://github.com/DongFengPo1412/Intelligent-Lighting-Control-System-Pro) for later stages.

![Basic physical interaction clip](docs/images/demo_hardware_live_interaction.gif)

[Watch the course demonstration](https://www.bilibili.com/video/BV1Y5N4zxEPX). The repository preserves development projects for individual features. See [version scope](docs/technical-notes.en.md#implementation-status) for each file's coverage and its relation to the demonstration.

## Hardware and interaction paths

The prototype uses an ASRPRO v2.0 board, microphone, and external speaker. Four 8×8 WS2812B panels form a 16×16 matrix with 256 LEDs. An HM-10 communicates with the controller over UART, and phone buttons in Blinker send control characters.

Power comes from a computer USB port. Electronics sit inside a purchased wooden storage box, with the panels beneath a transparent lid and a cutout for the USB cable. Module supplies, signal levels, and connections are covered in the [setup guide](docs/setup.en.md#hardware).

```mermaid
flowchart LR
    Voice[Preset speech commands] --> ASR[ASRPRO recognition events]
    ASR --> Effects[Lighting and expressions]
    Phone[Phone Blinker app] --> BLE[HM-10 UART bridge]
    BLE --> Game[Snake controls]
    Effects --> Matrix[16x16 WS2812B matrix]
    Game --> Matrix
    ASR --> Audio[Preset reply audio and speaker]
```

The diagram summarizes feature inputs and outputs; it does not assert that all archived programs are merged or concurrent. Speech operates offline on the device and does not require a phone connection. Bluetooth pairing is required for the phone-control path.

## Features and implementation

| Feature | Implementation | Evidence |
| :--- | :--- | :--- |
| **Offline speech** | Configure wake words, commands, and fixed replies, then generate resources, build, and flash to dispatch events. | Vocabulary and `ASR_CODE` in the projects; no runtime LLM connection. |
| **Voice-controlled lighting** | Graphical blocks bind red/green/blue, rainbow, breathing, and flowing effects supplied by the SDK. | `功能二.hd` and `功能2.hd`. |
| **Music with random lights** | A preset reply plays a fixed clip. The speech callback toggles the bars. A separate task draws them using Snake’s four-panel mapping. | `功能三.hd` draws random heights and colors independently of the audio. |
| **Expressions and pixel art** | Custom binary patterns, frame sequences, and RGB data provide smiles, crying, four-color expression cycles, and a pixel character. | `最终版本.hd`; the RGB character is a static image. |
| **Bluetooth Snake** | `E` starts; `W/S/A/D` change direction. Includes boundary wrapping, food exclusion, collision, and scoring. | `贪吃蛇.hd`; the archived version prints scores to serial. |

The team also recalls voice-start and numeric scores on the LED matrix during the demonstration. Those paths have not been located in the archived game code; reproducing them requires the demonstration version. [Feature/version mapping](docs/technical-notes.en.md#source-map)

## Engineering design

- **Configuration and application work:** Tianwen Block/the SDK provide speech resources and standard effects. Team application work includes event binding, expression bitmaps, game logic, and serial interaction.
- **Compact graphics:** monochrome frames use sixteen row masks (32 bytes) and linear indexing. RGB frames use three 16×16 planes (768 bytes) and share Snake’s four-panel 8×8 block mapping.
- **Separate input and game updates:** Snake uses UART reception and game-update tasks, with 2 ms and 300 ms loop delays respectively. Input reception need not wait for each game update; this does not establish a measured 2 ms end-to-end response.
- **Visible state feedback:** expression changes, distinct head/body/food colors, three red flashes after self-collision, and scoring make interaction state visible.

[Algorithms, equations, and tradeoffs](docs/technical-notes.en.md#graphics) · [Game and serial logic](docs/technical-notes.en.md#game)

## Physical examples and validation scope

| Lighting photograph | Matrix expression photograph |
| :---: | :---: |
| ![Rainbow lighting in the wooden enclosure](docs/images/demo_hardware_wood_case.jpg) | ![Physical matrix expression](docs/images/demo_led_matrix_smile_face.jpg) |

The project completed a course demonstration, with the team reporting stable operation during normal presentation. No controlled recognition, latency, range, current, or endurance benchmark was recorded, so no such numerical performance is claimed.

Basic uses preset vocabulary/replies, brightness values fixed in the programs, short-range Bluetooth, and random effects without audio analysis. For timing and indexing fixes, panel layouts and remaining hardware checks, see the [technical notes](docs/technical-notes.en.md#implementation-status).

## Quick start

1. Install Tianwen Block with ASRPRO support and the matching USB serial driver.
2. Choose a [feature project](docs/setup.en.md#programs) and check LED count, pins, vocabulary, and serial settings.
3. Generate or prepare voice resources, build, and flash for the actual board. Supply the reply audio separately for the music demonstration.
4. Follow the [per-program instructions](docs/setup.en.md#operation), reviewing that version's known issues before building.

## Team, development, and license

This page describes a team course project. **Chaoran Liu / 刘超然** maintains the repository. The member list and module responsibilities await confirmation; no module is currently attributed as an individual's sole work.

Next documentation/engineering steps are to recover the combined demonstration version, establish mode exit and score-display paths, resolve archived code issues, and add test records. Fixed commands and simulated music effects provide the problem context for later interaction and audio-processing work.

[Technical notes](docs/technical-notes.en.md) · [Setup and operation](docs/setup.en.md) · [Mid](https://github.com/DongFengPo1412/Intelligent-Lighting-Control-System-Mid) · [Pro](https://github.com/DongFengPo1412/Intelligent-Lighting-Control-System-Pro)

Application code in this repository is under the [MIT License](LICENSE). Tianwen Block, the ASRPRO SDK, third-party hardware documents, and audio/image resources retain their respective licensing terms.

## Maintenance and validation

The 2026-10 revision uses `uint16_t` frame delays in the main C++ and expression .hd files, and zero-based RGB indexing with the original four-panel order. Snake uses bounded free-cell enumeration, ends with serial scoring on a full board, and never appends at array index 256. UART only publishes atomic start/latest-direction requests; the game task owns state and rejects reversal relative to the last committed direction once per tick. This is a latest-value slot, not a command FIFO.

In the separate 64-LED demo, the UART and voice tasks use the same FreeRTOS mutex from brightness selection through frame transmission. Each command updates one complete frame.

If task creation fails, Snake and the Bluetooth lighting demo remove any app task already started and print `Task startup failed` over UART. In the music demo, a steady red first pixel indicates that the display task failed to start.

35 offline cases exercise the extracted `.hd` functions in Clang/WebAssembly. They cover all 256 Snake and music-bar coordinates, RGB bounds, full-board growth, rapid turns, `EW` on the first step, frame-boundary start/stop, separate and concatenated lamp commands, malformed bursts, frame locking and lock failures with a mock mutex, and task startup failures in all three programs. The tests also compile the frame-delay declarations. Use a toolchain with GCC/Clang `__atomic` builtins.

The Tianwen RISC-V compiler built `功能三.hd`, `贪吃蛇.hd` and `蓝牙点灯.hd` as separate objects with the SDK task signatures. Snake uses 32-bit atomic exchanges on RV32 to avoid a byte-atomic runtime dependency.
