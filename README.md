# AI Football Intelligence — MVP 0.1.0

一个面向欧洲五大联赛的足球数据分析平台起始版本。适合非程序员通过 Streamlit 网页界面导入 CSV、查看比赛数据库和基础 Elo 评分。

## 当前包含
- Streamlit 网页仪表盘
- SQLite 数据库
- CSV 历史比赛导入（Football-Data 常见列名）
- 重复比赛去重
- 比赛数据筛选和 CSV 导出
- 简化 Elo 评分

## 尚未包含
自动数据同步、xG/伤停、Poisson/XGBoost、赔率去水、EV/CLV、正式回测、云端持久化及用户认证。不要把当前 Elo 排名当成比赛预测或投注建议。

## 本地运行
需要 Python 3.10 或更新版本：

```bash
pip install -r requirements.txt
streamlit run app.py
```

## 免费网页部署
1. 创建 GitHub 账号。
2. 新建一个 Private repository（私有仓库）。
3. 上传本项目全部文件。
4. 登录 Streamlit Community Cloud，并连接 GitHub。
5. 选择仓库、分支 `main`、主文件 `app.py`，点击 Deploy。

注意：Streamlit Community Cloud 的本地文件系统不应被视为可靠的永久数据库存储。重新部署、休眠或实例重建可能影响 SQLite 文件。云端长期运行前，应迁移到托管 PostgreSQL 或其他持久化数据库，并设置备份。

## 数据源与许可
Football-Data.co.uk 提供历史结果和赔率 CSV，但其网站说明免费数据主要面向个人用途，并限制商业用途及自动化抓取/AI 训练等用途。开始导入或公开部署前，请阅读其最新使用条款并确认你的用途被允许。不要在未获许可时自动抓取或将其数据用于模型训练/再分发。

可先用自己拥有使用权的数据文件测试导入流程。字段至少需要：
- `Date`
- `HomeTeam`
- `AwayTeam`
- `FTHG`
- `FTAG`

赔率字段可选，例如 `B365H`, `B365D`, `B365A`。

## 安全
不要将 API 密钥、密码或私人数据提交到 GitHub。未来接入 API 时使用 Streamlit Secrets。
