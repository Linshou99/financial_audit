# -*- coding: utf-8 -*-
import json
import re
import os
from datasets import load_from_disk

# 定义三种财务报表的项目名称
FINANCIAL_STATEMENT_ITEMS = {
    "利润表": [
        "营业总收入", "营业收入", "金融资产利息收入", "已赚保费", "手续费及佣金收入",
        "营业总成本", "营业成本", "金融资产利息支出", "手续费及佣金支出", "退保金",
        "提取保险合同准备金净额", "保单红利支出", "分保费用", "营业税金及附加",
        "销售费用", "管理费用", "财务费用", "资产减值损失", "公允价值变动收益",
        "投资收益", "对联营企业和合营企业的投资收益", "汇兑收益", "营业利润",
        "营业外收入", "营业外支出", "非流动资产处置净损失", "利润总额", "所得税",
        "净利润", "归属于母公司所有者的净利润", "少数股东损益", "基本每股收益", "稀释每股收益"
    ],
    
    "资产负债表": [
        "货币资金", "结算备付金", "拆出资金", "交易性金融资产", "应收票据",
        "应收帐款", "预付帐款", "应收保费", "应收分保账款", "应收分保合同准备金",
        "应收利息", "应收股利", "其他应收款", "买入返售金融资产", "存货",
        "一年内到期的非流动资产", "其他流动资产", "流动资产合计", "发放贷款和垫款",
        "可供出售金融资产", "持有至到期投资", "长期应收款", "长期股权投资",
        "投资性房地产", "固定资产净额", "在建工程", "工程物资", "固定资产清理",
        "生产性生物资产", "油气资产", "无形资产", "开发支出", "商誉",
        "长期待摊费用", "递延税款借项合计", "其他长期资产", "非流动资产合计",
        "资产总计", "短期借款", "向中央银行借款", "吸收存款及同业存放", "拆入资金",
        "交易性金融负债", "应付票据", "应付帐款", "预收帐款", "卖出回购金融资产款",
        "应付手续费及佣金", "应付职工薪酬", "应交税金", "应付利息", "应付股利",
        "其他应付款", "应付分保账款", "保险合同准备金", "代理买卖证券款",
        "代理承销证券款", "一年内到期的长期负债", "其他流动负债", "流动负债合计",
        "长期借款", "应付债券", "长期应付款", "专项应付款", "预计负债",
        "递延税款贷项合计", "其他长期负债", "长期负债合计", "负债合计",
        "股本", "资本公积", "库存股", "盈余公积", "一般风险准备",
        "未分配利润", "外币报表折算差额", "归属于母公司所有者权益合计",
        "少数股东权益", "股东权益合计"
    ],
    
    "现金流量表": [
        "销售商品提供劳务收到的现金", "客户存款和同业存放款项净增加额",
        "向中央银行借款净增加额", "向其他金融机构拆入资金净增加额",
        "收到原保险合同保费取得的现金", "收到再保险业务现金净额",
        "保户储金及投资款净增加额", "处置交易性金融资产净增加额",
        "拆入资金净增加额", "回购业务资金净增加额", "收到的税费返还",
        "收到的其他与经营活动有关的现金", "经营活动现金流入小计",
        "购买商品接受劳务支付的现金", "客户贷款及垫款净增加额",
        "支付原保险合同赔付款项的现金", "支付保单红利的现金",
        "支付给职工以及为职工支付的现金", "支付的各项税费",
        "支付的其他与经营活动有关的现金", "经营活动现金流出小计",
        "经营活动现金流量净额", "收回投资所收到的现金",
        "取得投资收益所收到的现金", "处置固定资产、无形资产和其他长期资产而收回的现金",
        "收到的其他与投资活动有关的现金", "投资活动现金流入小计",
        "购建固定资产、无形资产和其他长期资产所支付的现金",
        "投资所支付的现金", "质押贷款净增加额", "取得子公司及其他营业单位支付的现金净额",
        "支付的其他与投资活动有关的现金", "投资活动现金流出小计",
        "投资活动产生的现金流量净额", "吸收投资所收到的现金",
        "吸收投资所收到的现金中的子公司吸收少数股东权益性投资收到的现金",
        "借款所收到的现金", "发行债券所收到的现金", "收到其他与筹资活动有关的现金",
        "筹资活动现金流入小计", "偿还债务所支付的现金",
        "分配股利利润或偿付利息所支付的现金",
        "分配股利利润或偿付利息所支付的现金中的支付少数股东的股利",
        "支付的其他与筹资活动有关的现金", "筹资活动现金流出小计",
        "筹资活动产生的现金流量净额", "汇率变动对现金的影响",
        "现金及现金等价物净增加额", "现金及现金等价物余额"
    ]
}

