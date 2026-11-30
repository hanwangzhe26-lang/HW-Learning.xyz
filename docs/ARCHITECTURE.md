# 架构与数据流

Vue 3 / Router / Pinia 学员端与运营端，通过同源 `/api/v1` 访问 FastAPI。后台使用 Element Plus 对话框与反馈；其余品牌控件使用 CSS 设计令牌。Vite 开发代理与 Nginx 容器代理均将 API 请求转发至 API 服务。SQLAlchemy 使用 PostgreSQL；Alembic 固定初始结构与0002密码兼容迁移，不以 SQLite 替代并发语义。

实体包括 users、roles/user_roles、auth_sessions、courses、lessons、video_assets、channel_shops、product_mappings、orders/order_items、redeem_codes、entitlements、play_sessions、learning_progress、refunds、audit_logs、integration_events、rate_buckets。主键 UUID 字符串，UTC 时间，金额整数分。外部订单号限定于店铺；每行 quantity=1。课程权益保留购买来源，避免同课程另一购买被误撤权。

兑换码只保存 HMAC-SHA256，160bit 随机熵，首次发码响应才包含明文。登录令牌只保存 SHA-256。登录 Cookie HttpOnly / SameSite=Strict，HTTPS Origin 下设置 Secure。所有写 API 含 CSRF 双提交和服务器签名验证；Origin 存在时须匹配配置。数据库级限流跨进程共享，按分钟计数。

关键锁顺序：退款与兑换先订单行，再兑换码，再权益与相关会话；发码与作废也先锁订单行。播放创建先锁用户串行化同账号会话，再锁权益；退款不获取用户锁。心跳先锁权益，再锁会话。持久化约束包括一个订单行最多一个 unused/redeemed 码、订单行与兑换码最多一条权益、退款行与幂等键唯一。过期由查询实时检查，不依赖定时任务改状态。

本地文件名由服务端生成，streaming copy 计算 SHA-256，MP4 magic 与 ffprobe H.264 检查，不静态挂载。媒体请求绑定学员和原登录会话，逐次检查课程、课时、资产及有效权益。流每 64KiB 重新核验，退款后已进入 TCP/代理/浏览器的字节无法收回。浏览器每 30 秒心跳，120 秒租约。

审计日志事务性写入业务成功记录；拒绝记录按IP/类型/状态每分钟采样首条、使用独立小连接池和短超时，日志故障不改变原拒绝响应。审计记录不包含原始请求体、码、密码、物理路径或 Cookie。数据库触发器禁止 UPDATE / DELETE；DBA 仍拥有运维权限。API 不提供修改审计接口。异常参数统一 code/message/request_id。

当前没有公网 Python/PostgreSQL 托管环境；Sites Worker 运行时与指定 FastAPI/PostgreSQL/Docker 架构不匹配，本次未替换技术路线或发布成静态替身。源码与本机启动方案是交付基准。

外层ASGI入口限制体积、进程并发与可信IP速率；Argon计算单独限制并发。SQL连接池等待与语句/行锁时间有界，拥挤返回可重试503。入口缓存限制4096键、拒绝审计缓存2048键；预算及验证边界见MOBILE_AVAILABILITY_REVIEW.md。

慢体限制与响应流生命周期分离：普通体20秒、上传180秒，每IP普通/上传活跃合计16；体完成后不将接收超时用于长流断开等待。后台列表以请求代数丢弃过期响应。
