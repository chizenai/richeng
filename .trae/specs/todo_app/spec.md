# 待办事项应用 - 产品需求文档

## 概述
- **Summary**: 一个基于PyQt6的桌面待办事项应用，具有透明窗口、系统托盘、任务管理和数据持久化功能。
- **Purpose**: 提供一个简洁、美观、功能完整的待办事项管理工具，帮助用户跟踪每日事务和最近事务。
- **Target Users**: 需要管理日常任务和截止日期的用户。

##  Goals
- 实现透明、可拖动的桌面待办事项窗口
- 支持两种任务类型：每日事务和带截止日期的最近事务
- 提供系统托盘功能，支持最小化到托盘和双击显示
- 实现任务的添加、删除、标记完成等基本操作
- 支持数据持久化，自动保存任务到本地文件
- 提供窗口透明度调节功能
- 支持窗口置顶/取消置顶功能

## Non-Goals (Out of Scope)
- 不支持云同步功能
- 不支持任务分类或标签
- 不支持任务提醒通知
- 不支持多用户或多设备同步

## Background & Context
- 基于PyQt6框架开发，利用Qt的窗口系统和UI组件
- 使用JSON文件存储任务数据，实现本地持久化
- 采用现代UI设计，支持半透明效果和自定义样式

## Functional Requirements
- **FR-1**: 任务管理
  - 支持添加新任务
  - 支持标记任务为完成/未完成
  - 支持删除任务
  - 支持两种任务类型：每日事务和带截止日期的最近事务

- **FR-2**: 数据持久化
  - 自动保存任务数据到本地JSON文件
  - 启动时自动加载保存的任务数据

- **FR-3**: 窗口管理
  - 支持窗口拖动
  - 支持窗口透明度调节
  - 支持窗口置顶/取消置顶
  - 支持最小化到系统托盘

- **FR-4**: 系统托盘功能
  - 显示系统托盘图标
  - 提供右键菜单（显示主界面、退出程序）
  - 双击托盘图标显示主界面

## Non-Functional Requirements
- **NFR-1**: 性能
  - 应用启动时间不超过2秒
  - 操作响应时间不超过0.5秒

- **NFR-2**: 可用性
  - 界面简洁直观，易于操作
  - 支持中文显示
  - 具有良好的视觉效果（半透明、现代样式）

- **NFR-3**: 可靠性
  - 数据保存失败时不影响应用运行
  - 优雅处理文件读写异常

## Constraints
- **Technical**: 
  - 基于PyQt6框架
  - 仅支持Windows平台（使用Windows系统托盘和字体）
  - 依赖Python 3.6+

- **Dependencies**: 
  - PyQt6库
  - Python标准库（sys, json, os）

## Assumptions
- 用户已安装PyQt6库
- 用户具有基本的Python运行环境
- 应用运行目录有读写权限

## Acceptance Criteria

### AC-1: 任务添加功能
- **Given**: 应用已启动，用户在输入框中输入任务内容
- **When**: 用户点击添加按钮
- **Then**: 任务被添加到对应列表中，输入框被清空，数据被保存
- **Verification**: `programmatic`

### AC-2: 任务完成功能
- **Given**: 列表中存在未完成任务
- **When**: 用户勾选任务的复选框
- **Then**: 任务状态变为已完成，文本显示删除线，数据被保存
- **Verification**: `programmatic`

### AC-3: 任务删除功能
- **Given**: 列表中存在任务
- **When**: 用户点击任务的删除按钮
- **Then**: 任务从列表中移除，数据被保存
- **Verification**: `programmatic`

### AC-4: 数据持久化
- **Given**: 应用已添加任务
- **When**: 应用关闭并重新启动
- **Then**: 之前添加的任务仍然存在
- **Verification**: `programmatic`

### AC-5: 窗口管理
- **Given**: 应用窗口已显示
- **When**: 用户拖动窗口标题栏
- **Then**: 窗口跟随鼠标移动
- **Verification**: `human-judgment`

### AC-6: 透明度调节
- **Given**: 应用窗口已显示
- **When**: 用户拖动透明度滑块
- **Then**: 窗口透明度实时变化
- **Verification**: `human-judgment`

### AC-7: 窗口置顶
- **Given**: 应用窗口已显示
- **When**: 用户点击置顶按钮
- **Then**: 窗口状态在置顶和非置顶之间切换
- **Verification**: `human-judgment`

### AC-8: 系统托盘
- **Given**: 应用已启动
- **When**: 用户点击关闭按钮
- **Then**: 应用最小化到系统托盘
- **Verification**: `human-judgment`

### AC-9: 托盘菜单
- **Given**: 应用已最小化到系统托盘
- **When**: 用户右键点击托盘图标
- **Then**: 显示包含"显示主界面"和"退出程序"的菜单
- **Verification**: `human-judgment`

### AC-10: 双击托盘
- **Given**: 应用已最小化到系统托盘
- **When**: 用户双击托盘图标
- **Then**: 应用主界面显示
- **Verification**: `human-judgment`

## Open Questions
- [ ] 是否需要支持任务优先级？
- [ ] 是否需要支持任务提醒功能？
- [ ] 是否需要支持任务搜索或过滤？