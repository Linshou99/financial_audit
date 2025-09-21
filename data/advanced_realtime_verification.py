# -*- coding: utf-8 -*-
import os
import json
import base64
import time
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from openai import OpenAI
import queue
import signal
import sys
from collections import deque
from dataclasses import dataclass
from typing import Optional, Dict, List
import re
from PIL import Image, ImageDraw, ImageFont
from qwen_vl_utils import smart_resize
from tqdm import tqdm

# --- Configuration ---
# 像素范围配置（调整为支持更大图片，减少缩放）
MIN_PIXELS = 8 * 28 * 28  # 401,408
MAX_PIXELS = 16384 * 28 * 28  # 10,444,017 (约1044万像素，支持保持原图尺寸)
IMAGE_FACTOR = 28

@dataclass
class Config:
    DASHSCOPE_API_KEY: str = os.getenv("DASHSCOPE_API_KEY", "")
    BASE_URL: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    MODEL_NAME: str = "qwen-vl-max"
    INPUT_DATA_PATH: str = "./data/FinAR-Bench_profit_statements.json"
    OUTPUT_PATH: str = "./data/FinAR-Bench_profit_statements_results.json"
    MAX_WORKERS: int = 15  # 最大工作线程数
    RPM_LIMIT: int = 1200  # 每分钟请求限制
    RPS_LIMIT: float = 1200 / 60  # 每秒请求限制 (20)
    REQUEST_INTERVAL: float = 1.0 / (1200 / 60)  # 请求间隔 (0.05秒)
    BURST_LIMIT: int = 5  # 突发请求限制
    TIMEOUT: int = 30
    MAX_RETRIES: int = 3
    BATCH_SIZE: int = 10  # 批处理大小
    PROGRESS_SAVE_INTERVAL: int = 20  # 每N个请求保存一次进度

config = Config()

# 全局变量
request_times = deque()
rate_limiter_lock = threading.Lock()
results_lock = threading.Lock()
all_results = []
stats_lock = threading.Lock()
stats = {
    "total_requests": 0,
    "successful_requests": 0,
    "failed_requests": 0,
    "rate_limited_requests": 0,
    "start_time": None,
    "last_request_time": None
}

class RateLimiter:
    """高级速率限制器"""
    
    def __init__(self, rpm_limit: int, burst_limit: int = 5):
        self.rpm_limit = rpm_limit
        self.burst_limit = burst_limit
        self.requests = deque()
        self.lock = threading.Lock()
    
    def wait_if_needed(self):
        """等待直到可以发送请求"""
        with self.lock:
            current_time = time.time()
            
            # 清理1分钟前的请求记录
            while self.requests and current_time - self.requests[0] >= 60:
                self.requests.popleft()
            
            # 检查RPM限制
            if len(self.requests) >= self.rpm_limit:
                sleep_time = 60 - (current_time - self.requests[0])
                if sleep_time > 0:
                    print(f"⏳ 达到RPM限制，等待 {sleep_time:.2f} 秒...")
                    time.sleep(sleep_time)
                    current_time = time.time()
            
            # 检查突发限制
            recent_requests = sum(1 for req_time in self.requests if current_time - req_time < 1)
            if recent_requests >= self.burst_limit:
                sleep_time = 1 - (current_time - self.requests[-self.burst_limit])
                if sleep_time > 0:
                    time.sleep(sleep_time)
                    current_time = time.time()
            
            # 记录当前请求
            self.requests.append(current_time)

rate_limiter = RateLimiter(config.RPM_LIMIT, config.BURST_LIMIT)

def clean_json_content(content):
    """清理JSON结果中的markdown代码块标记"""
    content = re.sub(r'^```(?:json)?\s*', '', content, flags=re.MULTILINE)
    content = re.sub(r'\s*```$', '', content, flags=re.MULTILINE)
    content = re.sub(r'^```.*$', '', content, flags=re.MULTILINE)
    content = content.strip()
    return content

