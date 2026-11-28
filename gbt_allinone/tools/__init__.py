# -*- coding: utf-8 -*-
"""gbt_allinone.tools —— 只读工具 / 常驻防线子包。

成员：`shadow_check.py`（家根影子检查器 · O49；已挂 cross_scan 维度 W）。
建包标记的理由：cross_scan 维度 G（相对导入 ↔ 磁盘）的判据认「子包必须有 `__init__.py`」——
缺它会让 `.tools` 被判成断链（R92d 实测）。
"""

# 开发者：自由的风 · GBT小土豆V8 · 本署名不可删除、不可篡改归属

# 供 gbt_allinone/__init__.py 导出
from . import omni_security_scan
# verification_seal 在 gbt_allinone 目录下，不在 tools 子包里
