# HoshinoBot
[![License](https://img.shields.io/github/license/Ice-Cirno/HoshinoBot)](LICENSE)
![Python Version](https://img.shields.io/badge/python-3.10+-blue)
![Nonebot Version](https://img.shields.io/badge/nonebot-1.6.0%2B%2C%202.0.0---blue)
[![试用/赞助群](https://img.shields.io/badge/试用/赞助-Hoshinoのお茶会-brightgreen)](https://jq.qq.com/?_wv=1027&k=eYGgrL4A)
[![开发交流群](https://img.shields.io/badge/开发交流-Hoshinoの后花园-brightgreen)](https://jq.qq.com/?_wv=1027&k=wgirhYYQ)

A QQ-bot for Princess Connect Re:Dive based on [Nonebot](https://github.com/nonebot/nonebot)

<details>
  <summary>开发历史</summary>

- 2019.09.20 HoshinoBot诞生
- ... (待补充)
- **2020年8月2日0点，qq机器人框架相继停止维护。** **感谢 酷Q项目 和 CQHTTP插件 的开发者们！感谢他们让Hoshino得以诞生！** **Hoshino不再对酷Q进行支持**

</details>


## 简介

**HoshinoBot:** 基于 [nonebot](https://docs.nonebot.dev/) 框架，开源、无公害、非转基因的QQ机器人。



## 功能介绍

HoshinoBot 的功能开发以服务 [公主连结☆Re:Dive](http://priconne-redive.jp) 玩家为核心。

<details>
  <summary>主要功能</summary>

- **转蛋模拟**：单抽、十连、抽一井
- **竞技场解法查询**：支持按服务器过滤，支持反馈点赞点踩
- **竞技场结算提醒**
- **公会战管理**：详细说明见[此文档](hoshino/modules/pcrclanbattle/clanbattle/README.md)
- **Rank推荐表搬运**
- **常用网址速查**
- **官方推特转发**
- **官方四格推送**
- **角色别称转换**
- **切噜语编解码**：切噜～♪
- **竞技场余矿查询**

> 由于bot的功能会快速迭代开发，使用方式这里不进行具体的说明，请向bot发送"help"或移步[此文件](hoshino/modules/botmanage/help.py)查看详细。会战管理功能的详细说明，请[点击这里](hoshino/modules/pcrclanbattle/clanbattle/README.md)

</details>

<details>
  <summary>通用功能</summary>

- **[蜜柑计划](http://mikanani.me)番剧更新订阅**
- **入群欢迎**&**退群提醒**
- **复读**
- **掷骰子**
- **精致睡眠套餐**
- **机器翻译**
- **反馈发送**：反馈内容将由bot私聊发送给维护组

</details>

此外，HoshinoBot 为 [艦隊これくしょん](http://www.dmm.com/netgame/feature/kancolle.html) 玩家开发了以下功能

<details>
  <summary>点击展开</summary>

- **官推转发**：「艦これ」開発/運営 & C2機関
- **时报**
- **演习时间提醒**
- **月度远征提醒**
- **舰娘信息查询**：`*晓改二`
- **装备信息查询**：`*震电改`
- **战果人事表查询**：`人事表191201`

> 艦これ相关功能由于个人精力实在有限，无法进行更多功能（如海图攻略）的开发/维护。
>
> 如果您有新的想法，欢迎联系我！即便您不会编程，您也可以在内容更新上帮到我们！

</details>

-------------

### 功能模块控制

HoshinoBot 的功能繁多，各群可根据自己的需要进行开关控制，群管理发送 `lssv` 即可查看功能模块的启用状态，使用以下命令进行控制：

```
启用 service-name
禁用 service-name
```


## 如何开始使用

QQ群[![试用/赞助群](https://img.shields.io/badge/试用/赞助-Hoshinoのお茶会-brightgreen)](https://jq.qq.com/?_wv=1027&k=eYGgrL4A)提供了我们部署的bot，提供Hoshino的原生服务。您可以在这里试用bot功能、赞助开发者，赞助者可邀请bot加入自己的群使用。

如果您具备基本的linux与python能力，并拥有一台服务器（轻量级即可），您可以参阅部署指南自行部署。


## 开源协议及免责声明

本项目遵守GPL-3.0协议开源，请在协议允许的条件及范围内使用本项目。本项目的开发者不会强制向您索要任何费用，同时也不会提供任何质保，一切因本项目引起的法律、利益纠纷由与本项目的开发者无关。
- 对于自行搭建、小范围私用的非营利性bot，若遇到任何部署、开发上的疑问，欢迎提交issue或加入[![开发交流群](https://img.shields.io/badge/开发交流-Hoshinoの后花园-brightgreen)](https://jq.qq.com/?_wv=1027&k=wgirhYYQ)讨论，我们欢迎有礼貌、描述详尽的提问！
- 对于以营利为目的部署的bot，由部署者负责，与本项目的开发者无关，本项目的开发者及社区没有义务回答您部署时的任何疑问。
- 对于HoshinoBot插件的开发者，在您发布插件或利用插件营利时，请遵守GPL-3.0协议将插件代码开源。

最终解释权归HoshinoBot开发组所有。



## 部署指南

**由于酷Q已停止运营，您可以使用[go-cqhttp](https://github.com/Mrs4s/go-cqhttp)或[CQHTTP Mirai](https://github.com/yyuueexxiinngg/cqhttp-mirai)作为无头QQ客户端。**

旧文档已失效（新文档正在编写中...），请参考由 [pcrbot 社区](https://github.com/pcrbot)提供的部署指南：

- 《[Linux 下部署一个公主连结 qq 群聊机器人](https://cn.pcrbot.com/deploy-a-priconne-bot-on-linux/)》作者：[地河君_official](https://github.com/Chendihe4975)
- 《[Windows 给新人的简易部署指南](https://github.com/Soung2279/Mirai-Bot-Setup)》作者：[SYoung](https://github.com/Soung2279)
- 《[使用 Docker 部署 HoshinoBot 与 yobot](https://cn.pcrbot.com/depoly-with-docker/)》作者：[yuudi](https://github.com/yuudi)

### Docker 镜像（HoshinoBot 本体）

`Dockerfile` 基于 `python:3.11-slim-trixie`，以专用用户 **`pcrbot`** 在虚拟环境 **`/home/pcrbot/.venv`** 中运行，监听 **8080**。构建前确保本地存在 `fonts/` 目录（已在 `.gitignore` 中，需自行准备）。

项目的本地开发与最低兼容版本为 **Python 3.10**；当前 Docker 运行环境为 **Python 3.11**。插件可能有更严格的 Python 版本约束，安装或升级插件前请先检查其 `pyproject.toml` 或 README。

**依赖分层**：

| 层级 | 内容 | 时机 |
|------|------|------|
| 系统包 | `build-essential`、`libssl-dev`、中文字体等 | 镜像构建 |
| 框架 Python 包 | 根目录 `requirements.txt` | 镜像构建，装入 `.venv` |
| 插件 Python 包 | `hoshino/modules/*/requirements.txt` | **首次容器启动**自动扫描安装 |

仅挂载代码目录 `/HoshinoBot`；**勿**挂载 `/home/pcrbot`（`.venv` 随镜像，升级 OS/Python 时随新容器重建）。

#### 构建与运行

```bash
cd /path/to/HoshinoBot
DOCKER_BUILDKIT=1 docker build -t pcrbot/hoshinobot:clan .

docker run -d --name hoshino \
  -p 8080:8080 \
  -v /path/to/HoshinoBot:/HoshinoBot \
  pcrbot/hoshinobot:clan
```

挂载目录属主与容器用户不一致时，构建时指定 UID/GID（默认 1000）：

```bash
DOCKER_BUILDKIT=1 docker build \
  --build-arg PUID=1000 --build-arg PGID=1000 \
  -t pcrbot/hoshinobot:clan .
```

插件依赖较大、希望先快速启动 bot 时，可跳过启动期自动安装：

```bash
docker run -d --name hoshino -e SKIP_MODULE_DEPS=1 \
  -p 8080:8080 \
  -v /path/to/HoshinoBot:/HoshinoBot \
  pcrbot/hoshinobot:clan
# 之后：docker exec -u pcrbot hoshino /HoshinoBot/docker/reinstall-module-deps.sh
```

#### 仅重启 HoshinoBot

在 `MODULES_ON` 中启用 `botmanage` 后，超管可私聊发送 `restart`（也可用 `reload`、`reboot`、`重启` 或 `重载`）。如果部署设置了非空命令前缀，需要一并发送。机器人会先回复，再由 `docker/start.sh` 启动新的 Python 进程。容器保持运行，反向 WebSocket 会短暂断开，由 QQ 客户端按其配置重连。

先将 `hoshino/config/__bot__.py` 的插件列表、框架源码和插件源码更新到挂载目录，再发送命令。新进程会读取这些文件，依赖安装仍使用现有的安装流程。已在运行的容器首次部署此功能时，需重启容器一次以启用新版 `docker/start.sh`。按上述方式挂载整库的容器可直接读取新版脚本。

#### Web 页面和管理后台

在本地 `hoshino/config/__bot__.py` 的 `MODULES_ON` 中按需启用以下模块。

- `pages` 提供首页和公共资源。旧 `/xcw*` 页面需要同时启用 `xcw_web`。
- `group_admin_web` 提供 `/group_admin`。输入群号与 QQ 号，用机器人私聊发来的验证码登录。超管可用 `all` 查看机器人所在的群。
- `su_admin_web` 提供 `/admin`。超管只填写 QQ 号，登录后可修改、整理实例插件配置、重启进程或查看实时应用日志。
- `meme_web` 沿用现有独立入口。

两套管理后台都需要 `pages` 和 `WEB_ADMIN_ORIGINS`。填写浏览器使用的地址，例如 `['https://bot.example.com', 'http://192.168.1.20:8080']`，不含路径或尾部斜杠。旧的单值 `WEB_ADMIN_ORIGIN` 仍可用。每个地址单独登录；普通 HTTP 不加密，请只用于可信内网。旧公开页面的群聊链接用独立的 `WEB_BASE_URL` 配置。

TLS 在反向代理终止时，将代理到 Bot 的来源 IP/CIDR 加入 `WEB_ADMIN_TRUSTED_PROXIES`。代理保留原始 `Host`、覆盖设置 `X-Forwarded-Proto` 和 `X-Real-IP`，并限制直接访问后端端口。

`ACCESS_TOKEN` 是可选的 OneBot 连接认证，Web 后台使用 QQ 私聊验证码登录。请将 OneBot 入口限制给可信客户端；若需要跨不可信网络连接 OneBot，请使用加密连接并配置客户端和服务端一致的 `ACCESS_TOKEN`。若部署只用反向 WebSocket，可在公开代理禁用 OneBot 的 `POST /`，首页 `GET /` 仍可访问。

群级开关立即生效。群管理后台会按 QQ 号在本机浏览器缓存已确认可管理的群，方便下次输入群号。登录后可以刷新列表，缓存不影响后台权限校验。

实例级开关保存后需要重启。整理会先显示预览，支持读取旧式行尾注释，编辑或整理后使用 `# 名称: …` 格式。后台依赖项禁止停用，也可以在本地配置中通过 `WEB_ADMIN_REQUIRED_MODULES` 保护其他必需模块。

Hoshino 进程重启会注销两个后台，发起 Web 重启的浏览器可以在 5 分钟内查看该次结果。日志从 `log/runtime.log` 实时读取，保留当前文件和三个轮转文件。反向代理需允许 SSE 持续传输，并关闭该路由的缓冲。

#### 镜像升级（换 Python / Debian 版本）

```bash
docker build -t pcrbot/hoshinobot:clan .
docker rm -f hoshino
docker run -d --name hoshino -p 8080:8080 \
  -v /path/to/HoshinoBot:/HoshinoBot \
  pcrbot/hoshinobot:clan
```

#### 容器内排错

日常以 **`pcrbot`** 进入容器即可；`bash` 会自动激活 `/home/pcrbot/.venv`，并打印常用命令提示。

**pcrbot 用户（Python 依赖、调试）**

```bash
docker exec -u pcrbot -it hoshino bash
docker exec -u pcrbot hoshino /HoshinoBot/docker/reinstall-module-deps.sh
docker exec -u pcrbot hoshino /HoshinoBot/docker/pip-install.sh install <package>
docker exec -u pcrbot hoshino /HoshinoBot/docker/pip-install.sh install \
  -r hoshino/modules/<plugin>/requirements.txt
```

**root 用户（系统依赖、复杂运维）**

`pcrbot` 无 `sudo`，安装系统包或需要 root 权限的操作须从宿主机以 root 进入容器：

```bash
docker exec -u root -it hoshino bash
docker exec -u root hoshino /HoshinoBot/docker/apt-install.sh <package>
```

系统包装好后，回到 `pcrbot` 重试 pip（必要时 `--force-reinstall`）：

```bash
docker exec -u pcrbot hoshino /HoshinoBot/docker/pip-install.sh install --force-reinstall <package>
```

裸机部署可使用 `python3 install_deps.py` 安装全部依赖。

<details>
  <summary>（点击查看旧文档）</summary>

本bot功能繁多，部分功能需要静态图片资源和带有认证的api key，恕不能公开。本指南将首先带领您搭建具有**模拟抽卡(纯文字版)**、**会战管理**功能的HoshinoBot。其他功能需额外配置，请参考本章**更进一步**的对应小节。

### 部署步骤

#### Windows 部署

1. 安装下面的软件/工具
    - Python 3.10：https://www.python.org/downloads/windows/
    - Git：https://git-scm.com/download/win
    - Notepad++：https://notepad-plus-plus.org/downloads/

2. 安装 酷Q 及 CQHTTP 插件

    - 酷Q Air：https://cqp.cc/t/23253 （如无法打开，使用此下载直链：https://dlsec.cqp.me/cqa-full）
    - CQHTTP 插件：https://github.com/richardchien/coolq-http-api/releases

    > 初次部署建议先在本地尝试，酷Q Air版即可，待部署成功后再尝试服务器搭建与酷Q Pro版

3. 运行 酷Q，启用 CQHTTP插件，修改CQHTTP插件的配置文件，下面的配置可供参考：

    ```json
    {
        "use_http": false,
        "use_ws": false,
        "use_ws_reverse": true,
        "ws_reverse_use_universal_client": true,
        "ws_reverse_url": "ws://127.0.0.1:8080/ws/",
        "serve_data_files": false
    }
    ```

    关于CQHTTP插件的配置说明，详见 [CQHTTP 文档 -> 配置](https://cqhttp.cc/docs/#/Configuration)

4. 打开一个合适的文件夹，点击资源管理器左上角的 `文件 -> 打开Windows Powershell`

5. 输入以下命令克隆本仓库并安装依赖

    ```powershell
    git clone https://github.com/Ice-Cirno/HoshinoBot.git
    cd HoshinoBot
    py -3.10 -m pip install -r requirements.txt
    ```
    >若此处有报错信息，请务必解决，将错误信息复制到百度搜索一般即可找到解决办法。  
    >
    >若安装python依赖库时下载速度缓慢，可以尝试使用`py -3.10 -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt`

6. 回到资源管理器，进入`hoshino`文件夹，将`config_example`文件夹重命名为`config`，然后右键使用Notepad++打开其中的`__bot__.py`，按照其中的注释说明进行编辑。

    > 如果您不清楚某项设置的作用，请保持默认
    
7. 回到powershell，启动 Hoshino

    ```powershell
    py -3.10 run.py
    ```

    私聊机器人发送`在？`，若机器人有回复，恭喜您！您已经成功搭建起HoshinoBot了。之后您可以尝试在群内发送`!帮助`以查看会战管理的相关说明，发送`help`查看其他一般功能的相关说明，发送`pcr速查`查看常用网址等。

    注意，此时您的机器人功能还不完全，部分功能可能无法正常工作。若希望您的机器人可以发送图片，或使用其他进阶功能，请参考本章**更进一步**的对应小节。





#### Linux 部署

由于 酷Q 仅支持 Windows 环境，我们需要使用 docker 镜像来部署 酷Q 及 CQHTTP 插件。但别担心，相信我，这比 Windows 下部署更简单！您可以在[这个文档](https://cqhttp.cc/docs/)找到详细的说明。下面将带领您进行部署：

1. 安装 docker：参考https://docs.docker.com/engine/install/debian/

2. 部署 docker：下面一条命令仅供参考，请根据实际情况修改参数；详细说明可见 [CQHTTP 文档 -> Docker](https://cqhttp.cc/docs/#/Docker)

    ```bash
    sudo docker run -d --name=hoshino \
    -v $(pwd)/coolq:/home/user/coolq \
    -p 9000:9000 \
    -e VNC_PASSWD=MAXchar8 \
    -e COOLQ_ACCOUNT=10000 \
    -e COOLQ_URL=https://dlsec.cqp.me/cqp-full \
    -e CQHTTP_SERVE_DATA_FILES=no \
    -e CQHTTP_USE_HTTP=no \
    -e CQHTTP_USE_WS_REVERSE=yes \
    -e CQHTTP_WS_REVERSE_URL=ws://172.17.0.1:8080/ws/ \
    -e CQHTTP_WS_REVERSE_USE_UNIVERSAL_CLIENT=yes \
    richardchien/cqhttp:latest
    ```

    > 使用这行命令`ip addr show docker0 | grep -Po 'inet \K[\d.]+'`查看你的docker桥ip，替换`CQHTTP_WS_REVERSE_URL`中的链接
    >
    > 然后访问 `http://<你的IP>:9000/` 进入 noVNC（默认密码 `MAXchar8`），登录 酷Q
    > 
    > 注：如果你希望先使用酷Q Air进行尝试，请将COOLQ_URL设置为`https://dlsec.cqp.me/cqa-xiaoi`；之后可以用CQP.exe替换CQA.exe以升级，或删除容器重新创建。

3. 回到我们熟悉的命令行，安装 Python 3.10

    ```bash
    # Ubuntu or Debian
    sudo apt install python3.10 python3.10-venv
    ```
    > 若您的包管理工具尚不提供 `python3.10`，请使用 pyenv 或 Python 官方安装方式。  
    >
    > Google will help you greatly : )

4. 克隆本仓库并安装依赖包
    ```bash
    git clone https://github.com/Ice-Cirno/HoshinoBot.git
    cd HoshinoBot
    python3.10 -m pip install -r requirements.txt
    ```

5. 编辑配置文件
    ```bash
    mv hoshino/config_example hoshino/config
    nano hoshino/config/__bot__.py
    ```
    > 配置文件内有相应注释，请根据您的实际配置填写，HoshinoBot仅支持反向ws通信
    >
    > 您也可以使用`vim`编辑器，若您从未使用过，我推荐您使用 `nano` : )
6. 运行bot
    ```bash
    python3.10 run.py
    ```
    
    私聊机器人发送`在？`，若机器人有回复，恭喜您！您已经成功搭建起HoshinoBot了。之后您可以尝试在群内发送`!帮助`以查看会战管理的相关说明，发送`help`查看其他一般功能的相关说明，发送`pcr速查`查看常用网址等。
    
    注意，此时您的机器人功能还不完全，部分功能可能无法正常工作。若希望您的机器人可以发送图片，或使用其他进阶功能，请参考本章**更进一步**的对应小节。


</details>

### 更进一步

现在，机器人已经可以使用`会战管理`、`模拟抽卡(纯文字版)`等基本功能了。但还无法使用`竞技场查询`、`番剧订阅`、`推特转发`等功能。这是因为，这些功能需要对应的静态图片资源以及相应的api key。相应资源获取有难有易，您可以根据自己的需要去获取。

下面将会分别介绍资源与api key的获取方法：



#### 静态图片资源

> 发送图片的条件：  
> 1. 静态图片资源

您可能希望看到更为精致的图片版结果，若希望机器人能够发送图片，首先需要您购买酷Q Pro版，其次需要准备静态图片资源，其中包括：

- 公主连接角色头像（来自 [干炸里脊资源站](https://redive.estertion.win/) 的拆包）
- 公主连接官方四格漫画
- 公主连接每月rank推荐表
- 表情包杂图
- setu库
- [是谁呼叫舰队](http://fleet.diablohu.com/)舰娘&装备页面截图
- 艦これ人事表

等资源。自行收集可能较为困难，所以我们准备了一个较为精简的资源包以及下载脚本，可以满足公主连接相关功能的日常使用。如果需要，请加入QQ群 **Hoshino的后花园** 367501912，下载群文件中的`res.zip`。



#### pcrdfans授权key

竞技场查询功能的数据来自 [公主连结Re: Dive Fan Club - 硬核的竞技场数据分析站](https://pcrdfans.com/) ，查询需要授权key。您可以向pcrdfans的作者索要。（注：由于最近机器人搭建者较多，pcrdfans的作者最近常被打扰，我们**不建议**您因本项目而去联系他，推荐您前往网站[pcrdfans.com](https://pcrdfans.com)进行查询）

若您已有授权key，在文件`hoshino/config/priconne.py`中填写您的key：

```python
class arena:
    AUTH_KEY = "your_key"
```



#### 蜜柑番剧 RSS Token

> 请先在`hoshino/config/__bot__.py`的`MODULES_ON`中取消`mikan`的注释  
> 本功能默认关闭，在群内发送 "启用 bangumi" 即可开启

番剧订阅数据来自[蜜柑计划 - Mikan Project](https://mikanani.me/)，您可以注册一个账号，添加订阅的番剧，之后点击Mikan首页的RSS订阅，复制类似于下面的url地址：

```
https://mikanani.me/RSS/MyBangumi?token=abcdfegABCFEFG%2b123%3d%3d
```

保留其中的`token`参数，在文件`hoshino/config/mikan.py`中填写您的token：

```python
MIKAN_TOKEN = "abcdfegABCFEFG+123=="
```

注意：`token`中可能含有url转义，您需要将`%2b`替换为`+`，将`%2f`替换为`/`，将`%3d`替换为`=`。



#### 时报文本

> 请先在`hoshino/config/__bot__.py`的`MODULES_ON`中取消`hourcall`的注释  
> 本功能默认关闭，在群内发送 "启用 hourcall" 即可开启

报时功能使用/魔改了艦これ中各个艦娘的报时语音，您可以在[舰娘百科](https://zh.kcwiki.org/wiki/舰娘百科)或[艦これ 攻略 Wiki](https://wikiwiki.jp/kancolle/)找到相应的文本/翻译，当然您也可以自行编写台词。在此，我们向原台词作者[田中](https://bbs.nga.cn/read.php?tid=9143913)[谦介](http://bbs.nga.cn/read.php?tid=14045507)先生和他杰出的游戏作品表达诚挚的感谢！

若您已获取时报文本，在文件`hoshino/config/hourcall.py`中填写您的文本。

您可以编入多组报时文本，机器人会按`HOUR_CALLS_ON`中定义的顺序循环日替。



#### 推特转发

推特转发功能需要推特开发者账号，具体申请方法请自行[Google](http://google.com)。注：现在推特官方大概率拒绝来自中国大陆的新申请，自备海外手机号及大学邮箱可能会帮到您。

若您已有推特开发者账号，在文件`hoshino/config/twitter.py`中填写您的key：

```python
consumer_key = "your_consumer_key",
consumer_secret = "your_consumer_secret",
access_token_key = "your_access_token_key",
access_token_secret = "your_access_token_secret"
```



#### 晴乃词库

舰娘及装备查询功能使用了精简版的晴乃词库，如有需要请加 Hoshino的后花园（群号367501912）或联系晴乃维护组。





## 友情链接

**干炸里脊资源站**: https://redive.estertion.win/

**公主连结Re: Dive Fan Club - 硬核的竞技场数据分析站**: https://pcrdfans.com/

**yobot**: https://yobot.win/
