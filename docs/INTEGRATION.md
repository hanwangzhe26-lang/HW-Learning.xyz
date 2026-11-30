# 后续适配器接入点

`backend/app/adapters.py` 定义 VideoProvider / ChannelAdapter 协议。本期 LocalPrivateVideoProvider 真实实现上传、状态、受保护媒体许可、逐请求撤权与删除；ManualChannelAdapter 表达人工核单与复制交付，绝不伪造自动发货。

TencentVodProvider、TaobaoAdapter、DouyinAdapter、XiaohongshuAdapter 均为明确 NotConfigured 占位，不调用外部 API、签名或猜测官方字段。V0.1 不提供 webhook 接收路由，integration_events 仅是去重结构预留。模式为 manual / not_connected；本期不允许 connected，避免误导。

接入正式视频前，需要选择 provider、上传原片、查询转码状态、服务端签发官方播放许可、前端安全播放器接入、确认 provider 撤销能力。保留 provider_file_id，不保存公开原片 URL；配置未完成时拒绝授权，不能回退明文。当前 API 直接构造本地 provider，切换正式 provider 的工厂、配置与播放器尚未实现，不是设置一个环境变量即可上线。

接入电商前，需要实际获批权限与官方文档、签名/消息验签、可信状态查询、店铺身份校验、事件去重、订单规范化、允许的履约方式及退款同步。复用内部商品映射、订单行、码与权益事务；平台渠道连接测试通过后才允许状态 connected。不包含商城支付。

密钥轮换、异步队列、平台失败重试与 webhook 死信处理均待正式接入时单独设计验证，不把本地演示当成已实现。
