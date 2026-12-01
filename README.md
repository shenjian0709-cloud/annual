# 年会签到与幸运抽奖系统（Docker 一键发布版）

零第三方依赖的轻量级年会大屏抽奖与扫码签到系统，基于 `python:3.11-alpine` 镜像（体积约 50MB），支持本地数据持久化与局域网/公网一键部署。

## 1. 推送到你的 Git 仓库（GitHub / Gitee / GitLab）

```bash
cd annual-lottery-docker
git init
git add .
git commit -m "feat: annual lottery docker deployment"
git branch -M main
git remote add origin <你的Git仓库地址>
git push -u origin main
```

## 2. Linux 服务器一键拉取并发布

```bash
git clone <你的Git仓库地址>
cd <仓库目录>
chmod +x deploy.sh
./deploy.sh        # 默认监听 8080 端口，也可指定端口：./deploy.sh 9000
```

如需指定公网域名或固定 IP 作为二维码地址，可传入 `HOST_IP`：

```bash
HOST_IP=192.168.8.100 ./deploy.sh 8080
```

## 3. 常用运维命令

- 查看日志：`docker compose logs -f`
- 重启服务：`docker compose restart`
- 停止并卸载容器（保留 `./data/data.json` 数据）：`docker compose down`
