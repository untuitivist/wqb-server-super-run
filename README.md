# super-run

可直接作为独立 GitHub 仓库部署的 WorldQuant BRAIN SUPER 批处理程序。默认只进行离线生成与校验；只有显式传入 `--live` 才会提交真实模拟。

## 仓库包含什么

- 应用、设置、测试和 systemd 服务模板。
- `vendor/wheels/` 中的全部运行依赖；纯 Python wheel 与原生加密 wheel 覆盖 Linux x86_64、Linux ARM64、Windows x64 以及 CPython 3.11–3.14。
- `vendor/requirements.lock` 中的精确版本与 SHA-256，服务器安装依赖时不访问 PyPI。
- Dockerfile、Compose 配置和 GitHub Actions CI。
- `.env`、虚拟环境、缓存和日志均被 Git 忽略。

## Linux 直接部署

要求 Python 3.11 或更新版本，并安装对应的 `venv` 系统包。克隆仓库后执行：

```sh
git clone <your-repository-url> /opt/super-run
cd /opt/super-run
sh deploy/install.sh
```

`install.sh` 会校验仓库与 wheel 哈希、离线创建虚拟环境、安装依赖、运行测试和 dry-run。

Ubuntu 22.04 自带的 Python 3.10 不满足要求。此类主机应先提供隔离的 Python 3.11+，或直接使用下方 Docker 方案；不要替换系统的 `/usr/bin/python3`。可通过环境变量指定解释器和虚拟环境位置：

```sh
PYTHON_BIN=/path/to/python3.12 VENV_DIR=/opt/super-run/.venv sh deploy/install.sh
```

## 加密凭据与后台控制

推荐使用 `super_runctl.py`，不要把 BRAIN 密码写入仓库或长期保留在 `.env`。首次部署可以交互式创建加密凭据：

```sh
sh deploy/super-runctl.sh --encrypt
```

程序依次询问 BRAIN 邮箱、BRAIN 密码、主口令及主口令确认，默认写入 `.credentials.enc`。该文件使用 Argon2id 派生密钥和 Fernet 认证加密，在 Linux/macOS 上权限设为 `600`，并被 Git 和 Docker 忽略。Windows 使用当前目录继承的 ACL。主口令至少 12 个字符，丢失后无法恢复。

已有 `.env` 时，可在 Linux/WSL 中生成不回显的随机主密钥并一次性导入。主密钥必须放在仓库外；控制器拒绝读取对组或其他用户开放的 POSIX 文件：

```sh
sh deploy/super-runctl.sh --generate-key \
  --master-key-file "$HOME/.config/super-run/master.key"
sh deploy/super-runctl.sh --encrypt \
  --import-env ../.env \
  --master-key-file "$HOME/.config/super-run/master.key"
```

`--generate-key` 在目标已存在时会拒绝覆盖。导入只读取 UTF-8 文件中的 `EMAIL` 和 `PASSWORD`，不会把值写到标准输出或载入当前进程环境。确认加密文件和真实登录均正常后，再处理原明文 `.env`。

验证解密；默认只显示掩码：

```sh
sh deploy/super-runctl.sh --decrypt \
  --master-key-file "$HOME/.config/super-run/master.key"
sh deploy/super-runctl.sh --decrypt --show-password \
  --master-key-file "$HOME/.config/super-run/master.key"
```

后台启动、查看状态和结束：

```sh
sh deploy/super-runctl.sh --run \
  --master-key-file "$HOME/.config/super-run/master.key"
sh deploy/super-runctl.sh --status
tail -n 100 .super-run/super-run.log
sh deploy/super-runctl.sh --end
```

`--run` 会真实登录 BRAIN，默认持续运行（`--max-batches 0`）、每批 100 个 payload、并发 3。解密后的账号密码通过匿名管道交给 runner，不写入磁盘、命令行参数或后台进程环境；主口令也不会传给 runner。

运行状态和轮转日志位于 `.super-run/`：单个日志最大 `10 MiB`，保留 3 份历史。`--end` 先发送中断并等待 30 秒，仍未退出才依次请求终止和强制结束。

需要先做受控线上试跑时：

```sh
sh deploy/super-runctl.sh --run --max-batches 1 --batch-size 3 --concurrency 1
sh deploy/super-runctl.sh --status
```

Windows 使用同一控制器：

```bat
.venv\Scripts\python.exe super_runctl.py --encrypt
.venv\Scripts\python.exe super_runctl.py --run
.venv\Scripts\python.exe super_runctl.py --status
.venv\Scripts\python.exe super_runctl.py --end
```

