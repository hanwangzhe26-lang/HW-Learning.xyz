# 个人开发者式临时公网预览

当前提供的是完整业务网站的临时预览启动器，不是企业部署，也不是静态替代页面。前端、FastAPI、PostgreSQL、私有测试视频、订单、兑换、退款与审计均继续运行。

## 当前真实状态

- 代码已加入APP_ENV=preview、独立Compose文件、启动器和前端提示。
- 真实收集后：后端62项通过，1条第三方pytest弃用警告；前端17项通过；类型检查与生产构建通过。
- 新增测试覆盖：显式测试模式、HTTPS Origin约束、正式部署仍拒绝本地播放器、预览密码无损私有保存、隧道输出URL校验、只接受demo订单，以及HTTPS语义下Secure/HttpOnly/SameSite登录Cookie。
- Compose YAML与独立卷/未公开数据库端口静态校验通过。原生Nginx加载预览可信IP配置的nginx -t通过；不是Docker运行测试。
- 工作区访问https://api.trycloudflare.com时收到HTTP403及“Your request was blocked.”；未成功创建公网隧道，也没有可以交付的有效公网URL。没有修改网络权限或绕过限制。
- 当前工作区没有Docker。运行启动器返回明确的缺少Docker提示，退出1，没有宣称发布成功。Docker镜像构建、实际隧道、真实手机访问仍待在操作者电脑运行。

## 你电脑需要什么

1. Python 3.12或更新版本，用于还原源码和运行启动器；无需在Windows安装PostgreSQL、Node或项目Python依赖，这些由容器承担。
2. 安装并启动Docker Desktop，使用Linux容器；按官方要求启用对应WSL2/虚拟化条件。Linux可使用Docker Engine和Compose v2。
3. 可访问Docker镜像仓库与Cloudflare Tunnel的正常网络。无法保证每个地区/校园网均可用；连接被阻止时应停止诊断，不关闭安全软件或绕过网络策略。

Docker官方安装：https://docs.docker.com/desktop/setup/install/windows-install/
Cloudflare临时隧道说明：https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/

临时隧道不需要Cloudflare账号或自有域名；地址随进程停止失效，无稳定运行保证。它不是长期托管：电脑关机、休眠、网络断开或关闭窗口都会影响公网访问。任何知道URL的人均可访问站点入口，但后台仍需管理员登录、视频仍需有效课程权益。只使用演示信息。

## 从交付文件开始（Windows PowerShell示例）

将最新版HW_Learning_V0.1_Source.json和restore_hw_learning.py下载到同一个文件夹，在该文件夹打开终端。不要还原覆盖旧项目；示例目录必须不存在或为空。

```powershell
python restore_hw_learning.py HW_Learning_V0.1_Source.json hw-learning-preview
cd hw-learning-preview
python scripts/public_preview.py
```

首次运行会要求自行设置测试管理员用户名、密码（至少12位，输入不显示）和确认密码。数据库密码与HMAC密钥安全随机生成；没有公开固定账号密码。请勿使用正式平台密码。

接着脚本会构建并启动db/api/web，等待本机服务就绪，启动Cloudflare临时隧道。取得实际随机地址后更新精确APP_ORIGIN、重建API，使登录Cookie启用Secure及写请求继续校验CSRF与Origin。只有公开/api/v1/health返回preview与PostgreSQL后才打印“临时公网预览已通过健康检查”和真实地址；健康通过不代表完整业务验收。

用电脑或手机打开实际打印的HTTPS地址，后台为该地址下/admin。管理员使用刚才自行设置的凭据；学员从注册页创建独立测试账号。按USER_VERIFICATION.md逐项检查。课程有本机生成的测试素材，未制造购买、兑换或权益。发码仍须人工录入demo订单并核单。

首次构建会下载镜像与依赖；耗时取决于电脑和网络。Docker镜像仍采用官方标签；其中cloudflared为latest，可随上游变化，未声称镜像digest已锁定或容器链路已验收。

## 停止、再次运行与保留数据

在启动窗口按Ctrl+C。脚本停止并移除本次预览容器，不带-v，因此命名卷保留；下一次用同一目录运行同一命令，会使用原来的测试数据库/视频，临时域名通常变化。

意外关闭后可执行：

```powershell
python scripts/public_preview.py --stop
```

私有配置在项目根目录.env.preview.json，包含管理员密码与密钥，已从Git和Docker构建上下文排除。不要分享、上传或删除它；丢失后不能靠重新生成密钥继续验证原来的兑换码，也不能用新数据库密码连接旧卷。Windows使用用户目录ACL保护文件；Linux/macOS设置0600。不要在同一台电脑同时运行两个本项目预览启动器。

独立项目名hw-learning-preview，卷preview_pgdata/preview_media，与原本地环境及普通compose.yaml隔离。数据库/API不发布宿主端口；仅web绑定127.0.0.1:8088。若端口或172.30.242.0/24网段冲突，Docker会明确报错；需核实冲突后同步修改配置，不能静默复用别的数据库。

## 测试限制与安全边界

- 所有页面显示临时测试提示；本模式只接受source=demo订单，上传上限50MiB。对素材是否有权使用仍需操作者确认，不能从配置标记推断已验证版权或阻止所有原片上传。
- 只信任固定隧道容器172.30.242.4提供的CF-Connecting-IP，防止所有访客被混成一个隧道IP限流；非该来源的同名头不受信任。完整Docker网络链路尚未实测。
- 正式production模式仍拒绝本地播放器；这次新增的是明确的临时测试例外，不代表云视频加密/DRM已完成。
- 暂不接入真实电商/收款，不能上传商业原片或真实客户数据。当前没有公网实际容量、长期可用性或绝对防下载保证。
- 工作区自身的127.0.0.1预览不是你手机可直接访问的公网地址；只有本脚本实际生成并通过健康检查的HTTPS地址才是本次临时入口。

## 源码与证据

脚本：scripts/public_preview.py；配置：compose.preview.yaml、infra/nginx.preview-realip.conf；运行约束：backend/app/environment.py。测试与构建证据为docs/evidence/public-preview-*.log。
