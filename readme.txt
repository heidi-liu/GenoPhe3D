GenoPhe3D 快速指引
==================

普通用户（已打包版本）
  安装：见 docs/安装说明.txt；macOS 把 .app 拖进「应用程序」，Windows 运行 setup.exe。
  使用：无需安装 Python 或 conda，程序自带分析环境与 YOLO 分割权重。
  数据：内置数据与示例照片在安装目录下的 GenoPhe3D-Data 文件夹里，
        可以直接修改；删除安装目录即完成卸载（项目文件夹在主目录下）。

从源码运行
  conda env create -f environment.yml
  conda activate genophe3d
  python start_genophe3d.py

打包成可安装程序
  pip install pyinstaller
  packaging/build_macos.sh        # macOS
  packaging\build_windows.bat     # Windows
  packaging/build_linux.sh        # Linux

完整说明
  README.md          项目概览、四步流程、目录结构
  docs/BUILD.md      打包、签名、公证与常见问题
  MTRN-iPP.md        分析方法的详细文档与原始步骤说明
