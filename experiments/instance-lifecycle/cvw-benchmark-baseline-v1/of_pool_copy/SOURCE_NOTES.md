# 最小移植记录

- 基础：现有 Original baseline VM，固定祖先 c3e8f2cc；node base e61ce2b。实际构建身份见 build_manifest.json。
- 原 Get/Revert、shouldGrow/shouldShrink、refresh loop、Store/WASI acquire/release/CloseInstance 函数与基线逐字相同（Get/grow 仅添加观测入口）；Runtime、Manager、Host 文件逐字相同。
- C0 从既有 step35_static.go 复制解析、区间合并和恢复；移除 SHA 身份层，绑定当前私有 Pool 的 Module 指针及配置。不引入 Owner、Artifact、新 Store 或新 Pool。
- 原正式 Go 路径未见实验性 whole-WASM SHA；证书/Guest 业务哈希不属于该项。SHA 优化 N/A，不修改 Native 编译器内部逻辑。
- 两套 Guest 都是既有产物，未重编译；Toolkit plain 与既有 Arena 并非已验证的同一构建家族，Gas 存在差异，不能作严格 Arena 单因子归因。
- 一次观察器启动失败发生在发送压测交易之前，原现场保存在 raw_logs/erc721.transferFrom-OF3-startup-attempt1；仅略过临时日志链接后续跑，未重跑任何已完成样本。
- 四组统一原 Toolkit 配置；资源保护和日志归档在独立进程之外。实际 VM 执行机制仅 C0 开关/Guest 选择有差别。
