# ngrok 公网测试预览

适用于现有 WSL Ubuntu + Docker Engine 环境。使用官方 `ngrok/ngrok:latest` 镜像及账号分配的开发域名。无需重新构建 API/web，不修改已有 Compose、Cloudflare 启动器、密码或数据卷。

## 启动

若旧局域网入口仍在运行，先运行 `python3 scripts/lan_preview.py --stop`。关闭旧 SSH 隧道窗口。

```bash
cd "$HOME/HW-Learning.xyz"
python3 scripts/ngrok_preview.py --domain capably-speckled-crowbar.ngrok-free.dev
```

首次运行需要拉取 ngrok 官方镜像。脚本提示时，在本机输入 ngrok 后台 Your Authtoken 的内容；输入不回显，不要把 Token 发送到聊天。API Key 不能代替 Authtoken。

Token 仅作为 Docker 子进程环境传给代理容器，不写入项目文件或命令参数。Docker 管理员仍可通过容器环境查看它；停止预览会删除代理容器。脚本会显式清空 ngrok 容器内的 HTTP/HTTPS/ALL 代理变量及 http_proxy_env，覆盖 Docker CLI 自动注入，避免免费账号触发 ERR_NGROK_9009；不修改 WSL、Docker CLI 或 Docker 引擎的代理配置。代理容器需要能够直接连接 ngrok。脚本会关闭本地 ngrok 检查 API，并关闭请求内容检查；生成的 `.env.ngrok-agent.json` 仅含非敏感配置。

脚本切换 API 为显式 `preview` 模式，配置精确 HTTPS 来源，保留登录、课程权限和 CSRF 校验。先验证本地服务，再启动隧道，然后验证公网健康接口、首页和一个实际 JavaScript 入口资源。任一步失败都不宣称发布成功；新隧道失败后删除，本地应用容器保留用于诊断，数据卷不会删除。

只有看到“公网首页、接口和入口脚本检查通过”才分享地址。该检查不覆盖所有懒加载资源、手机浏览器交互或数字资产保护，需要测试者实际验收。

成功后可关闭终端，电脑和 Docker 继续运行。首次浏览器访问可能出现 ngrok 的 Visit Site 提示页，点击后继续。免费配额与访问速度以实际账号和网络为准，勿用于大量视频分发。

## 停止

```bash
python3 scripts/ngrok_preview.py --stop
```

删除本脚本拥有的代理容器并停止应用容器，保留数据库和视频卷。不删除未知同名容器，不修改 Windows 防火墙或端口转发。

## 验证范围

启动器的 10 项标准库单元测试覆盖：域名校验、HTTPS 来源配置、镜像复用、Token 脱敏、禁用检查 API、同名容器归属、错误运行模式拒绝、拦截页不能冒充脚本、失败清理，以及成功输出的先后顺序。Linux 开发环境未用用户 Authtoken 连接 ngrok；真实账号、镜像下载与公网可达性必须在用户 WSL 上验证。

官方参考：

- https://ngrok.com/docs/using-ngrok-with/docker
- https://ngrok.com/docs/gateway/agent/cli
- https://ngrok.com/docs/gateway/agent/config/v3
- https://ngrok.com/docs/pricing-limits/free-plan-limits
