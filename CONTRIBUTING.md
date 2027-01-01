# 贡献指南

## 本地测试
```bash
node tests/test_geometry.js
python3 tests/test_icons_safety.py
python3 tests/test_build.py
ZHITU_REQUIRE_BROWSER=1 python3 tests/test_zhitu.py
ZHITU_REQUIRE_BROWSER=1 python3 tests/test_examples.py
```

## 代码位置
- `assets/js/geometry.js`：纯几何函数（不访问 DOM，需配单元测试）
- `assets/js/router.js` + `audit.js`：路由与运行时质检，两者拼接为一个脚本
- 甘特列数等规则同时存在于 `audit.py` 与 `audit.js`，以运行时结果为准，修改时两边同步

## 取舍原则
先做稳现有四类图，再考虑新图型。修 bug 请附回归测试。
