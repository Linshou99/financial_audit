from datasets import load_from_disk

# 加载保存的数据集
dataset = load_from_disk("./data/SAIFS-AiHub_FinAR-Bench")

print("数据集结构:")
print(dataset)

print("\n验证集前5条数据:")
print(dataset['validation'][:1])

print("\n测试集前5条数据:")
# print(dataset['test'][:2])

# 查看数据集的列名
print("\n数据集列名:")
if 'validation' in dataset:
    print("验证集列名:", dataset['validation'].column_names)
if 'test' in dataset:
    print("测试集列名:", dataset['test'].column_names)