非交互式启动可以使用 `--master-key-file`（或 `SUPER_RUN_MASTER_KEY_FILE`）指向仓库外的 `600` 文件，也可以由服务器的 secret manager 临时注入 `SUPER_RUN_MASTER_KEY`；两种来源同时存在时控制器会拒绝继续，避免选错密钥。不要把主口令写进仓库、脚本、Compose 文件或 shell 命令历史。加密保护的是静态文件；程序运行期间，同一系统账户下具备调试权限的进程仍可能读取进程内存。

若仓库目录对运行用户只读，可通过 `--credential-file`、`--runtime-dir` 指向可写的受保护目录，或分别设置 `SUPER_RUN_CREDENTIAL_FILE`、`SUPER_RUN_RUNTIME_DIR`。凭据文件和运行目录必须由同一个非 root 服务账户持有。

## systemd 前台服务（可选）

systemd 与后台控制器二选一，不要同时启动。现有服务模板让 systemd 直接监督前台 runner，适用于由服务器 secret manager 提供环境变量的场景。创建 `/etc/super-run/super-run.env`，权限设为 `600`：

```dotenv
EMAIL=your-brain-email@example.com
PASSWORD=replace-with-a-server-side-secret
```

随后创建无登录权限的 `super-run` 系统用户、安装服务并启动：

```sh
sudo useradd --system --home-dir /opt/super-run --shell /usr/sbin/nologin super-run
sudo install -d -m 0700 /etc/super-run
sudoedit /etc/super-run/super-run.env
sudo install -m 0644 deploy/super-run.service /etc/systemd/system/super-run.service
sudo systemctl daemon-reload
sudo systemctl enable --now super-run.service
sudo systemctl status super-run.service --no-pager
```

若 `super-run` 用户已存在，跳过 `useradd`。服务模板限制为一个 CPU、`256 MiB` 内存，只在异常退出时重启。

## Docker Compose

复制 `.env.example` 为 `.env` 并填入凭据，然后执行：

```sh
docker compose build
docker compose up -d
docker compose ps
```

Compose 以只读文件系统、非 root 用户、无 Linux capabilities、一个 CPU 和 `256 MiB` 内存运行，并限制容器日志轮转。Compose 模板仍通过部署平台的 `.env` 注入凭据，不读取 `.credentials.enc`。

## 本地离线验证

Linux：

```sh
sh deploy/install.sh
.venv/bin/python tools/profile_dry_run.py --batches 20
```

Windows：

```bat
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install --no-index --find-links vendor\wheels --require-hashes --requirement vendor\requirements.lock
.venv\Scripts\python.exe tools\verify_repo.py
.venv\Scripts\python.exe -m unittest discover -s tests -v
.venv\Scripts\python.exe super_run.py --dry-run --seed 20260724
.venv\Scripts\python.exe tools\profile_dry_run.py --batches 20
```

在可联网的维护机器上，还可以把每个 vendored wheel 与官方 PyPI 发布哈希重新比对；服务器离线安装不依赖此命令：

```sh
.venv/bin/python tools/verify_pypi_hashes.py
```

## 实测资源占用

以下数据来自同一份仓库、固定种子 `20260724`，不包含真实网络请求：

| 项目 | 实测结果 |
| --- | ---: |
| 应上传的仓库内容 | 约 `15.76 MiB`；精确值以 `tools/verify_repo.py` 输出为准 |
| 23 个跨平台 wheel | `16,345,848 bytes`（约 `15.59 MiB`） |
| Linux 虚拟环境 | `33 MiB` |
| 独立 CPython 3.12 运行时 | `112 MiB`；服务器已有 Python 3.11+ 时无需重复占用 |
| Linux runner RSS，启动后 / 20 批观测峰值 | `30.98 MiB` / `33.98 MiB` |
| Linux 20 批 CPU 时间 | `2.42 s`，平均生成时间 `0.116 s/批` |
| Argon2id 加密/解密瞬时峰值 RSS | `95.65 MiB`；只发生在凭据操作或启动解密阶段 |
| Windows 20 批观测峰值 | `35.70 MiB` |
| 20 批全局选择列表增长 | `0` |

线上模式还会产生 TLS、HTTP 响应与并发任务的短时开销，尚未使用真实 BRAIN 凭据测量。`256 MiB` 是当前建议的保守服务上限；上线后应根据真实响应大小和并发度观察一段时间再调整。

需要检查完整请求时，可以写出一批 UTF-8 JSON：

```bat
.venv\Scripts\python.exe super_run.py --dry-run --seed 20260724 --output artifacts\dry-run-batch.json
```

## 受控线上试跑

以下命令会真实创建三个模拟；使用加密凭据时优先使用前面的控制器命令：

```bat
.venv\Scripts\python.exe super_run.py --live --max-batches 1 --batch-size 3 --concurrency 1 --env-file ..\.env
```

线上模式默认只运行一批。只有显式设置 `--max-batches 0` 才会持续运行。程序每批只输出构建与完成摘要，不输出轮询响应正文或凭据。
