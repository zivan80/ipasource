# ipasource

从本地 `.ipa` 文件自动生成 [LiveContainer](https://github.com/khanhduytran0/LiveContainer) 应用源 (`apps.json`)。

## 工作原理

```
IPA 文件目录 ──→ generate_source.py ──→ apps.json + icons/
      │                 │                        │
      │           Alist API 登录                  │
      │           (获取临时 token)                 │
      │                 │                        │
      └── Alist / HTTP 服务 ←─── ?token=xxx ─────┘
                                    LiveContainer 读取
```

脚本扫描指定目录下的所有 `.ipa` 文件，从每个 IPA 内部的 `Info.plist` 提取应用名称、Bundle ID、版本号、图标等元数据，生成符合 LiveContainer 规范的 `apps.json`。图标从 IPA 内提取并保存为独立 PNG 文件。

如果配置了 Alist 认证信息，脚本会在运行时自动调用 Alist API 登录获取临时 token，所有下载链接会附带 `?token=xxx`，无需开启 guest 访问。

## 依赖

- Python 3.10+（仅使用标准库，无需 pip install）
- 一个能提供 HTTP 文件下载的服务（如 [Alist](https://alist.nn.ci)、Nginx 目录列表等）

## 快速开始

```bash
# 1. 复制配置文件
cp .env.example .env

# 2. 编辑 .env，填入你的实际路径和 URL
vim .env

# 3. 运行
python3 generate_source.py
```

## .env 配置说明

| 变量 | 说明 | 示例 |
|------|------|------|
| `SOURCE_NAME` | 在 LiveContainer 中显示的源名称 | `My IPA Source` |
| `SOURCE_IDENTIFIER` | 源的唯一标识符（反向域名格式） | `com.example.ipasource` |
| `BASE_DOWNLOAD_URL` | IPA 文件的 HTTP 下载地址前缀，**必须以 `/` 结尾** | `https://nas.example.com/d/IPA/` |
| `IPA_DIR` | 本地 IPA 文件所在目录 | `/Volumes/nas/IPA` |
| `OUTPUT_DIR` | `apps.json` 和图标的输出目录（通常与 IPA_DIR 相同） | `/Volumes/nas/IPA` |
| `ALIST_API_URL` | Alist 内网 API 地址（用于获取下载 token，可选） | `https://192.168.1.100:5244` |
| `ALIST_USERNAME` | Alist 用户名（可选，留空则不启用 token 认证） | `ipa` |
| `ALIST_PASSWORD` | Alist 密码（可选） | |

运行后，`apps.json` 和 `icons/` 目录会生成在 `OUTPUT_DIR` 中。

## 在 LiveContainer 中使用

将你的 HTTP 服务地址 + `/apps.json` 作为源 URL 添加到 LiveContainer：

```
https://your-server/d/IPA/apps.json
```

## 安全建议

### 推荐：Alist Token 认证（默认方案）

配置 `ALIST_API_URL`、`ALIST_USERNAME`、`ALIST_PASSWORD` 后，脚本自动获取临时 token 并写入下载链接。Alist 无需开启 guest，token 默认 48 小时有效，每次运行脚本自动刷新。

### 如果开启 guest 访问

- **不要暴露内网 IP**：使用域名 + Cloudflare 代理，隐藏源站地址
- **开启 Cloudflare 免费 CDN**：自带 DDoS 防护、缓存、热链接保护，对小带宽主机尤为重要
- **限制访问范围**：如果只是个人使用，考虑用防火墙限制 IP 白名单，而非开放 guest
- **定期检查**：确认 guest 权限仅限于 IPA 目录，不要开放整个存储根目录

## 许可

MIT
