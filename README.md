# crofinben-auth-metrics-app

## 项目简介

该项目是一个用户认证和任务配置管理系统，使用Flask作为后端框架，Vue作为前端框架，MySQL作为数据库。项目旨在提供用户注册、登录、退出和注销功能，并支持任务类型和指标配置的管理。

## 技术栈

- **后端**: Flask, SQLAlchemy
- **前端**: Vue.js
- **数据库**: MySQL
- **其他**: Docker

## 文件结构

```
crofinben-auth-metrics-app
├── backend
│   ├── src
│   │   ├── app.py
│   │   ├── config
│   │   │   ├── db.py
│   │   │   └── settings.py
│   │   ├── models
│   │   │   ├── user.py
│   │   │   ├── task_type.py
│   │   │   ├── task_config.py
│   │   │   ├── metric_config.py
│   │   │   └── config_version.py
│   │   ├── routes
│   │   │   ├── auth.py
│   │   │   ├── users.py
│   │   │   └── tasks.py
│   │   ├── services
│   │   │   ├── auth_service.py
│   │   │   ├── user_service.py
│   │   │   ├── task_type_service.py
│   │   │   └── task_config_service.py
│   │   ├── middleware
│   │   │   └── auth.py
│   │   └── utils
│   │       └── security.py
│   ├── migrations
│   ├── requirements.txt
│   └── .env.example
├── frontend
│   ├── src
│   │   ├── main.ts
│   │   ├── router
│   │   │   └── index.ts
│   │   ├── views
│   │   │   ├── LoginView.vue
│   │   │   ├── RegisterView.vue
│   │   │   ├── ProfileView.vue
│   │   │   └── TaskConfigView.vue
│   │   ├── api
│   │   │   ├── auth.ts
│   │   │   └── tasks.ts
│   │   ├── stores
│   │   │   ├── auth.ts
│   │   │   └── taskConfig.ts
│   │   └── types
│   │       └── index.ts
│   ├── package.json
│   └── tsconfig.json
├── database
│   ├── schema.sql
│   └── seed.sql
├── docker-compose.yml
└── README.md
```

## 功能

- 用户注册：用户可以创建新账户。
- 用户登录：用户可以使用账户登录系统。
- 用户退出：用户可以退出当前会话。
- 用户注销：用户可以删除其账户。
- 任务配置管理：用户可以管理任务类型和指标配置。

## 安装与运行

1. 克隆项目：
   ```
   git clone <repository-url>
   cd crofinben-auth-metrics-app
   ```
2. 设置后端环境：
   - 进入 `backend` 目录，安装依赖：
     ```
     cd backend
     pip install -r requirements.txt
     ```
3. 配置数据库：
   - 修改 `.env.example` 文件，设置数据库连接信息。
   - 运行数据库迁移：
     ```
     flask db upgrade
     ```
4. 启动后端服务：
   ```
   python src/app.py
   ```
5. 设置前端环境：
   - 进入 `frontend` 目录，安装依赖：
     ```
     cd frontend
     npm install
     ```
6. 启动前端服务：
   ```
   npm run serve
   ```

## 贡献

欢迎提交问题和建议，或直接提交代码贡献。

## 许可证

本项目采用 MIT 许可证。

激活虚拟环境
在 backend 目录下执行：
python -m venv venv
.\venv\Scripts\activate

<br />

$env:NVM\_HOME='C:\Users\lvSiQi\AppData\Local\nvm'
$env:NVM\_SYMLINK='C:\nvm4w\nodejs'
$env:Path="$env:NVM\_SYMLINK;$env:NVM\_HOME;$env:Path"
nvm use 18.20.4
node -v

快速上手
----------

1. 后端（Python/Flask）

```powershell
cd d:\ProgramData\crofinben-auth-metrics-app\backend
python -m venv venv

pip install -r requirements.txt
python src/app.py
```

2. 前端（Vue）

```powershell
cd d:\ProgramData\crofinben-auth-metrics-app\frontend
npm install
npm.cmd run serve
```

主要功能概述
---------------
- **模型对比分析**：多模型、多数据集的雷达图、柱状图与排序表格。
- **跨模型 JSON 查询**：按示例指令检索样本级结果、跨模型对比样例表现。
- **数据导入与聚合**：兼容 `results.txt` / `results.csv` / 各模型 JSON，支持预校验与批次管理（后续增强）。
- **任务与指标配置中心（Roadmap）**：配置化任务与权重，支持新增任务零改代码上线（见需求规约）。

系统架构 & 设计文档
--------------------
系统采用分层架构：前端展示层 -> 接口层 -> 业务服务层（`data_service`, `json_query_service`）-> 数据资源层（汇总文件与模型目录）。详细设计、需求与流程请参见项目文档与需求规约（仓库内 `需求规约_自动导入评测结果与可视化系统_v1.0.md`）。

PlantUML 图
------------
我已添加两张 PlantUML 描述图：

- 用例图： [docs/use_case.puml](docs/use_case.puml)
- 系统架构图： [docs/architecture.puml](docs/architecture.puml)

查看方式：

- 本地：使用 PlantUML VSCode 插件打开 `.puml` 文件并预览。
- 在线：粘贴内容到 https://www.plantuml.com/plantuml/ 或其它 PlantUML 渲染服务。

推荐的后续任务
------------------
- 实现 `POST /api/import/json` 与 `POST /api/import/excel` 的上传与预校验接口。
- 实现任务/指标配置持久化（数据库表）与版本化管理。
- 增加导入批次审计与回滚 API。

运行与调试提示
-----------------
- 若使用 Windows PowerShell，请按上面命令激活虚拟环境并运行。
- 前端若报端口问题，可在 `frontend/vue.config.js` 中调整 `devServer`。

联系与测试账户
------------------
- 默认测试账户（仅开发环境）：用户名 `lvsiqi` / 密码 `123456`。

版权与许可
---------------
本项目采用 MIT 许可证。


