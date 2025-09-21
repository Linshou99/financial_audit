from datasets import load_dataset
import os

def download_and_save_dataset(dataset_id, cache_dir="./cache", data_dir="./data"):
    """
    下载并保存数据集
    
    Args:
        dataset_id: 数据集ID，如 "SAIFS-AiHub/FinAR-Bench"
        cache_dir: 缓存目录
        data_dir: 数据保存目录
    """
    print(f"正在下载数据集: {dataset_id}")
    
    # 加载数据集
    ds = load_dataset(dataset_id, cache_dir=cache_dir)
    
    print(f"数据集信息: {ds}")
    
    # 创建数据集目录名（将斜杠替换为下划线）
    dataset_name = dataset_id.replace("/", "_")
    save_path = os.path.join(data_dir, dataset_name)
    
    # 保存数据集
    ds.save_to_disk(save_path)
    print(f"数据集已保存到: {save_path}")
    
    return ds

# 使用示例
if __name__ == "__main__":
    # 单个数据集
    ds = download_and_save_dataset("SAIFS-AiHub/FinAR-Bench")
    
    # 多个数据集示例（取消注释使用）
    # datasets_to_download = [
    #     "SAIFS-AiHub/FinAR-Bench",
    #     "your-other-dataset-id",
    #     # 添加更多数据集
    # ]
    # 
    # for dataset_id in datasets_to_download:
    #     download_and_save_dataset(dataset_id)