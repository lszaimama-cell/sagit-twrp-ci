#!/usr/bin/env python3
"""Extract the kernel (Image.gz-dtb) from a legacy Android boot.img (header v0).

Usage: python3 extract_kernel.py boot.img kernel/Image.gz-dtb
"""
import struct
import sys


def main(src: str, dst: str) -> None:
    data = open(src, "rb").read()
    if data[:8] != b"ANDROID!":
        sys.exit("not an Android boot image (magic mismatch)")

    kernel_size = struct.unpack_from("<I", data, 8)[0]
    ramdisk_size = struct.unpack_from("<I", data, 16)[0]
    page_size = struct.unpack_from("<I", data, 36)[0] or 2048
    header_version = struct.unpack_from("<I", data, 40)[0]

    if header_version != 0:
        sys.exit(
            f"header version {header_version} is not v0; "
            "use `magiskboot unpack boot.img` and copy `kernel` instead"
        )

    offset = page_size
    kernel = data[offset:offset + kernel_size]
    if len(kernel) != kernel_size:
        sys.exit("truncated boot.img (kernel size mismatch)")

    with open(dst, "wb") as f:
        f.write(kernel)
    print(
        f"wrote {len(kernel)} bytes to {dst} "
        f"(header v0, page_size={page_size}, ramdisk={ramdisk_size})"
    )


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: extract_kernel.py <boot.img> <out-kernel>")
    main(sys.argv[1], sys.argv[2])
