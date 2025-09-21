#!/bin/bash

# GitHub项目设置脚本
# 使用方法: bash setup_github.sh

echo "🚀 设置GitHub项目..."

# 检查是否在Git仓库中
if [ ! -d ".git" ]; then
    echo "📁 初始化Git仓库..."
    git init
fi

# 添加所有文件
echo "📝 添加文件到Git..."
git add .

# 提交更改
echo "💾 提交更改..."
git commit -m "Initial commit: Financial Audit Fact Verification project

- Add core financial audit fact verification system
- Support Qwen-VL model integration
- Include table extraction and bbox visualization
- Add real-time processing with rate limiting
- Include progress tracking and time estimation"

# 询问GitHub仓库URL
echo ""
echo "📋 请提供GitHub仓库URL (例如: https://github.com/username/financial_audit.git)"
read -p "GitHub URL: " github_url

if [ -z "$github_url" ]; then
    echo "❌ 未提供GitHub URL，跳过远程仓库设置"
    echo "💡 您可以稍后手动添加: git remote add origin <your-repo-url>"
else
    # 添加远程仓库
    echo "🔗 添加远程仓库..."
    git remote add origin $github_url
    
    # 推送到GitHub
    echo "📤 推送到GitHub..."
    git branch -M main
    git push -u origin main
    
    echo "✅ 项目已成功上传到GitHub!"
    echo "🌐 访问: $github_url"
fi

echo ""
echo "📚 后续步骤:"
echo "1. 在GitHub上添加项目描述和标签"
echo "2. 创建Release版本"
echo "3. 设置GitHub Pages (如果需要)"
echo "4. 添加Contributing指南"

echo ""
echo "🎉 设置完成!"
