# 龙巢素材工作台 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal** 在现有龙巢网页中挑选、确认入库、复用和归档创作参考，提供 Windows 桌面入口。

**Architecture** 单进程 FastAPI 挂载可移除的 editor 模块。复用现有安全中间件、图片清单、原生 DOM 与 SQLite 事务，素材记录独立于比赛。嵌入层与直达页共用同一份前端，玩家包剔除编辑模块。

**Tech Stack** Python 3.14、FastAPI、SQLite、Pillow、zipfile、HTML/CSS/JavaScript、Playwright。

**Spec** [用户已确认的设计稿](../specs/2026-12-21-dragonlab-asset-studio-design.md)

## Global Constraints

- 沿用 127.0.0.1:8731、现有项目和启动器，不创建第二份龙巢。测试必须用临时数据库。
- 只有明确「确认入库」能增加正式素材。用户未选入任何一张，候选只建索引。禁止上传、模型调用或改写对局。
- 不合并或覆盖用户在当前工作目录中尚未提交的 Beta.2 工作。

## Review Focus

- 选中和入库分离，重试、并发冲突与批量失败均不能多入一张。
- 伪造 ID、图片、引用关系和过期摘要不能绕过服务端校验。
- 清空草稿后可取回旧任务，私有路径和其他素材不能进入 ZIP。
- 当前对局和录制不因打开编辑器变化，手机键盘和弹窗可交互。
- 关闭后从桌面重新启动只开一个服务，玩家环境不包含开发资源或 API。

## 1. 候选与入库

- [x] 在 tests/test_materials.py 编写 test_selection_and_conflicts、test_reject_source_changes，验证 `assert len(library)==0`、两个候选确认后恰好两张、过期写入 409、摘要变动整批回滚。
- [x] 用 `.venv/Scripts/python.exe -m unittest tests.test_materials` 确认缺失模块，随后实现 editor/catalog.py 的 `inventory(root: Path) -> list[dict]`、editor/store.py 的 `Store(db,root)` 与 `save`、`confirm`、`remove`。只注册固定映射与主动导入，通过摘要去重。
- [x] 重跑测试，清单与权限通过后记下结果。

## 2. 版本、任务与打包

- [x] 在同一测试模块编写 test_upload_validation、test_export_and_history，验证拒绝 SVG、超限、重复、错误父版本及越权来源，`assert exported_ids == requested_ids`，旧任务保留原用途。
- [x] 运行测试确认新用例失败。在 editor/store.py 维护本地上传和历史，editor/exports.py 用 `build_zip(items, task, root)` 归档原图、用途、改动与许可，角色只选明确的白名单，未核对权利的图片保留标记。
- [x] 在 editor/__init__.py 的 `install(app, root, db, token)` 注册 /materials/ 与 /api/materials 接口，app.py 在静态文件挂载之前按模块存在性接入。测试同源、令牌、非法路径、上传上限与 404。

## 3. 两处入口与工作台

- [x] 先在 tests/browser_materials.py 用临时库测试空库、跨筛选选择、撤销、刷新、缩略图/大图、原图对照和移动布局，`assert before_match == after_match`。
- [x] editor/web/index.html、studio.css、studio.js 和 tasks.js 实现左右布局、状态、操作队列、导出、历史、版本导入和清单恢复。editor/web/entry.js、entry.css 在现有导航和立绘库提供同站工作台，关闭后返回原页面。
- [x] 执行 `python -X utf8 tests/browser_materials.py`，验证真实下载与授权、录入和重载。复查 1440、1024、390 像素下可达性及键盘。

## 4. 桌面与交付

- [x] 先写 test_player_surface 和启动测试，验证剔除 editor 时 `assert client.get('/materials/').status_code==404`、入口消失且游戏正常。
- [x] editor/desktop.pyw 复用 launch.py，不重复启动，Windows 快捷方式使用已安装的 pythonw，工作目录指向本项目。更新说明和依赖，保留本机素材、私有草稿及对局。
- [x] 运行临时库单元、浏览器、入口和玩家模式测试。对照安装前后数据，检查桌面 .lnk 实际目标、重启和重复打开。只在已无在途请求时平滑重新加载本机服务，最终核对空正式库。
- [x] 对完整改动进行复核，按精确路径管理本次文件，排除用户已有改动，未授权不推送。
