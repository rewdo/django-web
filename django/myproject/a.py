import os
import re
import base64
import pandas as pd
from datetime import datetime
from openai import OpenAI

# ====================== 【核心配置】 ======================
EXCEL_PATH = "C:\\coding\\dwdw\\taizhang.xlsx"       # 台账路径
PHOTO_DIR = "C:\\coding\\dwdw\\photo"          # 照片文件夹
ARK_API_KEY = "9472612e-056e-48a4-82a3-6a2c9e5f4d5c"
ARK_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"
ARK_MODEL = "doubao-seed-2-0-pro-260215"
# ==========================================================

client = OpenAI(base_url=ARK_BASE_URL, api_key=ARK_API_KEY)
os.makedirs(PHOTO_DIR, exist_ok=True)

def clean_sn(sn):
    """清洗单个SN码，仅保留字母数字"""
    if not sn:
        return ""
    return re.sub(r'[^A-Z0-9]', '', str(sn).strip().upper())

def image_to_base64_url(img_path):
    ext = os.path.splitext(img_path)[1].lower()
    mime = "image/png" if ext == ".png" else "image/jpeg"
    with open(img_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("utf-8")
    return f"data:{mime};base64,{b64}"

# ====================== 图片识别调用 ======================
def vision_analyze(img_path, prompt):
    try:
        img_url = image_to_base64_url(img_path)
        response = client.chat.completions.create(
            model=ARK_MODEL,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": img_url}}
                    ]
                }
            ],
            max_tokens=1000,
            timeout=60
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print(f"调用异常: {str(e)}")
        return ""

# ====================== 真实性判断 ======================
def check_is_real(img_path):
    prompt = "这张图片是真实的实物设备标签照片吗？只回答：是 或 否"
    res = vision_analyze(img_path, prompt)
    return "是" in res

# ====================== 🔥 修复：多SN码识别（逗号分隔） ======================
def get_sn(img_path):
    # 核心修改：强制模型多个SN用【英文逗号】分隔
    prompt = """
    图片里有设备标签，找到所有 SN: 后面的编码
    规则：
    1. 只返回SN码，不要任何其他文字
    2. 多个SN码用【英文逗号】分隔，例如：STAR1623E4E1,STAR15170F31
    3. 没有则返回空
    例子：SN:STAR1623E4E1 SN:STAR15170F31 → 返回 STAR1623E4E1,STAR15170F31
    """
    res = vision_analyze(img_path, prompt)
    # 处理逗号分隔的多个SN，逐个清洗
    sn_list = [clean_sn(s) for s in res.split(",") if clean_sn(s)]
    return ",".join(sn_list)

# ====================== 主程序 ======================
def main():
    print("=" * 70)
    print("✅ 火山方舟 - 多SN码识别修复版（支持单张图片多个SN）")
    print("=" * 70)

    # 读取台账
    print("[1/4] 读取设备台账...")
    df = pd.read_excel(EXCEL_PATH)
    df["清洗SN"] = df["SN码"].apply(clean_sn)
    sn_list = set(df["清洗SN"].dropna())
    print(f"✅ 台账SN数量：{len(sn_list)}")

    # 扫描照片
    print("[2/4] 扫描照片文件夹...")
    photos = [f for f in os.listdir(PHOTO_DIR) if f.lower().endswith(('.jpg','.jpeg','.png'))]
    print(f"✅ 找到照片：{len(photos)} 张")

    # 识别处理
    print("[3/4] 开始图片识别...\n")
    results = []
    for i, name in enumerate(photos, 1):
        path = os.path.join(PHOTO_DIR, name)
        print(f"🔹 处理 {i}/{len(photos)} | 照片：{name}")

        is_real = check_is_real(path)
        sn_str = get_sn(img_path=path)
        
        # 🔥 修复：多SN码分别匹配台账
        match_sn_list = []
        if sn_str:
            sn_items = sn_str.split(",")
            match_sn_list = [sn for sn in sn_items if sn in sn_list]
        
        match_status = "✅ 部分匹配" if match_sn_list else ("❌ 不匹配" if sn_str else "🟡 未识别")
        match_result = ",".join(match_sn_list) if match_sn_list else ""

        # 打印结果
        print(f"   真实照片：{'是' if is_real else '否'}")
        print(f"   识别SN码：{sn_str if sn_str else '未识别'}")
        print(f"   匹配台账SN：{match_result if match_result else '无匹配'}")
        print(f"   最终状态：{match_status}\n")

        results.append({
            "照片名称": name,
            "是否真实": "是" if is_real else "否",
            "识别SN码": sn_str if sn_str else "未识别",
            "匹配台账SN": match_result,
            "最终状态": match_status
        })

    # 生成报告
    print("[4/4] 生成Excel报告...")
    report_name = f"设备SN核查报告_{datetime.now().strftime('%Y%m%d%H%M%S')}.xlsx"
    pd.DataFrame(results).to_excel(report_name, index=False)
    print(f"🎉 全部完成！报告文件：{report_name}")
    print("=" * 70)

if __name__ == "__main__":
    main()