适用于已确认的 CR8809 B、YT921x 交换机和 116 MiB 合并 rootfs。

集成中文 HomeProxy、ucode math 依赖、sing-box 1.14.10 精简核心、24 MiB 内存软限制和版本查询兼容的启动检查。默认中国无线地区，区分 2.4 GHz 和 5 GHz。

构建已核查 UBI 与 sysupgrade 内容一致、硬件文件、原 R6 设备树、无线固件及依赖，并在 QEMU 下执行 ucode math 和代理核心检查。硬件启动及实际网络行为仍以目标设备测试为准。

升级前备份配置。正在使用的大分区系统通过后台上传 sysupgrade.bin 并保留设置。factory.ubi 用于已确认的 U-Boot 恢复入口。请阅读随附 UPDATE.md。

公开固件不含节点、订阅、管理员密码和 Wi-Fi 密码。