# 添加一些常见的财务指标名称
# FINANCIAL_RATIOS = [
#     "资产负债率", "流动比率", "速动比率", "产权比率", "权益乘数",
#     "营业周期", "存货周转率", "存货周转天数", "应收账款周转率", "应收账款周转天数",
#     "应付账款周转率", "应付账款周转天数", "流动资产周转率", "固定资产周转率",
#     "总资产周转率", "净资产收益率", "总资产收益率", "销售净利率", "销售毛利率",
#     "期间费用率", "财务费用与营业收入的比例", "管理费用与营业收入的比例",
#     "销售费用与营业收入的比例", "经营活动现金流量净额与净利润的比例",
#     "销售商品提供劳务收到的现金与营业收入的比例"
# ]

def get_statement_type(statement):
    """
    判断一个条件陈述涉及哪种财务报表
    """
    statement_lower = statement.lower()
    
    # 检查涉及的项目
    involved_tables = set()
    
    for table_name, items in FINANCIAL_STATEMENT_ITEMS.items():
        for item in items:
            if item in statement:
                involved_tables.add(table_name)
    
    # 检查财务指标
    # for ratio in FINANCIAL_RATIOS:
    #     if ratio in statement:
    #         # 财务指标可能涉及多张表，需要进一步判断
    #         if "资产负债" in ratio or "流动" in ratio or "速动" in ratio or "产权" in ratio or "权益" in ratio:
    #             involved_tables.add("资产负债表")
    #         elif "营业" in ratio or "存货" in ratio or "应收" in ratio or "应付" in ratio or "销售" in ratio or "期间费用" in ratio or "财务费用" in ratio or "管理费用" in ratio:
    #             # 这些指标可能涉及多张表，暂时跳过
    #             pass
    #         elif "现金流量" in ratio or "现金" in ratio:
    #             involved_tables.add("现金流量表")
    
    return list(involved_tables)

    
   

