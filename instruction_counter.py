
import re
import sys
from collections import defaultdict

trace_file = sys.argv[1]
experiment = sys.argv[2]
program_log = sys.argv[3]

with open(program_log, "r") as f:
    log_content = f.read()

match = re.search(r"^samples=(\d+)$", log_content, re.MULTILINE)
samples = int(match.group(1))
instruction_regex = re.compile(r"^0x([0-9a-fA-F]+):")
in_regex = re.compile(r"^IN:\s*(.*?)\s*$")

tb_info = {}
current_address = None
current_count = 0
in_block = False

def save_block():
    if current_address is None:
        return
    previous = tb_info.get(current_address)
    tb_info[current_address] = current_count

with open(trace_file, "r") as f:
    for line in f:
        if in_regex.match(line):
            save_block()
            current_address = None
            current_count = 0
            in_block = True
            continue
        if in_block:
            match = instruction_regex.match(line)
            if match:
                address = int(match.group(1), 16)
                if current_address is None:
                    current_address = address
                current_count += 1
            else:
                in_block = False

save_block()

trace_re = re.compile(r"^Trace\s+[0-9]+:\s+.*?\[.*?/([0-9a-fA-F]+)/")
trace_executions = defaultdict(int)
with open(trace_file, "r") as f:
    for line in f:
        match = trace_re.match(line)
        if match:
            address = int(match.group(1), 16)
            trace_executions[address] += 1

total_instructions = 0
unknown_tbs = 0
for address, executions in trace_executions.items():
    instruction_count = tb_info.get(address)
    if instruction_count is None:
        unknown_tbs += executions
        continue
    total_instructions += instruction_count * executions

instructions_per_sample = total_instructions / samples

print("---------------------------")
print("Dynamic instruction count")
print("---------------------------")
print(f"Experiment       : {experiment}")
print(f"Samples          : {samples}")
print(f"Total            : {total_instructions}")
print(f"Total/sample     : {instructions_per_sample:.2f}")
print("---------------------------")
print()
print("Technical checks")
print(f"Unique TBs       : {len(tb_info)}")
print(f"Trace executions : {sum(trace_executions.values())}")
print(f"Unknown TBs      : {unknown_tbs}")
