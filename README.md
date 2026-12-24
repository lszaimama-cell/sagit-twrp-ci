# sagit TWRP CI（Android 17 / Linux 4.19）

为 Xiaomi Mi 6（sagit）构建可用的 TWRP 3.7.1_12 recovery，目标 ROM 是 Android 17（`uwu_sagit`）：
EROFS `/vendor`、FBE v2、Linux 4.19 内核。仓库本身只放构建配置、补丁和启动图，TWRP 源码在
GitHub Actions 里用 `twrp-12.1` minimal manifest 同步后现场编译。

## 当前状态

- TWRP：`3.7.1_12-Rosemary`，基于 `twrp-12.1` manifest
- 设备树：`xiaomi-msm8998-devs/twrp_device_xiaomi_sagit`（`android-12.1`）
- 内核：4.19.325（从 LineageOS 24 sagit ROM 的 `boot.img` 提取）
- 分区：`/vendor` 用 EROFS 挂 `cust`，`/metadata` 挂 `oops`
- 解密：FBE v2（`aes-256-xts:aes-256-cts:v2`），含默认密码和挂载/卸载 `/data` 的修复
- 充电状态：从 `/sys/class/power_supply/battery` 读取
- 启动第一屏：自定义人物图，只改 splash，不影响 TWRP 主界面

## 仓库结构

| 路径 | 作用 |
|---|---|
| `.github/workflows/build.yml` | Actions 工作流：同步 TWRP、套补丁、编译、上传 `recovery.img` |
| `fstab/recovery.fstab` | Android 17 的 AOSP 风格 fstab |
| `fstab/twrp.fstab` | TWRP 风格 fstab |
| `patches/` | TWRP 源码补丁（vold / recovery） |
| `splash/` | 启动第一屏资源：`splash.xml`、`splashlogo.png`、`splashbg.png` |
| `scripts/extract_kernel.py` | 从 ROM `boot.img` 提取内核（legacy v0） |
| `kernel/README.md` | 内核文件放置说明；`kernel/Image.gz-dtb` 需要单独提供 |

## 构建

在 GitHub 仓库的 Actions 里运行：

**Actions → `Build TWRP for sagit (Android 17 / Linux 4.19)` → Run workflow**

一次构建大约 50～60 分钟，完成后在 Artifacts 下载：

```
twrp-sagit-android17-4.19/recovery.img
```

### 内核文件

`kernel/Image.gz-dtb` 不随仓库提交。工作流会在该文件不存在时尝试从 Release 下载：

```
https://github.com/lszaimama-cell/sagit-twrp-ci/releases/download/kernel-4.19/Image.gz-dtb
```

如果这个 Release 也没有，就从 LineageOS 24 sagit ROM 的 `boot.img` 里提取：

```bash
unzip -p lineage-24.0-*-sagit.zip boot.img > boot.img
python3 scripts/extract_kernel.py boot.img kernel/Image.gz-dtb
zcat kernel/Image.gz-dtb | strings | grep -m1 'Linux version'
# 期望看到 4.19.325
```

确认后把 `kernel/Image.gz-dtb` 提交并 push，Actions 会重新构建。

## 刷入

先备份原 recovery。能 `fastboot boot` 就先不写分区测试：

```bash
fastboot boot recovery.img
```

不行再刷入：

```bash
fastboot flash recovery recovery.img
```

也可以在 TWRP 终端或已 root 的 Android 里用 dd（**确认 `of=` 路径正确**）：

```sh
# 在 TWRP 里
of=$(readlink -f /dev/block/bootdevice/by-name/recovery)
dd if=/sdcard/recovery.img of="$of" bs=4M
sync
```

```sh
# 已 root 的 Android
su -c 'dd if=/sdcard/recovery.img of=/dev/block/bootdevice/by-name/recovery bs=4M'
su -c sync
```

## 修复内容

`recovery.log` 里最初的现象：

