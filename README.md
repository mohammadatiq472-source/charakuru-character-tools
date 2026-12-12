# Charakuru Character Tools

Editable Blender hair guides and Three.js hair–garment and garment–garment contact. MIT · [English guide](docs/english.md)

给已有角色梳发，让发梢绕开衣面、袖子避开披肩内衬。示例用程序生成的网格，可离线运行，不含角色资产。

| 模块 | 从这里开始 |
| --- | --- |
| [SunGroom](sungroom/USAGE.md) | 在 Blender 中把已有发片绑定到可编辑导向，保留原网格和发饰 |
| [长发与服装表面接触](long-hair-contact/README.md) | 弹簧更新后，沿当前衣面修正发束，支持衣外层标记和三角相交检测 |
| 短发接触（实验） | 同一套接触计算，选 short 保护发根，限制发尾位移。仅通过合成样件 |
| [服装与服装避让](garment-contact/README.md) | 局部单向接触。支持独立衣物和同一蒙皮网格的面分区 |

## 快速验证

使用 Node.js 22、Python 3.11 和 Blender 5.2.4。三个测试可分别运行。

```sh
npm ci --ignore-scripts
npm test
python sungroom/triangle_runs.py
blender -b -t 2 --factory-startup --disable-autoexec --python-exit-code 1 -P sungroom/smoke_test.py
```

接入角色时先读[制作和验收清单](docs/workflow.md)。请自行提供模型、渲染器和导出适配。后续计划与模块化换装见[路线图](ROADMAP.md)，欢迎用可复现的样例[参与开发](CONTRIBUTING.md)。
