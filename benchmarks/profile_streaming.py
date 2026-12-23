"""Profile la conversion en flux pour repérer les points chauds."""
import cProfile
import pstats
import sys
from pathlib import Path

from xml2json.core.parser import SecureXmlParser
from xml2json.core.streaming import StreamingConverter, write_json_array

path = Path(sys.argv[1] if len(sys.argv) > 1 else "data/small.xml")


def work() -> None:
    converter = StreamingConverter(SecureXmlParser(max_bytes=4 * 1024**3))
    out_path = path.with_suffix(".profile.json")
    with path.open("rb") as src, out_path.open("w", encoding="utf-8") as out:
        write_json_array(converter.iter_records(src, "product"), out)


cProfile.run("work()", "profile.out")
pstats.Stats("profile.out").sort_stats("tottime").print_stats(12)