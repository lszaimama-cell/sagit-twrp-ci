# sagit TWRP CI（Android 17 / Linux 4.19）


现成的 sagit TWRP 设备树（`xiaomi-msm8998-devs/twrp_device_xiaomi_sagit`，
`android-12.1`）是 2022 年写的，和 Android 17 的布局差三处：

| 现象 | 原因 |
|---|---|
| 刷包报 Error 6 | 设备树 `TARGET_PREBUILT_KERNEL` 是 4.4 内核，没有 EROFS；而 `cust` 分区（/vendor）在 17 里是 EROFS。刷包时 updater 挂不到 /vendor 就返回错误 6。 |
| 进 TWRP 后 vendor 丢失 | 旧 fstab 把 `/vendor` 当 ext4 挂 `cust`；EROFS 分区挂不上，看起来就是 vendor 没了。 |
| data 解不开 / 格式不对 | 17 的 fstab 是 `fileencryption=aes-256-xts:aes-256-cts:v2`（FBE v2）+ `/metadata`（`oops` 分区）+ `quota,reservedsize=128M`；旧 fstab 是 FBE v1 (`ice`)。 |

TWRP 本身（twrp-12.1）的 `libfscrypt` 已有 FSCRYPT_POLICY_V2 相关代码，所以不是要重写
TWRP，而是把**内核、fstab、设备树配置**换成 17 这一套。

## 解密问题修复（recovery.log 分析）

`recovery.log` 里的关键报错：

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

对应两个 TWRP 12.1 的 bug，已在 `patches/` 里提供补丁，workflow 会自动应用：

1. **`patches/0002-recovery-reinit-fscrypt-keys-after-data-remount.patch`**
   `Setup_Data_Media()` 会卸载 `/data`，之后 `Decrypt_Device()` 重新挂载时没有重新初始化
   fscrypt 密钥。结果 `/data/system_de/0/spblob`、`/data/system/locksettings.db` 都变成不可见，
   日志表现为第二次读 spblob 时 `stat` 失败、handle 为空、`Can't open database`。
   补丁在 `Mount_By_Path("/data")` 后重新调用 `android::keystore::Decrypt_DE()`。

2. **`patches/0001-vold-fix-default-password-and-spblob-padding.patch`**
   - 无锁屏时默认密码 token 是 `default-password` 补零到 32 字节，原代码只拷 16 字节、
     其余是未初始化的栈内存，导致默认密码解密必然失败。补丁把整个 buffer 清零。
   - spblob 文件名是 handle 补零到 16 位十六进制，原代码只试了 0/1/2 个前导零；
     补丁改为遍历 0~16 个前导零。

3. **`patches/0003-recovery-reload-fscrypt-keys-on-data-mount.patch`**
   `/data` 在挂载页被卸载后，重新挂载时 TWRP 不会重新安装 fscrypt 密钥；反复挂载/卸载
   会导致解密状态丢失。补丁在 `TWPartition::Mount()` 成功挂载 `/data` 后重新调用
   `android::keystore::Decrypt_DE()`，从 session keyring 恢复 DE/CE 密钥。

4. **充电状态**：4.19 内核的 `bms` 节点没有可用的 `status`，充电状态在 `battery` 节点；
   工作流里的 `TW_CUSTOM_BATTERY_PATH` 已从 `/sys/class/power_supply/bms` 改为
   `/sys/class/power_supply/battery`，容量和充电状态都从 `battery` 读取。

重新跑 Actions，刷入新 `recovery.img` 后再抓一次 `/tmp/recovery.log` 验证。如果设备**有锁屏**，
第一次 `Get_Password_Data` 仍找不到 `.pwd`，需要再确认 `locksettings.db` 里的 `sp-handle`
和 `/data/system_de/0/spblob/<handle>.pwd` 是否对应。

## 文件

- `.github/workflows/build.yml`：Actions 工作流（免费 runner 可跑，约 1~2 小时）
- `fstab/recovery.fstab`、`fstab/twrp.fstab`：按 4.19 ROM 的 fstab 改好的两套 fstab
- `scripts/extract_kernel.py`：从 ROM 的 boot.img 提取内核（legacy v0）
- `patches/`：TWRP 解密修复补丁（vold / recovery）
- `kernel/Image.gz-dtb`：**需要你放**（从 ROM 的 boot.img 里提出来的 4.19.325 内核）

## 使用步骤

1. 新建一个 GitHub 仓库（public，Actions 免费 6 小时/任务），把本目录推上去。
2. 从 LineageOS 24 sagit ROM zip 里拿 `boot.img`，提取内核：

   ```bash
   unzip -p lineage-24.0-*-sagit.zip boot.img > boot.img
   python3 scripts/extract_kernel.py boot.img kernel/Image.gz-dtb
   zcat kernel/Image.gz-dtb | strings | grep -m1 'Linux version'   # 看到 4.19.325 才对
   git add kernel/Image.gz-dtb && git commit -m kernel && git push
   ```

3. 仓库 Actions → `Build TWRP for sagit (Android 17 / Linux 4.19)` → Run workflow。
4. 构建完在 Artifacts 下载 `twrp-sagit-android17-4.19/recovery.img`。
5. 先不动分区测试：`fastboot boot recovery.img`（被拒绝的话就 `fastboot flash recovery recovery.img`，原 recovery 先备份）。

## 进 TWRP 后的检查清单

- 能正常挂载 `/vendor`（`ls /vendor` 有东西）→ erofs 生效
- `cat /etc/recovery.fstab` 看到 erofs、`/metadata`、`...:v2`
- 尝试解密 /data（FBE v2）；如果解不开，先确认 `/data/unencrypted/key/version` 存在
- 尝试刷 ROM zip；失败就抓 `/tmp/recovery.log`（看 updater 报错在哪一步）

## 已知风险（实话）

- 解密 FBE v2 依赖 qcom keymaster（树里带的 keymaster 3.0 blob）和 4.19 内核的 fscrypt 支持，
  blob 与内核的配合只能上机验证；TWRP 12.1 的 `fileencryption=` 解析对 `:v2` 后缀处理得比较老。
- `reservedsize=128M` 在 TWRP 里格式化时不一定会带上；刷完系统若报 data 异常，用 ROM 自带
  recovery 做一次 format data。
- LineageOS 24 的 OTA zip 如果还报 Error 6，看 recovery.log 里 updater 的输出，这就不一定
  是内核/fstab 的问题了；这种情况下用 ROM 自带 rec（userdebug）adb sideload 是最稳的。
- 4.19 内核若把某些驱动做成独立模块（vendor/lib/modules），recovery 里没有加载，可能需要
  在 device tree 里加 insmod；先用 `fastboot boot` 验证最直接。

## 备选

如果只要“能刷 17 的包”的 rec，直接用 ROM 树编 LineageOS 24 recovery（同一套 4.19 内核、
同源 fstab、同源 FBE v2），在 Actions 里跑：

```bash
repo init -u https://github.com/LineageOS/android.git -b lineage-24.0
# 加你的 local manifest（device/xiaomi/sagit、msm8998-common、4.19 kernel）
source build/envsetup.sh
lunch lineage_sagit-userdebug
mka recoveryimage
```

这套是 ROM 作者验证过的组合，TWRP 的额外功能（备份、文件管理）才需要上面那套补丁。
