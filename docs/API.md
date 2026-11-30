# API 使用

运行后 OpenAPI：`/api/openapi.json`，交互文档 `/api/docs`，所有业务路由前缀 `/api/v1`。完整路由以随源码交付的 `openapi.json` 为准。

调用写接口前 GET `/auth/csrf`，保留返回 Cookie，并将 csrf_token 放入 `X-CSRF-Token`。注册后调用 login 获取 HttpOnly 会话 Cookie。所有认证与角色由服务端核验，不接受客户端 user_id 或 role 作为身份依据。

- 公共：health、auth/csrf、auth/register、auth/login、courses 列表和公开详情。
- 学员：auth/me、logout、password/change、sessions、sessions/revoke-others、me/courses、redeem、lessons/{id}/play-sessions、media/{session_id}、play-sessions/{id}/heartbeat 和 end、lessons/{id}/progress GET/PUT。
- 超管/资产：admin/courses GET/POST/PATCH，courses/{id}/lessons GET/POST，lessons/{id} PATCH，assets GET/POST，assets/{id}/source GET（仅资产角色），assets/{id} DELETE（要求 reason、无关联课时）。
- 超管/运营：admin/shops、product-mappings GET/POST/PATCH，orders GET/POST，order-items/{id}/verify-payment、redeem-codes、refunds，redeem-codes/{id}/void，entitlements/{id}/revoke，users/{id}/status。
- 只读审计及对应业务角色可查询其业务数据；audit-logs 仅超管/审计员。超管 PATCH users/{id}/roles，输入 roles 数组与 reason。

后台分页 `p` 从 1 开始，每页 20；公开课程每页 12。课程按标题搜索；用户按用户名；订单按外部订单号；权益按学员、课程或订单；兑换码按状态；审计按 action。课程、课时、资产接口不会泄露 private_object_key。

JSON 错误结构 `{code,message,request_id}`；常见 401 未登录、403 权限、404 不存在、409 业务状态或唯一性冲突、422 字段/视频格式、429 限流。Range 支持首尾与后缀；无效/多段范围返回 416。创建接口正常为 201，其余一般为 200。媒体为 200 或 206；源片导出只有资产角色可访问，访问写审计。

订单 source 限 manual/demo，店铺不能在本期设置 connected。金额为整数分，数量只接受 1。退款只支持整行；external_refund_id 全局唯一且重复同一行返回原结果。发码明文仅一次；无法找回，只可对未消费码作废后重新生成。progress 完成状态由服务端按时长 95% 判定。
