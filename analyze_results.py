import re
from pathlib import Path
from statistics import mean, stdev


LOGS_DIR = Path("logs")
EXPERIMENTS = [
    "QUEUE_PROTECT",
    "SEQ_TMR",
    "SENSOR_ECC",
    "CMD_CLAMP",
    "FULL"]

INSTRUCTION_RUNS = 3

def stats_from_log(path):
    text = path.read_text()
    fields = [
        "samples",
        "SEUs",
        "good samples",
        "errors",
        "samples omitted",
        "detected disturbances",
        "tmr corrections",
        "dmr corrections",
        "ecc corrections",
        "ecc sensor corrections",
        "ecc prev corrections",
        "ecc uncorrectable",
        "clamp activations"]
    seu_hit_fields = [
    "seu hits sample_sensor",
    "seu hits sample_controller",
    "seu hits prev_sample",
    "seu hits cmd_controller",
    "seu hits cmd_actuator",
    "seu hits seq",
    "seu hits other"]
    fields += seu_hit_fields
    stats = {}
    for field in fields:
        m = re.search(rf"^{re.escape(field)}=(\d+)", text, re.MULTILINE)
        stats[field] = int(m.group(1))
    m = re.search(r"^max error=(0x[0-9A-Fa-f]+|\d+)", text, re.MULTILINE)
    stats["max_error"] = int(m.group(1), 0)
    return stats


def instr_from_log(path):
    text = path.read_text()
    patterns = {
        "total_instructions": r"Total\s*:\s*([0-9]+)",
        "total_per_sample": r"Total/sample\s*:\s*([0-9.]+)",
        "unique_tbs": r"Unique TBs\s*:\s*([0-9]+)",
        "trace_executions": r"Trace executions\s*:\s*([0-9]+)",
        "unknown_tb_executions": r"Unknown TBs\s*:\s*([0-9]+)"
    }
    stats = {}
    for key, pattern in patterns.items():
        m = re.search(pattern, text)
        value = m.group(1)
        stats[key] = float(value) if "." in value else int(value)
    return stats


def size_from_log(path):
    m = re.search(r"^\s*([0-9]+)\s+([0-9]+)\s+([0-9]+)\s+[0-9]+\s+[0-9A-Fa-f]+", path.read_text(), re.MULTILINE)
    text, data, bss = map(int, m.groups())
    return {
        "flash": text + data,
        "ram": data + bss}


def seu_size_from_log(path):
    text = path.read_text()
    start = re.search(r"^\s*([0-9A-Fa-f]+)\s+\S+\s+_sseu", text, re.MULTILINE)
    end = re.search(r"^\s*([0-9A-Fa-f]+)\s+\S+\s+_eseu", text, re.MULTILINE)
    seu_size = int(end.group(1), 16) - int(start.group(1), 16)
    return {"seu_size": seu_size}


def heap_from_log(path):
    text = path.read_text()
    min_free = re.search(r"^heap min free=(\d+)\s*$", text, re.MULTILINE)
    max_allocated = re.search(r"^heap max allocated=(\d+)\s*$", text, re.MULTILINE)
    return {
        "heap_min_free": int(min_free.group(1)),
        "heap_max_allocated": int(max_allocated.group(1))}


def collect_all_stats():
    series = sorted(p for p in LOGS_DIR.iterdir() if p.is_dir() and p.name.startswith("exp_"))
    stats = {experiment: [] for experiment in EXPERIMENTS}
    for experiment in EXPERIMENTS:
        for exp in series:
            paths = {
                "log": exp/f"{experiment}.log",
                "size": exp/f"{experiment}.size",
                "seu": exp/f"{experiment}.seu_size"}
            data = stats_from_log(paths["log"])
            data.update(size_from_log(paths["size"]))
            data.update(seu_size_from_log(paths["seu"]))
            data.update(heap_from_log(paths["log"]))
            stats[experiment].append(data)
    return stats


def print_main_table(all_stats):
    print("\nAVERAGE RESULTS FOR EACH EXPERIMENT")
    print("-" * 125)
    print(
        f"{'Experiment':<18}"
        f"{'SEU injections':>14}"
        f"{'Samples/SEU':>16}"
        f"{'Errors':>14}"
        f"{'Detected disturbances':>26}"
        f"{'Max error':>22}")
    print("-" * 125)
    for experiment in EXPERIMENTS:
        stats = all_stats[experiment]
        print(
            f"{experiment:<18}"
            f"{mean(x['SEUs'] for x in stats):>14.2f}"
            f"{mean([x['samples']/x['SEUs'] for x in stats if x['SEUs'] > 0]):>16.2f}"
            f"{mean(x['errors'] for x in stats):>14.2f}"
            f"{mean(x['detected disturbances'] for x in stats):>26.2f}"
            f"{mean(x['max_error'] for x in stats):>22.2f}")
    print("-" * 125)


