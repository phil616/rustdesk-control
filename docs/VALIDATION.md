# Validation record — 2026-09-12

## Completed

- Go API: `go test -race ./...` passed, including an independent fake agent over
  HTTPS, admin authentication/session/CSRF, encryption, signature/time/replay
  rejection, enrollment/approval/reset, rotation, policy updates and online cutoff.
- `go vet ./...` passed.
- React TypeScript/Vite production build passed.
- Playwright Chromium workflow passed: login, pending approval, password reveal/
  hide, rotation, server settings save and responsive desktop/mobile rendering.
  No JavaScript page errors; no localStorage/sessionStorage credential persistence.
- Historical Go executable checks covered Linux/Windows amd64. Current release
  scope is Linux amd64 control plane and Windows x64 desktop client only.
- Rust management core: seven tests passed, including cross-language canonical
  vectors, signatures, invalid policy rejection, independent version comparison,
  persistence/single-instance lock, and failed password application not acknowledged.
- Rust management core Windows GNU x86_64 cargo check passed after building
  libsodium with its MinGW-compatible configure target.
- Four release build-environment checks passed: missing URLs and HTTP rejected,
  supplied HTTPS URLs accepted.
- Patches applied successfully to a fresh pinned RustDesk checkout. Re-running
  prepare on the existing modified checkout is idempotent.

See `validation/go-tests.txt`, `validation/rust-tests.txt`,
`validation/browser-tests.txt`, `validation/dashboard.png`, `validation/mobile.png`.

## Not yet completed — do not treat as a production-ready managed client

The complete RustDesk desktop binary and Flutter installer have not been built
successfully in this environment. Linux checks used an isolated extracted native dependency sysroot and reached
the RustDesk main library. The final errors are missing `src/bridge_generated.rs`
and consequent `EventToUI: IntoIntoDart` errors. No management adapter type errors
were reported in this pass, but the overall compilation failed.
Windows full check encountered a missing `x86_64-w64-mingw32-g++`. Flutter SDK is
not available. Passing the standalone core does not type-check all upstream hooks.

No Windows VM was installed/rebooted with the modified client. There is
no real hbbs/hbbr deployment for end-to-end desktop authentication. Therefore
Windows installation, reboot, actual ID/password remote login, offline control
plane and real server migration are **unverified**. Follow
`ACCEPTANCE.md` before distribution.

Platform-specific risks still requiring validation:

- Windows service-account identity directory ACL and stable identity across session
  transitions; no dedicated Windows ACL mutation has been added.
- Complete Flutter About rendering and native library packaging.
- Full adapter compilation and regression checks with feature both enabled/disabled.

The Go control plane and UI can be built and exercised independently. The client
source, patches and tests are implementation deliverables, not a validated
installation package. No production server or device was modified.

## Web i18n update

Added Simplified Chinese / English UI switching with browser-language detection,
optional persisted preference, Ant Design locale and localized dates/errors/audit
labels. The language preference is the only new Web Storage entry; credentials
remain in component memory. Production build and three Playwright tests passed,
including English regression, Chinese workflow/persistence/form preservation,
and disabled-storage fallback. Historical Windows/Linux control-plane executables were rebuilt
with the updated embedded UI; Windows control-plane builds are no longer a release target. See `validation/i18n-tests.txt` and
`validation/chinese-mobile.png`.

## 文档与 tag 发布改造 — 2026-09-13

当前发行范围固定为 Linux amd64 Go 控制面和 Windows x64 客户端 MSI（以下为历史验证记录）。
文档已集中到 docs/，移除旧任务草案及 Linux 客户端构建脚本。
Actions 与本地 Windows 构建默认使用 `https://rustdesk-control.altasci.com` 和
`https://github.com/phil616/rustdesk-control`，无需额外仓库变量。

本地已完成：

- `scripts/build.sh`：Linux amd64 控制面构建成功，内嵌最新中英文 UI、源码和许可证。
- `go test -race ./...`、`go vet ./...`：通过；包括公开源码/许可下载与缺失文件 404 检查。
- Playwright：3 项通过，覆盖英文操作、中文切换/偏好和禁用存储回退。
- `scripts/test-release.py`：8 项通过，覆盖仅两个附件、正式版本禁止覆盖、草稿重试、
  上传失败保留草稿、修改源码保留和编译缓存排除。GitHub 调用使用 mock，未实际发布。
- actionlint 1.7.7：工作流静态检查通过（未启用 shellcheck）。
- PowerShell 7.4 parser：Windows 构建脚本语法检查通过。
- 实际源码包检查：含修改后的 RustDesk、hbb_common、管理模块、源码仓库及许可文件；
  不含 Git 元数据、数据库、node_modules 或 Rust target 缓存。
