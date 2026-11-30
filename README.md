# 弘文寰宇 HW Learning V0.1

最新界面与上传修订见 [docs/UI_UPLOAD_UPDATE.md](docs/UI_UPLOAD_UPDATE.md)：管理员页面采用 8 MiB 分片，支持总大小 500 MiB；历史整文件接口的预览限制仍保留。需重建前后端镜像才能生效。

这是 Vue 3 + TypeScript + FastAPI + SQLAlchemy 2 + PostgreSQL 的真实业务应用。数据库、课程、手工订单、码、权益、播放会话、学习进度及审计记录均持久化。电商只用人工模式；腾讯云适配器明确返回 NOT_CONFIGURED。

**仅供本地开发及明确的临时公网测试，不是已上线的防盗版产品。** 普通浏览器收到的是可解码数据；不声称防下载、DRM 或收回已缓存内容。支持local与显式preview测试模式；production等正式模式仍拒绝本地视频。preview要求HTTPS、PREVIEW_TEST_MEDIA_ONLY=1且只允许demo订单。

## 当前验证结果

最新验收详见 `docs/FINAL_ACCEPTANCE.md`，你的验证步骤见 `docs/USER_VERIFICATION.md`，前轮手机修订见 `docs/MOBILE_AVAILABILITY_REVIEW.md`，前轮记录见 `docs/SECURITY_REVIEW.md`，历史见 `docs/TEST_RESULTS.md`，限制见 `docs/UNFINISHED.md`。后端62项、前端17项测试通过；23项HTTP业务检查及重启持久化通过。375/390px独立CSS视口已实际检查；375px兑换、20秒视频解码/进度保存、旧会话恢复和演示退款撤权已在浏览器完成。未代表真实手机/Safari验收；授权管理员完整手机表单及Docker未执行；Nginx原生实际链路与备份恢复已通过。

## 临时公网预览（个人电脑启动）

已准备 `python scripts/public_preview.py`，需先安装并启动Docker Desktop和Python3.12+。完整步骤与实际阻塞见 `docs/PERSONAL_PREVIEW.md`。当前工作区无Docker且隧道接口403，**尚未生成有效公网链接**；不能把启动器准备完成写成发布成功。

## 路线 A：本地开发（Linux x86_64、Python 3.12、Node 22+、ffmpeg）

在项目根目录执行；每步检查退出码再继续，不使用自动提前退出脚本。

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r backend/requirements.lock
npm ci --prefix frontend
python scripts/local_setup.py
```

编辑新建的 `.env`，设置自行选择的 `HW_ADMIN_USERNAME` 与至少 12 位的 `HW_ADMIN_PASSWORD`。不要使用正式平台的账号密码。需要三门示例课程和人工店铺映射时设置 `HW_SEED_DEMO=1`；否则保持 0。演示视频由 ffmpeg 本地生成，页面不预置虚假购买和权益。

```sh
python scripts/serve.py
```

统一启动器在同一运行环境启动 PostgreSQL 16、迁移、FastAPI 和 Vite。默认访问 `http://localhost:5173`，后台 `/admin`，API 文档 `/api/docs`，健康检查 `/api/v1/health`。使用 `http://127.0.0.1:5173` 时，应把 APP_ORIGIN 改为相同 Origin；受保护写请求要求完全匹配。工作区托管预览使用传入的 `--port`，启动器会匹配该本地预览 Origin。

私有媒体为 `data/private-media`，本地数据库为 `data/postgres`。数据库仅绑定本机 127.0.0.1:55432；开发内置实例采用本机 trust，仅供单人本地环境，不能用于多租户主机或互联网部署。禁止开放此端口。用系统 PostgreSQL 时，设置 `.env` 的 DATABASE_URL，并设置环境变量 `HW_EMBEDDED_PG=0`。

停止：在统一启动器终端按 Ctrl+C，依次停止 Vite/API/PostgreSQL。再次启动会保留数据和原片。初始化完成后可从 `.env` 移除管理员明文凭据；既有管理员密码不会被 bootstrap 重置。

## 路线 B：Docker Compose（本机演示）

要求 Docker Engine 与 Compose v2。复制 `.env.example` 为 `.env`，替换所有 REPLACE 占位值，设置独立随机 CODE_HMAC_KEY 和数据库密码；DATABASE_URL 中密码要与 POSTGRES_PASSWORD 一致，特殊字符需进行 URL 编码。初次初始化可设置管理员账号与密码。APP_ORIGIN 保持 `http://localhost:8080`。

```sh
docker compose up --build -d
docker compose logs --tail=100 api
```

访问 `http://localhost:8080`。仅 web 绑定本机 8080，API/db 不映射宿主公网端口。独立卷 pgdata / private_media 保存业务与原片。

```sh
docker compose down
```

不要使用 `down -v`，除非明确要删除演示数据。此配置不是正式付费原片的生产部署；正式部署须先完成云加密适配器、HTTPS、凭据与真实渠道验收。

## 演示业务闭环