```
Failed to Get_Password_Data
User 0 is not decrypted.
Attempting to decrypt FBE for user 0...
Unable to locate gatekeeper password file ...
Can't open database: unable to open database file
Failed to get secdis data
Failed to decrypt user 0
Unable to decrypt with default password.
```

对应修复：

1. **`0002-recovery-reinit-fscrypt-keys-after-data-remount.patch`**
   `Setup_Data_Media()` 会卸载 `/data`，之后 `Decrypt_Device()` 重新挂载时没有重新初始化
   fscrypt 密钥，导致 `/data/system_de/0/spblob`、`/data/system/locksettings.db` 不可见。
   补丁在 `Mount_By_Path("/data")` 后重新调用 `android::keystore::Decrypt_DE()`。

2. **`0001-vold-fix-default-password-and-spblob-padding.patch`**
   - 无锁屏时默认密码 token 是 `default-password` 补零到 32 字节，原代码只拷 16 字节，
     其余是未初始化栈内存，默认密码解密会失败；补丁清零整个 buffer。
   - spblob 文件名是 handle 补零到 16 位十六进制，原代码只试 0/1/2 个前导零；补丁遍历 0～16。

3. **`0003-recovery-reload-fscrypt-keys-on-data-mount.patch`**
   `/data` 在挂载页被卸载后，重新挂载时 TWRP 不会重新安装 fscrypt 密钥；反复挂载/卸载会
   导致解密状态丢失。补丁在 `TWPartition::Mount()` 成功挂载 `/data` 后重新调用
   `android::keystore::Decrypt_DE()`，从 session keyring 恢复 DE/CE 密钥。

4. **充电状态**
   4.19 内核的 `bms` 节点没有可用的 `status`，充电状态在 `battery` 节点。工作流里
   `TW_CUSTOM_BATTERY_PATH` 已改为 `/sys/class/power_supply/battery`，容量和充电状态都从
   `battery` 读取。

## 启动第一屏

`splash/` 里的资源会在编译前覆盖到 TWRP 的 `portrait_hdpi` 主题：

- `splash.xml`：只重排 splash 页面，去掉原来的灰色顶栏，人物居中
- `splashlogo.png`：透明背景的人物抠图
- `splashbg.png`：1080×1920 深色背景

只改 `splash.xml` 和 splash 图片，**不改 TWRP 主界面、菜单和图标**。

## 进 TWRP 后检查

- `ls /vendor` 有内容 → EROFS 挂载正常
- `cat /etc/recovery.fstab` 能看到 erofs、`/metadata`、`...:v2`
- `/data` 能正常解密；在 Mount 页反复挂载/卸载 `/data` 后仍可读
- 状态栏电池百分比正常，插电时显示充电标记
- 能刷 Android 17 ROM zip；失败时抓 `/tmp/recovery.log` 看 updater 报错

## 已知限制

- 目前验证的是**默认密码/无锁屏**路径。如果设备有锁屏且仍解不开，先抓 `/tmp/recovery.log`，
  确认 `locksettings.db` 里的 `sp-handle` 和 `/data/system_de/0/spblob/<handle>.pwd` 是否对应。
- TWRP 12.1 的基础代码比较老，Android 17 后续如果改 FBE/ABX/fstab 行为，可能还需要继续补补丁。
- `reservedsize=128M` 在 TWRP 里格式化时不一定带上；刷完系统若报 data 异常，用 ROM 自带
  recovery 做一次 format data。
- 4.19 内核若把驱动拆成独立模块，recovery 里没有加载，可能需要在设备树里加 `insmod`；
  先用 `fastboot boot` 验证最直接。

## 备选

如果只需要“能刷 Android 17 包”的 recovery，可以直接用 LineageOS 24 recovery（同一套 4.19
内核、同源 fstab、同源 FBE v2），TWRP 的额外功能（备份、文件管理、主题）才需要本仓库这套补丁。
