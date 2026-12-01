CC = arm-none-eabi-gcc
OBJCOPY = arm-none-eabi-objcopy
SIZE = arm-none-eabi-size
QEMU := qemu-system-arm
NM = arm-none-eabi-nm

TARGET = sift_exp

SRCS = main.c startup.c FreeRTOS/Source/tasks.c FreeRTOS/Source/queue.c FreeRTOS/Source/list.c FreeRTOS/Source/portable/GCC/ARM_CM3/port.c FreeRTOS/Source/portable/MemMang/heap_4.c utils.c

OBJS = $(SRCS:.c=.o)

SEU_SEED ?= 0x12345678

CFLAGS  = -mcpu=cortex-m3 -mthumb -O0 -g -ffreestanding -nostdlib -I. -IFreeRTOS/Source/include -IFreeRTOS/Source/portable/GCC/ARM_CM3 -Wall -Wextra -DEXPERIMENT_$(EXP) -DSEU_SEED=$(SEU_SEED) $(EXTRA_CFLAGS)

LDFLAGS = -T linker.ld -nostdlib

LOGS_DIR = logs

QEMU_FLAGS = -M lm3s6965evb -kernel $(TARGET).elf -nographic -semihosting-config enable=on,target=native

QEMU_ICOUNT = -icount shift=5,align=off,sleep=off

QEMU_TRACE = -d in_asm,exec,nochain

all: $(TARGET).elf $(TARGET).bin

$(TARGET).elf: $(OBJS)
	$(CC) $(CFLAGS) $(OBJS) $(LDFLAGS) -o $@ -lgcc
	$(SIZE) $@ > $(TARGET).size
	$(NM) -n $@ | grep -E '_sseu|_eseu' > $(TARGET).seu_size

$(TARGET).bin: $(TARGET).elf
	$(OBJCOPY) -O binary $< $@

%.o: %.c
	$(CC) $(CFLAGS) -c $< -o $@

clean:
	rm -f $(OBJS) $(TARGET).elf $(TARGET).bin $(TARGET).size $(TARGET).seu_size *.log

run:
	$(QEMU) $(QEMU_FLAGS) $(QEMU_ICOUNT)

EXPERIMENTS := QUEUE_PROTECT SEQ_TMR SENSOR_ECC CMD_CLAMP FULL
SEEDS := 0x12345678 0x24688642 0x11111111 0x76893011 0x3579753 0x67676767 0x77761234 0x99763333 0x87654321 0x09322003

experiments: instructions ablation
	@mkdir -p $(LOGS_DIR)
	@echo ""
	@echo "Running BASELINE"
	@echo ""
	@$(MAKE) clean > /dev/null 2>&1
	@$(MAKE) EXP=BASELINE > /dev/null 2>&1
	@cp $(TARGET).size $(LOGS_DIR)/BASELINE.size
	@cp $(TARGET).seu_size $(LOGS_DIR)/BASELINE.seu_size || true
	@$(QEMU) $(QEMU_FLAGS) $(QEMU_ICOUNT) > $(LOGS_DIR)/BASELINE.log 2>&1
	i=1; \
	for SEED in $(SEEDS); do \
		SERIES=$$(printf "exp_%02d" $$i); \
		echo ""; \
		echo "Running $$SERIES with seed=$$SEED"; \
		echo ""; \
		mkdir -p $(LOGS_DIR)/$$SERIES; \
		for EXP in $(EXPERIMENTS); do \
			echo ""; \
			echo "Running $$EXP with seed=$$SEED"; \
			echo ""; \
			$(MAKE) clean > /dev/null 2>&1; \
			$(MAKE) EXP=$$EXP SEU_SEED=$$SEED > /dev/null 2>&1; \
			cp $(TARGET).size $(LOGS_DIR)/$$SERIES/$$EXP.size; \
			cp $(TARGET).seu_size $(LOGS_DIR)/$$SERIES/$$EXP.seu_size || true; \
			$(QEMU) $(QEMU_FLAGS) $(QEMU_ICOUNT) > $(LOGS_DIR)/$$SERIES/$$EXP.log 2>&1; \
		done; \
		i=$$((i + 1)); \
	done;

