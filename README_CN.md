# LinePutScript (Python)

LinePutScript (LPS) 数据格式的 Python SDK — 一种紧凑、人类可读、面向行的层级键值存储格式，广泛用于 [VPet](https://github.com/LorisYounger/VPet) 虚拟桌宠模拟器等项目。

- **零第三方运行时依赖**：纯 Python `>= 3.10`，提供完整静态类型标注（PEP 561 `py.typed`）。
- **与 C# 原版及 `lineputscript-js` 行为高度一致**：完整还原转义规则、SHA-512 64 位小端哈希、.NET 数值与 `DateTime` ticks、`FInt64` 定点小数、`SetObject`、`StringStructure`、`LineDict`/`LpsDict`、`LpsDocument` 游标操作。
- **Python 风格 + C# 兼容双接口**：主 API 遵循 PEP 8 `snake_case`，同时提供 C# 风格 `PascalCase` 别名（如 `FindLine`、`GetInt`、`Line_D`、`LPS_D` 等）、`gobj` 类型索引器（`gstr`/`gint`/`gi64`/`gdbe`/`gbol`/`gdat`/`gflt`）以及基于 `dataclass` 的 `LPSConvert` 序列化/反序列化。

## 快速入门

```python
from lineputscript import LPS, Line, Sub, gint, gbol, gstr

# 解析 LPS 文档或文件
doc = LPS("note#greeting:|sub#hello:|world\nconfig#settings:|timeout#30:|enabled#True:|production")
# 或从文件读取: doc = LPS.from_file("Setting.lps")

# 读取内容
line = doc.find_line("note")
print(line.info_display)              # 'greeting'
print(line.text_display)              # 'world'
print(line.find("sub").info_display)  # 'hello'

# gobj 类型索引器（类似 C# 的 line[(gint)"timeout"]）
cfg = doc["config"]
print(cfg[gint("timeout")])           # 30
print(cfg[gbol("enabled")])           # True
cfg[gint("timeout")] = 60
doc[gstr("theme")] = "default"

# 兼容 C# 风格调用
doc.SetInt("count", 42)
assert doc.GetInt("count") == 42

# 序列化回文本
output = doc.to_string()
```

## Dataclass 序列化（`LPSConvert`）

```python
from dataclasses import dataclass, field
from lineputscript import LPSConvert, line_field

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

## 运行测试

```bash
uv run pytest -v
```

## 许可证

MIT
