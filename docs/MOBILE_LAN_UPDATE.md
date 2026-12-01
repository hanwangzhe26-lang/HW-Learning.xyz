# 手机验收与页面加载恢复

## 本次变更

- HTML 自带启动提示和重新加载链接；入口脚本无法下载时仍有文字可见。
- 路由资源加载时显示提示，15 秒后显示慢加载状态。脚本失败后显示错误和重新加载按钮；重新加载不会重放表单提交。
- `APP_ENV=lan` 仅接受明确的 RFC1918 IPv4 HTTP 地址和 1024—65535 端口，且要求测试素材标志。保留登录、角色、课程权限和 CSRF 来源校验；仅允许 demo 订单。
- 局域网模式 API 拒绝旧公网域名的 Host；本地健康检查仍可用。
- `scripts/lan_preview.py` 复用 `.env.preview.json`、现有 Docker 项目及数据卷；不修改原启动器、Compose、Dockerfile 或原有密码。

## WSL 启动

先在旧 SSH 隧道窗口按 Ctrl+C，关闭旧公网入口。手机和电脑连接同一 Wi-Fi（不要使用开启客户端隔离的访客网络）。

```bash
cd "$HOME/HW-Learning.xyz"
python3 scripts/lan_preview.py --build
```

脚本从 Windows 实体网卡读取私有 IPv4 地址。存在多个地址时需要选择连接手机同一网络的地址，也可显式传 `--host 192.168.x.x`。

Windows 会弹出 UAC 管理员提示，这是添加端口转发和防火墙规则所需的系统权限。规则只监听所选 Windows IPv4 的 8089 端口，只允许 LocalSubnet。转发目标为 Windows `127.0.0.1:8088`，通过原有 WSL localhost 转发进入网站；不开放数据库或 API 端口，不需要更换 WSL 网络模式。

必须先通过 WSL 健康检查和 Windows localhost 检查，才会修改转发。配置失败不宣称成功。已有其他程序占用端口时停止；不覆盖未知转发规则。Windows 局域网地址检查成功不代表手机已通过验收，需要实际用手机登录、兑换、打开课程和后台。

手机统一使用脚本打印的 `http://电脑IP:8089`，后台为 `/admin`。电脑也可用同一个地址；不要混用 localhost 提交表单。沿用测试账号，只用测试素材。

这是 HTTP 局域网测试，不能作为正式互联网部署或数字资产保护验收。WSL/Windows 端口转发若受系统策略限制，脚本会失败并保留诊断输出，不能保证所有设备预先可用。

后续启动无需构建：

```bash
python3 scripts/lan_preview.py
```

停止并删除本脚本创建的 Windows 规则（再次需要 UAC）：

```bash
python3 scripts/lan_preview.py --stop
```

保留数据库和视频卷。电脑 IP 发生变化时先停止旧入口，再重新启动。原公网启动器仍保留，可在停止局域网预览后使用。

## 验证范围

已覆盖真实路由懒加载等待、失败和恢复，LAN 来源校验、HTTP 登录及 cookie 标志、跨来源写请求拒绝，以及启动器配置保留和 Windows 检查失败分支。Windows UAC、portproxy、防火墙和手机真实网络必须在用户 WSL/Windows 上验证；开发执行环境没有 Windows，不能替代该步骤。

## LAN 启动初始化修订

容器在启动 API 前执行 `scripts/bootstrap.py`。该入口现在显式允许已通过运行模式校验的 `lan` 测试模式；保留原管理员及密码，不重新分配权限。回归测试会以 LAN 环境实际执行初始化子进程，再验证该管理员登录，避免只测试 API 导入而遗漏容器前置步骤。
