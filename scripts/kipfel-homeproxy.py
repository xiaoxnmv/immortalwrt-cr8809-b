"""Apply CR8809-only changes to fresh feeds pinned in feeds.conf."""
from pathlib import Path


def change(path, old, new):
    data = path.read_text(encoding="utf-8")
    if data.count(old) != 1:
        raise ValueError(f"Review changed feed {path}: {old!r}")
    path.write_text(data.replace(old, new), encoding="utf-8", newline="\n")


hp = Path("feeds/luci/applications/luci-app-homeproxy")
sb = Path("feeds/packages/net/sing-box/Makefile")
change(sb, "PKG_VERSION:=1.14.3\n", "PKG_VERSION:=1.14.10\n")
change(sb, "9a8e3712a5f611ad95f1d16874bbdcdffbd3b8eed16dae2d71ce7042a33c3386",
       "c7c296e8fd4dea034a05faf1e6b745bf7fb3575558fdf8c76924e9113a8b7056")
# Remove the unused full variant's conditional Chromium dependency too.
change(sb, " +SING_BOX_BUILD_NAIVE_OUTBOUND:libcronet", "")
change(sb, " +SING_BOX_TINY_BUILD_NAIVE_OUTBOUND:libcronet", "")
change(sb, "config SING_BOX_BUILD_NAIVE_OUTBOUND\n  def_bool y",
       "config SING_BOX_BUILD_NAIVE_OUTBOUND\n  def_bool n")
change(hp / "Makefile", "+sing-box ", "+sing-box-tiny +ucode-mod-math ")
init = hp / "root/etc/init.d/homeproxy"
change(init, "start_service() {", """start_service() {
    # Never take over DNS or start a second client during migration.
    if [ -x /etc/init.d/kipfel ] && /etc/init.d/kipfel enabled; then
        logger -t homeproxy "Existing kipfel service enabled, skipping startup"
        return 1
    fi
    if ps w | grep -q "[s]ing-box run "; then
        logger -t homeproxy "Another sing-box process is running"
        return 1
    fi""")
change(init, 'procd_open_instance "sing-box-c"',
       'procd_open_instance "sing-box-c"\n\t\tprocd_set_param env GOMEMLIMIT=24MiB GOMAXPROCS=2')
cfg = hp / "root/etc/config/homeproxy"
change(cfg, "option routing_mode 'bypass_mainland_china'", "option routing_mode 'global'")
change(cfg, "option routing_port 'common'", "option routing_port ''")
