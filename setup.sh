#!/bin/bash
echo "正在安装依赖..."
pip install -r requirements.txt

echo ""
echo "正在初始化项目..."
python -m app init

echo ""
echo "设置完成！"
echo "请编辑 .env 文件配置 API Key"
echo "然后运行: python -m app write --chapter 1 --plan plans/ch_0001.json"

