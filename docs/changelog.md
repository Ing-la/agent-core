# 变更记录

### v0.6.3 (2026-12-08)

- **许可证元数据现代化** — 按 PEP 639 改用 SPDX 表达式 `license = "MIT"` 和 `license-files`，移除旧的 `License :: OSI Approved` classifier
- **CI/CD** — 新增 GitHub Actions：push/PR 自动构建、`twine check`、冒烟测试；推送 tag 时通过 PyPI Trusted Publishing 自动发布
- **冒烟测试** — 新增 `tests/smoke_test.py`，覆盖 tool_call → tool_result → result → done 主链路

### v0.6.2 (2026-12-08)

- **PyPI 分发名调整** — 因与 PyPI 现有项目 `agentcore` 名称冲突，正式分发名改为 `agent-core-kernel`；导入名 `agent_core` 保持不变
- **发布到 PyPI** — `pip install agent-core-kernel`

### v0.6.1 (2026-12-08)

- **自定义请求头** — `LLMConfig` 新增 `headers`，`OpenAILLM` 发请求时合并到默认头之后；同名覆盖，默认空，兼容原有配置
- **打包修复** — 修正 `pyproject.toml` 中 `keywords` / `classifiers` 的配置位置，源码改为 `src/` 布局，`pip install git+...` 现在可正常安装
- **memory 导出** — `agent_core.memory` 补齐 `MemoryProvider` / `MemoryEngine` 导出
- **版本号** — 新增 `agent_core.__version__`
- **文档更新** — README 与 docs 补充 CompositeTool、chat_stream、call_id 与 src 布局说明

### v0.6.0 (2026-08-27)

- **CompositeTool 新增** — 复合工具：对 LLM 是单个工具，Engine 执行时展开为子工具序列，逐个子工具发 TOOL_CALL/TOOL_RESULT 事件，`combine()` 合并结果喂回 LLM
- **工具事件 `call_id`** — 所有 TOOL_CALL/TOOL_RESULT 事件新增 `call_id` 字段，用于前端关联并行工具调用与其结果
- **流式 LLM** — `LLMProvider` 新增 `chat_stream()`（默认回退到 `chat()`），`OpenAILLM` 实现真流式，Engine 将增量发为 `thinking` 事件

### v0.5.0 (2026-07-17)

- **Skill 目录重构** — `skill.py` 和 `skill_provider.py` 从根目录移入 `skill/` 子目录，与 `memory/` 对称
- **MCPBridge 新增** — `contrib/mcp_bridge.py` 将 MCP 外部工具转换为 agent-core Tool 实例（可选依赖 `mcp`）
- **工程化** — 新增 `pyproject.toml`、`.gitignore`，支持 `pip install git+...`
- **文档重构** — README 精简为门页面，新增 `docs/` 目录（architecture / guide / api / changelog）

### v0.4.0 (2026-07-13)

- **Rule 新增** — 引入 `Rule` 数据类，定义 Agent 身份和行为规范，替代原来 `Skill` 中的 `system_prompt`
- **Skill 重构** — 去掉 `system_prompt` 和 `tools` 字段，改为纯文本领域知识指引（`name` + `description` + `content`）
- **SkillProvider 新增** — 技能存储抽象接口（`list_skills` / `load_skill`），与 `MemoryProvider` pattern 一致
- **`load_skill` 内置工具** — 通过 `make_load_skill_tool()` 工厂创建，Agent 运行时按需加载技能
- **Tool 全局可见** — 所有工具直接传入 Engine，不再绑定到 Skill，不依赖 Skill 加载即可调用
- **LLMProvider 抽象化** — 提取 `LLMProvider` 抽象基类，原有实现改为 `OpenAILLM(LLMProvider)`
- **EventType 枚举** — `Event.type` 从 `str` 改为 `EventType` StrEnum
- **Engine 重构** — 构造函数签名改为 `(llm, rule, tools, ...)`，system prompt 从 `rule.system_prompt` 生成

### v0.3.0 (2026-07-09)

- 新增 `MemoryProvider` 抽象接口（save/load/delete/list_keys），记忆存储与编排策略解耦
- 新增 `MemoryEngine` 记忆编排引擎（before_react / after_react / _compress / _extract），实现三层记忆
- `ChatResult` 新增 `usage` 字段
- `Engine.__init__` 新增 `memory_engine` 和 `max_context_tokens` 参数
- `Engine.run()` 新增 `user_id` 和 `conversation_id` 参数
- 新增 `llm_usage` 事件类型
- 新增 `LLMConfig` 配置类、`@tool` 装饰器、`ToolRegistry` 全局注册表

### v0.1.0

- 初始版本：Engine / LLM / Tool / Skill / Event / ChatResult / ToolCall
