#!/usr/bin/env python3
"""
generate_source.py — 从 IPA 文件自动生成 LiveContainer apps.json
格式参考: https://github.com/oct-obus/app-source
配置通过 .env 文件管理，见 .env.example
"""

import json
import plistlib
import re
import ssl
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

SCRIPT_DIR = Path(__file__).parent


def load_env() -> dict[str, str]:
    """从 .env 文件读取配置，不依赖第三方库"""
    env = {}
    env_path = SCRIPT_DIR / ".env"
    if not env_path.exists():
        print(f"错误: 未找到 .env 文件，请复制 .env.example 为 .env 并填写配置")
        sys.exit(1)
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip("\"'")
        if key:
            env[key] = value
    return env


_env = load_env()

SOURCE_NAME = _env.get("SOURCE_NAME", "Local IPA Source")
SOURCE_IDENTIFIER = _env.get("SOURCE_IDENTIFIER", "com.local.ipasource")
BASE_DOWNLOAD_URL = _env.get("BASE_DOWNLOAD_URL", "")
IPA_DIR = Path(_env.get("IPA_DIR", "."))
OUTPUT_DIR = Path(_env.get("OUTPUT_DIR", "."))
ALIST_API_URL = _env.get("ALIST_API_URL", "")
ALIST_USERNAME = _env.get("ALIST_USERNAME", "")
ALIST_PASSWORD = _env.get("ALIST_PASSWORD", "")

if not BASE_DOWNLOAD_URL:
    print("错误: .env 中未设置 BASE_DOWNLOAD_URL")
    sys.exit(1)

# 是否启用 token 认证（三个 Alist 配置都填写时才启用）
USE_TOKEN = bool(ALIST_API_URL and ALIST_USERNAME and ALIST_PASSWORD)
ALIST_TOKEN = ""

OUTPUT_FILE = OUTPUT_DIR / "apps.json"
ICON_DIR = OUTPUT_DIR / "icons"


def url_with_token(base: str) -> str:
    """如果启用了 token 认证，在 URL 后拼接 ?token=xxx"""
    if USE_TOKEN and ALIST_TOKEN:
        return f"{base}?token={ALIST_TOKEN}"
    return base


def alist_login() -> bool:
    """调用 Alist API 获取下载 token"""
    api = ALIST_API_URL.rstrip("/")
    body = json.dumps({"username": ALIST_USERNAME, "password": ALIST_PASSWORD}).encode()
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    req = Request(f"{api}/api/auth/login", data=body, headers={"Content-Type": "application/json"})
    try:
        with urlopen(req, context=ctx, timeout=10) as resp:
            data = json.loads(resp.read())
            if data.get("code") == 200:
                global ALIST_TOKEN
                ALIST_TOKEN = data["data"]["token"]
                return True
            print(f"  [警告] Alist 登录失败: {data.get('message')}")
    except Exception as e:
        print(f"  [警告] Alist 登录请求失败: {e}")
    return False


def find_main_plist(zip_file: zipfile.ZipFile) -> str | None:
    """找到主 App 的 Info.plist（Payload/XXX.app/Info.plist）"""
    for name in zip_file.namelist():
        parts = name.split("/")
        if len(parts) == 3 and parts[0] == "Payload" and parts[2] == "Info.plist":
            return name
    return None


def find_best_icon(zip_file: zipfile.ZipFile, app_dir: str) -> str | None:
    """在 .app 目录中找到最合适的图标文件"""
    candidates = []
    for name in zip_file.namelist():
        if not name.startswith(app_dir) or not name.lower().endswith(".png"):
            continue
        basename = name.split("/")[-1].lower()
        if name.count("/") > app_dir.count("/") + 1:
            continue
        if "appicon" in basename or re.match(r"icon[-_]?\d", basename) or basename == "icon.png":
            nums = re.findall(r"(\d+)", basename)
            size = max(int(n) for n in nums) if nums else 0
            candidates.append((size, name))
    if not candidates:
        return None
    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates[0][1]


