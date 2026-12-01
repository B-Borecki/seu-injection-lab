# seu-injection-lab

A laboratory project for implementing and analyzing software-based fault-tolerance mechanisms against Single Event Upset (SEU) errors in embedded systems.

The application implements a simplified ADCS-inspired control loop running on an ARM Cortex-M3 platform under FreeRTOS. Random single-bit SEU injections are used to evaluate the following protection mechanisms:

- DMR + CRC protection of queue pointers,
- Triple Modular Redundancy (TMR) for the sequence counter,
- ECC protection of current and previous sensor samples,
- Command value clamping.

## Project structure

- `main.c` - application logic, SEU injection and protection mechanisms.
- `FreeRTOS/` - FreeRTOS kernel source code.
- `utils.*` - UART support and helper functions.
- `linker.ld` - linker script defining memory regions.
- `instruction_counter.py` - dynamic instruction count analysis.
- `analyze_results.py` - analysis and aggregation of experimental results.

## Experiments

| Build target | Description |
|---|---|
| `make baseline` | Baseline without SEU injection and protection. |
| `make seu_only` | SEU injection without protection. |
| `make queue_protect` | DMR + CRC protection of queue pointers. |
| `make seq_tmr` | Adds TMR protection of the sequence counter. |
| `make sensor_ecc` | Adds ECC protection of current sensor samples. |
| `make cmd_clamp` | Adds command value clamping. |
| `make full` | Adds ECC protection of previous sensor samples. |

## Running the experiments

The complete experimental procedure is automated using:

```bash
make experiments
python3 analyze_results.py
```

The experimental procedure includes ten runs per protection configuration with different SEU seeds, an ablation study, memory usage measurements and three instruction benchmarks per configuration with SEU injection disabled.

Results are stored in the `logs/` directory. The analysis script generates statistics for erroneous samples, maximum errors, protection mechanism activity, SEU injection distribution, memory usage and computational overhead.

## Requirements

- `arm-none-eabi-gcc`
- `arm-none-eabi-objcopy`
- `arm-none-eabi-size`
- `arm-none-eabi-nm`
- `qemu-system-arm`
- `make`
- `python3`

## Running a single configuration

Individual configurations can be executed directly:

```bash
make full
```

A single instruction benchmark can be executed using:

```bash
make benchmark EXP=FULL
```

The application runs in QEMU using the `lm3s6965evb` machine model. SEU errors are modeled as random single-bit flips within a dedicated memory section (`.seu_section`).