INSTRUCTION_EXPERIMENTS := BASELINE QUEUE_PROTECT SEQ_TMR SENSOR_ECC CMD_CLAMP FULL
INSTRUCTION_DIR := $(LOGS_DIR)/instructions
INSTRUCTION_RUNS := 3
instructions:
	@echo "Instruction benchmark..."
	@echo ""
	@mkdir -p $(INSTRUCTION_DIR)
	@for EXP in $(INSTRUCTION_EXPERIMENTS); do \
		echo "Building $$EXP"; \
		$(MAKE) clean > /dev/null; \
		$(MAKE) EXP=$$EXP EXTRA_CFLAGS=-DINSTRUCTION_BENCHMARK > $(INSTRUCTION_DIR)/$$EXP.build.log 2>&1; \
		for i in $$(seq 1 $(INSTRUCTION_RUNS)); do \
			echo "Running $$EXP benchmark $$i/$(INSTRUCTION_RUNS)"; \
			$(QEMU) $(QEMU_FLAGS) $(QEMU_TRACE) -D $(INSTRUCTION_DIR)/$${EXP}_$$i.trace > $(INSTRUCTION_DIR)/$${EXP}_$$i.log 2>&1; \
			python3 instruction_counter.py $(INSTRUCTION_DIR)/$${EXP}_$$i.trace $$EXP $(INSTRUCTION_DIR)/$${EXP}_$$i.log > $(INSTRUCTION_DIR)/$${EXP}_$$i.instr; \
			rm -f $(INSTRUCTION_DIR)/$${EXP}_$$i.trace; \
		done; \
	done;

ABLATION_EXPERIMENTS := NO_SEQ_TMR NO_SENSOR_ECC NO_CMD_CLAMP
ABLATION_DIR := $(LOGS_DIR)/ablation
ablation:
	@mkdir -p $(ABLATION_DIR)
	@echo ""
	@echo "Running ablation experiments..."
	@i=1; \
	for SEED in $(SEEDS); do \
		SERIES=$$(printf "exp_%02d" $$i); \
		echo ""; \
		echo "Running ablation $$SERIES with seed=$$SEED"; \
		mkdir -p $(ABLATION_DIR)/$$SERIES; \
		for EXP in $(ABLATION_EXPERIMENTS); do \
			echo ""; \
			echo "Running $$EXP with seed=$$SEED"; \
			$(MAKE) clean > /dev/null 2>&1; \
			$(MAKE) EXP=$$EXP SEU_SEED=$$SEED > /dev/null 2>&1; \
			$(QEMU) $(QEMU_FLAGS) $(QEMU_ICOUNT) \
				> $(ABLATION_DIR)/$$SERIES/$$EXP.log 2>&1; \
		done; \
		i=$$((i + 1)); \
	done;

benchmark:
	$(MAKE) clean
	$(MAKE) EXP=$(EXP) EXTRA_CFLAGS=-DINSTRUCTION_BENCHMARK
	$(QEMU) $(QEMU_FLAGS) $(QEMU_TRACE) -D exec.log 2>&1 | tee benchmark.log
	python3 instruction_counter.py exec.log $(EXP) benchmark.log
	rm -f exec.log benchmark.log

baseline:
	$(MAKE) clean
	$(MAKE) EXP=BASELINE
	$(MAKE) run

seu_only:
	$(MAKE) clean
	$(MAKE) EXP=SEU_ONLY
	$(MAKE) run

queue_protect:
	$(MAKE) clean
	$(MAKE) EXP=QUEUE_PROTECT
	$(MAKE) run

seq_tmr:
	$(MAKE) clean
	$(MAKE) EXP=SEQ_TMR
	$(MAKE) run
	
sensor_ecc:
	$(MAKE) clean
	$(MAKE) EXP=SENSOR_ECC
	$(MAKE) run

cmd_clamp:
	$(MAKE) clean
	$(MAKE) EXP=CMD_CLAMP
	$(MAKE) run

full:
	$(MAKE) clean
	$(MAKE) EXP=FULL
	$(MAKE) run

no_queue_protect:
	$(MAKE) clean
	$(MAKE) EXP=NO_QUEUE_PROTECT
	$(MAKE) run

no_seq_tmr:
	$(MAKE) clean
	$(MAKE) EXP=NO_SEQ_TMR
	$(MAKE) run

no_sensor_ecc:
	$(MAKE) clean
	$(MAKE) EXP=NO_SENSOR_ECC
	$(MAKE) run

no_cmd_clamp:
	$(MAKE) clean
	$(MAKE) EXP=NO_CMD_CLAMP
	$(MAKE) run

no_prev_ecc:
	$(MAKE) clean
	$(MAKE) EXP=NO_PREV_ECC
	$(MAKE) run

# SEU w całą sekcję .data i .bss
data_bss:
	$(MAKE) clean
	$(MAKE) EXP=DATA_BSS
	$(MAKE) run


.PHONY: all clean baseline seu_only seq_tmr cmd_clamp sensor_ecc queue_protect full data_bss experiments ablation instructions