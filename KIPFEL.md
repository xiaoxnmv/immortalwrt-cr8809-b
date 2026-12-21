# Kipfel CR8809 B 定制构建

仅维护在用户自己的 fork；不向上游提交。
目标：CR8809 Ver B、YT9215、mtd15 116MiB 合并 rootfs。
默认简体中文，内置 sing-box、TUN、nft TProxy/socket，使用公开 Bootstrap 界面。
固定 feeds 版本，不依赖作者的私有仪表盘软件源。
Wi-Fi 名称 kipfel-vpn；干净刷写且没有密码时禁用无线，避免开放热点。
不含订阅、节点、密码或设备校准数据。代理需要配置后才工作。

Actions → Kipfel CR8809 B Chinese firmware → Run workflow。
构建产物包含 factory.ubi、sysupgrade.bin、initramfs、校验表和构建配置。
这是实验性本地适配；编译成功不代表实机验证成功。现有 r6 已实机启动，
本分支增加的单分区升级路径仅经过模拟测试，尚未实机升级验证。
首次测试通过网页 U-Boot 只写系统固件，保留引导、分区表和ART。
必须保留现有 Nwrt 恢复镜像及本机备份，不能将镜像用于其他板型。
内核模块只能使用本构建匹配版本，不能混装上游 snapshot kmod。