- 文档相对链接与 `git diff --check`：通过。

尚未在 GitHub Windows runner 完整编译、打包或执行 EXE；未实际推送 tag 或创建 Release。
Windows 安装、重启、真实连接及完整第三方分发合规核查仍须完成，不以静态检查代替。

## GitHub Actions failure diagnosis — 2026-09-13

- [Run 34728009144](https://github.com/phil616/rustdesk-control/actions/runs/34728009144):
  Windows dependency preparation failed because Visual Studio overwrote `VCPKG_ROOT`
  with its bundled, nonempty vcpkg directory. The workflow now uses a dedicated
  `RDC_VCPKG_ROOT` and passes that path explicitly to the build script.
- [Run 34702651109](https://github.com/phil616/rustdesk-control/actions/runs/34702651109):
  the Linux job passed; the Windows Rust release library and Flutter EXE both
  compiled successfully. Packaging then failed because `dylib_virtual_display.dll`
  had not been built. The script now builds the separate workspace member and
  checks/copies its DLL into the bundle.
- After these fixes, actionlint, PowerShell syntax validation, the pinned upstream
  DLL target check and all eight offline release tests passed locally.
  A fresh tag containing these changes is still needed to validate the entire
  GitHub packaging/release flow. Re-running an old run uses the old commit.

## MSI-only distribution change

The Windows packaging script now uses the pinned upstream WiX project; release
uploads allow only the Linux Go binary and Windows MSI. The managed Windows entry
point requires installation and the registered executable path. Upstream MSI
defaults provide automatic service startup and a sign-in tray shortcut.
CI now includes a disposable Windows MSI installation/uninstall smoke check.
This change has not yet been built or installed on Windows in the local Linux
session; CI success and real-machine reboot/remote-control acceptance are pending.

Local checks for this change passed: 10 offline release tests; actionlint 1.7.7;
PowerShell 7.4.7 parsing of both build and installation smoke scripts;
clean-baseline patch application; upstream MSI preprocessing using fixture build
metadata, with XML parsing and source/license payload references checked; and
36 compiled entry-guard cases using stubbed Windows platform calls (not a native
Windows execution). `git diff --check` also passed.

## 固定受管更新源 — 2026-12-03

更新源已锁定为 `phil616/rustdesk-control`；受管版本与 upstream 协议版本分离。
本地完成：

- Rust core 12 项测试通过，其中 5 项覆盖更新源、版本排序、草稿/预发布、
  异常附件和同大小文件篡改。
- `scripts/test-managed-update.py` 通过：在干净 upstream 文件上应用/反向检查补丁，
  编译并运行实际更新检查、Windows 自动更新分支及 FFI 选择的替身测试；覆盖
  Flutter 事件、网络失败清空旧状态、拒绝官方源、MSI 限制及安装前摘要验证。
- `scripts/test-release.py` 12 项通过；发布前新增仓库、版本和附件大小/digest 校验。
- 4 项构建环境检查、actionlint、Rust 格式检查、shell 语法检查及
  `git diff --check` 通过；`prepare-client.sh` 重复执行成功。

完整桌面 `cargo check --locked --lib --features managed-control,flutter,hwcodec`
在 native 依赖阶段因本机缺少 `gstreamer-1.0.pc` 失败，未完成桌面库整体编译。
本次未执行 Windows MSI 构建、真实安装升级或 GitHub Release 发布；替身测试
不等同于 Windows 原生执行。旧 MSI 迁移、连续受管版本升级和真实远控仍待按
[UPDATES.md](UPDATES.md) 与 [ACCEPTANCE.md](ACCEPTANCE.md) 验收。

## 上游安全补丁与中继兼容 — 2026-12-03

- 客户端补丁在干净 `1.4.9` 文件上应用成功。16 项 Linux 剪贴板单元测试、
  12 项管理核心测试、12 项发布脚本测试、更新入口检查均通过。
- Windows 剪贴板 C 代码用 MinGW 编译为 x64 对象文件，Windows IPC 模块用
  原有锁文件依赖及平台替身交叉类型检查通过；Windows 目标依赖锁可解析。
- 独立 OSS 服务端补丁在干净 `1.1.16` 文件上应用成功，hbbs/hbbr 通过锁定依赖
  构建。隔离容器里，原版 `1.1.15`/`1.1.16` 通过旧协议的顺序 TCP 配对与双向
  转发。修补版通过相邻到达的配对、双向转发和 hbbs 旧版 TCP 请求响应。

桌面全量 `cargo check` 仍被本机缺少 GStreamer 开发库阻断。Windows MSI 构建、
安装后的本地服务交互及 Windows 客户端到真实中继的完整远控尚待验收。
