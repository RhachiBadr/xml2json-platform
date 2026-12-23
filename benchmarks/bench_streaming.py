"""Compare la conversion en mémoire (arbre) et en flux (streaming)."""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from xml2json.core.parser import SecureXmlParser
from xml2json.core.streaming import StreamingConverter, write_json_array
from xml2json.core.tree_converter import TreeConverter

BIG = 4 * 1024**3


def peak_memory_mb() -> float:
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        kernel32 = ctypes.WinDLL("kernel32")
        psapi = ctypes.WinDLL("psapi")
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        psapi.GetProcessMemoryInfo.argtypes = [
            wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD,
        ]
        psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        psapi.GetProcessMemoryInfo(
            kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb
        )
        return counters.PeakWorkingSetSize / (1024 * 1024)

    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / (1024 * 1024) if sys.platform == "darwin" else peak / 1024


def generate(path: Path, records: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<catalog>\n')
        for i in range(records):
            f.write(
                f'  <product id="{i}"><name>Produit {i}</name>'
                f'<price currency="EUR">{i % 1000}.99</price>'
                f"<tags><tag>a</tag><tag>b</tag></tags></product>\n"
            )
        f.write("</catalog>\n")
    print(f"{records} enregistrements -> {path} ({path.stat().st_size / 1e6:.1f} Mo)")


def run(mode: str, path: Path) -> None:
    out_path = path.with_suffix(f".{mode}.json")
    started = time.perf_counter()

    if mode == "tree":
        data = path.read_bytes()
        result = TreeConverter(SecureXmlParser(max_bytes=BIG)).convert(data)
        with out_path.open("w", encoding="utf-8") as out:
            json.dump(result, out, ensure_ascii=False)
    else:
        converter = StreamingConverter(SecureXmlParser(max_bytes=BIG))
        with path.open("rb") as src, out_path.open("w", encoding="utf-8") as out:
            write_json_array(converter.iter_records(src, "product"), out)

    elapsed = time.perf_counter() - started
    print(
        f"{mode:>6} | temps {elapsed:6.2f} s | pic memoire {peak_memory_mb():7.0f} Mo "
        f"| sortie {out_path.stat().st_size / 1e6:6.1f} Mo"
    )


def compare(path: Path, repeat: int) -> None:
    for mode in ("tree", "stream"):
        for _ in range(repeat):
            subprocess.run([sys.executable, __file__, "run", mode, str(path)], check=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    sub = cli.add_subparsers(dest="command", required=True)

    g = sub.add_parser("generate")
    g.add_argument("--records", type=int, default=300_000)
    g.add_argument("--out", type=Path, default=Path("data/big.xml"))

    r = sub.add_parser("run")
    r.add_argument("mode", choices=["tree", "stream"])
    r.add_argument("path", type=Path)

    c = sub.add_parser("compare")
    c.add_argument("path", type=Path, nargs="?", default=Path("data/big.xml"))
    c.add_argument("--repeat", type=int, default=3)

    args = cli.parse_args()
    if args.command == "generate":
        generate(args.out, args.records)
    elif args.command == "run":
        run(args.mode, args.path)
    else:
        compare(args.path, args.repeat)