def print_variability_statistics(all_stats):
    print("\nVARIABILITY OF EXPERIMENT RESULTS")
    print("-" * 210)
    print(
        f"{'Experiment':<18}"
        f"{'Errors Mean':>14}"
        f"{'Errors Std.Dev.':>18}"
        f"{'Errors Min':>14}"
        f"{'Errors Max':>14}"
        f"{'Max error Mean':>22}"
        f"{'Max error Std.Dev.':>24}")
    print("-" * 210)
    for experiment in EXPERIMENTS:
        stats = all_stats[experiment]
        errors = [x["errors"] for x in stats]
        max_errors = [x["max_error"] for x in stats]
        print(
            f"{experiment:<18}"
            f"{mean(errors):>14.2f}"
            f"{stdev(errors):>18.2f}"
            f"{min(errors):>14.2f}"
            f"{max(errors):>14.2f}"
            f"{mean(max_errors):>22.2f}"
            f"{stdev(max_errors):>24.2f}")
    print("-" * 210)


def print_detection_statistics(all_stats):
    print("\nPROTECTION MECHANISM ACTIVITY")
    print("-" * 179)
    print(
        f"{'Experiment':<18}"
        f"{'Detected disturbances':>24}"
        f"{'TMR corrections':>18}"
        f"{'DMR+CRC corrections':>22}"
        f"{'ECC corrections':>18}"
        f"{'ECC sensor':>18}"
        f"{'ECC prev':>18}"
        f"{'ECC uncorrectable':>21}"
        f"{'Clamp activations':>22}")
    print("-" * 179)
    for experiment in EXPERIMENTS:
        stats = all_stats[experiment]
        print(
            f"{experiment:<18}"
            f"{mean(x['detected disturbances'] for x in stats):>24.2f}"
            f"{mean(x['tmr corrections'] for x in stats):>18.2f}"
            f"{mean(x['dmr corrections'] for x in stats):>22.2f}"
            f"{mean(x['ecc corrections'] for x in stats):>18.2f}"
            f"{mean(x['ecc sensor corrections'] for x in stats):>18.2f}"
            f"{mean(x['ecc prev corrections'] for x in stats):>18.2f}"
            f"{mean(x['ecc uncorrectable'] for x in stats):>21.2f}"
            f"{mean(x['clamp activations'] for x in stats):>22.2f}")
    print("-" * 179)


def print_size_table(all_stats):
    print("\nPROGRAM MEMORY AND RAM USAGE")
    print("-" * 125)
    print(
        f"{'Experiment':<18}"
        f"{'Flash [B]':>18}"
        f"{'Static RAM [B]':>20}"
        f"{'.seu_section [B]':>22}"
        f"{'Heap min free [B]':>23}"
        f"{'Heap max alloc [B]':>24}")
    print("-" * 125)
    size = size_from_log(LOGS_DIR / "BASELINE.size")
    seu = seu_size_from_log(LOGS_DIR / "BASELINE.seu_size")
    heap = heap_from_log(LOGS_DIR / "BASELINE.log")
    print(
        f"{'BASELINE':<18}"
        f"{size['flash']:>18.2f}"
        f"{size['ram']:>20.2f}"
        f"{seu['seu_size']:>22.2f}"
        f"{heap['heap_min_free']:>23.2f}"
        f"{heap['heap_max_allocated']:>24.2f}")
    for experiment in EXPERIMENTS:
        stats = all_stats[experiment]
        print(
            f"{experiment:<18}"
            f"{mean(x['flash'] for x in stats):>18.2f}"
            f"{mean(x['ram'] for x in stats):>20.2f}"
            f"{mean(x['seu_size'] for x in stats):>22.2f}"
            f"{mean(x['heap_min_free'] for x in stats):>23.2f}"
            f"{mean(x['heap_max_allocated'] for x in stats):>24.2f}")
    print("-" * 125)


def collect_instruction_stats(experiment):
    return [instr_from_log(LOGS_DIR / "instructions" / f"{experiment}_{i}.instr") for i in range(1, INSTRUCTION_RUNS + 1)]