def get_optimized_prompt():
    """优化的事实核查提示词"""
    return """
你是一名专注于金融财务数据分析的事实核查专家。所提供的图片内容均为公司财务报表（如现金流量表、利润表等）或金融图表。请根据提供的图片内容，判断给定陈述是否正确、错误或不相关。
核心规则：
- correct：陈述内容与图片中的金融数据事实相符。
- incorrect：陈述内容与图片中的金融数据事实相悖。
- irrelevant：陈述内容完全无法通过图片中的金融数据进行验证（例如：讨论了图片中未出现的财务指标或公司）。
- 不完整但仍正确：即使陈述未提及所有细节，但只要其所述内容准确，即应判断为“correct”。
- 输出格式：你只能输出一个完整的JSON对象，不要有任何其他前置、后缀或解释性文字。
输出JSON格式：
{
  "reasoning": "基于财务数据和报表逻辑的推理过程及理由",
  "judgment": "correct/incorrect/irrelevant",
  "key_evidence": [
    {
      "content": "支持判断的关键证据内容，如：'-82,600,573.40'、'经营活动现金流量净额'、图表中的特定数据点等",
      "bbox": [x1, y1, x2, y2]
    }
  ]
}
Statement: """

def encode_image_to_base64(image_path: str) -> Optional[str]:
    """将图片文件编码为Base64字符串"""
    try:
        with open(image_path, "rb") as image_file:
            return base64.b64encode(image_file.read()).decode('utf-8')
    except FileNotFoundError:
        print(f"❌ 图片文件未找到: {image_path}")
        return None
    except Exception as e:
        print(f"❌ 编码图片失败: {e}")
        return None

def make_single_request(statement_data: Dict, retry_count: int = 0) -> Optional[Dict]:
    """发送单个请求"""
    try:
        # 速率限制
        rate_limiter.wait_if_needed()
        
        statement = statement_data['statement']
        image_path = statement_data['image_path']
        
        # 检查图片文件是否存在
        if not os.path.exists(image_path):
            print(f"⚠️ 图片文件不存在，跳过: {image_path}")
            return None
        
        encoded_image = encode_image_to_base64(image_path)
        if encoded_image is None:
            return None
        
        prompt_text = get_optimized_prompt() + statement
        
        # 创建OpenAI客户端
        client = OpenAI(
            api_key=config.DASHSCOPE_API_KEY,
            base_url=config.BASE_URL,
            timeout=config.TIMEOUT
        )
        
        print(f"🚀 发送请求: {statement[:50]}...")
        
        # 获取原图尺寸并计算调整后的尺寸
        with Image.open(image_path) as img:
            original_width, original_height = img.size
            print(f"🖼️ 原图尺寸: {original_width} x {original_height}")
        
        # 计算调整后的尺寸
        processed_height, processed_width = smart_resize(
            original_height, original_width, factor=IMAGE_FACTOR,
            min_pixels=MIN_PIXELS, max_pixels=MAX_PIXELS
        )
        print(f"📏 处理后尺寸: {processed_width} x {processed_height}")
        
        response = client.chat.completions.create(
            model=config.MODEL_NAME,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt_text},
                        {
                            "type": "image_url",
                            "min_pixels": MIN_PIXELS,
                            "max_pixels": MAX_PIXELS,
                            "image_url": {
                                "url": f"data:image/png;base64,{encoded_image}"
                            }
                        }
                    ]
                }
            ],
            temperature=0.6,
            max_tokens=2048
        )
        
        # 解析模型输出
        if response.choices:
            content = response.choices[0].message.content
            print(f"🔍 原始模型输出: {content[:200]}...")
            
            # 清理JSON内容
            cleaned_content = clean_json_content(content)
            print(f"🧹 清理后内容: {cleaned_content[:200]}...")
            
            try:
                model_output = json.loads(cleaned_content)
                print(f"✅ JSON解析成功: {model_output.get('judgment', 'unknown')}")
            except json.JSONDecodeError as e:
                print(f"❌ JSON解析失败: {e}")
                print(f"清理后的内容: {cleaned_content}")
                model_output = {"judgment": "parse_error", "reasoning": f"JSON解析失败: {str(e)}"}
        else:
            model_output = {"judgment": "error", "reasoning": "无响应内容"}
        
        # 合并结果
        merged_result = {
            "original_statement": statement,
            "ground_truth_correct": statement_data['correct'],
            "model_judgment": model_output.get('judgment'),
            "model_reasoning": model_output.get('reasoning'),
            "model_key_evidence": model_output.get('key_evidence'),
            "image_path": image_path,
            "table_type": statement_data['table_type'],
            "pdf_name": statement_data['pdf_name'],
            "split": statement_data['split'],
            "condition_index": statement_data['condition_index']
        }
        
        # 如果成功解析JSON且有bbox，创建可视化图片
        if (model_output.get('judgment') not in ['parse_error', 'error'] and 
            model_output.get('key_evidence') and 
            os.path.exists(image_path)):
            
            # 将bbox坐标从处理后尺寸映射回原图尺寸
            if 'key_evidence' in model_output:
                evidence_list = model_output['key_evidence']
                if isinstance(evidence_list, list):
                    for i, evidence in enumerate(evidence_list):
                        if 'bbox' in evidence and len(evidence['bbox']) >= 4:
                            bbox = evidence['bbox']
                            x1, y1, x2, y2 = bbox
                            # 坐标映射：从处理后尺寸映射到原图尺寸
                            orig_x1 = int(x1 / processed_width * original_width)
                            orig_y1 = int(y1 / processed_height * original_height)
                            orig_x2 = int(x2 / processed_width * original_width)
                            orig_y2 = int(y2 / processed_height * original_height)
                            
                            # 更新bbox为原图坐标
                            model_output['key_evidence'][i]['bbox'] = [orig_x1, orig_y1, orig_x2, orig_y2]
                            model_output['key_evidence'][i]['bbox_processed'] = bbox  # 保留处理后的坐标
            
            # 添加图片尺寸信息
            model_output['image_info'] = {
                'original_size': [original_width, original_height],
                'processed_size': [processed_width, processed_height]
            }
            
            # 创建输出目录
            bbox_output_dir = "./data/bbox_visualizations"
            os.makedirs(bbox_output_dir, exist_ok=True)
            
            # 生成输出文件名
            safe_statement = re.sub(r'[^\w\u4e00-\u9fff]', '_', statement[:30])
            output_filename = f"{statement_data['split']}_{statement_data['item_index']}_{statement_data['pdf_name']}_{safe_statement}_bbox.png"
            bbox_output_path = os.path.join(bbox_output_dir, output_filename)
            
            # 绘制bbox
            if draw_bbox_on_image(image_path, model_output, bbox_output_path):
                merged_result["bbox_visualization_path"] = bbox_output_path
                print(f"🎨 已创建bbox可视化: {bbox_output_path}")
            else:
                print(f"⚠️ bbox可视化创建失败: {image_path}")
        
        print(f"✅ 成功: {statement[:30]}... -> {model_output.get('judgment', 'unknown')}")
        
        # 更新统计信息（注意：这里不再更新，因为在线程池中会重复更新）
        with stats_lock:
            stats["last_request_time"] = time.time()
        
        return merged_result
        
    except Exception as e:
        print(f"❌ 请求异常: {e}")
        
        # 更新统计信息（注意：这里不再更新，因为在线程池中会重复更新）
        
        # 重试逻辑
        if retry_count < config.MAX_RETRIES:
            print(f"🔄 重试 {retry_count + 1}/{config.MAX_RETRIES}...")
            time.sleep(2 ** retry_count)  # 指数退避
            return make_single_request(statement_data, retry_count + 1)
        
        return None

