# -*- coding: utf-8 -*-
import json
import os

def extract_profit_statements():
    """从数据集中提取只包含利润表的陈述"""
    
    input_file = "./data/FinAR-Bench_single_table_statements.json"
    output_file = "./data/FinAR-Bench_profit_statements.json"
    
    print("正在加载数据...")
    
    # 加载原始数据
    with open(input_file, 'r', encoding='utf-8') as f:
        all_data = json.load(f)
    
    print(f"原始数据总数: {len(all_data)}")
    
    # 过滤只包含利润表的数据
    profit_statements = []
    
    for item in all_data:
        table_type = item.get('table_type', '')
        if table_type == '利润表':
            profit_statements.append(item)
    
    print(f"利润表相关陈述数量: {len(profit_statements)}")
    
    # 保存结果
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(profit_statements, f, ensure_ascii=False, indent=2)
    
    print(f"利润表陈述已保存到: {output_file}")
    
    # 显示一些统计信息
    print("\n统计信息:")
    print(f"- 总陈述数: {len(profit_statements)}")
    
    # 按split分组统计
    split_stats = {}
    for item in profit_statements:
        split = item.get('split', 'unknown')
        split_stats[split] = split_stats.get(split, 0) + 1
    
    print("- 按数据集分组:")
    for split, count in split_stats.items():
        print(f"  {split}: {count} 条")
    
    # 按正确性分组统计
    correctness_stats = {}
    for item in profit_statements:
        correct = item.get('correct', 'unknown')
        correctness_stats[correct] = correctness_stats.get(correct, 0) + 1
    
    print("- 按正确性分组:")
    for correct, count in correctness_stats.items():
        print(f"  {correct}: {count} 条")
    
    # 显示前几条示例
    print(f"\n前5条利润表陈述示例:")
    for i, item in enumerate(profit_statements[:5]):
        print(f"{i+1}. {item['statement']}")
        print(f"   正确性: {item['correct']}")
        print(f"   数据集: {item['split']}")
        print(f"   PDF: {item['pdf_name']}")
        print()
    
    return profit_statements

def analyze_profit_statements():
    """分析利润表陈述的内容"""
    
    output_file = "./data/FinAR-Bench_profit_statements.json"
    
    if not os.path.exists(output_file):
        print("请先运行 extract_profit_statements() 生成利润表数据")
        return
    
    with open(output_file, 'r', encoding='utf-8') as f:
        profit_data = json.load(f)
    
    print(f"分析 {len(profit_data)} 条利润表陈述...")
    
    # 分析陈述中的关键词
    keywords = [
        "营业收入", "营业成本", "营业利润", "净利润", "利润总额",
        "销售费用", "管理费用", "财务费用", "投资收益", "营业外收入",
        "所得税", "基本每股收益", "稀释每股收益", "归属于母公司"
    ]
    
    keyword_stats = {}
    for keyword in keywords:
        count = sum(1 for item in profit_data if keyword in item['statement'])
        if count > 0:
            keyword_stats[keyword] = count
    
    print("\n关键词出现频率:")
    for keyword, count in sorted(keyword_stats.items(), key=lambda x: x[1], reverse=True):
        print(f"  {keyword}: {count} 次")
    
    # 分析陈述类型
    statement_types = {
        "增长率": sum(1 for item in profit_data if "增长率" in item['statement']),
        "比例": sum(1 for item in profit_data if "比例" in item['statement']),
        "大于": sum(1 for item in profit_data if "大于" in item['statement']),
        "小于": sum(1 for item in profit_data if "小于" in item['statement']),
        "上升": sum(1 for item in profit_data if "上升" in item['statement']),
        "下降": sum(1 for item in profit_data if "下降" in item['statement']),
        "增长": sum(1 for item in profit_data if "增长" in item['statement']),
        "减少": sum(1 for item in profit_data if "减少" in item['statement'])
    }
    
    print("\n陈述类型分析:")
    for stmt_type, count in sorted(statement_types.items(), key=lambda x: x[1], reverse=True):
        if count > 0:
            print(f"  {stmt_type}: {count} 次")

def main():
    """主函数"""
    print("=" * 60)
    print("提取利润表陈述")
    print("=" * 60)
    
    # 提取利润表陈述
    profit_statements = extract_profit_statements()
    
    print("\n" + "=" * 60)
    print("分析利润表陈述")
    print("=" * 60)
    
    # 分析利润表陈述
    analyze_profit_statements()
    
    print("\n✅ 完成！")

if __name__ == "__main__":
    main()
