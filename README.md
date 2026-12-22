# Charakuru Character Tools

[动作重定向、意图调度、情绪待机与中途打断](motion/performance.md) · [角色接入提示词](motion/INTEGRATION.md)

[Body12 无头素体（**v3-Pro 当前主推默认** · CC0-1.0 · 原生自包含 VRM 1.0 · 5.29 MB）](body12/v3_pro/README.md) · [下载 VRM 1.0](body12/v3_pro/Body12_v3_pro.vrm) · [接入提示词](body12/INTEGRATION.md) · [历史版 v2.1/v2.2](body12/README.md)

Editable Blender hair guides, modular wardrobes and unified Three.js contact. [MITNC-1.0](LICENSE) · [English guide](docs/english.md)

保留角色专属原装，给同一素体切换预先适配的衣片。换装后统一更新衣面和头发接触。工具示例继续使用程序生成的网格，可离线运行。另提供可独立使用的无头素体。

| 模块 | 从这里开始 |
| --- | --- |
| [服装版型与权重适配](garment-fit/README.md) | Blender 分区检查、权重转移与副本生成 · [角色接入提示词](garment-fit/INTEGRATION.md) · [AI 技能](skills/garment-fitting/SKILL.md) |
| [素体与模块化换装](wardrobe/README.md) | Blender 导出，固定素体、共享骨架、按槽位换装、可逆遮罩和原装恢复 |
| [统一接触](contact/README.md) | 先算衣物避让，再更新长短发接触。独立开关可跨换装保留 |
| [SunGroom](sungroom/USAGE.md) | 在 Blender 中把已有发片绑定到可编辑导向，保留原网格和发饰 |
| [长发与服装表面接触](long-hair-contact/README.md) | 弹簧更新后，沿当前衣面修正发束，支持衣外层标记和三角相交检测 |
| 短发接触（实验） | 同一套接触计算，选 short 保护发根，限制发尾位移。仅通过合成样件 |
| [服装与服装避让](garment-contact/README.md) | 局部单向接触。支持独立衣物和同一蒙皮网格的面分区 |
| [裙摆碰撞与权重诊断](skirt-diagnostics/README.md) | 只读检查腿骨影响、球体和胶囊间隙、分区位移与静止轮廓 |
| [双向软体裙与手臂轻外让（实验）](skirt-cloth/README.md) | 实验模块 v0.1：Jolt 软体代理、分材质伴生下摆联动与接触驱动手臂轻外让；尚在调优中，需宿主提供 `jolt-physics` |
| [手部动作与检查](motion/README.md) | 双手逐指姿势、支撑脚滑动、切换瞬间骨架跳变与[角色动作验收技能](skills/character-motion-review/SKILL.md) |
| [高定程序化 VRM 蜂群管线](couture-pipeline/README.md) | 三视图锚定 × 分域多子代理 × 8K→2K 超采贴图与 UV 皮肤烘焙 × 零腿骨泄漏 SpringBone · [技术手册](couture-pipeline/PIPELINE.md) · [AI 技能](skills/couture-procedural-vrm/SKILL.md) · [v0.4.0 展示 VRM](https://github.com/mohammadatiq472-source/charakuru-character-tools/releases/tag/v0.4.0) |

## 快速验证

使用 Node.js 22、Python 3.11 和 Blender 5.2.4。三个测试可分别运行。

```sh
npm ci --ignore-scripts
npm test
node body12/v3_pro/verify_v3_pro.mjs
node body12/verify.mjs
python sungroom/triangle_runs.py
blender -b -t 2 --factory-startup --disable-autoexec --python-exit-code 1 -P sungroom/smoke_test.py
```

接入角色时先读[制作和验收清单](docs/workflow.md)。请自行提供模型、渲染器和导出适配。后续计划见[路线图](ROADMAP.md)，欢迎用可复现的样例[参与开发](CONTRIBUTING.md)。
