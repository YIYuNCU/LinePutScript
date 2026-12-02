# LinePutScript (Python)

Python SDK for the **LinePutScript (LPS)** data format — a compact, human-readable, line-oriented hierarchical key-value storage format used by [VPet](https://github.com/LorisYounger/VPet) and other applications.

- Zero runtime dependencies (pure Python `>= 3.10`, PEP 561 typed).
- Full behavioral parity with the original C# `LinePutScript` and `lineputscript-js` (escaping, SHA-512 64-bit hashing, `.NET` numeric/DateTime ticks, `FInt64`, `SetObject`, `StringStructure`, `LineDict`/`LpsDict`, `LpsDocument`).
- Pythonic PEP 8 `snake_case` API **plus** C#-compatible `PascalCase` aliases, `gobj` typed indexers (`gstr`, `gint`, `gi64`, `gdbe`, `gbol`, `gdat`, `gflt`), and dataclass-based `LPSConvert` serialization/deserialization.

## Installation

```bash
pip install lineputscript
```

## Quick Start

```python
from lineputscript import LPS, Line, Sub, gint, gbol, gstr

# Parse an LPS document
doc = LPS("note#greeting:|sub#hello:|world\nconfig#settings:|timeout#30:|enabled#True:|production")

# Read values (Pythonic or C# style)
line = doc.find_line("note")
print(line.info_display)                   # 'greeting'
print(line.text_display)                   # 'world'
print(line.find("sub").info_display)       # 'hello'

# Typed indexers (gobj)
cfg = doc["config"]
print(cfg[gint("timeout")])                # 30
print(cfg[gbol("enabled")])                # True
cfg[gint("timeout")] = 60
doc[gstr("theme")] = "default"

# C#-compatible API also works out of the box
doc.SetInt("count", 42)
assert doc.GetInt("count") == 42

# Serialize back to LPS text
output = doc.to_string()
```

## Dataclass Serialization (`LPSConvert`)

```python
from dataclasses import dataclass, field
from lineputscript import LPSConvert, LineAttribute, line_field

@dataclass
class ProxyConfig:
    IsEnabled: bool = False
    Protocol: str = "http"
    Address: str = "127.0.0.1:8080"

@dataclass
class AppConfig:
    Name: str = "VPet"
    Port: int = 8080
    Proxy: ProxyConfig = field(default_factory=ProxyConfig)
    Secret: str = line_field(ignore=True, default="")

lps_doc = LPSConvert.serialize_object(AppConfig(Name="Demo", Port=9000))
restored = LPSConvert.deserialize_object(lps_doc, AppConfig)
```

## Development & Testing

```bash
uv run pytest -v
```

## License

MIT
