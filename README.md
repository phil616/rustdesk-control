# rustdesk-control

RustDesk OSS 集中管理：设备注册与审批、服务器配置下发、在线状态、受管固定密码轮换及审计。
Go 控制面内嵌中英文 React 管理界面，使用 SQLite；受管客户端基于 RustDesk OSS 1.4.9。
Windows 客户端仅发布 MSI，安装后默认随系统启动；受管版禁止免安装运行。
GitHub Release 仅提供 Linux amd64 Go 二进制和 Windows x64 MSI。
受管客户端仅从 `phil616/rustdesk-control` 的正式 GitHub Release 接收更新，忽略官方新版。
仅用于组织拥有或已明确授权管理的设备。

## Docs

- [文档目录](docs/README.md)
- [控制面部署](docs/OPERATIONS.md)
- [Windows 客户端构建](docs/WINDOWS-BUILD.md)
- [Tag 自动发布](docs/RELEASING.md)
- [安全补丁与更新来源](docs/UPDATES.md)
- [验收状态与限制](docs/VALIDATION.md)

## License

项目修改采用 [AGPL-3.0-only](LICENSE)，保留 RustDesk 及第三方许可证。
分发、网络源码入口及对应源码说明见 [许可证文档](docs/LICENSING.md)。