def extract_ipa_metadata(ipa_path: Path) -> dict | None:
    """从单个 IPA 文件中提取元数据，生成 LiveContainer app 条目"""
    try:
        with zipfile.ZipFile(ipa_path, "r") as zf:
            plist_path = find_main_plist(zf)
            if not plist_path:
                print(f"  [跳过] 未找到 Info.plist: {ipa_path.name}")
                return None

            plist = plistlib.loads(zf.read(plist_path))

            bundle_id = plist.get("CFBundleIdentifier", "")
            display_name = plist.get("CFBundleDisplayName") or plist.get("CFBundleName") or ipa_path.stem
            version = plist.get("CFBundleShortVersionString", "1.0")

            # 构建描述
            copyright_text = plist.get("NSHumanReadableCopyright")
            bundle_name = plist.get("CFBundleName")
            if copyright_text:
                description = f"{display_name} - {copyright_text}"
            elif bundle_name and bundle_name != display_name:
                description = f"{bundle_name} v{version}"
            else:
                description = f"Local Sideloaded App - {version}"

            # 提取图标
            app_dir = "/".join(plist_path.split("/")[:2]) + "/"
            icon_url = ""
            icon_name_in_zip = find_best_icon(zf, app_dir)
            if icon_name_in_zip:
                icon_filename = f"{bundle_id or ipa_path.stem}.png"
                icon_output_path = ICON_DIR / icon_filename
                with zf.open(icon_name_in_zip) as src, open(icon_output_path, "wb") as dst:
                    dst.write(src.read())
                icon_url = url_with_token(f"{BASE_DOWNLOAD_URL}icons/{icon_filename}")

            file_size = ipa_path.stat().st_size
            now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            download_url = url_with_token(f"{BASE_DOWNLOAD_URL}{ipa_path.name}")

            return {
                "name": display_name,
                "bundleIdentifier": bundle_id,
                "developerName": "",
                "subtitle": "",
                "version": version,
                "versionDate": now,
                "versionDescription": description,
                "downloadURL": download_url,
                "localizedDescription": description,
                "iconURL": icon_url,
                "tintColor": "",
                "category": "",
                "size": file_size,
                "screenshotURLs": [],
                "versions": [
                    {
                        "version": version,
                        "date": now,
                        "localizedDescription": description,
                        "downloadURL": download_url,
                        "size": file_size,
                    }
                ],
            }

    except zipfile.BadZipFile:
        print(f"  [警告] 文件损坏，跳过: {ipa_path.name}")
    except Exception as e:
        print(f"  [警告] 处理失败 ({ipa_path.name}): {e}")
    return None


def main():
    if not IPA_DIR.is_dir():
        print(f"错误: 目录不存在或不可读 — {IPA_DIR}")
        sys.exit(1)

    ICON_DIR.mkdir(parents=True, exist_ok=True)

    ipa_files = sorted(IPA_DIR.glob("*.ipa"))
    if not ipa_files:
        print(f"未在 {IPA_DIR} 中找到 .ipa 文件")
        sys.exit(1)

    print(f"找到 {len(ipa_files)} 个 IPA 文件，开始处理...\n")

    if USE_TOKEN:
        print("正在获取 Alist 下载 token...")
        if alist_login():
            print("  → token 获取成功\n")
        else:
            print("  → token 获取失败，URL 将不带认证信息\n")

    apps = []
    for ipa_path in ipa_files:
        print(f"处理: {ipa_path.name}")
        meta = extract_ipa_metadata(ipa_path)
        if meta:
            apps.append(meta)
            print(f"  → {meta['name']} v{meta['version']}")

    apps.sort(key=lambda a: a["name"].lower())

    output = {
        "name": SOURCE_NAME,
        "identifier": SOURCE_IDENTIFIER,
        "website": "",
        "subtitle": "",
        "description": "",
        "apps": apps,
        "news": [],
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
        f.write("\n")

    print(f"\n完成! 已生成 {OUTPUT_FILE}，共 {len(apps)} 个应用。")


if __name__ == "__main__":
    main()