1. 管理员登录，资产库上传有效 H.264 MP4 测试视频。
2. 新建课程、课时，关联资产并发布。
3. 商品映射页新增人工店铺，再映射外部 SKU 至内部课程。
4. 订单页录入 `demo` 或 `manual` 订单（整数分、每行数量 1），核验付款并填写依据。
5. 生成一次性兑换码；明文仅响应一次。未用码遗失时作废后重发，不读取历史明文。
6. 新学员注册登录后兑换，进入我的课程与学习页。进度自动保存，30 秒心跳，120 秒租约；同账号默认一个有效播放会话。
7. 后台整订单行退款，填写原因；撤销该行权益与会话，未用码作废。另一笔同课程有效购买保持独立。
8. 学员重新请求媒体或播放授权被拒绝；有第二笔合法权益时可重新申请新播放会话。

## 角色初始化

公共注册只创建学员。超管由本地脚本初始化；不开放管理员注册。资产管理员能管理课程与原片，运营员核单发码、退款撤权但无原片访问权，审计员只读日志。超管可以调用 PATCH `/api/v1/admin/users/{id}/roles` 分配角色，必须填写原因。UI 暂无角色分配表单；详见 API 文档。

## 测试

必须先真实收集，再运行。自动测试使用单独的 `data/test-postgres` 数据库目录，不写入演示 PostgreSQL。测试视频为 data/demo.mp4，测试媒体保存到 data/test-private-media，与预览原片隔离；测试会创建真实持久化记录（不是接口 mock）。

```sh
python scripts/serve.py --test --collect-only -q
python scripts/serve.py --test -q -s
npm run test --prefix frontend
npm run build --prefix frontend
```

真实 HTTP 测试须先设置本地管理员凭据、`HW_SEED_DEMO=1`。它在演示数据库产生明确带 DEMO/HTTP 标记的记录，随后确认退款，并重启 PostgreSQL 和 API 验证持久化。

```sh
python scripts/serve.py --http-check
```

该测试在完成重启验证后会下架本测试脚本明确标识的 HTTP 演示课程，保留记录与审计。它是 HTTP/API 验收，不等于真实浏览器点击或解码测试。浏览器与手机尺寸结果见 docs/MOBILE_AVAILABILITY_REVIEW.md。

## 迁移、备份与恢复

单实例迁移由启动器在服务开始前执行。`backend/migrations/versions/0001_initial.py` 是固定 DDL 快照，`schema.sql` 可审阅初始外键、约束与索引。`0002_password_mode.py`保留旧密码裁剪兼容；新注册和改密后的密码逐字符精确匹配。自行管理数据库时，先设置 `.env`，执行 `python scripts/run_backend.py scripts/migrate.py`。

备份前停止写入。在本机安装的 pg_dump 与数据库主版本一致；执行 pg_dump 自定义格式备份，另行备份 private-media 与 HMAC 密钥（密钥不能和公开源码一起保存）。Compose 示例：

```sh
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > hwlearning.dump
```

原片卷使用运维备份工具复制；恢复应同时还原数据库、媒体与对应版本的 HMAC 密钥，然后校验资产 SHA-256。隔离测试库的pg_dump/pg_restore与私有媒体哈希恢复已实际演练，见FINAL_ACCEPTANCE；生产跨主机灾备/PITR仍未验证。切换 CODE_HMAC_KEY 会使已有兑换码无法验证；V0.1 固定 key_version=v1，密钥轮换尚未实现。

## 源码交付

工作区提供完整项目目录。另附未压缩的 `HW_Learning_V0.1_Source.json` 与 `restore_hw_learning.py`，不包含 node_modules、数据库、视频、密码、令牌或当前 `.env`。

```sh
python restore_hw_learning.py HW_Learning_V0.1_Source.json ./hw-learning
```

还原器逐文件校验 SHA-256，拒绝覆盖非空目录，然后按本页启动。生产构建可在本地重新生成。

## 应用可用性配置

`.env.example`列出入口并发、IP速率、密码计算槽及可信代理范围。普通JSON默认64KiB，资产默认500MiB；上传在解析体前检查权限。仅配置真正代理的网段，禁止信任所有来源的X-Forwarded-For。密码计算繁忙/数据库锁等待超时返回503和Retry-After，已有课程权益不因此变更。拒绝审计按IP/类型/状态每分钟采样首条；成功业务审计不采样。进程预算、实际异常测试与部署限制见手机验收报告。

本地响应式验收页为 `/__qa/responsive`，两个实际应用视口375/390px；仅Vite开发服务存在。可选的 `HW_BROWSER_DELIVERY=1` 只为本地人工验收准备标记DEMO的订单和素材；详见脚本及验收报告，默认关闭，正常启动不需要。

## 补充验收命令

在官方软件包Nginx可用、前端已构建、本地管理员配置完备时执行 `NGINX_BIN=/absolute/path/to/nginx python scripts/proxy_acceptance.py`。它运行生产静态前端与真实代理/数据库闭环，并在隔离data/proxy-qa中备份恢复比较，不修改用户预览数据库。当前环境已执行；不代表Docker镜像验收。请求体总接收默认20秒，上传180秒，每IP普通/上传合计并发16；可通过.env.example中的配置调整，需结合共享出口真实负载。
