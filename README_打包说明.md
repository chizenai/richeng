# 待办事项应用打包说明

## 1. 构建 EXE

在项目根目录执行：

```powershell
.\build_app.ps1
```

成功后会得到：

```text
release\todolist.exe
```

## 2. 构建安装包（可双击安装）

1. 安装 Inno Setup 6
2. 执行：

```powershell
.\build_installer.ps1
```

成功后会得到：

```text
release\TodoSetup.exe
```

双击 `TodoSetup.exe` 就能像普通 Windows 软件一样安装，安装后可从开始菜单或桌面快捷方式启动。

## 3. 数据保存位置

- 开发模式：保存在项目目录（`todo_data.json`、`todo_config.json`）
- 打包后：保存在用户目录 `%APPDATA%\RichengTodo\`

这样即使应用安装在 `Program Files`，也不会因为权限问题导致数据无法保存。
