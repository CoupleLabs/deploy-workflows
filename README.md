# CoupleLabs 静态网站发布

每个应用自行测试和打包。这个共享发布动作从调用方本次 GitHub Actions 运行中下载构建产物，在调用方的 `production` 环境中通过 SSH 交付给 Linux 服务器。适用于腾讯云 Lighthouse 上独立发布的静态 Web 站点。

## 一次性接入

1. 在应用仓库创建 `production` 环境，将允许部署的分支限制为该应用的发布分支。为每个站点生成独立的 Ed25519 密钥对，并设置下表中的配置。
2. 准备服务器上的活动版本。为站点选择唯一的 `PROJECT` 名称，使用小写字母开头，最多 20 个小写字母、数字或连字符。确认 `/srv/PROJECT-web/current` 是指向有效版本目录的符号链接，目录内有可访问的 `index.html`。
3. 管理员从本仓库审核过的固定版本运行 `sudo bash server/install-web-publisher.sh PROJECT publisher.pub`，其中 `publisher.pub` 是该站点的公钥文件。安装程序保留活动版本，创建或更新专用账号，将公钥限制在该站点的发布命令上。
4. 在应用工作流里调用下面的发布作业。首次运行设置 `verify_only: true`，验证真实传输和服务器校验。随后可以用同一入口正式发布。

| 调用方配置 | 类型 | 用途 |
| --- | --- | --- |
| `WEB_DEPLOY_KEY` | 环境 secret | 此站点的 SSH 私钥 |
| `WEB_HOST` | 变量 | 目标服务器的 SSH 主机名或 IP，端口 22 |
| `WEB_KNOWN_HOSTS` | 变量 | 通过云控制台独立核实的 SSH 主机公钥记录，主机名须与 `WEB_HOST` 一致 |
| `WEB_DEPLOY_USER` | 环境变量 | 安装脚本创建的 `PROJECT-web-deploy` |
| `WEB_DEPLOY_PUBLIC_KEY` | 可选变量 | 供管理员安装或轮换的公钥副本 |

同一台服务器上的项目可以通过限制到指定仓库的组织变量，共用 `WEB_HOST` 和 `WEB_KNOWN_HOSTS`。各项目的私钥保存在各自的生产环境中。

## 调用共享发布动作

构建作业将静态产物目录的**内容**打包为 `web.tar.gz`，例如 `tar -C dist -czf web.tar.gz .`。使用 `actions/upload-artifact` 上传这个文件，默认产物名为 `production-web`。归档根目录需要 `index.html` 和至少一个 `assets/*.js` 文件。示例中的 `REVIEWED_COMMIT_SHA` 请替换为审核过的完整提交 ID。

```yaml
deploy:
  needs: build
  runs-on: ubuntu-latest
  timeout-minutes: 10
  environment:
    name: production
    url: https://www.example.com/
  steps:
    - uses: CoupleLabs/deploy-workflows@REVIEWED_COMMIT_SHA
      with:
        ssh_key: ${{ secrets.WEB_DEPLOY_KEY }}
        known_hosts: ${{ vars.WEB_KNOWN_HOSTS }}
        deploy_user: ${{ vars.WEB_DEPLOY_USER }}
        host: ${{ vars.WEB_HOST }}
        verify_only: ${{ inputs.verify_only }}
```

`environment.url` 是 Actions 显示的站点地址。SSH 连接目标由生产环境指定。上面假定调用方在手动入口定义了布尔输入 `verify_only`；也可以显式传入布尔值。产物使用其他名称时传入 `artifact_name`。

## 版本切换与维护

服务器先在临时目录核对传输摘要并检查文件。仅验证模式会清理临时上传。正式发布通过原子替换 `/srv/PROJECT-web/actions/live` 符号链接切换版本。先前的版本仍可供回退。需要回退时，管理员先核对目标版本文件，再在同一文件系统内原子替换该链接。

升级时，应用维护者可单独更新工作流引用的提交。服务器端脚本有变更时，管理员用对应版本的安装脚本和该项目的公钥更新接收端。
