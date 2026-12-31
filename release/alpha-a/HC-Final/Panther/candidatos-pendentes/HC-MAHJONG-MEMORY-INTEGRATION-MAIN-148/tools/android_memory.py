"""Parse one Android dumpsys meminfo process snapshot, preserving metric scope."""
import re


def parse_meminfo(text, expected_package=None):
    # Some adb/Windows combinations produce CR-CR-LF line endings.
    text = re.sub(r"\r+\n", "\n", text).replace("\r", "\n")
    processes = re.findall(r"(?m)^\*\* MEMINFO in pid (\d+) \[([^\]]+)\] \*\*", text)
    if len(processes) != 1:
        raise ValueError("Expected exactly one process meminfo section")
    pid, package = processes[0]
    if expected_package and package != expected_package:
        raise ValueError("Unexpected meminfo package: " + package)
    header = re.search(r"(?m)^\s*Pss\s+Private\s+Private\s+([^\r\n]+)", text)
    if not header:
        raise ValueError("Missing meminfo table header")
    has_rss = "Rss" in header[1].split()
    row = re.search(r"(?m)^\s*Native Heap\s+([\d ]+)\r?$", text)
    if not row:
        raise ValueError("Missing native heap row")
    values = list(map(int, row[1].split()))
    if len(values) != (8 if has_rss else 7):
        raise ValueError("Unexpected native heap columns")
    modern = re.search(r"TOTAL PSS:\s*(\d+)", text)
    legacy = re.search(r"(?m)^\s*TOTAL:\s*(\d+)", text)
    if not (modern or legacy):
        raise ValueError("Missing total PSS")
    rss_match = re.search(r"TOTAL RSS:\s*(\d+)", text) if has_rss else None
    offset = 5 if has_rss else 4
    return {
        "format": "hc-android-memory-snapshot/1", "pid": int(pid), "package": package,
        "total_pss_kib": int((modern or legacy)[1]),
        "total_rss_kib": int(rss_match[1]) if rss_match else None,
        "native_heap_pss_kib": values[0], "native_heap_private_dirty_kib": values[1],
        "native_heap_size_kib": values[offset], "native_heap_alloc_kib": values[offset + 1],
        "native_heap_free_kib": values[offset + 2],
        "scope": "single Android process snapshot; not Godot core-only memory",
    }
