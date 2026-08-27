-- 三期:用户 Bark 推送配置(Bark app 自建推送管道,后续购入 APNs 证书
-- 时再加 device_token 列与 send_apns 分支,本迁移不动那部分)。
-- bark_url 存完整地址(如 https://api.day.app/<device_key>),仅 https 且
-- 拒绝内网目标(服务端校验);非空 + bark_enabled 才会发送。
ALTER TABLE public.users
    ADD COLUMN bark_url text,
    ADD COLUMN bark_enabled boolean NOT NULL DEFAULT FALSE,
    ADD COLUMN bark_notify_chat boolean NOT NULL DEFAULT TRUE;
