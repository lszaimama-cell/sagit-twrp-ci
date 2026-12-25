# sagit TWRP CI

给 Xiaomi Mi 6（sagit）构建 TWRP 3.7.1_12 recovery。
- Android 17：4.19 内核、FBE v2、`/metadata`
- Android 16：4.4.302 内核、FBE v1（`fileencryption=ice`）、无 `/metadata`

> 已验证（Xiaomi Mi 6，2026-12-25）：PIN 解密、充电状态、纯色启动第一屏正常。
> `/data` 反复挂载/卸载的 EEXIST 修复和 Android 16 版本尚待实测。

## 构建

1. 准备 `kernel/Image.gz-dtb`。没有的话工作流会按目标版本从 Release 下载：
   - Android 17：`kernel-4.19`
   - Android 16：`kernel-4.4`
   也可以从 LineageOS 24 sagit ROM 的 `boot.img` 提取：

   ```bash
   unzip -p lineage-24.0-*-sagit.zip boot.img > boot.img
   python3 scripts/extract_kernel.py boot.img kernel/Image.gz-dtb
   ```

2. Actions → `Build TWRP for sagit (Android 16 / 4.4, Android 17 / 4.19)` → Run workflow。
   - `rom` 选 `android17`：FBE v2 + `/metadata`（默认）
   - `rom` 选 `android16`：FBE v1（`fileencryption=ice`）+ 无 `/metadata` + 4.4 内核
3. 构建约 50～60 分钟，完成后在 Artifacts 下载 `twrp-sagit-<rom>-<kernel>/recovery.img`。

默认语言是中文（英文界面下解密页触摸会偏慢）。

## 刷入

```bash
fastboot boot recovery.img      # 先测试，不写分区
fastboot flash recovery recovery.img
```

TWRP 里用 dd：

```sh
of=$(readlink -f /dev/block/bootdevice/by-name/recovery)
dd if=/sdcard/recovery.img of="$of" bs=4M
sync
```

## 文件

- `patches/`：TWRP 解密、挂载和主题色修复补丁
- `splash/`：启动第一屏资源（只改 splash，不改主界面）
- `fstab/`：Android 17 的 recovery.fstab / twrp.fstab
- `fstab-a16/`：Android 16 的 recovery.fstab / twrp.fstab（`fileencryption=ice`）
- `scripts/extract_kernel.py`：从 boot.img 提取内核
- `kernel/Image.gz-dtb`：需要单独提供

## 已修问题

- 默认密码 token 未清零导致解不开
- `/data` 重新挂载后 fscrypt 密钥丢失，挂载/卸载反复切换后不解密
- spblob 文件名前导零处理不完整
- 充电状态改从 `/sys/class/power_supply/battery` 读取
- 带 PIN/密码解密时 keystore 数据库 WAL 文件未复制，导致 `key not found`
- `/data` 重新挂载时 fscrypt key 已存在（EEXIST）导致密钥重装失败，挂载/卸载后丢解密

## 注意

- 有锁屏设备若仍解不开，抓 `/tmp/recovery.log`，确认 `locksettings.db` 的 `sp-handle`
  与 `/data/system_de/0/spblob/<handle>.pwd` 对应。
- Android 16 必须使用 4.4.302 内核。内核由 `Build A16 4.4 kernel for sagit` 工作流构建，
  发布到 Release `kernel-4.4`。
- 格式化 data 时 `reservedsize=128M` 可能不带；刷完系统 data 异常就用 ROM 自带 recovery 格式化一次。
