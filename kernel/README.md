# kernel/Image.gz-dtb

把 Android 16/17（4.19.325）ROM 里的内核放到这里，文件名固定为 `Image.gz-dtb`。

提取方法（二选一）：

```bash
# 方式 A：本仓库自带脚本（仅支持 legacy boot header v0，Mi 6 是 v0）
unzip -p lineage-24.0-*-sagit.zip boot.img > boot.img
python3 scripts/extract_kernel.py boot.img kernel/Image.gz-dtb

# 方式 B：magiskboot
magiskboot unpack boot.img
cp kernel kernel/Image.gz-dtb
```

确认版本：

```bash
zcat kernel/Image.gz-dtb 2>/dev/null | strings | grep -m1 'Linux version' \
  || strings kernel/Image.gz-dtb | grep -m1 'Linux version'
# 期望看到 4.19.325
```

这个文件不进 git 也行（用 Git LFS 或直接提交 10~20MB 的二进制都可以）。
