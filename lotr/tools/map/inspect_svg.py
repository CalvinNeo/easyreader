"""Look at how the two sketch maps are built: labels, symbols, transforms."""
import collections
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

NS = "{http://www.w3.org/2000/svg}"
HERE = Path(__file__).resolve().parent


def main() -> int:
    for fn in sys.argv[1:]:
        root = ET.parse(HERE / fn).getroot()
        tags = collections.Counter(c.tag.replace(NS, "") for c in root.iter())
        print("=====", fn, dict(tags))
        parent = {c: p for p in root.iter() for c in p}

        def chain(n):
            out = []
            while n is not None:
                a = n.attrib
                out.append("%s[id=%s class=%s transform=%s style=%s]" % (
                    n.tag.replace(NS, ""), a.get("id"), a.get("class"),
                    a.get("transform"), (a.get("style") or "")[:60]))
                n = parent.get(n)
            return " < ".join(out[:6])

        shown = 0
        for t in root.iter(NS + "text"):
            txt = "".join(t.itertext()).strip()
            if txt in ("Hobbiton", "Buckland", "Brandy Hall", "The Hill"):
                print("TEXT", repr(txt), dict(t.attrib))
                for c in t:
                    print("   child", c.tag.replace(NS, ""), dict(c.attrib),
                          repr("".join(c.itertext())))
                print("   chain:", chain(t))
                shown += 1
                if shown >= 4:
                    break

        kinds = collections.Counter()
        samples = {}
        for c in root.iter():
            tag = c.tag.replace(NS, "")
            if tag in ("circle", "ellipse", "rect", "use", "path"):
                key = (tag, (c.attrib.get("fill") or "")[:20],
                       (c.attrib.get("style") or "")[:40], c.attrib.get("class"))
                kinds[key] += 1
                samples.setdefault(key, dict(c.attrib))
        for k, n in kinds.most_common(25):
            print("  ", n, k, str(samples[k])[:150])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
