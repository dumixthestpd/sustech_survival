# 外事系统交换项目

运行 `sustech ws filters` 查询官网选项。重复使用 `--filter 字段 编号` 可组合项目来源、年度、交流时段、项目类型、项目性质、院系、国家或地区和报名状态。编号要保留前导零。另加 `--appliable-only` 可仅查看本人能申请的项目。

## CLI

```bash
sustech ws list
sustech ws filters
sustech ws search "MIT"
sustech ws search "" --filter YearCode 2026 --filter RegionCode 0114
sustech ws show 123
```

## Python API

```python
from sustech_survival import ws

options = ws.filter_options()
results = ws.search_programs("", official_filters={"YearCode": "2026", "RegionCode": "0114"})
if results["programs"]:
    detail = ws.get_program_detail(results["programs"][0]["ID"])
```
