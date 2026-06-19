# ipasource

从本地 `.ipa` 文件自动生成 [LiveContainer](https://github.com/khanhduytran0/LiveContainer) 应用源 (`apps.json`)，配合 [Alist](https://alist.nn.ci) 实现私有 IPA 分发。

## 工作原理

```
IPA 文件目录
      │
generate_source.py
      ├── 读取 Info.plist（应用名、版本、Bundle ID、图标）
      ├── 调用 Alist API 获取临时下载 token
      └── 输出 apps.json + icons/
               │
          Alist HTTP 服务 ← ?token=xxx
               │
          LiveContainer 读取源 → 下载安装
```

脚本扫描指定目录下的 `.ipa` 文件，从每个 IPA 内部的 `Info.plist` 提取元数据，生成符合 LiveContainer 规范的 `apps.json`。同时调用 Alist API 登录获取临时 token，所有下载链接附带 `?token=xxx`，无需开启 guest 访问。

## 预览

![预览](https://github.com/zivan80/ipasource/raw/main/docs/screenshot.png)

## 依赖

- Python 3.10+（仅使用标准库，无需 pip install）
- [Alist](https://alist.nn.ci) v3.x（提供 HTTP 文件下载服务）

## 快速开始

### 1. Alist 准备

在 Alist 管理后台创建一个专用账号（仅用于脚本获取 token），给该账号分配 IPA 所在目录的只读权限。

### 2. 配置脚本

```bash
cp .env.example .env
vim .env
```

### 3. 运行

```bash
python3 generate_source.py
```

运行后 `apps.json` 和 `icons/` 目录会生成在 `OUTPUT_DIR` 中。

## .env 配置说明

| 变量 | 必填 | 说明 | 示例 |
|------|:----:|------|------|
| `SOURCE_NAME` | 是 | LiveContainer 中显示的源名称 | `My IPA Source` |
| `SOURCE_IDENTIFIER` | 是 | 源的唯一标识符（反向域名格式） | `com.example.ipasource` |
| `BASE_DOWNLOAD_URL` | 是 | Alist 中 IPA 目录的下载地址前缀，**必须以 `/` 结尾** | `https://nas.example.com/d/IPA/` |
| `IPA_DIR` | 是 | 本地 IPA 文件所在目录 | `/mnt/sdb1/IPA` |
| `OUTPUT_DIR` | 是 | `apps.json` 和图标的输出目录（通常与 IPA_DIR 相同） | `/mnt/sdb1/IPA` |
| `ALIST_API_URL` | 是 | Alist 内网 API 地址 | `https://192.168.1.100:5244` |
| `ALIST_USERNAME` | 是 | Alist 用户名 | `ipa` |
| `ALIST_PASSWORD` | 是 | Alist 密码 | |

## 在 LiveContainer 中使用

将 Alist 的 `apps.json` 地址作为源 URL 添加到 LiveContainer：

```
https://your-alist-server/d/IPA/apps.json
```

## 定时刷新

Alist token 默认 48 小时有效。建议用 cron 定时执行脚本来刷新 token 和更新应用列表：

```bash
# 每 2 天执行一次
0 0 */2 * * cd /path/to/ipasource && python3 generate_source.py > /tmp/ipasource.log 2>&1
```

也可以在需要安装新 app 时手动执行。

## 运行环境

可在任何有 Python 3.10+ 的环境运行，包括 macOS、Linux、OpenWrt。无需安装第三方库。

已测试环境：
- macOS
- OpenWrt（Python 3.10.7）

## 许可

MIT