def print_instruction_table():
    print("\nDYNAMIC INSTRUCTION COUNT (SEU DISABLED)")
    print("-" * 130)
    print(
        f"{'Experiment':<18}"
        f"{'Total/sample Mean':>22}"
        f"{'Std.Dev.':>16}"
        f"{'Total instructions Mean':>26}"
        f"{'CV [%]':>14}"
        f"{'Overhead vs BASELINE':>26}")
    print("-" * 130)
    baseline_stats = collect_instruction_stats("BASELINE")
    baseline_mean = mean(x["total_per_sample"] for x in baseline_stats)
    for experiment in ["BASELINE"] + EXPERIMENTS:
        stats = (
            baseline_stats if experiment == "BASELINE"
            else collect_instruction_stats(experiment))
        per_sample = [x["total_per_sample"] for x in stats]
        total_instructions = [x["total_instructions"] for x in stats]
        avg = mean(per_sample)
        std = stdev(per_sample)
        cv = std / avg * 100
        overhead = ((avg - baseline_mean) / baseline_mean * 100)
        print(
            f"{experiment:<18}"
            f"{avg:>22.2f}"
            f"{std:>16.2f}"
            f"{mean(total_instructions):>26.2f}"
            f"{cv:>14.3f}"
            f"{overhead:>25.2f}%")
    print("-" * 130)


def print_seu_hit_statistics(all_stats):
    print("\nSEU INJECTION DISTRIBUTION")
    print("-" * 142)
    print(
        f"{'Experiment':<18}"
        f"{'sample_sensor':>18}"
        f"{'sample_controller':>20}"
        f"{'prev_sample':>16}"
        f"{'cmd_controller':>18}"
        f"{'cmd_actuator':>18}"
        f"{'Sequence':>12}"
        f"{'Other':>12}"
        f"{'Total':>10}")
    print("-" * 142)
    for experiment in EXPERIMENTS:
        stats = all_stats[experiment]
        print(
            f"{experiment:<18}"
            f"{mean(x['seu hits sample_sensor'] for x in stats):>18.2f}"
            f"{mean(x['seu hits sample_controller'] for x in stats):>20.2f}"
            f"{mean(x['seu hits prev_sample'] for x in stats):>16.2f}"
            f"{mean(x['seu hits cmd_controller'] for x in stats):>18.2f}"
            f"{mean(x['seu hits cmd_actuator'] for x in stats):>18.2f}"
            f"{mean(x['seu hits seq'] for x in stats):>12.2f}"
            f"{mean(x['seu hits other'] for x in stats):>12.2f}"
            f"{mean(x['SEUs'] for x in stats):>10.2f}")
    print("-" * 142)

ABLATION_DIR = LOGS_DIR / "ablation"
ABLATION_EXPERIMENTS = [
    "NO_SEQ_TMR",
    "NO_SENSOR_ECC",
    "NO_CMD_CLAMP",
    "NO_PREV_ECC",
    "FULL"]

def collect_ablation_stats(all_stats):
    series = sorted( p for p in ABLATION_DIR.iterdir() if p.is_dir() and p.name.startswith("exp_"))
    stats = {}
    for experiment in ABLATION_EXPERIMENTS:
        if experiment == "NO_PREV_ECC":
            stats[experiment] = all_stats["CMD_CLAMP"]
        elif experiment == "FULL":
            stats[experiment] = all_stats["FULL"]
        else:
            stats[experiment] = [stats_from_log(exp / f"{experiment}.log") for exp in series]
    return stats

def print_ablation_table(ablation_stats):
    print("\nABLATION STUDY RESULTS")
    print("-" * 122)
    print(
        f"{'Experiment':<22}"
        f"{'SEU injections':>16}"
        f"{'Errors Mean':>16}"
        f"{'Errors Std.Dev.':>18}"
        f"{'Error rate [%]':>18}"
        f"{'Max error Mean':>22}")
    print("-" * 122)
    for experiment in ABLATION_EXPERIMENTS:
        stats = ablation_stats[experiment]
        errors = [x["errors"] for x in stats]
        print(
            f"{experiment:<22}"
            f"{mean(x['SEUs'] for x in stats):>16.2f}"
            f"{mean(errors):>16.2f}"
            f"{stdev(errors):>18.2f}"
            f"{mean(x['errors'] / x['samples'] * 100 for x in stats):>18.2f}"
            f"{mean(x['max_error'] for x in stats):>22.2f}")
    print("-" * 122)


def main():
    stats = collect_all_stats()
    print_main_table(stats)
    print_variability_statistics(stats)
    print_detection_statistics(stats)
    print_seu_hit_statistics(stats)
    print_size_table(stats)
    print_instruction_table()

    ablation_stats = collect_ablation_stats(stats)
    print_ablation_table(ablation_stats)


if __name__ == "__main__":
    main()