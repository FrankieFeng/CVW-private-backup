# G 构件身份

P3 原生 Linux 上从 B-FIX-01 隔离源码的 reflink/copy 快照开始构建。基础 CVW 源码 HEAD 为 `3fc333c87732831de7cfc8bb5c1ad3aea9e8b8e3`，沿用其 Step 51 测试 overlay 与 B-FIX-01 库存差异。G 对应变更在 [PATCH.diff](PATCH.diff)，包括参数搬运的已验证补丁、实验开关绑定、计时和现有测试入口的开放环扩展。源文件只在 G 的隔离快照中变更。

冻结 Native SHA 为 `63a8cc8072503cff8ab469b4f8d3a7fa6a207e3d658d5bdf33a74c420341b50c`。Arena Guest 的 Go 1.24.1 构建身份沿用原记录，ERC721 SHA 为 `4f983fd2e0068fcd06cadb60b084dfe8d3214811d4a36e85248046f182347f82`，bigInput SHA 为 `3eb38ef3f8d05d85408c19ef1f7758f6eeaa4a3fc9eb2af07fae8d6921dc7a95`。实际 P3 运行每批检查 Native 映射路径、文件 SHA 和 Guest 清单。

Host 用 Go 1.25.0，`CGO_ENABLED=1 GOTOOLCHAIN=local GOPROXY=off GOFLAGS=-buildvcs=false`，`go test -p=2 -overlay=... -c`，每组独立链接 `-ldflags="-checklinkname=0 -X chainmaker.org/chainmaker/vm-wasmer/v2.step53GGroup=Gx"`。库存/P0 和 Bulk 按 ELF 的链接组选择，每批以源码探针核对链接组、Bulk 开关和库存实际计数。四组共享相同探针代码及日志设置，短矩阵与开放环不混算。

- [构建前源码及冻结输入 SHA](raw/build/INPUT_SHA256SUMS)
- [四个最终 ELF SHA](raw/build/ELF_SHA256SUMS)
- [实际构建命令](raw/build/BUILD.log)
- [启动与目标内存边界单测](raw/build/UNIT.log)
- [正式 CPU 和系统环境](raw/p3-g-short-final/environment.txt)

试跑保留。第一次构建锚点在 Invoke 和 InvokeTime 重复，从下一次构建限制为原根 Invoke。首轮十笔均执行业务但 UUID 审计漏计五个旧池实例，未准入。之后停止待运行批次，将 _start 观测移到每个 Instance 的字段，避免旧池后台任务写入前台样本。最终版补记实际入队时刻和预定到达时刻，单列 `p3-g-short-final` 和 `p3-g-open-01`。更早运行与最终版不合并。

[SNAPSHOT.diff](SNAPSHOT.diff) 是两份实际构建目录之间的净差异，可在 P3 的冻结 B-FIX-01 `build/` 下运行 `patch --dry-run --batch -p1 < SNAPSHOT.diff`。P3 已对九个文件通过 dry-run。发生构建时使用的是隔离的 B-FIX-01 源码副本。源码补丁与复现入口随后保存在本地实验分支 `experiment/step53-g-p0-bulk`，它的父提交是上列 CVW 基线。完整原始日志留在 P3，WSL 只同步指标、配置和验收凭证。
