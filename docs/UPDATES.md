# 安全补丁与更新来源

受管客户端的更新源固定为 GitHub 仓库 `phil616/rustdesk-control`。客户端请求
`https://api.github.com/repos/phil616/rustdesk-control/releases/latest`，只接受本仓库
正式 Release 中名为 `rustdesk-managed-windows-amd64.msi` 的附件。
草稿、预发布、缺失 MSI、版本不高于当前版本或不合法的返回数据不会触发更新。

官方版本服务 `api.rustdesk.com/version/latest` 不参与受管版检查；官方发布新功能
或升级 hbbs/hbbr 都不会直接升级受管客户端。启动提示、更新弹窗、下载失败后的
手动下载入口和 Changelog 使用同一个受管 Release 地址。保留现有的启动检查和
自动更新开关；自动更新仍等待没有活动连接后安装。

更新元数据必须来自固定 GitHub API 的有效 HTTPS 连接，拒绝 API 重定向。
附件的 Release 页面和下载地址必须与固定仓库、版本及 MSI 名完全匹配，安装前
核对 GitHub 提供的文件大小和 SHA-256 digest；同样大小但内容变化也会被拒绝。
GitHub 无 Release、限流、网络错误、摘要缺失或校验失败时，不会回退到官方源。
接口及附件 digest 字段参考 [GitHub Release API](https://docs.github.com/en/rest/releases/releases#get-the-latest-release)。
源码说明地址 `RUSTDESK_MANAGED_SOURCE_URL` 和控制面下发的服务器配置均不能
改变更新来源。SHA-256 用于完整性验证，分发信任仍依赖你的 GitHub 仓库及 HTTPS，
并不代替 Windows Authenticode 签名。

## 版本与发布

`managed-client/core/VERSION` 是受管版版本号，使用 `major.minor.patch` 数字三段，
按 MSI 限制分别不超过 `255.255.65535`。初始设为 `1.4.10`，高于旧包的 MSI 版本
`1.4.9`，以后每次发布安全修补都递增。不要复用同一个版本替换安装包。
即使远控协议基线仍为 RustDesk `1.4.9`，受管版也能独立发布 `1.4.11`、`1.4.12`。
设备心跳和 About 的受管版说明显示这个版本；协议兼容判断继续使用上游版本。
MSI ProductVersion 使用该版本加 `.0`，发布 tag 的数字部分必须与文件一致。

更新客户端不自动判断补丁是否属于安全修复。**你发布的每个正式 Release 都是
安全补丁通道的候选版本**，因此应先审查并回移所需安全修复、完成回归，再发布
更高的版本 tag。官方功能更新无需合入或发布。预发布 tag（如 `v1.4.11-rc.1`）
用于手动测试，不进入正式更新通道；测试包与同数字正式包不区分更新顺序。
GitHub `latest` 只提供最新正式版本，不会依次安装每个中间补丁，所以每次 MSI
必须包含累计修复。具体操作见 [RELEASING.md](RELEASING.md)。

旧客户端仍运行旧的更新代码，需要先手动部署一次包含本改造的 MSI，之后才会
遵循此通道。本次代码修改不会远程改变已经安装的旧二进制。

## 中继器和控制面

本仓库不包含 hbbs/hbbr 的构建或部署更新程序，也没有自动升级 Go 控制面的逻辑。
hbbs 的 `ConfigureUpdate` 消息只更新 rendezvous 服务器列表与配置 serial，不是
软件安装包通知。连接协议所用的上游版本号保留不变。

hbbs/hbbr 的安全补丁和升级由服务器管理员单独选择、验证和部署；如果外部部署
使用 `latest` 容器标签或自动更新器，还需要在对应部署中固定版本/镜像摘要。
本仓库无法控制这些外部部署配置。Go 控制面继续按仓库 Release 手动更新。

## 2026-12-03 上游回移

客户端对照 RustDesk `1.5.0`、`1.5.1`、`1.5.3` 和主线提交 `805b5a5`。下列修复
已纳入 `managed-client/patches/rustdesk.patch`，受管版仍从 RustDesk `1.4.9` 构建。

| 范围 | 已回移的修复 |
| --- | --- |
| 剪贴板 | 文件响应长度与来源校验、单向文件权限、Unix 文件路径和读范围校验、Windows 待处理响应限制。[上游 #15515](https://github.com/rustdesk/rustdesk/pull/15515)、[#16333](https://github.com/rustdesk/rustdesk/pull/16333)、[#15693](https://github.com/rustdesk/rustdesk/pull/15693)、[#16329](https://github.com/rustdesk/rustdesk/pull/16329)、[#17113](https://github.com/rustdesk/rustdesk/pull/17113) |
| Windows 服务 | 限定注册表恢复目标和 IPC 写入，验证命名管道服务端，调用系统 MSI 安装器时去掉临时批处理。[上游 #17040](https://github.com/rustdesk/rustdesk/pull/17040)、[#17278](https://github.com/rustdesk/rustdesk/pull/17278)、[#16755](https://github.com/rustdesk/rustdesk/pull/16755)、[#15634](https://github.com/rustdesk/rustdesk/pull/15634) |
| 中继和会话 | 检查中继配对 ID 和目标地址，限制会话切换和授权前剪贴板订阅，以及心跳可写的敏感选项。[上游 #16858](https://github.com/rustdesk/rustdesk/pull/16858)、[#15610](https://github.com/rustdesk/rustdesk/pull/15610)、[#17065](https://github.com/rustdesk/rustdesk/pull/17065)、[#16696](https://github.com/rustdesk/rustdesk/pull/16696) |
| 依赖和输入 | 回移锁文件中的 `bytes`、`crossbeam-epoch`、`quinn-proto`、`rustls-webpki` 安全更新，以及若干输入长度检查。[上游 #16143](https://github.com/rustdesk/rustdesk/pull/16143)、[#16639](https://github.com/rustdesk/rustdesk/pull/16639) |

本次范围不包括 WebRTC、新握手、新版信任设备体系和上游发布渠道。上游还有涉及
更大范围重构的安全加固，例如未授权连接的完整资源限制（#16237、#16254）、
非 MSI 安装器的完整加固链和 Unix IPC 认证（#17235），这些尚未回移。剪贴板每次
文件范围读取最多 16 MiB，未引入上游整套文件清单协议和大请求分段功能。

OSS `1.1.15`、`1.1.16` 均通过隔离环境下的旧协议 TCP 配对和双向转发检查。测试中
也观察到旧版两端同时到达时偶发配对失败，与上游问题 #708 对应。[上游问题 #708](https://github.com/rustdesk/rustdesk-server/issues/708)

对需要维护自建中继的部署，仓库提供独立的
[`rustdesk-server-1.1.16.patch`](../server-patches/rustdesk-server-1.1.16.patch)。它以 OSS
`1.1.16` 的 `73523b31cfd25d77dee862e6fc9f5e1fb5e485ef` 为基线，原子化配对，保护
复用的配对 ID，补齐 UDP 反射防护，并阻止控制端携带的权限和审计上下文被 OSS
转发为服务端配置。[上游 #721](https://github.com/rustdesk/rustdesk-server/pull/721)、[UDP 修复](https://github.com/rustdesk/rustdesk-server/commit/109d9a235136c883f544cb3ea0f11a58f1cedd58)、[上游 #756](https://github.com/rustdesk/rustdesk-server/pull/756)

补丁同时关闭 hbbs 自身的官方版本提示。hbbs/hbbr 由管理员手动部署和更新。

在独立的 `rustdesk-server` 源码目录检出上述基线，初始化子模块后用 `git apply --check`
检查并应用补丁，再执行 `cargo build --locked --release --bin hbbs --bin hbbr`。在隔离
环境用现有的 ID Server、Relay 和公钥配置验证连接后，再安排服务器替换。该补丁
通过独立服务端构建使用，客户端 Release 仍只提供 MSI 和 Go 控制面。

当前流程面向公开的 GitHub 分发仓库，客户端不内置 GitHub token；私有用户可以
使用这些安装包，但如果把仓库本身改成私有，需要另行设计经过认证的分发入口。

## 验收

本地执行 `./scripts/prepare-client.sh`、
`cargo test --locked --manifest-path managed-client/core/Cargo.toml`、
`python3 scripts/test-managed-update.py` 和 `python3 scripts/test-release.py`。
入口测试编译实际补丁中的检查函数、Windows 自动更新分支及 FFI 文件名选择，
用平台和网络替身验证拒绝其他源、失败时清空旧提示以及摘要校验；不代替真实安装。

Windows 测试机还需验证旧 `1.4.9` MSI 到新受管版的迁移、受管版连续两个版本
的手动/自动升级、设备身份保留、有活动连接时延迟升级，以及 GitHub 不可用时
不出现官方下载链接。真实更新验收应使用此仓库发布的测试安装包及可控测试设备，
不得用生产用户设备替代测试机。中继连接继续按 [ACCEPTANCE.md](ACCEPTANCE.md) 验收。
