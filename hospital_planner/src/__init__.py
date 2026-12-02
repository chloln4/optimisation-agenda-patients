import sys

# Les messages contiennent des accents et des émojis : on évite les plantages
# des consoles Windows en cp1252 (UnicodeEncodeError).
for _stream in (sys.stdout, sys.stderr):
    try:
        if _stream.encoding and _stream.encoding.lower().replace("-", "") != "utf8":
            _stream.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass
