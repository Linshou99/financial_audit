from openai import OpenAI
import os
import base64
import requests
import json
import re
from PIL import Image, ImageDraw, ImageFont
from qwen_vl_utils import smart_resize

def url_to_base64(url):
    """将图片URL转换为Base64编码"""
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        return base64.b64encode(response.content).decode('utf-8')
    except requests.exceptions.RequestException as e:
        raise Exception(f"图片下载失败: {e}")
        
def load_prompt_from_file(prompt_file="prompt.txt"):
    """从txt文件读取prompt"""
    try:
        if os.path.exists(prompt_file):
            with open(prompt_file, 'r', encoding='utf-8') as f:
                return f.read().strip()
        else:
            # 默认prompt
            return ''
    except Exception as e:
        print(f"读取prompt文件失败: {e}")
        return "请分析这张图片中的文字内容，判断是否需要翻译。请只返回'翻译'或'不翻译'。"

# 像素范围配置（调整为支持更大图片，减少缩放）
MIN_PIXELS = 4 * 28 * 28 
MAX_PIXELS = 16384 * 28 * 28  
IMAGE_FACTOR = 28

def get_fact_verification_prompt():
    return """   
You are a fact verification expert. Analyze the provided image and determine if the given statement is correct, incorrect, or irrelevant.

Task:
1. Analyze the statement against the image data
2. Provide clear reasoning for your judgment
3. Make a consistent judgment based on your reasoning
4. Find key evidence that supports your judgment

Output JSON format:
{
  "reasoning": "Brief explanation focusing on factual accuracy only",
  "judgment": "correct/incorrect/irrelevant",
  "key_evidence": [
    {
      "content": "Exact text or data that supports the reasoning",
      "bbox": [x1, y1, x2, y2]
    }
  ]
}

Requirements:
- Judge based on factual accuracy, NOT completeness
- If stated facts are accurate, mark as "correct" even if incomplete
- Only mark as "incorrect" if stated facts are wrong
- Evidence should directly support your judgment
- Coordinates must be integers within image bounds
"""


test_statements = [
    "2023年12月31日，南京高科股份有限公司的货币资金为1,290,886,432.34元，相比2022年12月31日的1,004,794,766.74元有所增长。",
    "2023年12月31日，公司的存货为11,342,239,893.27元，相比2022年12月31日的13,909,262,044.25元有所下降。",
    "2023年12月31日，南京高科股份有限公司的应收账款为560,904,262.03元，相比2022年12月31日的423,074,367.48元下降了约32.6%。",
    "2023年12月31日，公司的流动资产合计为17,687,862,993.80元，相比2022年12月31日的19,079,070,886.58元增长了约7.3%。",
]

def clean_json_content(content):
    """清理JSON结果中的markdown代码块标记"""
    content = re.sub(r'^```(?:json)?\s*', '', content, flags=re.MULTILINE)
    content = re.sub(r'\s*```$', '', content, flags=re.MULTILINE)
    content = re.sub(r'^```.*$', '', content, flags=re.MULTILINE)
    content = content.strip()
    return content

def get_response(statement=None, test_index=None):
    client = OpenAI(
        api_key="sk-8d708b08f6814918b291987459c307e0", 
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1"
    )
 
    """
    example3: 发送image_url调用qwenvl等VLM类模型
    """
    def encode_image(image_path):
        with open(image_path, "rb") as image_file:
            return base64.b64encode(image_file.read()).decode("utf-8")
    
    # 获取原图尺寸
    # image_path = 'pdf_data_img/国泰财报-1.png'
    image_path = 'pdf_data_img/600064-1.png'
    with Image.open(image_path) as img:
        original_width, original_height = img.size
        print(f"原图尺寸: {original_width} x {original_height}")
    
    # 计算调整后的尺寸
    processed_height, processed_width = smart_resize(
        original_height, original_width, factor=IMAGE_FACTOR,
        min_pixels=MIN_PIXELS, max_pixels=MAX_PIXELS
    )
    print(f"处理后尺寸: {processed_width} x {processed_height}")
    
    base64_image = encode_image(image_path)
    
    # 构建prompt
    if statement:
        prompt_text = f"{get_fact_verification_prompt()}\n\nStatement: {statement}"

    else:
        prompt_text = "Analyze this chart and provide all data points coordinates"
    
    print(f"使用图片: {image_path}")
    print(f"测试陈述: {statement if statement else '无'}")
    print(base64_image[:100])
    
    completion = client.chat.completions.create(
        model="qwen-vl-max",
        messages=[
            {"role": "system", "content": "You are a helpful assistant."},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt_text},
                    {
                        "type": "image_url",
                        "min_pixels": MIN_PIXELS,
                        "max_pixels": MAX_PIXELS,
                        "image_url": {
                            "url": f"data:image/png;base64,{base64_image}"
                        },
                    },
                ],
            },
        ],
        stream=False,
        max_tokens=2048,
        temperature=0.01,
    )
    result = completion.model_dump_json()
    parsed_dict = json.loads(result)
    
    # Extract the result content
    result_content = parsed_dict['choices'][0]['message']['content']
    print("="*50)
    print("模型输出结果:")
    print("="*50)
    print(result_content)
    
    # 清理内容并解析JSON
    cleaned_content = clean_json_content(result_content)
    
    try:
        json_result = json.loads(cleaned_content)
        
        # 添加图片尺寸信息
        json_result['image_info'] = {
            'original_size': [original_width, original_height],
            'processed_size': [processed_width, processed_height]
        }
        
        # 将bbox坐标从处理后尺寸映射回原图尺寸
        if 'key_evidence' in json_result:
            # 处理多个证据的情况
            if isinstance(json_result['key_evidence'], list):
                for i, evidence in enumerate(json_result['key_evidence']):
                    if 'bbox' in evidence and len(evidence['bbox']) >= 4:
                        bbox = evidence['bbox']
                        x1, y1, x2, y2 = bbox
                        # 坐标归一化：从处理后尺寸映射到原图尺寸
                        orig_x1 = int(x1 / processed_width * original_width)
                        orig_y1 = int(y1 / processed_height * original_height)
                        orig_x2 = int(x2 / processed_width * original_width)
                        orig_y2 = int(y2 / processed_height * original_height)
                        
                        # 更新bbox为原图坐标
                        json_result['key_evidence'][i]['bbox'] = [orig_x1, orig_y1, orig_x2, orig_y2]
                        json_result['key_evidence'][i]['bbox_processed'] = bbox  # 保留处理后的坐标
            # 处理单个证据的情况（向后兼容）
            elif isinstance(json_result['key_evidence'], dict) and 'bbox' in json_result['key_evidence']:
                bbox = json_result['key_evidence']['bbox']
                if len(bbox) >= 4:
                    x1, y1, x2, y2 = bbox
                    # 坐标归一化：从处理后尺寸映射到原图尺寸
                    orig_x1 = int(x1 / processed_width * original_width)
                    orig_y1 = int(y1 / processed_height * original_height)
                    orig_x2 = int(x2 / processed_width * original_width)
                    orig_y2 = int(y2 / processed_height * original_height)
                    
                    # 更新bbox为原图坐标
                    json_result['key_evidence']['bbox'] = [orig_x1, orig_y1, orig_x2, orig_y2]
                    json_result['key_evidence']['bbox_processed'] = bbox  # 保留处理后的坐标
        
        # 重新序列化
        cleaned_content = json.dumps(json_result, ensure_ascii=False, indent=2)
        
    except json.JSONDecodeError as e:
        print(f"⚠ JSON解析失败，使用原始内容: {e}")
    
    # 创建输出目录
    output_dir = './ocrvlm_result_max-latest-yunwu-pdf'
    os.makedirs(output_dir, exist_ok=True)
    
    # Write result to file
    if test_index:
        filename = f'fact_verification_{test_index}.json'
    else:
        filename = f'fact_verification_{statement[:20] if statement else "general"}.json'
    filepath = os.path.join(output_dir, filename)
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(cleaned_content)
    print(f"结果已保存到: {filepath}")
    
    return cleaned_content, processed_width, processed_height

def draw_bbox_on_image(image_path, json_data, output_path):
    """在原图上绘制bbox（支持多个证据，只画框，不添加文字）"""
    try:
        # 打开原图
        image = Image.open(image_path)
        draw = ImageDraw.Draw(image)
        
        # 获取原图实际尺寸
        original_width, original_height = image.size
        print(f"原图尺寸: {original_width} x {original_height}")
        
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
                    
                    print(f"绘制证据 {i+1}: {evidence_type} 坐标: [{x1}, {y1}, {x2}, {y2}]")
        
        # 保存图片
        image.save(output_path)
        print(f"已保存标注图片: {output_path}")
        return True
        
    except Exception as e:
        print(f"绘制bbox失败: {e}")
        return False

 
def test_all_statements():
    """测试所有陈述"""
    print("开始测试所有陈述...")
    print("="*80)
    
    image_path = 'pdf_data_img/600064-1.png'
    output_dir = './ocrvlm_result_max-latest-yunwu-pdf'
    os.makedirs(output_dir, exist_ok=True)
    
    for i, statement in enumerate(test_statements, 1):
        print(f"\n测试用例 {i}: {statement}")
        print("-" * 60)
        try:
            result, processed_width, processed_height = get_response(statement, i)
            
            # 解析JSON结果
            json_data = json.loads(result)
            
            # 创建可视化
            base_name = statement[:20].replace(" ", "_").replace("，", "").replace("。", "")
            output_path = os.path.join(output_dir, f"bbox_visualization_{i}.jpg")
            
            if draw_bbox_on_image(image_path, json_data, output_path):
                print(f"✓ 测试用例 {i} 完成，可视化保存到: {output_path}")
            else:
                print(f"⚠ 测试用例 {i} 完成，但可视化失败")
                
        except Exception as e:
            print(f"✗ 测试用例 {i} 失败: {e}")
        print("="*80)

if __name__ == '__main__':
    # 测试所有陈述
    test_all_statements()