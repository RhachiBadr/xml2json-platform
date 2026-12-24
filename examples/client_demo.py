from itertools import islice

from xml2json.sdk import Schema, Xml2JsonClient

with Xml2JsonClient("http://127.0.0.1:8000") as client:
    print(client.health())

    result = client.convert('<livre id="7"><titre>Dune</titre></livre>')
    print(result.data, f"({result.duration_ms:.2f} ms)")

    schema = Schema.xsd(
        '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">'
        '<xs:element name="livre" type="xs:string"/></xs:schema>'
    )
    report = client.validate("<livre>Dune</livre>", schema)
    print("valide :", report.is_valid)

    for record in islice(client.stream_records("data/big.xml", "product"), 3):
        print(record)