def process_single_statement(statement_data: Dict) -> Optional[Dict]:
    """处理单个陈述的包装函数"""
    with stats_lock:
        stats["total_requests"] += 1
    
    result = make_single_request(statement_data)
    if result:
        with results_lock:
            all_results.append(result)
    return result

def load_statements(limit: Optional[int] = None) -> List[Dict]:
    """加载陈述数据"""
    print(f"📊 正在加载数据文件: {config.INPUT_DATA_PATH}")
    
    with open(config.INPUT_DATA_PATH, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    if limit:
        data = data[:limit]
    
    print(f"📊 加载了 {len(data)} 条陈述")
    return data

def calculate_accuracy(results: List[Dict]) -> tuple:
    """计算准确率"""
    correct_count = 0
    total_count = 0
    
    judgment_stats = {"correct": 0, "incorrect": 0, "irrelevant": 0, "error": 0, "parse_error": 0}
    
    for result in results:
        if result.get('model_judgment'):
            total_count += 1
            judgment_stats[result['model_judgment']] = judgment_stats.get(result['model_judgment'], 0) + 1
            
            if result['model_judgment'] == result['ground_truth_correct']:
                correct_count += 1
    
    accuracy = (correct_count / total_count * 100) if total_count > 0 else 0
    
    print(f"\n📈 结果统计:")
    print(f"总请求数: {len(results)}")
    print(f"有效响应数: {total_count}")
    print(f"准确率: {accuracy:.2f}% ({correct_count}/{total_count})")
    print(f"判断分布: {judgment_stats}")
    
    return accuracy, judgment_stats

def draw_bbox_on_image(image_path, json_data, output_path):
    """在原图上绘制bbox（支持多个证据）"""
    try:
        # 打开原图
        image = Image.open(image_path)
        draw = ImageDraw.Draw(image)
        
        # 获取原图实际尺寸
        original_width, original_height = image.size
        print(f"🖼️ 原图尺寸: {original_width} x {original_height}")
        
        # 处理关键证据
        if 'key_evidence' in json_data:
            evidence_list = json_data['key_evidence']
            
            # 确保evidence_list是列表
            if not isinstance(evidence_list, list):
                evidence_list = [evidence_list]
            
            # 颜色映射
            color_map = {
                'data_point': '#FF6B6B',  # 红色
                'trend': '#4ECDC4',       # 青色
                'text': '#45B7D1',        # 蓝色
                'axis': '#96CEB4'         # 绿色
            }
            
            # 为每个证据绘制bbox
            for i, evidence in enumerate(evidence_list):
                if 'bbox' in evidence and len(evidence['bbox']) >= 4:
                    bbox = evidence['bbox']
                    evidence_type = evidence.get('evidence_type', 'unknown')
                    
                    x1, y1, x2, y2 = bbox
                    
                    # 确保坐标在图片范围内
                    x1 = max(0, min(x1, original_width))
                    y1 = max(0, min(y1, original_height))
                    x2 = max(0, min(x2, original_width))
                    y2 = max(0, min(y2, original_height))
                    
                    # 选择颜色
                    color = color_map.get(evidence_type, '#FFA500')  # 默认橙色
                    
                    # 绘制矩形框
                    draw.rectangle([(x1, y1), (x2, y2)], outline=color, width=3)
                    
                    # 在框的左上角添加编号
                    try:
                        # 尝试加载字体
                        font = ImageFont.truetype("/System/Library/Fonts/Arial.ttf", 16)
                    except:
                        # 如果无法加载字体，使用默认字体
                        font = ImageFont.load_default()
                    
                    # 绘制证据编号
                    text = f"{i+1}"
                    text_bbox = draw.textbbox((0, 0), text, font=font)
                    text_width = text_bbox[2] - text_bbox[0]
                    text_height = text_bbox[3] - text_bbox[1]
                    
                    # 在框的左上角绘制编号
                    text_x = max(0, x1 - text_width - 5)
                    text_y = max(0, y1 - text_height - 5)
                    
                    # 绘制背景
                    draw.rectangle([text_x-2, text_y-2, text_x+text_width+2, text_y+text_height+2], 
                                 fill=color, outline=color)
                    # 绘制文字
                    draw.text((text_x, text_y), text, fill='white', font=font)
                    
                    print(f"🎯 绘制证据 {i+1}: {evidence_type} 坐标: [{x1}, {y1}, {x2}, {y2}]")
        
        # 保存图片
        image.save(output_path)
        print(f"💾 已保存标注图片: {output_path}")
        return True
        
    except Exception as e:
        print(f"❌ 绘制bbox失败: {e}")
        return False

def save_progress():
    """保存当前进度"""
    with results_lock:
        if all_results:
            progress_file = config.OUTPUT_PATH.replace('.json', '_progress.json')
            with open(progress_file, 'w', encoding='utf-8') as f:
                json.dump(all_results, f, ensure_ascii=False, indent=2)
            print(f"💾 进度已保存到: {progress_file}")

def print_stats():
    """打印统计信息"""
    with stats_lock:
        if stats["start_time"]:
            elapsed = time.time() - stats["start_time"]
            rps = stats["total_requests"] / elapsed if elapsed > 0 else 0
            print(f"📊 统计: 总请求 {stats['total_requests']}, "
                  f"成功 {stats['successful_requests']}, "
                  f"失败 {stats['failed_requests']}, "
                  f"RPS {rps:.2f}")

def signal_handler(signum, frame):
    """处理中断信号"""
    print("\n🛑 收到中断信号，正在保存当前结果...")
    save_progress()
    print_stats()
    sys.exit(0)

def main():
    """主函数"""
    # 检查环境变量
    if not config.DASHSCOPE_API_KEY:
        print("❌ 请设置环境变量 DASHSCOPE_API_KEY")
        return
    
    # 设置信号处理
    signal.signal(signal.SIGINT, signal_handler)
    
    print("=" * 60)
    print("🚀 高级实时财务审计事实验证")
    print("=" * 60)
    print(f"RPM限制: {config.RPM_LIMIT}")
    print(f"RPS限制: {config.RPS_LIMIT}")
    print(f"突发限制: {config.BURST_LIMIT}")
    print(f"最大工作线程: {config.MAX_WORKERS}")
    print(f"批处理大小: {config.BATCH_SIZE}")
    print("=" * 60)
    
    # 加载数据
    # statements = load_statements(limit=2)  # 限制30条用于测试
    statements = load_statements()
    if not statements:
        print("❌ 没有找到陈述数据")
        return
    
    # 初始化统计信息
    with stats_lock:
        stats["start_time"] = time.time()
    
    # 预估处理时间
    print(f"🎯 开始使用线程池处理 {len(statements)} 条陈述...")
    
    # 基于RPM限制预估时间
    rpm_limit = config.RPM_LIMIT
    estimated_time_minutes = len(statements) / rpm_limit * 60
    print(f"⏱️ 基于RPM限制({rpm_limit}/分钟)预估时间: {estimated_time_minutes:.1f}分钟")
    
    # 基于并发数预估时间
    concurrent_time_minutes = len(statements) / config.MAX_WORKERS / (rpm_limit / 60)
    print(f"⚡ 基于并发数({config.MAX_WORKERS})预估时间: {concurrent_time_minutes:.1f}分钟")
    
    try:
        with ThreadPoolExecutor(max_workers=config.MAX_WORKERS) as executor:
            # 提交所有任务
            future_to_statement = {
                executor.submit(process_single_statement, stmt): stmt 
                for stmt in statements
            }
            
            # 创建进度条
            pbar = tqdm(total=len(statements), 
                       desc="🚀 处理财务陈述", 
                       unit="条",
                       ncols=100,
                       bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}, {rate_fmt}] {postfix}")
            
            completed = 0
            start_time = time.time()
            
            for future in as_completed(future_to_statement):
                completed += 1
                statement = future_to_statement[future]
                
                try:
                    result = future.result()
                    if result:
                        # 更新统计信息
                        with stats_lock:
                            stats["successful_requests"] += 1
                        
                        # 获取判断结果
                        judgment = result.get('model_judgment', 'unknown')
                        pbar.set_postfix_str(f"✅ {judgment} | {statement['statement'][:15]}...")
                    else:
                        with stats_lock:
                            stats["failed_requests"] += 1
                        pbar.set_postfix_str(f"❌ 失败 | {statement['statement'][:15]}...")
                except Exception as e:
                    with stats_lock:
                        stats["failed_requests"] += 1
                    pbar.set_postfix_str(f"💥 异常 | {str(e)[:15]}...")
                
                pbar.update(1)
                
                # 定期保存进度和更新预估时间
                if completed % config.PROGRESS_SAVE_INTERVAL == 0:
                    save_progress()
                    
                    # 计算实际处理速度和预估剩余时间
                    elapsed = time.time() - start_time
                    avg_time_per_item = elapsed / completed
                    remaining_items = len(statements) - completed
                    estimated_remaining = avg_time_per_item * remaining_items
                    
                    # 计算实际RPS
                    actual_rps = completed / elapsed
                    
                    pbar.set_description(f"🚀 处理财务陈述 (剩余: {estimated_remaining/60:.1f}分钟, RPS: {actual_rps:.1f})")
            
            pbar.close()
        
        # 最终统计
        end_time = time.time()
        duration = end_time - stats["start_time"]
        
        print(f"\n🎉 处理完成!")
        print(f"⏱️ 总耗时: {duration:.2f}秒")
        print(f"📊 平均每个请求: {duration/len(statements):.2f}秒")
        print_stats()
        
        # 计算准确率
        with results_lock:
            calculate_accuracy(all_results)
            
            # 保存最终结果
            with open(config.OUTPUT_PATH, 'w', encoding='utf-8') as f:
                json.dump(all_results, f, ensure_ascii=False, indent=2)
            
            print(f"\n💾 结果已保存到: {config.OUTPUT_PATH}")
        
    except KeyboardInterrupt:
        print("\n🛑 用户中断，正在保存当前结果...")
        save_progress()
        print_stats()
    except Exception as e:
        print(f"💥 处理过程中出错: {e}")
        save_progress()
        print_stats()

if __name__ == "__main__":
    main()
