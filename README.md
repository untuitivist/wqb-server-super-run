# super-run

可直接作为独立 GitHub 仓库部署的 WorldQuant BRAIN SUPER 批处理程序。默认只进行离线生成与校验；只有显式传入 `--live` 才会提交真实模拟。

## 仓库包含什么

- 应用、设置、测试和 systemd 服务模板。
- `vendor/wheels/` 中的全部运行依赖，共七个 `py3-none-any` wheel，可用于 Linux x86_64、Linux ARM64 和 Windows。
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

创建 `/etc/super-run/super-run.env`，权限设为 `600`：

```dotenv
EMAIL=your-brain-email@example.com
PASSWORD=replace-with-a-server-side-secret
```

随后安装 `deploy/super-run.service`，创建无登录权限的 `super-run` 系统用户，并启动服务：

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

Compose 以只读文件系统、非 root 用户、无 Linux capabilities、一个 CPU 和 `256 MiB` 内存运行，并限制容器日志轮转。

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

## 实测资源占用

以下数据来自同一份仓库、固定种子 `20260724`，不包含真实网络请求：

| 项目 | 实测结果 |
| --- | ---: |
| 应上传的仓库内容 | 约 `0.63 MiB`，其中 7 个 wheel 为 `523,721 bytes` |
| Linux 虚拟环境 | `17 MiB` |
| 独立 CPython 3.12 运行时 | `112 MiB`；服务器已有 Python 3.11+ 时无需重复占用 |
| Linux RSS，启动后 / 20 批观测峰值 | `30.97 MiB` / `33.90 MiB` |
| Linux 20 批 CPU 时间 | `2.42 s`，平均生成时间 `0.116 s/批` |
| Windows 20 批观测峰值 | `35.70 MiB` |
| 20 批全局选择列表增长 | `0` |

线上模式还会产生 TLS、HTTP 响应与并发任务的短时开销，尚未使用真实 BRAIN 凭据测量。`256 MiB` 是当前建议的保守服务上限；上线后应根据真实响应大小和并发度观察一段时间再调整。

需要检查完整请求时，可以写出一批 UTF-8 JSON：

```bat
.venv\Scripts\python.exe super_run.py --dry-run --seed 20260724 --output artifacts\dry-run-batch.json
```

## 受控线上试跑

以下命令会真实创建三个模拟：

```bat
.venv\Scripts\python.exe super_run.py --live --max-batches 1 --batch-size 3 --concurrency 1 --env-file ..\.env
```

线上模式默认只运行一批。只有显式设置 `--max-batches 0` 才会持续运行。程序每批只输出构建与完成摘要，不输出轮询响应正文或凭据。