def extract_single_table_statements(dataset_path, output_path="./data/single_table_statements.json"):
    """
    从数据集中提取只涉及单张表的事实陈述
    """
    print("正在加载数据集...")
    dataset = load_from_disk(dataset_path)
    
    all_statements = []
    
    # 处理验证集和测试集
    for split_name in ['validation', 'test']:
        if split_name in dataset:
            print(f"\n处理 {split_name} 集...")
            split_data = dataset[split_name]
            
            for i, item in enumerate(split_data):
                text_content = item['text']
                
                try:
                    # 解析JSON数据
                    data = json.loads(text_content)
                    
                    # 查找推理任务
                    if 'instances' in data:
                        instances = data['instances']
                        
                        for instance in instances:
                            if instance.get('task_type') == 'reasoning':
                                # 获取条件
                                conditions = instance.get('conditions', '')
                                ground_truth = instance.get('ground_truth', '')
                                
                                # 解析ground_truth获取每个条件的真假值
                                truth_values = {}
                                if ground_truth:
                                    lines = ground_truth.split('\n')
                                    # print(lines)
                                    for line in lines:
                                        if '|' in line and not '----' in line:
                                            parts = [p.strip() for p in line.split('|')]
                                            if len(parts) >= 3:
                                                try:
                                                    index = int(parts[1])
                                                    value = int(parts[2])
                                                    truth_values[index] = value
                                                except (ValueError, IndexError):
                                                    continue
                                
                                # 解析conditions
                                if conditions:
                                    lines = conditions.split('\n')
                                    # print(lines)
                                    for line in lines:
                                        if '|' in line and not '----' in line:
                                            parts = [p.strip() for p in line.split('|')]
                                            if len(parts) >= 3:
                                                try:
                                                    index = int(parts[1])
                                                    statement = parts[2]
                                                    # print(statement)
                                                    # 判断该陈述是否只涉及单张表
                                                    involved_tables = get_statement_type(statement)
                                                    # 如果涉及多张表，则不是单表条件
                                                    if len(involved_tables) != 1:
                                                        is_single_table = False
                                                        table_name = None
                                                    else: 
                                                        is_single_table =  True
                                                        table_name = involved_tables[0]
                                                    # 只保留涉及单张表的陈述
                                                    if is_single_table:
                                                        
                                                        # 获取真假值
                                                        is_correct = truth_values.get(index, 0) == 1
                                                        
                                                        # 提取PDF文件名
                                                        file_path = data.get('file_path', '')
                                                        if file_path:
                                                            pdf_name = os.path.basename(file_path).replace('.pdf', '')
                                                            
                                                            # 构建图片路径
                                                            image_path = f"data/table_images/FinAR-Bench/{split_name}_{i}_{pdf_name}_{table_name}.png"
                                                            
                                                            # 创建陈述数据，在statement开头补充"公司2023年"
                                                            full_statement = f"公司2023年{statement}"
                                                            statement_data = {
                                                                "correct": "correct" if is_correct else "incorrect",
                                                                "statement": full_statement,
                                                                "image_path": image_path,
                                                                "table_type": table_name,
                                                                "pdf_name": pdf_name,
                                                                "split": split_name,
                                                                "item_index": i,
                                                                "condition_index": index
                                                            }
                                                            
                                                            all_statements.append(statement_data)
                                                            
                                                except (ValueError, IndexError):
                                                    continue
                
                except json.JSONDecodeError:
                    continue
    
    # 保存结果
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(all_statements, f, ensure_ascii=False, indent=2)
    
    print(f"\n提取完成！")
    print(f"总共提取了 {len(all_statements)} 个单表事实陈述")
    print(f"结果已保存到: {output_path}")
    
    # 统计各表类型的数量
    table_stats = {}
    correct_stats = {"correct": 0, "incorrect": 0}
    
    for stmt in all_statements:
        table_type = stmt['table_type']
        correct = stmt['correct']
        
        table_stats[table_type] = table_stats.get(table_type, 0) + 1
        correct_stats[correct] += 1
    
    print(f"\n各表类型统计:")
    for table_type, count in table_stats.items():
        print(f"  {table_type}: {count} 个陈述")
    
    print(f"\n真假值统计:")
    print(f"  正确陈述: {correct_stats['correct']} 个")
    print(f"  错误陈述: {correct_stats['incorrect']} 个")
    
    return all_statements

def main():
    """
    主函数
    """
    dataset_path = "./data/SAIFS-AiHub_FinAR-Bench"
    output_path = "./data/FinAR-Bench_single_table_statements.json"
    
    if not os.path.exists(dataset_path):
        print(f"数据集路径不存在: {dataset_path}")
        return
    
    print("开始提取单表事实陈述...")
    statements = extract_single_table_statements(dataset_path, output_path)
    
    # 显示一些示例
    print(f"\n示例数据:")
    for i, stmt in enumerate(statements[:5]):
        print(f"\n示例 {i+1}:")
        print(f"  陈述: {stmt['statement']}")
        print(f"  类型: {stmt['correct']}")
        print(f"  表类型: {stmt['table_type']}")
        print(f"  图片路径: {stmt['image_path']}")

if __name__ == "__main__":
    main()
