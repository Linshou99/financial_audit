# -*- coding: utf-8 -*-
import pandas as pd
import matplotlib.pyplot as plt
import re
import json
import os
from datasets import load_from_disk

# 设置中文字体
plt.rcParams['font.sans-serif'] = ['SimHei', 'Arial Unicode MS', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

def extract_filename_number(file_path):
    """
    从文件路径中提取数字作为文件名
    """
    if not file_path:
        return "unknown"
    
    # 提取文件名
    filename = os.path.basename(file_path)
    
    # 提取PDF后缀前的数字
    match = re.search(r'(\d+)\.pdf', filename)
    if match:
        return match.group(1)
    
    # 如果没有找到PDF格式，尝试提取任何数字
    match = re.search(r'(\d+)', filename)
    if match:
        return match.group(1)
    
    return "unknown"

def extract_table_from_text(text_data):
    """
    从文本数据中提取表格信息
    """
    try:
        # 解析JSON数据
        data = json.loads(text_data)
        
        # 查找table字段
        if 'table' in data and data['table']:
            table_content = data['table']
            
            # 查找file_path
            file_path = None
            if 'file_path' in data:
                file_path = data['file_path']
            elif 'file_path' in text_data:
                # 如果file_path在文本中，尝试提取
                path_match = re.search(r'"file_path":\s*"([^"]+)"', text_data)
                if path_match:
                    file_path = path_match.group(1)
            
            return table_content, file_path
        return None, None
    except json.JSONDecodeError:
        return None, None

def parse_markdown_table(md_text):
    """解析Markdown表格文本，返回DataFrame列表"""
    tables = []
    
    # 按标题分割表格（# 表名），改进正则表达式处理开头没有换行的情况
    sections = re.split(r'(?:^|\n)#\s+([^\n]+)\n', md_text.strip())
    
    # sections 的格式是: ['第一部分内容', '表名1', '表格内容1', '表名2', '表格内容2', ...]
    # 处理第一个表格（如果没有标题，可能是第一部分内容）
    if len(sections) > 0 and sections[0].strip():
        # 检查第一部分是否包含表格
        first_content = sections[0].strip()
        if '|' in first_content and '利润表' in first_content:
            # 这是第一个表格（利润表）
            lines = first_content.split('\n')
            table_lines = []
            
            for line in lines:
                if '|' in line and not line.strip().startswith('#'):
                    # 跳过分隔行（只包含 |----| 的行）
                    if not re.match(r'^\s*\|[\s\-:]+\|.*$', line):
                        # 清理表格行
                        cells = [cell.strip() for cell in line.split('|')[1:-1]]  # 去掉首尾空元素
                        if len(cells) > 1:  # 确保有数据
                            table_lines.append(cells)
            
            if len(table_lines) >= 2:
                # 第一行是表头
                headers = table_lines[0]
                data = table_lines[1:]
                
                # 创建DataFrame
                df = pd.DataFrame(data, columns=headers)
                tables.append(('利润表', df))  # 手动指定表名
    
    # 处理其他表格（有标题的）
    for i in range(1, len(sections), 2):
        if i + 1 < len(sections):
            table_name = sections[i].strip()
            table_content = sections[i + 1].strip()
            
            # 解析单个表格
            lines = table_content.split('\n')
            table_lines = []
            
            for line in lines:
                if '|' in line and not line.strip().startswith('#'):
                    # 跳过分隔行（只包含 |----| 的行）
                    if not re.match(r'^\s*\|[\s\-:]+\|.*$', line):
                        # 清理表格行
                        cells = [cell.strip() for cell in line.split('|')[1:-1]]  # 去掉首尾空元素
                        if len(cells) > 1:  # 确保有数据
                            table_lines.append(cells)
            
            if len(table_lines) >= 2:
                # 第一行是表头
                headers = table_lines[0]
                data = table_lines[1:]
                
                # 创建DataFrame
                df = pd.DataFrame(data, columns=headers)
                tables.append((table_name, df))  # 返回 (表名, DataFrame) 的元组
    
    return tables

def create_table_image(df, title, output_path):
    """将DataFrame转换为图片"""
    # 复制DataFrame以避免修改原始数据
    df_display = df.copy()
    
    # 将0.00替换为空字符串，避免财务数据的歧义
    for col in df_display.columns:
        df_display[col] = df_display[col].astype(str)
        df_display[col] = df_display[col].replace('0.00', '')
        df_display[col] = df_display[col].replace('0', '')  # 也处理单个0
    
    # 计算每列的最大字符长度
    col_widths = []
    for col in df_display.columns:
        max_len = len(str(col))
        for val in df_display[col]:
            max_len = max(max_len, len(str(val)))
        col_widths.append(max_len)
    
    # 根据内容自适应设置图片大小，稍微增加一点宽度
    fig_width = max(7, sum(col_widths) * 0.09 + 1.2)  # 从0.08增加到0.09，最小宽度从6增加到7
    fig_height = max(4, len(df) * 0.25 + 1.5)
    
    fig, ax = plt.subplots(figsize=(fig_width, fig_height))
    ax.axis('tight')
    ax.axis('off')
    
    # 创建表格
    table = ax.table(cellText=df_display.values,
                    colLabels=df_display.columns,
                    cellLoc='center',
                    loc='center',
                    bbox=[0, 0, 1, 1])
    
    # 设置表格样式
    table.auto_set_font_size(False)
    table.set_fontsize(9)
    table.scale(1, 1.5)
    
    # 设置列宽自适应
    for i, width in enumerate(col_widths):
        table.auto_set_column_width([i])
    
    # 设置所有单元格为白色背景，黑色边框
    for i in range(len(df_display) + 1):
        for j in range(len(df_display.columns)):
            table[(i, j)].set_facecolor('white')
            table[(i, j)].set_edgecolor('black')
            table[(i, j)].set_linewidth(1)
            table[(i, j)].set_text_props(color='black')
    
    # 添加标题
    plt.title(title, fontsize=16, fontweight='bold', pad=20)
    
    # 调整布局
    plt.tight_layout()
    
    # 保存图片
    plt.savefig(output_path, dpi=300, bbox_inches='tight', 
                facecolor='white', edgecolor='none')
    plt.close()
    
    print(f"表格图片已保存: {output_path}")

def process_dataset(dataset_path, output_dir="./data/table_images/FinAR-Bench"):
    """
    处理数据集，提取表格并生成图片
    """
    print("正在加载数据集...")
    dataset = load_from_disk(dataset_path)
    
    print(f"数据集结构: {dataset}")
    
    # 创建输出目录
    os.makedirs(output_dir, exist_ok=True)
    
    # 处理验证集和测试集
    for split_name in ['validation', 'test']:
        if split_name in dataset:
            print(f"\n处理 {split_name} 集...")
            split_data = dataset[split_name]
            
            for i, item in enumerate(split_data):
                text_content = item['text']
                
                # 提取表格内容
                table_content, file_path = extract_table_from_text(text_content)
                
                if table_content:
                    # 解析markdown表格（可能包含多张表）
                    tables = parse_markdown_table(table_content)
                    
                    # 提取文件名数字
                    filename_num = extract_filename_number(file_path)
                    
                    # 为每张表创建图片
                    for j, (table_name, df) in enumerate(tables):
                        # 清理表名，移除特殊字符
                        clean_table_name = re.sub(r'[^\w\u4e00-\u9fff]', '_', table_name)
                        clean_table_name = clean_table_name[:20]  # 限制长度
                        
                        # 创建图片文件名
                        image_filename = f"{split_name}_{i}_{filename_num}_{clean_table_name}.png"
                        output_path = os.path.join(output_dir, image_filename)
                        
                        # 创建图片
                        create_table_image(df, table_name, output_path)
                else:
                    print(f"第 {i} 条数据没有找到表格内容")

def main():
    """
    主函数
    """
    dataset_path = "./data/SAIFS-AiHub_FinAR-Bench"
    output_dir = "./data/table_images/FinAR-Bench"
    
    if not os.path.exists(dataset_path):
        print(f"数据集路径不存在: {dataset_path}")
        return
    
    print("开始处理数据集...")
    process_dataset(dataset_path, output_dir)
    print("处理完成！")

if __name__ == "__main__":
    main()